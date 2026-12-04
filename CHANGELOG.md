# Changelog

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
