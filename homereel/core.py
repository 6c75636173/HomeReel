"""Configuration, base de données et objets partagés."""
import gzip
import importlib
import json
import os
import sqlite3
import subprocess
import sys
import threading
from pathlib import Path

from flask import Flask, abort, request, session


FROZEN = getattr(sys, "frozen", False)


ROOT_DIR = Path(__file__).resolve().parent.parent


class Lazy:
    """Bibliothèque chargée au premier usage : une séance de lecture n'a besoin ni de TMDB, ni du scan, ni des images."""

    def __init__(self, name):
        self.__dict__["_name"] = name

    def __getattr__(self, attr):
        if attr.startswith("__"):
            raise AttributeError(attr)
        return getattr(importlib.import_module(self._name), attr)


requests = Lazy("requests")


if sys.platform.startswith("win"):
    # Sans console, chaque appel à ffmpeg ferait sinon apparaître une fenêtre noire.
    class _Quiet(subprocess.Popen):
        def __init__(self, *a, **k):
            k["creationflags"] = k.get("creationflags", 0) | subprocess.CREATE_NO_WINDOW
            super().__init__(*a, **k)
    subprocess.Popen = _Quiet


BASE = Path(os.environ.get("HOMEREEL_HOME") or (Path(sys.executable).parent if FROZEN else Path(__file__).resolve().parent.parent))


STATIC = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent)) / "static"


CFG_FILE = BASE / "config.json"


DEFAULTS = {"tmdb_api_key": "", "folders": [], "video_folders": [], "port": 5000, "open_browser": True, "vlc_path": "",
            "host": "127.0.0.1", "backups_keep": 5, "watch_folders": True, "encoder": "auto", "max_transcodes": 2,
            "opensubtitles_key": "", "on_close": "auto"}


CFG_ERROR = ""


def parse_cfg(text):
    """Lit config.json. Les chemins Windows écrits avec un seul « \\ » (invalides en JSON) sont réparés."""
    def odd(d):   # « \n », « \t »… pris pour des caractères de contrôle au milieu d'un chemin
        paths = [*d.get("folders", []), *d.get("video_folders", []), d.get("vlc_path", "")]
        return any(ord(ch) < 32 for p in paths for ch in str(p))
    try:
        d = json.loads(text)
        if isinstance(d, dict) and not odd(d):
            return d
    except ValueError:
        pass
    d = json.loads(text.replace("\\\\", "\\").replace("\\", "/"))
    if not isinstance(d, dict):
        raise ValueError("un objet { … } est attendu")
    return d


def load_cfg():
    global CFG_ERROR
    if not CFG_FILE.exists():
        return dict(DEFAULTS)   # premier lancement : tout se règle dans la page Réglages
    try:
        return {**DEFAULTS, **parse_cfg(CFG_FILE.read_text(encoding="utf-8-sig"))}
    except (ValueError, OSError) as e:
        CFG_ERROR = f"config.json est illisible ({e}). Réglages par défaut utilisés ; l'ancien fichier sera gardé en config.json.bak."
        print(CFG_ERROR)
        return dict(DEFAULTS)


CFG = load_cfg()


def save_cfg(changes):
    global CFG_ERROR
    CFG.update(changes)
    if CFG_ERROR and CFG_FILE.exists():
        os.replace(CFG_FILE, CFG_FILE.with_suffix(".json.bak"))
    tmp = CFG_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(CFG, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, CFG_FILE)
    CFG_ERROR = ""


DB = BASE / "homereel.db"


CACHE = BASE / "cache"


CACHE.mkdir(exist_ok=True)
CUSTOM = BASE / "custom"          # images personnelles : à ne pas supprimer
VTHUMBS = CACHE / "vthumbs"       # vignettes des vidéos (recréées au besoin)


app = Flask("homereel", static_folder=None)
app.config["MAX_CONTENT_LENGTH"] = 12 * 2**20
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"


status = {"running": False, "msg": "", "rev": 0}   # rev change dès que la liste des fichiers est à jour
AGAIN = threading.Event()   # une analyse est demandée pendant une autre : les étapes longues s'arrêtent, et on reprend au début


