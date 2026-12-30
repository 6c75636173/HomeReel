"""Application de bureau : une fenêtre sans onglets ni barre d'adresse, et une icône près de l'horloge.

La fenêtre utilise Edge, déjà présent dans Windows : rien de lourd à installer ni à garder en mémoire. Fermée, elle disparaît
entièrement ; seul le serveur reste, si les autres appareils de la maison peuvent s'en servir.
"""
import json
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

from flask import jsonify, request

from .core import BASE, CFG, FROZEN, ROOT_DIR, STATIC, app, status

WIN = sys.platform.startswith("win")
try:
    import psutil
except ImportError:
    psutil = None

# Tout ce dont une médiathèque n'a pas besoin est coupé : extensions, synchronisation, traduction, services en tâche de fond.
FLAGS = [
    "--no-first-run", "--no-default-browser-check", "--disable-default-apps", "--disable-extensions", "--disable-sync",
    "--disable-background-networking", "--disable-background-mode", "--disable-component-update", "--disable-breakpad",
    "--disable-client-side-phishing-detection", "--disable-domain-reliability", "--metrics-recording-only", "--no-pings",
    "--disable-features=Translate,msEdgeTranslate,OptimizationHints,OptimizationGuideModelDownloading,MediaRouter,InterestFeedV2,"
    "AutofillServerCommunication,BackForwardCache,SpareRendererForSitePerProcess,msEdgeSidebarV2,msHubApps,msShoppingExp,msUndersideButton,AudioServiceOutOfProcess",
    "--enable-features=NetworkServiceInProcess2",   # la fenêtre n'affiche que HomeReel : deux processus de moins
    "--renderer-process-limit=1", "--js-flags=--optimize-for-size", "--disk-cache-size=52428800",
    "--autoplay-policy=no-user-gesture-required",
]
STATE = {"active": False, "port": 0, "window": None, "quitting": False}
LOCK = threading.Lock()


# ---------- fenêtre ----------
def find_browser():
    """Edge (présent sur tout Windows 10 / 11), sinon Chrome."""
    names = ["msedge.exe", "chrome.exe"] if WIN else ["microsoft-edge", "google-chrome", "chromium"]
    if WIN:
        import winreg
        for n in names:
            for root in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
                try:
                    p = winreg.QueryValue(root, rf"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\{n}").strip('"')
                    if Path(p).is_file():
                        return p
                except OSError:
                    pass
        for env in ("ProgramFiles(x86)", "ProgramFiles", "LocalAppData"):
            for tail in (r"Microsoft\Edge\Application\msedge.exe", r"Google\Chrome\Application\chrome.exe"):
                p = Path(os.environ.get(env, "C:\\")) / tail
                if p.is_file():
                    return str(p)
    return next((p for p in map(shutil.which, names) if p), None)


def window_cmd(exe, port, profile):
    size = [] if (profile / "Default").exists() else ["--window-size=1280,820"]   # ensuite, le navigateur retient taille et position
    return [exe, f"--app=http://127.0.0.1:{port}/?app=1", f"--user-data-dir={profile}", *FLAGS, *size]


def alive():
    p = STATE["window"]
    return bool(p and p.poll() is None)


def open_window():
    """Ouvre la fenêtre, ou remet devant celle qui existe."""
    with LOCK:
        if alive():
            focus(STATE["window"].pid)
            return
        exe = find_browser()
        if not exe:
            webbrowser.open(f"http://127.0.0.1:{STATE['port']}/")
            return
        profile = BASE / "window"
        profile.mkdir(exist_ok=True)
        kill_orphans(profile)
        STATE["window"] = p = subprocess.Popen(window_cmd(exe, STATE["port"], profile))
    threading.Thread(target=watch, args=(p,), daemon=True).start()


