"""Images personnelles (affiches, fonds, vignettes d'épisodes, miniatures de vidéos, couvertures de catégories)."""
import io
import secrets
from importlib.util import find_spec
from pathlib import Path

from flask import abort, jsonify, request, send_file

from .core import CACHE, CUSTOM, Lazy, app, db

# sans Pillow : pas d'ajout d'images, affiches servies en taille d'origine
Image, ImageOps = (Lazy("PIL.Image"), Lazy("PIL.ImageOps")) if find_spec("PIL") else (None, None)

KINDS = {"poster": 600, "backdrop": 1280, "still": 480, "vthumb": 480, "cat": 640}   # largeur maximale enregistrée
MAX_UPLOAD = 10 * 2**20


def serve_image(directory, name):
    """Sert une image, en miniature si ?w=... est demandé (miniatures gardées en cache)."""
    f = directory / Path(name).name
    if not f.exists():
        abort(404)
    w = request.args.get("w", 0, int)
    if w and Image and f.suffix.lower() in (".jpg", ".jpeg", ".png"):
        w = max(80, min(w, 800))
        thumb = CACHE / "thumbs" / f"{w}_{directory.name}_{f.stem}.jpg"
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


def art_map(c):
    """(clé, type, saison, épisode) -> chemin de l'image personnelle."""
    return {(r["key"], r["kind"], r["season"], r["episode"]): "custom/" + r["file"] for r in c.execute("SELECT * FROM custom_art")}


def purge_art():
    """Supprime les images personnelles des titres qui n'existent plus."""
    with db() as c:
        rows = c.execute("""SELECT key, kind, season, episode, file FROM custom_art
                            WHERE kind != 'cat' AND key NOT IN (SELECT key FROM meta)""").fetchall()
        for r in rows:
            c.execute("DELETE FROM custom_art WHERE key=? AND kind=? AND season=? AND episode=?", (r["key"], r["kind"], r["season"], r["episode"]))
    for r in rows:
        (CUSTOM / r["file"]).unlink(missing_ok=True)


@app.get("/custom/<name>")
def custom_image(name):
    return serve_image(CUSTOM, name)


@app.post("/api/art")
def art_upload():
    if not Image:
        return jsonify(error="Pillow n'est pas installé (python -m pip install pillow)"), 501
    kind, key = request.form.get("kind", ""), request.form.get("key", "").strip()
    season, episode = request.form.get("season", 0, int), request.form.get("episode", 0, int)
    f = request.files.get("file")
    if kind not in KINDS or not key or not f:
        abort(400)
    if kind != "cat":
        with db() as c:
            if not c.execute("SELECT 1 FROM meta WHERE key=?", (key,)).fetchone():
                abort(404)
    if kind != "still":
        season = episode = 0
    data = f.read(MAX_UPLOAD + 1)
    if len(data) > MAX_UPLOAD:
        return jsonify(error="Image trop lourde (10 Mo au maximum)"), 413
    try:
        im = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGB")
    except Exception:
        return jsonify(error="Ce fichier n'est pas une image lisible"), 400
    w = KINDS[kind]
    if im.width > w:
        im = im.resize((w, max(1, round(im.height * w / im.width))))
    CUSTOM.mkdir(exist_ok=True)
    name = secrets.token_hex(8) + ".jpg"
    im.save(CUSTOM / name, "JPEG", quality=86, optimize=True)
    with db() as c:
        old = c.execute("SELECT file FROM custom_art WHERE key=? AND kind=? AND season=? AND episode=?", (key, kind, season, episode)).fetchone()
        c.execute("INSERT OR REPLACE INTO custom_art VALUES(?,?,?,?,?)", (key, kind, season, episode, name))
    if old:
        (CUSTOM / old["file"]).unlink(missing_ok=True)
    return jsonify(file="custom/" + name)


@app.post("/api/art/remove")
def art_remove():
    d = request.get_json(force=True)
    kind, key = d.get("kind", ""), d.get("key", "")
    season, episode = (int(d.get("season") or 0), int(d.get("episode") or 0)) if kind == "still" else (0, 0)
    with db() as c:
        old = c.execute("SELECT file FROM custom_art WHERE key=? AND kind=? AND season=? AND episode=?", (key, kind, season, episode)).fetchone()
        c.execute("DELETE FROM custom_art WHERE key=? AND kind=? AND season=? AND episode=?", (key, kind, season, episode))
    if old:
        (CUSTOM / old["file"]).unlink(missing_ok=True)
    return jsonify(ok=True)
