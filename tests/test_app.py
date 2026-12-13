import importlib
import io
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import types
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

FILES = [
    "Films/Gladiator (2000).mkv",
    "Films/Inception (2010).mkv",
    "Films/Inception (2010) VOSTFR.mkv",
    "Films/Mission Impossible 3.mkv",
    "Films/Matrix (1999)/VIDEO_TS/VTS_01_1.VOB",
    "Films/old.vob",
    "Series/Breaking Bad/Saison 01/Breaking.Bad.S01E01.mkv",
    "Series/Breaking Bad/Saison 01/Breaking.Bad.S01E02.mkv",
]
SAMPLE = {"format": {"duration": "5400.5"}, "streams": [
    {"codec_type": "video", "codec_name": "h264", "pix_fmt": "yuv420p"},
    {"codec_type": "audio", "codec_name": "ac3", "channels": 6, "tags": {"language": "eng"}, "disposition": {"default": 1}},
    {"codec_type": "audio", "codec_name": "ac3", "channels": 6, "tags": {"language": "fra"}},
    {"codec_type": "audio", "codec_name": "aac", "channels": 2, "tags": {"language": "ger"}},
    {"codec_type": "subtitle", "codec_name": "hdmv_pgs_subtitle", "tags": {"language": "fre"}},
    {"codec_type": "subtitle", "codec_name": "subrip", "tags": {"language": "fre"}, "disposition": {"forced": 1}},
    {"codec_type": "subtitle", "codec_name": "subrip", "tags": {"language": "eng"}},
]}


class Facade:
    """Regroupe les modules de HomeReel : les tests lisent hr.nom sans savoir dans quel fichier il vit."""

    def __init__(self, mods):
        object.__setattr__(self, "_mods", mods)

    def __getattr__(self, name):
        for m in self._mods:
            if hasattr(m, name):
                return getattr(m, name)
        raise AttributeError(name)

    def module_of(self, name):
        return next(m for m in self._mods if name in vars(m))

    def __setattr__(self, name, value):
        for m in self._mods:
            if name in vars(m):
                setattr(m, name, value)
                return
        object.__setattr__(self, name, value)


@pytest.fixture
def hr(tmp_path, monkeypatch):
    media = tmp_path / "media"
    for rel in FILES:
        f = media / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(b"x" * 100)
    (media / "Films/Gladiator (2000).fr.srt").write_text("1\n00:00:10,000 --> 00:00:12,500\nBonjour\n", encoding="utf-8")
    home = tmp_path / "home"
    home.mkdir()
    videos = tmp_path / "videos"
    for rel in ["Garry's Mod/Prop Hunt entre amis.mp4", "Minecraft/Base secrète.mp4", "Minecraft/Redstone_01.mp4", "Divers.mp4"]:
        f = videos / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(b"x" * 100)
    (home / "config.json").write_text(json.dumps({"tmdb_api_key": "COLLE_TA_CLE_ICI", "folders": [str(media)], "video_folders": [str(videos)]}))
    monkeypatch.setenv("HOMEREEL_HOME", str(home))
    for name in [n for n in sys.modules if n == "homereel" or n.startswith("homereel.")]:
        del sys.modules[name]
    mods = [importlib.import_module(f"homereel.{n}") for n in ("core", "tmdbapi", "scan", "profiles", "library", "media", "backup", "art", "videos")]
    fac = Facade(mods)
    fac.init()
    fac.scan_files()
    fac.scan_videos()
    fac.MEDIA = media
    fac.VIDEOS = videos
    return fac


def login(hr, name="Lucas", pin=""):
    c = hr.app.test_client()
    assert c.post("/api/profiles", json={"name": name, "pin": pin}).status_code == 200
    return c


def movie(c, title):
    return next(m for m in c.get("/api/library").get_json()["movies"] if m["title"] == title)


def test_scan_classification(hr):
    lib = login(hr).get("/api/library").get_json()
    titles = {m["title"] for m in lib["movies"]}
    assert {"Gladiator", "Inception", "Matrix"} <= titles
    assert any(t.startswith("Mission Impossible") for t in titles)
    assert [s["title"] for s in lib["shows"]] == ["Breaking Bad"]
    assert len(lib["shows"][0]["seasons"]["1"]) == 2
    assert next(m for m in lib["movies"] if m["title"] == "Matrix")["ext_only"] is True


