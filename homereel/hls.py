"""Conversion à la volée en HLS : ffmpeg découpe le film en segments de 4 s que le navigateur lit au fur et à mesure.

Une session = un ffmpeg qui part d'un instant donné. Il est mis en pause quand il a assez d'avance et les segments déjà vus
sont effacés : quelques minutes de film sur le disque, jamais le film entier.
"""
import atexit
import re
import secrets
import shutil
import subprocess
import threading
import time

from flask import Response, abort, jsonify, request, send_file, session

from .core import CACHE, CFG, app, path_of
from .media import probe

try:
    import psutil
except ImportError:   # sans psutil : pas de mise en pause, ffmpeg convertit jusqu'au bout
    psutil = None

ROOT = CACHE / "hls"
SEG = 4                    # durée d'un segment, en secondes
AHEAD, BEHIND = 90, 180    # secondes gardées devant / derrière la lecture
IDLE = 150                 # sans nouvelles du lecteur pendant ce temps : la session est arrêtée
SESSIONS = {}
LOCK = threading.Lock()

ENCODERS = {
    "cpu": ["-c:v", "libx264", "-preset", "veryfast", "-crf", "23"],
    "nvenc": ["-c:v", "h264_nvenc", "-preset", "p4", "-rc", "vbr", "-cq", "23", "-b:v", "0"],
    "qsv": ["-c:v", "h264_qsv", "-preset", "veryfast", "-global_quality", "23"],
    "amf": ["-c:v", "h264_amf", "-quality", "speed", "-rc", "cqp", "-qp_i", "22", "-qp_p", "24"],
    "videotoolbox": ["-c:v", "h264_videotoolbox", "-q:v", "60"],
}
_found = {}


def encoder():
    """Encodeur à utiliser : celui des réglages, ou la première carte graphique qui réussit un vrai essai."""
    want = CFG.get("encoder", "auto")
    if want in ENCODERS and want != "auto":
        return want
    if "auto" not in _found:
        ff, _found["auto"] = shutil.which("ffmpeg"), "cpu"
        for name in ("nvenc", "qsv", "amf", "videotoolbox"):
            try:
                ok = ff and subprocess.run([ff, "-loglevel", "error", "-nostdin", "-f", "lavfi", "-i", "color=black:s=640x360:d=0.2", "-pix_fmt", "yuv420p",
                                            *ENCODERS[name], "-f", "null", "-"], capture_output=True, timeout=20).returncode == 0
            except (subprocess.SubprocessError, OSError):
                ok = False
            if ok:
                _found["auto"] = name
                break
    return _found["auto"]


def has_zscale():
    if "zscale" not in _found:
        try:
            out = subprocess.run([shutil.which("ffmpeg"), "-hide_banner", "-filters"], capture_output=True, text=True, timeout=20).stdout
        except (subprocess.SubprocessError, OSError, TypeError):
            out = ""
        _found["zscale"] = " zscale " in out and " tonemap " in out
    return _found["zscale"]


def can_copy(r, vc=False):
    """L'image peut-elle être gardée telle quelle ? `vc` : le navigateur a dit savoir lire ce codec."""
    return bool(r.get("vcopy") or (vc and (r.get("video") or {}).get("mime")))


def filters(r, height, enc):
    v, out = r.get("video") or {}, []
    if not height and enc == "cpu" and v.get("h", 0) > 1080:
        height = 1080   # un processeur ne suit pas en 4K
    if height and v.get("h", 0) > height:
        out.append(f"scale=-2:{height}")
    if v.get("hdr") and has_zscale():   # HDR → SDR : sans cela, l'image convertie est grise et délavée
        out += ["zscale=t=linear:npl=100", "format=gbrpf32le", "zscale=p=bt709", "tonemap=tonemap=hable:desat=0",
                "zscale=t=bt709:m=bt709:r=tv"]
    return out + ["format=yuv420p"]


