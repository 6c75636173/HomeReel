import hashlib, hmac, json, os, re, secrets, shutil, sqlite3, subprocess, sys, threading, time, webbrowser
from datetime import timedelta
from pathlib import Path

import requests
from flask import Flask, Response, abort, jsonify, request, send_file, send_from_directory, session
from guessit import guessit

FROZEN = getattr(sys, "frozen", False)
BASE = Path(os.environ.get("HOMEREEL_HOME") or (Path(sys.executable).parent if FROZEN else Path(__file__).parent))
STATIC = Path(getattr(sys, "_MEIPASS", Path(__file__).parent)) / "static"
CFG_FILE = BASE / "config.json"
if not CFG_FILE.exists():
    sys.exit("config.json introuvable : copie config.example.json en config.json puis remplis-le.")
CFG = json.loads(CFG_FILE.read_text(encoding="utf-8"))
DB = BASE / "homereel.db"
CACHE = BASE / "cache"
CACHE.mkdir(exist_ok=True)
EXT = {".mkv", ".mp4", ".avi", ".m4v", ".mov", ".webm", ".wmv", ".iso", ".mpg", ".mpeg", ".ts", ".m2ts", ".mts",
       ".flv", ".divx", ".ogv", ".3gp"}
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
        CREATE TABLE IF NOT EXISTS profiles(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT UNIQUE, pin TEXT);
        CREATE TABLE IF NOT EXISTS watch(profile_id INTEGER, item_id INTEGER, pos REAL, dur REAL,
            seen INTEGER DEFAULT 0, updated TEXT, PRIMARY KEY(profile_id, item_id));
        CREATE TABLE IF NOT EXISTS item_probe(item_id INTEGER PRIMARY KEY, mtime REAL, size INTEGER, data TEXT);
        CREATE TABLE IF NOT EXISTS overrides(path TEXT PRIMARY KEY, kind TEXT);
        CREATE TABLE IF NOT EXISTS badges(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT UNIQUE COLLATE NOCASE);
        CREATE TABLE IF NOT EXISTS badge_items(badge_id INTEGER, key TEXT, PRIMARY KEY(badge_id, key));
        """)
        for stmt in ("ALTER TABLE profiles ADD COLUMN lang TEXT DEFAULT 'fre'",
                     "ALTER TABLE meta ADD COLUMN orig TEXT", "ALTER TABLE meta ADD COLUMN collection TEXT"):
            try:
                c.execute(stmt)
            except sqlite3.OperationalError:
                pass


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
    orig = d.get("original_title") or d.get("original_name") or ""
    coll = (d.get("belongs_to_collection") or {}).get("name") or ""
    with db() as c:
        c.execute("""UPDATE meta SET title=?, year=COALESCE(?, year), overview=?, poster=?, backdrop=?,
                     genres=?, vote=?, tmdb_id=?, locked=?, orig=?, collection=? WHERE key=?""",
                  (d.get("title") or d.get("name"), int(year) if year else None, d.get("overview", ""),
                   grab(d.get("poster_path"), f"{kind}_{tid}.jpg"),
                   grab(d.get("backdrop_path"), f"{kind}_{tid}_bg.jpg", "w780"),
                   ", ".join(g["name"] for g in d.get("genres", [])), d.get("vote_average"),
                   tid, int(lock), orig, coll, key))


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
            if not res and "year" in params:  # année du fichier erronée : on réessaie sans
                params.pop("year")
                res = tmdb(f"/search/{r['kind']}", **params).get("results", [])
            if res:
                apply_tmdb(r["key"], r["kind"], res[0]["id"])
        except PermissionError:
            status["msg"] = "Clé TMDB refusée : vérifie-la dans config.json."
            return
        except (requests.RequestException, KeyError, ValueError):
            continue


def backfill_meta():
    """Complète les fiches enregistrées avant l'arrivée des badges (titre original, saga TMDB)."""
    if not key_ok():
        return
    with db() as c:
        rows = c.execute("SELECT key, kind, tmdb_id, locked FROM meta WHERE tmdb_id IS NOT NULL AND orig IS NULL").fetchall()
    for i, r in enumerate(rows, 1):
        status["msg"] = f"Mise à jour des fiches {i}/{len(rows)}"
        try:
            apply_tmdb(r["key"], r["kind"], r["tmdb_id"], bool(r["locked"]))
        except PermissionError:
            return
        except (requests.RequestException, KeyError, ValueError):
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
SKIPPED_EXT = {".vob", ".rmvb", ".asf"}
AMBIGUOUS = {".ts", ".mts"}  # souvent du code TypeScript : on exige une vraie taille de film
HINT = re.compile(r"(s[eé]ries?|saisons?|seasons?|[eé]pisodes?|\btv\b)", re.I)
REPORT = {"at": "", "found": 0, "errors": [], "skipped": [], "missing": []}