def test_duplicate_files_become_versions(hr):
    inc = movie(login(hr), "Inception")
    assert len(inc["versions"]) == 2


def test_ignored_formats_are_reported(hr):
    assert any(p.endswith("old.vob") for p in hr.REPORT["skipped"])


def test_bad_file_does_not_stop_scan(hr):
    (hr.MEDIA / "Films/Boom (2001).mkv").write_bytes(b"x")
    (hr.MEDIA / "Films/Fine (2002).mkv").write_bytes(b"x")
    real = hr.guessit

    def fake(rel):
        if "Boom" in rel:
            raise ValueError("boom")
        return real(rel)
    hr.guessit = fake
    hr.scan_files()
    assert any("Boom" in e["path"] for e in hr.REPORT["errors"])
    assert "Fine" in [m["title"] for m in login(hr).get("/api/library").get_json()["movies"]]


def test_auth_required_and_pin(hr):
    c = hr.app.test_client()
    assert c.get("/api/library").status_code == 401
    assert c.post("/api/profiles", json={"name": "A", "pin": "1234"}).status_code == 200
    assert c.get("/api/library").status_code == 200
    c.post("/api/logout")
    assert c.get("/api/library").status_code == 401
    pid = c.get("/api/profiles").get_json()[0]["id"]
    assert c.post("/api/login", json={"id": pid, "pin": "0000"}).status_code == 403
    assert c.post("/api/login", json={"id": pid, "pin": "1234"}).status_code == 200
    assert c.get("/api/library").status_code == 200


def test_login_rate_limit(hr):
    c = login(hr, pin="9")
    c.post("/api/logout")
    pid = c.get("/api/profiles").get_json()[0]["id"]
    for _ in range(5):
        assert c.post("/api/login", json={"id": pid, "pin": "0"}).status_code == 403
    assert c.post("/api/login", json={"id": pid, "pin": "9"}).status_code == 429


def test_only_the_pc_creates_more_profiles(hr):
    login(hr)
    far = hr.app.test_client()
    r = far.post("/api/profiles", json={"name": "Intrus"}, environ_overrides={"REMOTE_ADDR": "192.168.1.9"})
    assert r.status_code == 401


def test_progress_is_per_profile(hr):
    a, b = login(hr, "A"), login(hr, "B")
    mid = movie(a, "Gladiator")["item_id"]
    a.post(f"/api/progress/{mid}", json={"pos": 100, "dur": 1000})
    assert movie(a, "Gladiator")["pos"] == 100 and movie(b, "Gladiator")["pos"] == 0
    assert a.get("/api/library").get_json()["cont"][0]["item_id"] == mid
    assert b.get("/api/library").get_json()["cont"] == []
    a.post(f"/api/progress/{mid}", json={"pos": 960, "dur": 1000})
    g = movie(a, "Gladiator")
    assert g["seen"] == 1 and g["pos"] == 0


def test_first_profile_inherits_old_progress(hr):
    with hr.db() as c:
        c.execute("INSERT INTO progress VALUES(1, 50, 500, 0, '2026-01-01')")
    login(hr)
    with hr.db() as c:
        assert c.execute("SELECT pos FROM watch WHERE item_id=1").fetchone()["pos"] == 50


def test_signed_link_only_opens_its_film(hr):
    c = login(hr)
    mid = movie(c, "Gladiator")["item_id"]
    k = c.get(f"/api/link/{mid}").get_json()["k"]
    anon = hr.app.test_client()
    assert anon.get(f"/stream/{mid}").status_code == 401
    assert anon.get(f"/stream/{mid}?k={k}").status_code == 200
    assert anon.get(f"/stream/{mid + 1}?k={k}").status_code == 401
    assert anon.get(f"/stream/{mid}?k=1.deadbeef").status_code == 401
    exp = int(time.time()) - 10
    assert anon.get(f"/stream/{mid}?k={exp}.{hr.sign(mid, exp)}").status_code == 401


def test_srt_is_converted_and_shifted(hr):
    c = login(hr)
    mid = movie(c, "Gladiator")["item_id"]
    tr = c.get(f"/api/tracks/{mid}").get_json()
    url = next(s["url"] for s in tr["subs"] if s["code"] == "fre")
    vtt = c.get(url).get_data(as_text=True)
    assert vtt.startswith("WEBVTT") and "00:00:10.000 --> 00:00:12.500" in vtt
    assert "00:00:06.000 --> 00:00:08.500" in c.get(url + "?t=4").get_data(as_text=True)


