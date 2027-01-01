# Nouveautés

## 4.2.0

### Ajouts

- **Tous les films dans une seule grille**, comme avant, et pareil pour les séries. Plus de rangées par genre
- **Toutes les sagas en dessous**, après une séparation discrète, sans barre de défilement. Leurs films restent aussi visibles un par un dans la grille. Un clic ouvre la saga dans l'ordre de sortie, et le retour ramène au même endroit
- **Téléchargements visibles dans le terminal** avec `python app.py` : chaque affiche, fond et image d'épisode, avec le chemin du fichier enregistré, puis un bilan
- `HomeReel.exe` : les dossiers de vidéos personnelles se choisissent aussi dans ses réglages

### Corrections

- **Un dossier de vidéos n'est plus jamais analysé comme des films**, même s'il est aussi dans « Films et séries » ou dans un dossier plus grand. Les vidéos déjà prises pour des films retournent dans l'onglet Vidéos avec leur progression, et rendent les affiches et les résumés qu'elles avaient pris
- Si un dossier « Videos » est rangé dans les films, HomeReel propose au démarrage de le réserver à l'onglet Vidéos
- Changer les dossiers prend effet tout de suite, sans attendre la fin de l'analyse en cours
- **Une affiche effacée du dossier `cache` est redemandée** au lancement suivant, comme les fonds et les images d'épisodes. Avant, elle restait vide
- `HomeReel.exe` : deux films reliés à la même fiche TMDB pouvaient se gêner, et l'un des deux restait sans affiche jusqu'au lancement suivant
- Une image impossible à enregistrer n'est plus annoncée comme une clé TMDB refusée

## 4.0.1

### Ajouts

- Le **code source du programme Windows** est dans le dépôt, avec tout ce qu'il faut pour le compiler
- Les **licences** de mpv, FFmpeg, SQLite, JSON for Modern C++, stb et hls.js sont fournies avec le programme
- Nouvelle présentation du projet en français et en anglais, et guide séparé pour la version Python

### Corrections

- Les sous-titres remontent quand les commandes du lecteur s'affichent, au lieu de passer dessous
- Le bouton Retour ne recouvre plus la première saison quand on fait défiler une fiche
- Version Python, sous Windows : retirer une affiche pendant qu'un appareil la chargeait donnait une erreur et laissait le fichier sur le disque

### Changements

- `HomeReel.exe` et `libmpv-2.dll` ne sont plus dans le code : ils se téléchargent avec chaque version, dans `HomeReel.zip`

## 4.0.0
- **HomeReel natif** (`native/`) : un vrai programme Windows en C++, sans navigateur ni Python. Interface Direct2D, lecture par mpv, même base que la version Python. Bibliothèque, séries, recherche, filtres, badges, correction de fiche, profils avec code, quatre thèmes, tout au clavier
- Correction : quitter un épisode dans ses 30 premières secondes ne fait plus disparaître la série de « Reprendre »

## 3.2.0
- **Application de bureau Windows** : fenêtre propre, icône près de l'horloge, une seule instance, démarrage avec Windows au choix ; installation et raccourcis avec `python installer.py`
- **Mémoire réduite** : bibliothèques Python chargées au besoin, affiches à la bonne taille, retirées pendant un film ou quand la fenêtre est réduite, module de conversion chargé seulement s'il sert, fenêtre Edge sans services inutiles
- Raccourcis de bureau, flèches entre les affiches, menu du clic droit, entrée directe s'il n'y a qu'un profil sans code
- Sous Windows, ffmpeg n'ouvre plus de fenêtre noire quand HomeReel tourne sans console

## 3.1.0
**Corrections**
- Un fichier renommé ou déplacé garde sa progression, ses « vus », ses badges et ses images
- Sous-titres intégrés décalés quand une conversion repartait en milieu de film
- Position fausse après un saut quand l'image n'était pas réencodée : le lecteur connaît maintenant l'instant exact du départ
- `Film.mkv` ne récupère plus les sous-titres de `Film 2.mkv`
- Une image TMDB en erreur n'est plus gardée comme affiche ; celles déjà enregistrées sont nettoyées et redemandées
- Un appareil du réseau déjà connecté ne peut plus créer de profil

**Interface**
- Accueil en rangées, épisode à suivre dans « Reprendre », progression et épisodes restants sur les affiches
- Fiche avec grande image de fond, actions rangées dans un menu « ⋯ », saison entière marquée vue
- Lecteur unique plein cadre : aperçu sur la barre, compte à rebours avant l'épisode suivant, double appui, qualité, style des sous-titres, fenêtre flottante, volume retenu
- Adresses par fiche et bouton Retour ; onglets en bas sur téléphone ; mode TV ; thème clair « Grand jour » ; icônes dessinées ; photo et couleur de profil

