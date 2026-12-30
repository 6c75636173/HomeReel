"""Lance HomeReel sur un port libre avec une petite bibliothèque factice (pour les tests de l'interface)."""
import json
import logging
import os
import socket
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

tmp = Path(tempfile.mkdtemp())
media, home = tmp / "media", tmp / "home"
home.mkdir()
for rel in ["Films/Gladiator (2000).mkv", "Films/Inception (2010).mkv", "Films/Star Wars Episode IV (1977).mkv",
            "Films/Star Wars Episode V (1980).mkv", "Films/Rogue One - A Star Wars Story.mkv",
            "Series/South Park/Saison 01/South.Park.S01E01.mkv", "Series/South Park/Saison 01/South.Park.S01E02.mkv"]:
    f = media / rel
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_bytes(b"x" * 100)
vids = tmp / "videos"
for rel in ["Garry's Mod/Prop hunt.mp4", "Minecraft/Base secrète.mp4", "Minecraft/Redstone.mp4", "Divers.mp4"]:
    f = vids / rel
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_bytes(b"x" * 100)
(home / "config.json").write_text(json.dumps({"tmdb_api_key": "COLLE_TA_CLE_ICI", "folders": [str(media)], "video_folders": [str(vids)]}))
os.environ["HOMEREEL_HOME"] = str(home)

from homereel import art, core, hls, library, media as _media, profiles, scan, settings, subs, tmdbapi, videos  # noqa: E402,F401
from PIL import Image  # noqa: E402

core.init()
scan.scan_files()
videos.scan_videos()
Image.new("RGB", (500, 750), (150, 40, 60)).save(core.CACHE / "movie_1.jpg")
Image.new("RGB", (780, 439), (40, 60, 150)).save(core.CACHE / "movie_1_bg.jpg")
with core.db() as c:
    c.execute("""UPDATE meta SET title='Gladiator', poster='movie_1.jpg', backdrop='movie_1_bg.jpg', overview='Un général trahi.',
                 genres='Action, Drame', vote=8.1, tmdb_id=1, orig='Gladiator', collection='' WHERE key LIKE 'movie:gladiator%'""")
    c.execute("UPDATE meta SET collection='Star Wars Collection' WHERE key LIKE 'movie:star wars%'")
    c.execute("""UPDATE meta SET runtime=135, director='Grace Hopper', actors='Ada Lovelace, Alan Turing', similar='2'
                 WHERE key LIKE 'movie:gladiator%'""")
    c.execute("""UPDATE meta SET tmdb_id=2, actors='Ada Lovelace', similar='1', year=2010
                 WHERE key LIKE 'movie:inception%'""")

with socket.socket() as s:
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
print(f"READY http://127.0.0.1:{port}", flush=True)
logging.getLogger("werkzeug").setLevel(logging.ERROR)
core.app.run(host="127.0.0.1", port=port, threaded=True, use_reloader=False)
