"""Sauvegarde quotidienne de la base (bibliothèque, badges, profils, progression)."""
import sqlite3
import time

from .core import BASE, CFG, DB


def backup_db(day=None):
    """Copie la base dans backups/ (une fois par jour) et ne garde que les plus récentes."""
    out = BASE / "backups"
    out.mkdir(exist_ok=True)
    dest = out / f"homereel-{day or time.strftime('%Y%m%d')}.db"
    if dest.exists() or not DB.exists():
        return None
    src, dst = sqlite3.connect(DB), sqlite3.connect(dest)
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()
    for old in sorted(out.glob("homereel-*.db"))[:-max(1, int(CFG.get("backups_keep", 5)))]:
        old.unlink()
    return dest


def backup_loop():
    while True:
        try:
            backup_db()
        except Exception:
            pass
        time.sleep(6 * 3600)
