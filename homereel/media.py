"""Lecture : pistes, sous-titres, aperçus et ouverture dans un lecteur."""
import json
import os
import re
import shutil
import subprocess
import sys
import threading
from pathlib import Path

from flask import Response, abort, jsonify, request, send_file

from .core import BASE, CACHE, CFG, app, db, my_lang, path_of


@app.get("/stream/<int:i>")
def stream(i):
    return send_file(path_of(i), conditional=True)


PROBE = {}
STAMP = {}   # date et taille du fichier au moment de l'analyse gardée en mémoire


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
IMAGE_SUBS = {"hdmv_pgs_subtitle", "dvd_subtitle", "dvb_subtitle", "xsub"}
INTRO = re.compile(r"intro|opening|générique|generique|\bop\b|pré-?générique|recap", re.I)


def norm_lang(code):
    code = (code or "").lower()
    return "" if code == "und" else LANG_ALIASES.get(code, code)


def video_info(st):
    """Codec, taille, HDR et identifiant à présenter au navigateur (« sais-tu lire ceci ? »)."""
    c, pix = st.get("codec_name", ""), st.get("pix_fmt") or ""
    bits = 10 if "10" in pix else 12 if "12" in pix else 8
    level, prof = int(st.get("level") or 0), str(st.get("profile") or "")
    mime = ""
    if c == "hevc" and bits <= 10 and "420" in pix:
        mime = f"hvc1.2.4.L{level or 120}.B0" if bits == 10 else f"hvc1.1.6.L{level or 120}.B0"
    elif c == "av1" and "420" in pix:
        mime = f"av01.0.{max(level, 0):02d}M.{bits:02d}"
    elif c == "vp9":
        mime = "vp09.02.10.10" if bits == 10 else "vp09.00.10.08"
    elif c == "h264" and pix == "yuv420p":
        mime = "avc1." + {"High": "6400", "Main": "4D40"}.get(prof, "42E0") + f"{level or 40:02X}"
    trc = st.get("color_transfer")
    return {"codec": c, "mime": mime, "w": st.get("width") or 0, "h": st.get("height") or 0, "bits": bits,
            "hdr": {"smpte2084": "pq", "arib-std-b67": "hlg"}.get(trc, "")}


def parse_probe(d):
    """Transforme la sortie JSON de ffprobe en pistes audio / sous-titres exploitables."""
    r = {"v": 4, "ok": bool(d.get("streams")), "start": float(d.get("format", {}).get("start_time") or 0), "video": None, "dur": float(d.get("format", {}).get("duration") or 0), "vok": False,
         "vcopy": False, "audio": [], "subs": [], "chapters": []}
    na = ns = 0
    vdone = False
    for st in d.get("streams", []):
        t, c = st.get("codec_type"), st.get("codec_name", "")
        tags, disp = st.get("tags") or {}, st.get("disposition") or {}
        code = norm_lang(tags.get("language"))
        lang = LANGS.get(code) or code.upper() or "Inconnu"
        title = f" · {tags['title']}" if tags.get("title") else ""
        if t == "video" and not vdone and not disp.get("attached_pic"):   # une jaquette incluse n'est pas la vidéo
            vdone = True
            r["video"] = video_info(st)
            r["vcopy"] = c == "h264" and st.get("pix_fmt") in ("yuv420p", "yuvj420p")
            r["vok"] = r["vcopy"] or c in ("vp8", "vp9", "av1")
        elif t == "audio":
            r["audio"].append({"n": na, "code": code, "codec": c, "default": bool(disp.get("default")), "web": c in WEB_AUDIO,
                               "label": f"{lang} · {CODECS.get(c, c.upper())} {CHANS.get(st.get('channels'), '')}".strip() + title})
            na += 1
        elif t == "subtitle":
            if c in TEXT_SUBS or c in IMAGE_SUBS:
                r["subs"].append({"n": ns, "code": code, "forced": bool(disp.get("forced")), "image": c in IMAGE_SUBS,
                                  "label": lang + (" (forcé)" if disp.get("forced") else "") + title})
            ns += 1
    for ch in d.get("chapters") or []:
        try:
            r["chapters"].append({"start": float(ch["start_time"]), "end": float(ch["end_time"]),
                                  "title": (ch.get("tags") or {}).get("title", "")})
        except (KeyError, ValueError):
            continue
    return r


def intro_of(chapters):
    """Le chapitre qui ressemble à un générique d'introduction, s'il y en a un."""
    for ch in chapters:
        if INTRO.search(ch.get("title", "")) and ch["end"] > ch["start"]:
            return {"start": ch["start"], "end": ch["end"]}
    return None


