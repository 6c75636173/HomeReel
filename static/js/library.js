/* Bibliothèque : état, accueil en rangées, grille, filtres. */
'use strict';

let lib = { movies: [], shows: [], cont: [], videos: [], cats: [] }, ready = false, tab = 'movies', idx = {}, ME = { local: false, lang: 'fre', role: 'user' }, badge = '', vcat = null;

const hay = it => it._h || (it._h = norm([it.title, it.orig, it.collection, ...(it.badges || []), it.actors, it.director, it.category, it.files, ...(it.versions || []).map(v => v.label)].join(' ')));
const match = (it, q) => norm(q).split(' ').every(w => !w || hay(it).includes(w));
const SORTS = {
  az: (a, b) => a.title.localeCompare(b.title),
  year: (a, b) => (b.year || 0) - (a.year || 0),
  new: (a, b) => b.added - a.added,
  note: (a, b) => (b.vote || 0) - (a.vote || 0),
};
const everything = () => [...lib.movies, ...lib.shows];
const byKey = key => everything().find(e => e.key === key) || (lib.videos || []).find(v => v.key === key);
const watched = it => it.total ? it.left === 0 : !!it.seen;
const groupsOf = it => new Set([...(it.badges || []), it.collection].filter(Boolean));

/* Index des fichiers d'un titre : idx[id] → version, avec son épisode et sa saison. */
function reindex(it) {
  if (it.kind === 'video') { it.versions = [it]; idx[it.item_id] = it; return it; }
  if (!it.seasons) { it.versions[0] = Object.assign(it, { ...it.versions[0], seen: it.seen }); for (const v of it.versions) idx[v.item_id] = v; return it; }
  for (const [n, l] of Object.entries(it.seasons)) for (const e of l) {
    e.versions[0] = e;
    for (const v of e.versions) { v.season = n; v.entry = e; idx[v.item_id] = v; }
  }
  return it;
}

/* ===== Menus déroulants ===== */
const POPS = ['#filters', '#menu'];
const closePops = () => { POPS.forEach(s => { $(s).hidden = true; }); $$('.more-pop').forEach(p => { p.hidden = true; }); };
function togglePop(sel) { const was = $(sel).hidden; closePops(); $(sel).hidden = !was; }

/* ===== Affichage ===== */
const filtersActive = () => !!$('#genre').value || $('#lf').checked || $('#uf').checked;
const pct = x => x.dur ? Math.min(100, Math.round(x.pos / x.dur * 100)) : 0;
const epLabel = x => x.season === undefined ? '' : `Saison ${x.season} · Épisode ${x.episode}${x.name ? ' — ' + x.name : ''}`;
const bar = p => h('div', { class: 'bar' }, h('i', { style: `width:${p}%` }));

function render() {
  if (!ready || parked !== null) return;
  $('#q').placeholder = tab === 'videos' ? 'Rechercher une vidéo…' : 'Rechercher un titre, un acteur, une saga…';
  if (tab === 'videos') { renderVideos(); return; }
  $('#vbar').hidden = true; $('#grid').className = 'grid';
  const q = $('#q').value.trim(), all = lib[tab];
  const gs = $('#genre'), cur = gs.value;
  const genres = [...new Set(all.flatMap(i => (i.genres || '').split(', ').filter(Boolean)))].sort();
  gs.replaceChildren(h('option', { value: '' }, 'Tous les genres'), ...genres.map(x => h('option', { value: x }, x)));
  gs.value = genres.includes(cur) ? cur : '';
  $('#filters-dot').hidden = !filtersActive();
  const list = all.filter(i => match(i, q)
    && (!badge || groupsOf(i).has(badge))
    && (!gs.value || (i.genres || '').split(', ').includes(gs.value))
    && (!$('#uf').checked || !watched(i))
    && (!$('#lf').checked || (i.langs || []).includes(ME.lang))).sort(SORTS[$('#sort').value]);
  const browsing = !q && !filtersActive() && !badge;
  renderHero(browsing);
  renderRails(browsing, all);
  renderChips(all);
  renderBulk(q, list);
  const title = $('#all-t');
  title.hidden = !list.length;
  title.replaceChildren(q ? 'Résultats' : badge || (tab === 'movies' ? 'Tous les films' : 'Toutes les séries'), h('small', {}, String(list.length)));
  fillGrid(list);
}

