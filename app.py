"""Point d'entrée : python app.py"""
import shutil
import sys
import threading
import webbrowser

from homereel import art, library, media, profiles, scan, tmdbapi, videos  # noqa: F401  (chaque module enregistre ses routes)
from homereel.backup import backup_loop
from homereel.core import CACHE, CFG, app, init
from homereel.profiles import reset_pin
from homereel.scan import run_scan


def main():
    init()
    if len(sys.argv) == 3 and sys.argv[1] == "reset-pin":
        print("Code supprimé." if reset_pin(sys.argv[2]) else "Profil introuvable.")
        return
    host, port = CFG.get("host", "127.0.0.1"), CFG.get("port", 5000)
    if host != "127.0.0.1":
        print("HomeReel est ouvert au réseau local : donne un code à tes profils.")
    shutil.rmtree(CACHE / "prepared", ignore_errors=True)  # reliquat de la 1.6.0 : libère l'espace
    threading.Thread(target=backup_loop, daemon=True).start()
    threading.Thread(target=run_scan, daemon=True).start()
    if CFG.get("open_browser", True):
        threading.Timer(1.2, lambda: webbrowser.open(f"http://127.0.0.1:{port}")).start()
    app.run(host=host, port=port, threaded=True)


if __name__ == "__main__":
    main()
