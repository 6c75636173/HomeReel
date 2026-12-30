"""Recherche de sous-titres sur OpenSubtitles.com (il faut une clé d'API gratuite, à mettre dans les réglages)."""
from flask import abort, jsonify, request

from . import __version__
from .core import CFG, app, db, my_lang, requests
from .media import SUBS, norm_lang

API = "https://api.opensubtitles.com/api/v1"
CODES = {"fre": "fr", "eng": "en", "spa": "es", "ger": "de", "ita": "it", "jpn": "ja", "por": "pt-pt,pt-br", "rus": "ru", "kor": "ko",
         "chi": "zh-cn,zh-tw", "ara": "ar", "dut": "nl"}


def call(method, path, **kw):
    r = requests.request(method, API + path, timeout=15, headers={"Api-Key": CFG.get("opensubtitles_key", ""), "Accept": "application/json",
                                                                  "User-Agent": f"HomeReel v{__version__}"}, **kw)
    if r.status_code in (401, 403):
        raise PermissionError("Clé OpenSubtitles refusée.")
    if r.status_code in (406, 429):
        raise PermissionError("Limite de téléchargements OpenSubtitles atteinte : réessaie plus tard.")
    r.raise_for_status()
    return r.json()


@app.get("/api/subs/<int:i>")
def subs_search(i):
    if not CFG.get("opensubtitles_key"):
        return jsonify(error="Ajoute ta clé OpenSubtitles dans les réglages (gratuite sur opensubtitles.com)."), 501
    with db() as c:
        m = c.execute("SELECT i.season, i.episode, m.* FROM items i JOIN meta m ON m.key=i.key WHERE i.id=?", (i,)).fetchone() or abort(404)
    lang = norm_lang(request.args.get("lang")) or my_lang()
    q = {"languages": CODES.get(lang, "fr")}
    if m["kind"] == "tv":
        q.update(season_number=m["season"], episode_number=m["episode"])
        q.update({"parent_tmdb_id": m["tmdb_id"]} if m["tmdb_id"] else {"query": m["title"].lower()})
    else:
        q.update({"tmdb_id": m["tmdb_id"]} if m["tmdb_id"] else {"query": m["title"].lower()})
    try:
        data = call("GET", "/subtitles", params=dict(sorted(q.items()))).get("data", [])
    except PermissionError as e:
        return jsonify(error=str(e)), 502
    except (requests.RequestException, ValueError):
        return jsonify(error="OpenSubtitles est injoignable."), 502
    out = []
    for x in data[:20]:
        at = x.get("attributes") or {}
        if at.get("files"):
            out.append({"file": at["files"][0]["file_id"], "name": at.get("release") or at["files"][0].get("file_name") or "?",
                        "count": at.get("download_count") or 0, "lang": norm_lang(str(at.get("language", ""))[:2])})
    return jsonify(sorted(out, key=lambda x: -x["count"]))


@app.post("/api/subs/<int:i>")
def subs_download(i):
    d = request.get_json(force=True)
    fid, lang = int(d.get("file", 0)), norm_lang(d.get("lang"))
    if lang not in CODES:
        abort(400)
    try:
        link = call("POST", "/download", json={"file_id": fid, "sub_format": "srt"}).get("link", "")
        if not link.startswith("https://"):
            raise ValueError
        r = requests.get(link, timeout=20)
        r.raise_for_status()
    except PermissionError as e:
        return jsonify(error=str(e)), 502
    except (requests.RequestException, ValueError):
        return jsonify(error="Téléchargement impossible."), 502
    if len(r.content) > 5 * 2**20 or b"-->" not in r.content.replace(b"\0", b""):
        return jsonify(error="Ce fichier n'est pas un sous-titre lisible."), 502
    SUBS.mkdir(exist_ok=True)
    (SUBS / f"{i}_{lang}_{fid}.srt").write_bytes(r.content)
    return jsonify(ok=True)