/* Les affiches sont ajoutées par paquets au fil du défilement : une grande bibliothèque reste fluide. */
const PAGE = 96;
let gridObserver = null, growGrid = () => {};
function emptyMessage() {
  if (everything().length) return h('p', { class: 'empty' }, 'Aucun résultat.');
  if (ME.role === 'child') return h('p', { class: 'empty' }, 'Aucun titre pour ton âge pour l’instant. Un adulte peut fixer l’âge conseillé d’un titre depuis sa fiche, menu « ⋯ ».');
  return h('div', { class: 'empty welcome' }, h('h2', {}, 'Ta bibliothèque est vide'), h('p', {}, 'Indique où sont tes films et tes séries : HomeReel s’occupe du reste.'),
    isAdmin() && ME.local ? h('button', { class: 'btn primary', onclick: openSettings }, 'Choisir mes dossiers') : h('p', { class: 'small' }, 'Les dossiers se choisissent depuis le PC qui héberge HomeReel, avec un profil administrateur.'));
}
function fillGrid(list) {
  const g = $('#grid');
  g.replaceChildren();
  if (gridObserver) { gridObserver.disconnect(); gridObserver = null; }
  if (!list.length) { g.append(emptyMessage()); return; }
  let n = 0;
  const sentinel = h('div', { class: 'sentinel' });
  g.append(sentinel);
  const more = () => {
    for (const end = Math.min(n + PAGE, list.length); n < end; n++) g.insertBefore(gridCard(list[n]), sentinel);
    if (n >= list.length) { sentinel.remove(); if (gridObserver) gridObserver.disconnect(); }
    else if (gridObserver) { gridObserver.unobserve(sentinel); gridObserver.observe(sentinel); }   // relance la surveillance
  };
  if (typeof IntersectionObserver === 'undefined') { while (n < list.length) more(); return; }
  gridObserver = new IntersectionObserver(es => { if (es.some(e => e.isIntersecting)) more(); }, { rootMargin: '900px' });
  gridObserver.observe(sentinel);
  growGrid = more;
  more();
}
function searchFor(name) {
  closeP(); badge = ''; $('#q').value = name; $('.top').classList.add('searching'); render();
  try { window.scrollTo(0, 0); } catch (e) { /* pas de défilement possible */ }
}

function gridCard(it) {
  const b = h('button', { class: 'card', title: it.title }, art(it, 1));
  if (it.poster) b.append(h('span', { class: 't' }, it.title, it.year ? h('small', {}, String(it.year)) : null));
  if (watched(it)) b.append(h('span', { class: 'ok', title: 'Vu' }, icon('check')));
  else if (it.total && it.left < it.total) b.append(h('span', { class: 'left-n', title: plural(it.left, 'épisode') + ' à voir' }, String(it.left)));
  if (it.langs && it.langs.includes(ME.lang)) b.append(h('span', { class: 'vf' }, ME.lang === 'fre' ? 'VF' : ME.lang.toUpperCase()));
  const p = it.total ? (it.left && it.left < it.total ? Math.round((it.total - it.left) / it.total * 100) : 0) : it.pct;
  if (p) b.append(bar(p));
  b.onclick = () => openCard(it);
  b.oncontextmenu = ev => titleMenu(ev, it);
  return b;
}
function titleMenu(ev, it) {
  const cont = lib.cont.find(x => x.key === it.key), seen = watched(it);
  contextMenu(ev, [[cont && !cont.next ? `Reprendre à ${fmt(cont.pos)}` : cont ? 'Épisode suivant' : 'Lire', () => openCard(it, cont ? cont.item_id : it.item_id || 'first')],
    ['Voir la fiche', () => openCard(it)],
    it.versions ? [seen ? 'Marquer non vu' : 'Marquer vu', async () => { if (await send('/api/seen-many', { ids: it.versions.map(v => v.item_id), seen: seen ? 0 : 1 })) load(); }] : null,
    cont ? ['Retirer de « Reprendre »', () => dropCont(it)] : null]);
}

