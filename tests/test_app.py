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
    mods = [importlib.import_module(f"homereel.{n}") for n in ("core", "tmdbapi", "scan", "profiles", "library", "media", "backup", "art", "videos", "hls", "settings", "subs", "watcher", "moves", "desktop")]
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
    assert r["audio"][0]["label"].startswith("Anglais · AC3 5.1") and r["audio"][0]["codec"] == "ac3" and r["v"] == 4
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
    assert "[0:v:0][0:s:2]overlay[v]" in " ".join(burnt) and "copy" not in burnt and "libx264" in burnt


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
    served.close()                                                       # comme un navigateur qui a fini de charger l'image
    assert c.post("/api/art/remove", json={"kind": "poster", "key": m["key"]}).status_code == 200
    assert movie(c, "Rogue One")["mine"]["poster"] is False
    assert not (hr.CUSTOM / f.split("/")[1]).exists()


def test_image_still_being_read_is_removed_later(hr, monkeypatch):
    """Windows refuse d'effacer un fichier qu'un navigateur est en train de lire : la demande aboutit, le fichier part au scan suivant."""
    c = login(hr)
    m = movie(c, "Inception")
    f = hr.CUSTOM / upload(c, kind="poster", key=m["key"]).get_json()["file"].split("/")[1]
    real = Path.unlink

    def busy(self, missing_ok=False):
        if self == f:
            raise PermissionError(13, "utilisé par un autre processus")
        return real(self, missing_ok=missing_ok)

    monkeypatch.setattr(Path, "unlink", busy)
    assert c.post("/api/art/remove", json={"kind": "poster", "key": m["key"]}).status_code == 200
    assert f.exists() and movie(c, "Inception")["mine"]["poster"] is False
    monkeypatch.setattr(Path, "unlink", real)
    hr.purge_art()
    assert not f.exists()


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


def test_a_video_folder_is_never_a_movie_folder(hr):
    """Le même dossier dans « Films et séries » et dans « Vidéos » : ses fichiers restent des vidéos, et rien que des vidéos."""
    hr.CFG["folders"] = [str(hr.MEDIA), str(hr.VIDEOS), str(hr.VIDEOS / "Minecraft")]
    (hr.VIDEOS / "Gladiator.mp4").write_bytes(b"x" * 321)
    for _ in range(2):
        hr.scan_files()
        hr.scan_videos()
    lib = login(hr).get("/api/library").get_json()
    assert sum(m["title"] == "Gladiator" for m in lib["movies"]) == 1 and len(lib["videos"]) == 5
    assert not {"Divers", "Redstone 01", "Base secrète"} & {m["title"] for m in lib["movies"]}
    assert hr.REPORT["errors"] == []


def test_videos_taken_for_movies_become_videos_again(hr):
    """Dossier ajouté par erreur dans « Films et séries », puis réservé aux vidéos : fiches de films retirées, progression gardée."""
    clip = hr.VIDEOS / "Gladiator (2000).mp4"
    clip.write_bytes(b"x" * 321)
    (hr.VIDEOS / "Show.S01E02.mp4").write_bytes(b"x" * 322)
    hr.CFG.update(folders=[str(hr.MEDIA), str(hr.VIDEOS)], video_folders=[])
    hr.scan_videos()
    hr.scan_files()
    c = login(hr)
    lib = c.get("/api/library").get_json()
    assert len(movie(c, "Gladiator")["versions"]) == 2 and len(lib["shows"]) == 2 and lib["videos"] == []   # l'erreur constatée
    with hr.db() as d:
        i = d.execute("SELECT id FROM items WHERE path=?", (str(clip),)).fetchone()["id"]
        d.execute("UPDATE meta SET poster='movie_98.jpg', overview='Un général trahi' WHERE key LIKE 'movie:divers%'")
    c.post(f"/api/progress/{i}", json={"pos": 60, "dur": 300})
    (hr.VIDEOS / "Divers.mp4").unlink()                              # effacé entre-temps : il ne doit pas rester dans les films
    hr.CFG["video_folders"] = [str(hr.VIDEOS)]                       # il est encore dans les deux listes
    hr.scan_files()
    hr.scan_videos()
    lib = c.get("/api/library").get_json()
    assert len(movie(c, "Gladiator")["versions"]) == 1 and [s["title"] for s in lib["shows"]] == ["Breaking Bad"]
    assert {v["title"] for v in lib["videos"]} == {"Prop Hunt entre amis", "Base secrète", "Redstone 01", "Gladiator (2000)", "Show.S01E02"}
    v = next(v for v in lib["videos"] if v["title"] == "Gladiator (2000)")
    assert v["item_id"] == i and v["pos"] == 60
    with hr.db() as d:
        assert not d.execute("SELECT 1 FROM meta WHERE key NOT IN (SELECT key FROM items)").fetchone()