def watch(p):
    """Attend la fermeture de la fenêtre. Edge peut rester en mémoire sans fenêtre : dans ce cas, on l'arrête."""
    shown, gone, born = False, 0, time.time()
    while p.poll() is None:
        time.sleep(1)
        if WIN:
            if windows_of(p.pid):
                shown, gone = True, 0
            elif shown:
                gone += 1
                if gone >= 3:
                    kill_tree(p)
                    break
    if STATE["window"] is p:
        STATE["window"] = None
    if time.time() - born < 4 and p.returncode != 0:   # le navigateur n'a pas pu démarrer : on ouvre la page autrement
        print(f"La fenêtre s'est arrêtée aussitôt (code {p.returncode}).")
        webbrowser.open(f"http://127.0.0.1:{STATE['port']}/")
        return
    if not STATE["quitting"] and not stays():
        quit_app()


def stays():
    """HomeReel continue-t-il quand la fenêtre est fermée ?"""
    mode = CFG.get("on_close", "auto")
    return mode == "tray" or (mode == "auto" and CFG.get("host", "127.0.0.1") != "127.0.0.1")


def kill_orphans(profile):
    """Une fenêtre restée d'un arrêt brutal capterait la nouvelle : on la ferme d'abord."""
    if not psutil or not (profile / "Default").exists():
        return
    for p in psutil.process_iter(["name"]):
        try:
            if (p.info["name"] or "").lower().startswith(("msedge", "chrome")) and f"--user-data-dir={profile}" in p.cmdline():
                p.kill()
        except psutil.Error:
            pass


def kill_tree(p):
    if psutil:
        try:
            for child in psutil.Process(p.pid).children(recursive=True):
                try:
                    child.kill()
                except psutil.Error:
                    pass
        except psutil.Error:
            pass
    try:
        p.kill()
    except OSError:
        pass


def quit_app():
    from . import hls
    if STATE["quitting"]:
        return
    STATE["quitting"] = True
    try:
        hls.stop_all()
        if alive():
            kill_tree(STATE["window"])
        if WIN:
            from . import tray
            tray.remove()
    finally:
        os._exit(0)


def user32():
    import ctypes
    from ctypes import wintypes as w
    u = ctypes.WinDLL("user32", use_last_error=True)
    u.GetWindowThreadProcessId.argtypes = [w.HWND, ctypes.POINTER(w.DWORD)]
    u.IsWindowVisible.argtypes = u.IsIconic.argtypes = u.SetForegroundWindow.argtypes = [w.HWND]
    u.ShowWindow.argtypes = [w.HWND, ctypes.c_int]
    u.GetWindowTextLengthW.argtypes = [w.HWND]
    return u


def windows_of(pid):
    """Fenêtres visibles d'un processus."""
    import ctypes
    from ctypes import wintypes as w
    u, out = user32(), []
    proto = ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)

    def each(hwnd, _):
        owner = w.DWORD()
        u.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value == pid and u.IsWindowVisible(hwnd) and u.GetWindowTextLengthW(hwnd):
            out.append(hwnd)
        return True
    u.EnumWindows.argtypes = [proto, w.LPARAM]
    u.EnumWindows(proto(each), 0)
    return out


def focus(pid):
    if not WIN:
        return
    u = user32()
    for hwnd in windows_of(pid):
        if u.IsIconic(hwnd):
            u.ShowWindow(hwnd, 9)   # SW_RESTORE
        u.SetForegroundWindow(hwnd)


# ---------- une seule instance ----------
def ask(port, path, method="GET"):
    """Interroge un HomeReel peut-être déjà lancé. None si personne ne répond."""
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(urllib.request.Request(f"http://127.0.0.1:{port}{path}", method=method, data=b"" if method == "POST" else None), timeout=1.5) as r:
            return json.loads(r.read())
    except (OSError, ValueError):
        return None


def show_existing(port):
    hello = ask(port, "/api/hello")
    if not isinstance(hello, dict) or hello.get("app") != "HomeReel":
        return False
    if WIN:
        try:
            import ctypes
            ctypes.windll.user32.AllowSetForegroundWindow(-1)   # sinon Windows ferait seulement clignoter la fenêtre
        except OSError:
            pass
    return ask(port, "/api/desktop/show", "POST") is not None


def free_port(host, port):
    """Le port des réglages, ou un port libre si un autre programme l'occupe."""
    for p in (port, 0):
        with socket.socket() as s:
            if not WIN:
                s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)   # port tout juste libéré : réutilisable
            try:
                s.bind((host, p))
                return s.getsockname()[1]
            except OSError:
                continue
    return port


