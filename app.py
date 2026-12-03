import hmac, json, os, re, shutil, sqlite3, subprocess, sys, threading, webbrowser
from pathlib import Path

import requests
from flask import Flask, Response, abort, jsonify, request, send_file, send_from_directory
from guessit import guessit

FROZEN = getattr(sys, "frozen", False)
BASE = Path(sys.executable).parent if FROZEN else Path(__file__).parent
STATIC = Path(getattr(sys, "_MEIPASS", BASE)) / "static"
CFG_FILE = BASE / "config.json"
if not CFG_FILE.exists():
    sys.exit("config.json introuvable : copie config.example.json en config.json puis remplis-le.")
CFG = json.loads(CFG_FILE.read_text(encoding="utf-8"))
DB = BASE / "homereel.db"
CACHE = BASE / "cache"
CACHE.mkdir(exist_ok=True)
EXT = {".mkv", ".mp4", ".avi", ".m4v", ".mov", ".webm", ".wmv", ".iso"}
TMDB = "https://api.themoviedb.org/3"

app = Flask(__name__)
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
        """)


def first(v):
    return v[0] if isinstance(v, list) else v


# ---------- TMDB ----------
def tmdb(path, **params):
    api = CFG.get("tmdb_api_key", "")
    headers, p = {}, {"language": "fr-FR", **params}
    if len(api) > 40:  # jeton v4
        headers["Authorization"] = "Bearer " + api
    else:
        p["api_key"] = api
    r = requests.get(TMDB + path, params=p, headers=headers, timeout=10)
    if r.status_code == 401:
        raise PermissionError
    r.raise_for_status()
    return r.json()


def grab(path, name, size="w500"):
    if not path:
        return ""
    f = CACHE / name
    if not f.exists():
        f.write_bytes(requests.get(f"https://image.tmdb.org/t/p/{size}{path}", timeout=15).content)
    return name


def apply_tmdb(key, kind, tid, lock=False):
    d = tmdb(f"/{kind}/{tid}")
    year = (d.get("release_date") or d.get("first_air_date") or "")[:4]
    with db() as c:
        c.execute("""UPDATE meta SET title=?, year=COALESCE(?, year), overview=?, poster=?, backdrop=?,
                     genres=?, vote=?, tmdb_id=?, locked=? WHERE key=?""",
                  (d.get("title") or d.get("name"), int(year) if year else None, d.get("overview", ""),
                   grab(d.get("poster_path"), f"{kind}_{tid}.jpg"),
                   grab(d.get("backdrop_path"), f"{kind}_{tid}_bg.jpg", "w780"),
                   ", ".join(g["name"] for g in d.get("genres", [])), d.get("vote_average"),
                   tid, int(lock), key))


def key_ok():
    k = CFG.get("tmdb_api_key", "")
    if not k or k.startswith("COLLE"):
        status["msg"] = "Clé TMDB manquante dans config.json : pas de jaquettes."
        return False
    return True


def fetch_meta():
    if not key_ok():
        return
    with db() as c:
        rows = c.execute("SELECT * FROM meta WHERE tmdb_id IS NULL AND locked=0").fetchall()
    for i, r in enumerate(rows, 1):
        status["msg"] = f"Jaquettes {i}/{len(rows)} : {r['title']}"
        params = {"query": r["title"]}
        if r["year"]:
            params["year" if r["kind"] == "movie" else "first_air_date_year"] = r["year"]
        try:
            res = tmdb(f"/search/{r['kind']}", **params).get("results", [])
            if res:
                apply_tmdb(r["key"], r["kind"], res[0]["id"])
        except PermissionError:
            status["msg"] = "Clé TMDB refusée : vérifie-la dans config.json."
            return
        except requests.RequestException:
            continue


def fetch_episodes():
    if not key_ok():
        return
    with db() as c:
        todo = c.execute("""SELECT DISTINCT m.key, m.tmdb_id, i.season FROM meta m JOIN items i ON i.key=m.key
            WHERE m.kind='tv' AND m.tmdb_id IS NOT NULL AND NOT EXISTS
            (SELECT 1 FROM episodes e WHERE e.key=m.key AND e.season=i.season)""").fetchall()
    for i, r in enumerate(todo, 1):
        status["msg"] = f"Épisodes {i}/{len(todo)}"
        try:
            d = tmdb(f"/tv/{r['tmdb_id']}/season/{r['season']}")
            rows = []
            for e in d.get("episodes", []):
                still = grab(e.get("still_path"), f"ep_{r['tmdb_id']}_{r['season']}_{e['episode_number']}.jpg", "w300")
                rows.append((r["key"], r["season"], e["episode_number"], e.get("name", ""), e.get("overview", ""), still))
            with db() as c:
                c.executemany("INSERT OR REPLACE INTO episodes VALUES(?,?,?,?,?,?)", rows)
        except (PermissionError, requests.RequestException):
            continue


# ---------- Scan ----------
def find_media():
    out = []
    for folder in CFG["folders"]:
        root = Path(folder)
        if not root.exists():
            continue
        for d, dirs, files in os.walk(root):
            for x in list(dirs):
                if x.upper() == "VIDEO_TS":  # DVD non converti : le film = le dossier parent
                    dirs.remove(x)
                    parent = Path(d)
                    rel = parent.name if parent == root else str(parent.relative_to(root))
                    out.append((str(parent / x), rel))
            for f in files:
                if Path(f).suffix.lower() in EXT:
                    p = Path(d) / f
                    out.append((str(p), str(p.relative_to(root))))
    return out


def scan_files():
    found = dict(find_media())
    with db() as c:
        known = {r["path"] for r in c.execute("SELECT path FROM items")}
        for p in known - set(found):
            c.execute("DELETE FROM items WHERE path=?", (p,))
        for path, rel in found.items():
            if path in known:
                continue
            g = guessit(rel)
            ep = first(g.get("episode"))
            is_tv = g.get("type") == "episode" and ep is not None
            title = str(first(g.get("title")) or Path(path).stem)
            year = first(g.get("year"))
            kind = "tv" if is_tv else "movie"
            key = f"{kind}:{title.lower()}:{year or ''}"
            c.execute("INSERT OR IGNORE INTO meta(key,kind,title,year) VALUES(?,?,?,?)", (key, kind, title, year))
            season = (first(g.get("season")) or 1) if is_tv else None
            c.execute("INSERT INTO items(path,key,season,episode) VALUES(?,?,?,?)", (path, key, season, ep))
        c.execute("DELETE FROM meta WHERE key NOT IN (SELECT key FROM items)")
        c.execute("DELETE FROM episodes WHERE key NOT IN (SELECT key FROM meta)")
        c.execute("DELETE FROM progress WHERE item_id NOT IN (SELECT id FROM items)")


def run_scan(fn=None):
    if status["running"]:
        return
    status.update(running=True, msg="Analyse des fichiers…")
    try:
        if fn:
            fn()
        else:
            scan_files()
            fetch_meta()
            fetch_episodes()
        if not status["msg"].startswith("Clé"):
            status["msg"] = "Terminé."
    finally:
        status["running"] = False


# ---------- Sécurité réseau ----------
@app.before_request
def guard():
    pw = CFG.get("password")
    if pw:
        a = request.authorization
        if not a or not hmac.compare_digest(a.password or "", pw):
            return Response("Mot de passe requis", 401, {"WWW-Authenticate": 'Basic realm="HomeReel"'})


# ---------- Routes ----------
@app.get("/")
def index():
    return send_from_directory(STATIC, "index.html")


@app.get("/poster/<name>")
def poster(name):
    f = CACHE / Path(name).name
    return send_file(f) if f.exists() else abort(404)


@app.get("/api/library")
def library():
    with db() as c:
        metas = {r["key"]: dict(r) for r in c.execute("SELECT * FROM meta")}
        rows = c.execute("""SELECT i.*, p.pos, p.dur, p.seen, p.updated FROM items i
            LEFT JOIN progress p ON p.item_id=i.id ORDER BY i.season, i.episode, i.path""").fetchall()
        eps = {(r["key"], r["season"], r["episode"]): r for r in c.execute("SELECT * FROM episodes")}
    movies, shows, cont = {}, {}, []
    for it in rows:
        m = metas.get(it["key"])
        if not m:
            continue
        pub = {k: m[k] for k in ("key", "title", "year", "overview", "poster", "backdrop", "genres", "vote")}
        pub["added"] = it["id"]
        base = {"item_id": it["id"], "pos": it["pos"] or 0, "seen": it["seen"] or 0,
                "ext_only": it["path"].lower().endswith((".iso", "video_ts"))}
        if m["kind"] == "movie":
            movies[it["key"]] = {**pub, **base}
        else:
            s = shows.setdefault(it["key"], {**pub, "seasons": {}})
            s["added"] = max(s["added"], it["id"])
            e = eps.get((it["key"], it["season"], it["episode"]))
            s["seasons"].setdefault(str(it["season"]), []).append(
                {**base, "episode": it["episode"], "name": e["name"] if e else "",
                 "overview": e["overview"] if e else "", "still": e["still"] if e else ""})
        if base["pos"] > 30 and not base["seen"]:
            cont.append({"key": it["key"], "item_id": it["id"], "pos": base["pos"], "dur": it["dur"] or 0,
                         "at": it["updated"] or ""})
    cont.sort(key=lambda x: x["at"], reverse=True)
    srt = lambda d: sorted(d.values(), key=lambda x: x["title"].lower())
    return jsonify(movies=srt(movies), shows=srt(shows), cont=cont[:12])


def path_of(i):
    with db() as c:
        r = c.execute("SELECT path FROM items WHERE id=?", (i,)).fetchone()
    return r["path"] if r and Path(r["path"]).exists() else abort(404)


@app.get("/stream/<int:i>")
def stream(i):
    return send_file(path_of(i), conditional=True)


@app.get("/transcode/<int:i>")
def transcode(i):
    ff = shutil.which("ffmpeg")
    if not ff:
        abort(404)
    proc = subprocess.Popen([ff, "-loglevel", "error", "-i", path_of(i), "-c:v", "libx264", "-preset", "veryfast",
                             "-crf", "23", "-c:a", "aac", "-ac", "2", "-movflags",
                             "frag_keyframe+empty_moov+default_base_moof", "-f", "mp4", "pipe:1"],
                            stdout=subprocess.PIPE)

    def gen():
        try:
            while chunk := proc.stdout.read(1 << 16):
                yield chunk
        finally:
            proc.kill()
    return Response(gen(), mimetype="video/mp4")


def srt_files(i):
    p = Path(path_of(i))
    if p.is_dir() or p.suffix.lower() == ".iso":
        return []
    return sorted(f for f in p.parent.iterdir() if f.suffix.lower() == ".srt" and f.stem.startswith(p.stem))


@app.get("/api/subs/<int:i>")
def subs(i):
    p = Path(path_of(i))
    return jsonify([{"label": f.stem[len(p.stem):].strip(". _-") or "Sous-titres", "url": f"/sub/{i}/{n}"}
                    for n, f in enumerate(srt_files(i))])


@app.get("/sub/<int:i>/<int:n>")
def sub(i, n):
    raw = srt_files(i)[n].read_bytes()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1252", errors="replace")
    return Response("WEBVTT\n\n" + re.sub(r"(\d+:\d+:\d+),(\d+)", r"\1.\2", text), mimetype="text/vtt")


@app.post("/api/open/<int:i>")
def open_external(i):
    if request.remote_addr not in ("127.0.0.1", "::1"):
        abort(403)
    p, vlc = path_of(i), CFG.get("vlc_path")
    if vlc:
        subprocess.Popen([vlc, p])
    elif sys.platform.startswith("win"):
        os.startfile(p)
    elif sys.platform == "darwin":
        subprocess.Popen(["open", p])
    else:
        subprocess.Popen(["xdg-open", p])
    return jsonify(ok=True)


@app.post("/api/progress/<int:i>")
def progress(i):
    d = request.get_json(silent=True) or {}
    pos, dur = float(d.get("pos", 0)), float(d.get("dur", 0))
    seen = int(d.get("seen", 0) or (dur > 0 and pos / dur > 0.92))
    with db() as c:
        c.execute("""INSERT INTO progress VALUES(?,?,?,?,datetime('now')) ON CONFLICT(item_id) DO UPDATE SET
                     pos=excluded.pos, dur=excluded.dur, seen=MAX(progress.seen, excluded.seen),
                     updated=excluded.updated""", (i, 0 if seen else pos, dur, seen))
    return jsonify(ok=True)


@app.post("/api/seen/<int:i>")
def set_seen(i):
    s = int((request.get_json(silent=True) or {}).get("seen", 1))
    with db() as c:
        c.execute("""INSERT INTO progress VALUES(?,0,0,?,datetime('now')) ON CONFLICT(item_id)
                     DO UPDATE SET seen=excluded.seen, pos=0""", (i, s))
    return jsonify(ok=True)


@app.get("/api/search")
def search():
    kind = "tv" if request.args.get("kind") == "tv" else "movie"
    try:
        res = tmdb(f"/search/{kind}", query=request.args.get("q", "")).get("results", [])[:12]
    except (PermissionError, requests.RequestException):
        return jsonify(error="Recherche TMDB impossible (clé ou connexion)."), 502
    return jsonify([{"id": r["id"], "title": r.get("title") or r.get("name"),
                     "year": (r.get("release_date") or r.get("first_air_date") or "")[:4],
                     "poster": r.get("poster_path")} for r in res])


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


@app.post("/api/scan")
def scan():
    threading.Thread(target=run_scan, daemon=True).start()
    return jsonify(ok=True)


@app.get("/api/status")
def get_status():
    return jsonify(status)


if __name__ == "__main__":
    init()
    host, port = CFG.get("host", "127.0.0.1"), CFG.get("port", 5000)
    if host != "127.0.0.1" and not CFG.get("password"):
        sys.exit("Pour ouvrir HomeReel au réseau, définis un « password » dans config.json.")
    threading.Thread(target=run_scan, daemon=True).start()
    if CFG.get("open_browser", True):
        threading.Timer(1.2, lambda: webbrowser.open(f"http://127.0.0.1:{port}")).start()
    app.run(host=host, port=port, threaded=True)
