# HomeReel

A **local** Plex / Jellyfin-style media library for browsing your movies and TV shows (ripped DVDs) as a grid of posters, without ever hunting for a file name.

Current version: **1.9.0** (see [`CHANGELOG.md`](CHANGELOG.md)) · [Version française](README.md)

## Preview

Screenshots taken with a demo library (generated posters, no real movies).

**Cinema Night**
<p align="center"><img src="docs/screenshots/theme-cinema.png" width="95%" alt="Cinema Night theme"></p>

**Screening Room**
<p align="center"><img src="docs/screenshots/theme-salle.png" width="95%" alt="Screening Room theme"></p>

**Frosted Glass**
<p align="center"><img src="docs/screenshots/theme-verre.png" width="95%" alt="Frosted Glass theme"></p>

<p align="center">
  <img src="docs/screenshots/serie.png" width="62%" alt="Show page">
  <img src="docs/screenshots/mobile.png" width="22%" alt="Mobile version">
</p>
<p align="center">
  <img src="docs/screenshots/fiche.png" width="62%" alt="Movie page">
  <img src="docs/screenshots/lecteur.png" width="34%" alt="Player">
</p>
<p align="center">
  <img src="docs/screenshots/videos.png" width="48%" alt="Videos library: category tiles">
  <img src="docs/screenshots/videos-categorie.png" width="48%" alt="A video category">
</p>
<p align="center"><img src="docs/screenshots/profils.png" width="45%" alt="Who is watching? screen"></p>

## Features