def test_parse_probe(hr):
    r = hr.parse_probe(SAMPLE)
    assert r["vcopy"] and r["vok"] and r["dur"] == 5400.5
    assert [a["code"] for a in r["audio"]] == ["eng", "fre", "ger"]
    assert r["audio"][0]["label"].startswith("Anglais · AC3 5.1") and r["audio"][0]["codec"] == "ac3" and r["v"] == 3
    assert [a["web"] for a in r["audio"]] == [False, False, True]
    assert [s["n"] for s in r["subs"]] == [0, 1, 2]
    assert [bool(s.get("image")) for s in r["subs"]] == [True, False, False]  # le PGS est une image


def test_preferred_language_picks_the_track(hr):
    c = login(hr)
    mid = movie(c, "Gladiator")["item_id"]
    hr.PROBE[mid] = hr.parse_probe(SAMPLE)
    tr = c.get(f"/api/tracks/{mid}").get_json()
    assert tr["want_audio"] == 1 and tr["missing"] is False and tr["default"] == 0
    c.post("/api/prefs", json={"lang": "spa"})
    tr = c.get(f"/api/tracks/{mid}").get_json()
    assert tr["want_audio"] is None and tr["missing"] is True and tr["lang_name"] == "espagnol"


def test_french_subtitles_when_no_french_audio(hr):
    c = login(hr)
    mid = movie(c, "Gladiator")["item_id"]
    only_english = {"format": {}, "streams": [{"codec_type": "audio", "codec_name": "aac", "tags": {"language": "eng"}}]}
    hr.PROBE[mid] = hr.parse_probe(only_english)
    tr = c.get(f"/api/tracks/{mid}").get_json()
    assert tr["want_audio"] is None and tr["missing"] is True
    assert tr["subs"][tr["want_sub"]]["code"] == "fre"


def test_language_filter_data(hr):
    c = login(hr)
    mid = movie(c, "Gladiator")["item_id"]
    with hr.db() as db:
        db.execute("INSERT INTO item_probe VALUES(?,?,?,?)", (mid, 0, 0, json.dumps(hr.parse_probe(SAMPLE))))
    assert movie(c, "Gladiator")["langs"] == ["eng", "fre", "ger"]
    assert movie(c, "Inception")["langs"] is None


def test_diagnostic_and_override(hr, monkeypatch):
    c = login(hr)
    d = c.get("/api/diagnostic").get_json()
    assert d["total"] == 7 and any(x["title"] == "Inception" for x in d["duplicates"])
    assert len(d["unmatched"]) == d["total"]  # pas de clé TMDB : rien n'est apparié
    path = next(f["path"] for f in d["unmatched"] if "Mission Impossible" in f["path"])
    monkeypatch.setattr(threading, "Thread", lambda *a, **k: types.SimpleNamespace(start=lambda: None))
    assert c.post("/api/override", json={"path": path, "kind": "tv"}).status_code == 200
    hr.scan_files()
    assert any(s["title"].startswith("Mission Impossible") for s in c.get("/api/library").get_json()["shows"])


def test_duplicate_episode_files_are_grouped(hr):
    (hr.MEDIA / "Series/Breaking Bad/Saison 01/Breaking.Bad.S01E01.720p.mkv").write_bytes(b"x" * 100)
    hr.scan_files()
    eps = login(hr).get("/api/library").get_json()["shows"][0]["seasons"]["1"]
    assert len(eps) == 2 and len(eps[0]["versions"]) == 2


def test_reset_pin(hr):
    c = login(hr, "Lucas", pin="abc")
    c.post("/api/logout")
    pid = c.get("/api/profiles").get_json()[0]["id"]
    assert c.post("/api/login", json={"id": pid, "pin": ""}).status_code == 403
    assert hr.reset_pin("Lucas") == 1 and hr.reset_pin("Inconnu") == 0
    assert c.post("/api/login", json={"id": pid}).status_code == 200


def test_diagnostic_flags_two_files_on_the_same_card(hr):
    c = login(hr)
    with hr.db() as db:
        db.execute("UPDATE meta SET tmdb_id=42 WHERE key LIKE 'movie:inception%' OR key LIKE 'movie:gladiator%'")
    d = c.get("/api/diagnostic").get_json()
    assert len(d["same_card"]) == 1 and len(d["same_card"][0]["files"]) >= 2


