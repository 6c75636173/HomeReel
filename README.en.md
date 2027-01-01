<div align="center">

<img src="docs/icone.png" width="96" alt="">

# HomeReel

**Your movies and shows, on your PC, in a beautiful library.**
Free, open source, no account, no subscription. You pick your folders, HomeReel takes care of the posters.

[![Download](https://img.shields.io/badge/Download-HomeReel-E5484D?style=for-the-badge)](https://github.com/6c75636173/HomeReel/releases/latest)

![Windows 10 and 11](https://img.shields.io/badge/Windows-10%20and%2011%20(64--bit)-3D86FF)
![C++20](https://img.shields.io/badge/C%2B%2B-20-8B5CF6)
![MIT licence](https://img.shields.io/badge/licence-MIT-22A35A)
![Status: beta](https://img.shields.io/badge/status-beta-F97316)
[![Tests](https://github.com/6c75636173/HomeReel/actions/workflows/tests.yml/badge.svg)](https://github.com/6c75636173/HomeReel/actions/workflows/tests.yml)

[Features](#features) · [Installation](#installation) · [Naming files](#naming-your-files) · [Privacy](#privacy) · [Questions](#questions) · [What's new (French)](CHANGELOG.md) · [Français](README.md)

<img src="docs/accueil.png" alt="HomeReel's home screen: a movie to resume, titles in progress and recent additions">

</div>

> [!IMPORTANT]
> The Windows app is in **beta**, and its interface is **in French only** for now. If you already use HomeReel, copy your folder before switching to this version.

## Features

### Watch

<div align="center"><img src="docs/lecture.gif" alt="One click on Resume starts the movie at 47 minutes, with its subtitles"></div>

- **Resume where you stopped**, with the next episode offered at the end.
- **The right language by itself**: your preferred audio track, or else subtitles in that language.
- **All common formats** with nothing else to install: the [mpv](https://mpv.io) engine is included.
- **Skip the intro**: mark its start and end once, and the button shows up in every episode.

### Find

| A movie | A show |
|---|---|
| ![Movie page: summary, rating, runtime, cast](docs/fiche.png) | ![Show page: seasons and episodes](docs/serie.png) |
| **The whole library** | **The player** |
| ![End of the movie grid, then every collection](docs/films.png) | ![Player controls and subtitle choice](docs/lecteur.png) |

- **Posters, summaries, ratings and cast** come from [TMDB](https://www.themoviedb.org), then stay on your PC.
- **All your titles in a single grid**, then all your collections gathered below.
- **A forgiving search**: accents, punctuation, original title, collection or actor.
- **Badges** to gather a whole universe, on top of the collections found automatically.
- **Wrong page?** Search for the right title and pick it from the list.
- **A renamed or moved file** keeps its progress.

### Share the PC

<div align="center"><img src="docs/profils.png" width="720" alt="The Who is watching? screen with four profiles"></div>

- **One profile per person**, with their own progress, language and optional code.
- **A child profile** only sees titles suitable for their age. The age is set in the [Python version](docs/python-version.en.md#profiles).

### Make it yours

<div align="center"><img src="docs/themes.gif" alt="The four themes: Cinema Night, Screening Room, Midnight Blue, Broad Daylight"></div>

Four themes: **Cinema Night**, **Screening Room**, **Midnight Blue** and **Broad Daylight**.

<sub>Screenshots taken in a test environment, with made-up movies and posters. The window frame is recreated, and the loading time is cut from the playback animation.</sub>

## Installation

**You need** 64-bit Windows 10 or 11.

1. Download `HomeReel.zip` from the [latest release](https://github.com/6c75636173/HomeReel/releases/latest).
2. Extract the **whole** folder: `HomeReel.exe` needs `libmpv-2.dll` next to it.
3. Run `HomeReel.exe`, create your profile, then choose your folders.
4. For posters, get a free key on [themoviedb.org](https://www.themoviedb.org) (Settings, then API) and paste it in the settings ("Réglages").

The app is not signed, so Windows may show a warning or block it. Do not turn off your protection: [build HomeReel yourself](#building) or use the [Python version](docs/python-version.en.md).

**Already using HomeReel?** Put the files in your current folder, next to `config.json` and `homereel.db`. Your library, profiles and progress are picked up.

### Shortcuts

| Library | | Player | |
|---|---|---|---|
| **Arrows**, **Enter** | Move, open | **Space** | Play, pause |
| **Esc** | Back | **← →** | 10 s back or forward (**Ctrl**: 60 s) |
| **Ctrl + F** or **/** | Search | **↑ ↓**, **M** | Volume, mute |
| **Ctrl + 1**, **Ctrl + 2** | Movies, shows | **A**, **S** | Language, subtitles |
| **F5** | Refresh folders | **N** | Next episode |
| **Right-click** | Quick actions | **[ ]** | Speed |
| **F11** | Full screen | **F** | Full screen |

## Two versions, one library

`HomeReel.exe` is the one to use on the PC. The older, more complete **Python version** also serves your phone and TV. Both share the same database, so you can switch between them.

<div align="center"><img src="docs/telephone.png" width="440" alt="HomeReel open on a phone, with the Python version"></div>

| | `HomeReel.exe` | Python version |
|---|:---:|:---:|
| Movies, shows, search, badges, profiles | ✅ | ✅ |
| Nothing else to install | ✅ | Python, plus ffmpeg for some formats |
| Phones and TVs in the house | | ✅ |
| Personal clips, sorted by category | | ✅ |
| Changing a poster, setting roles and ages | | ✅ |
| Online subtitles, diagnostic page | | ✅ |

**[Install the Python version →](docs/python-version.en.md)**

## Naming your files

```
Films/
  Gladiator (2000).mkv
  Gladiator (2000).fr.srt
Series/
  Breaking Bad/
    Saison 01/
      S01E01.mkv
```

A clean name gets the right page: title and year for a movie, season and episode for a show.

## Privacy

- **No HomeReel account, no statistics.** Your videos never leave your PC.
- **A single connection**: TMDB, with your key, for pages and images. Once saved, they show up offline. The Python version also asks OpenSubtitles, only if you add a key.
- **Your video files are never moved, renamed or deleted.**
- **Everything stays in HomeReel's folder**: the database, the images and one backup per day.

> [!WARNING]
> `config.json` contains your TMDB key. Do not share it or push it to GitHub.

## Memory

HomeReel is native C++ with no web engine. The screen is only redrawn when something moves, images in memory are capped at 72 MB, and the player is only loaded with the first movie. The memory used on your PC is shown at the bottom of the settings.

## Known limits

- The interface is in French only.
- The app has mostly been tested in an environment that imitates Windows. Feedback from real PCs is precious.
- Once during testing, a video stayed black on start. Go back and play it again, then [report it](https://github.com/6c75636173/HomeReel/issues/new/choose).
- TMDB sometimes splits one universe into several collections: that is what badges are for.

## Questions

**A movie has no poster, or the wrong one?**
Check your TMDB key in the settings first. Then, on its page: **⋯**, then **Corriger la fiche**.

**A new movie does not show up?**
Press **F5**. Folders are also read again on every start.

**My personal videos are mixed with the movies?**
In the settings, add their folder to **Vidéos personnelles** (**Vidéos** in the Python version). It leaves the movies and shows, even if it was in their list too.

**I unplugged my drive. Do I lose everything?**
No. When a folder cannot be found, HomeReel deletes nothing.

**Where is my library?**
In the folder of `HomeReel.exe`. The exact location is shown at the bottom of the settings.

**How do I update?**
Close HomeReel, then replace `HomeReel.exe` and `libmpv-2.dll`. Nothing else changes.

**How do I uninstall?**
Delete HomeReel's folder. Your videos are not in it, unless you put them there.

## Building

From Windows, Linux or macOS, without Visual Studio:

```sh
pip install -r native/requirements.txt
python native/build.py paquet
```

`HomeReel.zip` ends up in `native/dist/`. Details (in French) are in [`native/`](native/README.md).

## Contributing

A bug, an idea? [Open an issue](https://github.com/6c75636173/HomeReel/issues/new/choose). For a bug, attach `homereel-natif.log`, found next to `HomeReel.exe`. Read it first: it may contain file names.

## Credits

- [mpv](https://mpv.io) and [FFmpeg](https://ffmpeg.org), LGPL licence, for playback; Windows build by [zhongfly](https://github.com/zhongfly/mpv-winbuild)
- [SQLite](https://sqlite.org), [JSON for Modern C++](https://github.com/nlohmann/json) and [stb_image](https://github.com/nothings/stb)
- [hls.js](https://github.com/video-dev/hls.js), Apache 2.0 licence, for the Python version
- [TMDB](https://www.themoviedb.org) for pages and images. This product uses the TMDB API but is not endorsed or certified by TMDB.

Built with the help of an AI (Claude, by Anthropic). Released under the [MIT](LICENSE) licence; components keep [their own licences](licences/LISEZ-MOI.md).