- Automatic scan of your video folders; title, year, season and episode are guessed from file names
- Posters, summaries, genres, ratings and backdrops fetched from [TMDB](https://www.themoviedb.org) and kept locally (works offline afterwards)
- Posters loaded as you scroll, in a light version: the page opens fast, even on a phone
- Detail page: runtime, director, cast, similar titles already in your library, episode names, summaries and thumbnails
- One click on an actor shows all their titles in your library
- One-click fix for a wrong poster
- Resume playback, watched / unwatched, "Continue" row, automatic next episode
- Three themes to choose from (profile menu): Cinema Night, Screening Room, Frosted Glass
- Daily backup of the database (badges, profiles, progress)
- Profiles ("Who is watching?") with an optional code; progress is per profile
- Preferred audio language per profile: the player picks the right track (or subtitles) and a "VF" badge flags movies that have it
- Built-in player: audio language, stereo downmix, playback speed, skip intro on shows, external `.srt` and embedded subtitles (text or image)
- Smooth even with thousands of movies: posters are added in batches as you scroll
- **Personal images**: add your own poster, backdrop or episode image when there is none (or when you prefer yours)
- **"Videos" library** for your short clips (YouTube-style), sorted into category tiles: Garry's Mod, Minecraft…
- Search that ignores accents and punctuation and looks in the title, original title, file name, TMDB collection and badges
- **Badges** to group a whole universe (Star Wars, Despicable Me…), by hand or in one click from a search
- "Diagnostic" page: scan errors, unrecognised titles, duplicates, ignored formats, with movie / show correction
- Playback in the browser (ffmpeg conversion if needed) or in your usual player (VLC…), including from a phone
- No account, no external server: only TMDB requests leave your PC

## Transparency: made with AI

This project was built with the help of an AI (Claude, by Anthropic). The generated code was then **read, tested and checked in full** by the author, who takes responsibility for its content and behaviour.

## Installation (Windows)

1. Install [Python](https://www.python.org/downloads/) 3.10 or newer, ticking **"Add python.exe to PATH"**.
2. In the project folder, copy `config.example.json` to `config.json`.
3. Create a free account on [themoviedb.org](https://www.themoviedb.org), get the **API key** (Settings, then API) and paste it into `config.json`.
4. In `config.json`, set `folders` to the folders holding your videos, using `/` (for example `"E:/Movies"`). Avoid pointing at a whole drive: the scan would be slow.
5. Install the dependencies and run:
   ```
   python -m pip install -r requirements.txt
   python app.py
   ```
   Your browser opens on http://127.0.0.1:5000.

For ffmpeg features (audio track switching, conversion, embedded subtitles), install [ffmpeg](https://ffmpeg.org) (`winget install ffmpeg`), which includes ffprobe.

## `config.json` options

| Option | Purpose |
|---|---|
| `tmdb_api_key` | TMDB API key (v3 key or v4 token) |
| `folders` | Folders to scan (movies and shows) |
| `video_folders` | Folders of the Videos library (short clips). The first subfolder becomes the category |
| `port` | Application port (5000 by default) |
| `open_browser` | Open the browser at launch |
| `vlc_path` | Path to VLC for "Open in the PC player" (default player otherwise) |
| `host` | `127.0.0.1`: this PC only. `0.0.0.0`: the whole local network |
| `backups_keep` | Number of database backups to keep (5 by default) |

## Access from a phone or TV

1. In `config.json`, set `"host": "0.0.0.0"` and restart HomeReel. The console should print `Running on all addresses (0.0.0.0)`.
2. Find the PC address with `ipconfig`: use the **IPv4 address of the Wi-Fi or Ethernet adapter that is actually connected** (for example `192.168.1.49`). Ignore virtual adapters (VirtualBox, VPN…).
3. Allow the port in the firewall, from an **administrator** PowerShell:
   ```
   New-NetFirewallRule -DisplayName "HomeReel" -Direction Inbound -Protocol TCP -LocalPort 5000 -Action Allow -Profile Private -RemoteAddress LocalSubnet
   ```
   The rule only applies to **Private** networks and to devices on the same network.
4. On the phone, on the **same Wi-Fi** (not mobile data, no VPN, not a guest network), open `http://192.168.1.49:5000` with your PC address and pick your profile.

Notes:
- `127.0.0.1` always means the device you type it on: on a phone it never reaches the PC.
- The PC address can change when the router restarts: run `ipconfig` again if the phone stops finding it.
- Without a code, anyone on your network can open a profile: set a code on profiles if guests use your Wi-Fi. The connection is plain HTTP, so a code is not real protection.
- On a PC, "Open in the PC player" launches your usual player. On a phone, "Open in a player" offers VLC, MX Player, the Android app picker, or copying the link (to paste into "Network stream"), using a temporary 6-hour link. That mode plays every format, audio track and subtitle, but progress is not saved.
- **Never expose HomeReel to the internet** (no port forwarding on your router).

## Playback

- **Formats**: when the browser can play a movie as is, the native player is used (full progress bar, instant seeking). That includes AC3 audio on most desktop browsers, which HomeReel asks the browser about. Otherwise HomeReel converts on the fly with ffmpeg: clicking the progress bar restarts the conversion at that point (1 to 2 seconds).
- **Audio**: the player lists the file's tracks (for example "French · AC3 5.1"). Switching tracks or choosing the stereo downmix starts a conversion from where you are.
- **Subtitles**: `.srt` files next to the video (`Movie.mkv`, `Movie.fr.srt`) and text subtitles embedded in `.mkv`. Extracting an embedded subtitle can take a moment the first time.
- **Image subtitles** (DVD, Blu-ray): listed as "image, burned in". Choosing one makes ffmpeg **burn the text into the video**, which needs re-encoding: heavier on the processor, and playback restarts. They are never picked automatically.
- **Unconverted DVDs**: `.iso` files and `VIDEO_TS` folders are listed and open in VLC (set `vlc_path`).

## Interface and themes

The header keeps only the essentials: logo, **Movies / Shows**, search (shortcut **/**), a **Filters** button (genre, sort, "only in my language") and your **avatar**. The avatar opens the profile menu: preferred audio language, theme, "Refresh library", "Diagnostic", "Change profile". At the top of the library, a large banner offers to **resume** the last movie or episode in progress, followed by a row of the others.

Three themes, chosen from the profile menu (remembered on each device):

| Theme | Mood |
|---|---|
| **Cinema Night** | Near-black background, a single red accent, bold sans-serif titles: the posters do all the work |
| **Screening Room** | Plum, cream and gold, serif titles, rounded corners, ticket-shaped badges |
| **Frosted Glass** | Graphite, translucent blurred panels; a movie page takes the dominant colour of its poster |

All styling lives in `static/style.css`, driven by variables: adding a theme means adding a `[data-theme="..."]` block and one line in the `THEMES` list of `static/app.js`.

## Player controls

When the native player is used, it has its own controls. During a conversion, HomeReel shows its own: a progress bar over the whole duration, play / pause, volume, fullscreen. Shortcuts while the player is open: **space** or **K** play / pause, **← →** back / forward 10 seconds, **↑ ↓** volume, **[ ]** playback speed, **F** fullscreen, **M** mute.

**Fast-forwarding with the arrows**: several presses in a row (or a held key) add up, with the target time shown on screen, then a single jump happens a fraction of a second after the last press. During a conversion, a jump inside the part already loaded is immediate; beyond it, the conversion restarts there while the last frame stays on screen (instead of a black screen).

**Skip intro**: in an episode's settings, "Début ici" then "Fin ici" record the show's intro. After that, a "Skip intro" button appears during each episode's intro. If the file has a chapter named "intro", "opening" or "générique", it is used automatically.

On the next scan, already saved pages are completed (runtime, director, cast, similar titles) with one TMDB request per movie.

## Profiles

At launch HomeReel shows "Who is watching?". The first profile is created from the PC; after that only the PC hosting HomeReel can add more. Each profile has its own progress, "Continue" row and watched marks. The code is optional (forgotten code: run `python app.py reset-pin ProfileName` on the PC); the session is kept for 30 days on the device; "Change profile" signs out.

Each profile also has a **preferred audio language** ("Audio" list at the top). When opening a movie, the player picks the track in that language if it exists, otherwise subtitles in that language, otherwise it warns you. A badge ("VF" for French) flags movies that have it, and the "With my language" filter isolates them. Tracks are read by ffprobe in the background after each scan, once per file.

## Search and badges

Search ignores accents and punctuation and looks in the French title, the **original title**, the **file name**, the **TMDB collection** and the badges. Words can be in any order.

Under the top bar, **badges** (pills) group movies of the same universe. Click one to filter, click again to clear. There are two kinds:

- **TMDB collections**, added automatically. TMDB sometimes splits one universe into several collections (for example the Minions movies and the Despicable Me movies).
- **Your own badges**, to join what TMDB separates. Type a search (for example `star wars`): a bar offers "Add these movies" to a badge whose name is pre-filled. Or, on a movie page, type a name in "Add a badge…". The cross on a badge removes it from that movie.

A movie can have several badges. Badges are shared between profiles; an empty badge disappears.

If a configured folder is missing (unplugged drive), the scan deletes nothing: library, badges and progress are kept and the Diagnostic flags the folder.

## Personal images

On a movie or show page, under the poster: **Add / Change poster**, **Add / Change backdrop**, and **Restore original images**. In the episode list, the 🖼 button on the right of each episode changes its thumbnail (↺ restores it). Pick an image file (JPEG, PNG, WebP… 10 MB maximum): HomeReel resizes it (poster 600 px, backdrop 1280 px, episode 480 px) and saves it in the `custom/` folder.

A personal image takes priority over TMDB's and is never overwritten by an update. Handy for a title TMDB does not know: a page without a poster finally shows your tile. Images are deleted with the title when it leaves the library. **Remember to back up `custom/`**: it is not part of the database backups.

## Videos library

A third tab, **Videos**, for short clips that have nothing to do with TMDB: gameplay captures, downloaded YouTube videos, edits…

1. In `config.json`, add `"video_folders": ["D:/Videos"]` (a list of folders).
2. Sort the clips: **each subfolder becomes a category**, for example `D:/Videos/Garry's Mod/…` and `D:/Videos/Minecraft/…`. Files at the root go to "No category".
3. Run "Refresh library" (avatar menu).

The tab first shows **category tiles** with the number of videos. Click one to open it. You can also:

- create a category with **+ New category**, rename or delete it (only categories created here can be renamed or deleted; folder-based ones follow the folder);
- change a **category image** (otherwise it uses the thumbnail of its first video);
- file a video into a category from its page ("Category" list), which takes priority over its folder, and change its **thumbnail** (by default a frame of the clip taken by ffmpeg, kept in `cache/vthumbs/`);
- search across all videos with the search bar.

Videos use the same player as movies (audio, speed, fullscreen, external player on a phone). They are never looked up on TMDB, do not appear in "Resume", and have no badges or diagnostic.

## Diagnostic

The **Diagnostic** button shows what the last scan found: files that caused problems, ignored formats (`.vob`, `.rmvb`, `.asf`), movies split over several files (grouped as "versions"), different files showing the same TMDB page (often a wrong match) and titles not recognised on TMDB. For the latter, "It's a movie" or "It's a show" fixes the classification, and "Page" opens the page so you can pick the right poster.

## Backups

The backup only contains the database. Your **personal images** live in the `custom/` folder: copy it separately from time to time.

Once a day HomeReel copies `homereel.db` (library, badges, profiles, progress, poster corrections) into `backups/` and keeps the latest 5 (`backups_keep`). To restore: stop HomeReel, copy a backup over `homereel.db`, restart.

## Suggested layout

```
Movies/
  Gladiator (2000).mkv
Series/
  Breaking Bad/
    Season 01/
      S01E01.mkv
```

The cleaner the names, the more reliable the recognition. A file is classed as a **show** if it carries a season number (`S01E02`, a `Season 01` folder) or if its path contains "Series", "Season" or "Episode"; otherwise it is a movie. A show is identified by its **title**: years in folder names (`1998`, `1999-2000`) no longer split it into several entries. Put the season number in file names (`S02E05`) or folder names (`Season 02`).

Scanned formats: `.mkv`, `.mp4`, `.avi`, `.m4v`, `.mov`, `.webm`, `.wmv`, `.mpg`, `.mpeg`, `.ts` and `.mts` (above 50 MB), `.m2ts`, `.flv`, `.divx`, `.ogv`, `.3gp`, `.iso` and `VIDEO_TS` folders.

## Troubleshooting

| Problem | Fix |
|---|---|
| `pip` is not recognised | Python is not on the PATH. Reinstall it ticking "Add python.exe to PATH", reopen PowerShell, use `python -m pip` |
| Windows blocks `HomeReel.bat` | In PowerShell, in the project folder: `Get-ChildItem -Recurse \| Unblock-File`, or run `python app.py` |
| No posters | Check the TMDB key in `config.json`: the text at the top right says "missing" or "refused". Also check that `cache/` fills up |
| A disk movie does not show up | Open "Diagnostic": scan errors, ignored formats. Also look in the Shows tab (a movie can be misclassified) and click "Refresh" after adding files |
| A movie shows another movie's poster | TMDB picked the wrong result (common with titles like "Episode VII"). Open "Diagnostic", "same TMDB page" section, then "Fix" or "This isn't the right one?" on the page. The file name is shown under the title |
| I lost my badges or progress | Stop HomeReel, copy the latest file from `backups/` over `homereel.db` |
| Wrong poster | Open the page, click "This isn't the right one?" |
| The phone "spins forever" | Use the PC IP address (never `127.0.0.1`), set `host` to `0.0.0.0`, create the firewall rule, check you are on the same Wi-Fi |
| Cannot create a profile from the phone | Once the first profile exists, only the PC hosting HomeReel can add more |
| Forgotten profile code | On the PC: `python app.py reset-pin ProfileName` removes the code |
| No sound on the phone (greyed volume) | The movie has AC3 or DTS audio the phone browser cannot play: install ffmpeg on the PC (automatic stereo conversion), or open it in VLC |
| The video does not play | Install ffmpeg, or open it in an external player ("Open in a player" button) |
| "Open in a player" only opens the browser | No phone app accepts video links: install VLC and pick "VLC", or use "Copy link" then "Network stream" in the player |

**No `.exe` provided**: Windows (Smart App Control) blocks unsigned programs, which is the case of any home-made `.exe`. Run the app with Python.

## Known limits

- TMDB collections do not cover a whole universe: that is what personal badges are for
- A movie converted on the fly has no native bar: HomeReel's bar covers the whole duration, but a click restarts the conversion at that point (1 to 2 seconds)
- Image subtitles (DVD, Blu-ray) can only be burned into the video: heavier conversion, no size or colour settings
- There is no automatic intro detection: it comes from a file chapter or from what you record
- A ffmpeg conversion uses the processor; surround sound depends on the device (a phone downmixes it to stereo)
- A profile code is not real protection: the connection stays plain HTTP on the local network

## Development

| File | Role |
|---|---|
| `app.py` | Entry point (`python app.py`) |
| `homereel/core.py` | Configuration, database, shared objects |
| `homereel/scan.py` | Folder scan, movie / show classification, diagnostic |
| `homereel/tmdbapi.py` | TMDB pages, posters and episodes |
| `homereel/profiles.py` | Profiles, codes, sessions, temporary links |
| `homereel/library.py` | Library, posters, badges, progress |
| `homereel/media.py` | Tracks, subtitles, conversion |
| `homereel/art.py` | Personal images and image serving |
| `homereel/videos.py` | Videos library: scan, categories, thumbnails |
| `homereel/backup.py` | Daily backup |
| `static/index.html` | Interface: page structure |
| `static/style.css` | Interface: styles and three themes |
| `static/app.js` | Interface: logic (library, movie page, player, profiles) |
| `static/theme.js` | Applies the theme before the page is drawn |
| `tests/` | Automated tests |

```
python -m pip install -r requirements-dev.txt
python -m pytest
```

Interface test (Node.js 18 or newer): it starts HomeReel with a small fake library, opens the page in jsdom and checks the main journeys (profiles, search, badges, themes, movie page, player, diagnostic).

```
cd tests/ui
npm install
npm test
```

Tests cover the scan, profiles, progress, temporary links, subtitles, tracks, badges, backups and the serving of interface files. Those using real video files need ffmpeg and ffprobe and are skipped if absent. They also run on GitHub on every push (Actions tab). To use another data folder (config, database, cache), set the `HOMEREEL_HOME` environment variable.

## Personal files (not versioned)

`config.json` (API key, paths), `secret.key` (session key), `homereel.db` (library, profiles, progress), `custom/` (your personal images), `backups/` and `cache/` are ignored by Git. Never publish your TMDB key.

## Credits

This product uses the TMDB API but is not endorsed or certified by TMDB.
