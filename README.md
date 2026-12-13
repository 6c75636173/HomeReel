# HomeReel

Une médiathèque **locale** façon Plex / Jellyfin pour parcourir ses films et séries (DVD numérisés) sous forme de grille de jaquettes, sans jamais chercher un nom de fichier.

Version actuelle : **1.9.0** (voir [`CHANGELOG.md`](CHANGELOG.md)) · [English version](README.en.md)

## Fonctionnalités

- Scan automatique de tes dossiers vidéo : reconnaissance du titre, de l'année, de la saison et de l'épisode
- Jaquettes, résumés, genres, notes et images de fond récupérés sur [TMDB](https://www.themoviedb.org), puis conservés en local (fonctionne ensuite hors ligne)
- Fiche détaillée au clic : durée, réalisateur, distribution, titres proches déjà présents dans ta bibliothèque, noms, résumés et vignettes des épisodes
- Un clic sur un acteur affiche tous ses titres de ta bibliothèque
- Correction en un clic d'une mauvaise jaquette
- Reprise de lecture, « vu / non vu », rangée « Continuer », épisode suivant automatique
- Profils façon « Qui regarde ? », avec code facultatif : progression et rangée « Continuer » propres à chaque personne
- Lecteur intégré : langue audio, mixage stéréo, vitesse de lecture, saut de l'intro des séries, sous-titres externes (`.srt`) et intégrés aux `.mkv` (texte ou image)
- Fluide même avec plusieurs milliers de films : les affiches s'affichent par paquets au fil du défilement
- **Images personnelles** : ajoute ta propre affiche, image de fond ou image d'épisode quand il n'y en a pas (ou si tu préfères la tienne)
- **Bibliothèque « Vidéos »** pour tes clips courts (type YouTube), rangés en catégories-tuiles : Garry's Mod, Minecraft…
- Affiches chargées au fil du défilement, en version légère : la page s'ouvre vite, même sur téléphone
- Trois thèmes au choix (menu du profil) : Nuit de cinéma, Salle de projection, Verre dépoli
- Sauvegarde quotidienne de la base (badges, profils, progression)
- Langue préférée par profil : le lecteur choisit seul la piste (ou les sous-titres) dans ta langue, et un badge « VF » signale les films qui l'ont
- Page « Diagnostic » : erreurs de scan, films non reconnus, doublons et formats ignorés, avec correction film / série
- Recherche qui comprend les accents, la ponctuation, le titre original, le nom du fichier et la saga : « star wars » trouve tout l'univers
- **Badges** : regroupe les films d'un même univers (Star Wars, Moi, moche et méchant…), à la main ou en un clic depuis une recherche
- Tri, filtre par genre
- Lecture dans le navigateur (conversion ffmpeg si besoin) ou dans ton lecteur habituel
- Accès depuis un téléphone ou une TV du réseau local
- Aucun compte, aucun serveur externe : seules les requêtes TMDB sortent de ton PC

## Aperçu

Captures prises avec une bibliothèque de démonstration (affiches générées, aucun film réel).

**Nuit de cinéma**
<p align="center"><img src="docs/screenshots/theme-cinema.png" width="95%" alt="Thème Nuit de cinéma"></p>

**Salle de projection**
<p align="center"><img src="docs/screenshots/theme-salle.png" width="95%" alt="Thème Salle de projection"></p>

**Verre dépoli**
<p align="center"><img src="docs/screenshots/theme-verre.png" width="95%" alt="Thème Verre dépoli"></p>

<p align="center">
  <img src="docs/screenshots/serie.png" width="62%" alt="Fiche d'une série">
  <img src="docs/screenshots/mobile.png" width="22%" alt="Version mobile">
</p>
<p align="center">
  <img src="docs/screenshots/fiche.png" width="62%" alt="Fiche d'un film">
  <img src="docs/screenshots/lecteur.png" width="34%" alt="Lecteur">
</p>
<p align="center">
  <img src="docs/screenshots/videos.png" width="48%" alt="Bibliothèque Vidéos : catégories en tuiles">
  <img src="docs/screenshots/videos-categorie.png" width="48%" alt="Une catégorie de vidéos">
</p>
<p align="center"><img src="docs/screenshots/profils.png" width="45%" alt="Écran Qui regarde ?"></p>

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
| `folders` | Dossiers à scanner (films et séries) |
| `video_folders` | Dossiers de la bibliothèque Vidéos (clips courts). Le premier sous-dossier devient la catégorie |
| `port` | Port de l'application (5000 par défaut) |
| `open_browser` | Ouvre le navigateur au lancement |
| `vlc_path` | Chemin de VLC pour « Ouvrir dans le lecteur du PC » (sinon lecteur par défaut) |
| `host` | `127.0.0.1` : ce PC seulement. `0.0.0.0` : tout le réseau local |
| `backups_keep` | Nombre de sauvegardes de la base à conserver (5 par défaut) |

## Accès depuis un téléphone ou une TV

1. Dans `config.json`, mets `"host": "0.0.0.0"`, puis relance HomeReel. La console doit afficher `Running on all addresses (0.0.0.0)`.
2. Trouve l'adresse du PC avec `ipconfig` : prends l'**adresse IPv4 de la carte Wi-Fi ou Ethernet réellement connectée** (par exemple `192.168.1.49`). Ignore les cartes virtuelles (VirtualBox, VPN…) sans passerelle.
3. Autorise le port dans le pare-feu, avec PowerShell lancé **en administrateur** :
   ```
   New-NetFirewallRule -DisplayName "HomeReel" -Direction Inbound -Protocol TCP -LocalPort 5000 -Action Allow -Profile Private -RemoteAddress LocalSubnet
   ```
   La règle ne s'applique qu'aux réseaux classés **Privé** et aux appareils du même réseau. Vérifie avec `Get-NetConnectionProfile` que ton Wi-Fi est bien en `Private`.
4. Sur le téléphone, connecté au **même Wi-Fi** (pas en 4G/5G, sans VPN, pas sur un réseau « invité »), ouvre `http://192.168.1.49:5000` avec l'adresse de ton PC. Choisis ton profil.

À savoir :
- `127.0.0.1` désigne toujours l'appareil sur lequel tu tapes l'adresse : sur un téléphone, il ne mène jamais au PC.
- L'adresse du PC peut changer au redémarrage de la box. Refais `ipconfig` si le téléphone ne trouve plus rien.
- Sans code, n'importe qui sur ton réseau peut ouvrir un profil : mets un code aux profils si des invités se connectent à ton Wi-Fi. La connexion reste en HTTP, le code n'est donc pas une vraie protection.
- **N'expose jamais HomeReel sur internet** (pas de redirection de port sur ta box).
- Sur le PC qui héberge HomeReel, « Ouvrir dans le lecteur du PC » lance ton lecteur habituel. Sur un téléphone, « Ouvrir dans un lecteur » propose VLC, MX Player, le menu des applications Android, ou de copier le lien (à coller dans « Flux réseau » d'un lecteur), grâce à un lien temporaire valable 6 heures. Ce mode lit tous les formats, pistes audio et sous-titres du fichier en plein écran, mais ne mémorise pas la progression.

## Interface et thèmes

L'en-tête ne garde que l'essentiel : logo, **Films / Séries**, recherche (raccourci **/**), bouton **Filtres** (genre, tri, « seulement dans ma langue ») et ton **avatar**. L'avatar ouvre le menu du profil : langue audio préférée, thème, « Actualiser la bibliothèque », « Diagnostic », « Changer de profil ». En haut de la bibliothèque, un grand bandeau propose de **reprendre** le dernier film ou épisode en cours, suivi d'une rangée des autres.

Trois thèmes, au choix dans le menu du profil (le choix est retenu sur chaque appareil) :

| Thème | Ambiance |
|---|---|
| **Nuit de cinéma** | Fond presque noir, un seul accent rouge, titres en gras sans empattement : les affiches font tout le travail |
| **Salle de projection** | Fond prune, crème et or, titres en serif, coins arrondis, badges en forme de billets |
| **Verre dépoli** | Graphite, panneaux translucides et flous ; la fiche d'un film prend la couleur dominante de son affiche |

Le style est entièrement dans `static/style.css`, piloté par des variables : ajouter un thème revient à ajouter un bloc `[data-theme="..."]` et une ligne dans la liste `THEMES` de `static/app.js`.

## Lecteur : commandes

Quand le navigateur sait lire le film tel quel (le cas courant, y compris le son AC3 sur la plupart des navigateurs de PC, que HomeReel demande au navigateur), c'est le **lecteur natif** : barre complète, avance rapide, tout est instantané. Quand une conversion est nécessaire (son DTS, téléphone…), HomeReel affiche ses propres commandes : barre de position cliquable sur toute la durée, lecture / pause, volume, plein écran. Raccourcis, tant que le lecteur est ouvert : **espace** ou **K** lecture / pause, **← →** reculer / avancer de 10 secondes, **↑ ↓** volume, **[ ]** vitesse de lecture, **F** plein écran, **M** muet.

**Avance rapide avec les flèches** : plusieurs appuis de suite (ou une touche maintenue) s'additionnent, avec le temps visé affiché à l'écran, puis un seul saut a lieu une fraction de seconde après la dernière pression. Pendant une conversion, un saut dans la partie déjà chargée est immédiat ; au-delà, la conversion redémarre à cet endroit pendant que la dernière image reste affichée (au lieu d'un écran noir).

**Passer l'intro** : dans les réglages d'un épisode, « Début ici » puis « Fin ici » mémorisent l'intro de la série. Ensuite, un bouton « Passer l'intro » apparaît pendant l'intro de chaque épisode. Si le fichier contient un chapitre nommé « intro », « opening » ou « générique », il est utilisé automatiquement.

Au prochain scan, les fiches déjà enregistrées sont complétées (durée, réalisateur, distribution, titres proches) avec une requête TMDB par film.

## Profils

Au lancement, HomeReel affiche « Qui regarde ? ». Le premier profil se crée depuis ce PC ; ensuite, seul le PC qui héberge HomeReel peut en ajouter. Chaque profil a sa progression, sa rangée « Continuer » et ses « vus ». Le code est facultatif (code oublié : `python app.py reset-pin NomDuProfil`, à lancer sur le PC), la session est retenue 30 jours sur l'appareil, et « Changer de profil » (en haut) déconnecte. Si tu viens de la version 1.1.0, ta progression existante est reprise par le premier profil créé.

Chaque profil a aussi une **langue audio préférée** (liste « Audio » en haut). À l'ouverture d'un film, le lecteur choisit la piste dans cette langue si elle existe, sinon les sous-titres dans cette langue, sinon il te prévient. Un badge (« VF » pour le français) signale les films qui ont cette piste, et le filtre « Avec ma langue » les isole. Les pistes sont lues par ffprobe en arrière-plan après chaque scan, une seule fois par fichier.

## Lecture

- **Formats** : `.mp4` et la plupart des `.mkv` passent directement. Pour les autres (`.avi`, audio DTS…), HomeReel convertit à la volée si [ffmpeg](https://ffmpeg.org) est installé (`winget install ffmpeg`). Le lecteur a ses propres commandes : un clic sur la barre de position va à cet instant, y compris pendant une conversion (compter 1 à 2 secondes d'attente, le temps de relancer ffmpeg). Les téléphones lisent moins de formats que les PC : ffmpeg y est plus souvent nécessaire.
- **Audio** : le lecteur liste les pistes du fichier (par exemple « Français · AC3 5.1 »). Changer de piste ou choisir le mixage stéréo lance une conversion ffmpeg à partir de l'endroit où tu en es. Il faut **ffmpeg et ffprobe** (installés ensemble).
- **Sous-titres** : les `.srt` placés à côté de la vidéo (`Film.mkv`, `Film.fr.srt`) et les sous-titres texte intégrés aux `.mkv`, au choix dans le lecteur. L'extraction d'un sous-titre intégré peut prendre un moment la première fois.
- **Sous-titres image** (DVD, Blu-ray) : ils sont listés avec la mention « image, incrustée ». Les choisir fait **incruster le texte dans la vidéo** par ffmpeg, ce qui oblige à ré-encoder l'image : c'est plus lourd pour le processeur, et ça redémarre la lecture. Ils ne sont jamais choisis automatiquement.
- **DVD non convertis** : les `.iso` et les dossiers `VIDEO_TS` sont listés et s'ouvrent dans VLC (renseigne `vlc_path`).

## Comment ça marche

1. **Scan** : HomeReel parcourt tes dossiers et devine titre, année, saison et épisode d'après les noms de fichiers.
2. **TMDB** : une seule requête par titre pour l'affiche et les informations, puis les images sont enregistrées dans `cache/`. Ensuite tout s'affiche hors ligne.
3. **Affichage** : le texte en haut à droite indique l'avancement. Le bouton **Actualiser** relance le scan.

## Recherche et badges

La recherche ignore les accents et la ponctuation et cherche dans le titre français, le **titre original**, le **nom du fichier**, la **saga TMDB** et les badges. Les mots peuvent être dans n'importe quel ordre : « moche mechant » trouve « Moi, moche et méchant 2 ».

Sous la barre du haut, des **badges** (en forme de pastilles) regroupent les films d'un même univers. Un clic filtre la liste, un second clic enlève le filtre. Il y en a de deux sortes :

- **Les sagas TMDB**, ajoutées automatiquement (« Star Wars Collection »…). TMDB sépare parfois un univers en plusieurs sagas, par exemple les films des Minions et ceux de « Moi, moche et méchant ».
- **Tes badges**, pour réunir ce que TMDB sépare. Deux façons de les créer :
  1. Tape une recherche (par exemple `star wars`) : une barre propose « Ajouter ces films » à un badge, dont le nom est déjà rempli. Tous les résultats y entrent d'un coup.
  2. Dans la fiche d'un film, tape un nom dans « Ajouter un badge… ». La croix d'un badge le retire de ce film.

Un film peut avoir plusieurs badges. Les badges sont partagés entre les profils. Si un badge ne contient plus aucun film, il disparaît.

Si un dossier de ta configuration est introuvable (disque débranché), le scan ne supprime rien : la bibliothèque, les badges et la progression sont conservés, et le Diagnostic signale le dossier.

## Images personnelles

Sur la fiche d'un film ou d'une série, sous l'affiche : **Ajouter / Changer l'affiche**, **Ajouter / Changer l'image de fond**, et **Rétablir les images d'origine**. Dans la liste des épisodes, le bouton 🖼 à droite de chaque épisode change sa vignette (↺ la rétablit). Choisis un fichier image (JPEG, PNG, WebP… 10 Mo au maximum) : HomeReel le redimensionne (affiche 600 px, fond 1280 px, épisode 480 px) et l'enregistre dans le dossier `custom/`.

Une image personnelle passe avant celle de TMDB et n'est jamais écrasée par une mise à jour. Pratique pour un titre que TMDB ne connaît pas : une fiche sans affiche affiche enfin ta tuile. Les images sont supprimées avec le titre quand il disparaît de la bibliothèque. **Pense à sauvegarder `custom/`** : il n'est pas dans les sauvegardes de la base.

## Bibliothèque Vidéos

Un troisième onglet, **Vidéos**, pour les clips courts qui n'ont rien à faire avec TMDB : captures de parties, vidéos YouTube téléchargées, montages…

1. Dans `config.json`, ajoute `"video_folders": ["D:/Videos"]` (liste de dossiers).
2. Range les clips : **chaque sous-dossier devient une catégorie**, par exemple `D:/Videos/Garry's Mod/…` et `D:/Videos/Minecraft/…`. Les fichiers à la racine vont dans « Sans catégorie ».
3. Lance « Actualiser la bibliothèque » (menu de l'avatar).

L'onglet montre d'abord les **catégories en tuiles**, avec le nombre de vidéos. Un clic ouvre la catégorie. Tu peux aussi :

- créer une catégorie avec **+ Nouvelle catégorie**, la renommer ou la supprimer (seules les catégories créées ici se renomment et se suppriment ; celles d'un dossier suivent le dossier) ;
- changer l'**image d'une catégorie** (sinon, c'est la miniature de sa première vidéo) ;
- ranger une vidéo dans une catégorie depuis sa fiche (liste « Catégorie »), ce qui prime sur son dossier, et changer sa **miniature** (par défaut une image du clip prise par ffmpeg, gardée dans `cache/vthumbs/`) ;
- chercher dans toutes les vidéos avec la barre de recherche.

Les vidéos utilisent le même lecteur que les films (audio, vitesse, plein écran, lecteur externe sur téléphone). Elles ne sont jamais cherchées sur TMDB, n'apparaissent pas dans « Reprendre » et n'ont ni badges ni diagnostic.

## Diagnostic

Le bouton **Diagnostic** (en haut) montre ce que le dernier scan a trouvé : les fichiers qui ont posé problème, les formats ignorés (`.vob` isolés, `.rmvb`, `.asf`), les films présents en plusieurs fichiers (regroupés comme « versions » dans la fiche), les fichiers différents qui affichent la même fiche TMDB (souvent une mauvaise reconnaissance) et les titres non reconnus sur TMDB. Pour ces derniers, « C'est un film » ou « C'est une série » corrige le classement, et « Fiche » ouvre la fiche pour choisir la bonne jaquette.

## Rangement conseillé

```
Films/
  Gladiator (2000).mkv
Series/
  Breaking Bad/
    Saison 01/
      S01E01.mkv
```

Plus les noms sont propres, plus la reconnaissance est fiable. Un fichier est classé comme **série** s'il porte un numéro de saison (`S01E02`, dossier `Saison 01`) ou si son chemin contient « Series », « Saison » ou « Episode » ; sinon c'est un film.

Une série est identifiée par son **titre** : les années des dossiers (`1998`, `1999-2000`…) ne la séparent plus en plusieurs fiches. Mets le numéro de saison dans le nom des fichiers (`S02E05`) ou des dossiers (`Saison 02`).

Formats scannés : `.mkv`, `.mp4`, `.avi`, `.m4v`, `.mov`, `.webm`, `.wmv`, `.mpg`, `.mpeg`, `.ts` et `.mts` (au-delà de 50 Mo), `.m2ts`, `.flv`, `.divx`, `.ogv`, `.3gp`, `.iso` et dossiers `VIDEO_TS`.

## Dépannage

| Problème | Solution |
|---|---|
| `pip` n'est pas reconnu | Python n'est pas dans le PATH. Réinstalle-le en cochant « Add python.exe to PATH », rouvre PowerShell, utilise `python -m pip` |
| Windows bloque `HomeReel.bat` | Dans PowerShell, dans le dossier du projet : `Get-ChildItem -Recurse \| Unblock-File`, ou lance `python app.py` |
| Aucune jaquette | Vérifie la clé TMDB dans `config.json` : le texte en haut à droite indique « manquante » ou « refusée ». Vérifie aussi que `cache/` se remplit |
| Un film du disque n'apparaît pas | Ouvre « Diagnostic » : erreurs de scan, formats ignorés. Regarde aussi l'onglet Séries (un film peut y être classé par erreur) et clique sur « Actualiser » après un ajout |
| Un film affiche l'affiche d'un autre | TMDB a pris le mauvais résultat (fréquent avec des titres comme « Episode VII »). Ouvre « Diagnostic », section « même fiche TMDB », puis « Corriger » ou « Ce n'est pas le bon ? » dans la fiche. Le nom du fichier est affiché sous le titre |
| J'ai perdu mes badges ou ma progression | Arrête HomeReel, puis copie un fichier de `backups/` (le plus récent) à la place de `homereel.db` |
| Mauvaise jaquette | Ouvre la fiche, clique sur « Ce n'est pas le bon ? » |
| Le téléphone « tourne dans le vide » | Utilise l'adresse IP du PC (jamais `127.0.0.1`), mets `host` à `0.0.0.0`, crée la règle de pare-feu, vérifie le même Wi-Fi |
| Impossible de créer un profil depuis le téléphone | Une fois le premier profil créé, seul le PC qui héberge HomeReel peut en ajouter |
| Code de profil perdu | Sur le PC : `python app.py reset-pin NomDuProfil` supprime le code de ce profil |
| La vidéo ne se lit pas | Installe ffmpeg, ou ouvre-la dans un lecteur externe (bouton « Ouvrir dans le lecteur… ») |
| Pas de son sur le téléphone (volume grisé) | Le film a un son AC3 ou DTS que le navigateur du téléphone ne lit pas : installe ffmpeg sur le PC (conversion automatique en stéréo), ou ouvre-le dans VLC |
| « Ouvrir dans un lecteur » n'ouvre que le navigateur | Aucune application du téléphone n'accepte les liens vidéo : installe VLC et choisis « VLC », ou utilise « Copier le lien » puis « Flux réseau » dans le lecteur |

**Pas d'`.exe` fourni** : Windows (Contrôle intelligent des applications) bloque les programmes non signés, ce qui est le cas de tout `.exe` fait maison. Lance l'application avec Python.

## Limites connues

- Les sagas TMDB ne couvrent pas tout un univers : c'est le rôle des badges personnels
- Un film converti en direct n'a pas la barre native : la barre de HomeReel couvre toute la durée, mais un clic relance la conversion à cet endroit (1 à 2 secondes)
- Les sous-titres image (DVD, Blu-ray) ne peuvent qu'être incrustés dans la vidéo : conversion plus lourde, pas de réglage de taille ni de couleur
- La reconnaissance automatique de l'intro n'existe pas : elle vient d'un chapitre du fichier ou de ce que tu enregistres
- Une conversion ffmpeg sollicite le processeur ; le son surround dépend de l'appareil (un téléphone le mixe en stéréo)

## Fichiers personnels (non versionnés)

`config.json` (clé API, chemins), `secret.key` (clé des sessions), `homereel.db` (bibliothèque, profils, progression), `custom/` (tes images personnelles), `backups/` et `cache/` sont ignorés par Git. Ne publie jamais ta clé TMDB.

## Sauvegardes

La sauvegarde ne contient que la base de données. Tes **images personnelles** sont dans le dossier `custom/` : copie-le à part de temps en temps.

Une fois par jour, HomeReel copie `homereel.db` (bibliothèque, badges, profils, progression, corrections de jaquettes) dans `backups/` et garde les 5 dernières (`backups_keep`). Pour restaurer : arrête HomeReel, copie une sauvegarde à la place de `homereel.db`, relance.

## Développement

| Fichier | Rôle |
|---|---|
| `app.py` | Point d'entrée (`python app.py`) |
| `homereel/core.py` | Configuration, base de données, objets partagés |
| `homereel/scan.py` | Scan des dossiers, classement film / série, diagnostic |
| `homereel/tmdbapi.py` | Fiches, jaquettes et épisodes TMDB |
| `homereel/profiles.py` | Profils, codes, sessions, liens temporaires |
| `homereel/library.py` | Bibliothèque, affiches, badges, progression |
| `homereel/media.py` | Pistes, sous-titres, conversion |
| `homereel/art.py` | Images personnelles et service des images |
| `homereel/videos.py` | Bibliothèque Vidéos : scan, catégories, miniatures |
| `homereel/backup.py` | Sauvegarde quotidienne |
| `static/index.html` | Interface : structure de la page |
| `static/style.css` | Interface : styles et trois thèmes |
| `static/app.js` | Interface : logique (bibliothèque, fiche, lecteur, profils) |
| `static/theme.js` | Applique le thème avant l'affichage |
| `tests/` | Tests automatiques |

```
python -m pip install -r requirements-dev.txt
python -m pytest
```

Test de l'interface (Node.js 18 ou plus) : il lance HomeReel avec une petite bibliothèque factice, ouvre la page dans jsdom et vérifie les parcours (profils, recherche, badges, thèmes, fiche, lecteur, diagnostic).

```
cd tests/ui
npm install
npm test
```

Les tests couvrent le scan, les profils, la progression, les liens temporaires, les sous-titres, les pistes, les badges, les sauvegardes et le service des fichiers de l'interface. Ceux qui utilisent de vrais fichiers vidéo demandent ffmpeg et ffprobe, et sont ignorés s'ils sont absents. Ils tournent aussi sur GitHub à chaque envoi (onglet Actions). Pour utiliser un autre dossier de données (config, base, cache), définir la variable d'environnement `HOMEREEL_HOME`.

## Crédits

Ce produit utilise l'API TMDB mais n'est ni approuvé ni certifié par TMDB.
