import json, os, sqlite3, subprocess, sys, threading
from pathlib import Path

import requests
from flask import Flask, abort, jsonify, send_file, send_from_directory
from guessit import guessit

BASE = Path(__file__).parent
CFG_FILE = BASE / "config.json"
if not CFG_FILE.exists():
    sys.exit("config.json introuvable : copie config.example.json en config.json puis remplis-le.")
CFG = json.loads(CFG_FILE.read_text(encoding="utf-8"))
DB = BASE / "library.db"
CACHE = BASE / "cache"
CACHE.mkdir(exist_ok=True)
EXT = {".mkv", ".mp4", ".avi", ".m4v", ".mov", ".webm", ".wmv"}
TMDB = "https://api.themoviedb.org/3"
IMG = "https://image.tmdb.org/t/p/w500"

app = Flask(__name__)
status = {"running": False, "msg": ""}


def db():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    return c


def init():
    with db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, kind TEXT, title TEXT,
            year INTEGER, overview TEXT, poster TEXT, tried INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS items(id INTEGER PRIMARY KEY AUTOINCREMENT,
            path TEXT UNIQUE, key TEXT, season INTEGER, episode INTEGER);
        """)


def first(v):
    return v[0] if isinstance(v, list) else v


def scan_files():
    found = set()
    for folder in CFG["folders"]:
        root = Path(folder)
        if not root.exists():
            continue
        for p in root.rglob("*"):
            if p.suffix.lower() in EXT and p.is_file():
                found.add((str(p), str(p.relative_to(root))))
    with db() as c:
        known = {r["path"] for r in c.execute("SELECT path FROM items")}
        paths = {p for p, _ in found}
        for p in known - paths:
            c.execute("DELETE FROM items WHERE path=?", (p,))
        for path, rel in found:
            if path in known:
                continue
            g = guessit(rel)
            ep = first(g.get("episode"))
            is_tv = g.get("type") == "episode" and ep is not None
            title = str(first(g.get("title")) or Path(path).stem)
            year = first(g.get("year")) if not is_tv else first(g.get("year"))
            kind = "tv" if is_tv else "movie"
            key = f"{kind}:{title.lower()}:{year or ''}"
            c.execute("INSERT OR IGNORE INTO meta(key,kind,title,year) VALUES(?,?,?,?)",
                      (key, kind, title, year))
            c.execute("INSERT INTO items(path,key,season,episode) VALUES(?,?,?,?)",
                      (path, key, first(g.get("season")) or 1 if is_tv else None, ep))
        c.execute("DELETE FROM meta WHERE key NOT IN (SELECT key FROM items)")


def fetch_meta():
    api = CFG.get("tmdb_api_key", "")
    if not api or api.startswith("COLLE"):
        status["msg"] = "Clé TMDB manquante dans config.json : pas de jaquettes."
        return
    # Clé v3 (32 caractères) ou jeton v4 (long, commence par eyJ)
    headers, base = {}, {"language": "fr-FR"}
    if len(api) > 40:
        headers["Authorization"] = "Bearer " + api
    else:
        base["api_key"] = api
    with db() as c:
        c.execute("UPDATE meta SET tried=0 WHERE poster IS NULL")
        rows = c.execute("SELECT * FROM meta WHERE poster IS NULL").fetchall()
    for i, r in enumerate(rows, 1):
        status["msg"] = f"Jaquettes {i}/{len(rows)} : {r['title']}"
        params = {**base, "query": r["title"]}
        if r["year"]:
            params["year" if r["kind"] == "movie" else "first_air_date_year"] = r["year"]
        try:
            resp = requests.get(f"{TMDB}/search/{r['kind']}", params=params, headers=headers, timeout=10)
            if resp.status_code == 401:
                status["msg"] = "Clé TMDB refusée : vérifie-la dans config.json."
                return
            res = resp.json().get("results", [])
            if not res:
                with db() as c:
                    c.execute("UPDATE meta SET tried=1 WHERE key=?", (r["key"],))
                continue
            m, poster = res[0], ""
            if m.get("poster_path"):
                poster = f"{r['kind']}_{m['id']}.jpg"
                f = CACHE / poster
                if not f.exists():
                    f.write_bytes(requests.get(IMG + m["poster_path"], timeout=15).content)
            with db() as c:
                c.execute("UPDATE meta SET title=?, overview=?, poster=?, tried=1 WHERE key=?",
                          (m.get("title") or m.get("name") or r["title"], m.get("overview", ""), poster, r["key"]))
        except requests.RequestException:
            continue


def run_scan():
    if status["running"]:
        return
    status.update(running=True, msg="Analyse des fichiers…")
    try:
        scan_files()
        fetch_meta()
        if not status["msg"].startswith("Clé"):
            status["msg"] = "Terminé."
    finally:
        status["running"] = False


@app.get("/")
def index():
    return send_from_directory(BASE / "static", "index.html")


@app.get("/poster/<name>")
def poster(name):
    f = CACHE / Path(name).name
    return send_file(f) if f.exists() else abort(404)


@app.get("/api/library")
def library():
    with db() as c:
        metas = {r["key"]: dict(r) for r in c.execute("SELECT * FROM meta")}
        items = c.execute("SELECT * FROM items ORDER BY season, episode, path").fetchall()
    movies, shows = {}, {}
    for it in items:
        m = metas.get(it["key"])
        if not m:
            continue
        pub = {k: m[k] for k in ("title", "year", "overview", "poster")}
        if m["kind"] == "movie":
            movies[it["key"]] = {**pub, "item_id": it["id"]}
        else:
            s = shows.setdefault(it["key"], {**pub, "seasons": {}})
            s["seasons"].setdefault(str(it["season"]), []).append({"item_id": it["id"], "episode": it["episode"]})
    srt = lambda d: sorted(d.values(), key=lambda x: x["title"].lower())
    return jsonify(movies=srt(movies), shows=srt(shows))


def path_of(i):
    with db() as c:
        r = c.execute("SELECT path FROM items WHERE id=?", (i,)).fetchone()
    return r["path"] if r and Path(r["path"]).exists() else abort(404)


@app.get("/stream/<int:i>")
def stream(i):
    return send_file(path_of(i), conditional=True)


@app.post("/api/open/<int:i>")
def open_external(i):
    p = path_of(i)
    if sys.platform.startswith("win"):
        os.startfile(p)
    elif sys.platform == "darwin":
        subprocess.Popen(["open", p])
    else:
        subprocess.Popen(["xdg-open", p])
    return jsonify(ok=True)


@app.post("/api/scan")
def scan():
    threading.Thread(target=run_scan, daemon=True).start()
    return jsonify(ok=True)


@app.get("/api/status")
def get_status():
    return jsonify(status)


if __name__ == "__main__":
    init()
    threading.Thread(target=run_scan, daemon=True).start()
    app.run(host="127.0.0.1", port=CFG.get("port", 5000), threaded=True)
