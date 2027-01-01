"""Page Réglages : tout config.json, sans l'éditer à la main (depuis le PC qui héberge HomeReel)."""
import os
import re
import shutil
import string
import sys
import threading
from pathlib import Path

from flask import jsonify, request

from . import core, tmdbapi, watcher
from .core import CFG, app, is_clip, requests, save_cfg, under
from .hls import ENCODERS, encoder
from .scan import run_scan

SECRETS = ("tmdb_api_key", "opensubtitles_key")
CLIPS = re.compile(r"(mes[ _-])?(vid[eé]os?|clips?)", re.I)
CINEMA = re.compile(r"(mes[ _-])?(films?|movies?|cin[eé]ma|s[eé]ries?([ _-]tv)?|tv([ _-]shows?)?|shows?|anim[eé]s?|dessins[ _-]anim[eé]s|documentaires?)", re.I)


def clips_in_films():
    """Un dossier « Videos » analysé comme des films : ses clips prendraient l'affiche des films du même nom.
    Renvoie son chemin, pour proposer de le réserver à l'onglet Vidéos. Un dossier qui contient lui-même des films n'est pas concerné."""
    def subs(p):
        try:
            with os.scandir(p) as l:
                return [Path(x.path) for x in l if x.is_dir()]
        except OSError:
            return []
    for f in CFG["folders"]:
        for p in (Path(f), *subs(Path(f))):
            if CLIPS.fullmatch(p.name) and not is_clip(p) and not any(CINEMA.fullmatch(x.name) for x in subs(p)):
                return p.as_posix()
    return ""


@app.get("/api/settings")
def settings_get():
    out = {k: CFG.get(k) for k in core.DEFAULTS if k not in SECRETS}
    key = CFG.get("tmdb_api_key", "")
    return jsonify(**out, has_tmdb=bool(key) and not key.startswith("COLLE"), has_subs=bool(CFG.get("opensubtitles_key")), error=core.CFG_ERROR,
                   ffmpeg=bool(shutil.which("ffmpeg") and shutil.which("ffprobe")), using=encoder(),
                   absent=[f for f in [*CFG["folders"], *CFG["video_folders"]] if not Path(f).is_dir()], clips=clips_in_films())


def clean(d):
    """Vérifie les valeurs reçues. Renvoie (réglages, erreur)."""
    out = {}
    for k in ("folders", "video_folders"):
        if k in d:
            if not isinstance(d[k], list):
                return None, "Liste de dossiers invalide."
            out[k] = list(dict.fromkeys(str(Path(str(f).strip())).replace("\\", "/") for f in d[k] if str(f).strip()))
    if "folders" in out or "video_folders" in out:   # un dossier de vidéos n'est jamais aussi un dossier de films
        clips = out.get("video_folders", CFG["video_folders"])
        out["folders"] = [f for f in out.get("folders", CFG["folders"]) if not any(under(f, v) for v in clips)]
    for k, lo, hi in (("port", 1, 65535), ("backups_keep", 1, 100), ("max_transcodes", 1, 10)):
        if k in d:
            try:
                out[k] = int(d[k])
            except (TypeError, ValueError):
                return None, f"« {d[k]} » n'est pas un nombre."
            if not lo <= out[k] <= hi:
                return None, f"La valeur {out[k]} doit être entre {lo} et {hi}."
    for k in ("open_browser", "watch_folders"):
        if k in d:
            out[k] = bool(d[k])
    if "host" in d:
        if d["host"] not in ("127.0.0.1", "0.0.0.0"):
            return None, "Adresse invalide."
        out["host"] = d["host"]
    if "encoder" in d:
        if d["encoder"] != "auto" and d["encoder"] not in ENCODERS:
            return None, "Encodeur inconnu."
        out["encoder"] = d["encoder"]
    if "on_close" in d:
        if d["on_close"] not in ("auto", "tray", "quit"):
            return None, "Choix inconnu."
        out["on_close"] = d["on_close"]
    if "vlc_path" in d:
        out["vlc_path"] = str(d["vlc_path"]).strip().strip('"')
        if out["vlc_path"] and not Path(out["vlc_path"]).is_file():
            return None, "Le chemin du lecteur est introuvable."
    for k in SECRETS:   # vide = on garde la clé actuelle
        if str(d.get(k) or "").strip():
            out[k] = str(d[k]).strip()
    return out, None


@app.post("/api/settings")
def settings_set():
    new, err = clean(request.get_json(force=True))
    if err:
        return jsonify(error=err), 400
    restart = any(k in new and new[k] != CFG.get(k) for k in ("host", "port"))
    rescan = any(k in new and new[k] != CFG.get(k) for k in ("folders", "video_folders", "tmdb_api_key"))
    save_cfg(new)
    watcher.restart()
    if rescan:
        threading.Thread(target=run_scan, daemon=True).start()
    return jsonify(ok=True, restart=restart, scan=rescan)


@app.post("/api/tmdb-test")
def tmdb_test():
    key, old = str((request.get_json(silent=True) or {}).get("key") or "").strip(), CFG.get("tmdb_api_key", "")
    try:
        if key:
            CFG["tmdb_api_key"] = key
        tmdbapi.tmdb("/configuration")
        return jsonify(ok=True)
    except PermissionError:
        return jsonify(error="Clé refusée par TMDB."), 400
    except requests.RequestException:
        return jsonify(error="TMDB est injoignable."), 502
    finally:
        CFG["tmdb_api_key"] = old


@app.get("/api/browse")
def browse():
    """Sous-dossiers d'un dossier, pour en choisir un sans taper le chemin."""
    path = request.args.get("path", "")
    if not path:
        roots = [f"{x}:/" for x in string.ascii_uppercase if os.path.exists(f"{x}:/")] if sys.platform.startswith("win") else ["/"]
        return jsonify(path="", parent=None, dirs=[{"name": r, "path": r} for r in [*roots, Path.home().as_posix()]])
    p = Path(path)
    try:
        dirs = sorted((x for x in p.iterdir() if x.is_dir() and not x.name.startswith((".", "$"))), key=lambda x: x.name.lower())
    except OSError:
        return jsonify(error="Dossier illisible."), 400
    return jsonify(path=p.as_posix(), parent="" if p.parent == p else p.parent.as_posix(),
                   dirs=[{"name": x.name, "path": x.as_posix()} for x in dirs])
