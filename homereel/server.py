"""Mise en route commune à la console (app.py) et à l'application de bureau (HomeReel.pyw)."""
import shutil
import threading

from . import art, desktop, hls, library, media, profiles, scan, settings, subs, tmdbapi, videos, watcher  # noqa: F401  (chaque module enregistre ses routes)
from .backup import backup_loop
from .core import CACHE, app, init


def start():
    init()
    shutil.rmtree(CACHE / "prepared", ignore_errors=True)  # reliquat de la 1.6.0 : libère l'espace
    hls.start_janitor()
    watcher.restart()
    threading.Thread(target=backup_loop, daemon=True).start()
    threading.Thread(target=scan.run_scan, daemon=True).start()


def serve(host, port):
    """Waitress si possible (serveur solide), sinon le serveur de développement de Flask."""
    try:
        import waitress
    except ImportError:
        app.run(host=host, port=port, threaded=True)
        return
    waitress.serve(app, host=host, port=port, threads=16, ident="HomeReel")
