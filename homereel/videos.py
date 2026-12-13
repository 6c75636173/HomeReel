"""Bibliothèque « Vidéos » : clips courts (type YouTube) rangés en catégories."""
import hashlib
import os
import re
import shutil
import subprocess
from pathlib import Path

from flask import abort, jsonify, request, send_file

from .core import CFG, CUSTOM, VTHUMBS, app, db, path_of
from .media import probe

VIDEO_EXT = {".mkv", ".mp4", ".avi", ".m4v", ".mov", ".webm", ".wmv", ".mpg", ".mpeg", ".ts", ".m2ts", ".mts",
             ".flv", ".divx", ".ogv", ".3gp"}


def scan_videos():
    """Range les fichiers des dossiers `video_folders` : le premier sous-dossier devient la catégorie.
    Renvoie les dossiers introuvables (disque débranché) : leurs vidéos sont alors conservées."""
    roots = [Path(f) for f in CFG.get("video_folders", [])]
    gone = [str(r) for r in roots if not r.exists()]
    found = {}
    for root in roots:
        if not root.exists():
            continue
        for d, _dirs, files in os.walk(root):
            for f in files:
                p = Path(d) / f
                if p.suffix.lower() in VIDEO_EXT:
                    parts = p.relative_to(root).parts
                    found[str(p)] = parts[0] if len(parts) > 1 else ""
    with db() as c:
        known = {r["path"]: r["key"] for r in c.execute(
            "SELECT i.path, i.key FROM items i JOIN meta m ON m.key=i.key WHERE m.kind='video'")}
        all_items = {r["path"]: r["key"] for r in c.execute(
            "SELECT i.path, i.key FROM items i")}
        for p in set(known) - set(found):
            if not any(p.startswith(g) for g in gone):
                c.execute("DELETE FROM items WHERE path=?", (p,))
        for path, cat in found.items():
            if path in known:
                c.execute("UPDATE meta SET collection=? WHERE key=?", (cat, known[path]))
                continue
            key = "video:" + hashlib.sha1(path.encode()).hexdigest()[:16]
            title = re.sub(r"\s+", " ", Path(path).stem.replace("_", " ")).strip()
            c.execute("INSERT OR IGNORE INTO meta(key, kind, title, collection) VALUES(?,?,?,?)", (key, "video", title, cat))
            if path in all_items:
                c.execute("UPDATE items SET key=?, season=NULL, episode=NULL WHERE path=?", (key, path))
            else:
                c.execute("INSERT INTO items(path, key, season, episode) VALUES(?,?,NULL,NULL)", (path, key))
        c.execute("DELETE FROM meta WHERE kind='video' AND key NOT IN (SELECT key FROM items)")
        c.execute("DELETE FROM video_cat WHERE key NOT IN (SELECT key FROM meta)")
    return gone


@app.get("/vthumb/<int:i>")
def vthumb(i):
    """Miniature d'une vidéo : une image du film prise par ffmpeg, gardée en cache."""
    src = Path(path_of(i))
    f = VTHUMBS / f"{i}.jpg"
    if not f.exists() or f.stat().st_mtime < src.stat().st_mtime:
        ff = shutil.which("ffmpeg")
        if not ff:
            abort(404)
        dur = probe(i).get("dur") or 0
        VTHUMBS.mkdir(parents=True, exist_ok=True)
        tmp = f.with_suffix(".tmp.jpg")
        try:
            subprocess.run([ff, "-loglevel", "error", "-y", "-ss", str(min(5.0, dur * 0.1) if dur else 1), "-i", str(src),
                            "-frames:v", "1", "-vf", "scale=480:-2", str(tmp)], timeout=40)
        except subprocess.SubprocessError:
            pass
        if not tmp.exists() or tmp.stat().st_size == 0:
            tmp.unlink(missing_ok=True)
            abort(404)
        os.replace(tmp, f)
    return send_file(f, max_age=3600)


def _body():
    return request.get_json(force=True)


@app.post("/api/cats")
def cat_create():
    name = str(_body().get("name", "")).strip()[:40]
    if not name:
        abort(400)
    with db() as c:
        c.execute("INSERT OR IGNORE INTO video_cats(name) VALUES(?)", (name,))
    return jsonify(ok=True)


@app.post("/api/cats/rename")
def cat_rename():
    d = _body()
    old, new = d.get("name", ""), str(d.get("new", "")).strip()[:40]
    if not new:
        abort(400)
    with db() as c:
        if not c.execute("SELECT 1 FROM video_cats WHERE name=?", (old,)).fetchone():
            abort(404)
        if c.execute("SELECT 1 FROM video_cats WHERE name=? AND name != ?", (new, old)).fetchone():
            return jsonify(error="Cette catégorie existe déjà"), 409
        c.execute("UPDATE video_cats SET name=? WHERE name=?", (new, old))
        c.execute("UPDATE video_cat SET category=? WHERE category=?", (new, old))
        c.execute("UPDATE custom_art SET key=? WHERE kind='cat' AND key=?", (new, old))
    return jsonify(ok=True)


@app.post("/api/cats/delete")
def cat_delete():
    name = _body().get("name", "")
    with db() as c:
        if not c.execute("SELECT 1 FROM video_cats WHERE name=?", (name,)).fetchone():
            abort(404)
        files = [r["file"] for r in c.execute("SELECT file FROM custom_art WHERE kind='cat' AND key=?", (name,))]
        c.execute("DELETE FROM video_cats WHERE name=?", (name,))
        c.execute("DELETE FROM video_cat WHERE category=?", (name,))
        c.execute("DELETE FROM custom_art WHERE kind='cat' AND key=?", (name,))
    for f in files:
        (CUSTOM / f).unlink(missing_ok=True)
    return jsonify(ok=True)


@app.post("/api/video/category")
def video_assign():
    d = _body()
    key, cat = d.get("key", ""), str(d.get("category", "")).strip()[:40]
    with db() as c:
        if not c.execute("SELECT 1 FROM meta WHERE key=? AND kind='video'", (key,)).fetchone():
            abort(404)
        if not cat:                                   # retour à la catégorie du dossier
            c.execute("DELETE FROM video_cat WHERE key=?", (key,))
        else:
            folder = c.execute("SELECT collection FROM meta WHERE kind='video' AND collection=? COLLATE NOCASE", (cat,)).fetchone()
            if folder:
                cat = folder["collection"]             # catégorie qui existe déjà comme dossier
            else:
                c.execute("INSERT OR IGNORE INTO video_cats(name) VALUES(?)", (cat,))
                cat = c.execute("SELECT name FROM video_cats WHERE name=?", (cat,)).fetchone()["name"]
            c.execute("INSERT OR REPLACE INTO video_cat VALUES(?,?)", (key, cat))
    return jsonify(ok=True)
