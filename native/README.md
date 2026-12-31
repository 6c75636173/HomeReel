# HomeReel pour Windows : le code

Un seul programme en C++20, dessiné avec Direct2D et DirectWrite, qui lit les vidéos avec [mpv](https://mpv.io). Pour l'installer et l'utiliser, vois la [page principale](../README.md).

## Compiler

Depuis Windows, Linux ou macOS, avec Python et sans Visual Studio :

```sh
pip install -r native/requirements.txt
python native/build.py          # HomeReel.exe
python native/build.py tests    # tests.exe : analyse des noms, base et profils
python native/build.py mpv      # télécharge libmpv-2.dll et vérifie son empreinte
python native/build.py paquet   # tout ce qui précède sauf les tests, dans HomeReel.zip
```

Tout arrive dans `native/dist/`. La commande `mpv` a besoin de 7-Zip, ou de `tar` sous Windows 11.

## Organisation

| Fichier | Rôle |
|---|---|
| `src/main.cpp` | Fenêtre, plein écran, commandes posées sur la vidéo |
| `src/ui.cpp` | Tous les écrans et les quatre thèmes |
| `src/gfx.cpp` | Dessin, icônes, images avec plafond de mémoire (72 Mo) |
| `src/player.cpp` | Lecture avec mpv |
| `src/model.cpp` | Base partagée avec la version Python, profils, badges |
| `src/scan.cpp` | Analyse des dossiers, fiches TMDB |
| `src/base.cpp` | Texte, fichiers, réseau, SQLite |
| `vendor/` | SQLite, JSON for Modern C++, stb_image et l'en-tête de mpv |

## Réglages avancés

À ajouter dans `config.json`, HomeReel fermé :

| Option | Effet |
|---|---|
| `"mpv_log": "v"` | Détaille la lecture dans `homereel-natif.log` |
| `"mpv_vo": "gpu"` | Change la sortie vidéo de mpv, si l'image ne s'affiche pas |

Pour garder les données ailleurs, définis la variable d'environnement `HOMEREEL_HOME`.

## Publier une version

1. Change le numéro dans `src/app.rc` et `../homereel/__init__.py`.
2. Ajoute une partie `## 4.1.0` en haut de [`CHANGELOG.md`](../CHANGELOG.md).
3. Envoie sur `main` : si tous les tests passent, GitHub prépare `HomeReel.zip` et publie la version avec ces notes.