**Technique**
- Page Réglages ; `config.json` n'est plus obligatoire et les chemins avec `\` sont acceptés
- Rôles administrateur, utilisateur, enfant (âge conseillé TMDB ou choisi)
- Conversion en HLS, par la carte graphique si possible ; HEVC et AV1 laissés tels quels si le navigateur les lit ; HDR adapté ; conversions simultanées limitées
- Surveillance des dossiers, requêtes TMDB en parallèle, sous-titres `.vtt`, `.ass` et OpenSubtitles
- Serveur Waitress, base en mode WAL avec index, réponses compressées, liste de la bibliothèque allégée
- `python app.py restore fichier` pour remettre une sauvegarde
- `/transcode` est remplacé par `/api/hls` ; nouvelles dépendances : waitress, psutil, watchdog
- Interface découpée en plusieurs fichiers ; test de l'interface et tests sous Windows lancés sur GitHub

## 1.9.0
- **Images personnelles** : ajout ou remplacement de l'affiche et de l'image de fond d'un film ou d'une série, de la vignette d'un épisode ; elles priment sur TMDB, ne sont jamais écrasées, et se rétablissent d'un clic (dossier `custom/`)
- **Bibliothèque « Vidéos »** (onglet) pour les clips courts : dossiers `video_folders`, catégories en tuiles (un sous-dossier = une catégorie), catégories créées à la main (renommer, supprimer, image), vidéo rangée dans une catégorie depuis sa fiche, miniatures prises par ffmpeg ou choisies, recherche, même lecteur que les films
- Les vidéos ne passent jamais par TMDB, par « Reprendre » ni par le diagnostic
- Petites boîtes de saisie et messages intégrés à l'interface (plus de fenêtres du navigateur)

## 1.8.0
- **Flèches du lecteur** : plusieurs appuis (ou une touche maintenue) s'additionnent avec le temps visé affiché, puis un seul saut a lieu ; pendant une conversion, un saut dans la partie déjà chargée est immédiat et la dernière image reste affichée pendant un redémarrage (fin de l'écran noir)
- Fiche enrichie : durée, réalisateur (ou créateur), distribution, titres proches présents dans la bibliothèque ; un clic sur un acteur affiche tous ses titres ; les fiches existantes sont complétées au prochain scan
- Lecteur : vitesse de lecture (réglages ou touches `[` `]`), « Passer l'intro » (mémorisée par série ou lue dans les chapitres du fichier)
- Sous-titres image (DVD, Blu-ray) : incrustés dans la vidéo par ffmpeg quand on les choisit
- Grandes bibliothèques : les affiches s'ajoutent par paquets au fil du défilement, la recherche attend la fin de la frappe, et le sondage pendant un scan ne recharge plus toute la bibliothèque à chaque tic (essayé avec 2 000 films : 96 affiches au départ, un rendu en quelques millisecondes)
- Nouvelles captures du README, dont la fiche et le lecteur

## 1.7.0
- Nouvelle interface, en trois fichiers séparés : `static/index.html` (structure), `static/style.css` (styles), `static/app.js` (logique)
- Trois thèmes au choix dans le menu du profil : Nuit de cinéma, Salle de projection, Verre dépoli (couleur d'accent tirée de l'affiche)
- En-tête allégé : logo, onglets, recherche, bouton Filtres et avatar ; langue, thème, actualisation, diagnostic et changement de profil passent dans le menu de l'avatar
- Grand bandeau « Reprendre » avec l'image de fond, rangée des autres films en cours
- Fiche refaite : saisons en onglets, lecteur plus large, réglages de langue, son et sous-titres derrière un bouton, correction de fiche discrète
- Test de l'interface (jsdom) ajouté, lancé aussi sur GitHub
- **Retrait des versions préparées** (1.6.0) : trop gourmandes en disque et en écriture. Le dossier `cache/prepared/` est supprimé automatiquement au lancement ; les options `prepare` et `prepared_max_gb` n'existent plus

## 1.6.0
- Affiches chargées au fil du défilement et en version légère (miniatures de 300 px mises en cache) : page plus rapide, surtout sur téléphone
- Versions préparées : un film converti est préparé en arrière-plan puis lu comme un fichier normal (barre complète, avance rapide), avec limite d'espace
- Sauvegarde quotidienne de la base dans `backups/`
- Code découpé en modules (`homereel/`) ; `python app.py` reste la commande de lancement
- README en anglais (`README.en.md`)
- Les tests utilisent un vrai ffmpeg quand il est disponible

## 1.5.1
- Retour du lecteur natif (barre complète, flèches, avance rapide immédiate) chaque fois que le navigateur peut lire le film tel quel
- HomeReel demande au navigateur s'il sait lire le son AC3 / E-AC3 avant de décider de convertir : sur PC, les films de DVD ne sont plus convertis pour rien
- Pendant une conversion, les flèches se cumulent (un seul redémarrage) ; les raccourcis fonctionnent sans avoir à cliquer sur le lecteur
- Les analyses de pistes enregistrées par les versions précédentes sont refaites au besoin

