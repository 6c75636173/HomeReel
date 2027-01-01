# HomeReel, Python version

The complete version, which also serves the phones and TVs in the house. For simple use on the PC, prefer [`HomeReel.exe`](../README.en.md): both share the same library. · [Français](version-python.md)

| Home | Every collection, below the movies | Movie page |
|---|---|---|
| ![Home](python-accueil.png) | ![Every collection, below the movies](python-sagas.png) | ![Movie page](python-fiche.png) |

<sub>Screenshots taken with made-up movies and posters.</sub>

**In this guide**: [Features](#features) · [Installation (Windows)](#installation-windows) · [Desktop application](#desktop-application) · [config.json options](#configjson-options) · [Access from a phone or TV](#access-from-a-phone-or-tv) · [Playback](#playback) · [Interface and themes](#interface-and-themes) · [Player controls](#player-controls) · [Profiles](#profiles) · [Search and badges](#search-and-badges) · [Personal images](#personal-images) · [Videos library](#videos-library) · [Diagnostic](#diagnostic) · [Backups](#backups) · [Suggested layout](#suggested-layout) · [Troubleshooting](#troubleshooting) · [Known limits](#known-limits) · [Development](#development) · [Personal files (not versioned)](#personal-files-not-versioned)

## Features

- Automatic scan of your video folders; title, year, season and episode are guessed from file names
- Posters, summaries, genres, ratings and backdrops fetched from [TMDB](https://www.themoviedb.org) and kept locally (works offline afterwards)
- Posters loaded as you scroll, in a light version: the page opens fast, even on a phone
- Detail page: runtime, director, cast, similar titles already in your library, episode names, summaries and thumbnails
- One click on an actor shows all their titles in your library
- One-click fix for a wrong poster
- Resume playback, titles in progress on the home page, next episode with a countdown
- All movies in a single grid, then every collection below; same for shows
- **Settings page**, new files added automatically, renamed files keep their progress
- Roles: administrator, user or **child** (only titles suitable for their age)
- **TV mode**: everything works with a remote or the arrow keys
- Four themes (profile menu): Cinema Night, Screening Room, Frosted Glass, Broad Daylight
- Daily backup of the database (badges, profiles, progress)
- Profiles ("Who is watching?") with an optional code; progress is per profile
- Preferred audio language per profile: the player picks the right track (or subtitles) and a "VF" badge flags movies that have it
- Full-window player: audio language, quality, speed, seek previews, skip intro, external (`.srt`, `.vtt`, `.ass`), embedded or online subtitles
- On-the-fly conversion on the graphics card when possible, HDR adapted to normal screens
- Smooth even with thousands of movies: posters are added in batches as you scroll
- **Personal images**: add your own poster, backdrop or episode image when there is none (or when you prefer yours)
- **"Videos" library** for your short clips (YouTube-style), sorted into category tiles: Garry's Mod, Minecraft…
- Search that ignores accents and punctuation and looks in the title, original title, file name, TMDB collection and badges
- **Badges** to group a whole universe (Star Wars, Despicable Me…), by hand or in one click from a search
- "Diagnostic" page: scan errors, unrecognised titles, duplicates, ignored formats, with movie / show correction
- Playback in the browser (ffmpeg conversion if needed) or in your usual player (VLC…), including from a phone
- No account, no external server: only TMDB requests leave your PC

## Installation (Windows)

1. Download the project ([source code of the latest release](https://github.com/6c75636173/HomeReel/releases/latest)) and install [Python](https://www.python.org/downloads/) 3.10 or newer, ticking **"Add python.exe to PATH"**.
2. In the project folder, open PowerShell and run:
   ```
   python installer.py
   ```
   HomeReel opens in its own window, with shortcuts on the desktop and in the Start menu. Create your profile: the first one is the administrator.
3. On the **Settings** page ("Réglages", in the avatar menu), add your movie and show folders. Avoid a whole drive: the scan would be slow.
4. For posters and summaries, get a free **API key** on [themoviedb.org](https://www.themoviedb.org) (Settings, then API) and paste it there.
5. For formats your browser cannot play, install [ffmpeg](https://ffmpeg.org): `winget install ffmpeg`.

**Updating**: replace the project files but keep `config.json`, `homereel.db`, `secret.key`, `custom/`, `cache/` and `backups/`, then run `python installer.py`. Your first profile becomes the administrator, the others become users.

## Desktop application

The window uses Edge, already part of Windows, without tabs or address bar. Closing it quits HomeReel, unless other devices at home have access: the server then stays next to the clock. Settings: start with Windows (off by default), what closing does, current memory use. Shortcuts: **Ctrl+F** search, **Ctrl+1 / 2 / 3** tabs, **Ctrl+,** settings, arrow keys between posters, right-click for quick actions. While a movie plays, or 30 seconds after the window is minimised, posters leave memory.

To uninstall: `python installer.py --retirer`. In a console or on another system, `python app.py` works in the browser; the terminal lists the scanned folders, the number of titles, and every downloaded image with its file path. Images already there are not downloaded again: delete the `.jpg` files in `cache/` to fetch them all again.

## `config.json` options

Everything is available on the **Settings** page, on the PC hosting HomeReel, with an administrator profile. The file can still be edited by hand while HomeReel is stopped:

| Option | Purpose |
|---|---|
| `tmdb_api_key` | TMDB API key (v3 key or v4 token) |
| `folders` | Folders to scan (movies and shows) |
| `video_folders` | Folders of the Videos library (short clips), never scanned as movies. The first subfolder becomes the category |
| `port` | Application port (5000 by default) |
| `open_browser` | Open the browser at launch (console only) |
| `on_close` | Window closed: `auto` (keep running if the home has access), `quit` or `tray` |
| `vlc_path` | Path to VLC for "Open in the PC player" (default player otherwise) |
| `host` | `127.0.0.1`: this PC only. `0.0.0.0`: the whole local network |
| `backups_keep` | Number of database backups to keep (5 by default) |
| `watch_folders` | Adds new files by itself, 30 seconds after they finish copying |
| `encoder` | Conversion with `auto`, `cpu`, `nvenc`, `qsv`, `amf` or `videotoolbox` |
| `max_transcodes` | Simultaneous video conversions (2 by default) |
| `opensubtitles_key` | OpenSubtitles.com API key, to search subtitles (optional) |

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

- **Direct play**: the browser gets the file as is when it can play it. HomeReel asks it about the codec (HEVC, AV1, AC3…) instead of converting to be safe.
- **Conversion**: otherwise ffmpeg converts on the fly. When only the sound is a problem (DTS), the picture is kept as is. The conversion pauses when it is 90 seconds ahead and deletes what has been watched: a few minutes of video on disk, never the whole movie.
- **Graphics card**: NVIDIA, Intel and AMD are tried at launch, with the processor as a fallback.
- **HDR and 4K**: converted HDR is tone-mapped (if your ffmpeg has `zscale`). Without a graphics card, 4K is reduced to 1080p.
- **Subtitles**: `.srt`, `.vtt`, `.ass` next to the video, embedded text tracks, or an online search with a free OpenSubtitles.com key.
- **Image subtitles** (DVD, Blu-ray) are burned into the picture, which needs re-encoding. They are never picked automatically.
- **Unconverted DVDs**: `.iso` files and `VIDEO_TS` folders open in the PC player (VLC recommended).

## Interface and themes

The home page offers to **resume** your last title or play the next episode, then shows **all your movies** in a single grid. **All your collections** come below, after a discreet separator. The Shows tab works the same way. Posters show progress, a tick when watched, and the number of episodes left. The browser's **Back** button closes the player, then the page. On a phone, the tabs move to the bottom.

| Theme | Mood |
|---|---|
| **Cinema Night** | Near-black background, a single red accent, bold sans-serif titles |
| **Screening Room** | Plum, cream and gold, serif titles, ticket-shaped badges |
| **Frosted Glass** | Graphite, translucent blurred panels; a movie page takes the colour of its poster |
| **Broad Daylight** | Light theme with a teal accent |

All styling lives in `static/style.css`, driven by variables: adding a theme means adding a `[data-theme="..."]` block and one line in the `THEMES` list of `static/app.js`.

## Player controls

**Space** or **K** play / pause, **← →** 10 seconds (presses add up), **↑ ↓** volume, **M** mute, **[ ]** speed, **F** fullscreen, **N** next episode, **Esc** back. By touch: tap to show the controls, double-tap left or right to jump.

**Skip intro**: in the player settings of an episode, "Début ici" then "Fin ici" record the show's intro. A chapter named "intro", "opening" or "générique" is used automatically.

## Profiles

The first profile is the **administrator**. After that, profiles can only be created from the PC hosting HomeReel. Each has its own progress, audio language, photo or colour, and an optional code (forgotten code: `python app.py reset-pin ProfileName` on the PC).

| Role | Can do |
|---|---|
| **Administrator** | Everything: pages, images, badges, categories, diagnostic, roles. Settings also require being on the PC |
| **User** | Watch, mark as watched, record an intro, search subtitles |
| **Child** | See only titles allowed for their age; the server refuses the others |

Ages come from TMDB (French rating, otherwise American). **A title of unknown age is hidden from children**; an administrator can set it from the "⋯" menu of its page. Give adult profiles a code, or a child can open them.

## Search and badges

Search ignores accents and punctuation and looks in the French title, the **original title**, the **file name**, the **TMDB collection** and the badges. Words can be in any order.

Below the grid, the **Sagas** part groups movies of the same universe; they also stay visible one by one above. Click one to open it in release order; **Tous les films** or **Esc** brings you back to the same place. To find one quickly, type its name in the search. There are two kinds:

- **TMDB collections** with at least two movies, added automatically. TMDB sometimes splits one universe into several collections (for example the Minions movies and the Despicable Me movies).
- **Your own badges**, to join what TMDB separates. Type a search (for example `star wars`): a bar offers "Add these movies" to a badge whose name is pre-filled. Or use the "⋯" menu of a movie page. The cross on a badge removes it from that movie.

A movie can have several badges. Badges are shared between profiles; an empty badge disappears.

If a configured folder is missing (unplugged drive), the scan deletes nothing: library, badges and progress are kept and the Diagnostic flags the folder.

## Personal images

The "⋯" menu of a movie, show or episode changes its images or restores the original ones. Pick an image file (JPEG, PNG, WebP… 10 MB maximum): HomeReel resizes it (poster 600 px, backdrop 1280 px, episode 480 px) and saves it in the `custom/` folder.

A personal image takes priority over TMDB's and is never overwritten by an update. Handy for a title TMDB does not know: a page without a poster finally shows your tile. Images are deleted with the title when it leaves the library. **Remember to back up `custom/`**: it is not part of the database backups.

## Videos library

A third tab, **Videos**, for short clips that have nothing to do with TMDB: gameplay captures, downloaded YouTube videos, edits…

1. In the settings, add the folder to the **Vidéos** list (or `"video_folders": ["D:/Videos"]` in `config.json`). It then shows up neither in Movies nor in Shows, even if it is also in their list or inside a larger folder.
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

Once a day HomeReel copies `homereel.db` (library, badges, profiles, progress, poster corrections) into `backups/` and keeps the latest 5 (`backups_keep`). To restore: stop HomeReel, run `python app.py restore homereel-YYYYMMDD.db`. Do not copy the file by hand: the database has companion files (`-wal`, `-shm`) that must go at the same time.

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

**`HomeReel.exe` is blocked by Windows?** Smart App Control can refuse unsigned programs. This version runs through Python and Edge, both signed, so it is not affected.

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
| `HomeReel.pyw` | Desktop application |
| `app.py` | Console entry point |
| `installer.py` | Libraries and Windows shortcuts |
| `homereel/desktop.py` | Window, single instance, start with Windows |
| `homereel/tray.py` | Icon next to the clock |
| `homereel/server.py` | Shared startup |
| `homereel/core.py` | Configuration, database, shared objects |
| `homereel/scan.py` | Folder scan, movie / show classification, diagnostic |
| `homereel/tmdbapi.py` | TMDB pages, posters and episodes |
| `homereel/profiles.py` | Profiles, codes, sessions, temporary links |
| `homereel/library.py` | Library, posters, badges, progress |
| `homereel/media.py` | Tracks, subtitles, previews |
| `homereel/hls.py` | On-the-fly conversion (HLS), graphics card, HDR |
| `homereel/subs.py` | Online subtitle search |
| `homereel/moves.py` | Renamed or moved files |
| `homereel/settings.py` | Settings page |
| `homereel/watcher.py` | Folder watching |
| `homereel/art.py` | Personal images and image serving |
| `homereel/videos.py` | Videos library: scan, categories, thumbnails |
| `homereel/backup.py` | Daily backup |
| `static/index.html` | Interface: page structure |
| `static/style.css` | Interface: styles and four themes |
| `static/app.js` | Interface: startup, themes, sign-in |
| `static/js/` | Interface: library, title page, player, videos, settings, navigation |
| `static/vendor/` | hls.js (Apache 2.0), bundled: no CDN |
| `static/theme.js` | Applies the theme before the page is drawn |
| `tests/` | Automated tests |

```
python -m pip install -r requirements-dev.txt
python -m pytest
```

Interface test (Node.js 20 or newer): it starts HomeReel with a small fake library, opens the page in jsdom and checks the main journeys (profiles, search, badges, themes, movie page, player, diagnostic).

```
cd tests/ui
npm install
npm test
```

Tests cover the scan, profiles, progress, temporary links, subtitles, tracks, badges, backups and the serving of interface files. Those using real video files need ffmpeg and ffprobe and are skipped if absent. They also run on GitHub on every push (Actions tab). To use another data folder (config, database, cache), set the `HOMEREEL_HOME` environment variable.

## Personal files (not versioned)

`config.json` (API key, paths), `secret.key` (session key), `homereel.db` (library, profiles, progress), `custom/` (your personal images), `backups/` and `cache/` are ignored by Git. Never publish your TMDB key.