def transcode_cmd(ff, path, r, a=0, t=0.0, mix="original", burn=None, vc=False, height=0, enc="cpu", force=False):
    """Commande ffmpeg de conversion à la volée. `burn` : numéro d'un sous-titre image à incruster dans la vidéo."""
    cmd = [ff, "-loglevel", "error", "-nostdin", "-y"] + (["-ss", str(t)] if t > 0 else []) + ["-i", path]
    copy = burn is None and not height and not force and can_copy(r, vc)
    if copy:
        cmd += ["-map", "0:v:0", "-c:v", "copy"] + (["-tag:v", "hvc1"] if (r.get("video") or {}).get("codec") == "hevc" else [])
    else:
        chain = ",".join(filters(r, height, enc))
        if burn is not None:
            cmd += ["-filter_complex", f"[0:v:0][0:s:{burn}]overlay[v];[v]{chain}[o]", "-map", "[o]"]
        else:
            cmd += ["-map", "0:v:0", "-vf", chain]
        cmd += ENCODERS[enc] + ["-force_key_frames", f"expr:gte(t,n_forced*{SEG})"]
    cmd += ["-map", f"0:a:{a}?", "-c:a", "aac", "-b:a", "192k" if mix == "stereo" else "320k"] + (["-ac", "2"] if mix == "stereo" else [])
    return cmd + ["-sn", "-dn", "-map_metadata", "-1", "-map_chapters", "-1"]


def hls_out():
    # chemins relatifs, ffmpeg étant lancé dans le dossier de la session : pas de souci de « \ » sous Windows
    return ["-max_muxing_queue_size", "4096", "-f", "hls", "-hls_time", str(SEG), "-hls_list_size", "0", "-hls_playlist_type", "event",
            "-hls_segment_type", "fmp4", "-hls_fmp4_init_filename", "init.mp4", "-hls_segment_filename", "%05d.m4s",
            "-hls_flags", "temp_file", "index.m3u8"]


def keyframe_before(path, t, start=0.0):
    """Instant de l'image clé qui précède t : sans réencodage, la vidéo ne peut repartir que de là."""
    fp = shutil.which("ffprobe")
    if not fp or t <= 0:
        return 0.0
    for back in (0, 5, 15, 40):
        at = max(0, t - back)
        try:
            out = subprocess.run([fp, "-v", "error", "-select_streams", "v:0", "-skip_frame", "nokey", "-show_entries",
                                  "frame=best_effort_timestamp_time", "-of", "csv=p=0", "-read_intervals", f"{at + start}%+#1", path],
                                 capture_output=True, text=True, timeout=20).stdout
            k = float(re.search(r"\d+\.?\d*", out)[0]) - start
        except (subprocess.SubprocessError, TypeError, ValueError):
            continue
        if k <= t + .01:
            return max(0.0, k)
    return 0.0


class Session:
    def __init__(self, i, pid, encodes):
        self.sid, self.i, self.pid, self.encodes = secrets.token_hex(8), i, pid, encodes
        self.dir, self.proc, self.paused = ROOT / self.sid, None, False
        self.last_seg, self.seen = 0, time.time()

    def run(self, cmd):
        self.dir.mkdir(parents=True, exist_ok=True)
        with open(self.dir / "err.log", "wb") as log:
            self.proc = subprocess.Popen(cmd, cwd=self.dir, stdout=subprocess.DEVNULL, stderr=log, stdin=subprocess.DEVNULL)

    def wait(self, limit=40):
        """Attend le premier segment. False si ffmpeg a échoué."""
        end = time.time() + limit
        while time.time() < end:
            if (self.dir / "index.m3u8").exists():
                return True
            if self.proc.poll() is not None:
                return (self.dir / "index.m3u8").exists()
            time.sleep(.05)
        return False

    def error(self):
        try:
            return (self.dir / "err.log").read_text(errors="replace").strip().splitlines()[-1][:200]
        except (OSError, IndexError):
            return ""

    def pause(self, on):
        if not psutil or self.paused == on or self.proc.poll() is not None:
            return
        try:
            p = psutil.Process(self.proc.pid)
            p.suspend() if on else p.resume()
            self.paused = on
        except psutil.Error:
            pass

    def tidy(self):
        nums = [int(f.stem) for f in self.dir.glob("*.m4s")]
        ahead = (max(nums, default=0) - self.last_seg) * SEG
        if ahead > AHEAD:
            self.pause(True)
        elif ahead < AHEAD / 2:
            self.pause(False)
        for n in nums:
            if n < self.last_seg - BEHIND // SEG:
                (self.dir / f"{n:05d}.m4s").unlink(missing_ok=True)

    def stop(self):
        SESSIONS.pop(self.sid, None)
        if self.proc and self.proc.poll() is None:
            self.pause(False)
            self.proc.kill()
            self.proc.wait(5)
        shutil.rmtree(self.dir, ignore_errors=True)


def janitor():
    while True:
        time.sleep(1)
        for s in list(SESSIONS.values()):
            try:
                if time.time() - s.seen > IDLE:
                    s.stop()
                elif s.proc:
                    s.tidy()
            except OSError:
                pass


def stop_all():
    for s in list(SESSIONS.values()):
        try:
            s.stop()
        except Exception:
            pass


