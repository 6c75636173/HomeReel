<div align="center">

<img src="docs/icone.png" width="96" alt="">

# HomeReel

**Tes films et tes séries, sur ton PC, dans une belle bibliothèque.**
Gratuit, open source, sans compte ni abonnement. Tu choisis tes dossiers, HomeReel s'occupe des affiches.

[![Télécharger](https://img.shields.io/badge/T%C3%A9l%C3%A9charger-HomeReel-E5484D?style=for-the-badge)](https://github.com/6c75636173/HomeReel/releases/latest)

![Windows 10 et 11](https://img.shields.io/badge/Windows-10%20et%2011%20(64%20bits)-3D86FF)
![C++20](https://img.shields.io/badge/C%2B%2B-20-8B5CF6)
![Licence MIT](https://img.shields.io/badge/licence-MIT-22A35A)
![État : bêta](https://img.shields.io/badge/%C3%A9tat-b%C3%AAta-F97316)
[![Tests](https://github.com/6c75636173/HomeReel/actions/workflows/tests.yml/badge.svg)](https://github.com/6c75636173/HomeReel/actions/workflows/tests.yml)

[Fonctions](#fonctions) · [Installation](#installation) · [Ranger ses fichiers](#ranger-ses-fichiers) · [Vie privée](#vie-privée) · [Questions](#questions) · [Nouveautés](CHANGELOG.md) · [English](README.en.md)

<img src="docs/accueil.png" alt="L'accueil de HomeReel : un film à reprendre, les titres en cours et les ajouts récents">

</div>

> [!IMPORTANT]
> Le programme Windows est en **bêta**. Si tu utilises déjà HomeReel, copie ton dossier avant de passer à cette version.

## Fonctions

### Regarder

<div align="center"><img src="docs/lecture.gif" alt="Un clic sur Reprendre lance le film à 47 minutes, avec ses sous-titres"></div>

- **Reprendre au bon endroit**, avec l'épisode suivant proposé à la fin.
- **La bonne langue toute seule** : la piste audio de ton choix, sinon des sous-titres dans cette langue.
- **Tous les formats courants** sans rien installer d'autre : le moteur de [mpv](https://mpv.io) est fourni.
- **Passer l'intro** : note son début et sa fin une fois, le bouton apparaît ensuite à chaque épisode.

### Retrouver

| Un film | Une série |
|---|---|
| ![Fiche d'un film : résumé, note, durée, distribution](docs/fiche.png) | ![Fiche d'une série : saisons et épisodes](docs/serie.png) |
| **Toute la bibliothèque** | **Le lecteur** |
| ![Fin de la grille des films, puis toutes les sagas](docs/films.png) | ![Commandes du lecteur et choix des sous-titres](docs/lecteur.png) |

- **Affiches, résumés, notes et acteurs** viennent de [TMDB](https://www.themoviedb.org), puis restent sur ton PC.
- **Tous tes titres dans une seule grille**, puis toutes tes sagas réunies en dessous.
- **Une recherche tolérante** : accents, ponctuation, titre original, saga ou acteur.
- **Des badges** pour réunir tout un univers, en plus des sagas reconnues automatiquement.
- **Une fiche à corriger ?** Cherche le bon titre et choisis-le dans la liste.
- **Un fichier renommé ou déplacé** garde sa progression.

### Partager le PC

<div align="center"><img src="docs/profils.png" width="720" alt="L'écran Qui regarde ? avec quatre profils"></div>

- **Un profil par personne**, avec sa progression, sa langue et un code facultatif.
- **Un profil enfant** ne voit que les titres de son âge. L'âge se règle dans la [version Python](docs/version-python.md#profils).

### À ton goût

<div align="center"><img src="docs/themes.gif" alt="Les quatre thèmes : Nuit de cinéma, Salle de projection, Bleu nuit, Grand jour"></div>

Quatre thèmes : **Nuit de cinéma**, **Salle de projection**, **Bleu nuit** et **Grand jour**.

<details>
<summary><b>Voir la page Réglages</b></summary>
<br>

![Dossiers, clé TMDB, langue audio et thème](docs/reglages.png)

</details>

<sub>Captures faites dans un environnement de test, avec des films et des affiches inventés. Le cadre de la fenêtre est reproduit, et le temps de chargement est coupé dans l'animation de lecture.</sub>

## Installation

**Il te faut** Windows 10 ou 11 en 64 bits.

1. Télécharge `HomeReel.zip` dans la [dernière version](https://github.com/6c75636173/HomeReel/releases/latest).
2. Extrais **tout** le dossier : `HomeReel.exe` a besoin de `libmpv-2.dll` à côté de lui.
3. Lance `HomeReel.exe`, crée ton profil, puis choisis tes dossiers.
4. Pour les affiches, crée une clé gratuite sur [themoviedb.org](https://www.themoviedb.org) (Paramètres, puis API) et colle-la dans les réglages.

L'appli n'est pas signée, Windows peut donc afficher un avertissement ou la bloquer. Ne désactive pas ta protection : [compile HomeReel toi-même](#compiler) ou utilise la [version Python](docs/version-python.md).

**Tu as déjà HomeReel ?** Mets les fichiers dans ton dossier actuel, à côté de `config.json` et `homereel.db`. Bibliothèque, profils et progression sont repris.

### Raccourcis

| Bibliothèque | | Lecteur | |
|---|---|---|---|
| **Flèches**, **Entrée** | Se déplacer, ouvrir | **Espace** | Lecture, pause |
| **Échap** | Revenir | **← →** | Reculer, avancer de 10 s (**Ctrl** : 60 s) |
| **Ctrl + F** ou **/** | Rechercher | **↑ ↓**, **M** | Volume, couper le son |
| **Ctrl + 1**, **Ctrl + 2** | Films, séries | **A**, **S** | Langue, sous-titres |
| **F5** | Actualiser les dossiers | **N** | Épisode suivant |
| **Clic droit** | Actions rapides | **[ ]** | Vitesse |
| **F11** | Plein écran | **F** | Plein écran |

## Deux versions, une bibliothèque

`HomeReel.exe` est la version à utiliser sur le PC. La **version Python**, plus ancienne et plus complète, sert aussi le téléphone et la télé. Les deux partagent la même base : tu peux passer de l'une à l'autre.

<div align="center"><img src="docs/telephone.png" width="440" alt="HomeReel ouvert sur un téléphone, avec la version Python"></div>

| | `HomeReel.exe` | Version Python |
|---|:---:|:---:|
| Films, séries, recherche, badges, profils | ✅ | ✅ |
| Rien d'autre à installer | ✅ | Python, et ffmpeg selon les formats |
| Téléphone et télé de la maison | | ✅ |
| Clips personnels, rangés par catégories | | ✅ |
| Changer une affiche, régler les rôles et les âges | | ✅ |
| Sous-titres en ligne, page de diagnostic | | ✅ |

**[Installer la version Python →](docs/version-python.md)**

## Ranger ses fichiers

```
Films/
  Gladiator (2000).mkv
  Gladiator (2000).fr.srt
Series/
  Breaking Bad/
    Saison 01/
      S01E01.mkv
```

Un nom propre donne la bonne fiche : le titre et l'année pour un film, la saison et l'épisode pour une série.

## Vie privée

- **Aucun compte HomeReel, aucune statistique.** Tes vidéos ne quittent jamais ton PC.
- **Une seule connexion** : TMDB, avec ta clé, pour les fiches et les images. Une fois enregistrées, elles s'affichent hors ligne. La version Python interroge aussi OpenSubtitles, seulement si tu ajoutes une clé.
- **Tes fichiers vidéo ne sont ni déplacés, ni renommés, ni supprimés.**
- **Tout reste dans le dossier de HomeReel** : la base, les images et une sauvegarde par jour.

> [!WARNING]
> `config.json` contient ta clé TMDB. Ne le partage pas et ne l'envoie pas sur GitHub.

## Mémoire

HomeReel est écrit en C++ natif, sans moteur web. L'écran n'est redessiné que si quelque chose bouge, les images en mémoire sont plafonnées à 72 Mo et le lecteur n'est chargé qu'au premier film. La mémoire utilisée sur ton PC s'affiche en bas des réglages.

## Limites connues

- L'interface est en français uniquement.
- Le programme a surtout été testé dans un environnement qui imite Windows. Tes retours sur un vrai PC sont précieux.
- Il est arrivé une fois, pendant les tests, qu'une vidéo reste noire au lancement. Reviens en arrière et relance-la, puis [signale-le](https://github.com/6c75636173/HomeReel/issues/new/choose).
- TMDB sépare parfois un même univers en plusieurs sagas : c'est à ça que servent les badges.

## Questions

**Un film n'a pas d'affiche ou affiche la mauvaise ?**
Vérifie d'abord ta clé TMDB dans les réglages. Ensuite, sur la fiche : **⋯**, puis **Corriger la fiche**.

**Un nouveau film n'apparaît pas ?**
Appuie sur **F5**. Les dossiers sont aussi relus à chaque lancement.

**Mes vidéos personnelles se mélangent aux films ?**
Dans les réglages, ajoute leur dossier à **Vidéos personnelles** (**Vidéos** dans la version Python). Il disparaît des films et des séries, même s'il était aussi dans leur liste.

**J'ai débranché mon disque, est-ce que je perds tout ?**
Non. Si un dossier est introuvable, HomeReel ne supprime rien.

**Où est ma bibliothèque ?**
Dans le dossier de `HomeReel.exe`. L'emplacement exact est indiqué en bas des réglages.

**Comment mettre à jour ?**
Ferme HomeReel, puis remplace `HomeReel.exe` et `libmpv-2.dll`. Le reste ne bouge pas.

**Comment désinstaller ?**
Supprime le dossier de HomeReel. Tes vidéos ne sont pas dedans, sauf si tu les y as mises.

## Compiler

Depuis Windows, Linux ou macOS, sans Visual Studio :

```sh
pip install -r native/requirements.txt
python native/build.py paquet
```

`HomeReel.zip` arrive dans `native/dist/`. Les détails sont dans [`native/`](native/README.md).

<details>
<summary><b>Organisation du projet</b></summary>
<br>

| Dossier | Rôle |
|---|---|
| `native/` | Le programme Windows en C++ |
| `homereel/`, `static/` | La version Python : serveur et interface |
| `docs/` | Images et guide de la version Python |
| `licences/` | Licences des composants utilisés |
| `tests/`, `native/tests/` | Tests automatiques des deux versions |

</details>

## Participer

Un bug, une idée ? [Ouvre une *issue*](https://github.com/6c75636173/HomeReel/issues/new/choose). Pour un bug, joins `homereel-natif.log`, à côté de `HomeReel.exe`. Relis-le avant : il peut contenir des noms de fichiers.

## Crédits

- [mpv](https://mpv.io) et [FFmpeg](https://ffmpeg.org), licence LGPL, pour la lecture ; construction Windows de [zhongfly](https://github.com/zhongfly/mpv-winbuild)
- [SQLite](https://sqlite.org), [JSON for Modern C++](https://github.com/nlohmann/json) et [stb_image](https://github.com/nothings/stb)
- [hls.js](https://github.com/video-dev/hls.js), licence Apache 2.0, pour la version Python
- [TMDB](https://www.themoviedb.org) pour les fiches et les images. Ce produit utilise l'API TMDB mais n'est ni approuvé ni certifié par TMDB.

Projet réalisé avec l'aide d'une IA (Claude, d'Anthropic). Distribué sous licence [MIT](LICENSE) ; les composants gardent [leurs propres licences](licences/LISEZ-MOI.md).
