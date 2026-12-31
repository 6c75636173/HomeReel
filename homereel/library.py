"""Bibliothèque, affiches, badges et progression de lecture."""
import json
from pathlib import Path

from flask import abort, g, jsonify, request, send_from_directory, session

from .art import art_map, serve_image
from .core import CACHE, STATIC, app, db
from .profiles import age_filter, can_see

@app.get("/")
def index():
    return send_from_directory(STATIC, "index.html")


@app.get("/static/<path:name>")
def assets(name):
    return send_from_directory(STATIC, name, max_age=0)


@app.get("/poster/<name>")
def poster(name):
    return serve_image(CACHE, name)


HEAVY = ("overview",)   # absents de la liste allégée, lus à l'ouverture de la fiche


@app.get("/api/library")
def library():
    """Toute la bibliothèque. Avec ?lite=1 : sans les résumés ni les épisodes, pour un affichage rapide."""
    data = build(g.profile)
    if request.args.get("lite"):
        for m in data["movies"] + data["shows"]:
            for k in HEAVY:
                m.pop(k, None)
        for s in data["shows"]:
            s["files"] = " ".join(v["label"] for v in versions(s))   # la recherche regarde aussi le nom des fichiers
            s.pop("seasons")
    r = jsonify(data)
    r.headers["Cache-Control"] = "private, no-cache"
    r.add_etag()
    return r.make_conditional(request)   # rien n'a changé : réponse vide (304)


@app.get("/api/item")
def item():
    """Fiche complète d'un film ou d'une série."""
    data = build(g.profile, request.args.get("key", ""))
    found = data["movies"] + data["shows"] + data["videos"]
    return jsonify(found[0]) if found else (jsonify(error="Titre introuvable"), 404)


def versions(show):
    return [v for l in show["seasons"].values() for e in l for v in e["versions"]]


def build(p, only=None):
    where, args = age_filter(p), ()
    if only is not None:
        where, args = where + " AND m.key=?", (only,)
    one, oargs = (" WHERE key=?", (only,)) if only is not None else ("", ())
    with db() as c:
        metas = {r["key"]: dict(r) for r in c.execute(f"SELECT m.* FROM meta m WHERE {where}", args)}
        rows = c.execute(f"""SELECT i.*, p.pos, p.dur, p.seen, p.updated FROM items i JOIN meta m ON m.key=i.key
            LEFT JOIN watch p ON p.item_id=i.id AND p.profile_id=? WHERE {where} ORDER BY i.season, i.episode, i.path""",
                         (p["id"], *args)).fetchall()
        eps = {(r["key"], r["season"], r["episode"]): r for r in c.execute("SELECT * FROM episodes" + one, oargs)}
        probes = {r["item_id"]: json.loads(r["data"]) for r in c.execute(
            f"SELECT q.item_id, q.data FROM item_probe q JOIN items i ON i.id=q.item_id JOIN meta m ON m.key=i.key WHERE {where}", args)}
        arts = art_map(c)
        vcat = {r["key"]: r["category"] for r in c.execute("SELECT * FROM video_cat")}
        manual = [r["name"] for r in c.execute("SELECT name FROM video_cats")]
        intros = {r["key"]: {"start": r["start"], "end": r["end"]} for r in c.execute("SELECT * FROM intros")}
        dropped = {r["key"]: r["at"] for r in c.execute("SELECT key, at FROM dropped WHERE profile_id=?", (p["id"],))}
        badges = {}
        for r in c.execute("SELECT b.name, i.key FROM badges b JOIN badge_items i ON i.badge_id=b.id"):
            badges.setdefault(r["key"], []).append(r["name"])
    movies, shows, cont, vids = {}, {}, [], []
    for it in rows:
        m = metas[it["key"]]
        data = probes.get(it["id"])
        if m["kind"] == "video":
            data = data or {}
            vids.append({"key": it["key"], "kind": "video", "title": m["title"], "item_id": it["id"], "added": it["id"],
                         "pos": it["pos"] or 0, "seen": it["seen"] or 0, "label": Path(it["path"]).name, "ext_only": False,
                         "category": vcat.get(it["key"], m["collection"] or ""), "dur": data.get("dur") or 0,
                         "thumb": arts.get((it["key"], "vthumb", 0, 0)), "langs": None, "age": m["age_manual"], "age_manual": m["age_manual"]})
            continue
        langs = sorted({a["code"] for a in data["audio"] if a["code"]}) if data else None
        pub = {k: m[k] for k in ("key", "kind", "title", "year", "overview", "poster", "backdrop", "genres", "vote", "orig", "collection", "tmdb_id",
                                 "actors", "director", "runtime", "similar", "age_manual")}
        pub["age"] = m["age_manual"] if m["age_manual"] is not None else m["age"] if m["age"] not in (None, -1) else None
        pub["added"] = it["id"]
        pub["poster"] = arts.get((it["key"], "poster", 0, 0)) or pub["poster"]
        pub["backdrop"] = arts.get((it["key"], "backdrop", 0, 0)) or pub["backdrop"]
        pub["mine"] = {"poster": (it["key"], "poster", 0, 0) in arts, "backdrop": (it["key"], "backdrop", 0, 0) in arts}
        pub["badges"] = sorted(badges.get(it["key"], []))
        fp = Path(it["path"])
        base = {"item_id": it["id"], "pos": it["pos"] or 0, "dur": it["dur"] or 0, "seen": it["seen"] or 0, "langs": langs,
                "at": it["updated"] or "", "label": fp.parent.name if fp.name.upper() == "VIDEO_TS" else fp.name,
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
                            "overview": e["overview"] if e else "",
                            "still": arts.get((it["key"], "still", it["season"], it["episode"])) or (e["still"] if e else ""),
                            "mine_still": (it["key"], "still", it["season"], it["episode"]) in arts,
                            "versions": [base]})

    def union(items):
        known = [x["langs"] for x in items if x["langs"] is not None]
        return sorted(set().union(*known)) if known else None
    for mv in movies.values():
        mv["langs"] = union(mv["versions"])
        mv["seen"] = int(any(v["seen"] for v in mv["versions"]))
        v = max(mv["versions"], key=lambda x: x["at"])
        if v["pos"] > 30 and not v["seen"]:
            cont.append({"key": mv["key"], "item_id": v["item_id"], "pos": v["pos"], "dur": v["dur"], "at": v["at"], "next": False})
            mv["pct"] = percent(v)
    for sh in shows.values():
        sh["langs"] = union(versions(sh))
        order = [(int(n), e) for n in sorted(sh["seasons"], key=int) for e in sh["seasons"][n]]
        for _, e in order:
            e["seen"] = int(any(v["seen"] for v in e["versions"]))
        sh["total"], sh["left"] = len(order), sum(not e["seen"] for _, e in order)
        up = resume(order)
        if up:
            cont.append({"key": sh["key"], **up})
    cont = [x for x in cont if x["at"] > dropped.get(x["key"], "")]
    cont.sort(key=lambda x: x["at"], reverse=True)
    srt = lambda d: sorted(d.values(), key=lambda x: x["title"].lower())
    groups = {}
    for v in vids:
        groups.setdefault(v["category"], []).append(v)
    if p["role"] != "child":
        for name in manual:
            groups.setdefault(name, [])
    cats = [{"name": n, "count": len(vs), "cover": arts.get((n, "cat", 0, 0)), "thumb_id": vs[0]["item_id"] if vs else None,
             "manual": n in manual} for n, vs in groups.items()]
    cats.sort(key=lambda x: (x["name"] == "", x["name"].lower()))
    vids.sort(key=lambda x: x["title"].lower())
    return {"movies": srt(movies), "shows": srt(shows), "cont": cont[:20], "videos": vids, "cats": cats}