def test_badges_add_and_remove(hr):
    c = login(hr)
    keys = [m["key"] for m in c.get("/api/library").get_json()["movies"] if m["title"] in ("Inception", "Gladiator")]
    assert c.post("/api/badges", json={"name": "Favoris", "keys": keys}).status_code == 200
    assert c.post("/api/badges", json={"name": "favoris", "keys": keys[:1]}).status_code == 200  # la casse est ignorée
    movies = c.get("/api/library").get_json()["movies"]
    assert all(m["badges"] == ["Favoris"] for m in movies if m["key"] in keys)
    for k in keys:
        c.post("/api/badges/remove", json={"name": "Favoris", "key": k})
    assert all(m["badges"] == [] for m in c.get("/api/library").get_json()["movies"])
    with hr.db() as db:
        assert db.execute("SELECT COUNT(*) FROM badges").fetchone()[0] == 0


def _fake_tmdb(hr, monkeypatch):
    details = {"title": "Rogue One", "original_title": "Rogue One: A Star Wars Story", "overview": "x", "genres": [],
               "release_date": "2016-12-14", "belongs_to_collection": {"name": "Star Wars Anthology"}, "runtime": 133,
               "credits": {"cast": [{"name": "Felicity Jones"}, {"name": "Diego Luna"}],
                           "crew": [{"name": "Gareth Edwards", "job": "Director"}, {"name": "Autre", "job": "Writer"}]},
               "similar": {"results": [{"id": 11}, {"id": 12}]}}
    monkeypatch.setattr(hr.module_of("tmdb"), "tmdb", lambda path, **p: details)
    monkeypatch.setattr(hr.module_of("grab"), "grab", lambda *a, **k: "")


def test_tmdb_details_fill_original_title_and_saga(hr, monkeypatch):
    _fake_tmdb(hr, monkeypatch)
    with hr.db() as db:
        key = db.execute("SELECT key FROM meta WHERE key LIKE 'movie:gladiator%'").fetchone()["key"]
    hr.apply_tmdb(key, "movie", 1)
    m = movie(login(hr), "Rogue One")
    assert m["orig"].endswith("A Star Wars Story") and m["collection"] == "Star Wars Anthology"
    assert m["actors"] == "Felicity Jones, Diego Luna" and m["director"] == "Gareth Edwards"
    assert m["runtime"] == 133 and m["similar"] == "11,12"


def test_old_entries_are_completed(hr, monkeypatch):
    _fake_tmdb(hr, monkeypatch)
    hr.CFG["tmdb_api_key"] = "x" * 32
    with hr.db() as db:
        db.execute("UPDATE meta SET tmdb_id=7 WHERE key LIKE 'movie:gladiator%'")
    hr.backfill_meta()
    assert movie(login(hr), "Rogue One")["collection"] == "Star Wars Anthology"


def test_unplugged_drive_keeps_the_library(hr):
    c = login(hr)
    before = len(c.get("/api/library").get_json()["movies"])
    hr.MEDIA.rename(hr.MEDIA.with_name("media_off"))
    hr.scan_files()
    assert len(c.get("/api/library").get_json()["movies"]) == before
    assert hr.REPORT["missing"]


def _stages(hr):
    for year, season in ((1998, 1), (1999, 2), (2004, 4)):
        f = hr.MEDIA / f"Series/Initial D ({year})/Saison {season:02d}/Initial.D.S{season:02d}E01.mkv"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(b"x" * 100)
    hr.scan_files()


def test_years_in_folder_names_do_not_split_a_series(hr):
    _stages(hr)
    shows = [s for s in login(hr).get("/api/library").get_json()["shows"] if s["title"].startswith("Initial")]
    assert len(shows) == 1
    assert sorted(shows[0]["seasons"]) == ["1", "2", "4"]