def find_media():
    out, skipped = [], []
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
        known = {r["path"] for r in c.execute("SELECT path FROM items")}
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
        c.execute("DELETE FROM badges WHERE id NOT IN (SELECT badge_id FROM badge_items)")
    REPORT.update(at=time.strftime("%Y-%m-%d %H:%M:%S"), found=len(found), errors=errors, skipped=skipped[:200], missing=gone)


def probe_all():
    if not shutil.which("ffprobe"):
        return
    with db() as c:
        ids = [r["id"] for r in c.execute("""SELECT id FROM items WHERE id NOT IN
                                  (SELECT item_id FROM item_probe WHERE data LIKE '%"v": 2%')""")]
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


# ---------- Profils et session ----------
SECRET = BASE / "secret.key"
if not SECRET.exists():
    SECRET.write_text(secrets.token_hex(32))
app.secret_key = SECRET.read_text()
app.permanent_session_lifetime = timedelta(days=30)
fails = {}
PUBLIC = {"index", "static", "profiles_list", "login", "logout", "me"}


def hash_pin(pin, salt=None):
    salt = salt or secrets.token_hex(8)
    return salt + "$" + hashlib.pbkdf2_hmac("sha256", pin.encode(), salt.encode(), 100_000).hex()


def local():
    return request.remote_addr in ("127.0.0.1", "::1")


def sign(i, exp):
    return hmac.new(app.secret_key.encode(), f"{i}:{exp}".encode(), "sha256").hexdigest()[:32]


@app.get("/api/link/<int:i>")
def link(i):
    """Lien temporaire (6 h) pour ouvrir un film dans un lecteur externe, qui n'a pas ta session."""
    exp = int(time.time()) + 6 * 3600
    return jsonify(k=f"{exp}.{sign(i, exp)}")


@app.before_request
def guard():
    ep = request.endpoint
    if ep is None or ep in PUBLIC:
        return
    k = request.args.get("k", "")
    if ep == "stream" and "." in k:  # lien signé pour un lecteur externe
        exp, sig = k.split(".", 1)
        if exp.isdigit() and int(exp) > time.time() and hmac.compare_digest(sig, sign(request.view_args["i"], exp)):
            return
    with db() as c:
        if ep == "profile_create" and (local() or session.get("pid") or not c.execute("SELECT 1 FROM profiles").fetchone()):
            return
        if session.get("pid") and c.execute("SELECT 1 FROM profiles WHERE id=?", (session["pid"],)).fetchone():
            return
    return jsonify(error="auth"), 401


@app.get("/api/profiles")
def profiles_list():
    with db() as c:
        return jsonify([{"id": r["id"], "name": r["name"], "pin": bool(r["pin"])}
                        for r in c.execute("SELECT * FROM profiles ORDER BY id")])


@app.get("/api/me")
def me():
    with db() as c:
        r = c.execute("SELECT id, name, lang FROM profiles WHERE id=?", (session.get("pid"),)).fetchone()
    return jsonify({**dict(r), "local": local()} if r else None)


@app.post("/api/login")
def login():
    d = request.get_json(silent=True) or {}
    ip = request.remote_addr
    n, until = fails.get(ip, (0, 0))
    if until > time.time():
        return jsonify(error="Trop d'essais : réessaie dans 30 secondes."), 429
    with db() as c:
        r = c.execute("SELECT * FROM profiles WHERE id=?", (d.get("id"),)).fetchone()
    if not r:
        return jsonify(error="Profil inconnu"), 404
    if r["pin"] and not hmac.compare_digest(hash_pin(str(d.get("pin", "")), r["pin"].split("$")[0]), r["pin"]):
        fails[ip] = (0, time.time() + 30) if n + 1 >= 5 else (n + 1, 0)
        return jsonify(error="Code incorrect"), 403
    fails.pop(ip, None)
    session.permanent = True
    session["pid"] = r["id"]
    return jsonify(ok=True)


