# HomeReel

Une médiathèque **locale** façon Plex / Jellyfin, pour parcourir ses films et séries (DVD numérisés) sous forme de grille de jaquettes, sans jamais chercher un nom de fichier. Version actuelle : **1.1.0** (voir `CHANGELOG.md`).

## Fonctionnalités

- Scan automatique de tes dossiers vidéo, reconnaissance du titre, de la saison et de l'épisode
- Jaquettes, résumés, genres, notes et images de fond récupérés sur TMDB, puis gardés en local
- Fiche détaillée au clic, avec noms et vignettes des épisodes
- Correction en un clic d'une mauvaise jaquette
- Reprise de lecture, « vu / non vu », rangée « Continuer », épisode suivant automatique
- Sous-titres `.srt`, tri, filtre par genre, recherche
- Lecture dans le navigateur (avec conversion ffmpeg si besoin) ou dans ton lecteur habituel
- Aucun compte, aucun serveur externe : seules les requêtes TMDB sortent de ton PC

## Transparence : projet réalisé avec une IA

Ce projet a été conçu avec l'aide d'une IA (Claude, d'Anthropic). Le code généré a ensuite été **relu, testé et vérifié en entier** par l'auteur, qui en assume le contenu et le fonctionnement.

## Installation (Windows)

1. Installer [Python](https://www.python.org/downloads/) 3.10 ou plus, en cochant **« Add python.exe to PATH »**.
2. Copier `config.example.json` en `config.json`.
3. Créer un compte gratuit sur [themoviedb.org](https://www.themoviedb.org), récupérer la **clé d'API** (Paramètres, puis API) et la coller dans `config.json`.
4. Dans `config.json`, remplacer `folders` par les dossiers de ton disque (avec des `/`, par exemple `"E:/Films"`).
5. Double-cliquer sur **`HomeReel.bat`** (il installe les dépendances et ouvre le navigateur). Sinon :
   ```
   python -m pip install -r requirements.txt
   python app.py
   ```
   puis ouvrir http://127.0.0.1:5000

Si tu viens de la version 1.0.0, tu peux supprimer l'ancien `library.db` : la base s'appelle maintenant `homereel.db`.

## Options de `config.json`

| Option | Rôle |
|---|---|
| `tmdb_api_key` | Clé d'API TMDB (clé v3 ou jeton v4) |
| `folders` | Dossiers à scanner |
| `port` | Port de l'application (5000 par défaut) |
| `open_browser` | Ouvre le navigateur au lancement |
| `vlc_path` | Chemin de VLC pour « Ouvrir dans le lecteur du PC » (sinon lecteur par défaut) |
| `host` | `127.0.0.1` (ce PC seulement) ou `0.0.0.0` (tout le réseau local) |
| `password` | Obligatoire si `host` n'est pas `127.0.0.1`. Identifiant libre, ce mot de passe |

## Comment ça marche

1. **Scan** : HomeReel parcourt tes dossiers et devine titre, année, saison et épisode d'après le nom des fichiers.
2. **TMDB** : une seule requête par titre pour l'affiche, le résumé et le reste, puis les images sont enregistrées dans `cache/`. Ensuite tout s'affiche hors ligne.
3. **Affichage** : le texte en haut à droite indique l'avancement. Le bouton **Actualiser** relance le scan.

## Lecture

- **Formats** : `.mp4` et la plupart des `.mkv` passent directement. Pour les autres (`.avi`, audio DTS…), HomeReel convertit à la volée si [ffmpeg](https://ffmpeg.org) est installé (`winget install ffmpeg`). Pas de saut dans la vidéo pendant une conversion.
- **Sous-titres** : un `.srt` placé à côté de la vidéo avec le même début de nom (`Film.mkv`, `Film.fr.srt`) est proposé dans le lecteur.
- **DVD non convertis** : les `.iso` et les dossiers `VIDEO_TS` sont listés, et s'ouvrent dans VLC (renseigne `vlc_path`).

## Accès depuis la TV ou le téléphone

Dans `config.json` : `"host": "0.0.0.0"` et un `"password"`. Ouvre ensuite `http://IP_DU_PC:5000` depuis un autre appareil du réseau local. N'expose jamais HomeReel sur internet. Le bouton « Ouvrir dans le lecteur du PC » ne fonctionne que sur le PC qui héberge l'application.

## Créer un `.exe` (expérimental)

`build_exe.bat` utilise PyInstaller et produit `dist\HomeReel.exe`. Cette étape n'a pas été testée : place `config.json` à côté de l'exe et signale tout problème.

## Rangement conseillé

```
Films/
  Gladiator (2000).mkv
Series/
  Breaking Bad/
    Saison 01/
      S01E01.mkv
```

## Limites connues

- Pas de regroupement des films en sagas
- Les sous-titres intégrés aux `.mkv` ne sont pas lus (seuls les `.srt` externes)
- Reprise de lecture non disponible pendant une conversion ffmpeg

## Fichiers personnels (non versionnés)

`config.json` (clé API, mot de passe, chemins), `homereel.db` et `cache/` sont ignorés par Git. Ne publie jamais ta clé TMDB.

## Crédits

Ce produit utilise l'API TMDB mais n'est ni approuvé ni certifié par TMDB.
