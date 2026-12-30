"""Application de bureau HomeReel (double-clic). « --tray » : démarre sans ouvrir la fenêtre."""
import os
import sys
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

if __name__ == "__main__":
    try:
        from homereel.desktop import main
        main(sys.argv[1:])
    except Exception:
        # sans console, une erreur au lancement serait invisible
        text = traceback.format_exc()
        (Path(os.environ.get("HOMEREEL_HOME") or ROOT) / "homereel-erreur.log").write_text(text, encoding="utf-8")
        if sys.platform.startswith("win"):
            import ctypes
            missing = isinstance(sys.exc_info()[1], ModuleNotFoundError)
            hint = "Il manque une bibliothèque. Dans le dossier de HomeReel, lance :\npython installer.py\n\n" if missing else ""
            ctypes.windll.user32.MessageBoxW(None, hint + text[-700:], "HomeReel n'a pas pu démarrer", 0x10)
        sys.exit(1)
