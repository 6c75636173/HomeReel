# HomeReel, version Python

La version complète, qui sert aussi les téléphones et les télés de la maison. Pour un usage simple sur le PC, préfère [`HomeReel.exe`](../README.md) : les deux partagent la même bibliothèque. · [English](python-version.en.md)

| Accueil | Toutes les sagas, sous les films | Fiche d'un film |
|---|---|---|
| ![Accueil](python-accueil.png) | ![Toutes les sagas, sous les films](python-sagas.png) | ![Fiche d'un film](python-fiche.png) |

<sub>Captures faites avec des films et des affiches inventés.</sub>

**Dans ce guide** : [Fonctionnalités](#fonctionnalités) · [Installation (Windows)](#installation-windows) · [Application de bureau](#application-de-bureau) · [Options de config.json](#options-de-configjson) · [Accès depuis un téléphone ou une TV](#accès-depuis-un-téléphone-ou-une-tv) · [Interface et thèmes](#interface-et-thèmes) · [Lecteur : commandes](#lecteur--commandes) · [Profils](#profils) · [Lecture](#lecture) · [Comment ça marche](#comment-ça-marche) · [Recherche et badges](#recherche-et-badges) · [Images personnelles](#images-personnelles) · [Bibliothèque Vidéos](#bibliothèque-vidéos) · [Diagnostic](#diagnostic) · [Rangement conseillé](#rangement-conseillé) · [Dépannage](#dépannage) · [Limites connues](#limites-connues) · [Fichiers personnels (non versionnés)](#fichiers-personnels-non-versionnés) · [Sauvegardes](#sauvegardes) · [Développement](#développement)

## Fonctionnalités

- **Application Windows** légère : sa fenêtre, son icône près de l'horloge, ses raccourcis
- Scan automatique de tes dossiers vidéo : reconnaissance du titre, de l'année, de la saison et de l'épisode
- Jaquettes, résumés, genres, notes et images de fond récupérés sur [TMDB](https://www.themoviedb.org), puis conservés en local (fonctionne ensuite hors ligne)
- Fiche détaillée au clic : durée, réalisateur, distribution, titres proches déjà présents dans ta bibliothèque, noms, résumés et vignettes des épisodes
- Un clic sur un acteur affiche tous ses titres de ta bibliothèque
- Correction en un clic d'une mauvaise jaquette
- Reprise de lecture, « vu / non vu », titres en cours sur l'accueil, épisode suivant avec compte à rebours
- Tous les films dans une seule grille, puis toutes les sagas en dessous ; pareil pour les séries
- Profils façon « Qui regarde ? », avec code facultatif, photo et rôle : administrateur, utilisateur ou **enfant** (seulement les titres de son âge)
- **Page Réglages** : dossiers, clé TMDB, accès réseau… sans éditer de fichier
- Nouveaux fichiers ajoutés tout seuls ; un fichier renommé ou déplacé garde sa progression
- **Mode TV** : tout se pilote à la télécommande ou aux flèches
- Lecteur plein cadre : langue audio, qualité, vitesse, aperçu sur la barre, saut de l'intro, sous-titres externes (`.srt`, `.vtt`, `.ass`), intégrés, ou cherchés en ligne
- Conversion à la volée par la carte graphique si possible, HDR adapté aux écrans normaux
- Fluide même avec plusieurs milliers de films : les affiches s'affichent par paquets au fil du défilement
- **Images personnelles** : ajoute ta propre affiche, image de fond ou image d'épisode quand il n'y en a pas (ou si tu préfères la tienne)
- **Bibliothèque « Vidéos »** pour tes clips courts (type YouTube), rangés en catégories-tuiles : Garry's Mod, Minecraft…
- Affiches chargées au fil du défilement, en version légère : la page s'ouvre vite, même sur téléphone
- Quatre thèmes au choix (menu du profil) : Nuit de cinéma, Salle de projection, Verre dépoli, Grand jour
- Sauvegarde quotidienne de la base (badges, profils, progression)
- Langue préférée par profil : le lecteur choisit seul la piste (ou les sous-titres) dans ta langue, et un badge « VF » signale les films qui l'ont
- Page « Diagnostic » : erreurs de scan, films non reconnus, doublons et formats ignorés, avec correction film / série
- Recherche qui comprend les accents, la ponctuation, le titre original, le nom du fichier et la saga : « star wars » trouve tout l'univers
- **Badges** : regroupe les films d'un même univers (Star Wars, Moi, moche et méchant…), à la main ou en un clic depuis une recherche
- Tri, filtre par genre
- Lecture dans le navigateur (conversion ffmpeg si besoin) ou dans ton lecteur habituel
- Accès depuis un téléphone ou une TV du réseau local
- Aucun compte, aucun serveur externe : seules les requêtes TMDB sortent de ton PC

## Installation (Windows)

1. Télécharger le projet ([code source de la dernière version](https://github.com/6c75636173/HomeReel/releases/latest)) et installer [Python](https://www.python.org/downloads/) 3.10 ou plus, en cochant **« Add python.exe to PATH »**.
2. Dans le dossier du projet, ouvrir PowerShell et lancer :
   ```
   python installer.py
   ```
   HomeReel s'ouvre dans sa fenêtre, et un raccourci est créé sur le bureau et dans le menu Démarrer. Crée ton profil : le premier est administrateur.
3. Dans la page **Réglages** (elle est proposée tant que la bibliothèque est vide, puis dans le menu de l'avatar), ajoute les dossiers de tes films et séries. Évite de choisir un disque entier : le scan serait long.
4. Pour les affiches et les résumés, crée un compte gratuit sur [themoviedb.org](https://www.themoviedb.org), récupère la **clé d'API** (Paramètres, puis API) et colle-la dans les réglages. Le bouton « Tester » la vérifie.
5. Pour les formats que le navigateur ne lit pas, installe [ffmpeg](https://ffmpeg.org) : `winget install ffmpeg`.

**Mise à jour depuis une version précédente** : remplace les fichiers du projet en gardant `config.json`, `homereel.db`, `secret.key`, `custom/`, `cache/` et `backups/`, puis lance `python installer.py`. Ton premier profil devient administrateur, les autres deviennent utilisateurs : change les rôles dans « Profils et rôles ».

**Désinstaller** : `python installer.py --retirer` enlève les raccourcis et le démarrage automatique ; tes données restent dans le dossier.

## Application de bureau

- **Fenêtre** : elle utilise Edge, déjà présent dans Windows, sans onglets ni barre d'adresse. Relancer HomeReel remet la fenêtre existante devant.
- **Fermer la fenêtre** quitte tout, sauf si les autres appareils de la maison ont accès à HomeReel : le serveur reste alors près de l'horloge (Réglages, « Quand je ferme la fenêtre »).
- **Icône près de l'horloge** : clic pour ouvrir, clic droit pour actualiser ou quitter.
- **Démarrer avec Windows** : dans les réglages, désactivé par défaut. HomeReel démarre alors sans ouvrir sa fenêtre.
- **Raccourcis** : **Ctrl+F** rechercher, **Ctrl+1 / 2 / 3** films, séries, vidéos, **Ctrl+,** réglages, flèches pour passer d'une affiche à l'autre, clic droit sur une affiche pour les actions rapides.
- **Mémoire** : la consommation du moment est affichée dans les réglages. Pendant un film, ou fenêtre réduite depuis 30 secondes, les affiches quittent la mémoire.
- **En console** (terminal de VS Code, serveur sans écran, autre système) : `python app.py` fonctionne dans le navigateur. Le terminal montre les dossiers analysés, le nombre de titres, puis chaque image téléchargée avec le chemin du fichier :

  ```
  Films et séries : E:/Films, E:/Series
  Vidéos          : E:/Videos
  Bibliothèque : 214 films, 12 séries, 35 vidéos
    Affiche    Gladiator (2000)  →  E:\HomeReel\cache\movie_98.jpg
    Fond       Gladiator (2000)  →  E:\HomeReel\cache\movie_98_bg.jpg
  Terminé : 2 images téléchargées dans E:\HomeReel\cache
  ```

  Les images déjà présentes ne sont pas retéléchargées. Pour tout reprendre, efface les fichiers `.jpg` du dossier `cache/` et relance.

En cas de souci au lancement, regarde `homereel.log` et `homereel-erreur.log` dans le dossier du projet.

## Options de `config.json`

Tout se règle dans la page **Réglages**, ouverte sur le PC qui héberge HomeReel avec un profil administrateur. Le fichier reste modifiable à la main (HomeReel arrêté) :

| Option | Rôle |
|---|---|
| `tmdb_api_key` | Clé d'API TMDB (clé v3 ou jeton v4) |
| `folders` | Dossiers à scanner (films et séries) |
| `video_folders` | Dossiers de la bibliothèque Vidéos (clips courts), jamais analysés comme des films. Le premier sous-dossier devient la catégorie |
| `port` | Port de l'application (5000 par défaut) |
| `open_browser` | Ouvre le navigateur au lancement (en console seulement) |
| `on_close` | Fenêtre fermée : `auto` (continuer si la maison a accès), `quit` ou `tray` |
| `vlc_path` | Chemin de VLC pour « Ouvrir dans le lecteur du PC » (sinon lecteur par défaut) |
| `host` | `127.0.0.1` : ce PC seulement. `0.0.0.0` : tout le réseau local |
| `backups_keep` | Nombre de sauvegardes de la base à conserver (5 par défaut) |
| `watch_folders` | Ajoute tout seul les nouveaux fichiers, 30 secondes après la fin de leur copie |
| `encoder` | Conversion par `auto`, `cpu`, `nvenc` (NVIDIA), `qsv` (Intel), `amf` (AMD) ou `videotoolbox` (Apple) |
| `max_transcodes` | Nombre de conversions d'image en même temps (2 par défaut) |
| `opensubtitles_key` | Clé d'API OpenSubtitles.com, pour chercher des sous-titres (facultatif) |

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

En haut : **Films / Séries / Vidéos**, la recherche (raccourci **/**), les **Filtres** (genre, tri, non vus, dans ma langue) et ton **avatar**, qui ouvre le menu : langue audio, thème, mode TV, profil, réglages, diagnostic. Sur téléphone, les onglets passent en bas de l'écran.

L'accueil propose de **reprendre** le dernier titre en cours, ou l'épisode à suivre, puis affiche **tous tes films** dans une seule grille. **Toutes tes sagas** viennent en dessous, après une séparation discrète. L'onglet Séries suit la même présentation. « ⋯ » puis « Retirer de Reprendre » enlève un titre abandonné, sans effacer sa progression.

Sur les affiches : barre de progression, coche « vu », et nombre d'épisodes restants pour les séries. Le bouton **Retour** ferme le lecteur, puis la fiche.

| Thème | Ambiance |
|---|---|
| **Nuit de cinéma** | Fond presque noir, un seul accent rouge, titres en gras sans empattement : les affiches font tout le travail |
| **Salle de projection** | Fond prune, crème et or, titres en serif, coins arrondis, badges en forme de billets |
| **Verre dépoli** | Graphite, panneaux translucides et flous ; la fiche d'un film prend la couleur dominante de son affiche |
| **Grand jour** | Thème clair, accent vert d'eau |

Le style est entièrement dans `static/style.css`, piloté par des variables : ajouter un thème revient à ajouter un bloc `[data-theme="..."]` et une ligne dans la liste `THEMES` de `static/app.js`.

**Mode TV** (menu de l'avatar) : tout est plus grand et se pilote aux flèches, Entrée et Retour. Il s'active seul sur les navigateurs de TV reconnus.

## Lecteur : commandes

| Touche | Action |
|---|---|
| **espace** ou **K** | Lecture / pause |
| **← →** | Reculer / avancer de 10 secondes (plusieurs appuis s'additionnent) |
| **↑ ↓**, **M** | Volume, couper le son |
| **[ ]** | Vitesse |
| **F**, **N**, **Échap** | Plein écran, épisode suivant, retour à la fiche |

Au doigt : un appui montre ou cache les commandes, un double appui à gauche ou à droite recule ou avance. Au survol de la barre, une petite image montre le passage (avec ffmpeg). Volume, vitesse et style des sous-titres sont retenus sur l'appareil.

**Passer l'intro** : dans les réglages du lecteur, « Début ici » puis « Fin ici » mémorisent l'intro de la série. Ensuite, un bouton « Passer l'intro » apparaît pendant l'intro de chaque épisode. Un chapitre nommé « intro », « opening » ou « générique » est utilisé automatiquement.

**Épisode suivant** : proposé pendant les 40 dernières secondes, puis lancé après un compte à rebours de 8 secondes que tu peux annuler.

## Profils

Le premier profil est **administrateur**. Ensuite, un profil ne se crée que depuis le PC qui héberge HomeReel. Chaque profil a sa progression, ses « vus », sa langue audio, sa photo ou sa couleur, et un code facultatif (« Mon profil » dans le menu). Code oublié : `python app.py reset-pin NomDuProfil`, à lancer sur le PC. La session est retenue 30 jours sur l'appareil.

| Rôle | Ce qu'il peut faire |
|---|---|
| **Administrateur** | Tout : fiches, images, badges, catégories, diagnostic, rôles. Les réglages demandent en plus d'être sur le PC |
| **Utilisateur** | Regarder, marquer vu, enregistrer une intro, chercher des sous-titres |
| **Enfant** | Voir seulement les titres autorisés jusqu'à son âge. Le serveur refuse les autres, même avec leur adresse |

L'âge conseillé vient de TMDB (classification française, sinon américaine). **Un titre dont l'âge est inconnu est caché aux enfants** ; un administrateur peut le fixer depuis la fiche, menu « ⋯ », « Âge conseillé ». Les vidéos personnelles sont cachées tant qu'on ne leur a pas donné d'âge. Mets un code aux profils adultes, sinon un enfant peut les ouvrir.

**Langue audio préférée** : le lecteur choisit la piste dans cette langue si elle existe, sinon les sous-titres dans cette langue, sinon il te prévient. Un badge (« VF ») signale les films qui ont cette piste.

## Lecture

- **Lecture directe** : quand le navigateur sait lire le fichier, il le reçoit tel quel. HomeReel lui demande s'il connaît le codec (HEVC / H.265, AV1, AC3…) au lieu de convertir par précaution.
- **Conversion** : sinon, ffmpeg convertit à la volée. Si seul le son pose problème (DTS, par exemple), l'image est gardée telle quelle et le processeur travaille très peu. Un saut loin dans le film prend une à deux secondes. La conversion se met en pause quand elle a 90 secondes d'avance et efface ce qui a été vu : quelques minutes de film sur le disque, jamais le film entier.
- **Carte graphique** : NVIDIA, Intel et AMD sont essayées au lancement. Si la carte refuse un fichier, le processeur prend le relais.
- **HDR et 4K** : une image HDR convertie est adaptée aux écrans normaux (si ton ffmpeg contient `zscale`). Sans carte graphique, la 4K est ramenée en 1080p.
- **Sous-titres** : `.srt`, `.vtt`, `.ass` à côté de la vidéo (`Film.mkv`, `Film.fr.srt`), pistes texte intégrées, ou « Chercher en ligne » dans les réglages du lecteur, avec une clé OpenSubtitles.com gratuite.
- **Sous-titres image** (DVD, Blu-ray) : listés « image, incrustée ». Les choisir oblige à réencoder l'image. Ils ne sont jamais choisis automatiquement.
- **DVD non convertis** : les `.iso` et les dossiers `VIDEO_TS` s'ouvrent dans le lecteur du PC (VLC conseillé).

## Comment ça marche

1. **Scan** : HomeReel parcourt tes dossiers et devine titre, année, saison et épisode d'après les noms de fichiers.
2. **TMDB** : une seule requête par titre pour l'affiche et les informations, puis les images sont enregistrées dans `cache/`. Ensuite tout s'affiche hors ligne.
3. **Affichage** : une barre indique l'avancement. Les nouveaux fichiers sont détectés tout seuls ; « Actualiser la bibliothèque » relance le scan à la main.
4. **Fichier renommé ou déplacé** : reconnu à sa taille et à sa date (ou à son nom), il garde progression, badges et images. En cas de doute entre deux fichiers identiques, HomeReel ne devine pas.

## Recherche et badges

La recherche ignore les accents et la ponctuation et cherche dans le titre français, le **titre original**, le **nom du fichier**, la **saga TMDB** et les badges. Les mots peuvent être dans n'importe quel ordre : « moche mechant » trouve « Moi, moche et méchant 2 ».

Sous la grille, la partie **Sagas** regroupe les films d'un même univers ; ils restent aussi visibles un par un au-dessus. Un clic ouvre la saga dans l'ordre de sortie, **Tous les films** ou **Échap** ramène au même endroit. Pour en trouver une vite, tape son nom dans la recherche. Il y en a de deux sortes :

- **Les sagas TMDB** d'au moins deux films, ajoutées automatiquement (« Star Wars Collection »…). TMDB sépare parfois un univers en plusieurs sagas, par exemple les films des Minions et ceux de « Moi, moche et méchant ».
- **Tes badges**, pour réunir ce que TMDB sépare. Deux façons de les créer :
  1. Tape une recherche (par exemple `star wars`) : une barre propose « Ajouter à ce badge », dont le nom est déjà rempli. Tous les résultats y entrent d'un coup.
  2. Dans la fiche d'un film, menu « ⋯ », « Ajouter un badge ». La croix d'un badge le retire de ce film.

Un film peut avoir plusieurs badges. Les badges sont partagés entre les profils. Si un badge ne contient plus aucun film, il disparaît.

Si un dossier de ta configuration est introuvable (disque débranché), le scan ne supprime rien : la bibliothèque, les badges et la progression sont conservés, et le Diagnostic signale le dossier.

## Images personnelles

Dans la fiche d'un film ou d'une série, le menu « ⋯ » permet de changer l'affiche ou l'image de fond, et de rétablir celles d'origine. Le menu « ⋯ » de chaque épisode fait de même pour sa vignette. Choisis un fichier image (JPEG, PNG, WebP… 10 Mo au maximum) : HomeReel le redimensionne (affiche 600 px, fond 1280 px, épisode 480 px) et l'enregistre dans le dossier `custom/`.

Une image personnelle passe avant celle de TMDB et n'est jamais écrasée par une mise à jour. Pratique pour un titre que TMDB ne connaît pas : une fiche sans affiche affiche enfin ta tuile. Les images sont supprimées avec le titre quand il disparaît de la bibliothèque. **Pense à sauvegarder `custom/`** : il n'est pas dans les sauvegardes de la base.

## Bibliothèque Vidéos

Un troisième onglet, **Vidéos**, pour les clips courts qui n'ont rien à faire avec TMDB : captures de parties, vidéos YouTube téléchargées, montages…

1. Dans **Réglages**, ajoute le dossier à la liste **Vidéos** (ou `"video_folders": ["D:/Videos"]` dans `config.json`). Il n'apparaît alors ni dans Films ni dans Séries, même s'il est aussi dans leur liste ou dans un dossier plus grand.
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
| Windows bloque `HomeReel.bat` ou `HomeReel.pyw` | Dans PowerShell, dans le dossier du projet : `Get-ChildItem -Recurse \| Unblock-File`, ou lance `python installer.py` |
| Aucune jaquette | Vérifie la clé TMDB dans les réglages, bouton « Tester ». Vérifie aussi que `cache/` se remplit |
| Un film du disque n'apparaît pas | Ouvre « Diagnostic » : erreurs de scan, formats ignorés. Regarde aussi l'onglet Séries (un film peut y être classé par erreur) et clique sur « Actualiser » après un ajout |
| Un film affiche l'affiche d'un autre | TMDB a pris le mauvais résultat (fréquent avec des titres comme « Episode VII »). Ouvre « Diagnostic », section « même fiche TMDB », puis « Corriger la fiche » dans son menu « ⋯ ». Le nom du fichier est affiché sous le titre |
| J'ai perdu mes badges ou ma progression | Arrête HomeReel, puis `python app.py restore homereel-AAAAMMJJ.db` avec le fichier le plus récent de `backups/` |
| Mauvaise jaquette | Ouvre la fiche, menu « ⋯ », « Corriger la fiche » |
| Le téléphone « tourne dans le vide » | Utilise l'adresse IP du PC (jamais `127.0.0.1`), choisis « Tous les appareils de la maison » dans les réglages, crée la règle de pare-feu, vérifie le même Wi-Fi |
| Impossible de créer un profil depuis le téléphone | Une fois le premier profil créé, seul le PC qui héberge HomeReel peut en ajouter |
| Code de profil perdu | Sur le PC : `python app.py reset-pin NomDuProfil` supprime le code de ce profil |
| La vidéo ne se lit pas | Installe ffmpeg, ou ouvre-la dans un lecteur externe (bouton « Ouvrir dans le lecteur… ») |
| Pas de son sur le téléphone (volume grisé) | Le film a un son AC3 ou DTS que le navigateur du téléphone ne lit pas : installe ffmpeg sur le PC (conversion automatique en stéréo), ou ouvre-le dans VLC |
| « Ouvrir dans un lecteur » n'ouvre que le navigateur | Aucune application du téléphone n'accepte les liens vidéo : installe VLC et choisis « VLC », ou utilise « Copier le lien » puis « Flux réseau » dans le lecteur |

**`HomeReel.exe` est bloqué par Windows ?** Le Contrôle intelligent des applications peut refuser un programme non signé. Cette version passe par Python et Edge, tous deux signés : elle n'est pas concernée.

## Limites connues

- Les sagas TMDB ne couvrent pas tout un univers : c'est le rôle des badges personnels
- Pendant une conversion, un saut au-delà de la partie déjà prête relance ffmpeg (1 à 2 secondes)
- Les sous-titres image (DVD, Blu-ray) ne peuvent qu'être incrustés dans la vidéo : conversion plus lourde, pas de réglage de taille ni de couleur
- La reconnaissance automatique de l'intro n'existe pas : elle vient d'un chapitre du fichier ou de ce que tu enregistres
- Une conversion ffmpeg sollicite le processeur ; le son surround dépend de l'appareil (un téléphone le mixe en stéréo)

## Fichiers personnels (non versionnés)

`config.json` (clé API, chemins), `secret.key` (clé des sessions), `homereel.db` (bibliothèque, profils, progression), `custom/` (tes images personnelles), `subs/` (sous-titres téléchargés), `backups/` et `cache/` sont ignorés par Git. Ne publie jamais ta clé TMDB.

## Sauvegardes

La sauvegarde ne contient que la base de données. Tes **images personnelles** sont dans le dossier `custom/` : copie-le à part de temps en temps.

Une fois par jour, HomeReel copie `homereel.db` (bibliothèque, badges, profils, progression, corrections de jaquettes) dans `backups/` et garde les 5 dernières (`backups_keep`). Pour restaurer, arrête HomeReel puis lance `python app.py restore homereel-AAAAMMJJ.db`. Ne copie pas le fichier à la main : la base a des fichiers compagnons (`-wal`, `-shm`) qu'il faut retirer en même temps.

## Développement

| Fichier | Rôle |
|---|---|
| `HomeReel.pyw` | Application de bureau |
| `app.py` | Lancement en console (`python app.py`) |
| `installer.py` | Bibliothèques et raccourcis Windows |
| `homereel/desktop.py` | Fenêtre, instance unique, démarrage avec Windows |
| `homereel/tray.py` | Icône près de l'horloge |
| `homereel/server.py` | Mise en route commune |
| `homereel/core.py` | Configuration, base de données, objets partagés |
| `homereel/scan.py` | Scan des dossiers, classement film / série, diagnostic |
| `homereel/tmdbapi.py` | Fiches, jaquettes et épisodes TMDB |
| `homereel/profiles.py` | Profils, codes, sessions, liens temporaires |
| `homereel/library.py` | Bibliothèque, affiches, badges, progression |
| `homereel/media.py` | Pistes, sous-titres, aperçus |
| `homereel/hls.py` | Conversion à la volée (HLS), carte graphique, HDR |
| `homereel/subs.py` | Recherche de sous-titres en ligne |
| `homereel/moves.py` | Fichiers renommés ou déplacés |
| `homereel/settings.py` | Page Réglages |
| `homereel/watcher.py` | Surveillance des dossiers |
| `homereel/art.py` | Images personnelles et service des images |
| `homereel/videos.py` | Bibliothèque Vidéos : scan, catégories, miniatures |
| `homereel/backup.py` | Sauvegarde quotidienne |
| `static/index.html` | Interface : structure de la page |
| `static/style.css` | Interface : styles et quatre thèmes |
| `static/app.js` | Interface : démarrage, thèmes, connexion |
| `static/js/` | Interface : bibliothèque, fiche, lecteur, vidéos, réglages, navigation |
| `static/vendor/` | hls.js (licence Apache 2.0), fourni avec le projet : aucun CDN |
| `static/theme.js` | Applique le thème avant l'affichage |
| `tests/` | Tests automatiques |

```
python -m pip install -r requirements-dev.txt
python -m pytest
```

Test de l'interface (Node.js 20 ou plus) : il lance HomeReel avec une petite bibliothèque factice, ouvre la page dans jsdom et vérifie les parcours (profils, recherche, badges, thèmes, fiche, lecteur, diagnostic).

```
cd tests/ui
npm install
npm test
```

Les tests couvrent le scan, les profils, la progression, les liens temporaires, les sous-titres, les pistes, les badges, les sauvegardes et le service des fichiers de l'interface. Ceux qui utilisent de vrais fichiers vidéo demandent ffmpeg et ffprobe, et sont ignorés s'ils sont absents. Ils tournent aussi sur GitHub à chaque envoi (onglet Actions). Pour utiliser un autre dossier de données (config, base, cache), définir la variable d'environnement `HOMEREEL_HOME`.