def probe(i):
    """Pistes du fichier via ffprobe, gardées en base (relues seulement si le fichier change)."""
    p = path_of(i)
    st = os.stat(p)
    stamp = (st.st_mtime, st.st_size)
    if i in PROBE and STAMP.get(i, stamp) == stamp:
        return PROBE[i]
    r = {"ok": False, "dur": 0, "vok": False, "vcopy": False, "audio": [], "subs": []}
    if Path(p).is_file():
        with db() as c:
            row = c.execute("SELECT * FROM item_probe WHERE item_id=?", (i,)).fetchone()
        fp = shutil.which("ffprobe")
        cached = json.loads(row["data"]) if row and (row["mtime"], row["size"]) == stamp else None
        if cached and (cached.get("v") == 4 or not fp):
            r = cached
        elif fp:
            try:
                d = json.loads(subprocess.run([fp, "-v", "error", "-print_format", "json", "-show_streams",
                                               "-show_format", "-show_chapters", p], capture_output=True, timeout=60).stdout)
                r = parse_probe(d)
                with db() as c:
                    c.execute("INSERT OR REPLACE INTO item_probe VALUES(?,?,?,?)", (i, *stamp, json.dumps(r)))
            except (subprocess.SubprocessError, ValueError):
                return r   # échec passager (disque endormi, copie en cours) : on réessaiera
    PROBE[i], STAMP[i] = r, stamp
    return r


def sub_code(name):
    for tok in re.split(r"[ ._\-\[\]()]+", name.lower()):
        if tok in ("french", "francais", "français", "vf", "vff", "vfq"):
            return "fre"
        c = norm_lang(tok)
        if c in LANGS:
            return c
    return ""


SUB_EXT = {".srt", ".vtt", ".ass", ".ssa"}
MEDIA_EXT = {".mkv", ".mp4", ".avi", ".m4v", ".mov", ".webm", ".wmv", ".mpg", ".mpeg", ".ts", ".m2ts", ".mts", ".flv", ".divx", ".ogv", ".3gp"}
SUBS = BASE / "subs"   # sous-titres téléchargés


def ext_subs(i):
    """Sous-titres à côté de la vidéo (« Film.srt », « Film.fr.srt »), puis ceux téléchargés."""
    p = Path(path_of(i))
    mine = sorted(SUBS.glob(f"{i}_*.srt")) if SUBS.exists() else []
    if p.is_dir() or p.suffix.lower() == ".iso":
        return mine
    files = list(p.parent.iterdir())
    stem = p.stem.lower()
    # « Film 2.srt » appartient à « Film 2.mkv », pas à « Film.mkv » : une vidéo au nom plus précis est prioritaire
    longer = [f.stem.lower() for f in files if f.suffix.lower() in MEDIA_EXT and len(f.stem) > len(stem) and f.stem.lower().startswith(stem)]

    def belongs(name):
        rest = name[len(stem):]
        return name.startswith(stem) and (not rest or rest[0] in " ._-[(") and not any(name.startswith(x) for x in longer)
    return sorted(f for f in files if f.suffix.lower() in SUB_EXT and belongs(f.stem.lower())) + mine


@app.get("/api/tracks/<int:i>")
def tracks(i):
    r, p = probe(i), Path(path_of(i))
    lang = my_lang()
    subs = []
    for n, f in enumerate(ext_subs(i)):
        if f.parent == SUBS:
            code = norm_lang(f.stem.split("_")[1])
            subs.append({"label": f"{LANGS.get(code, code)} (téléchargé)", "url": f"/sub/{i}/ext/{n}", "code": code, "forced": False})
            continue
        label = f.stem[len(p.stem):].strip(". _-[]()") or "Sous-titres"
        subs.append({"label": label, "url": f"/sub/{i}/ext/{n}", "code": sub_code(label),
                     "forced": "forc" in label.lower()})
    subs += [{"label": x["label"] + (" (image, incrustée)" if x.get("image") else " (intégré)"), "n": x["n"],
              "url": None if x.get("image") else f"/sub/{i}/emb/{x['n']}", "image": bool(x.get("image")),
              "code": x["code"], "forced": x["forced"]} for x in r["subs"]]
    a = r["audio"]
    want_audio = next((x["n"] for x in a if x["code"] == lang), None)
    want_sub = None
    if a and want_audio is None:
        want_sub = next((k for k, x in enumerate(subs) if x["code"] == lang and not x["forced"] and not x.get("image")), None)
    return jsonify(ok=r["ok"], ff=bool(shutil.which("ffmpeg")), dur=r["dur"], vok=r["vok"], video=r.get("video"), audio=a, subs=subs,
                   default=next((x["n"] for x in a if x["default"]), 0),
                   container=p.suffix.lower() in (".mp4", ".m4v", ".mov", ".webm", ".mkv"),
                   want_audio=want_audio, want_sub=want_sub, missing=bool(a) and want_audio is None,
                   lang_name=LANGS.get(lang, lang).lower(), intro=intro_of(r.get("chapters", [])), chapters=r.get("chapters", []))