/* Fenêtre réduite ou film en cours : les affiches quittent la mémoire, et reviennent à la même place. */
let parked = null;
function park() {
  if (parked !== null || !ready) return;
  parked = window.scrollY; $('#app').classList.add('parked');
  if (gridObserver) { gridObserver.disconnect(); gridObserver = null; }
  for (const s of ['#grid', '#rails', '#hero']) $(s).replaceChildren();
  $('#hero').style.backgroundImage = '';
}
function unpark() {
  if (parked === null) return;
  const y = parked;
  parked = null; $('#app').classList.remove('parked');
  render();
  while (gridObserver && document.documentElement.scrollHeight < y + innerHeight && $('.sentinel')) growGrid();
  try { window.scrollTo(0, y); } catch (e) { /* rien */ }
}

function renderChips(all) {
  const names = {};
  for (const i of all) for (const n of groupsOf(i)) (names[n] = names[n] || []).push(i);
  const box = $('#chips');
  box.replaceChildren(...Object.entries(names).filter(([n, l]) => l.length > 1 || n === badge)
    .sort((a, b) => (b[0] === badge) - (a[0] === badge) || b[1].length - a[1].length).slice(0, 40)
    .map(([n, l]) => h('button', { class: 'chip' + (n === badge ? ' on' : ''), 'aria-pressed': String(n === badge), onclick: () => { badge = badge === n ? '' : n; render(); } }, `${n} · ${l.length}`)));
  box.hidden = !box.children.length;
  $('#bnames').replaceChildren(...[...new Set(everything().flatMap(i => i.badges || []))].map(n => h('option', { value: n })));
}

function renderBulk(q, list) {
  const bk = $('#bulk');
  bk.replaceChildren();
  if (q && list.length > 1) {
    bk.append(h('span', {}, `${list.length} résultats`));
    if (isAdmin()) {
      const inp = h('input', { type: 'text', value: q, list: 'bnames', placeholder: 'Nom du badge', 'aria-label': 'Nom du badge' });
      bk.append(inp, h('button', { class: 'btn', onclick: async () => { if (inp.value.trim() && await send('/api/badges', { name: inp.value, keys: list.map(i => i.key) })) await load(); } }, 'Ajouter à ce badge'));
    }
  }
  bk.hidden = !bk.children.length;
}

function renderHero(browsing) {
  const el = $('#hero'), x = lib.cont[0], it = x && byKey(x.key);
  el.replaceChildren();
  if (!browsing || !it) { el.hidden = true; return; }
  el.hidden = false;
  const image = it.backdrop || x.still;
  el.style.backgroundImage = image ? cssUrl(imgUrl(image)) : '';
  el.append(h('div', { class: 'hero-in' },
    h('span', { class: 'eyebrow' }, x.next ? 'À suivre' : 'Reprendre'),
    h('h1', {}, it.title),
    h('p', { class: 'hero-sub' }, epLabel(x) || [it.year, it.genres].filter(Boolean).join(' · ')),
    h('div', { class: 'row' },
      h('button', { class: 'btn primary', onclick: () => openCard(it, x.item_id) }, icon('play'), x.next ? 'Épisode suivant' : `Reprendre à ${fmt(x.pos)}`),
      h('button', { class: 'btn', onclick: () => openCard(it) }, 'Détails'),
      moreMenu([['Retirer de « Reprendre »', () => dropCont(it)]])),
    x.next ? null : bar(pct(x))));
}
async function dropCont(it) { if (await send('/api/drop', { key: it.key })) { toast(`« ${it.title} » reviendra ici à la prochaine lecture.`); load(); } }

