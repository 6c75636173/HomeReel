"""Configuration, base de données et objets partagés."""
import json
import os
import sqlite3
import sys
from pathlib import Path

from flask import Flask, abort, session


FROZEN = getattr(sys, "frozen", False)


BASE = Path(os.environ.get("HOMEREEL_HOME") or (Path(sys.executable).parent if FROZEN else Path(__file__).resolve().parent.parent))


STATIC = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent)) / "static"


CFG_FILE = BASE / "config.json"


if not CFG_FILE.exists():
    sys.exit("config.json introuvable : copie config.example.json en config.json puis remplis-le.")


CFG = json.loads(CFG_FILE.read_text(encoding="utf-8"))


DB = BASE / "homereel.db"


CACHE = BASE / "cache"


CACHE.mkdir(exist_ok=True)
CUSTOM = BASE / "custom"          # images personnelles : à ne pas supprimer
VTHUMBS = CACHE / "vthumbs"       # vignettes des vidéos (recréées au besoin)


app = Flask("homereel", static_folder=None)
app.config["MAX_CONTENT_LENGTH"] = 12 * 2**20


status = {"running": False, "msg": ""}


def db():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    return c


def init():
    with db() as c:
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
        """)
        for stmt in ("ALTER TABLE profiles ADD COLUMN lang TEXT DEFAULT 'fre'",
                     "ALTER TABLE meta ADD COLUMN orig TEXT", "ALTER TABLE meta ADD COLUMN collection TEXT",
                     "ALTER TABLE meta ADD COLUMN actors TEXT", "ALTER TABLE meta ADD COLUMN director TEXT",
                     "ALTER TABLE meta ADD COLUMN runtime INTEGER", "ALTER TABLE meta ADD COLUMN similar TEXT"):
            try:
                c.execute(stmt)
            except sqlite3.OperationalError:
                pass


def first(v):
    return v[0] if isinstance(v, list) else v


def path_of(i):
    with db() as c:
        r = c.execute("SELECT path FROM items WHERE id=?", (i,)).fetchone()
    return r["path"] if r and Path(r["path"]).exists() else abort(404)


def my_lang():
    with db() as c:
        r = c.execute("SELECT lang FROM profiles WHERE id=?", (session.get("pid"),)).fetchone()
    return (r["lang"] if r and r["lang"] else "fre")