TIME = r"(?:(\d+):)?(\d+):(\d+)\.(\d{3})"   # WebVTT omet les heures pendant la première heure


def shift(vtt, t):
    """Décale les sous-titres de t secondes (lecture reprise en milieu de film) et retire ceux déjà passés."""
    if not t:
        return vtt

    def ms(m, k):
        return round((int(m[k] or 0) * 3600 + int(m[k + 1]) * 60 + int(m[k + 2]) + int(m[k + 3]) / 1000 - t) * 1000)

    def out(x):
        x = max(0, x)
        return "%02d:%02d:%02d.%03d" % (x // 3600000, x // 60000 % 60, x // 1000 % 60, x % 1000)
    kept = []
    for block in re.split(r"\n\s*\n", vtt.replace("\r\n", "\n")):
        m = re.search(TIME + r"\s*-->\s*" + TIME, block)
        if m:
            if ms(m, 5) <= 0:
                continue
            block = block[:m.start()] + f"{out(ms(m, 1))} --> {out(ms(m, 5))}" + block[m.end():]
        kept.append(block)
    return "\n\n".join(kept)


def decode(raw):
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return raw.decode("utf-16", errors="replace")
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("cp1252", errors="replace")


def to_vtt(args):
    """Conversion d'un sous-titre en WebVTT par ffmpeg."""
    ff = shutil.which("ffmpeg") or abort(404)
    try:
        out = subprocess.run([ff, "-loglevel", "error", "-nostdin", *args, "-f", "webvtt", "pipe:1"], capture_output=True, timeout=900).stdout
    except subprocess.SubprocessError:
        out = b""
    return out or abort(500)


@app.get("/sub/<int:i>/<kind>/<int:n>")
def sub(i, kind, n):
    if kind == "ext":
        files = ext_subs(i)
        f = files[n] if n < len(files) else abort(404)
        ext = f.suffix.lower()
        if ext in (".ass", ".ssa"):
            vtt = to_vtt(["-i", str(f)]).decode("utf-8", errors="replace")
        elif ext == ".vtt":
            vtt = decode(f.read_bytes())
        else:
            text = re.sub(r"(\d+:\d+:\d+),(\d+)", r"\1.\2", decode(f.read_bytes()))
            vtt = "WEBVTT\n\n" + re.sub(r"\{\\[^}]*\}|</?font[^>]*>", "", text)
    else:
        p = path_of(i)
        f = CACHE / f"sub_{i}_{n}_{int(os.stat(p).st_mtime)}.vtt"
        if not f.exists():
            f.write_bytes(to_vtt(["-i", p, "-map", f"0:s:{n}"]))
        vtt = f.read_text(encoding="utf-8", errors="replace")
    return Response(shift(vtt, request.args.get("t", 0, float)), mimetype="text/vtt")


SHOTS = threading.Semaphore(2)


@app.get("/preview/<int:i>/<int:n>")
def preview(i, n):
    """Petite image du film toutes les 10 secondes, montrée au survol de la barre de lecture."""
    f = CACHE / "preview" / str(i) / f"{n}.jpg"
    if not f.exists():
        ff = shutil.which("ffmpeg") or abort(404)
        r = probe(i)
        t = n * 10
        if not r.get("ok") or t > r["dur"]:
            abort(404)
        f.parent.mkdir(parents=True, exist_ok=True)
        tmp = f.with_name(f"{n}.{threading.get_ident()}.tmp.jpg")
        with SHOTS:
            try:
                subprocess.run([ff, "-loglevel", "error", "-nostdin", "-y", "-ss", str(t), "-noaccurate_seek", "-skip_frame", "nokey", "-i", path_of(i),
                                "-frames:v", "1", "-vf", "scale=240:-2", "-q:v", "6", str(tmp)], timeout=20)
            except subprocess.SubprocessError:
                pass
        if not tmp.exists() or not tmp.stat().st_size:
            tmp.unlink(missing_ok=True)
            abort(404)
        os.replace(tmp, f)
    return send_file(f, max_age=86400)


@app.post("/api/open/<int:i>")
def open_external(i):
    from .profiles import local
    if not local():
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

