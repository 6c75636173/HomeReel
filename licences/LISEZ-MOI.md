# Licences des composants

Le code de HomeReel est sous licence [MIT](../LICENSE). Il s'appuie sur ces composants, qui gardent leur propre licence. / HomeReel's own code is under the MIT licence. These components keep their own.

## Programme Windows

| Composant | Licence | Texte |
|---|---|---|
| [mpv](https://github.com/mpv-player/mpv) (`libmpv-2.dll`) | LGPL 2.1 ou ultérieure | [LGPL-2.1](LGPL-2.1.txt) |
| [FFmpeg](https://ffmpeg.org) (dans `libmpv-2.dll`) | LGPL 2.1 ou ultérieure, ou LGPL 3 selon ses composants | [LGPL-2.1](LGPL-2.1.txt), [LGPL-3](LGPL-3.txt), [GPL-3](GPL-3.txt) |
| En-tête `client.h` de mpv | ISC | Dans le [fichier](https://github.com/6c75636173/HomeReel/blob/main/native/vendor/mpv/client.h) |
| [SQLite](https://sqlite.org/copyright.html) | Domaine public | |
| [JSON for Modern C++](https://github.com/nlohmann/json) de Niels Lohmann | MIT | [json-MIT](json-MIT.txt) |
| [stb_image](https://github.com/nothings/stb) de Sean Barrett | MIT ou domaine public | [stb-MIT](stb-MIT.txt) |

La LGPL 3 complète la GPL 3 : c'est la seule raison de la présence de ce second texte.

### À propos de `libmpv-2.dll`

- **Origine** : [zhongfly/mpv-winbuild](https://github.com/zhongfly/mpv-winbuild), version `2026-12-30-26d96d4092`, paquet `mpv-dev-lgpl-x86_64` (construit avec `-Dgpl=false`). Le fichier n'est pas modifié.
- **Code source** : [mpv](https://github.com/mpv-player/mpv) au commit `26d96d4092`. Les recettes et l'origine de chaque bibliothèque incluse (FFmpeg, libass, libplacebo, dav1d, FreeType, HarfBuzz…) sont dans [mpv-winbuild](https://github.com/zhongfly/mpv-winbuild) et [mpv-winbuild-cmake](https://github.com/shinchiro/mpv-winbuild-cmake).
- **Le remplacer** : HomeReel charge ce fichier au moment de lire une vidéo. Mets une autre version compatible de `libmpv-2.dll` à la place, HomeReel l'utilisera.

## Version Python

| Composant | Licence | Texte |
|---|---|---|
| [hls.js](https://github.com/video-dev/hls.js) | Apache 2.0 | [Notice](hls.js-NOTICE.txt), [Apache-2.0](Apache-2.0.txt) |

Les bibliothèques Python de `requirements.txt` ne sont pas incluses : `pip` les télécharge avec leurs licences.

## Fiches et images

Elles viennent de [TMDB](https://www.themoviedb.org), selon ses [conditions d'utilisation](https://www.themoviedb.org/terms-of-use). Ce produit utilise l'API TMDB mais n'est ni approuvé ni certifié par TMDB.
