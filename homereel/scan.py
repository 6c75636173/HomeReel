"""Scan des dossiers, classement film / série, diagnostic."""
import os
import re
import shutil
import threading
import time
from pathlib import Path

import requests
from flask import abort, jsonify, request
from guessit import guessit

from .core import CFG, app, db, first, status
from .tmdbapi import apply_tmdb, backfill_meta, fetch_episodes, fetch_meta
from .art import purge_art
from .videos import scan_videos
from .media import probe


EXT = {".mkv", ".mp4", ".avi", ".m4v", ".mov", ".webm", ".wmv", ".iso", ".mpg", ".mpeg", ".ts", ".m2ts", ".mts",
       ".flv", ".divx", ".ogv", ".3gp"}


SKIPPED_EXT = {".vob", ".rmvb", ".asf"}


AMBIGUOUS = {".ts", ".mts"}  # souvent du code TypeScript : on exige une vraie taille de film


HINT = re.compile(r"(s[eé]ries?|saisons?|seasons?|[eé]pisodes?|\btv\b)", re.I)


REPORT = {"at": "", "found": 0, "errors": [], "skipped": [], "missing": []}


def find_media():
    out, skipped = [], []
    video_roots = [Path(p) for p in CFG.get("video_folders", [])]

    def in_video_folder(path):
        for root in video_roots:
            try:
                path.relative_to(root)
                return True
            except ValueError:
                continue
        return False

    for folder in CFG["folders"]:
        root = Path(folder)
        if not root.exists():
            continue
        for d, dirs, files in os.walk(root):
            dirs[:] = [name for name in dirs if not in_video_folder(Path(d) / name)]
            for x in list(dirs):
                if x.upper() == "VIDEO_TS":  # DVD non converti : le film = le dossier parent
                    dirs.remove(x)
                    parent = Path(d)
                    rel = parent.name if parent == root else str(parent.relative_to(root))
                    out.append((str(parent / x), rel, root.name))
            for f in files:
                p, ext = Path(d) / f, Path(f).suffix.lower()
                if ext in SKIPPED_EXT:
                    skipped.append(str(p))
                elif ext in EXT:
                    try:
                        if ext in AMBIGUOUS and p.stat().st_size < 50 * 2**20:
                            continue
                    except OSError:
                        continue
                    out.append((str(p), str(p.relative_to(root)), root.name))
    return out, skipped


def add_item(c, path, rel, root_name, forced=None):
    g = guessit(rel)
    ep, season = first(g.get("episode")), first(g.get("season"))
    hinted = bool(HINT.search(f"{root_name}/{rel}"))
    is_tv = forced == "tv" or (forced is None and g.get("type") == "episode" and ep is not None
                               and (season is not None or hinted))
    if is_tv and ep is None:
        ep = 1
    title = str(first(g.get("title")) or Path(path).stem)
    year = first(g.get("year"))
    kind = "tv" if is_tv else "movie"
    key = f"{kind}:{title.lower()}:{'' if is_tv else (year or '')}"  # une série n'a pas d'année dans son identité
    c.execute("INSERT OR IGNORE INTO meta(key,kind,title,year) VALUES(?,?,?,?)", (key, kind, title, None if is_tv else year))
    c.execute("INSERT INTO items(path,key,season,episode) VALUES(?,?,?,?)",
              (path, key, (season or 1) if is_tv else None, ep if is_tv else None))


def merge_tv_keys():
    """Une série = un titre : regroupe les anciennes fiches séparées par année (1998, 1999-2000…)."""
    with db() as c:
        groups = {}
        for r in c.execute("SELECT key, tmdb_id, locked FROM meta WHERE kind='tv'"):
            groups.setdefault(r["key"].rsplit(":", 1)[0] + ":", []).append(r)
        for new, rs in groups.items():
            if len(rs) == 1 and rs[0]["key"] == new:
                continue
            olds = [r["key"] for r in rs]
            best = max(rs, key=lambda r: (r["locked"] or 0, r["tmdb_id"] is not None))["key"]
            marks = ",".join("?" * len(olds))
            for k in olds:
                if k != best:
                    c.execute("DELETE FROM meta WHERE key=?", (k,))
            c.execute("UPDATE meta SET key=?, year=NULL WHERE key=?", (new, best))
            c.execute(f"UPDATE items SET key=? WHERE key IN ({marks})", [new] + olds)
            c.execute(f"UPDATE OR IGNORE badge_items SET key=? WHERE key IN ({marks})", [new] + olds)
            c.execute(f"DELETE FROM episodes WHERE key IN ({marks})", olds)  # refaits au prochain passage


