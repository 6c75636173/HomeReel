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
const sagas = () => $('#sagas').hidden ? [] : $$('#sagas .ctile').map(t => t.title);
let step = 0;
const ok = name => console.log(`  ✓ ${++step}. ${name}`);

try {
  // Connexion : création du premier profil
  await waitFor(() => !$('#login').hidden && $('#login h2'), 'écran des profils');
  assert.match($('#login').textContent, /Qui regarde/);
  click($('#login .prof'));                                  // « Ajouter un profil »
  type($('#login input[type=text]'), 'Testeur');
  $('#login form').dispatchEvent(new w.Event('submit', { cancelable: true, bubbles: true }));
  await waitFor(() => !$('#app').hidden && $$('#grid .card').length, 'grille de films');
  assert.equal($('#avatar-btn').textContent, 'T');
  ok('création du profil et affichage de la bibliothèque');

  assert.equal(cards().length, 5);
  assert.equal(d.documentElement.dataset.theme, 'cinema');
  assert.deepEqual(sagas(), ['Star Wars Collection']);
  assert.ok(cards().filter(t => /star wars/i.test(t)).length >= 2, 'les films d’une saga restent visibles un par un');
  assert.ok($('#grid').compareDocumentPosition($('#sagas')) & w.Node.DOCUMENT_POSITION_FOLLOWING, 'les sagas viennent après les films');
  assert.equal($$('.rail').length, 0);
  ok('tous les films dans une seule grille, les sagas en dessous, thème par défaut « cinéma »');

  // Recherche
  await typeQ('gladiator');
  assert.deepEqual(cards(), ['Gladiator']);
  await typeQ('star wars');
  assert.equal(cards().length, 3);
  assert.match($('#bulk').textContent, /3 résultats/);
  assert.deepEqual(sagas(), ['Star Wars Collection']);
  ok('recherche : « star wars » trouve toute la saga (y compris Rogue One)');

  // Badges : création depuis une recherche, filtre, retrait
  const bulkInput = $('#bulk input');
  bulkInput.value = 'Univers SW';
  click($('#bulk .btn'));
  await waitFor(() => /3 titres dans « Univers SW »/.test($('#toast').textContent), 'badge créé');
  await typeQ('');
  await waitFor(() => sagas().join() === 'Star Wars Collection,Univers SW', 'le badge rejoint les sagas');
  click($$('#sagas .ctile').find(t => t.title === 'Univers SW'));
  assert.equal(cards().length, 3);
  assert.match($('#vbar').textContent, /Tous les films.*Univers SW.*3/);
  assert.deepEqual(sagas(), []);
  click($('#vbar .btn'));
  assert.equal(cards().length, 5);
  assert.equal($('#vbar').hidden, true);
  click($$('#sagas .ctile')[0]);
  d.body.dispatchEvent(new w.KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
  assert.equal(cards().length, 5);
  ok('badge créé en un clic depuis la recherche, ouvert comme une saga, puis retour à tous les films');

  // Images personnelles : une affiche ajoutée à un film qui n'en a pas
  const png = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==', 'base64');
  const inc = (await (await w.fetch('/api/library')).json()).movies.find(m => m.title === 'Inception');
  const fd = new FormData();
  fd.append('kind', 'poster'); fd.append('key', inc.key); fd.append('file', new Blob([png], { type: 'image/png' }), 'a.png');
  assert.equal((await fetch(base + '/api/art', { method: 'POST', body: fd, headers: { cookie } })).status, 200);
  await w.load();
  assert.match($$('#grid .card').find(c => c.title === 'Inception').querySelector('img').getAttribute('src'), /^\/custom\//);
  click($$('#grid .card').find(c => c.title === 'Inception'));
  await waitFor(() => /Changer l’affiche/.test($('#panel .more-pop')?.textContent), 'outils d’images');
  assert.match($('#panel .more-pop').textContent, /Rétablir les images d’origine/);
  assert.match(w.location.hash, /movie/);
  click($('#close'));
  ok('affiche personnelle : ajoutée, affichée dans la grille, outils de la fiche');

  // Thèmes, menus
  click($('#avatar-btn'));
  assert.equal($('#menu').hidden, false);
  assert.equal($$('.theme-opt').length, 4);
  click($('.theme-opt[data-t="salle"]'));
  assert.equal(d.documentElement.dataset.theme, 'salle');
  assert.equal(w.localStorage.getItem('hr-theme'), 'salle');
  click($('.theme-opt[data-t="verre"]'));
  assert.equal(d.documentElement.dataset.theme, 'verre');
  click($('.theme-opt[data-t="cinema"]'));
  click($('.logo'));                                         // clic ailleurs : le menu se ferme
  assert.equal($('#menu').hidden, true);
  click($('#filters-btn'));
  assert.equal($('#filters').hidden, false);
  type($('#genre'), 'Drame');
  assert.deepEqual(cards(), ['Gladiator']);
  assert.equal($('#filters-dot').hidden, false);
  type($('#genre'), '');
  click($('.logo'));
  ok('menu du profil, quatre thèmes, filtres');

  // Fiche d'un film
  click($$('#grid .card').find(c => c.title === 'Gladiator'));
  await waitFor(() => /Un général trahi/.test($('#panel').textContent), 'fiche');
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
  assert.match($('#panel .btn.primary').textContent, /Commencer · S1 É1/);
  click($$('#panel .ep-play')[0]);
  await waitFor(() => $('#player video'), 'lecteur');
  assert.equal($('#player').hidden, false);
  assert.match($('#player video').getAttribute('src'), /^\/stream\//);
  const video = $('#player video');
  Object.defineProperty(video, 'currentTime', { value: 42, writable: true, configurable: true });
  const key = k => d.body.dispatchEvent(new w.KeyboardEvent('keydown', { key: k, bubbles: true }));
  key('ArrowRight'); await sleep(130); key('ArrowRight');
  assert.equal($('#player .hud').hidden, false);
  assert.match($('#player .hud').textContent, /\+ 1:02/);
  await waitFor(() => video.currentTime === 62, 'un seul saut de 20 secondes');
  ok('série : épisodes, ouverture du lecteur, flèches cumulées avec le temps visé');

  click($('#player button[title="Langue, son, sous-titres"]'));
  assert.equal($('#player .settings').hidden, false);
  key(']');
  assert.match($('#player .hud').textContent, /Vitesse 1\.25×/);
  assert.equal($('#player .settings select[title="Vitesse"]').value, '1.25');
  video.currentTime = 42; video.dispatchEvent(new w.Event('timeupdate'));
  click($$('#player .settings .btn').find(b => b.textContent === 'Fin ici'));
  let intro = null;
  for (let k = 0; k < 40 && !intro; k++) { intro = (await (await w.fetch('/api/library')).json()).shows[0].intro; await sleep(100); }
  assert.deepEqual(intro, { start: 0, end: 42 });
  ok('réglages du lecteur : vitesse (touche ]) et enregistrement de l’intro de la série');

  key('Escape');                                             // Échap : on revient à la fiche, puis à la liste
  assert.equal($('#player').hidden, true);
  assert.equal($('#ov').hidden, false);
  await waitFor(() => w.history.state.d === 1, 'retour à la fiche');
  w.history.back();
  await waitFor(() => $('#ov').hidden, 'bouton Retour du navigateur');
  ok('Échap ferme le lecteur, le bouton Retour ferme la fiche');
  const showLib = (await (await w.fetch('/api/library')).json()).shows[0], [e1, e2] = showLib.seasons[1];
  await w.fetch('/api/seen/' + e1.item_id, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{"seen":1}' });
  await w.load();
  assert.match($('#hero').textContent, /À suivre.*South Park.*Épisode 2/);
  assert.equal($('#grid .left-n').textContent, '1');
  ok('épisode suivant proposé à l’accueil, nombre d’épisodes restants sur l’affiche');
  click($('#t-movies'));

  // Bibliothèque Vidéos : catégories en tuiles, clips, création de catégorie
  click($('#t-videos'));
  const tiles = () => $$('#grid .ctile').map(t => t.title);
  assert.deepEqual(tiles(), ['Toutes les vidéos', 'Garry’s Mod'.replace('’', "'"), 'Minecraft', 'Sans catégorie']);
  click($$('#grid .ctile').find(t => t.title === 'Minecraft'));
  assert.equal($$('#grid .vcard').length, 2);
  assert.match($('#vbar').textContent, /Minecraft/);
  click($('#grid .vcard'));
  await waitFor(() => $('#panel select[title="Catégorie"]') && !$('#panel .btn.primary').disabled, 'fiche vidéo');
  assert.ok($('#panel').classList.contains('single'));
  click($('#panel .btn.primary'));
  await waitFor(() => $('#player video'), 'lecteur de vidéo');
  w.goBack();
  click($('#close'));
  click($$('#vbar .btn').find(b => /Catégories/.test(b.textContent)));
  click($$('#vbar .btn').find(b => /Nouvelle catégorie/.test(b.textContent)));
  assert.equal($('#dlg').hidden, false);
  $('#dlg-in').value = 'Humour';
  $('#dlg-form').dispatchEvent(new w.Event('submit', { cancelable: true }));
  await waitFor(() => tiles().includes('Humour'), 'nouvelle catégorie');
  click($$('#grid .ctile').find(t => t.title === 'Sans catégorie'));
  click($('#grid .vcard'));
  await waitFor(() => $('#panel select[title="Catégorie"]') && !$('#panel .btn.primary').disabled, 'fiche de la vidéo sans catégorie');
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

  // Réglages et profils
  click($('#settings'));
  await waitFor(() => $$('#panel .folder').length === 2, 'réglages');
  assert.match($('#panel').textContent, /Clé gratuite sur themoviedb/);
  click($('#close'));
  click($('#people'));
  await waitFor(() => $('#panel select[aria-label="Rôle de Testeur"]')?.value === 'admin', 'profils');
  click($('#close'));
  ok('réglages et rôles des profils');

  // Dossier « videos » rangé par erreur dans les films : la question, puis chaque chose à sa place
  const conf = await (await w.fetch('/api/settings')).json(), save = body => w.fetch('/api/settings', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  await save({ folders: [...conf.folders, ...conf.video_folders], video_folders: [] });
  await w.poll();
  await waitFor(() => cards().includes('Redstone'), 'les vidéos se mélangent aux films', 20000);
  w.eval('askedClips = false');
  w.askClips();
  await waitFor(() => !$('#dlg').hidden && /Réserver « .*videos » à l’onglet Vidéos/.test($('#dlg-t').textContent), 'question sur le dossier de vidéos');
  $('#dlg-form').dispatchEvent(new w.Event('submit', { cancelable: true }));
  await waitFor(() => cards().length === 5 && !cards().includes('Redstone'), 'les films seulement', 20000);
  click($('#t-videos'));
  await waitFor(() => /4 vidéos/.test($('#grid .ctile').textContent), 'les vidéos dans leur onglet');
  click($('#t-movies'));
  ok('dossier de vidéos pris pour des films : question, puis vidéos seulement dans leur onglet');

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