## 1.5.0
- Nouveau lecteur : barre de position cliquable sur toute la durée, même pendant une conversion, temps écoulé / total, volume, plein écran avec commandes, raccourcis clavier, indicateur de chargement
- Une série n'est plus séparée en plusieurs fiches par les années de ses dossiers (la recherche TMDB échouait pour toutes sauf la première) ; les fiches existantes sont regroupées au prochain scan
- Si TMDB ne trouve pas un film avec l'année du fichier, nouvelle tentative sans l'année

## 1.4.0
- Badges : pastilles pour regrouper un univers, sagas TMDB automatiques et badges personnels (création en un clic depuis une recherche, ou depuis la fiche)
- Recherche améliorée : accents, ponctuation et ordre des mots ignorés ; cherche aussi dans le titre original, le nom du fichier, la saga et les badges
- Les fiches déjà enregistrées sont complétées automatiquement au prochain scan
- Un dossier introuvable (disque débranché) ne vide plus la bibliothèque, les badges ni la progression

## 1.3.2
- Le nom du fichier est affiché sous le titre dans la fiche d'un film
- Diagnostic : repère les fichiers différents qui ont reçu la même fiche TMDB (cas typique d'une mauvaise reconnaissance) et propose de les corriger

## 1.3.1
- Le champ du code de profil n'impose plus le clavier numérique sur téléphone (un code avec des lettres ne pouvait plus être saisi)
- Commande `python app.py reset-pin NomDuProfil` pour supprimer un code oublié
- Fiches : l'affiche garde ses proportions quand la fiche est longue (séries)
- Un épisode présent en plusieurs fichiers n'apparaît plus en double : une ligne, avec un choix de version dans le lecteur
- Captures d'écran dans le README

## 1.3.0
- Langue audio préférée par profil : choix automatique de la piste ou des sous-titres, avertissement si la langue manque, badge « VF » et filtre « Avec ma langue »
- Pistes audio et sous-titres lues une seule fois par ffprobe et gardées en base
- Page « Diagnostic » : erreurs de scan, formats ignorés, doublons, titres non reconnus, correction film / série
- Scan robuste : un fichier qui pose problème est signalé sans bloquer les autres
- Un même film en plusieurs fichiers devient un film à plusieurs versions (avant, un seul fichier restait visible)
- Distinction film / série plus stricte (un film numéroté, comme « Mission Impossible 3 », n'est plus pris pour un épisode)
- Formats supplémentaires : `.mpg`, `.mpeg`, `.ts`, `.m2ts`, `.mts`, `.flv`, `.divx`, `.ogv`, `.3gp`
- Tests automatiques (pytest) et exécution sur GitHub Actions

## 1.2.3
- Menu « Ouvrir dans un lecteur » sur téléphone : VLC, MX Player, menu Android, copie du lien, navigateur

## 1.2.2
- Sur téléphone, détection d'un film sans son lisible (AC3/DTS) et conversion automatique avec ffmpeg
- Les conversions faites pour un téléphone sont toujours en stéréo

## 1.2.1
- Sur téléphone, le bouton « Ouvrir dans le lecteur du téléphone » ouvre la vidéo dans l'application de lecture (lien temporaire de 6 h)
- Bouton « Plein écran » dans le lecteur intégré, avec passage automatique en paysage sur mobile

## 1.2.0
- Écran « Qui regarde ? » : profils avec code facultatif, progression et « Continuer » par profil (remplace le mot de passe unique)
- Lecteur : choix de la langue audio, mixage stéréo, position réglable pendant une conversion
- Sous-titres intégrés aux `.mkv` (formats texte), avec les `.srt` externes dans une seule liste
- Lecture directe uniquement quand le navigateur sait lire la vidéo et le son, sinon conversion ffmpeg (la vidéo H.264 est copiée, pas ré-encodée)

## 1.1.0
- Correction manuelle d'une mauvaise jaquette (« Ce n'est pas le bon ? »)
- Noms, résumés et vignettes des épisodes
- Reprise de lecture, « vu / non vu », rangée « Continuer », épisode suivant automatique
- Sous-titres `.srt` à côté de la vidéo
- Conversion à la volée avec ffmpeg pour les formats non lus par le navigateur
- Images `.iso` et dossiers `VIDEO_TS` (ouverture dans VLC)
- Tri, filtre par genre, note, image de fond
- Lanceur `HomeReel.bat`, ouverture automatique du navigateur
- Accès réseau protégé par mot de passe (optionnel)

## 1.0.0
- Première version : scan, jaquettes TMDB, grille, fiche, lecture