def percent(v):
    return min(100, round(v["pos"] / v["dur"] * 100)) if v["dur"] else 0


def resume(order):
    """Où en est-on dans la série ? L'épisode commencé, sinon le premier non vu après le dernier regardé."""
    last = max(((max(v["at"] for v in e["versions"]), n) for n, (_, e) in enumerate(order)), default=("", 0))
    if not last[0]:
        return None
    season, e = order[last[1]]
    v = max(e["versions"], key=lambda x: x["at"])
    if v["pos"] > 30 and not v["seen"]:
        nxt, pos, dur = False, v["pos"], v["dur"]
    elif e["seen"]:
        n = next((k for k in range(last[1] + 1, len(order)) if not order[k][1]["seen"]), None)
        if n is None:
            return None
        season, e = order[n]
        v, nxt, pos, dur = e, True, 0, 0
    else:   # à peine commencé (moins de 30 secondes) : il reste l'épisode à suivre
        nxt, pos, dur = True, 0, 0
    return {"item_id": v["item_id"], "season": season, "episode": e["episode"], "name": e["name"], "still": e["still"],
            "pos": pos, "dur": dur, "at": last[0], "next": nxt}


@app.post("/api/drop")
def drop():
    """Retire un titre de « Reprendre » jusqu'à la prochaine lecture. La progression est gardée."""
    key = (request.get_json(silent=True) or {}).get("key", "")
    with db() as c:
        c.execute("INSERT OR REPLACE INTO dropped VALUES(?,?,datetime('now'))", (session["pid"], key))
    return jsonify(ok=True)


@app.post("/api/seen-many")
def seen_many():
    """Marque toute une saison (ou une série) vue ou non vue."""
    d = request.get_json(silent=True) or {}
    s, ids = int(bool(d.get("seen", 1))), [int(x) for x in d.get("ids", [])][:5000]
    with db() as c:
        ids = [x for x in ids if (r := c.execute("SELECT key FROM items WHERE id=?", (x,)).fetchone()) and can_see(c, g.profile, r["key"])]
        c.executemany("""INSERT INTO watch VALUES(?,?,0,0,?,datetime('now')) ON CONFLICT(profile_id, item_id)
                         DO UPDATE SET seen=excluded.seen, pos=0, updated=excluded.updated""", [(session["pid"], x, s) for x in ids])
    return jsonify(ok=True)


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
                     DO UPDATE SET seen=excluded.seen, pos=0, updated=excluded.updated""", (session["pid"], i, s))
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
