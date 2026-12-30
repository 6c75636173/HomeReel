"""Sauvegarde quotidienne de la base (bibliothèque, badges, profils, progression)."""
import os
import shutil
import sqlite3
import time
from pathlib import Path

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


def restore(src):
    """python app.py restore fichier.db : remet une sauvegarde en place (HomeReel doit être arrêté)."""
    src = src if src.exists() else BASE / "backups" / src.name
    if not src.exists():
        return "Sauvegarde introuvable."
    if DB.exists():
        with_wal = sqlite3.connect(DB)   # l'état actuel est gardé à part, au cas où
        try:
            dst = sqlite3.connect(BASE / "homereel-avant-restauration.db")
            with_wal.backup(dst)
            dst.close()
        finally:
            with_wal.close()
    for ext in ("", "-wal", "-shm"):
        Path(str(DB) + ext).unlink(missing_ok=True)
    tmp = DB.with_suffix(".tmp")
    shutil.copyfile(src, tmp)
    os.replace(tmp, DB)
    return f"{src.name} restaurée. L'état précédent est dans homereel-avant-restauration.db."


def backup_loop():
    while True:
        try:
            backup_db()
        except Exception:
            pass
        time.sleep(6 * 3600)
