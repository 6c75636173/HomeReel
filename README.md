# HomeReel

Une médiathèque **locale** façon Plex / Jellyfin pour parcourir ses films et séries (DVD numérisés) sous forme de grille de jaquettes, sans jamais chercher un nom de fichier.

Version actuelle : **1.1.0** (voir [`CHANGELOG.md`](CHANGELOG.md)).

## Fonctionnalités

- Scan automatique de tes dossiers vidéo : reconnaissance du titre, de l'année, de la saison et de l'épisode
- Jaquettes, résumés, genres, notes et images de fond récupérés sur [TMDB](https://www.themoviedb.org), puis conservés en local (fonctionne ensuite hors ligne)
- Fiche détaillée au clic, avec noms, résumés et vignettes des épisodes
- Correction en un clic d'une mauvaise jaquette
- Reprise de lecture, « vu / non vu », rangée « Continuer », épisode suivant automatique
- Sous-titres `.srt`, tri, filtre par genre, recherche
- Lecture dans le navigateur (conversion ffmpeg si besoin) ou dans ton lecteur habituel
- Accès depuis un téléphone ou une TV du réseau local, protégé par mot de passe
- Aucun compte, aucun serveur externe : seules les requêtes TMDB sortent de ton PC

## Transparence : projet réalisé avec une IA

Ce projet a été conçu avec l'aide d'une IA (Claude, d'Anthropic). Le code généré a ensuite été **relu, testé et vérifié en entier** par l'auteur, qui en assume le contenu et le fonctionnement.

## Installation (Windows)

1. Installer [Python](https://www.python.org/downloads/) 3.10 ou plus, en cochant **« Add python.exe to PATH »**.
2. Dans le dossier du projet, copier `config.example.json` en `config.json`.
3. Créer un compte gratuit sur [themoviedb.org](https://www.themoviedb.org), récupérer la **clé d'API** (Paramètres, puis API) et la coller dans `config.json`.
4. Dans `config.json`, remplacer `folders` par les dossiers qui contiennent tes vidéos, avec des `/` (par exemple `"E:/Films"`). Évite de pointer vers un disque entier : le scan serait long.
5. Installer les dépendances, puis lancer :
   ```
   python -m pip install -r requirements.txt
   python app.py
   ```
   Le navigateur s'ouvre sur http://127.0.0.1:5000.

**Lancement en un double-clic** : crée un raccourci Windows (clic droit sur le bureau, Nouveau, Raccourci) avec l'emplacement `python "C:\chemin\vers\HomeReel\app.py"`, puis dans ses propriétés renseigne « Démarrer dans » avec le dossier du projet. Le fichier `HomeReel.bat` fait la même chose, mais Windows peut le bloquer s'il vient d'un téléchargement (voir Dépannage).

## Options de `config.json`

| Option | Rôle |
|---|---|
| `tmdb_api_key` | Clé d'API TMDB (clé v3 ou jeton v4) |
| `folders` | Dossiers à scanner |
| `port` | Port de l'application (5000 par défaut) |
| `open_browser` | Ouvre le navigateur au lancement |
| `vlc_path` | Chemin de VLC pour « Ouvrir dans le lecteur du PC » (sinon lecteur par défaut) |
| `host` | `127.0.0.1` : ce PC seulement. `0.0.0.0` : tout le réseau local |
| `password` | Obligatoire si `host` n'est pas `127.0.0.1`. L'identifiant est libre, seul le mot de passe est vérifié |

## Accès depuis un téléphone ou une TV

1. Dans `config.json`, mets `"host": "0.0.0.0"` et un `"password"` solide, puis relance HomeReel. La console doit afficher `Running on all addresses (0.0.0.0)`.
2. Trouve l'adresse du PC avec `ipconfig` : prends l'**adresse IPv4 de la carte Wi-Fi ou Ethernet réellement connectée** (par exemple `192.168.1.49`). Ignore les cartes virtuelles (VirtualBox, VPN…) sans passerelle.
3. Autorise le port dans le pare-feu, avec PowerShell lancé **en administrateur** :
   ```
   New-NetFirewallRule -DisplayName "HomeReel" -Direction Inbound -Protocol TCP -LocalPort 5000 -Action Allow -Profile Private -RemoteAddress LocalSubnet
   ```
   La règle ne s'applique qu'aux réseaux classés **Privé** et aux appareils du même réseau. Vérifie avec `Get-NetConnectionProfile` que ton Wi-Fi est bien en `Private`.
4. Sur le téléphone, connecté au **même Wi-Fi** (pas en 4G/5G, sans VPN, pas sur un réseau « invité »), ouvre `http://192.168.1.49:5000` avec l'adresse de ton PC. Saisis le mot de passe.

À savoir :
- `127.0.0.1` désigne toujours l'appareil sur lequel tu tapes l'adresse : sur un téléphone, il ne mène jamais au PC.
- L'adresse du PC peut changer au redémarrage de la box. Refais `ipconfig` si le téléphone ne trouve plus rien.
- **N'expose jamais HomeReel sur internet** (pas de redirection de port sur ta box).
- Le bouton « Ouvrir dans le lecteur du PC » ne fonctionne que sur le PC qui héberge l'application.

## Lecture

- **Formats** : `.mp4` et la plupart des `.mkv` passent directement. Pour les autres (`.avi`, audio DTS…), HomeReel convertit à la volée si [ffmpeg](https://ffmpeg.org) est installé (`winget install ffmpeg`). Pas de saut dans la vidéo pendant une conversion. Les téléphones lisent moins de formats que les PC : ffmpeg y est plus souvent nécessaire.
- **Sous-titres** : un `.srt` placé à côté de la vidéo, avec le même début de nom (`Film.mkv`, `Film.fr.srt`), est proposé dans le lecteur.
- **DVD non convertis** : les `.iso` et les dossiers `VIDEO_TS` sont listés et s'ouvrent dans VLC (renseigne `vlc_path`).

## Comment ça marche

1. **Scan** : HomeReel parcourt tes dossiers et devine titre, année, saison et épisode d'après les noms de fichiers.
2. **TMDB** : une seule requête par titre pour l'affiche et les informations, puis les images sont enregistrées dans `cache/`. Ensuite tout s'affiche hors ligne.
3. **Affichage** : le texte en haut à droite indique l'avancement. Le bouton **Actualiser** relance le scan.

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

## Dépannage

| Problème | Solution |
|---|---|
| `pip` n'est pas reconnu | Python n'est pas dans le PATH. Réinstalle-le en cochant « Add python.exe to PATH », rouvre PowerShell, utilise `python -m pip` |
| Windows bloque `HomeReel.bat` | Dans PowerShell, dans le dossier du projet : `Get-ChildItem -Recurse \| Unblock-File`, ou lance `python app.py` |
| Aucune jaquette | Vérifie la clé TMDB dans `config.json` : le texte en haut à droite indique « manquante » ou « refusée ». Vérifie aussi que `cache/` se remplit |
| Mauvaise jaquette | Ouvre la fiche, clique sur « Ce n'est pas le bon ? » |
| Le téléphone « tourne dans le vide » | Utilise l'adresse IP du PC (jamais `127.0.0.1`), mets `host` à `0.0.0.0`, crée la règle de pare-feu, vérifie le même Wi-Fi |
| Le serveur refuse de démarrer | Avec `host` ouvert au réseau, un `password` non vide est obligatoire |
| La vidéo ne se lit pas | Installe ffmpeg, ou utilise « Ouvrir dans le lecteur du PC » |

**Pas d'`.exe` fourni** : Windows (Contrôle intelligent des applications) bloque les programmes non signés, ce qui est le cas de tout `.exe` fait maison. Lance l'application avec Python.

## Limites connues

- Pas de regroupement des films en sagas
- Les sous-titres intégrés aux `.mkv` ne sont pas lus (seuls les `.srt` externes)
- Reprise de lecture non disponible pendant une conversion ffmpeg
- Un seul profil : la progression de lecture est partagée entre tous les appareils

## Fichiers personnels (non versionnés)

`config.json` (clé API, mot de passe, chemins), `homereel.db` et `cache/` sont ignorés par Git. Ne publie jamais ta clé TMDB ni ton mot de passe.

## Crédits

Ce produit utilise l'API TMDB mais n'est ni approuvé ni certifié par TMDB.