def test_a_video_folder_can_become_a_movie_folder(hr):
    """Et dans l'autre sens : un dossier retiré des vidéos et mis dans les films y arrive dès la première analyse."""
    c = login(hr)
    v = next(v for v in c.get("/api/library").get_json()["videos"] if v["title"] == "Divers")
    c.post(f"/api/progress/{v['item_id']}", json={"pos": 60, "dur": 300})
    hr.CFG.update(folders=[str(hr.MEDIA), str(hr.VIDEOS)], video_folders=[])
    hr.scan_files()
    hr.scan_videos()
    lib = c.get("/api/library").get_json()
    assert lib["videos"] == [] and hr.REPORT["errors"] == []
    assert movie(c, "Divers")["item_id"] == v["item_id"] and movie(c, "Divers")["pos"] == 60


def test_settings_keep_the_two_lists_apart_and_spot_a_video_folder(hr, monkeypatch):
    monkeypatch.setattr(sys.modules["homereel.settings"], "run_scan", lambda *a: None)
    c = login(hr)
    clips = hr.VIDEOS.as_posix()
    hr.CFG.update(folders=[str(hr.MEDIA), clips], video_folders=[])
    assert c.get("/api/settings").get_json()["clips"] == clips       # « videos » analysé comme des films : à signaler
    hr.CFG["folders"] = [hr.VIDEOS.parent.as_posix()]
    assert c.get("/api/settings").get_json()["clips"] == clips       # même s'il est dans un dossier plus grand
    (hr.VIDEOS / "Films").mkdir()
    assert c.get("/api/settings").get_json()["clips"] == ""          # « Vidéos/Films » : c'est bien un dossier de films
    (hr.VIDEOS / "Films").rename(hr.VIDEOS / "Films GMod")
    assert c.get("/api/settings").get_json()["clips"] == clips       # une simple catégorie de clips
    r = c.post("/api/settings", json={"folders": [str(hr.MEDIA), clips], "video_folders": [clips]})
    assert r.status_code == 200
    assert hr.CFG["folders"] == [hr.MEDIA.as_posix()] and hr.CFG["video_folders"] == [clips]
    assert c.get("/api/settings").get_json()["clips"] == ""


def test_downloads_are_listed_in_the_terminal_with_their_path(hr, monkeypatch, capsys):
    details = {"title": "Dune", "release_date": "2021-09-15", "poster_path": "/p.jpg", "backdrop_path": "/b.jpg", "name": "Dune",
               "episodes": [{"episode_number": 1, "name": "Pilote", "still_path": "/e.jpg"}], "results": [{"id": 5}]}
    monkeypatch.setattr(hr.module_of("tmdb"), "tmdb", lambda path, **p: details)
    ok = types.SimpleNamespace(status_code=200, content=b"\xff\xd8\xff" + b"0" * 40)
    monkeypatch.setattr(hr.module_of("grab").requests, "get", lambda *a, **k: ok)
    hr.CFG["tmdb_api_key"] = "x" * 32
    hr.run_scan()
    out = capsys.readouterr().out
    assert "Bibliothèque : 4 films, 1 série, 4 vidéos" in out
    assert f"Affiche    Dune (2021)  →  {hr.CACHE / 'movie_5.jpg'}" in out
    assert f"Fond       Dune (2021)  →  {hr.CACHE / 'movie_5_bg.jpg'}" in out
    assert f"Épisode    Dune S01E01  →  {hr.CACHE / 'ep_5_1_1.jpg'}" in out
    assert f"images téléchargées dans {hr.CACHE}" in out
    hr.run_scan()                                                    # tout est déjà là : on dit où, sans rien retélécharger
    out = capsys.readouterr().out
    assert "→" not in out and f"aucune nouvelle image (5 déjà dans {hr.CACHE})" in out


