"""Dialogue avec TMDB : fiches, jaquettes, épisodes."""
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from flask import jsonify, request

from .core import AGAIN, CACHE, CFG, app, db, discard, requests, say, status


TMDB = "https://api.themoviedb.org/3"


def tmdb(path, **params):
    api = CFG.get("tmdb_api_key", "")
    headers, p = {}, {"language": "fr-FR", **params}
    if len(api) > 40:  # jeton v4
        headers["Authorization"] = "Bearer " + api
    else:
        p["api_key"] = api
    for _ in range(3):
        r = requests.get(TMDB + path, params=p, headers=headers, timeout=10)
        if r.status_code != 429:
            break
        time.sleep(min(10, int(r.headers.get("Retry-After") or 1)))   # TMDB demande de ralentir
    if r.status_code == 401:
        raise PermissionError
    r.raise_for_status()
    return r.json()


def is_image(data):
    return data[:3] == b"\xff\xd8\xff" or data[:4] == b"\x89PNG" or (data[:4] == b"RIFF" and data[8:12] == b"WEBP")


DOWNLOADS, _COUNT = {"images": 0}, threading.Lock()   # images téléchargées depuis le lancement
FAILED = set()   # images déjà annoncées en échec pendant ce passage : une ligne chacune suffit


def _fail(name, text):
    if name not in FAILED:
        FAILED.add(name)
        say(f"  Échec      {text}")


def grab(path, name, size="w500", what=""):
    """Télécharge une image, et l'annonce dans le terminal avec son chemin (`what` : ce que c'est).
    Renvoie "" si TMDB n'en a pas, None si le téléchargement a échoué (à retenter)."""
    if not path:
        return ""
    f = CACHE / name
    if not f.exists():
        try:
            r = requests.get(f"https://image.tmdb.org/t/p/{size}{path}", timeout=15)
        except requests.RequestException:
            return _fail(name, f"{what or name}  (pas de réponse, nouvel essai au prochain passage)")
        if r.status_code != 200 or not is_image(r.content):
            return _fail(name, f"{what or name}  (réponse {r.status_code}, nouvel essai au prochain passage)")
        tmp = f.with_name(f"{name}.{threading.get_ident()}.tmp")
        try:
            tmp.write_bytes(r.content)
            os.replace(tmp, f)
        except OSError as e:   # disque plein, dossier protégé… ou la même image arrivée au même instant pour un autre fichier
            discard(tmp)
            if f.exists():
                return name
            return _fail(name, f"{what or name}  (écriture impossible dans {CACHE} : {e.strerror})")
        with _COUNT:
            DOWNLOADS["images"] += 1
        say(f"  {what or name}  →  {f}")
    return name


def check_images():
    """Oublie les images à redemander : celles dont le fichier a disparu (cache vidé), et les pages d'erreur
    enregistrées comme images par les versions précédentes."""
    good, bad = set(), []
    for f in CACHE.glob("*.jpg"):
        with open(f, "rb") as h:
            if is_image(h.read(12)):
                good.add(f.name)
            else:
                bad.append(f)
    with db() as c:
        for col in ("poster", "backdrop"):
            rows = c.execute(f"SELECT key, {col} AS file FROM meta WHERE {col} > ''").fetchall()
            c.executemany(f"UPDATE meta SET {col}=NULL WHERE key=?", [(r["key"],) for r in rows if r["file"] not in good])
        rows = c.execute("SELECT key, season, episode, still FROM episodes WHERE still > ''").fetchall()
        c.executemany("UPDATE episodes SET still=NULL WHERE key=? AND season=? AND episode=?",
                      [tuple(r)[:3] for r in rows if r["still"] not in good])
    discard(*bad)


CERTS = {"U": 0, "TP": 0, "TOUS PUBLICS": 0, "G": 0, "TV-Y": 0, "TV-G": 0, "TV-Y7": 10, "PG": 10, "TV-PG": 10, "PG-13": 12, "TV-14": 12,
         "R": 16, "TV-MA": 16, "NC-17": 18}


def age_of(d):
    """Âge conseillé d'après TMDB : classification française, sinon américaine. -1 : inconnue."""
    found = {}
    for r in (d.get("release_dates") or {}).get("results", []):
        found[r.get("iso_3166_1")] = next((x["certification"] for x in r.get("release_dates", []) if x.get("certification")), "")
    for r in (d.get("content_ratings") or {}).get("results", []):
        found[r.get("iso_3166_1")] = r.get("rating") or ""
    for country in ("FR", "US"):
        v = str(found.get(country) or "").strip().upper().lstrip("-")
        if v in CERTS:
            return CERTS[v]
        if v.isdigit() and int(v) <= 18:
            return min(a for a in (0, 10, 12, 16, 18) if a >= int(v))
    return -1


