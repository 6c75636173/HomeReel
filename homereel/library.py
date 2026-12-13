"""Bibliothèque, affiches, badges et progression de lecture."""
import json
from pathlib import Path

from flask import abort, jsonify, request, send_file, send_from_directory, session

from .core import CACHE, STATIC, app, db

try:
    from PIL import Image
except ImportError:  # sans Pillow, les affiches sont servies en taille d'origine
    Image = None


@app.get("/")
def index():
    return send_from_directory(STATIC, "index.html")


@app.get("/static/<path:name>")
def assets(name):
    return send_from_directory(STATIC, name, max_age=0)


@app.get("/poster/<name>")
def poster(name):
    f = CACHE / Path(name).name
    if not f.exists():
        abort(404)
    w = request.args.get("w", 0, int)
    if w and Image and f.suffix.lower() in (".jpg", ".jpeg", ".png"):
        w = max(80, min(w, 800))
        thumb = CACHE / "thumbs" / f"{w}_{f.stem}.jpg"
        if not thumb.exists():
            try:
                thumb.parent.mkdir(exist_ok=True)
                with Image.open(f) as im:
                    im.thumbnail((w, w * 3))
                    im.convert("RGB").save(thumb, "JPEG", quality=82, optimize=True)
            except Exception:
                return send_file(f, max_age=86400)
        f = thumb
    return send_file(f, max_age=86400)


@app.get("/api/library")
def library():
    with db() as c:
        metas = {r["key"]: dict(r) for r in c.execute("SELECT * FROM meta")}
        rows = c.execute("""SELECT i.*, p.pos, p.dur, p.seen, p.updated FROM items i
            LEFT JOIN watch p ON p.item_id=i.id AND p.profile_id=? ORDER BY i.season, i.episode, i.path""",
                         (session["pid"],)).fetchall()
        eps = {(r["key"], r["season"], r["episode"]): r for r in c.execute("SELECT * FROM episodes")}
        probes = {r["item_id"]: r["data"] for r in c.execute("SELECT item_id, data FROM item_probe")}
        intros = {r["key"]: {"start": r["start"], "end": r["end"]} for r in c.execute("SELECT * FROM intros")}
        badges = {}
        for r in c.execute("SELECT b.name, i.key FROM badges b JOIN badge_items i ON i.badge_id=b.id"):
            badges.setdefault(r["key"], []).append(r["name"])
    movies, shows, cont = {}, {}, []
    for it in rows:
        m = metas.get(it["key"])
        if not m:
            continue
        langs = None
        if it["id"] in probes:
            langs = sorted({a["code"] for a in json.loads(probes[it["id"]])["audio"] if a["code"]})
        pub = {k: m[k] for k in ("key", "title", "year", "overview", "poster", "backdrop", "genres", "vote", "orig", "collection", "tmdb_id",
                                                  "actors", "director", "runtime", "similar")}
        pub["added"] = it["id"]
        pub["badges"] = sorted(badges.get(it["key"], []))
        fp = Path(it["path"])
        base = {"item_id": it["id"], "pos": it["pos"] or 0, "seen": it["seen"] or 0, "langs": langs,
                "label": fp.parent.name if fp.name.upper() == "VIDEO_TS" else fp.name,
                "ext_only": it["path"].lower().endswith((".iso", "video_ts"))}
        if m["kind"] == "movie":
            if it["key"] in movies:
                movies[it["key"]]["versions"].append(base)
            else:
                movies[it["key"]] = {**pub, **base, "versions": [base]}
        else:
            s = shows.setdefault(it["key"], {**pub, "seasons": {}, "intro": intros.get(it["key"])})
            s["added"] = max(s["added"], it["id"])
            e = eps.get((it["key"], it["season"], it["episode"]))
            lst = s["seasons"].setdefault(str(it["season"]), [])
            twin = next((x for x in lst if x["episode"] == it["episode"]), None)
            if twin:  # même épisode en plusieurs fichiers : une seule ligne, plusieurs versions
                twin["versions"].append(base)
            else:
                lst.append({**base, "episode": it["episode"], "name": e["name"] if e else "",
                            "overview": e["overview"] if e else "", "still": e["still"] if e else "",
                            "versions": [base]})
        if base["pos"] > 30 and not base["seen"]:
            cont.append({"key": it["key"], "item_id": it["id"], "pos": base["pos"], "dur": it["dur"] or 0,
                         "at": it["updated"] or ""})

    def union(items):
        known = [x["langs"] for x in items if x["langs"] is not None]
        return sorted(set().union(*known)) if known else None
    for mv in movies.values():
        mv["langs"] = union(mv["versions"])
    for sh in shows.values():
        sh["langs"] = union([v for l in sh["seasons"].values() for e in l for v in e["versions"]])
    cont.sort(key=lambda x: x["at"], reverse=True)
    srt = lambda d: sorted(d.values(), key=lambda x: x["title"].lower())
    return jsonify(movies=srt(movies), shows=srt(shows), cont=cont[:12])