class Connection(sqlite3.Connection):
    """`with db() as c` valide puis ferme la connexion (sqlite3 seul la laisse ouverte)."""

    def __exit__(self, *exc):
        try:
            return super().__exit__(*exc)
        finally:
            self.close()


_BUSY, _BUSY_LOCK = set(), threading.Lock()


def discard(*files):
    """Efface des fichiers. Windows refuse tant qu'un navigateur en lit un : celui-là partira à l'appel suivant, au plus tard au prochain scan."""
    with _BUSY_LOCK:
        _BUSY.update(files)
        for f in list(_BUSY):
            try:
                f.unlink(missing_ok=True)
                _BUSY.remove(f)
            except PermissionError:
                pass


def db():
    c = sqlite3.connect(DB, timeout=20, factory=Connection)
    c.row_factory = sqlite3.Row
    return c


def init():
    with db() as c:
        c.execute("PRAGMA journal_mode=WAL")   # lire la bibliothèque reste possible pendant un scan
        c.executescript("""
        CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, kind TEXT, title TEXT, year INTEGER,
            overview TEXT, poster TEXT, backdrop TEXT, genres TEXT, vote REAL, tmdb_id INTEGER, locked INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS items(id INTEGER PRIMARY KEY AUTOINCREMENT, path TEXT UNIQUE,
            key TEXT, season INTEGER, episode INTEGER);
        CREATE TABLE IF NOT EXISTS episodes(key TEXT, season INTEGER, episode INTEGER, name TEXT,
            overview TEXT, still TEXT, PRIMARY KEY(key, season, episode));
        CREATE TABLE IF NOT EXISTS progress(item_id INTEGER PRIMARY KEY, pos REAL, dur REAL,
            seen INTEGER DEFAULT 0, updated TEXT);
        CREATE TABLE IF NOT EXISTS profiles(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT UNIQUE, pin TEXT);
        CREATE TABLE IF NOT EXISTS watch(profile_id INTEGER, item_id INTEGER, pos REAL, dur REAL,
            seen INTEGER DEFAULT 0, updated TEXT, PRIMARY KEY(profile_id, item_id));
        CREATE TABLE IF NOT EXISTS item_probe(item_id INTEGER PRIMARY KEY, mtime REAL, size INTEGER, data TEXT);
        CREATE TABLE IF NOT EXISTS overrides(path TEXT PRIMARY KEY, kind TEXT);
        CREATE TABLE IF NOT EXISTS badges(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT UNIQUE COLLATE NOCASE);
        CREATE TABLE IF NOT EXISTS badge_items(badge_id INTEGER, key TEXT, PRIMARY KEY(badge_id, key));
        CREATE TABLE IF NOT EXISTS intros(key TEXT PRIMARY KEY, start REAL, end REAL);
        CREATE TABLE IF NOT EXISTS custom_art(key TEXT, kind TEXT, season INTEGER, episode INTEGER, file TEXT,
            PRIMARY KEY(key, kind, season, episode));
        CREATE TABLE IF NOT EXISTS video_cats(name TEXT PRIMARY KEY COLLATE NOCASE);
        CREATE TABLE IF NOT EXISTS video_cat(key TEXT PRIMARY KEY, category TEXT);
        CREATE TABLE IF NOT EXISTS dropped(profile_id INTEGER, key TEXT, at TEXT, PRIMARY KEY(profile_id, key));
        CREATE INDEX IF NOT EXISTS ix_items_key ON items(key, season, episode);
        CREATE INDEX IF NOT EXISTS ix_watch_item ON watch(item_id);
        CREATE INDEX IF NOT EXISTS ix_badge_items_key ON badge_items(key);
        CREATE INDEX IF NOT EXISTS ix_meta_kind ON meta(kind);
        """)
        for stmt in ("ALTER TABLE profiles ADD COLUMN lang TEXT DEFAULT 'fre'",
                     "ALTER TABLE meta ADD COLUMN orig TEXT", "ALTER TABLE meta ADD COLUMN collection TEXT",
                     "ALTER TABLE meta ADD COLUMN actors TEXT", "ALTER TABLE meta ADD COLUMN director TEXT",
                     "ALTER TABLE meta ADD COLUMN runtime INTEGER", "ALTER TABLE meta ADD COLUMN similar TEXT",
                     "ALTER TABLE meta ADD COLUMN age INTEGER", "ALTER TABLE meta ADD COLUMN age_manual INTEGER",
                     "ALTER TABLE items ADD COLUMN size INTEGER", "ALTER TABLE items ADD COLUMN mtime REAL",
                     "ALTER TABLE profiles ADD COLUMN role TEXT DEFAULT 'user'", "ALTER TABLE profiles ADD COLUMN max_age INTEGER DEFAULT 10",
                     "ALTER TABLE profiles ADD COLUMN avatar TEXT", "ALTER TABLE profiles ADD COLUMN color TEXT"):
            try:
                c.execute(stmt)
            except sqlite3.OperationalError:
                pass
        # tailles déjà connues grâce à l'analyse des pistes : un fichier renommé avant ce scan est quand même reconnu
        c.execute("""UPDATE items SET size=(SELECT size FROM item_probe p WHERE p.item_id=items.id),
                     mtime=(SELECT mtime FROM item_probe p WHERE p.item_id=items.id) WHERE size IS NULL""")
        # mise à jour depuis une version sans rôles : le premier profil devient administrateur
        c.execute("""UPDATE profiles SET role='admin' WHERE id=(SELECT MIN(id) FROM profiles)
                     AND NOT EXISTS (SELECT 1 FROM profiles WHERE role='admin')""")


