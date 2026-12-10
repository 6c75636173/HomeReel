/* Applique le thème choisi avant l'affichage de la page (évite un flash de couleur). */
(function () {
  try {
    var t = localStorage.getItem('hr-theme');
    if (t) document.documentElement.dataset.theme = t;
  } catch (e) { /* stockage indisponible : thème par défaut */ }
})();
