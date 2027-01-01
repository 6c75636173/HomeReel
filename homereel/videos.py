"""Bibliothèque « Vidéos » : clips courts (type YouTube) rangés en catégories."""
import hashlib
import os
import re
import shutil
import subprocess
from pathlib import Path

from flask import abort, jsonify, request, send_file

from .core import CFG, CUSTOM, VTHUMBS, app, db, discard, is_clip, path_of, say, under
from .media import probe
from .moves import find_moves, stat_of

VIDEO_EXT = {".mkv", ".mp4", ".avi", ".m4v", ".mov", ".webm", ".wmv", ".mpg", ".mpeg", ".ts", ".m2ts", ".mts",
             ".flv", ".divx", ".ogv", ".3gp"}


def title_of(path):
    return re.sub(r"\s+", " ", Path(path).stem.replace("_", " ")).strip()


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
        rows = {r["path"]: r for r in c.execute("SELECT i.* FROM items i JOIN meta m ON m.key=i.key WHERE m.kind='video'")}
        known = {p: r["key"] for p, r in rows.items()}
        all_items = {r["path"]: r["id"] for r in c.execute("SELECT id, path FROM items")}
        lost = [rows[p] for p in rows if p not in found and not any(under(p, g) for g in gone)]
        for old, path in find_moves(lost, [p for p in found if p not in all_items]):   # renommée ou déplacée
            c.execute("UPDATE items SET path=?, size=?, mtime=? WHERE id=?", (path, *stat_of(path), old["id"]))
            c.execute("UPDATE meta SET title=? WHERE key=?", (title_of(path), old["key"]))
            known[path] = old["key"]
            lost.remove(old)
        for r in lost:
            c.execute("DELETE FROM items WHERE id=?", (r["id"],))
        for p, i in all_items.items():   # pris pour un film avant que ce dossier soit réservé aux vidéos, et effacé du disque depuis
            if p not in rows and p not in found and is_clip(p) and not any(under(p, g) for g in gone):
                c.execute("DELETE FROM items WHERE id=?", (i,))
        for p, r in rows.items():
            if p in found and (r["size"], r["mtime"]) != stat_of(p):
                c.execute("UPDATE items SET size=?, mtime=? WHERE id=?", (*stat_of(p), r["id"]))
        for path, cat in found.items():
            if path in known:
                c.execute("UPDATE meta SET collection=? WHERE key=?", (cat, known[path]))
                continue
            key = "video:" + hashlib.sha1(path.encode()).hexdigest()[:16]
            c.execute("INSERT OR IGNORE INTO meta(key, kind, title, collection) VALUES(?,?,?,?)", (key, "video", title_of(path), cat))
            if path in all_items:
                c.execute("UPDATE items SET key=?, season=NULL, episode=NULL WHERE path=?", (key, path))
            else:
                c.execute("INSERT INTO items(path, key, season, episode, size, mtime) VALUES(?,?,NULL,NULL,?,?)", (path, key, *stat_of(path)))
        c.execute("DELETE FROM meta WHERE key NOT IN (SELECT key FROM items)")   # y compris les fiches de films prises à tort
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
        say(f"  Miniature  {title_of(src)}  →  {f}")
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
    discard(*(CUSTOM / f for f in files))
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
