/* HomeReel — interface. Aucune dépendance : pas de framework, pas de CDN. */
'use strict';

/* ================= Outils ================= */
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const h = (tag, attrs = {}, ...kids) => {
  const e = document.createElement(tag);
  for (const [n, v] of Object.entries(attrs)) {
    if (n.startsWith('on')) e.addEventListener(n.slice(2), v);
    else if (n === 'class') e.className = v;
    else e.setAttribute(n, v);
  }
  e.append(...kids);
  return e;
};
const J = (url, opt) => fetch(url, opt).then(r => { if (r.status === 401) { showLogin(); throw 0; } return r.json(); });
const post = (url, body) => fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body || {}) });
const fmt = s => {
  s = Math.max(0, Math.floor(s || 0));
  const hh = Math.floor(s / 3600), m = Math.floor(s % 3600 / 60), x = s % 60, p = n => String(n).padStart(2, '0');
  return (hh ? hh + ':' + p(m) : m) + ':' + p(x);
};
const norm = s => (s || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim();
const hay = it => it._h || (it._h = norm([it.title, it.orig, it.collection, ...(it.badges || []), it.actors, it.director, it.category, ...(it.versions || []).map(v => v.label)].join(' ')));
const match = (it, q) => norm(q).split(' ').every(w => !w || hay(it).includes(w));
const SORTS = {
  az: (a, b) => a.title.localeCompare(b.title),
  year: (a, b) => (b.year || 0) - (a.year || 0),
  new: (a, b) => b.added - a.added,
  note: (a, b) => (b.vote || 0) - (a.vote || 0),
};
const debounce = (fn, ms) => { let t; return (...args) => { clearTimeout(t); t = setTimeout(() => fn(...args), ms); }; };
const runtimeText = m => !m ? '' : m < 60 ? `${m} min` : `${Math.floor(m / 60)} h ${String(m % 60).padStart(2, '0')}`;
const MOBILE = /Android|iPhone|iPad/i.test(navigator.userAgent);
const imgUrl = (name, small) => (name.startsWith('custom/') ? '/' + name : '/poster/' + name) + (small ? '?w=300' : '');
const art = (it, small) => it.poster
  ? h('img', { src: imgUrl(it.poster, small), alt: it.title, loading: 'lazy', decoding: 'async' })
  : h('div', { class: 'fb' }, it.title);

/* ================= État ================= */
let lib = { movies: [], shows: [], cont: [], videos: [], cats: [] }, tab = 'movies', idx = {}, ME = { local: false, lang: 'fre' }, badge = '', vcat = null;

function reindex() {
  idx = {};
  for (const v of lib.videos || []) { v.versions = [v]; idx[v.item_id] = v; }
  for (const m of lib.movies) { m.versions[0] = m; for (const v of m.versions) idx[v.item_id] = v; }
  for (const s of lib.shows) for (const [n, l] of Object.entries(s.seasons)) for (const e of l) {
    e.versions[0] = e;
    for (const v of e.versions) { v.show = s; v.season = n; v.entry = e; idx[v.item_id] = v; }
  }
}
const everything = () => [...lib.movies, ...lib.shows];

/* ================= Thèmes et menus ================= */
const THEMES = [
  { id: 'cinema', name: 'Nuit de cinéma', sw: ['#0d0d10', '#e5484d', '#e8e6e1'] },
  { id: 'salle', name: 'Salle de projection', sw: ['#1a1016', '#d9a441', '#f1e6d2'] },
  { id: 'verre', name: 'Verre dépoli', sw: ['#14161a', '#7aa2ff', '#eceff4'] },
];
function setTheme(id) {
  const t = THEMES.find(x => x.id === id) || THEMES[0];
  document.documentElement.dataset.theme = t.id;
  try { localStorage.setItem('hr-theme', t.id); } catch (e) { /* stockage indisponible */ }
  $$('.theme-opt').forEach(b => b.classList.toggle('on', b.dataset.theme === t.id));
  const meta = $('meta[name="theme-color"]');
  if (meta) meta.content = t.sw[0];
}
function buildThemes() {
  $('#themes').replaceChildren(...THEMES.map(t => h('button', { class: 'theme-opt', 'data-theme': t.id, onclick: () => setTheme(t.id) },
    h('span', { class: 'sw' }, ...t.sw.map(c => h('i', { style: 'background:' + c }))), t.name)));
  setTheme(document.documentElement.dataset.theme);
}
const POPS = ['#filters', '#menu'];
const closePops = () => POPS.forEach(s => { $(s).hidden = true; });
function togglePop(sel) { const was = $(sel).hidden; closePops(); $(sel).hidden = !was; }

/* Couleur d'accent tirée de l'affiche (thème « verre dépoli ») */
function accentFrom(img) {
  try {
    const c = document.createElement('canvas'), x = c.getContext('2d');
    if (!x) return;
    c.width = 24; c.height = 36;
    x.drawImage(img, 0, 0, 24, 36);
    const d = x.getImageData(0, 0, 24, 36).data;
    let r = 0, g = 0, b = 0, w = 0;
    for (let i = 0; i < d.length; i += 4) {
      const R = d[i], G = d[i + 1], B = d[i + 2], mx = Math.max(R, G, B), mn = Math.min(R, G, B);
      const s = mx ? (mx - mn) / mx : 0, l = (mx + mn) / 510, k = s * s * (1 - Math.abs(l - .55) * 1.4);
      if (k > 0) { r += R * k; g += G * k; b += B * k; w += k; }
    }
    if (w <= 0) return;
    const f = v => Math.round(Math.min(255, v / w * 1.15)), R = f(r), G = f(g), B = f(b), p = $('#panel');
    p.style.setProperty('--accent', `rgb(${R},${G},${B})`);
    p.style.setProperty('--accent-ink', (0.2126 * R + 0.7152 * G + 0.0722 * B) > 150 ? '#10131a' : '#ffffff');
  } catch (e) { /* image illisible : on garde l'accent du thème */ }
}

/* ================= Bibliothèque ================= */
const filtersActive = () => !!$('#genre').value || $('#lf').checked;
const pct = x => Math.min(100, Math.round(x.pos / (x.dur || 1) * 100));
const epLabel = x => {
  const e = idx[x.item_id];
  if (!e || !e.show) return '';
  const n = (e.entry || e).name;
  return `Saison ${e.season} · Épisode ${e.entry ? e.entry.episode : e.episode}${n ? ' — ' + n : ''}`;
};

function render() {
  $('#q').placeholder = tab === 'videos' ? 'Rechercher une vidéo…' : 'Rechercher un titre, une saga…';
  if (tab === 'videos') { renderVideos(); return; }
  $('#vbar').hidden = true; $('#grid').className = 'grid';
  const q = $('#q').value.trim(), all = lib[tab];
  const gs = $('#genre'), cur = gs.value;
  const genres = [...new Set(all.flatMap(i => (i.genres || '').split(', ').filter(Boolean)))].sort();
  gs.replaceChildren(h('option', { value: '' }, 'Tous les genres'), ...genres.map(x => h('option', { value: x }, x)));
  gs.value = genres.includes(cur) ? cur : '';
  $('#filters-dot').hidden = !filtersActive();
  const list = all.filter(i => match(i, q)
    && (!badge || (i.badges || []).includes(badge) || i.collection === badge)
    && (!gs.value || (i.genres || '').includes(gs.value))
    && (!$('#lf').checked || (i.langs || []).includes(ME.lang))).sort(SORTS[$('#sort').value]);
  renderChips(all);
  renderBulk(q, list);
  const browsing = !q && !filtersActive() && !badge;
  renderHero(browsing);
  renderRail(browsing);
  fillGrid(list);
}

/* Les affiches sont ajoutées par paquets au fil du défilement : une grande bibliothèque reste fluide. */
const PAGE = 96;
let gridObserver = null;
function fillGrid(list) {
  const g = $('#grid');
  g.replaceChildren();
  if (gridObserver) { gridObserver.disconnect(); gridObserver = null; }
  if (!list.length) {
    g.append(h('p', { class: 'empty' }, everything().length ? 'Aucun résultat.' : 'Bibliothèque vide : vérifie les dossiers dans config.json puis choisis « Actualiser la bibliothèque » dans le menu du profil.'));
    return;
  }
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
  more();
}
function searchFor(name) {
  closeP(); badge = ''; $('#q').value = name; render();
  try { window.scrollTo(0, 0); } catch (e) { /* pas de défilement possible */ }
}

function gridCard(it) {
  const b = h('button', { class: 'card', title: it.title }, art(it, 1));
  if (it.poster) b.append(h('span', { class: 't' }, it.title));
  if (it.seen) b.append(h('span', { class: 'ok' }, '✓'));
  if (it.langs && it.langs.includes(ME.lang)) b.append(h('span', { class: 'vf' }, ME.lang === 'fre' ? 'VF' : ME.lang.toUpperCase()));
  b.onclick = () => openCard(it);
  return b;
}

function renderChips(all) {
  const names = {};
  for (const i of all) for (const n of new Set([...(i.badges || []), i.collection].filter(Boolean))) (names[n] = names[n] || []).push(i);
  const bar = $('#chips');
  bar.replaceChildren(...Object.entries(names).filter(([n, l]) => l.length > 1 || n === badge)
    .sort((a, b) => b[1].length - a[1].length).slice(0, 40)
    .map(([n, l]) => h('button', { class: 'chip' + (n === badge ? ' on' : ''), onclick: () => { badge = badge === n ? '' : n; render(); } }, `${n} · ${l.length}`)));
  bar.hidden = !bar.children.length;
  $('#bnames').replaceChildren(...[...new Set(everything().flatMap(i => i.badges || []))].map(n => h('option', { value: n })));
}

function renderBulk(q, list) {
  const bk = $('#bulk');
  bk.replaceChildren();
  if (q && list.length > 1) {
    const inp = h('input', { type: 'text', value: q, list: 'bnames', placeholder: 'Nom du badge' });
    bk.append(h('span', {}, `${list.length} résultats · badge :`), inp,
      h('button', { class: 'btn', onclick: async () => { if (!inp.value.trim()) return; await post('/api/badges', { name: inp.value, keys: list.map(i => i.key) }); await load(); } }, 'Ajouter ces films'));
  }
  bk.hidden = !bk.children.length;
}

function renderHero(browsing) {
  const el = $('#hero'), x = lib.cont[0], it = x && everything().find(e => e.key === x.key);
  el.replaceChildren();
  if (!browsing || !it) { el.hidden = true; return; }
  el.hidden = false;
  el.style.backgroundImage = it.backdrop ? `url(${imgUrl(it.backdrop)})` : '';
  el.append(h('div', { class: 'hero-in' },
    h('span', { class: 'eyebrow' }, 'Reprendre'),
    h('h1', {}, it.title),
    h('p', { class: 'hero-sub' }, epLabel(x) || [it.year, it.genres].filter(Boolean).join(' · ')),
    h('div', { class: 'row' },
      h('button', { class: 'btn primary', onclick: () => openCard(it, x.item_id) }, `▶ Reprendre à ${fmt(x.pos)}`),
      h('button', { class: 'btn', onclick: () => openCard(it) }, 'Détails')),
    h('div', { class: 'bar' }, h('i', { style: `width:${pct(x)}%` }))));
}

function renderRail(browsing) {
  const c = $('#cont');
  c.replaceChildren();
  if (browsing) {
    for (const x of lib.cont.slice(1)) {
      const it = everything().find(e => e.key === x.key);
      if (!it) continue;
      const b = h('button', { class: 'wide', title: it.title },
        it.backdrop ? h('img', { src: imgUrl(it.backdrop), alt: '', loading: 'lazy', decoding: 'async' }) : art(it, 1),
        h('span', { class: 't' }, it.title, h('small', {}, epLabel(x))),
        h('div', { class: 'bar' }, h('i', { style: `width:${pct(x)}%` })));
      b.onclick = () => openCard(it, x.item_id);
      c.append(b);
    }
  }
  $('#rail-sec').hidden = !c.children.length;
}

/* ================= Fiche ================= */
function openCard(it, autoId) {
  const isVideo = it.kind === 'video';
  const p = $('#panel'), box = info(it), poster = h('div', { class: 'poster' }, art(it));
  p.className = isVideo ? 'single' : ''; p.style.cssText = '';
  p.style.backgroundImage = it.backdrop ? `linear-gradient(rgba(10,10,14,.66),rgba(10,10,14,.92)),url(${imgUrl(it.backdrop)})` : '';
  p.replaceChildren(...(isVideo ? [box] : [h('div', { class: 'left' }, poster, artTools(it)), box]));
  showOv();
  const img = isVideo ? null : $('img', poster);
  if (img && document.documentElement.dataset.theme === 'verre') {
    const go = () => accentFrom(img);
    img.complete && img.naturalWidth ? go() : img.addEventListener('load', go);
  }
  if (p.animate) p.animate([{ opacity: 0, transform: 'translateY(14px) scale(.985)' }, { opacity: 1, transform: 'none' }], { duration: 220, easing: 'ease-out' });
  if (autoId) box.start(autoId);
}
function showOv() { $('#ov').hidden = false; document.body.classList.add('noscroll'); }
function closeP() {
  document.onkeydown = null;
  $('#ov').hidden = true;
  document.body.classList.remove('noscroll');
  $('#panel').replaceChildren();
  $('#panel').className = '';
}

const canAudio = a => a.web || ((a.codec === 'ac3' || a.codec === 'eac3')
  && !!document.createElement('video').canPlayType(`audio/mp4; codecs="${a.codec === 'ac3' ? 'ac-3' : 'ec-3'}"`));
const save = (id, pos, dur, seen = 0) => {
  if (!dur || !isFinite(dur)) return;
  const e = idx[id];
  e.pos = seen ? 0 : pos;
  if (seen || pos / dur > .92) e.seen = 1;
  post('/api/progress/' + id, { pos, dur, seen });
};

function badgeRow(it) {
  const row = h('div', { class: 'row' }), inp = h('input', { type: 'text', list: 'bnames', placeholder: 'Ajouter un badge…' });
  const add = async () => {
    const n = inp.value.trim();
    if (!n) return;
    await post('/api/badges', { name: n, keys: [it.key] });
    it.badges = [...(it.badges || []), n]; inp.value = ''; draw(); load();
  };
  const draw = () => row.replaceChildren(
    ...(it.badges || []).map(n => h('span', { class: 'chip on' }, n,
      h('button', { class: 'x2', title: 'Retirer ce badge', onclick: async () => { await post('/api/badges/remove', { name: n, key: it.key }); it.badges = it.badges.filter(b => b !== n); draw(); load(); } }, '×'))),
    ...(it.collection && !(it.badges || []).includes(it.collection) ? [h('span', { class: 'chip', title: 'Saga TMDB' }, it.collection)] : []),
    inp, h('button', { class: 'btn ghost', onclick: add }, '+ Badge'));
  draw();
  return row;
}

const lab = (text, el) => { const l = h('label', {}, text, el); l.hidden = !!el.hidden; return l; };

function info(it) {
  const isMovie = !!it.item_id, isVideo = it.kind === 'video';
  const box = h('div', { id: 'info' },
    h('h2', { class: 'f-title' }, it.title),
    h('div', { class: 'f-meta' }, isVideo ? [it.dur ? fmt(it.dur) : '', it.category || 'Sans catégorie'].filter(Boolean).join(' · ') : [it.year, runtimeText(it.runtime), it.genres, it.vote ? '★ ' + it.vote.toFixed(1) : ''].filter(Boolean).join(' · ')),
    it.director ? h('div', { class: 'f-meta' }, (isMovie ? 'De ' : 'Créée par ') + it.director) : '',
    isMovie && it.label ? h('div', { class: 'f-file' }, it.label) : '',
    isVideo ? '' : h('p', { class: 'f-ov' }, it.overview || 'Pas de résumé.'));
  if (isVideo) box.append(videoTools(it));
  const cast = (it.actors || '').split(', ').filter(Boolean).slice(0, 10);
  if (cast.length) box.append(h('div', { class: 'row people' }, h('span', { class: 'small' }, 'Avec'),
    ...cast.map(n => h('button', { class: 'chip', title: 'Tous les titres avec ' + n, onclick: () => searchFor(n) }, n))));
  const player = h('div'), ext = id => ME.local ? h('button', { class: 'btn', onclick: () => post('/api/open/' + id) }, 'Ouvrir dans le lecteur du PC') : extMenu(id);
  let onNext = () => {};

  async function play(id) {
    player.replaceChildren(); document.onkeydown = null;
    const e = idx[id];
    if (e.ext_only) {
      player.append(h('p', { class: 'f-ov' }, 'Image DVD : elle s’ouvre dans le lecteur du PC (VLC conseillé).'), h('div', { class: 'row' }, ext(id)));
      return;
    }
    $('#panel').classList.add('playing');
    const T = await J('/api/tracks/' + id).catch(() => ({ ok: false, ff: true, audio: [], subs: [], dur: 0, default: 0 }));
    const v = h('video', { autoplay: '', playsinline: '' }), note = h('p', { class: 'err' }), pl = h('div', { class: 'pl', tabindex: '0' }),
      pp = h('button', { class: 'cb', title: 'Lecture / pause (espace)' }, '⏸'), tm = h('span', { class: 'tm' }, '0:00 / 0:00'), busy = h('span', { class: 'tm' }, '⏳'),
      seek = h('input', { type: 'range', min: 0, max: Math.max(1, Math.floor(T.dur) || 1), step: 1, value: 0, class: 'sk', title: 'Cliquer pour aller à cet instant' }),
      vol = h('input', { type: 'range', min: 0, max: 1, step: .05, value: 1, class: 'vl', title: 'Volume' }),
      fsb = h('button', { class: 'cb', title: 'Plein écran (f)' }, '⛶');
    const hud = h('div', { class: 'hud', hidden: '' }), cv = h('canvas', { class: 'freeze', hidden: '' }),
      skipBtn = h('button', { class: 'btn primary skip', hidden: '' }, 'Passer l’intro ⏭');
    let rate = 1;
    try { rate = +localStorage.getItem('hr-speed') || 1; } catch (e) { /* stockage indisponible */ }
    const spSel = h('select', { title: 'Vitesse' }, ...[0.5, 0.75, 1, 1.25, 1.5, 2].map(x => h('option', { value: x }, x === 1 ? 'Normale' : x + '×')));
    spSel.value = String(rate);
    const aSel = h('select', { title: 'Langue' }, ...T.audio.map(a => h('option', { value: a.n }, a.label))),
      mSel = h('select', { title: 'Mixage' }, h('option', { value: 'original' }, 'Son d’origine'), h('option', { value: 'stereo' }, 'Stéréo (compatible téléphone)')),
      sSel = h('select', { title: 'Sous-titres' }, h('option', { value: '' }, 'Sans sous-titres'), ...T.subs.map((s, i) => h('option', { value: i }, s.label)));
    aSel.value = T.ff && T.want_audio != null ? T.want_audio : T.default;
    aSel.hidden = mSel.hidden = !T.ok; sSel.hidden = !T.subs.length;
    if (T.want_sub != null) sSel.value = T.want_sub;
    if (T.want_audio != null && !T.ff) note.textContent = `Piste en ${T.lang_name} disponible : installe ffmpeg pour l’utiliser.`;
    else if (T.missing && T.want_sub == null) note.textContent = `Aucune piste en ${T.lang_name} dans ce fichier.`;

    let off = 0, mode = 'direct', force = false, t = 0, drag = false, chk = 0, tgt = null, tmr = 0, lastNudge = 0, wasBurn = null, hudT = 0, mark = null;
    const abs = () => off + (v.currentTime || 0), total = () => T.dur || (isFinite(v.duration) ? v.duration : 0);
    const ui = () => { if (!drag) seek.value = abs(); tm.textContent = `${fmt(abs())} / ${fmt(total())}`; pp.textContent = v.paused ? '▶' : '⏸'; };
    const burn = () => { const s = T.subs[sSel.value]; return s && s.image ? s.n : null; };
    const canDirect = () => {
      if (!T.ok) return true;
      const a = T.audio[aSel.value];
      return T.container && T.vok && burn() === null && mSel.value === 'original' && (!a || (+aSel.value === T.default && canAudio(a)));
    };
    const loadSub = async () => {
      v.querySelectorAll('track').forEach(x => x.remove());
      const s = T.subs[sSel.value];
      if (!s || s.image) return;
      const url = s.url + (off ? '?t=' + off : '');
      note.textContent = 'Chargement des sous-titres…';
      const r = await fetch(url);
      if (!r.ok) { note.textContent = 'Sous-titres indisponibles.'; return; }
      note.textContent = '';
      v.append(h('track', { kind: 'subtitles', label: s.label, src: url, default: '' }));
      v.textTracks[0].mode = 'showing';
    };
    const toggle = () => v.paused ? v.play() : v.pause();
    const flash = msg => { hud.textContent = msg; hud.hidden = false; clearTimeout(hudT); hudT = setTimeout(() => { hud.hidden = true; }, 900); };
    const freeze = () => {   // garde la dernière image à l'écran pendant un redémarrage, au lieu d'un écran noir
      try {
        if (!v.videoWidth || !cv.getContext) return;
        cv.width = v.videoWidth; cv.height = v.videoHeight;
        cv.getContext('2d').drawImage(v, 0, 0);
        cv.style.height = v.clientHeight + 'px'; cv.hidden = false;
      } catch (e) { /* pas d'image figée : l'écran reste noir un instant */ }
    };
    const thaw = () => { cv.hidden = true; };
    const introOf = () => (!isMovie && (it.intro || T.intro)) || null;
    const skipUi = () => { const I = introOf(); skipBtn.hidden = !(I && abs() >= I.start - .5 && abs() < I.end - 1); };
    const setMode = m => { mode = m; v.controls = m === 'direct'; ctl.hidden = m === 'direct'; v.onclick = m === 'direct' ? null : toggle; };
    const applyRate = () => { v.defaultPlaybackRate = rate; v.playbackRate = rate; };
    const start = at => {
      if (v.getAttribute('src')) freeze();
      busy.hidden = false; wasBurn = burn();
      if (canDirect() && !force) {
        setMode('direct'); off = 0;
        v.onloadedmetadata = () => { if (!T.dur && isFinite(v.duration)) seek.max = Math.floor(v.duration); if (at > 1) v.currentTime = at; applyRate(); };
        v.src = '/stream/' + id;
      } else {
        setMode('trans'); off = at; v.onloadedmetadata = applyRate;
        v.src = `/transcode/${id}?a=${aSel.value || 0}&mix=${MOBILE || mSel.value === 'stereo' ? 'stereo' : 'original'}&t=${at}${wasBurn !== null ? '&burn=' + wasBurn : ''}`;
      }
      applyRate(); seek.value = at; loadSub();
    };
    const bufferedEnd = () => { const b = v.buffered; for (let k = 0; k < b.length; k++) if (v.currentTime >= b.start(k) - .3 && v.currentTime <= b.end(k)) return b.end(k); return 0; };
    const seekTo = x => {
      x = Math.max(0, Math.min(x, total() || x));
      if (mode === 'direct') { v.currentTime = x; return; }
      const rel = x - off;
      if (rel >= 0 && rel < bufferedEnd() - 1) v.currentTime = rel;   // déjà chargé : saut immédiat, sans relancer la conversion
      else start(x);
    };
    const full = () => {
      if (document.fullscreenElement) document.exitFullscreen();
      else if (pl.requestFullscreen) pl.requestFullscreen();
      else if (v.webkitEnterFullscreen) v.webkitEnterFullscreen();
    };
    v.ontimeupdate = () => { ui(); skipUi(); if (Date.now() - t > 5000) { t = Date.now(); save(id, abs(), total()); } };
    v.onplay = v.onpause = ui; v.onwaiting = () => { busy.hidden = false; }; v.oncanplay = () => { busy.hidden = true; thaw(); };
    v.onended = () => { const d = total(); save(id, d, d, 1); onNext(id); };
    // Son illisible (AC3/DTS sur téléphone) : le volume est grisé, on bascule en conversion
    const silent = () => v.webkitAudioDecodedByteCount === 0 || (v.audioTracks && v.audioTracks.length === 0);
    v.onplaying = () => {
      busy.hidden = true; thaw(); clearTimeout(chk);
      if (mode !== 'direct' || force || (T.ok && !T.audio.length)) return;
      chk = setTimeout(() => {
        if (v.paused || v.muted || !silent()) return;
        if (T.ff) { force = true; note.textContent = 'Son non lu par ce navigateur : conversion à la volée.'; start(abs()); }
        else note.textContent = 'Ce film a un son que ce navigateur ne sait pas lire (AC3/DTS). Installe ffmpeg sur le PC, ou ouvre-le dans VLC.';
      }, 3000);
    };
    v.onerror = () => {
      if (mode === 'direct' && !force) { force = true; note.textContent = 'Format non lu par le navigateur : conversion à la volée (ffmpeg requis).'; start(abs()); return; }
      note.textContent = 'Lecture impossible : installe ffmpeg ou ouvre le film dans un lecteur externe.';
    };
    pp.onclick = toggle; fsb.onclick = full;
    vol.oninput = () => { v.volume = +vol.value; v.muted = false; };
    seek.oninput = () => { drag = true; tm.textContent = `${fmt(+seek.value)} / ${fmt(total())}`; };
    seek.onchange = () => { drag = false; seekTo(+seek.value); };
    const nudge = (d, repeat) => {
      const now = Date.now();
      if (repeat && now - lastNudge < 120) return;   // touche maintenue : un pas toutes les 120 ms
      lastNudge = now;
      tgt = Math.max(0, Math.min((tgt ?? abs()) + d, total() || 1e9));
      flash(`${d > 0 ? '▶▶' : '◀◀'} ${fmt(tgt)}`);
      if (mode !== 'direct') { seek.value = tgt; tm.textContent = `${fmt(tgt)} / ${fmt(total())}`; }
      clearTimeout(tmr);
      tmr = setTimeout(() => { const x = tgt; tgt = null; seekTo(x); }, 350);   // un seul saut, après la dernière pression
    };
    const setRate = x => {
      rate = x; spSel.value = String(x); applyRate();
      try { localStorage.setItem('hr-speed', x); } catch (e) { /* stockage indisponible */ }
      flash(`Vitesse ${x}×`);
    };
    const speed = dir => { const L = [0.5, 0.75, 1, 1.25, 1.5, 2]; setRate(L[Math.max(0, Math.min(L.length - 1, L.indexOf(rate) + dir))]); };
    document.onkeydown = ev => {
      const el = ev.target, k = ev.key;
      if (el.tagName === 'SELECT' || el.tagName === 'TEXTAREA' || (el.tagName === 'INPUT' && el.type !== 'range') || (el.tagName === 'BUTTON' && (k === ' ' || k === 'Enter'))) return;
      if (k === ' ' || k === 'k') toggle();
      else if (k === 'ArrowRight') nudge(10, ev.repeat);
      else if (k === 'ArrowLeft') nudge(-10, ev.repeat);
      else if (k === 'ArrowUp') vol.value = v.volume = Math.min(1, v.volume + .1);
      else if (k === 'ArrowDown') vol.value = v.volume = Math.max(0, v.volume - .1);
      else if (k === ']') speed(1);
      else if (k === '[') speed(-1);
      else if (k === 'f') full();
      else if (k === 'm') v.muted = !v.muted;
      else return;
      ev.preventDefault();
    };
    pl.addEventListener('fullscreenchange', () => {
      if ([pl, v].includes(document.fullscreenElement)) screen.orientation?.lock?.('landscape')?.catch(() => {});
      else screen.orientation?.unlock?.();
    });
    aSel.onchange = mSel.onchange = () => start(abs());
    sSel.onchange = () => { if (burn() !== wasBurn) start(abs()); else loadSub(); };   // un sous-titre image oblige à convertir
    spSel.onchange = () => setRate(+spSel.value);
    skipBtn.onclick = () => { const I = introOf(); if (I) seekTo(I.end); };
    const seen = h('button', { class: 'btn ghost', onclick: async () => {
      e.seen = e.seen ? 0 : 1; e.pos = 0;
      await post('/api/seen/' + id, { seen: e.seen });
      seen.textContent = e.seen ? 'Marquer non vu' : 'Marquer vu'; render();
    } }, e.seen ? 'Marquer non vu' : 'Marquer vu');
    const vsel = e.entry && e.entry.versions.length > 1 ? h('select', { title: 'Version' }, ...e.entry.versions.map(x => h('option', { value: x.item_id }, x.label))) : null;
    if (vsel) { vsel.value = id; vsel.onchange = () => play(+vsel.value); }
    const ctl = h('div', { class: 'ctl' }, pp, tm, seek, busy, vol, fsb);
    pl.append(v, cv, hud, skipBtn, ctl);
    const introTools = isMovie ? [] : [h('div', { class: 'row' },
      h('span', { class: 'small' }, 'Intro de la série :'),
      h('button', { class: 'btn ghost', onclick: () => { mark = abs(); flash('Début noté'); } }, 'Début ici'),
      h('button', { class: 'btn ghost', onclick: async () => {
        const s0 = mark ?? 0, e0 = abs();
        if (e0 <= s0) { note.textContent = 'La fin de l’intro doit venir après son début.'; return; }
        await post('/api/intro', { key: it.key, start: s0, end: e0 });
        it.intro = { start: s0, end: e0 }; flash('Intro enregistrée'); skipUi();
      } }, 'Fin ici'),
      h('button', { class: 'btn ghost', onclick: async () => { await post('/api/intro', { key: it.key }); it.intro = null; skipBtn.hidden = true; flash('Intro effacée'); } }, 'Effacer'))];
    const settings = h('div', { class: 'settings', hidden: '' }, lab('Langue audio', aSel), lab('Mixage', mSel), lab('Sous-titres', sSel), lab('Vitesse', spSel),
      ...(vsel ? [lab('Version', vsel)] : []), ...introTools);
    const gear = h('button', { class: 'btn ghost', title: 'Langue, son, sous-titres', onclick: () => { settings.hidden = !settings.hidden; } }, '⚙ Réglages');
    player.append(pl, note, h('div', { class: 'row' }, gear, seen, ext(id)), settings);
    start(e.pos > 20 ? e.pos : 0); pl.focus();
  }

  if (isMovie) {
    let cur = it.item_id;
    const row = h('div', { class: 'row' }), mk = () => row.replaceChildren(h('button', { class: 'btn primary', onclick: () => play(cur) }, '▶ Lecture'), ext(cur));
    mk();
    if (it.versions && it.versions.length > 1) {
      const vs = h('select', { title: 'Version' }, ...it.versions.map(v => h('option', { value: v.item_id }, v.label)));
      vs.onchange = () => { cur = +vs.value; player.replaceChildren(); mk(); };
      box.append(h('div', { class: 'row' }, vs));
    }
    box.append(row, player);
    box.start = id => { cur = id; play(id); };
  } else {
    const seasons = Object.keys(it.seasons).sort((a, b) => a - b), list = h('div', { class: 'eps' }), pills = h('div', { class: 'pills' });
    let cs = seasons[0];
    const show = () => {
      $$('.pill', pills).forEach(p => p.classList.toggle('on', p.dataset.s === cs));
      list.replaceChildren(...it.seasons[cs].map(e => {
        const r = h('button', { class: 'ep' + (e.seen ? ' seen' : ''), 'data-id': e.item_id },
          e.still ? h('img', { src: imgUrl(e.still), alt: '', loading: 'lazy' }) : h('span', { class: 'noimg' }),
          h('span', {}, h('b', {}, `${e.episode ?? '?'}. ${e.name || 'Épisode ' + e.episode}${e.seen ? ' ✓' : ''}`), h('small', {}, e.overview || '')),
          h('span', { class: 'ep-img', role: 'button', title: 'Changer l’image de cet épisode', onclick: ev => {
            ev.stopPropagation();
            chooseImage(async f => { if (await sendArt({ kind: 'still', key: it.key, season: e.season, episode: e.episode }, f)) reopen(it.key); });
          } }, '🖼'),
          ...(e.mine_still ? [h('span', { class: 'ep-img', role: 'button', title: 'Rétablir l’image d’origine', onclick: async ev => {
            ev.stopPropagation(); await removeArt({ kind: 'still', key: it.key, season: e.season, episode: e.episode }); reopen(it.key);
          } }, '↺')] : []));
        r.onclick = () => pick(e);
        return r;
      }));
    };
    const pick = e => { cs = e.season; show(); $(`[data-id="${e.item_id}"]`, list)?.classList.add('on'); play(e.item_id); };
    for (const s of seasons) pills.append(h('button', { class: 'pill', 'data-s': s, onclick: () => { cs = s; show(); } }, 'Saison ' + s));
    onNext = id => {
      const e = idx[id].entry || idx[id], l = it.seasons[e.season], n = l[l.indexOf(e) + 1] || (it.seasons[seasons[seasons.indexOf(e.season) + 1]] || [])[0];
      if (n) pick(n);
    };
    const firstUnseen = () => { for (const s of seasons) for (const e of it.seasons[s]) if (!e.seen) return e; return it.seasons[seasons[0]][0]; };
    show();
    box.append(h('div', { class: 'row' }, h('button', { class: 'btn primary', onclick: () => pick(firstUnseen()) }, '▶ Lecture')), pills, player, list);
    box.start = id => pick(idx[id]);
  }

  if (isVideo) return box;

  /* Corriger la fiche : cherche le bon titre sur TMDB */
  const res = h('div', { class: 'res' }), inp = h('input', { type: 'search', value: it.title });
  const fx = h('div', { hidden: '' }, h('div', { class: 'row' }, inp, h('button', { class: 'btn', onclick: () => go() }, 'Chercher')), res);
  async function go() {
    res.textContent = 'Recherche…';
    const r = await J(`/api/search?kind=${isMovie ? 'movie' : 'tv'}&q=${encodeURIComponent(inp.value)}`);
    if (r.error) { res.textContent = r.error; return; }
    res.replaceChildren(...r.map(x => {
      const b = h('button', { class: 'pick', title: x.title },
        x.poster ? h('img', { src: 'https://image.tmdb.org/t/p/w154' + x.poster, alt: '' }) : h('span', { class: 'noimg' }), h('small', {}, `${x.title} ${x.year}`));
      b.onclick = async () => { await post('/api/fix', { key: it.key, tmdb_id: x.id }); closeP(); poll(); };
      return b;
    }));
  }
  const sim = new Set((it.similar || '').split(',').filter(Boolean));
  const like = (isMovie ? lib.movies : lib.shows).filter(e => e !== it && e.tmdb_id && sim.has(String(e.tmdb_id))).slice(0, 10);
  if (like.length) box.append(h('h3', {}, 'Dans ta bibliothèque aussi'),
    h('div', { class: 'minis' }, ...like.map(e => h('button', { class: 'mini', title: e.title, onclick: () => { closeP(); openCard(e); } }, art(e, 1)))));
  box.append(badgeRow(it));
  box.append(h('div', { class: 'row' }, h('button', { class: 'link', onclick: () => { fx.hidden = !fx.hidden; } }, 'Corriger la fiche (ce n’est pas le bon film)')), fx);
  return box;
}

/* ================= Images personnelles ================= */
function toast(msg) {
  const t = $('#toast');
  t.textContent = msg; t.hidden = false;
  clearTimeout(toast.t); toast.t = setTimeout(() => { t.hidden = true; }, 3200);
}
function dialog({ title, text = '', input = null, ok = 'Valider' }) {   // boîte de saisie ou de confirmation
  return new Promise(resolve => {
    const dlg = $('#dlg'), form = $('#dlg-form'), inp = $('#dlg-in');
    $('#dlg-t').textContent = title; $('#dlg-x').textContent = text; $('#dlg-x').hidden = !text;
    inp.hidden = input === null; inp.value = input ?? ''; $('#dlg-ok').textContent = ok;
    dlg.hidden = false;
    (input === null ? $('#dlg-ok') : inp).focus();
    const done = v => { dlg.hidden = true; form.onsubmit = null; $('#dlg-no').onclick = null; dlg.onclick = null; resolve(v); };
    form.onsubmit = e => { e.preventDefault(); done(input === null ? true : (inp.value.trim() || null)); };
    $('#dlg-no').onclick = () => done(null);
    dlg.onclick = e => { if (e.target === dlg) done(null); };
  });
}
function chooseImage(cb) {
  const i = h('input', { type: 'file', accept: 'image/*' });
  i.onchange = () => { if (i.files[0]) cb(i.files[0]); };
  i.click();
}
async function sendArt(fields, file) {
  const fd = new FormData();
  for (const [k, v] of Object.entries(fields)) fd.append(k, v);
  fd.append('file', file);
  const r = await fetch('/api/art', { method: 'POST', body: fd });
  if (!r.ok) {
    let m = 'Image refusée.';
    try { m = (await r.json()).error || m; } catch (e) { /* page d'erreur du serveur */ }
    toast(m);
    return false;
  }
  toast('Image enregistrée.');
  return true;
}
async function removeArt(fields) { await post('/api/art/remove', fields); toast('Image d’origine rétablie.'); }
async function reopen(key) {   // recharge la bibliothèque puis rouvre la fiche avec les nouvelles images
  await load();
  const e = everything().find(x => x.key === key);
  closeP();
  if (e) openCard(e);
}
function artTools(it) {
  const row = h('div', { class: 'arttools' });
  const ask = kind => chooseImage(async f => { if (await sendArt({ kind, key: it.key }, f)) reopen(it.key); });
  row.append(h('button', { class: 'link', onclick: () => ask('poster') }, it.poster ? 'Changer l’affiche' : 'Ajouter une affiche'),
    h('button', { class: 'link', onclick: () => ask('backdrop') }, it.backdrop ? 'Changer l’image de fond' : 'Ajouter une image de fond'));
  if (it.mine && (it.mine.poster || it.mine.backdrop)) {
    row.append(h('button', { class: 'link', onclick: async () => {
      for (const k of ['poster', 'backdrop']) if (it.mine[k]) await removeArt({ kind: k, key: it.key });
      reopen(it.key);
    } }, 'Rétablir les images d’origine'));
  }
  return row;
}

/* ================= Vidéos : catégories et clips ================= */
const catLabel = n => n === '*' ? 'Toutes les vidéos' : n === '' ? 'Sans catégorie' : n;
const videoCover = v => v.thumb ? imgUrl(v.thumb, 1) : '/vthumb/' + v.item_id;
function withFallback(img, label) { img.onerror = () => img.replaceWith(h('div', { class: 'fb' }, label)); return img; }
function videoCard(v) {
  const b = h('button', { class: 'vcard', title: v.title },
    withFallback(h('img', { src: videoCover(v), alt: '', loading: 'lazy', decoding: 'async' }), ''), h('span', { class: 't' }, v.title));
  if (v.dur) b.append(h('span', { class: 'dur' }, fmt(v.dur)));
  if (v.seen) b.append(h('span', { class: 'ok' }, '✓'));
  b.onclick = () => openCard(v);
  return b;
}
function catTile(c) {
  const src = c.cover ? imgUrl(c.cover, 1) : c.thumb_id ? '/vthumb/' + c.thumb_id : null;
  const b = h('button', { class: 'ctile', title: catLabel(c.name) },
    src ? withFallback(h('img', { src, alt: '', loading: 'lazy', decoding: 'async' }), '') : h('div', { class: 'fb' }),
    h('span', { class: 't' }, catLabel(c.name), h('small', {}, `${c.count} vidéo${c.count > 1 ? 's' : ''}`)));
  b.onclick = () => { vcat = c.name; render(); };
  return b;
}
async function createCat() {
  const name = await dialog({ title: 'Nouvelle catégorie', text: 'Par exemple « Garry’s Mod » ou « Minecraft ».', input: '', ok: 'Créer' });
  if (!name) return;
  await post('/api/cats', { name });
  await load();
}
function renderVideos() {
  for (const s of ['#hero', '#rail-sec', '#chips', '#bulk']) $(s).hidden = true;
  $('#filters-dot').hidden = true;
  const q = $('#q').value.trim(), g = $('#grid'), bar = $('#vbar');
  g.className = 'grid vgrid'; g.replaceChildren(); bar.replaceChildren(); bar.hidden = false;
  const addNew = h('button', { class: 'btn', onclick: createCat }, '+ Nouvelle catégorie');
  const empty = t => g.append(h('p', { class: 'empty' }, t));
  if (q) {
    const list = lib.videos.filter(v => match(v, q));
    bar.append(h('h2', { class: 'sec2' }, `${list.length} vidéo${list.length > 1 ? 's' : ''} trouvée${list.length > 1 ? 's' : ''}`));
    if (!list.length) empty('Aucun résultat.');
    list.forEach(v => g.append(videoCard(v)));
    return;
  }
  if (vcat === null) {
    bar.append(h('h2', { class: 'sec2' }, 'Vidéos'), addNew);
    if (!lib.videos.length && !lib.cats.length) {
      bar.hidden = false;
      empty('Aucune vidéo pour l’instant : ajoute `video_folders` dans config.json (par exemple ["D:/Videos"], avec un sous-dossier par catégorie), puis choisis « Actualiser la bibliothèque » dans le menu du profil. Tu peux aussi créer des catégories avec le bouton ci-dessus.');
      return;
    }
    g.append(catTile({ name: '*', count: lib.videos.length, thumb_id: lib.videos[0]?.item_id, cover: null }));
    lib.cats.forEach(c => g.append(catTile(c)));
    return;
  }
  const cinfo = lib.cats.find(c => c.name === vcat), list = vcat === '*' ? lib.videos : lib.videos.filter(v => v.category === vcat);
  bar.append(h('button', { class: 'btn ghost', onclick: () => { vcat = null; render(); } }, '← Catégories'), h('h2', { class: 'sec2' }, catLabel(vcat)));
  if (cinfo) {
    bar.append(h('button', { class: 'btn ghost', onclick: () => chooseImage(async f => { if (await sendArt({ kind: 'cat', key: vcat }, f)) load(); }) }, cinfo.cover ? 'Changer l’image' : 'Image de la catégorie'));
    if (cinfo.cover) bar.append(h('button', { class: 'btn ghost', onclick: async () => { await removeArt({ kind: 'cat', key: vcat }); load(); } }, 'Image d’origine'));
    if (cinfo.manual) {
      bar.append(h('button', { class: 'btn ghost', onclick: async () => {
        const n = await dialog({ title: 'Renommer la catégorie', input: vcat, ok: 'Renommer' });
        if (!n || n === vcat) return;
        const r = await post('/api/cats/rename', { name: vcat, new: n });
        if (!r.ok) { toast((await r.json()).error || 'Impossible de renommer.'); return; }
        vcat = n; load();
      } }, 'Renommer'), h('button', { class: 'btn ghost', onclick: async () => {
        if (!await dialog({ title: `Supprimer « ${vcat} » ?`, text: 'Les vidéos reviennent dans leur catégorie d’origine ou dans « Sans catégorie ». Aucun fichier n’est supprimé.', ok: 'Supprimer' })) return;
        await post('/api/cats/delete', { name: vcat });
        vcat = null; load();
      } }, 'Supprimer'));
    }
  }
  if (!list.length) empty('Aucune vidéo dans cette catégorie : ouvre une vidéo et choisis cette catégorie dans la fiche.');
  list.forEach(v => g.append(videoCard(v)));
}
function videoTools(it) {
  const sel = h('select', { title: 'Catégorie' }, h('option', { value: '' }, 'Sans catégorie'),
    ...lib.cats.filter(c => c.name).map(c => h('option', { value: c.name }, c.name)), h('option', { value: '__new' }, '＋ Nouvelle catégorie…'));
  sel.value = it.category || '';
  sel.onchange = async () => {
    let v = sel.value;
    if (v === '__new') {
      v = await dialog({ title: 'Nouvelle catégorie', input: '', ok: 'Créer' });
      if (!v) { sel.value = it.category || ''; return; }
      await post('/api/cats', { name: v });
    }
    await post('/api/video/category', { key: it.key, category: v });
    await load();
    const fresh = lib.videos.find(x => x.key === it.key);
    it.category = fresh ? fresh.category : v;
    toast('Catégorie enregistrée.');
  };
  const row = h('div', { class: 'row' }, h('label', { class: 'inline' }, 'Catégorie', sel),
    h('button', { class: 'btn ghost', onclick: () => chooseImage(async f => { if (await sendArt({ kind: 'vthumb', key: it.key }, f)) { await load(); toast('Miniature enregistrée.'); } }) }, 'Changer la miniature'));
  if (it.thumb) row.append(h('button', { class: 'btn ghost', onclick: async () => { await removeArt({ kind: 'vthumb', key: it.key }); it.thumb = null; load(); } }, 'Miniature d’origine'));
  return row;
}

/* ================= Ouvrir dans un lecteur externe ================= */
async function openExt(id, app) {
  const { k } = await J('/api/link/' + id), u = `${location.host}/stream/${id}?k=${k}`, full = `${location.protocol}//${u}`, android = /Android/i.test(navigator.userAgent);
  const intent = (pkg, fb) => `intent://${u}#Intent;scheme=${location.protocol.slice(0, -1)};${pkg ? 'package=' + pkg + ';' : ''}type=video/*;${fb ? 'S.browser_fallback_url=' + encodeURIComponent(full) + ';' : ''}end`;
  if (app === 'copy') {
    const t = h('textarea'); t.value = full; document.body.append(t); t.select(); document.execCommand('copy'); t.remove();
    return 'Lien copié (valable 6 h). Dans ton lecteur, ouvre « Flux réseau » et colle-le.';
  }
  if (app === 'vlc') location.href = android ? intent('org.videolan.vlc') : 'vlc-x-callback://x-callback-url/stream?url=' + encodeURIComponent(full);
  else if (app === 'mx') location.href = intent('com.mxtech.videoplayer.ad');
  else if (app === 'any') location.href = intent('', true);
  else location.href = full;
  return '';
}
function extMenu(id) {
  const msg = h('p', { class: 'small' }), menu = h('div', { class: 'row', hidden: '' }),
    item = (label, app) => h('button', { class: 'btn', onclick: async () => { msg.textContent = await openExt(id, app); } }, label);
  menu.append(...(MOBILE ? [item('VLC', 'vlc')] : []), ...(/Android/i.test(navigator.userAgent) ? [item('MX Player', 'mx'), item('Autre application…', 'any')] : []),
    item('Copier le lien', 'copy'), item('Navigateur', 'web'));
  return h('div', {}, h('button', { class: 'btn', onclick: () => { menu.hidden = !menu.hidden; } }, 'Ouvrir dans un lecteur ▾'), menu, msg);
}

/* ================= Diagnostic ================= */
const override = async (path, kind) => { await post('/api/override', { path, kind }); closeP(); poll(); };
function openByKey(key) {
  const m = lib.movies.find(x => x.key === key), it = m || lib.shows.find(x => x.key === key);
  if (!it) return;
  closeP(); tab = m ? 'movies' : 'shows';
  $$('.tabs button').forEach(b => b.classList.toggle('on', b.id === 't-' + tab));
  render(); openCard(it);
}
async function openDiag() {
  closePops();
  const d = await J('/api/diagnostic'), R = d.report, p = $('#panel'), row = t => h('div', { class: 'dg' }, t);
  const sec = (t, l, n) => [h('h3', {}, `${t} (${n})`), ...(n ? l : [row('Rien à signaler.')])];
  const un = d.unmatched.slice(0, 100).map(f => h('div', { class: 'dg' }, `${f.title} · ${f.path}`, h('div', { class: 'row' },
    h('button', { class: 'btn', onclick: () => openByKey(f.key) }, 'Fiche'),
    h('button', { class: 'btn', onclick: () => override(f.path, 'movie') }, 'C’est un film'),
    h('button', { class: 'btn', onclick: () => override(f.path, 'tv') }, 'C’est une série'))));
  p.className = 'single'; p.style.cssText = '';
  p.replaceChildren(h('div', { id: 'info' }, h('h2', { class: 'f-title' }, 'Diagnostic'), row(`${d.total} fichiers reconnus · dernier scan : ${R.at || '—'}`),
    ...sec('Dossiers introuvables (disque débranché ? la bibliothèque est conservée)', (R.missing || []).map(row), (R.missing || []).length),
    ...sec('Erreurs de scan', R.errors.map(e => row(`${e.path} : ${e.error}`)), R.errors.length),
    ...sec('Formats ignorés (.vob, .rmvb…)', R.skipped.map(row), R.skipped.length),
    ...sec('Même film en plusieurs fichiers (regroupés en versions)', d.duplicates.map(x => row(`${x.title} : ${x.paths.join(' | ')}`)), d.duplicates.length),
    ...sec('Fichiers différents sur la même fiche TMDB (souvent une mauvaise reconnaissance)', d.same_card.map(g => h('div', { class: 'dg' }, g.title,
      ...g.files.map(f => h('div', { class: 'dg' }, f.path + ' ', h('button', { class: 'btn', onclick: () => openByKey(f.key) }, 'Corriger'))))), d.same_card.length),
    ...sec('Non reconnus sur TMDB', un, d.unmatched.length)));
  showOv();
}

/* ================= Profils et connexion ================= */
async function showLogin() {
  closeP(); closePops(); $('#app').hidden = true;
  const L = $('#login');
  L.hidden = false;
  const ps = await fetch('/api/profiles').then(r => r.json()), box = h('div', { class: 'profiles' }), form = h('div', { class: 'row' }), msg = h('p', { class: 'err' });
  const fail = async r => { const e = await r.json(); msg.textContent = e.error === 'auth' ? 'Seul le PC qui héberge HomeReel peut créer un profil.' : e.error; };
  const enter = async (p, pin) => { const r = await post('/api/login', { id: p.id, pin }); r.ok ? go() : fail(r); };
  const askPin = p => {
    const i = h('input', { type: 'password', placeholder: 'Code de ' + p.name, autocomplete: 'off', autocapitalize: 'off', autocorrect: 'off' }), ok = () => enter(p, i.value);
    i.onkeydown = e => { if (e.key === 'Enter') ok(); };
    form.replaceChildren(i, h('button', { class: 'btn primary', onclick: ok }, 'Entrer')); i.focus();
  };
  for (const p of ps) {
    const b = h('button', { class: 'prof' }, h('span', { class: 'av' }, p.name[0].toUpperCase()), h('span', {}, p.name + (p.pin ? ' 🔒' : '')));
    b.onclick = () => p.pin ? askPin(p) : enter(p, '');
    box.append(b);
  }
  const add = h('button', { class: 'prof' }, h('span', { class: 'av' }, '+'), h('span', {}, 'Ajouter un profil'));
  add.onclick = () => {
    const n = h('input', { type: 'text', placeholder: 'Nom', maxlength: 24 }), c = h('input', { type: 'password', placeholder: 'Code (facultatif)' });
    form.replaceChildren(n, c, h('button', { class: 'btn primary', onclick: async () => { const r = await post('/api/profiles', { name: n.value, pin: c.value }); r.ok ? go() : fail(r); } }, 'Créer'));
    n.focus();
  };
  box.append(add);
  L.replaceChildren(h('h1', {}, 'HomeReel'), h('h2', {}, 'Qui regarde ?'), box, form, msg);
}
const go = async () => { const me = await fetch('/api/me').then(r => r.json()); me ? startApp(me) : showLogin(); };
function startApp(me) {
  ME = me;
  $('#login').hidden = true; $('#app').hidden = false;
  $('#who').textContent = me.name; $('#avatar-btn').textContent = (me.name || '?')[0].toUpperCase();
  $('#lang').value = me.lang || 'fre';
  closePops(); load(); poll();
}

/* ================= Chargement et état du scan ================= */
async function load() { lib = await J('/api/library'); reindex(); render(); }
function setStatus(s) {
  $('#st').textContent = s.msg; $('#menu-status').textContent = s.msg;
  $('#scanbar').hidden = !s.running && !/erreur|manquante|refus/i.test(s.msg || '');
}
let pollTick = 0;
async function poll() {
  const s = await J('/api/status'); setStatus(s);
  if (s.running) { setTimeout(poll, 1500); if (pollTick++ % 8 === 0) load(); } else { pollTick = 0; load(); }
}

/* ================= Branchements ================= */
function wire() {
  $$('.tabs button').forEach(b => { b.onclick = () => { tab = b.id.slice(2); badge = ''; vcat = null; $$('.tabs button').forEach(x => x.classList.toggle('on', x === b)); render(); }; });
  $('#q').oninput = debounce(render, 140);
  for (const s of ['#genre', '#sort', '#lf']) $(s).oninput = render;
  $('#filters-btn').onclick = () => togglePop('#filters');
  $('#avatar-btn').onclick = () => togglePop('#menu');
  $('#scan').onclick = async () => { closePops(); await post('/api/scan'); poll(); };
  $('#diag').onclick = openDiag;
  $('#logout').onclick = async () => { await post('/api/logout'); showLogin(); };
  $('#lang').onchange = async () => { ME.lang = $('#lang').value; await post('/api/prefs', { lang: ME.lang }); render(); };
  $('#close').onclick = closeP;
  $('#ov').onclick = e => { if (e.target.id === 'ov') closeP(); };
  document.addEventListener('click', e => { if (!e.target.closest('.pop, #filters-btn, #avatar-btn')) closePops(); });
  document.addEventListener('keydown', e => {
    if (e.key === 'Escape') { if (!$('#dlg').hidden) $('#dlg-no').click(); else if (POPS.some(s => !$(s).hidden)) closePops(); else closeP(); }
    else if (e.key === '/' && !['INPUT', 'SELECT', 'TEXTAREA'].includes(e.target.tagName) && $('#ov').hidden && !$('#app').hidden) { e.preventDefault(); $('#q').focus(); }
  });
}

buildThemes();
wire();
go();
