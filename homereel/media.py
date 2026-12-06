"""Lecture : pistes, sous-titres, conversion et ouverture dans un lecteur."""
import json
import os
import re
import shutil
import subprocess
import sys
import threading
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
                   lang_name=LANGS.get(lang, lang).lower(),
                   prepared=prepared_list(i), prep_on=bool(CFG.get("prepare", True)))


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


# ---------- Versions préparées : un film converti une seule fois, ensuite lu comme un fichier normal ----------
PREP = CACHE / "prepared"
JOBS = {}  # (film, piste, mixage) -> {"state": "running" | "error", "pct": 0-99}
JOB_LOCK = threading.Lock()


def prep_path(i, a, mix):
    return PREP / f"{i}_a{a}_{mix}.mp4"


def prepared_list(i):
    found = (re.fullmatch(rf"{i}_a(\d+)_(original|stereo)\.mp4", f.name) for f in PREP.glob(f"{i}_a*_*.mp4"))
    return [{"a": int(x[1]), "mix": x[2]} for x in found if x]


def prune_prepared(need):
    """Fait de la place pour `need` octets en supprimant les versions les moins récemment lues."""
    cap = float(CFG.get("prepared_max_gb", 40)) * 2**30
    if need > cap:
        return False
    files = sorted(PREP.glob("*.mp4"), key=lambda f: f.stat().st_mtime)
    total = sum(f.stat().st_size for f in files)
    while files and total + need > cap:
        f = files.pop(0)
        total -= f.stat().st_size
        f.unlink()
    return True


def purge_prepared():
    with db() as c:
        ids = {r["id"] for r in c.execute("SELECT id FROM items")}
    for f in PREP.glob("*.mp4"):
        m = re.match(r"(\d+)_a", f.name)
        if m and int(m[1]) not in ids:
            f.unlink(missing_ok=True)


def clean_parts():
    for f in PREP.glob("*.part"):
        f.unlink(missing_ok=True)


def run_prepare(i, a, mix):
    key = (i, a, mix)
    job = JOBS.setdefault(key, {"state": "running", "pct": 0})
    ff, r = shutil.which("ffmpeg"), probe(i)
    dest = prep_path(i, a, mix)
    part = dest.with_suffix(".part")
    PREP.mkdir(parents=True, exist_ok=True)
    cmd = [ff, "-nostdin", "-loglevel", "error", "-progress", "pipe:1", "-nostats", "-i", path_of(i),
           "-map", "0:v:0", "-map", f"0:a:{a}?"]
    cmd += ["-c:v", "copy"] if r["vcopy"] else ["-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p"]
    cmd += ["-c:a", "aac", "-b:a", "192k"] + (["-ac", "2"] if mix == "stereo" else [])
    cmd += ["-movflags", "+faststart", "-f", "mp4", str(part)]
    try:
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, text=True)
        for line in proc.stdout:
            if line.startswith("out_time_us=") and r["dur"]:
                try:
                    job["pct"] = min(99, int(100 * int(line.split("=")[1]) / 1e6 / r["dur"]))
                except ValueError:
                    pass
        proc.wait()
        if proc.returncode == 0:
            os.replace(part, dest)
            JOBS.pop(key, None)
            return
    except OSError:
        pass
    part.unlink(missing_ok=True)
    JOBS[key] = {"state": "error", "pct": 0}


def _prep_args():
    a, mix = request.args.get("a", 0, int), request.args.get("mix", "original")
    if mix not in ("original", "stereo") or not 0 <= a < 32:
        abort(400)
    return a, mix


@app.post("/api/prepare/<int:i>")
def prepare(i):
    a, mix = _prep_args()
    key = (i, a, mix)
    if not shutil.which("ffmpeg") or not CFG.get("prepare", True):
        return jsonify(state="off")
    if prep_path(i, a, mix).exists():
        return jsonify(state="ready")
    with JOB_LOCK:
        job = JOBS.get(key)
        if job and job["state"] == "running":
            return jsonify(job)
        if any(j["state"] == "running" for j in JOBS.values()):
            return jsonify(state="busy")
        src = Path(path_of(i))
        if not src.is_file() or not prune_prepared(src.stat().st_size):
            return jsonify(state="toobig")
        job = JOBS[key] = {"state": "running", "pct": 0}
        started = dict(job)
    threading.Thread(target=run_prepare, args=key, daemon=True).start()
    return jsonify(started)


@app.get("/api/prepare/<int:i>")
def prepare_status(i):
    a, mix = _prep_args()
    if prep_path(i, a, mix).exists():
        return jsonify(state="ready")
    return jsonify(JOBS.get((i, a, mix)) or {"state": "none"})


@app.get("/prepared/<int:i>")
def prepared(i):
    a, mix = _prep_args()
    f = prep_path(i, a, mix)
    if not f.exists():
        abort(404)
    os.utime(f)  # sert de « dernière lecture » pour le ménage
    return send_file(f, mimetype="video/mp4", conditional=True)