def test_old_split_series_are_merged(hr):
    _stages(hr)
    c = login(hr)
    with hr.db() as db:  # on recrée l'ancien état : une fiche par année, une seule appariée
        db.execute("INSERT INTO meta(key,kind,title,year,tmdb_id) VALUES('tv:initial d:1999','tv','Initial D',1999,NULL)")
        db.execute("UPDATE meta SET key='tv:initial d:1998', year=1998, tmdb_id=5 WHERE key='tv:initial d:'")
        db.execute("UPDATE items SET key='tv:initial d:1998' WHERE key='tv:initial d:' AND season!=2")
        db.execute("UPDATE items SET key='tv:initial d:1999' WHERE season=2 AND key LIKE 'tv:initial d%'")
    assert len([s for s in c.get("/api/library").get_json()["shows"] if s["title"] == "Initial D"]) == 2
    hr.scan_files()
    shows = [s for s in c.get("/api/library").get_json()["shows"] if s["title"] == "Initial D"]
    assert len(shows) == 1 and sorted(shows[0]["seasons"]) == ["1", "2", "4"]
    with hr.db() as db:
        assert db.execute("SELECT tmdb_id FROM meta WHERE key='tv:initial d:'").fetchone()["tmdb_id"] == 5


def test_old_probe_rows_are_refreshed(hr, monkeypatch):
    c = login(hr)
    mid = movie(c, "Gladiator")["item_id"]
    st = os.stat(hr.path_of(mid))
    old = {"ok": True, "dur": 1, "vok": True, "vcopy": True, "subs": [],
           "audio": [{"n": 0, "code": "fre", "default": True, "web": False, "label": "x"}]}
    with hr.db() as db:
        db.execute("INSERT OR REPLACE INTO item_probe VALUES(?,?,?,?)", (mid, st.st_mtime, st.st_size, json.dumps(old)))
    hr.PROBE.clear()
    monkeypatch.setattr(shutil, "which", lambda name: None)
    assert "codec" not in hr.probe(mid)["audio"][0]  # pas de ffprobe : on garde l'ancien résultat
    hr.PROBE.clear()
    monkeypatch.setattr(shutil, "which", lambda name: "/usr/bin/" + name)
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: types.SimpleNamespace(stdout=json.dumps(SAMPLE)))
    assert hr.probe(mid)["audio"][0]["codec"] == "ac3"


needs_ffmpeg = pytest.mark.skipif(not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="ffmpeg absent")