/* ===== Accueil en rangées ===== */
const seeded = seed => { let s = seed; return () => (s = (s * 16807) % 2147483647) / 2147483647; };
function shuffle(list, salt) {   // tirage qui change chaque jour, mais pas à chaque affichage
  const rnd = seeded(Math.floor(Date.now() / 864e5) * 31 + salt * 977 + 1), l = [...list];
  for (let i = l.length - 1; i > 0; i--) { const j = Math.floor(rnd() * (i + 1)); [l[i], l[j]] = [l[j], l[i]]; }
  return l;
}
function rail(title, cards, cls = '') {
  const id = 'r-' + norm(title).replace(/ /g, '-');
  return h('section', { class: 'rail-sec', 'aria-labelledby': id }, h('h2', { class: 'sec', id }, title), h('div', { class: 'rail ' + cls }, ...cards));
}
function contCard(x) {
  const it = byKey(x.key);
  if (!it) return null;
  const image = x.still || it.backdrop;
  const b = h('button', { class: 'wide', title: it.title },
    image ? h('img', { src: imgUrl(image, 480), alt: '', loading: 'lazy', decoding: 'async' }) : art(it, 1),
    h('span', { class: 't' }, it.title, h('small', {}, (x.next ? 'À suivre · ' : '') + epLabel(x))), x.next ? null : bar(pct(x)));
  b.onclick = () => openCard(it, x.item_id);
  b.oncontextmenu = ev => titleMenu(ev, it);
  return b;
}
function sagaCard(name, list) {
  const cover = list.find(i => i.backdrop) || list[0];
  const b = h('button', { class: 'wide', title: name },
    cover.backdrop ? h('img', { src: imgUrl(cover.backdrop, 480), alt: '', loading: 'lazy', decoding: 'async' }) : art(cover, 1),
    h('span', { class: 't' }, name, h('small', {}, plural(list.length, 'titre'))));
  b.onclick = () => { badge = name; render(); $('#all-t').scrollIntoView?.({ block: 'start' }); };
  return b;
}
function renderRails(browsing, all) {
  const box = $('#rails'), out = [];
  if (browsing) {
    const cont = lib.cont.slice(1).map(contCard).filter(Boolean);
    if (cont.length) out.push(rail('Aussi en cours', cont));
    if (all.length > 12) {
      out.push(rail('Ajouts récents', [...all].sort(SORTS.new).slice(0, 18).map(gridCard), 'posters'));
      const busy = new Set(lib.cont.map(x => x.key));
      const tonight = all.filter(i => !watched(i) && !busy.has(i.key) && (!i.runtime || i.runtime <= 135 || tab === 'shows') && (!i.vote || i.vote >= 6.3));
      if (tonight.length > 5) out.push(rail(tab === 'movies' ? 'À regarder ce soir' : 'À commencer', shuffle(tonight, 1).slice(0, 12).map(gridCard), 'posters'));
      const sagas = {};
      for (const i of all) for (const n of groupsOf(i)) (sagas[n] = sagas[n] || []).push(i);
      const big = Object.entries(sagas).filter(([, l]) => l.length > 1).sort((a, b) => b[1].length - a[1].length).slice(0, 16);
      if (big.length > 2) out.push(rail('Sagas et badges', big.map(([n, l]) => sagaCard(n, l))));
      const genres = {};
      for (const i of all) for (const g of (i.genres || '').split(', ').filter(Boolean)) (genres[g] = genres[g] || []).push(i);
      Object.entries(genres).filter(([, l]) => l.length > 7).sort((a, b) => b[1].length - a[1].length).slice(0, 4)
        .forEach(([g, l], n) => out.push(rail(g, shuffle(l, n + 2).slice(0, 16).map(gridCard), 'posters')));
    }
  }
  box.replaceChildren(...out);
  box.hidden = !out.length;
}
function skeleton() {
  $('#grid').className = 'grid';
  $('#grid').replaceChildren(...Array.from({ length: 14 }, () => h('div', { class: 'card sk' })));
}
