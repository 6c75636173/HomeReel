"""Profils, codes, sessions et liens temporaires."""
import hashlib
import hmac
import secrets
import sqlite3
import time
from datetime import timedelta

from flask import abort, jsonify, request, session

from .core import BASE, app, db
from .media import LANGS, norm_lang


SECRET = BASE / "secret.key"


if not SECRET.exists():
    SECRET.write_text(secrets.token_hex(32))


app.secret_key = SECRET.read_text()


app.permanent_session_lifetime = timedelta(days=30)


fails = {}


PUBLIC = {"index", "static", "profiles_list", "login", "logout", "me", "assets"}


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


@app.post("/api/prefs")
def prefs():
    lang = norm_lang((request.get_json(silent=True) or {}).get("lang"))
    if lang not in LANGS:
        abort(400)
    with db() as c:
        c.execute("UPDATE profiles SET lang=? WHERE id=?", (lang, session["pid"]))
    return jsonify(ok=True)


def reset_pin(name):
    with db() as c:
        return c.execute("UPDATE profiles SET pin=NULL WHERE name=?", (name,)).rowcount