def start_janitor():
    shutil.rmtree(ROOT, ignore_errors=True)
    threading.Thread(target=janitor, daemon=True).start()
    threading.Thread(target=encoder, daemon=True).start()   # essai des cartes graphiques à l'avance
    atexit.register(stop_all)


@app.post("/api/hls/<int:i>")
def hls_start(i):
    ff = shutil.which("ffmpeg")
    if not ff:
        return jsonify(error="ffmpeg n'est pas installé sur le PC."), 501
    d = request.get_json(silent=True) or {}
    path, r = path_of(i), probe(i)
    burn, height, vc = d.get("burn"), int(d.get("height") or 0), bool(d.get("vc"))
    if burn is not None and not (isinstance(burn, int) and 0 <= burn < 64):
        abort(400)
    if height not in (0, 480, 720, 1080):
        abort(400)
    a, t = max(0, int(d.get("a") or 0)), max(0.0, float(d.get("t") or 0))
    force = bool(d.get("force"))   # le navigateur n'a pas su lire l'image d'origine : on réencode
    copy = burn is None and not height and not force and can_copy(r, vc)
    old = SESSIONS.get(str(d.get("old", "")))
    if old and old.pid == session["pid"]:
        old.stop()
    with LOCK:
        if not copy and sum(s.encodes for s in SESSIONS.values()) >= max(1, int(CFG.get("max_transcodes", 2))):
            return jsonify(error="Trop de conversions en même temps sur ce PC : ferme un autre film, ou réessaie dans deux minutes."), 503
        s = Session(i, session["pid"], not copy)
        SESSIONS[s.sid] = s
    start = keyframe_before(path, t, r.get("start") or 0) if copy else t
    seek = start + .2 if copy and start > 0 else start   # un peu après l'image clé : ffmpeg revient alors exactement sur elle
    todo = [encoder()] if not copy else ["cpu"]
    if todo[0] != "cpu":
        todo.append("cpu")   # la carte graphique refuse ce fichier : on finit avec le processeur
    for enc in todo:
        s.run(transcode_cmd(ff, path, r, a, seek, "stereo" if d.get("mix") == "stereo" else "original", burn, vc, height, enc, force) + hls_out())
        if s.wait():
            return jsonify(sid=s.sid, start=start, url=f"/hls/{s.sid}/index.m3u8", copy=copy, encoder=None if copy else enc)
        err = s.error()
        if s.proc.poll() is None:
            s.proc.kill()
            s.proc.wait(5)
        if s.sid not in SESSIONS:   # le lecteur a été fermé entre-temps
            return jsonify(error="Lecture annulée."), 410
    s.stop()
    return jsonify(error=f"Conversion impossible. {err}".strip()), 500


def mine(sid):
    s = SESSIONS.get(sid)
    if not s or s.pid != session.get("pid"):
        abort(404)
    s.seen = time.time()
    return s


@app.get("/hls/<sid>/<name>")
def hls_file(sid, name):
    s = mine(sid)
    if name == "index.m3u8":
        end = time.time() + 2.5   # au départ, on laisse ffmpeg prendre un peu d'avance avant d'annoncer la suite
        while (text := (s.dir / name).read_text()).count("#EXTINF") < 3 and s.proc.poll() is None and time.time() < end:
            time.sleep(.1)
        if request.args.get("fast"):   # hls.js relit la liste à ce rythme : sinon il attend toute la durée d'un segment
            text = re.sub(r"#EXT-X-TARGETDURATION:\d+", "#EXT-X-TARGETDURATION:2", text)
        at = request.args.get("at", 0, float)   # Safari démarre sinon au bord du direct
        text = text.replace("#EXT-X-TARGETDURATION", f"#EXT-X-START:TIME-OFFSET={at:.3f},PRECISE=YES\n#EXT-X-TARGETDURATION", 1)
        return Response(text, mimetype="application/vnd.apple.mpegurl", headers={"Cache-Control": "no-store"})
    if name != "init.mp4" and not re.fullmatch(r"\d{5}\.m4s", name):
        abort(404)
    if name != "init.mp4":
        s.last_seg = int(name[:5])
    f = s.dir / name
    return send_file(f, mimetype="video/mp4", max_age=0) if f.exists() else abort(404)


@app.post("/api/hls/<sid>/ping")
def hls_ping(sid):
    mine(sid)
    return jsonify(ok=True)


@app.post("/api/hls/<sid>/stop")
def hls_stop(sid):
    mine(sid).stop()
    return jsonify(ok=True)
