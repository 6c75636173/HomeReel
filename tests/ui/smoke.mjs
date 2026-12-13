// Test de l'interface : lance HomeReel, ouvre la page dans jsdom et vérifie les parcours principaux.
import { spawn } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
import assert from 'node:assert/strict';
import { JSDOM, VirtualConsole } from 'jsdom';

const here = path.dirname(fileURLToPath(import.meta.url));
const server = spawn(process.env.PYTHON || 'python3', [path.join(here, 'serve.py')], { stdio: ['ignore', 'pipe', 'inherit'] });
const stop = () => server.kill();
process.on('exit', stop);

const base = await new Promise((resolve, reject) => {
  let buf = '';
  server.stdout.on('data', d => { buf += d; const m = buf.match(/READY (\S+)/); if (m) resolve(m[1]); });
  server.on('exit', () => reject(new Error('le serveur s’est arrêté')));
  setTimeout(() => reject(new Error('le serveur ne démarre pas')), 20000);
});

const errors = [];
const vc = new VirtualConsole();
vc.on('jsdomError', e => { if (!/Could not parse CSS|Not implemented/.test(e.message)) errors.push(e.stack || e.message); });
let cookie = '';
const html = await (await fetch(base + '/')).text();
const dom = new JSDOM(html, {
  url: base + '/', runScripts: 'dangerously', resources: 'usable', pretendToBeVisual: true, virtualConsole: vc,
  beforeParse(w) {
    w.fetch = async (u, o = {}) => {
      const r = await fetch(new URL(u, base), { ...o, headers: { ...(o.headers || {}), cookie } });
      const sc = r.headers.getSetCookie?.() || [];
      if (sc.length) cookie = sc.map(c => c.split(';')[0]).join('; ');
      return r;
    };
    const P = w.HTMLMediaElement.prototype;
    P.play = () => Promise.resolve(); P.pause = () => {}; P.load = () => {};
  },
});
const w = dom.window, d = w.document, $ = s => d.querySelector(s), $$ = s => [...d.querySelectorAll(s)];
const waitFor = async (fn, what, ms = 8000) => {
  const t0 = Date.now();
  while (Date.now() - t0 < ms) { try { const v = fn(); if (v) return v; } catch (e) { /* pas encore */ } await new Promise(r => setTimeout(r, 40)); }
  throw new Error('délai dépassé : ' + what);
};
const type = (el, value) => { el.value = value; el.dispatchEvent(new w.Event('input', { bubbles: true })); };
const sleep = ms => new Promise(r => setTimeout(r, ms));
const typeQ = async v => { type($('#q'), v); await sleep(260); };   // la recherche attend la fin de la frappe
const click = el => el.dispatchEvent(new w.MouseEvent('click', { bubbles: true }));
const cards = () => $$('#grid .card').map(c => c.getAttribute('title'));
let step = 0;
const ok = name => console.log(`  ✓ ${++step}. ${name}`);