def apply_tmdb(key, kind, tid, lock=False):
    d = tmdb(f"/{kind}/{tid}", append_to_response="credits,similar," + ("release_dates" if kind == "movie" else "content_ratings"))
    year = (d.get("release_date") or d.get("first_air_date") or "")[:4]
    orig = d.get("original_title") or d.get("original_name") or ""
    coll = (d.get("belongs_to_collection") or {}).get("name") or ""
    credits = d.get("credits") or {}
    actors = ", ".join(p["name"] for p in (credits.get("cast") or [])[:12])
    if kind == "movie":
        director = ", ".join(p["name"] for p in credits.get("crew") or [] if p.get("job") == "Director")
    else:
        director = ", ".join(p["name"] for p in d.get("created_by") or [])
    runtime = d.get("runtime") or (d.get("episode_run_time") or [None])[0]
    similar = ",".join(str(x["id"]) for x in (d.get("similar") or {}).get("results", [])[:20])
    title = f"{d.get('title') or d.get('name')}{f' ({year})' if year else ''}"
    poster = grab(d.get("poster_path"), f"{kind}_{tid}.jpg", what=f"Affiche    {title}")
    backdrop = grab(d.get("backdrop_path"), f"{kind}_{tid}_bg.jpg", "w780", what=f"Fond       {title}")
    with db() as c:
        c.execute("""UPDATE meta SET title=?, year=COALESCE(?, year), overview=?, poster=?, backdrop=?,
                     genres=?, vote=?, tmdb_id=?, locked=?, orig=?, collection=?,
                     actors=?, director=?, runtime=?, similar=?, age=? WHERE key=?""",
                  (d.get("title") or d.get("name"), int(year) if year else None, d.get("overview", ""), poster, backdrop,
                   ", ".join(g["name"] for g in d.get("genres", [])), d.get("vote_average"),
                   tid, int(lock), orig, coll, actors, director, runtime, similar, age_of(d), key))


def key_ok():
    k = CFG.get("tmdb_api_key", "")
    if not k or k.startswith("COLLE"):
        status["msg"] = "Clé TMDB manquante dans les réglages : pas de jaquettes."
        return False
    return True


def fetch_meta():
    if not key_ok():
        return
    with db() as c:
        rows = c.execute("SELECT * FROM meta WHERE tmdb_id IS NULL AND locked=0 AND kind IN ('movie', 'tv')").fetchall()
    def one(r):
        params = {"query": r["title"]}
        if r["year"]:
            params["year" if r["kind"] == "movie" else "first_air_date_year"] = r["year"]
        res = tmdb(f"/search/{r['kind']}", **params).get("results", [])
        if not res and "year" in params:  # année du fichier erronée : on réessaie sans
            params.pop("year")
            res = tmdb(f"/search/{r['kind']}", **params).get("results", [])
        if res:
            apply_tmdb(r["key"], r["kind"], res[0]["id"])
    in_parallel(one, rows, lambda n, r: f"Jaquettes {n}/{len(rows)} : {r['title']}")


def in_parallel(fn, rows, label):
    """Traite les fiches à plusieurs (6 à la fois). S'arrête si la clé TMDB est refusée."""
    refused, done, lock = threading.Event(), [0], threading.Lock()

    def work(r):
        if refused.is_set() or AGAIN.is_set():
            return
        with lock:
            done[0] += 1
            status["msg"] = label(done[0], r)
        try:
            fn(r)
        except PermissionError:
            refused.set()
        except (requests.RequestException, KeyError, ValueError):
            pass
    with ThreadPoolExecutor(6) as pool:
        list(pool.map(work, rows))
    if refused.is_set():
        status["msg"] = "Clé TMDB refusée : vérifie-la dans les réglages."


def backfill_meta():
    """Complète les fiches enregistrées par une version plus ancienne, et retente les images qui avaient échoué."""
    if not key_ok():
        return
    with db() as c:
        rows = c.execute("""SELECT key, kind, tmdb_id, locked FROM meta WHERE tmdb_id IS NOT NULL
                            AND (orig IS NULL OR actors IS NULL OR age IS NULL OR poster IS NULL OR backdrop IS NULL)""").fetchall()
    in_parallel(lambda r: apply_tmdb(r["key"], r["kind"], r["tmdb_id"], bool(r["locked"])), rows,
                lambda n, r: f"Mise à jour des fiches {n}/{len(rows)}")


def fetch_episodes():
    if not key_ok():
        return
    with db() as c:
        todo = c.execute("""SELECT DISTINCT m.key, m.title, m.tmdb_id, i.season FROM meta m JOIN items i ON i.key=m.key
            WHERE m.kind='tv' AND m.tmdb_id IS NOT NULL
            AND (NOT EXISTS (SELECT 1 FROM episodes e WHERE e.key=m.key AND e.season=i.season)
                 OR EXISTS (SELECT 1 FROM episodes e WHERE e.key=m.key AND e.season=i.season AND e.still IS NULL))""").fetchall()

    def one(r):
        d = tmdb(f"/tv/{r['tmdb_id']}/season/{r['season']}")
        rows = []
        for e in d.get("episodes", []):
            still = grab(e.get("still_path"), f"ep_{r['tmdb_id']}_{r['season']}_{e['episode_number']}.jpg", "w300",
                         what=f"Épisode    {r['title']} S{r['season']:02d}E{e['episode_number']:02d}")   # None : image à redemander
            rows.append((r["key"], r["season"], e["episode_number"], e.get("name", ""), e.get("overview", ""), still))
        with db() as c:
            c.executemany("INSERT OR REPLACE INTO episodes VALUES(?,?,?,?,?,?)", rows)
    in_parallel(one, todo, lambda n, r: f"Épisodes {n}/{len(todo)}")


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


@app.post("/api/age")
def set_age():
    """Âge conseillé choisi à la main (prioritaire sur TMDB) ; sans valeur, on revient à celui de TMDB."""
    d = request.get_json(force=True)
    age = d.get("age")
    with db() as c:
        c.execute("UPDATE meta SET age_manual=? WHERE key=?", (int(age) if age not in (None, "") else None, d.get("key", "")))
    return jsonify(ok=True)