def test_an_emptied_cache_fills_up_again(hr, monkeypatch, capsys):
    details = {"title": "Dune", "poster_path": "/p.jpg", "backdrop_path": "/b.jpg", "name": "Dune", "results": [{"id": 5}],
               "episodes": [{"episode_number": 1, "name": "Pilote", "overview": "Le début", "still_path": "/e.jpg"}, {"episode_number": 2, "name": "Suite"}]}
    monkeypatch.setattr(hr.module_of("tmdb"), "tmdb", lambda path, **p: details)
    ok = types.SimpleNamespace(status_code=200, content=b"\xff\xd8\xff" + b"0" * 40)
    monkeypatch.setattr(hr.module_of("grab").requests, "get", lambda *a, **k: ok)
    hr.CFG["tmdb_api_key"] = "x" * 32
    hr.run_scan()
    names = sorted(f.name for f in hr.CACHE.glob("*.jpg"))
    assert names == ["ep_5_1_1.jpg", "movie_5.jpg", "movie_5_bg.jpg", "tv_5.jpg", "tv_5_bg.jpg"]

    def episodes():
        with hr.db() as db:
            return [tuple(r) for r in db.execute("SELECT episode, name, overview, still FROM episodes ORDER BY episode")]
    before = episodes()
    assert before == [(1, "Pilote", "Le début", "ep_5_1_1.jpg"), (2, "Suite", "", "")]
    for f in hr.CACHE.glob("*.jpg"):
        f.unlink()
    monkeypatch.setattr(hr.module_of("tmdb"), "tmdb", lambda path, **p: (_ for _ in ()).throw(hr.requests.ConnectionError()))
    hr.run_scan()                                                    # sans réseau : les textes restent, l'image attendra
    assert episodes() == [(1, "Pilote", "Le début", None), (2, "Suite", "", "")]
    monkeypatch.setattr(hr.module_of("tmdb"), "tmdb", lambda path, **p: details)
    capsys.readouterr()
    hr.run_scan()
    out = capsys.readouterr().out
    assert sorted(f.name for f in hr.CACHE.glob("*.jpg")) == names and len({x for x in out.splitlines() if "→" in x}) == 5
    assert episodes() == before and movie(login(hr), "Dune")["poster"] == "movie_5.jpg"


def test_a_failed_image_is_announced_once_per_scan(hr, monkeypatch, capsys):
    details = {"title": "Dune", "release_date": "2021-09-15", "episodes": [], "results": [{"id": 5}]}
    monkeypatch.setattr(hr.module_of("tmdb"), "tmdb", lambda path, **p: {**details, "poster_path": "/p.jpg" if path == "/movie/5" else None})
    monkeypatch.setattr(hr.module_of("grab").requests, "get", lambda *a, **k: types.SimpleNamespace(status_code=404, content=b"<h1>404</h1>"))
    hr.CFG["tmdb_api_key"] = "x" * 32
    for _ in range(2):                                               # redemandée, et redite, au passage suivant
        hr.run_scan()
        assert capsys.readouterr().out.count("Échec      Affiche    Dune (2021)  (réponse 404") == 1


def test_an_old_terminal_never_breaks_a_download(hr, monkeypatch):
    raw = io.BytesIO()
    monkeypatch.setattr(sys, "stdout", io.TextIOWrapper(raw, encoding="cp1252"))
    hr.say("Épisode  →  E:\\cache")
    assert raw.getvalue().decode("cp1252").strip() == "Épisode  ?  E:\\cache"
    monkeypatch.setattr(sys, "stdout", None)                         # sans console (HomeReel.pyw)
    hr.say("rien")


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