def scan_files():
    media, skipped = find_media()
    found = {p: (rel, rn) for p, rel, rn in media}
    errors = []
    gone = [str(Path(f)) for f in CFG["folders"] if not Path(f).exists()]
    if not gone:
        merge_tv_keys()
    with db() as c:
        known = {r["path"] for r in c.execute("SELECT i.path FROM items i LEFT JOIN meta m ON m.key=i.key WHERE COALESCE(m.kind, '') != 'video'")}
        over = {r["path"]: r["kind"] for r in c.execute("SELECT * FROM overrides")}
        for p in known - set(found):
            if any(p.startswith(r) for r in gone):  # disque débranché : on garde tout
                continue
            c.execute("DELETE FROM items WHERE path=?", (p,))
        for path, (rel, rn) in found.items():
            if path in known:
                continue
            try:
                add_item(c, path, rel, rn, over.get(path))
            except Exception as e:  # un fichier problématique ne bloque pas les autres
                errors.append({"path": path, "error": f"{type(e).__name__}: {e}"})
        c.execute("DELETE FROM meta WHERE key NOT IN (SELECT key FROM items)")
        c.execute("DELETE FROM episodes WHERE key NOT IN (SELECT key FROM meta)")
        c.execute("DELETE FROM watch WHERE item_id NOT IN (SELECT id FROM items)")
        c.execute("DELETE FROM item_probe WHERE item_id NOT IN (SELECT id FROM items)")
        c.execute("DELETE FROM badge_items WHERE key NOT IN (SELECT key FROM meta)")
        c.execute("DELETE FROM intros WHERE key NOT IN (SELECT key FROM meta)")
        c.execute("DELETE FROM badges WHERE id NOT IN (SELECT badge_id FROM badge_items)")
    REPORT.update(at=time.strftime("%Y-%m-%d %H:%M:%S"), found=len(found), errors=errors, skipped=skipped[:200], missing=gone)
    purge_art()


def probe_all():
    if not shutil.which("ffprobe"):
        return
    with db() as c:
        ids = [r["id"] for r in c.execute("""SELECT id FROM items WHERE id NOT IN
                                  (SELECT item_id FROM item_probe WHERE data LIKE '%"v": 3%')""")]
    for n, i in enumerate(ids, 1):
        status["msg"] = f"Analyse des pistes {n}/{len(ids)}"
        try:
            probe(i)
        except Exception:
            continue


def run_scan(fn=None):
    if status["running"]:
        return
    status.update(running=True, msg="Analyse des fichiers…")
    try:
        if fn:
            fn()
        else:
            scan_files()
            REPORT["missing"] = REPORT["missing"] + scan_videos()
            fetch_meta()
            backfill_meta()
            fetch_episodes()
            probe_all()
        if not status["msg"].startswith("Clé"):
            status["msg"] = "Terminé."
    except Exception as e:
        status["msg"] = f"Erreur de scan : {e}"
        REPORT["errors"].append({"path": "", "error": f"{type(e).__name__}: {e}"})
    finally:
        status["running"] = False


@app.post("/api/fix")
def fix():
    d = request.get_json(force=True)
    with db() as c:
        m = c.execute("SELECT kind FROM meta WHERE key=?", (d["key"],)).fetchone()
    if not m:
        abort(404)
    try:
        apply_tmdb(d["key"], m["kind"], int(d["tmdb_id"]), lock=True)
    except (PermissionError, requests.RequestException):
        return jsonify(error="TMDB injoignable"), 502
    with db() as c:
        c.execute("DELETE FROM episodes WHERE key=?", (d["key"],))
    threading.Thread(target=run_scan, args=(fetch_episodes,), daemon=True).start()
    return jsonify(ok=True)


@app.get("/api/diagnostic")
def diagnostic():
    with db() as c:
        rows = c.execute("""SELECT i.id, i.path, i.key, i.season, i.episode, m.kind, m.title, m.year, m.tmdb_id
                            FROM items i JOIN meta m ON m.key=i.key WHERE m.kind != 'video' ORDER BY m.kind, m.title, i.season, i.episode""").fetchall()
    files = [dict(r, matched=r["tmdb_id"] is not None) for r in rows]
    groups = {}
    for f in files:
        if f["kind"] == "movie":
            groups.setdefault(f["key"], []).append(f)
    dups = [{"key": k, "title": v[0]["title"], "paths": [x["path"] for x in v]} for k, v in groups.items() if len(v) > 1]
    cards = {}
    for f in files:
        if f["tmdb_id"] is not None:
            cards.setdefault((f["kind"], f["tmdb_id"]), []).append(f)
    same_card = [{"title": v[0]["title"], "files": [{"key": x["key"], "path": x["path"]} for x in v]}
                 for v in cards.values() if len({x["key"] for x in v}) > 1]
    return jsonify(report=REPORT, total=len(files), duplicates=dups, same_card=same_card,
                   unmatched=[f for f in files if not f["matched"]])


@app.post("/api/override")
def override():
    d = request.get_json(force=True)
    path, kind = d.get("path", ""), d.get("kind")
    if kind not in ("movie", "tv"):
        abort(400)
    with db() as c:
        c.execute("INSERT OR REPLACE INTO overrides VALUES(?,?)", (path, kind))
        c.execute("DELETE FROM items WHERE path=?", (path,))
    threading.Thread(target=run_scan, daemon=True).start()
    return jsonify(ok=True)


@app.post("/api/scan")
def start_scan():
    threading.Thread(target=run_scan, daemon=True).start()
    return jsonify(ok=True)


@app.get("/api/status")
def get_status():
    return jsonify(status)