@app.post("/api/logout")
def logout():
    session.clear()
    return jsonify(ok=True)


@app.post("/api/profiles")
def profile_create():
    d = request.get_json(silent=True) or {}
    name, pin = str(d.get("name", "")).strip()[:24], str(d.get("pin", "")).strip()
    if not name:
        return jsonify(error="Nom requis"), 400
    try:
        with db() as c:
            first_one = not c.execute("SELECT 1 FROM profiles").fetchone()
            cur = c.execute("INSERT INTO profiles(name, pin) VALUES(?,?)", (name, hash_pin(pin) if pin else None))
            if first_one:  # reprend la progression de la version précédente
                c.execute("INSERT OR IGNORE INTO watch SELECT ?, item_id, pos, dur, seen, updated FROM progress", (cur.lastrowid,))
    except sqlite3.IntegrityError:
        return jsonify(error="Ce nom existe déjà"), 409
    if not session.get("pid"):
        session.permanent = True
        session["pid"] = cur.lastrowid
    return jsonify(ok=True)


@app.delete("/api/profiles/<int:i>")
def profile_delete(i):
    if session.get("pid") != i:
        abort(403)
    with db() as c:
        c.execute("DELETE FROM profiles WHERE id=?", (i,))
        c.execute("DELETE FROM watch WHERE profile_id=?", (i,))
    session.clear()
    return jsonify(ok=True)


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
            LEFT JOIN watch p ON p.item_id=i.id AND p.profile_id=? ORDER BY i.season, i.episode, i.path""",
                         (session["pid"],)).fetchall()
        eps = {(r["key"], r["season"], r["episode"]): r for r in c.execute("SELECT * FROM episodes")}
        probes = {r["item_id"]: r["data"] for r in c.execute("SELECT item_id, data FROM item_probe")}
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
        pub = {k: m[k] for k in ("key", "title", "year", "overview", "poster", "backdrop", "genres", "vote", "orig", "collection")}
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
            s = shows.setdefault(it["key"], {**pub, "seasons": {}})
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


def path_of(i):
    with db() as c:
        r = c.execute("SELECT path FROM items WHERE id=?", (i,)).fetchone()
    return r["path"] if r and Path(r["path"]).exists() else abort(404)


@app.get("/stream/<int:i>")
def stream(i):
    return send_file(path_of(i), conditional=True)


PROBE = {}
LANG_ALIASES = {"fr": "fre", "fra": "fre", "en": "eng", "de": "ger", "deu": "ger", "es": "spa", "it": "ita",
                "ja": "jpn", "pt": "por", "ru": "rus", "ko": "kor", "zh": "chi", "zho": "chi", "ar": "ara",
                "nl": "dut", "nld": "dut"}
LANGS = {"fre": "Français", "eng": "Anglais", "spa": "Espagnol", "ger": "Allemand", "ita": "Italien",
         "jpn": "Japonais", "por": "Portugais", "rus": "Russe", "kor": "Coréen", "chi": "Chinois",
         "ara": "Arabe", "dut": "Néerlandais"}
CODECS = {"ac3": "AC3", "eac3": "E-AC3", "dts": "DTS", "truehd": "TrueHD", "aac": "AAC", "mp3": "MP3",
          "opus": "Opus", "flac": "FLAC", "vorbis": "Vorbis"}
CHANS = {1: "Mono", 2: "Stéréo", 6: "5.1", 8: "7.1"}
WEB_AUDIO = {"aac", "mp3", "opus", "vorbis", "flac"}
TEXT_SUBS = {"subrip", "ass", "ssa", "mov_text", "webvtt", "text"}


def norm_lang(code):
    code = (code or "").lower()
    return "" if code == "und" else LANG_ALIASES.get(code, code)


def parse_probe(d):
    """Transforme la sortie JSON de ffprobe en pistes audio / sous-titres exploitables."""
    r = {"v": 2, "ok": True, "dur": float(d.get("format", {}).get("duration") or 0), "vok": False,
         "vcopy": False, "audio": [], "subs": []}
    na = ns = 0
    vdone = False
    for st in d.get("streams", []):
        t, c = st.get("codec_type"), st.get("codec_name", "")
        tags, disp = st.get("tags") or {}, st.get("disposition") or {}
        code = norm_lang(tags.get("language"))
        lang = LANGS.get(code) or code.upper() or "Inconnu"
        title = f" · {tags['title']}" if tags.get("title") else ""
        if t == "video" and not vdone:
            vdone = True
            r["vcopy"] = c == "h264" and st.get("pix_fmt") == "yuv420p"
            r["vok"] = r["vcopy"] or c in ("vp9", "av1")
        elif t == "audio":
            r["audio"].append({"n": na, "code": code, "codec": c, "default": bool(disp.get("default")), "web": c in WEB_AUDIO,
                               "label": f"{lang} · {CODECS.get(c, c.upper())} {CHANS.get(st.get('channels'), '')}".strip() + title})
            na += 1
        elif t == "subtitle":
            if c in TEXT_SUBS:
                r["subs"].append({"n": ns, "code": code, "forced": bool(disp.get("forced")),
                                  "label": lang + (" (forcé)" if disp.get("forced") else "") + title})
            ns += 1
    return r


def probe(i):
    """Pistes du fichier via ffprobe, gardées en base (relues seulement si le fichier change)."""
    if i in PROBE:
        return PROBE[i]
    p = path_of(i)
    r = {"ok": False, "dur": 0, "vok": False, "vcopy": False, "audio": [], "subs": []}
    if Path(p).is_file():
        st = os.stat(p)
        with db() as c:
            row = c.execute("SELECT * FROM item_probe WHERE item_id=?", (i,)).fetchone()
        fp = shutil.which("ffprobe")
        cached = json.loads(row["data"]) if row and row["mtime"] == st.st_mtime and row["size"] == st.st_size else None
        if cached and (cached.get("v") == 2 or not fp):
            r = cached
        elif fp:
            try:
                d = json.loads(subprocess.run([fp, "-v", "error", "-print_format", "json", "-show_streams",
                                               "-show_format", p], capture_output=True, timeout=60).stdout)
                r = parse_probe(d)
                with db() as c:
                    c.execute("INSERT OR REPLACE INTO item_probe VALUES(?,?,?,?)",
                              (i, st.st_mtime, st.st_size, json.dumps(r)))
            except (subprocess.SubprocessError, ValueError):
                pass
    PROBE[i] = r
    return r


def my_lang():
    with db() as c:
        r = c.execute("SELECT lang FROM profiles WHERE id=?", (session.get("pid"),)).fetchone()
    return (r["lang"] if r and r["lang"] else "fre")


def sub_code(name):
    for tok in re.split(r"[ ._\-\[\]()]+", name.lower()):
        if tok in ("french", "francais", "français", "vf", "vff", "vfq"):
            return "fre"
        c = norm_lang(tok)
        if c in LANGS:
            return c
    return ""


def ext_subs(i):
    p = Path(path_of(i))
    if p.is_dir() or p.suffix.lower() == ".iso":
        return []
    return sorted(f for f in p.parent.iterdir() if f.suffix.lower() == ".srt" and f.stem.startswith(p.stem))


@app.get("/api/tracks/<int:i>")
def tracks(i):
    r, p = probe(i), Path(path_of(i))
    lang = my_lang()
    subs = []
    for n, f in enumerate(ext_subs(i)):
        label = f.stem[len(p.stem):].strip(". _-") or "Sous-titres"
        subs.append({"label": label, "url": f"/sub/{i}/ext/{n}", "code": sub_code(label),
                     "forced": "forc" in label.lower()})
    subs += [{"label": x["label"] + " (intégré)", "url": f"/sub/{i}/emb/{x['n']}", "code": x["code"],
              "forced": x["forced"]} for x in r["subs"]]
    a = r["audio"]
    want_audio = next((x["n"] for x in a if x["code"] == lang), None)
    want_sub = None
    if a and want_audio is None:
        want_sub = next((k for k, x in enumerate(subs) if x["code"] == lang and not x["forced"]), None)
    return jsonify(ok=r["ok"], ff=bool(shutil.which("ffmpeg")), dur=r["dur"], vok=r["vok"], audio=a, subs=subs,
                   default=next((x["n"] for x in a if x["default"]), 0),
                   container=p.suffix.lower() in (".mp4", ".m4v", ".mov", ".webm", ".mkv"),
                   want_audio=want_audio, want_sub=want_sub, missing=bool(a) and want_audio is None,
                   lang_name=LANGS.get(lang, lang).lower())


@app.get("/transcode/<int:i>")
def transcode(i):
    ff = shutil.which("ffmpeg")
    if not ff:
        abort(404)
    r = probe(i)
    a, t = request.args.get("a", 0, int), request.args.get("t", 0, float)
    cmd = [ff, "-loglevel", "error"] + (["-ss", str(t)] if t > 0 else [])
    cmd += ["-i", path_of(i), "-map", "0:v:0", "-map", f"0:a:{a}?"]
    cmd += ["-c:v", "copy"] if r["vcopy"] else ["-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p"]
    cmd += ["-c:a", "aac", "-b:a", "192k"] + (["-ac", "2"] if request.args.get("mix") == "stereo" else [])
    cmd += ["-movflags", "frag_keyframe+empty_moov+default_base_moof", "-f", "mp4", "pipe:1"]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE)

    def gen():
        try:
            while chunk := proc.stdout.read(1 << 16):
                yield chunk
        finally:
            proc.kill()
    return Response(gen(), mimetype="video/mp4")


def shift(vtt, t):
    """Décale les sous-titres de t secondes (lecture reprise en milieu de film)."""
    if not t:
        return vtt

    def f(m):
        ms = max(0, round((int(m[1]) * 3600 + int(m[2]) * 60 + int(m[3]) + int(m[4]) / 1000 - t) * 1000))
        return "%02d:%02d:%02d.%03d" % (ms // 3600000, ms // 60000 % 60, ms // 1000 % 60, ms % 1000)
    return re.sub(r"(\d+):(\d+):(\d+)\.(\d{3})", f, vtt)


@app.get("/sub/<int:i>/<kind>/<int:n>")
def sub(i, kind, n):
    if kind == "ext":
        raw = ext_subs(i)[n].read_bytes()
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = raw.decode("cp1252", errors="replace")
        vtt = "WEBVTT\n\n" + re.sub(r"(\d+:\d+:\d+),(\d+)", r"\1.\2", text)
    else:
        f = CACHE / f"sub_{i}_{n}.vtt"
        if not f.exists():
            ff = shutil.which("ffmpeg") or abort(404)
            out = subprocess.run([ff, "-loglevel", "error", "-i", path_of(i), "-map", f"0:s:{n}", "-f", "webvtt", "pipe:1"],
                                 capture_output=True).stdout
            if not out:
                abort(500)
            f.write_bytes(out)
        vtt = f.read_text(encoding="utf-8", errors="replace")
    return Response(shift(vtt, request.args.get("t", 0, float)), mimetype="text/vtt")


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


@app.post("/api/prefs")
def prefs():
    lang = norm_lang((request.get_json(silent=True) or {}).get("lang"))
    if lang not in LANGS:
        abort(400)
    with db() as c:
        c.execute("UPDATE profiles SET lang=? WHERE id=?", (lang, session["pid"]))
    return jsonify(ok=True)


@app.get("/api/diagnostic")
def diagnostic():
    with db() as c:
        rows = c.execute("""SELECT i.id, i.path, i.key, i.season, i.episode, m.kind, m.title, m.year, m.tmdb_id
                            FROM items i JOIN meta m ON m.key=i.key ORDER BY m.kind, m.title, i.season, i.episode""").fetchall()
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
def scan():
    threading.Thread(target=run_scan, daemon=True).start()
    return jsonify(ok=True)


@app.get("/api/status")
def get_status():
    return jsonify(status)


def reset_pin(name):
    with db() as c:
        return c.execute("UPDATE profiles SET pin=NULL WHERE name=?", (name,)).rowcount


if __name__ == "__main__":
    init()
    if len(sys.argv) == 3 and sys.argv[1] == "reset-pin":
        print("Code supprimé." if reset_pin(sys.argv[2]) else "Profil introuvable.")
        sys.exit()
    host, port = CFG.get("host", "127.0.0.1"), CFG.get("port", 5000)
    if host != "127.0.0.1":
        print("HomeReel est ouvert au réseau local : donne un code à tes profils.")
    threading.Thread(target=run_scan, daemon=True).start()
    if CFG.get("open_browser", True):
        threading.Timer(1.2, lambda: webbrowser.open(f"http://127.0.0.1:{port}")).start()
    app.run(host=host, port=port, threaded=True)
