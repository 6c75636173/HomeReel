"""Lecture : pistes, sous-titres, conversion et ouverture dans un lecteur."""
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from flask import Response, abort, jsonify, request, send_file

from .core import CACHE, CFG, app, db, my_lang, path_of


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
IMAGE_SUBS = {"hdmv_pgs_subtitle", "dvd_subtitle", "dvb_subtitle", "xsub"}
INTRO = re.compile(r"intro|opening|générique|generique|\bop\b|pré-?générique|recap", re.I)


def norm_lang(code):
    code = (code or "").lower()
    return "" if code == "und" else LANG_ALIASES.get(code, code)


def parse_probe(d):
    """Transforme la sortie JSON de ffprobe en pistes audio / sous-titres exploitables."""
    r = {"v": 3, "ok": True, "dur": float(d.get("format", {}).get("duration") or 0), "vok": False,
         "vcopy": False, "audio": [], "subs": [], "chapters": []}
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
        if cached and (cached.get("v") == 3 or not fp):
            r = cached
        elif fp:
            try:
                d = json.loads(subprocess.run([fp, "-v", "error", "-print_format", "json", "-show_streams",
                                               "-show_format", "-show_chapters", p], capture_output=True, timeout=60).stdout)
                r = parse_probe(d)
                with db() as c:
                    c.execute("INSERT OR REPLACE INTO item_probe VALUES(?,?,?,?)",
                              (i, st.st_mtime, st.st_size, json.dumps(r)))
            except (subprocess.SubprocessError, ValueError):
                pass
    PROBE[i] = r
    return r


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
    subs += [{"label": x["label"] + (" (image, incrustée)" if x.get("image") else " (intégré)"), "n": x["n"],
              "url": None if x.get("image") else f"/sub/{i}/emb/{x['n']}", "image": bool(x.get("image")),
              "code": x["code"], "forced": x["forced"]} for x in r["subs"]]
    a = r["audio"]
    want_audio = next((x["n"] for x in a if x["code"] == lang), None)
    want_sub = None
    if a and want_audio is None:
        want_sub = next((k for k, x in enumerate(subs) if x["code"] == lang and not x["forced"] and not x.get("image")), None)
    return jsonify(ok=r["ok"], ff=bool(shutil.which("ffmpeg")), dur=r["dur"], vok=r["vok"], audio=a, subs=subs,
                   default=next((x["n"] for x in a if x["default"]), 0),
                   container=p.suffix.lower() in (".mp4", ".m4v", ".mov", ".webm", ".mkv"),
                   want_audio=want_audio, want_sub=want_sub, missing=bool(a) and want_audio is None,
                   lang_name=LANGS.get(lang, lang).lower(), intro=intro_of(r.get("chapters", [])))


def transcode_cmd(ff, path, r, a=0, t=0.0, mix="original", burn=None):
    """Commande ffmpeg de conversion à la volée. `burn` : numéro d'un sous-titre image à incruster dans la vidéo."""
    cmd = [ff, "-loglevel", "error"] + (["-ss", str(t)] if t > 0 else []) + ["-i", path]
    if burn is not None:
        cmd += ["-filter_complex", f"[0:v:0][0:s:{burn}]overlay[v]", "-map", "[v]", "-map", f"0:a:{a}?"]
        cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p"]
    else:
        cmd += ["-map", "0:v:0", "-map", f"0:a:{a}?"]
        cmd += ["-c:v", "copy"] if r["vcopy"] else ["-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p"]
    cmd += ["-c:a", "aac", "-b:a", "192k"] + (["-ac", "2"] if mix == "stereo" else [])
    return cmd + ["-movflags", "frag_keyframe+empty_moov+default_base_moof", "-f", "mp4", "pipe:1"]


@app.get("/transcode/<int:i>")
def transcode(i):
    ff = shutil.which("ffmpeg")
    if not ff:
        abort(404)
    burn = request.args.get("burn", None, int)
    if burn is not None and not 0 <= burn < 64:
        abort(400)
    cmd = transcode_cmd(ff, path_of(i), probe(i), request.args.get("a", 0, int), request.args.get("t", 0, float),
                        request.args.get("mix", "original"), burn)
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