@app.post("/api/progress/<int:i>")
def progress(i):
    d = request.get_json(silent=True) or {}
    pos, dur = float(d.get("pos", 0)), float(d.get("dur", 0))
    seen = int(d.get("seen", 0) or (dur > 0 and pos / dur > 0.92))
    with db() as c:
        c.execute("""INSERT INTO watch VALUES(?,?,?,?,?,datetime('now')) ON CONFLICT(profile_id, item_id) DO UPDATE SET
                     pos=excluded.pos, dur=excluded.dur, seen=MAX(watch.seen, excluded.seen),
                     updated=excluded.updated""", (session["pid"], i, 0 if seen else pos, dur, seen))
    return jsonify(ok=True)


@app.post("/api/seen/<int:i>")
def set_seen(i):
    s = int((request.get_json(silent=True) or {}).get("seen", 1))
    with db() as c:
        c.execute("""INSERT INTO watch VALUES(?,?,0,0,?,datetime('now')) ON CONFLICT(profile_id, item_id)
                     DO UPDATE SET seen=excluded.seen, pos=0""", (session["pid"], i, s))
    return jsonify(ok=True)


@app.post("/api/intro")
def intro_set():
    d = request.get_json(force=True)
    key = d.get("key", "")
    with db() as c:
        try:
            start, end = float(d["start"]), float(d["end"])
        except (KeyError, TypeError, ValueError):
            c.execute("DELETE FROM intros WHERE key=?", (key,))  # sans valeurs : on efface
            return jsonify(ok=True)
        if not 0 <= start < end:
            abort(400)
        c.execute("INSERT OR REPLACE INTO intros VALUES(?,?,?)", (key, start, end))
    return jsonify(ok=True)


@app.post("/api/badges")
def badge_add():
    d = request.get_json(force=True)
    name, keys = str(d.get("name", "")).strip()[:40], d.get("keys", [])
    if not name or not isinstance(keys, list):
        abort(400)
    with db() as c:
        c.execute("INSERT OR IGNORE INTO badges(name) VALUES(?)", (name,))
        bid = c.execute("SELECT id FROM badges WHERE name=?", (name,)).fetchone()["id"]
        c.executemany("INSERT OR IGNORE INTO badge_items VALUES(?,?)", [(bid, k) for k in keys if isinstance(k, str)])
    return jsonify(ok=True)


@app.post("/api/badges/remove")
def badge_remove():
    d = request.get_json(force=True)
    with db() as c:
        row = c.execute("SELECT id FROM badges WHERE name=?", (d.get("name", ""),)).fetchone()
        if row:
            c.execute("DELETE FROM badge_items WHERE badge_id=? AND key=?", (row["id"], d.get("key", "")))
            c.execute("DELETE FROM badges WHERE id NOT IN (SELECT badge_id FROM badge_items)")
    return jsonify(ok=True)
