"""Surveille les dossiers : un film ajouté apparaît tout seul, une fois sa copie terminée."""
import threading
from pathlib import Path

from .core import CFG
from .scan import EXT, run_scan

try:
    from watchdog.events import FileSystemEventHandler
    from watchdog.observers import Observer
except ImportError:   # sans watchdog : il reste « Actualiser la bibliothèque »
    FileSystemEventHandler, Observer = object, None

QUIET = 30   # secondes de calme avant de lancer le scan
_state = {"observer": None, "timer": None}
_lock = threading.Lock()


def soon():
    with _lock:
        if _state["timer"]:
            _state["timer"].cancel()
        t = _state["timer"] = threading.Timer(QUIET, fire)
        t.daemon = True
        t.start()


def fire():
    with _lock:
        _state["timer"] = None
    run_scan()


class Handler(FileSystemEventHandler):
    def on_any_event(self, e):
        media = any(Path(str(p)).suffix.lower() in EXT for p in (e.src_path, getattr(e, "dest_path", "") or ""))
        if e.event_type in ("created", "deleted", "moved") and (media or e.is_directory):
            soon()
        elif e.event_type == "modified" and media and _state["timer"]:
            soon()   # copie en cours : on attend qu'elle soit finie


def restart():
    old, _state["observer"] = _state["observer"], None
    if old:
        old.stop()
    if not Observer or not CFG.get("watch_folders", True):
        return
    ob = Observer()
    ob.daemon = True
    for f in {*CFG.get("folders", []), *CFG.get("video_folders", [])}:
        if Path(f).is_dir():
            try:
                ob.schedule(Handler(), str(f), recursive=True)
            except OSError as e:
                print(f"Surveillance impossible pour {f} : {e}")
    try:
        ob.start()
        _state["observer"] = ob
    except OSError as e:   # trop de dossiers pour le système
        print(f"Surveillance des dossiers désactivée : {e}")
