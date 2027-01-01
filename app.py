"""Point d'entrée en console : python app.py. Pour l'application de bureau : HomeReel.pyw."""
import sys
import threading
import webbrowser
from pathlib import Path

from homereel.backup import restore
from homereel.core import CFG, init, is_clip
from homereel.profiles import reset_pin
from homereel.server import serve, start


def main():
    if len(sys.argv) == 3 and sys.argv[1] == "restore":
        print(restore(Path(sys.argv[2])))
        return
    if len(sys.argv) == 3 and sys.argv[1] == "reset-pin":
        init()
        print("Code supprimé." if reset_pin(sys.argv[2]) else "Profil introuvable.")
        return
    host, port = CFG.get("host", "127.0.0.1"), CFG.get("port", 5000)
    print(f"HomeReel : http://127.0.0.1:{port}  (Ctrl+C pour arrêter)")
    if host != "127.0.0.1":
        print("HomeReel est ouvert au réseau local : donne un code à tes profils.")
    print("Films et séries :", ", ".join(f for f in CFG["folders"] if not is_clip(f)) or "aucun dossier")
    print("Vidéos          :", ", ".join(CFG["video_folders"]) or "aucun dossier")
    start()
    if CFG.get("open_browser", True):
        threading.Timer(1.2, lambda: webbrowser.open(f"http://127.0.0.1:{port}")).start()
    try:
        serve(host, port)
    except OSError as e:
        print(f"Impossible d'ouvrir le port {port} : HomeReel est peut-être déjà lancé. ({e})")


if __name__ == "__main__":
    main()
