"""Dialogue avec TMDB : fiches, jaquettes, épisodes."""

import requests
from flask import jsonify, request

from .core import CACHE, CFG, app, db, status


TMDB = "https://api.themoviedb.org/3"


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
    d = tmdb(f"/{kind}/{tid}", append_to_response="credits,similar")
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
    with db() as c:
        c.execute("""UPDATE meta SET title=?, year=COALESCE(?, year), overview=?, poster=?, backdrop=?,
                     genres=?, vote=?, tmdb_id=?, locked=?, orig=?, collection=?,
                     actors=?, director=?, runtime=?, similar=? WHERE key=?""",
                  (d.get("title") or d.get("name"), int(year) if year else None, d.get("overview", ""),
                   grab(d.get("poster_path"), f"{kind}_{tid}.jpg"),
                   grab(d.get("backdrop_path"), f"{kind}_{tid}_bg.jpg", "w780"),
                   ", ".join(g["name"] for g in d.get("genres", [])), d.get("vote_average"),
                   tid, int(lock), orig, coll, actors, director, runtime, similar, key))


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
        rows = c.execute("SELECT * FROM meta WHERE tmdb_id IS NULL AND locked=0 AND kind IN ('movie', 'tv')").fetchall()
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
        rows = c.execute("SELECT key, kind, tmdb_id, locked FROM meta WHERE tmdb_id IS NOT NULL AND (orig IS NULL OR actors IS NULL)").fetchall()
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