# ---------- 3.1.0 : corrections ----------
def film(path, seconds=40, gop=250, subs=False, codec=("-c:v", "libx264"), size="320x180", extra=()):
    """Film de test ; l'image clé n'arrive que toutes les `gop` images (25 par seconde)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"testsrc=duration={seconds}:size={size}:rate=25",
           "-f", "lavfi", "-i", f"sine=frequency=440:duration={seconds}"]
    if subs:
        srt = path.with_suffix(".tmp-srt")
        srt.write_text("1\n00:00:02,000 --> 00:00:03,000\nPremier\n\n2\n00:00:20,000 --> 00:00:22,000\nSecond\n")
        cmd += ["-f", "srt", "-i", str(srt), "-map", "0", "-map", "1", "-map", "2", "-c:s", "srt"]
    subprocess.run(cmd + [*codec, "-pix_fmt", "yuv420p", "-g", str(gop), "-sc_threshold", "0", "-c:a", "ac3", *extra, str(path)], check=True)
    if subs:
        srt.unlink()


def test_renamed_file_keeps_its_progress(hr):
    c = login(hr)
    f = hr.MEDIA / "Films/Gladiator (2000).mkv"
    f.write_bytes(b"g" * 4321)
    hr.scan_files()
    m = movie(c, "Gladiator")
    c.post(f"/api/progress/{m['item_id']}", json={"pos": 100, "dur": 1000})
    c.post("/api/badges", json={"name": "Péplum", "keys": [m["key"]]})
    new = hr.MEDIA / "Films/Antiquité/Gladiateur (2000).mkv"
    new.parent.mkdir()
    f.rename(new)
    hr.scan_files()
    m2 = movie(c, "Gladiateur")
    assert m2["item_id"] == m["item_id"] and m2["pos"] == 100 and m2["badges"] == ["Péplum"]
    assert not any(x["title"] == "Gladiator" for x in lib_of(c)["movies"])


def test_renamed_video_keeps_its_category(hr):
    c = login(hr)
    (hr.VIDEOS / "Divers.mp4").write_bytes(b"v" * 777)
    hr.scan_videos()
    v = next(v for v in lib_of(c)["videos"] if v["title"] == "Divers")
    c.post("/api/video/category", json={"key": v["key"], "category": "Humour"})
    (hr.VIDEOS / "Divers.mp4").rename(hr.VIDEOS / "Minecraft/Fou rire.mp4")
    hr.scan_videos()
    v2 = next(x for x in lib_of(c)["videos"] if x["title"] == "Fou rire")
    assert v2["item_id"] == v["item_id"] and v2["category"] == "Humour"


def test_ambiguous_renames_are_not_guessed(hr):
    rows = [{"id": 1, "path": "/x/a.mkv", "size": 100, "mtime": 5.0}, {"id": 2, "path": "/x/b.mkv", "size": 100, "mtime": 5.0}]
    p = hr.MEDIA / "Films/c.mkv"
    p.write_bytes(b"x" * 100)
    os.utime(p, (5, 5))
    assert hr.find_moves(rows, [str(p)]) == []
    assert [(r["id"], q) for r, q in hr.find_moves(rows[:1], [str(p)])] == [(1, str(p))]


def test_subtitles_without_hours_are_shifted(hr):
    vtt = "WEBVTT\n\n00:02.000 --> 00:03.000\nA\n\n00:20.000 --> 00:22.500\nB\n\n01:00:05.000 --> 01:00:06.000\nC\n"
    out = hr.shift(vtt, 10)
    assert "A" not in out and "00:00:10.000 --> 00:00:12.500" in out and "00:59:55.000 --> 00:59:56.000" in out


@needs_ffmpeg
def test_embedded_subtitles_follow_the_seek(hr):
    c = login(hr)
    film(hr.MEDIA / "Films/Gladiator (2000).mkv", 25, subs=True)
    mid = movie(c, "Gladiator")["item_id"]
    out = c.get(f"/sub/{mid}/emb/0?t=10").get_data(as_text=True)
    assert "Premier" not in out and "00:00:10.0" in out


def test_subtitles_of_a_sequel_are_not_mixed(hr):
    c = login(hr)
    for name in ("Rocky (1976).mkv", "Rocky (1976) 2.mkv", "Rocky (1976) 2.srt", "Rocky (1976).en.srt", "Rocky (1976)bis.srt"):
        (hr.MEDIA / "Films" / name).write_bytes(b"x" * 100)
    hr.scan_files()
    with hr.db() as db:
        ids = {Path(r["path"]).name: r["id"] for r in db.execute("SELECT id, path FROM items")}
    assert [f.name for f in hr.ext_subs(ids["Rocky (1976).mkv"])] == ["Rocky (1976).en.srt"]
    assert [f.name for f in hr.ext_subs(ids["Rocky (1976) 2.mkv"])] == ["Rocky (1976) 2.srt"]


def test_failed_images_are_not_kept(hr, monkeypatch):
    reply = types.SimpleNamespace(status_code=404, content=b"<h1>404</h1>")
    monkeypatch.setattr(hr.requests, "get", lambda *a, **k: reply)
    assert hr.grab("/x.jpg", "movie_9.jpg") is None and not (hr.CACHE / "movie_9.jpg").exists()
    assert hr.grab(None, "movie_9.jpg") == ""
    reply.status_code, reply.content = 200, b"\xff\xd8\xff" + b"0" * 20
    assert hr.grab("/x.jpg", "movie_9.jpg") == "movie_9.jpg" and (hr.CACHE / "movie_9.jpg").exists()


def test_old_broken_images_are_cleaned(hr):
    (hr.CACHE / "movie_5.jpg").write_bytes(b"<html>404</html>")
    with hr.db() as db:
        db.execute("UPDATE meta SET poster='movie_5.jpg', tmdb_id=5 WHERE key LIKE 'movie:gladiator%'")
    hr.check_images()
    assert not (hr.CACHE / "movie_5.jpg").exists() and movie(login(hr), "Gladiator")["poster"] is None


def test_a_connected_phone_cannot_create_profiles(hr):
    c = login(hr)
    far = {"REMOTE_ADDR": "192.168.1.9"}
    assert c.post("/api/profiles", json={"name": "Intrus"}, environ_overrides=far).status_code == 401
    assert c.post("/api/profiles", json={"name": "Invité"}).status_code == 200


# ---------- 3.1.0 : conversion ----------
def first_colour_time(hr, folder):
    """Durée réelle des segments produits (somme des EXTINF)."""
    return sum(float(x[8:].rstrip(",")) for x in (folder / "index.m3u8").read_text().splitlines() if x.startswith("#EXTINF"))


@needs_ffmpeg
@pytest.mark.parametrize("bframes", ["0", "3"])
def test_seek_without_re_encoding_tells_the_real_start(hr, bframes):
    c = login(hr)
    film(hr.MEDIA / "Films/Gladiator (2000).mkv", 40, extra=("-bf", bframes))
    mid = movie(c, "Gladiator")["item_id"]
    r = c.post(f"/api/hls/{mid}", json={"t": 27}).get_json()
    assert r["copy"] is True and abs(r["start"] - 20) < .1          # images clés à 0, 10, 20, 30
    s = hr.SESSIONS[r["sid"]]
    s.proc.wait(20)
    assert abs(first_colour_time(hr, s.dir) - 20) < .6              # de 20 à 40 : le début annoncé est le bon
    m3u8 = c.get(r["url"] + "?at=7").get_data(as_text=True)
    assert "#EXT-X-START:TIME-OFFSET=7.000" in m3u8 and "init.mp4" in m3u8
    assert "#EXT-X-TARGETDURATION:2\n" in c.get(r["url"] + "?fast=1").get_data(as_text=True)   # suite relue toutes les 2 s : pas de blocage
    base = r["url"].rsplit("/", 1)[0]
    assert b"ftyp" in c.get(base + "/init.mp4").data[:32] and len(c.get(base + "/00000.m4s").data) > 1000
    assert c.get(base + "/err.log").status_code == 404
    other = login(hr, "B")
    assert other.get(r["url"]).status_code == 404                  # la session appartient à son profil
    assert c.post(f"/api/hls/{r['sid']}/stop").status_code == 200 and not s.dir.exists()


@needs_ffmpeg
def test_re_encoding_starts_exactly_and_is_limited(hr):
    c = login(hr)
    film(hr.MEDIA / "Films/Gladiator (2000).mkv", 20)
    mid = movie(c, "Gladiator")["item_id"]
    hr.CFG.update(max_transcodes=1, encoder="cpu")
    r = c.post(f"/api/hls/{mid}", json={"t": 7, "height": 480}).get_json()
    assert r["copy"] is False and r["start"] == 7 and r["encoder"] == "cpu"
    assert c.post(f"/api/hls/{mid}", json={"height": 480}).status_code == 503
    assert c.post(f"/api/hls/{mid}", json={"height": 480, "old": r["sid"]}).status_code == 200   # un saut remplace sa propre session
    hr.stop_all()


@needs_ffmpeg
def test_graphics_card_failure_falls_back_to_the_processor(hr, monkeypatch):
    c = login(hr)
    film(hr.MEDIA / "Films/Gladiator (2000).mkv", 6)
    mid = movie(c, "Gladiator")["item_id"]
    monkeypatch.setitem(hr.ENCODERS, "nvenc", ["-c:v", "encodeur_absent"])
    hr.CFG["encoder"] = "nvenc"
    assert c.post(f"/api/hls/{mid}", json={"height": 480}).get_json()["encoder"] == "cpu"
    hr.stop_all()


@needs_ffmpeg
def test_conversion_waits_when_it_is_far_ahead(hr, monkeypatch):
    c = login(hr)
    film(hr.MEDIA / "Films/Gladiator (2000).mkv", 40, gop=25)
    mid = movie(c, "Gladiator")["item_id"]
    s = hr.SESSIONS[c.post(f"/api/hls/{mid}", json={}).get_json()["sid"]]
    s.proc.wait(20)
    calls = []
    s.pause = calls.append
    monkeypatch.setattr(hr.module_of("AHEAD"), "AHEAD", 8)
    monkeypatch.setattr(hr.module_of("AHEAD"), "BEHIND", 8)
    s.tidy()
    assert calls == [True] and (s.dir / "00000.m4s").exists()
    s.last_seg = 9
    s.tidy()
    assert calls == [True, False] and not (s.dir / "00000.m4s").exists() and (s.dir / "00008.m4s").exists()
    s.stop()


def test_hdr_is_tone_mapped_and_4k_reduced(hr):
    hr._found["zscale"] = True
    r = {"video": {"codec": "hevc", "h": 2160, "hdr": "pq", "mime": "hvc1.2.4.L150.B0"}}
    cmd = " ".join(hr.transcode_cmd("ffmpeg", "f.mkv", r))
    assert "tonemap" in cmd and "scale=-2:1080" in cmd and "libx264" in cmd
    kept = " ".join(hr.transcode_cmd("ffmpeg", "f.mkv", r, vc=True))     # le navigateur lit le HEVC : image gardée
    assert "-c:v copy" in kept and "hvc1" in kept and "tonemap" not in kept


@needs_ffmpeg
def test_real_hdr_conversion_works(hr):
    if not hr.has_zscale():
        pytest.skip("ffmpeg sans zscale")
    f = hr.MEDIA / "Films/Gladiator (2000).mkv"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=duration=3:size=640x360:rate=25", "-pix_fmt", "yuv420p10le",
                    "-c:v", "libx265", "-x265-params", "log-level=none:colorprim=bt2020:transfer=smpte2084:colormatrix=bt2020nc", str(f)], check=True)
    c = login(hr)
    mid = movie(c, "Gladiator")["item_id"]
    v = c.get(f"/api/tracks/{mid}").get_json()["video"]
    assert v["codec"] == "hevc" and v["hdr"] == "pq" and v["bits"] == 10 and v["mime"].startswith("hvc1.2")
    hr.CFG["encoder"] = "cpu"
    assert c.post(f"/api/hls/{mid}", json={}).get_json()["copy"] is False
    assert c.post(f"/api/hls/{mid}", json={"vc": True}).get_json()["copy"] is True
    hr.stop_all()


@needs_ffmpeg
def test_preview_images_and_ass_subtitles(hr):
    c = login(hr)
    film(hr.MEDIA / "Films/Gladiator (2000).mkv", 25)
    mid = movie(c, "Gladiator")["item_id"]
    r = c.get(f"/preview/{mid}/1")
    assert r.status_code == 200 and r.data[:2] == b"\xff\xd8" and c.get(f"/preview/{mid}/99").status_code == 404
    (hr.MEDIA / "Films/Gladiator (2000).en.ass").write_text(
        "[Script Info]\nScriptType: v4.00+\n\n[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
        "Dialogue: 0,0:00:01.00,0:00:02.00,Default,,0,0,0,,Hello\n")
    s = next(s for s in c.get(f"/api/tracks/{mid}").get_json()["subs"] if s["code"] == "eng")
    assert "Hello" in c.get(s["url"]).get_data(as_text=True)


# ---------- 3.1.0 : bibliothèque, rôles, réglages ----------
def test_next_episode_shows_up_in_resume(hr):
    c = login(hr)
    e1, e2 = lib_of(c)["shows"][0]["seasons"]["1"]
    c.post(f"/api/progress/{e1['item_id']}", json={"pos": 980, "dur": 1000})
    lib = lib_of(c)
    assert lib["cont"][0]["item_id"] == e2["item_id"] and lib["cont"][0]["next"] is True
    assert (lib["shows"][0]["total"], lib["shows"][0]["left"]) == (2, 1)
    c.post(f"/api/progress/{e2['item_id']}", json={"pos": 8, "dur": 1000})      # à peine commencé : il reste proposé
    assert lib_of(c)["cont"][0]["item_id"] == e2["item_id"] and lib_of(c)["cont"][0]["next"] is True
    c.post("/api/drop", json={"key": lib["shows"][0]["key"]})
    assert lib_of(c)["cont"] == []
    c.post("/api/seen-many", json={"ids": [e1["item_id"], e2["item_id"]], "seen": 1})
    lib = lib_of(c)
    assert lib["shows"][0]["left"] == 0 and lib["cont"] == []        # série finie : plus rien à reprendre


def test_light_library_details_and_cache(hr):
    c = login(hr)
    r = c.get("/api/library?lite=1", headers={"Accept-Encoding": "gzip"})
    assert r.headers["Content-Encoding"] == "gzip"
    r = c.get("/api/library?lite=1")
    show = r.get_json()["shows"][0]
    assert "seasons" not in show and "overview" not in show and "S01E02" in show["files"]
    assert c.get("/api/library?lite=1", headers={"If-None-Match": r.headers["ETag"]}).status_code == 304
    full = c.get("/api/item", query_string={"key": show["key"]}).get_json()
    assert len(full["seasons"]["1"]) == 2 and c.get("/api/item?key=rien").status_code == 404


def test_roles(hr):
    admin, user = login(hr, "A"), login(hr, "B")
    ids = {p["name"]: p["id"] for p in admin.get("/api/profiles").get_json()}
    assert [p["role"] for p in admin.get("/api/profiles").get_json()] == ["admin", "user"]
    m = movie(user, "Gladiator")
    assert user.post("/api/badges", json={"name": "x", "keys": [m["key"]]}).status_code == 403
    assert user.post(f"/api/profiles/{ids['B']}", json={"role": "admin"}).status_code == 403
    assert user.get("/api/settings").status_code == 403
    assert user.post(f"/api/progress/{m['item_id']}", json={"pos": 50, "dur": 100}).status_code == 200
    assert admin.post(f"/api/profiles/{ids['A']}", json={"role": "user"}).status_code == 409
    assert admin.delete(f"/api/profiles/{ids['A']}").status_code == 409
    assert user.delete(f"/api/profiles/{ids['A']}").status_code == 403


def test_child_only_sees_allowed_titles(hr):
    admin, kid = login(hr, "A"), login(hr, "Petit")
    pid = kid.get("/api/me").get_json()["id"]
    assert admin.post(f"/api/profiles/{pid}", json={"role": "child", "max_age": 10}).status_code == 200
    g, inc = movie(admin, "Gladiator"), movie(admin, "Inception")
    assert lib_of(kid)["movies"] == [] and lib_of(kid)["videos"] == []           # âge inconnu : caché
    admin.post("/api/age", json={"key": g["key"], "age": 0})
    admin.post("/api/age", json={"key": inc["key"], "age": 12})
    assert [m["title"] for m in lib_of(kid)["movies"]] == ["Gladiator"]
    assert kid.get(f"/stream/{g['item_id']}").status_code == 200
    for url in (f"/stream/{inc['item_id']}", f"/api/tracks/{inc['item_id']}", f"/api/link/{inc['item_id']}", f"/preview/{inc['item_id']}/0"):
        assert kid.get(url).status_code == 403
    assert kid.post(f"/api/hls/{inc['item_id']}", json={}).status_code == 403
    assert kid.get("/api/item", query_string={"key": inc["key"]}).status_code == 404
    assert kid.delete(f"/api/profiles/{pid}").status_code == 403


def test_age_from_tmdb(hr):
    rel = lambda **k: {"release_dates": {"results": [{"iso_3166_1": c, "release_dates": [{"certification": v}]} for c, v in k.items()]}}
    assert hr.age_of(rel(FR="U", US="R")) == 0 and hr.age_of(rel(FR="12")) == 12 and hr.age_of(rel(US="PG-13")) == 12
    assert hr.age_of({"content_ratings": {"results": [{"iso_3166_1": "US", "rating": "TV-MA"}]}}) == 16 and hr.age_of({}) == -1


def test_own_code_colour_and_avatar(hr):
    c = login(hr, pin="1")
    assert c.post("/api/prefs", json={"pin": "2", "old": "0"}).status_code == 403
    assert c.post("/api/prefs", json={"pin": "2", "old": "1", "color": "#3366cc"}).status_code == 200
    r = c.post("/api/avatar", data={"file": (io.BytesIO(png()), "a.png")}, content_type="multipart/form-data").get_json()
    anon = hr.app.test_client()
    p = anon.get("/api/profiles").get_json()[0]
    assert p["avatar"] == r["avatar"] and p["color"] == "#3366cc"
    assert anon.get("/avatar/" + r["avatar"]).status_code == 200 and anon.get("/avatar/secret.key").status_code == 404


def test_other_sites_cannot_act(hr):
    c = login(hr)
    assert c.post("/api/scan", headers={"Origin": "http://mechant.example"}).status_code == 403
    assert c.get("/api/settings", headers={"Host": "mechant.example"}).status_code in (401, 403)


def test_settings_page(hr, monkeypatch):
    c = login(hr)
    monkeypatch.setattr(threading, "Thread", lambda *a, **k: types.SimpleNamespace(start=lambda: None))
    monkeypatch.setattr(hr.module_of("restart"), "restart", lambda: None)
    s = c.get("/api/settings").get_json()
    assert s["folders"] == [str(hr.MEDIA)] and "tmdb_api_key" not in s and s["has_tmdb"] is False
    assert c.get("/api/settings", environ_overrides={"REMOTE_ADDR": "192.168.1.9"}).status_code == 403
    assert c.post("/api/settings", json={"port": 0}).status_code == 400
    assert c.post("/api/settings", json={"vlc_path": "/nulle/part"}).status_code == 400
    r = c.post("/api/settings", json={"port": 5050, "tmdb_api_key": "k" * 32, "folders": [str(hr.MEDIA), "D:\\Films"]}).get_json()
    assert r["restart"] and r["scan"]
    saved = json.loads(hr.CFG_FILE.read_text(encoding="utf-8"))
    assert saved["port"] == 5050 and saved["folders"][1] == "D:/Films" and saved["tmdb_api_key"] == "k" * 32
    c.post("/api/settings", json={"tmdb_api_key": ""})
    assert hr.CFG["tmdb_api_key"] == "k" * 32                          # vide : la clé est gardée
    dirs = c.get("/api/browse", query_string={"path": str(hr.MEDIA)}).get_json()["dirs"]
    assert [d["name"] for d in dirs] == ["Films", "Series"]


def test_config_with_windows_backslashes(hr):
    assert hr.parse_cfg(r'{"folders": ["E:\Films", "D:\new\tv"], "port": 5000}')["folders"] == ["E:/Films", "D:/new/tv"]
    assert hr.parse_cfg(r'{"folders": ["\\\\nas\\films"]}')["folders"] == ["\\\\nas\\films"]
    with pytest.raises(ValueError):
        hr.parse_cfg('{"folders": [')


def test_scan_asked_during_a_scan_is_not_lost(hr, monkeypatch):
    runs = []
    mod = hr.module_of("scan_files")

    def fake():
        runs.append(1)
        if len(runs) == 1:
            hr.run_scan()
    monkeypatch.setattr(mod, "scan_files", fake)
    hr.run_scan()
    assert len(runs) == 2 and hr.status["running"] is False


def test_restore_a_backup(hr):
    login(hr, "Avant")
    b = hr.backup_db("20260101")
    login(hr, "Après")
    assert "restaurée" in hr.restore(b)
    with hr.db() as c:
        assert [r["name"] for r in c.execute("SELECT name FROM profiles")] == ["Avant"]


def test_online_subtitles(hr, monkeypatch):
    c = login(hr)
    mid = movie(c, "Gladiator")["item_id"]
    assert c.get(f"/api/subs/{mid}").status_code == 501
    hr.CFG["opensubtitles_key"] = "k"
    replies = {"GET": {"data": [{"attributes": {"language": "fr", "release": "X", "download_count": 3, "files": [{"file_id": 7}]}}]},
               "POST": {"link": "https://dl.example/x.srt"}}
    monkeypatch.setattr(hr.requests, "request", lambda m, *a, **k: types.SimpleNamespace(status_code=200, raise_for_status=lambda: None, json=lambda: replies[m]))
    monkeypatch.setattr(hr.requests, "get", lambda *a, **k: types.SimpleNamespace(raise_for_status=lambda: None, content=b"1\n00:00:01,000 --> 00:00:02,000\nOk\n"))
    found = c.get(f"/api/subs/{mid}").get_json()
    assert found == [{"file": 7, "name": "X", "count": 3, "lang": "fre"}]
    assert c.post(f"/api/subs/{mid}", json=found[0]).status_code == 200
    s = next(s for s in c.get(f"/api/tracks/{mid}").get_json()["subs"] if "téléchargé" in s["label"])
    assert s["code"] == "fre" and "Ok" in c.get(s["url"]).get_data(as_text=True)


def test_new_files_are_noticed(hr, monkeypatch):
    done = threading.Event()
    w = hr.module_of("QUIET")
    if not w.Observer:
        pytest.skip("watchdog absent")
    monkeypatch.setattr(w, "QUIET", .3)
    monkeypatch.setattr(w, "run_scan", done.set)
    w.restart()
    try:
        time.sleep(.3)
        (hr.MEDIA / "Films/notes.txt").write_text("rien")
        assert not done.wait(.8)                                       # un fichier quelconque ne lance rien
        (hr.MEDIA / "Films/Alien (1979).mkv").write_bytes(b"x")
        assert done.wait(6)
    finally:
        hr.CFG["watch_folders"] = False
        w.restart()


# ---------- application de bureau ----------
def test_window_command_and_closing_rule(hr):
    cmd = hr.window_cmd("msedge.exe", 5000, hr.BASE / "window")
    assert cmd[1] == "--app=http://127.0.0.1:5000/?app=1" and "--window-size=1280,820" in cmd
    (hr.BASE / "window/Default").mkdir(parents=True)
    assert "--window-size=1280,820" not in hr.window_cmd("msedge.exe", 5000, hr.BASE / "window")   # taille retenue ensuite
    hr.CFG.update(on_close="auto", host="127.0.0.1")
    assert not hr.stays()
    hr.CFG["host"] = "0.0.0.0"
    assert hr.stays()
    hr.CFG["on_close"] = "quit"
    assert not hr.stays()


def test_desktop_addresses(hr, monkeypatch):
    c = login(hr)
    far = {"REMOTE_ADDR": "192.168.1.9"}
    assert hr.app.test_client().get("/api/hello").get_json() == {"app": "HomeReel"}
    opened = []
    monkeypatch.setattr(hr.module_of("open_window"), "open_window", lambda: opened.append(1))
    hr.STATE["active"] = True
    anon = hr.app.test_client()
    assert anon.post("/api/desktop/show").status_code == 200 and opened == [1]
    assert anon.post("/api/desktop/show", environ_overrides=far).status_code == 403
    assert anon.post("/api/desktop/show", headers={"Origin": "http://mechant.example"}).status_code == 403
    assert c.post("/api/desktop/quit", environ_overrides=far).status_code == 403          # un téléphone n'éteint pas le PC
    assert c.get("/api/desktop").get_json()["memory"]["server"] > 5
    hr.STATE["active"] = False
    assert c.post("/api/desktop/quit").status_code == 409


def test_light_start_does_not_load_heavy_libraries(hr):
    code = "import sys; sys.path.insert(0, sys.argv[1]); from homereel import server; print([m for m in ('requests', 'guessit', 'PIL.Image') if m in sys.modules])"
    root = str(Path(__file__).resolve().parent.parent)
    out = subprocess.run([sys.executable, "-c", code, root], capture_output=True, text=True, env={**os.environ, "HOMEREEL_HOME": str(hr.BASE)})
    assert out.stdout.strip() == "[]", out.stderr


@pytest.mark.skipif(not sys.platform.startswith("win"), reason="Windows seulement")
def test_windows_tray_and_windows_list(hr):
    from homereel import tray
    t = threading.Thread(target=tray.run, args=(lambda: None, lambda: None, lambda: None, lambda: ""), daemon=True)
    t.start()
    time.sleep(1.5)
    assert t.is_alive() and tray._icon["data"] is not None      # la boucle de messages tourne
    tray.remove()
    assert hr.windows_of(os.getpid()) == []
    assert hr.find_browser()