# ---------- démarrage avec Windows ----------
RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"


def launcher():
    """Commande qui lance l'application sans console."""
    if FROZEN:
        return [sys.executable]
    exe = Path(sys.executable)
    quiet = exe.with_name("pythonw.exe")
    return [str(quiet if quiet.exists() else exe), str(ROOT_DIR / "HomeReel.pyw")]


def autostart(on=None):
    """Lit (sans argument) ou change le lancement au démarrage de Windows."""
    if not WIN:
        return False
    import winreg
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, RUN, 0, winreg.KEY_READ | winreg.KEY_WRITE) as k:
        if on:
            winreg.SetValueEx(k, "HomeReel", 0, winreg.REG_SZ, subprocess.list2cmdline([*launcher(), "--tray"]))
        elif on is False:
            try:
                winreg.DeleteValue(k, "HomeReel")
            except FileNotFoundError:
                pass
        try:
            return bool(winreg.QueryValueEx(k, "HomeReel")[0])
        except FileNotFoundError:
            return False


# ---------- adresses utilisées par l'interface ----------
def memory():
    """Mémoire propre à HomeReel, en Mo : serveur, fenêtre."""
    if not psutil:
        return None

    def own(p):
        try:
            return p.memory_full_info().uss
        except psutil.Error:
            return 0
    me = psutil.Process()
    try:
        w = psutil.Process(STATE["window"].pid) if alive() else None
        window = sum(own(p) for p in [w, *w.children(recursive=True)]) if w else 0
    except psutil.Error:
        window = 0
    return {"server": round(own(me) / 2**20), "window": round(window / 2**20)}


@app.get("/api/hello")
def hello():
    return jsonify(app="HomeReel")


@app.post("/api/desktop/show")
def desktop_show():
    from .profiles import local
    if not local():
        return jsonify(error="Seulement depuis ce PC."), 403
    if STATE["active"]:
        open_window()
    else:   # lancé en console : on ouvre quand même la page
        webbrowser.open(f"http://{request.host}/")
    return jsonify(ok=True)


@app.get("/api/desktop")
def desktop_get():
    return jsonify(active=STATE["active"], windows=WIN, autostart=autostart(), memory=memory())


@app.post("/api/desktop")
def desktop_set():
    d = request.get_json(force=True)
    if "autostart" in d:
        try:
            autostart(bool(d["autostart"]))
        except OSError as e:
            return jsonify(error=f"Windows a refusé : {e}"), 500
    return jsonify(ok=True)


@app.post("/api/desktop/quit")
def desktop_quit():
    if not STATE["active"]:
        return jsonify(error="HomeReel n'est pas lancé comme application."), 409
    threading.Timer(.3, quit_app).start()
    return jsonify(ok=True)


# ---------- lancement ----------
def main(argv):
    host, port = CFG.get("host", "127.0.0.1"), int(CFG.get("port", 5000))
    note = BASE / "window" / "port.txt"   # le port réel, s'il a fallu en changer
    try:
        last = int(note.read_text())
    except (OSError, ValueError):
        last = port
    if any(show_existing(p) for p in dict.fromkeys((last, port))):
        return
    if sys.stdout is None or WIN:   # sans console, les messages vont dans un fichier
        sys.stdout = sys.stderr = open(BASE / "homereel.log", "w", encoding="utf-8", buffering=1)
    port = free_port(host, port)
    STATE.update(active=True, port=port)
    note.parent.mkdir(exist_ok=True)
    note.write_text(str(port))
    from .server import start
    start()
    if "--tray" not in argv:
        threading.Thread(target=open_when_ready, daemon=True).start()
    if WIN:
        from . import tray
        threading.Thread(target=tray.run, args=(open_window, scan_now, quit_app, lambda: status["msg"] if status["running"] else ""), daemon=True).start()
    from .server import serve
    serve(host, port)


def open_when_ready():
    for _ in range(100):
        if ask(STATE["port"], "/api/hello"):
            break
        time.sleep(.05)
    open_window()


def scan_now():
    from .scan import run_scan
    threading.Thread(target=run_scan, daemon=True).start()
