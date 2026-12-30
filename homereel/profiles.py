"""Profils, rôles, codes, sessions et liens temporaires."""
import hashlib
import hmac
import io
import re
import secrets
import sqlite3
import time
from datetime import timedelta
from urllib.parse import urlsplit

from flask import abort, g, jsonify, request, session

from .art import Image, ImageOps, serve_image
from .core import BASE, CUSTOM, app, db
from .media import LANGS, norm_lang


SECRET = BASE / "secret.key"


if not SECRET.exists():
    SECRET.write_text(secrets.token_hex(32))


app.secret_key = SECRET.read_text()


app.permanent_session_lifetime = timedelta(days=30)


fails = {}


PUBLIC = {"index", "static", "profiles_list", "login", "logout", "me", "assets", "avatar", "hello", "desktop_show"}


# Ce qui modifie la bibliothèque commune est réservé aux administrateurs.
ADMIN = {"fix", "override", "start_scan", "art_upload", "art_remove", "badge_add", "badge_remove", "cat_create", "cat_rename",
         "cat_delete", "video_assign", "diagnostic", "search", "set_age", "profile_update", "settings_get", "settings_set",
         "browse", "tmdb_test", "desktop_get", "desktop_set"}
NOT_CHILD = {"intro_set", "subs_search", "subs_download"}
LOCAL = {"settings_get", "settings_set", "browse", "tmdb_test", "desktop_get", "desktop_set", "desktop_quit"}   # chemins du PC, programme lancé : seulement depuis ce PC
AGES = (0, 10, 12, 16, 18)


def hash_pin(pin, salt=None):
    salt = salt or secrets.token_hex(8)
    return salt + "$" + hashlib.pbkdf2_hmac("sha256", pin.encode(), salt.encode(), 100_000).hex()


def local():
    """La page est-elle ouverte sur le PC qui héberge HomeReel ? (le nom d'hôte est vérifié aussi : un site piégé ne passe pas)"""
    host = urlsplit("//" + request.host).hostname
    return request.remote_addr in ("127.0.0.1", "::1") and host in ("127.0.0.1", "localhost", "::1")


def sign(i, exp):
    return hmac.new(app.secret_key.encode(), f"{i}:{exp}".encode(), "sha256").hexdigest()[:32]


def age_filter(p):
    """Condition SQL (sur meta m) des titres visibles par ce profil. Un titre sans âge connu est caché aux enfants."""
    return f"COALESCE(m.age_manual, m.age, -1) BETWEEN 0 AND {int(p['max_age'] or 0)}" if p["role"] == "child" else "1"


def can_see(c, p, key):
    return p["role"] != "child" or bool(c.execute(f"SELECT 1 FROM meta m WHERE m.key=? AND {age_filter(p)}", (key,)).fetchone())


@app.get("/api/link/<int:i>")
def link(i):
    """Lien temporaire (6 h) pour ouvrir un film dans un lecteur externe, qui n'a pas ta session."""
    exp = int(time.time()) + 6 * 3600
    return jsonify(k=f"{exp}.{sign(i, exp)}")


def deny(msg, code=403):
    return jsonify(error=msg), code


@app.before_request
def guard():
    ep = request.endpoint
    origin = request.headers.get("Origin")
    if request.method not in ("GET", "HEAD", "OPTIONS") and origin and urlsplit(origin).netloc != request.host:
        return deny("Requête refusée : elle vient d'un autre site.")
    if ep is None or ep in PUBLIC:
        return
    k = request.args.get("k", "")
    if ep == "stream" and "." in k:  # lien signé pour un lecteur externe
        exp, sig = k.split(".", 1)
        if exp.isdigit() and int(exp) > time.time() and hmac.compare_digest(sig, sign(request.view_args["i"], exp)):
            return
    with db() as c:
        if ep == "profile_create":   # le premier profil, puis seulement depuis ce PC
            return None if local() or not c.execute("SELECT 1 FROM profiles").fetchone() else deny("auth", 401)
        p = c.execute("SELECT * FROM profiles WHERE id=?", (session.get("pid"),)).fetchone()
        if not p:
            return deny("auth", 401)
        g.profile = p
        if ep in ADMIN and p["role"] != "admin":
            return deny("Réservé à un profil administrateur.")
        if ep in NOT_CHILD and p["role"] == "child":
            return deny("Non disponible pour un profil enfant.")
        if ep in LOCAL and not local():
            return deny("Les réglages se changent depuis le PC qui héberge HomeReel.")
        i = (request.view_args or {}).get("i")
        if i is not None and p["role"] == "child":
            r = c.execute("SELECT key FROM items WHERE id=?", (i,)).fetchone()
            if not r or not can_see(c, p, r["key"]):
                return deny("Ce titre n'est pas disponible pour ce profil.")


def public(r):
    return {"id": r["id"], "name": r["name"], "pin": bool(r["pin"]), "role": r["role"] or "user", "max_age": r["max_age"],
            "avatar": r["avatar"], "color": r["color"]}


@app.get("/api/profiles")
def profiles_list():
    with db() as c:
        return jsonify([public(r) for r in c.execute("SELECT * FROM profiles ORDER BY id")])