try {
  // Connexion : création du premier profil
  await waitFor(() => !$('#login').hidden && $('#login h2'), 'écran des profils');
  assert.match($('#login').textContent, /Qui regarde/);
  click($('#login .prof'));                                  // « Ajouter un profil »
  type($('#login input[type=text]'), 'Testeur');
  click($('#login .btn.primary'));
  await waitFor(() => !$('#app').hidden && $$('#grid .card').length, 'grille de films');
  assert.equal($('#avatar-btn').textContent, 'T');
  ok('création du profil et affichage de la bibliothèque');

  assert.equal(cards().length, 5);
  assert.equal(d.documentElement.dataset.theme, 'cinema');
  ok('5 films affichés, thème par défaut « cinéma »');

  // Recherche
  await typeQ('gladiator');
  assert.deepEqual(cards(), ['Gladiator']);
  await typeQ('star wars');
  assert.equal(cards().length, 3);
  assert.match($('#bulk').textContent, /3 résultats/);
  assert.match($('#chips').textContent, /Star Wars Collection · 2/);
  ok('recherche : « star wars » trouve toute la saga (y compris Rogue One)');

  // Badges : création depuis une recherche, filtre, retrait
  const bulkInput = $('#bulk input');
  bulkInput.value = 'Univers SW';
  click($('#bulk .btn'));
  await waitFor(() => /Univers SW · 3/.test($('#chips').textContent), 'badge créé');
  await typeQ('');
  const chip = $$('#chips .chip').find(c => /Univers SW/.test(c.textContent));
  click(chip);
  assert.equal(cards().length, 3);
  click($$('#chips .chip').find(c => /Univers SW/.test(c.textContent)));
  assert.equal(cards().length, 5);
  ok('badge créé en un clic depuis la recherche, puis utilisé comme filtre');

  // Images personnelles : une affiche ajoutée à un film qui n'en a pas
  const png = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==', 'base64');
  const inc = (await (await w.fetch('/api/library')).json()).movies.find(m => m.title === 'Inception');
  const fd = new FormData();
  fd.append('kind', 'poster'); fd.append('key', inc.key); fd.append('file', new Blob([png], { type: 'image/png' }), 'a.png');
  assert.equal((await fetch(base + '/api/art', { method: 'POST', body: fd, headers: { cookie } })).status, 200);
  await w.load();
  assert.match($$('#grid .card').find(c => c.title === 'Inception').querySelector('img').getAttribute('src'), /^\/custom\//);
  click($$('#grid .card').find(c => c.title === 'Inception'));
  await waitFor(() => !$('#ov').hidden && $('#panel .arttools'), 'outils d’images');
  assert.match($('#panel .arttools').textContent, /Changer l’affiche/);
  assert.match($('#panel .arttools').textContent, /Rétablir les images d’origine/);
  click($('#close'));
  ok('affiche personnelle : ajoutée, affichée dans la grille, outils de la fiche');

  // Thèmes, menus
  click($('#avatar-btn'));
  assert.equal($('#menu').hidden, false);
  assert.equal($$('.theme-opt').length, 3);
  click($('.theme-opt[data-theme="salle"]'));
  assert.equal(d.documentElement.dataset.theme, 'salle');
  assert.equal(w.localStorage.getItem('hr-theme'), 'salle');
  click($('.theme-opt[data-theme="verre"]'));
  assert.equal(d.documentElement.dataset.theme, 'verre');
  click($('.theme-opt[data-theme="cinema"]'));
  click($('.logo'));                                         // clic ailleurs : le menu se ferme
  assert.equal($('#menu').hidden, true);
  click($('#filters-btn'));
  assert.equal($('#filters').hidden, false);
  type($('#genre'), 'Drame');
  assert.deepEqual(cards(), ['Gladiator']);
  assert.equal($('#filters-dot').hidden, false);
  type($('#genre'), '');
  click($('.logo'));
  ok('menu du profil, trois thèmes, filtres');

  // Fiche d'un film
  click($$('#grid .card').find(c => c.title === 'Gladiator'));
  await waitFor(() => !$('#ov').hidden && $('#panel .f-title'), 'fiche');
  assert.equal($('#panel .f-title').textContent, 'Gladiator');
  assert.match($('#panel').textContent, /Un général trahi/);
  assert.ok($('#panel .btn.primary'), 'bouton Lecture');
  assert.match($('#panel .f-meta').textContent, /2 h 15/);
  assert.match($('#panel').textContent, /De Grace Hopper/);
  assert.equal($$('#panel .minis .mini').length, 1);
  click($('#close'));
  assert.equal($('#ov').hidden, true);
  ok('fiche d’un film (titre, résumé, durée, réalisateur, titres proches) et fermeture');

  // Cliquer sur un acteur : tous ses titres de la bibliothèque
  click($$('#grid .card').find(c => c.title === 'Gladiator'));
  await waitFor(() => !$('#ov').hidden && $$('#panel .people .chip').length, 'acteurs');
  click($$('#panel .people .chip').find(c => c.textContent === 'Ada Lovelace'));
  assert.equal($('#ov').hidden, true);
  await waitFor(() => cards().length === 2, 'recherche par acteur');
  assert.equal($('#q').value, 'Ada Lovelace');
  assert.deepEqual(cards().sort(), ['Gladiator', 'Inception']);
  await typeQ('');
  ok('un clic sur un acteur affiche tous ses films de la bibliothèque');

  // Bandeau « Reprendre »
  const lib = await (await w.fetch('/api/library')).json();
  const gid = lib.movies.find(m => m.title === 'Gladiator').item_id;
  await w.fetch(`/api/progress/${gid}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ pos: 100, dur: 1000 }) });
  await w.load();
  assert.equal($('#hero').hidden, false);
  assert.match($('#hero').textContent, /Gladiator/);
  assert.match($('#hero').textContent, /Reprendre à 1:40/);
  await typeQ('a');
  assert.equal($('#hero').hidden, true);
  await typeQ('');
  ok('bandeau « Reprendre » (visible en navigation, masqué pendant une recherche)');

  // Série : saisons, épisodes, lecteur
  click($('#t-shows'));
  assert.deepEqual(cards(), ['South Park']);
  click($('#grid .card'));
  await waitFor(() => $$('#panel .ep').length === 2, 'liste des épisodes');
  assert.equal($$('#panel .pill').length, 1);
  assert.ok($$('#panel .ep .ep-img').length >= 2, 'bouton image des épisodes');
  click($$('#panel .ep')[0]);
  await waitFor(() => $('#panel .pl video'), 'lecteur');
  assert.ok($('#panel').classList.contains('playing'));
  assert.match($('#panel .pl video').getAttribute('src'), /^\/(stream|transcode)\//);
  const video = $('#panel .pl video');
  Object.defineProperty(video, 'currentTime', { value: 42, writable: true, configurable: true });
  d.dispatchEvent(new w.KeyboardEvent('keydown', { key: ' ', bubbles: true }));
  d.dispatchEvent(new w.KeyboardEvent('keydown', { key: 'ArrowRight', bubbles: true }));
  assert.equal($('#panel .hud').hidden, false);
  assert.match($('#panel .hud').textContent, /▶▶ 0:52/);
  ok('série : épisodes, ouverture du lecteur, flèches avec indication du temps visé');

  click($('#panel button[title="Langue, son, sous-titres"]'));
  assert.equal($('#panel .settings').hidden, false);
  d.dispatchEvent(new w.KeyboardEvent('keydown', { key: ']', bubbles: true }));
  assert.match($('#panel .hud').textContent, /Vitesse 1\.25×/);
  assert.equal($('#panel .settings select[title="Vitesse"]').value, '1.25');
  click($$('#panel .settings .btn').find(b => b.textContent === 'Fin ici'));
  let intro = null;
  for (let k = 0; k < 40 && !intro; k++) { intro = (await (await w.fetch('/api/library')).json()).shows[0].intro; await sleep(100); }
  assert.deepEqual(intro, { start: 0, end: 42 });
  ok('réglages du lecteur : vitesse (touche ]) et enregistrement de l’intro de la série');
  click($('#close'));
  click($('#t-movies'));

  // Bibliothèque Vidéos : catégories en tuiles, clips, création de catégorie
  click($('#t-videos'));
  const tiles = () => $$('#grid .ctile').map(t => t.title);
  assert.deepEqual(tiles(), ['Toutes les vidéos', 'Garry’s Mod'.replace('’', "'"), 'Minecraft', 'Sans catégorie']);
  click($$('#grid .ctile').find(t => t.title === 'Minecraft'));
  assert.equal($$('#grid .vcard').length, 2);
  assert.match($('#vbar').textContent, /Minecraft/);
  click($('#grid .vcard'));
  await waitFor(() => !$('#ov').hidden && $('#panel select[title="Catégorie"]'), 'fiche vidéo');
  assert.ok($('#panel').classList.contains('single'));
  click($$('#panel .btn.primary').find(b => /Lecture/.test(b.textContent)));
  await waitFor(() => $('#panel .pl video'), 'lecteur de vidéo');
  click($('#close'));
  click($$('#vbar .btn').find(b => /Catégories/.test(b.textContent)));
  click($$('#vbar .btn').find(b => /Nouvelle catégorie/.test(b.textContent)));
  assert.equal($('#dlg').hidden, false);
  $('#dlg-in').value = 'Humour';
  $('#dlg-form').dispatchEvent(new w.Event('submit', { cancelable: true }));
  await waitFor(() => tiles().includes('Humour'), 'nouvelle catégorie');
  click($$('#grid .ctile').find(t => t.title === 'Sans catégorie'));
  click($('#grid .vcard'));
  await waitFor(() => $('#panel select[title="Catégorie"]'), 'fiche de la vidéo sans catégorie');
  const sel = $('#panel select[title="Catégorie"]');
  sel.value = 'Humour'; sel.dispatchEvent(new w.Event('change'));
  let cat = '';
  for (let k = 0; k < 40 && cat !== 'Humour'; k++) { cat = (await (await w.fetch('/api/library')).json()).videos.find(v => v.title === 'Divers').category; await sleep(100); }
  assert.equal(cat, 'Humour');
  click($('#close'));
  await typeQ('redstone');
  assert.equal($$('#grid .vcard').length, 1);
  await typeQ('');
  click($('#t-movies'));
  ok('onglet Vidéos : catégories en tuiles, clip lu, nouvelle catégorie, vidéo rangée, recherche');

  // Diagnostic
  click($('#avatar-btn'));
  click($('#diag'));
  await waitFor(() => /Diagnostic/.test($('#panel').textContent) && /Non reconnus/.test($('#panel').textContent), 'diagnostic');
  click($('#close'));
  ok('page Diagnostic');

  // Déconnexion
  click($('#avatar-btn'));
  click($('#logout'));
  await waitFor(() => !$('#login').hidden && /Testeur/.test($('#login').textContent), 'retour aux profils');
  ok('changement de profil');

  assert.deepEqual(errors, [], 'erreurs JavaScript dans la page :\n' + errors.join('\n'));
  ok('aucune erreur JavaScript');
  console.log('\nInterface : tout est bon.');
  process.exitCode = 0;
} catch (e) {
  console.error('\n✗ échec :', e.message);
  if (errors.length) console.error('Erreurs JS :\n' + errors.join('\n'));
  process.exitCode = 1;
} finally {
  stop();
  w.close();
}