def first(v):
    return v[0] if isinstance(v, list) else v


def path_of(i):
    with db() as c:
        r = c.execute("SELECT path FROM items WHERE id=?", (i,)).fetchone()
    return r["path"] if r and Path(r["path"]).exists() else abort(404)


def under(path, folder):
    """`path` est-il dans `folder` ? (« E:/Films2 » n'est pas dans « E:/Films »)"""
    try:
        Path(path).relative_to(folder)
        return True
    except ValueError:
        return False


def is_clip(path):
    """Dans un dossier de l'onglet Vidéos ? Ses fichiers ne sont alors ni des films ni des séries,
    même si ce dossier (ou celui qui le contient) est aussi dans « Films et séries »."""
    return any(under(path, v) for v in CFG.get("video_folders", []))


def say(text):
    """Une ligne dans le terminal (dans homereel.log pour l'application de bureau). Ne fait jamais échouer l'appelant."""
    out = sys.stdout
    if out is None:
        return
    try:
        try:
            out.write(text + "\n")   # une seule écriture : les lignes de plusieurs téléchargements ne se mélangent pas
        except UnicodeEncodeError:   # terminal qui ne connaît pas tous les caractères
            enc = out.encoding or "ascii"
            out.write(text.encode(enc, "replace").decode(enc) + "\n")
        out.flush()
    except (OSError, ValueError):   # terminal fermé
        pass


def my_lang():
    with db() as c:
        r = c.execute("SELECT lang FROM profiles WHERE id=?", (session.get("pid"),)).fetchone()
    return (r["lang"] if r and r["lang"] else "fre")


@app.after_request
def compress(r):
    """Compresse les réponses texte : la bibliothèque et l'interface passent bien plus vite sur un téléphone."""
    kind = r.mimetype
    if (r.status_code != 200 or "gzip" not in request.headers.get("Accept-Encoding", "") or r.headers.get("Content-Encoding")
            or not (kind.startswith("text/") or kind in ("application/json", "application/javascript", "image/svg+xml"))):
        return r
    r.direct_passthrough = False
    data = r.get_data()
    if len(data) > 1000:
        r.set_data(gzip.compress(data, 5))
        r.headers["Content-Encoding"] = "gzip"
        r.headers.add("Vary", "Accept-Encoding")
    return r
