# HomeReel

Une médiathèque **locale** façon Plex / Jellyfin, pour parcourir ses films et séries (DVD numérisés) sous forme de grille de jaquettes, sans jamais chercher un nom de fichier.

- Scan automatique de tes dossiers vidéo
- Jaquettes et résumés récupérés automatiquement (TMDB), puis gardés en local
- Fiche détaillée au clic, choix de la saison et de l'épisode pour les séries
- Lecture dans le navigateur, ou dans ton lecteur habituel (VLC, etc.)
- Aucun compte, aucun serveur externe : seules les requêtes de jaquettes sortent de ton PC

## Transparence : projet réalisé avec une IA

Ce projet a été conçu avec l'aide d'une IA (Claude, d'Anthropic). Le code généré a ensuite été **relu, testé et vérifié en entier** par l'auteur, qui en assume le contenu et le fonctionnement.

## Installation (Windows)

1. Installer [Python](https://www.python.org/downloads/) 3.10 ou plus, en cochant **« Add python.exe to PATH »**.
2. Dans le dossier du projet :
   ```
   python -m pip install -r requirements.txt
   copy config.example.json config.json
   ```
3. Créer un compte gratuit sur [themoviedb.org](https://www.themoviedb.org), puis récupérer la **clé d'API** (Paramètres, puis API) et la coller dans `config.json`.
4. Dans `config.json`, remplacer `folders` par les dossiers de ton disque (avec des `/`, par exemple `"E:/Films"`).
5. Lancer :
   ```
   python app.py
   ```
   puis ouvrir http://127.0.0.1:5000

## Comment ça marche

1. **Scan** : HomeReel parcourt tes dossiers et devine le titre, l'année, la saison et l'épisode d'après le nom des fichiers.
2. **Jaquettes** : pour chaque titre, il interroge TMDB avec ta clé et télécharge l'affiche dans le dossier `cache/`.
3. **Affichage** : la grille se met à jour. Les jaquettes déjà téléchargées s'affichent ensuite hors ligne.

Le texte en haut à droite indique l'avancement (« Jaquettes 12/80 »). Le bouton **Actualiser la bibliothèque** relance le scan.

## Rangement conseillé

```
Films/
  Gladiator (2000).mkv
Series/
  Breaking Bad/
    Saison 01/
      S01E01.mkv
```

Plus les noms sont propres, plus la reconnaissance est fiable.

## Limites de la version 1

- Pas de noms d'épisodes (« Épisode 1, 2… »).
- Pas de correction manuelle d'une mauvaise jaquette.
- `.iso` et dossiers `VIDEO_TS` non gérés.
- Certains formats (souvent `.avi`) ne se lisent pas dans le navigateur : utiliser « Ouvrir dans le lecteur du PC ».

## Fichiers personnels (non versionnés)

`config.json` (clé API et chemins), `library.db` et `cache/` sont ignorés par Git. Ne publie jamais ta clé TMDB.

## Crédits

Ce produit utilise l'API TMDB mais n'est ni approuvé ni certifié par TMDB.