def make_video(path):
    """Film de 3 secondes : image H.264, deux pistes AC3 (anglais puis français)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=duration=3:size=320x180:rate=15",
                    "-f", "lavfi", "-i", "sine=frequency=440:duration=3", "-f", "lavfi", "-i", "sine=frequency=880:duration=3",
                    "-map", "0:v", "-map", "1:a", "-map", "2:a", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "ac3",
                    "-metadata:s:a:0", "language=eng", "-metadata:s:a:1", "language=fra", str(path)], check=True)


def real_film(hr):
    c = login(hr)
    make_video(hr.MEDIA / "Films/Gladiator (2000).mkv")
    return c, movie(c, "Gladiator")["item_id"]


@needs_ffmpeg
def test_probe_reads_a_real_file(hr):
    c, mid = real_film(hr)
    r = hr.probe(mid)
    assert r["ok"] and r["vcopy"] and [a["code"] for a in r["audio"]] == ["eng", "fre"]
    assert r["audio"][0]["codec"] == "ac3" and 2.5 < r["dur"] < 3.5


@needs_ffmpeg
def test_live_conversion_returns_an_mp4_stream(hr):
    c, mid = real_film(hr)
    r = c.get(f"/transcode/{mid}?a=1&mix=stereo&t=1")
    assert r.status_code == 200 and b"ftyp" in r.data[:32] and len(r.data) > 2000


def test_poster_thumbnails_are_smaller(hr):
    from PIL import Image
    c = login(hr)
    Image.new("RGB", (500, 750), (200, 30, 30)).save(hr.CACHE / "movie_1.jpg")
    full, small = c.get("/poster/movie_1.jpg"), c.get("/poster/movie_1.jpg?w=300")
    assert Image.open(io.BytesIO(small.data)).width == 300 and len(small.data) < len(full.data)
    assert "max-age" in small.headers["Cache-Control"]
    assert c.get("/poster/inconnu.jpg").status_code == 404


def test_daily_backup_keeps_the_latest(hr):
    import sqlite3
    hr.CFG["backups_keep"] = 3
    for day in ("20260101", "20260102", "20260103", "20260104"):
        assert hr.backup_db(day)
    assert hr.backup_db("20260104") is None  # déjà fait ce jour-là
    saved = sorted((hr.BASE / "backups").glob("*.db"))
    assert [p.name for p in saved] == ["homereel-20260102.db", "homereel-20260103.db", "homereel-20260104.db"]
    with sqlite3.connect(saved[-1]) as db:
        assert db.execute("SELECT COUNT(*) FROM items").fetchone()[0] > 0


def test_interface_files_are_served_without_login(hr):
    anon = hr.app.test_client()
    css = anon.get("/static/style.css")
    assert css.status_code == 200 and "text/css" in css.content_type
    assert anon.get("/static/app.js").status_code == 200 and anon.get("/static/theme.js").status_code == 200
    assert b"/static/app.js" in anon.get("/").data
    assert anon.get("/static/../config.json").status_code == 404
    assert anon.get("/static/%2e%2e/config.json").status_code == 404


def test_intro_is_saved_per_show(hr):
    c = login(hr)
    key = next(s["key"] for s in c.get("/api/library").get_json()["shows"])
    assert c.post("/api/intro", json={"key": key, "start": 5, "end": 95}).status_code == 200
    assert c.get("/api/library").get_json()["shows"][0]["intro"] == {"start": 5.0, "end": 95.0}
    assert c.post("/api/intro", json={"key": key, "start": 50, "end": 10}).status_code == 400
    c.post("/api/intro", json={"key": key})
    assert c.get("/api/library").get_json()["shows"][0]["intro"] is None


def test_intro_is_found_in_chapters(hr):
    sample = dict(SAMPLE, chapters=[{"start_time": "0.0", "end_time": "60.0", "tags": {"title": "Générique d'intro"}},
                                    {"start_time": "60.0", "end_time": "1300.0", "tags": {"title": "Chapitre 2"}}])
    r = hr.parse_probe(sample)
    assert hr.intro_of(r["chapters"]) == {"start": 0.0, "end": 60.0}
    assert hr.intro_of([{"start": 0, "end": 5, "title": "Début"}]) is None


def test_image_subtitles_are_listed_but_never_chosen_automatically(hr):
    c = login(hr)
    mid = movie(c, "Gladiator")["item_id"]
    sample = {"format": {}, "streams": [{"codec_type": "audio", "codec_name": "aac", "tags": {"language": "eng"}},
                                        {"codec_type": "subtitle", "codec_name": "dvd_subtitle", "tags": {"language": "fra"}}]}
    hr.PROBE[mid] = hr.parse_probe(sample)
    tr = c.get(f"/api/tracks/{mid}").get_json()
    image = [s for s in tr["subs"] if s.get("image")]
    assert len(image) == 1 and image[0]["url"] is None and image[0]["n"] == 0 and "incrustée" in image[0]["label"]
    assert tr["want_sub"] is None or not tr["subs"][tr["want_sub"]].get("image")


def test_burned_in_subtitles_force_a_re_encode(hr):
    plain = hr.transcode_cmd("ffmpeg", "film.mkv", {"vcopy": True}, a=1, t=30, mix="stereo")
    assert "copy" in plain and "overlay" not in " ".join(plain) and plain[plain.index("-ss") + 1] == "30"
    burnt = hr.transcode_cmd("ffmpeg", "film.mkv", {"vcopy": True}, burn=2)
    assert "[0:v:0][0:s:2]overlay[v]" in burnt and "copy" not in burnt and "libx264" in burnt


# ---------- images personnelles ----------
def png(w=800, h=1200, color=(200, 40, 40)):
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (w, h), color).save(buf, "PNG")
    return buf.getvalue()


def upload(c, data=None, **fields):
    return c.post("/api/art", data={**fields, "file": (io.BytesIO(png() if data is None else data), "image.png")},
                  content_type="multipart/form-data")


def lib_of(c):
    return c.get("/api/library").get_json()


def test_custom_poster_replaces_and_survives_tmdb(hr, monkeypatch):
    from PIL import Image
    c = login(hr)
    m = movie(c, "Inception")
    r = upload(c, kind="poster", key=m["key"])
    assert r.status_code == 200
    f = r.get_json()["file"]
    assert f.startswith("custom/")
    m2 = movie(c, "Inception")
    assert m2["poster"] == f and m2["mine"]["poster"] is True
    served = c.get("/" + f)
    assert served.status_code == 200 and Image.open(io.BytesIO(served.data)).width == 600   # redimensionnée
    assert Image.open(io.BytesIO(c.get(f"/{f}?w=200").data)).width == 200
    _fake_tmdb(hr, monkeypatch)
    hr.apply_tmdb(m["key"], "movie", 1)                                  # une mise à jour TMDB ne l'écrase pas
    assert movie(c, "Rogue One")["poster"] == f
    c.post("/api/art/remove", json={"kind": "poster", "key": m["key"]})
    assert movie(c, "Rogue One")["mine"]["poster"] is False
    assert not (hr.CUSTOM / f.split("/")[1]).exists()


def test_new_upload_replaces_the_previous_file(hr):
    c = login(hr)
    key = movie(c, "Inception")["key"]
    first = upload(c, kind="backdrop", key=key).get_json()["file"]
    second = upload(c, kind="backdrop", key=key).get_json()["file"]
    assert first != second and not (hr.CUSTOM / first.split("/")[1]).exists() and (hr.CUSTOM / second.split("/")[1]).exists()


def test_bad_images_are_refused(hr):
    c = login(hr)
    key = movie(c, "Inception")["key"]
    assert upload(c, data=b"ceci n'est pas une image", kind="poster", key=key).status_code == 400
    assert upload(c, kind="poster", key="movie:inconnu:").status_code == 404
    assert upload(c, kind="n_importe_quoi", key=key).status_code == 400
    assert upload(c, data=b"x" * (10 * 2**20 + 10), kind="poster", key=key).status_code == 413
    assert c.get("/custom/inexistant.jpg").status_code == 404


def test_episode_image_can_be_replaced(hr):
    c = login(hr)
    show = lib_of(c)["shows"][0]
    ep = show["seasons"]["1"][0]
    r = upload(c, kind="still", key=show["key"], season=1, episode=ep["episode"])
    assert r.status_code == 200
    eps = lib_of(c)["shows"][0]["seasons"]["1"]
    assert eps[0]["still"] == r.get_json()["file"] and eps[0]["mine_still"] is True and eps[1]["mine_still"] is False
    c.post("/api/art/remove", json={"kind": "still", "key": show["key"], "season": 1, "episode": ep["episode"]})
    assert lib_of(c)["shows"][0]["seasons"]["1"][0]["mine_still"] is False


def test_images_of_deleted_titles_are_purged(hr):
    hr.CUSTOM.mkdir(exist_ok=True)
    for name in ("orphelin.jpg", "couverture.jpg"):
        (hr.CUSTOM / name).write_bytes(b"x")
    with hr.db() as db:
        db.execute("INSERT INTO custom_art VALUES('movie:disparu:', 'poster', 0, 0, 'orphelin.jpg')")
        db.execute("INSERT INTO custom_art VALUES('Ma catégorie', 'cat', 0, 0, 'couverture.jpg')")
    hr.purge_art()
    assert not (hr.CUSTOM / "orphelin.jpg").exists() and (hr.CUSTOM / "couverture.jpg").exists()


# ---------- bibliothèque Vidéos ----------
def test_videos_are_grouped_by_folder_and_kept_apart(hr):
    c = login(hr)
    lib = lib_of(c)
    assert sorted(v["title"] for v in lib["videos"]) == ["Base secrète", "Divers", "Prop Hunt entre amis", "Redstone 01"]
    cats = {x["name"]: x for x in lib["cats"]}
    assert set(cats) == {"Garry's Mod", "Minecraft", ""} and cats["Minecraft"]["count"] == 2 and cats["Minecraft"]["manual"] is False
    assert not any("Redstone" in m["title"] for m in lib["movies"] + lib["shows"])
    assert all(f["kind"] != "video" for f in c.get("/api/diagnostic").get_json()["unmatched"])
    vid = next(v for v in lib["videos"] if v["title"] == "Divers")
    c.post(f"/api/progress/{vid['item_id']}", json={"pos": 100, "dur": 200})
    assert all(x["key"] != vid["key"] for x in lib_of(c)["cont"])           # pas dans « à reprendre »


def test_video_categories_can_be_created_renamed_and_deleted(hr):
    c = login(hr)
    key = next(v["key"] for v in lib_of(c)["videos"] if v["title"] == "Divers")
    cat = lambda: next(v["category"] for v in lib_of(c)["videos"] if v["key"] == key)
    assert c.post("/api/cats", json={"name": "Humour"}).status_code == 200
    assert {"name": "Humour", "count": 0, "cover": None, "thumb_id": None, "manual": True} in lib_of(c)["cats"]
    c.post("/api/video/category", json={"key": key, "category": "humour"})        # la casse est ignorée
    assert cat() == "Humour"
    assert c.post("/api/cats/rename", json={"name": "Humour", "new": "Drôle"}).status_code == 200 and cat() == "Drôle"
    c.post("/api/cats", json={"name": "Autre"})
    assert c.post("/api/cats/rename", json={"name": "Autre", "new": "drôle"}).status_code == 409
    c.post("/api/video/category", json={"key": key, "category": "minecraft"})     # vers une catégorie de dossier
    assert cat() == "Minecraft"
    c.post("/api/video/category", json={"key": key, "category": "Drôle"})
    assert c.post("/api/cats/delete", json={"name": "Drôle"}).status_code == 200 and cat() == ""
    assert c.post("/api/cats/delete", json={"name": "Minecraft"}).status_code == 404   # un dossier ne se supprime pas ici
    c.post("/api/video/category", json={"key": key, "category": ""})


def test_category_cover_follows_a_rename_and_goes_with_a_delete(hr):
    c = login(hr)
    c.post("/api/cats", json={"name": "Humour"})
    f = upload(c, kind="cat", key="Humour").get_json()["file"]
    cover = lambda n: next(x["cover"] for x in lib_of(c)["cats"] if x["name"] == n)
    assert cover("Humour") == f
    c.post("/api/cats/rename", json={"name": "Humour", "new": "Drôle"})
    assert cover("Drôle") == f
    c.post("/api/cats/delete", json={"name": "Drôle"})
    assert not (hr.CUSTOM / f.split("/")[1]).exists()


def test_video_scan_is_independent_and_safe(hr):
    c = login(hr)
    count = lambda: len(lib_of(c)["videos"])
    assert count() == 4
    hr.scan_files()                                            # le scan des films ne touche pas aux vidéos
    assert count() == 4
    hr.VIDEOS.rename(hr.VIDEOS.with_name("videos_off"))        # disque débranché : on garde tout
    assert hr.scan_videos() and count() == 4
    hr.VIDEOS.with_name("videos_off").rename(hr.VIDEOS)
    (hr.VIDEOS / "Divers.mp4").unlink()
    hr.scan_videos()
    assert sorted(v["title"] for v in lib_of(c)["videos"]) == ["Base secrète", "Prop Hunt entre amis", "Redstone 01"]


def test_overlapping_video_root_is_not_scanned_as_movies(hr):
    c = login(hr)
    nested = hr.MEDIA / "Videos"
    nested.mkdir()
    clip = nested / "Super Clip.mp4"
    clip.write_bytes(b"x" * 100)
    hr.CFG["video_folders"] = [str(nested)]
    hr.CFG["folders"] = [str(hr.MEDIA)]

    hr.scan_files()
    hr.scan_videos()

    lib = lib_of(c)
    assert any(v["title"] == "Super Clip" for v in lib["videos"])
    assert not any(m["title"] == "Super Clip" for m in lib["movies"])


def test_videos_are_never_searched_on_tmdb(hr, monkeypatch):
    seen = []
    hr.CFG["tmdb_api_key"] = "x" * 32
    monkeypatch.setattr(hr.module_of("tmdb"), "tmdb", lambda path, **p: seen.append(p.get("query")) or {"results": []})
    hr.fetch_meta()
    assert seen and not any(q in ("Divers", "Redstone 01", "Base secrète") for q in seen)


@needs_ffmpeg
def test_video_thumbnail_comes_from_the_video_and_can_be_replaced(hr):
    c = login(hr)
    clip = hr.VIDEOS / "Minecraft/Base secrète.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=duration=2:size=320x180:rate=10",
                    "-pix_fmt", "yuv420p", str(clip)], check=True)
    v = next(v for v in lib_of(c)["videos"] if v["title"] == "Base secrète")
    r = c.get(f"/vthumb/{v['item_id']}")
    assert r.status_code == 200 and r.data[:2] == b"\xff\xd8"
    other = next(v for v in lib_of(c)["videos"] if v["title"] == "Divers")          # fichier illisible : 404, sans planter
    assert c.get(f"/vthumb/{other['item_id']}").status_code == 404
    up = upload(c, kind="vthumb", key=v["key"]).get_json()["file"]
    assert next(x for x in lib_of(c)["videos"] if x["key"] == v["key"])["thumb"] == up