@app.get("/api/me")
def me():
    with db() as c:
        r = c.execute("SELECT * FROM profiles WHERE id=?", (session.get("pid"),)).fetchone()
    return jsonify({**public(r), "lang": r["lang"], "local": local()} if r else None)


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
            cur = c.execute("INSERT INTO profiles(name, pin, role) VALUES(?,?,?)",
                            (name, hash_pin(pin) if pin else None, "admin" if first_one else "user"))
            new = cur.lastrowid
            if first_one:  # reprend la progression de la version précédente
                c.execute("INSERT OR IGNORE INTO watch SELECT ?, item_id, pos, dur, seen, updated FROM progress", (new,))
    except sqlite3.IntegrityError:
        return jsonify(error="Ce nom existe déjà"), 409
    if not session.get("pid"):
        session.permanent = True
        session["pid"] = new
    return jsonify(ok=True)


@app.post("/api/profiles/<int:pid>")
def profile_update(pid):
    """Rôle et âge limite d'un profil (administrateur)."""
    d = request.get_json(force=True)
    role, age = d.get("role"), d.get("max_age", 10)
    if role not in ("admin", "user", "child") or age not in AGES:
        abort(400)
    with db() as c:
        if role != "admin" and not c.execute("SELECT 1 FROM profiles WHERE role='admin' AND id!=?", (pid,)).fetchone():
            return jsonify(error="Il faut garder au moins un administrateur."), 409
        if not c.execute("UPDATE profiles SET role=?, max_age=? WHERE id=?", (role, age, pid)).rowcount:
            abort(404)
    return jsonify(ok=True)


@app.delete("/api/profiles/<int:pid>")
def profile_delete(pid):
    p = g.profile
    if p["id"] != pid and p["role"] != "admin":
        abort(403)
    if p["role"] == "child":
        abort(403)
    with db() as c:
        others = c.execute("SELECT COUNT(*) FROM profiles WHERE id!=?", (pid,)).fetchone()[0]
        if others and not c.execute("SELECT 1 FROM profiles WHERE role='admin' AND id!=?", (pid,)).fetchone():
            return jsonify(error="C'est le seul administrateur : donne d'abord ce rôle à un autre profil."), 409
        r = c.execute("SELECT avatar FROM profiles WHERE id=?", (pid,)).fetchone()
        for table, col in (("profiles", "id"), ("watch", "profile_id"), ("dropped", "profile_id")):
            c.execute(f"DELETE FROM {table} WHERE {col}=?", (pid,))
    if r and r["avatar"]:
        (CUSTOM / r["avatar"]).unlink(missing_ok=True)
    if p["id"] == pid:
        session.clear()
    return jsonify(ok=True)


@app.post("/api/prefs")
def prefs():
    d = request.get_json(silent=True) or {}
    with db() as c:
        if "lang" in d:
            lang = norm_lang(d["lang"])
            if lang not in LANGS:
                abort(400)
            c.execute("UPDATE profiles SET lang=? WHERE id=?", (lang, session["pid"]))
        if "color" in d:
            if not re.fullmatch(r"#[0-9a-f]{6}", str(d["color"])):
                abort(400)
            c.execute("UPDATE profiles SET color=? WHERE id=?", (d["color"], session["pid"]))
        if "pin" in d:
            old = g.profile["pin"]
            if old and not hmac.compare_digest(hash_pin(str(d.get("old", "")), old.split("$")[0]), old):
                return jsonify(error="Code actuel incorrect"), 403
            pin = str(d["pin"] or "").strip()
            c.execute("UPDATE profiles SET pin=? WHERE id=?", (hash_pin(pin) if pin else None, session["pid"]))
    return jsonify(ok=True)


@app.get("/avatar/<name>")
def avatar(name):
    with db() as c:   # adresse publique (écran des profils) : elle ne sert que les avatars
        if not c.execute("SELECT 1 FROM profiles WHERE avatar=?", (name,)).fetchone():
            abort(404)
    return serve_image(CUSTOM, name)


@app.post("/api/avatar")
def avatar_set():
    f, name = request.files.get("file"), None
    if f:
        if not Image:
            return jsonify(error="Pillow n'est pas installé"), 501
        try:
            im = ImageOps.fit(ImageOps.exif_transpose(Image.open(io.BytesIO(f.read()))).convert("RGB"), (256, 256))
        except Exception:
            return jsonify(error="Ce fichier n'est pas une image lisible"), 400
        CUSTOM.mkdir(exist_ok=True)
        name = "avatar_" + secrets.token_hex(8) + ".jpg"
        im.save(CUSTOM / name, "JPEG", quality=88)
    old = g.profile["avatar"]
    with db() as c:
        c.execute("UPDATE profiles SET avatar=? WHERE id=?", (name, session["pid"]))
    if old:
        (CUSTOM / old).unlink(missing_ok=True)
    return jsonify(avatar=name)


def reset_pin(name):
    with db() as c:
        return c.execute("UPDATE profiles SET pin=NULL WHERE name=?", (name,)).rowcount
