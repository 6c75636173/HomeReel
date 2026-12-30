/* Fiche d'un titre. */
'use strict';

let current = null, visit = 0;   // titre affiché ; compteur pour ignorer une réponse arrivée trop tard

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

let lastFocus = null;
function showOv() {
  if ($('#ov').hidden) lastFocus = document.activeElement;
  $('#ov').hidden = false; document.body.classList.add('noscroll');
}
function closeP(fromHistory) {
  if ($('#ov').hidden) return;
  visit++; current = null;
  if (Player.on) Player.close(true);
  $('#ov').hidden = true;
  document.body.classList.remove('noscroll');
  $('#panel').replaceChildren();
  $('#panel').className = '';
  if (fromHistory !== true) Nav.leave(0);
  lastFocus?.focus?.({ preventScroll: true });
}
/* Remplit la fenêtre avec une page (réglages, diagnostic…) */
function openPage(name, title, ...kids) {
  closePops(); visit++; current = null;
  const p = $('#panel');
  p.className = 'single'; p.style.cssText = '';
  p.replaceChildren(h('div', { id: 'info' }, h('h2', { class: 'f-title' }, title), ...kids));
  showOv(); Nav.enter(1, {}); p.scrollTop = 0;
  isTv() ? $('#close').focus() : p.focus();
  return $('#info');
}
function openKey(key) {
  const it = key && byKey(key);
  if (!it) return;
  const t = it.kind === 'video' ? 'videos' : it.kind === 'tv' ? 'shows' : 'movies';
  if (t !== tab) { selectTab(t); render(); }
  openCard(it);
}

/* Ouvre une fiche ; autoId : lance aussitôt ce fichier. */
async function openCard(light, autoId) {
  closePops();
  const me = ++visit;
  current = light;
  drawCard(light, true);
  showOv(); Nav.enter(1, { card: light.key });
  const p = $('#panel');
  p.focus({ preventScroll: true });
  p.scrollTop = 0;
  if (p.animate && !matchMedia('(prefers-reduced-motion: reduce)').matches) p.animate([{ opacity: 0, transform: 'translateY(14px) scale(.985)' }, { opacity: 1, transform: 'none' }], { duration: 220, easing: 'ease-out' });
  const it = await J('/api/item?key=' + encodeURIComponent(light.key)).catch(() => null);
  if (me !== visit) return;
  if (!it || it.error) { closeP(); toast(it?.error || 'Fiche indisponible.'); return; }
  current = reindex(it);
  const box = drawCard(it);
  if (isTv()) $('.btn.primary', p)?.focus({ preventScroll: true });
  if (autoId === 'first') $('.actions-row .btn.primary', p)?.click();
  else if (autoId && idx[autoId]) box.start(autoId);
}
async function refreshCard() {   // recharge la bibliothèque et la fiche ouverte
  const key = current?.key, me = visit;
  await load();
  if (!key || me !== visit) return;
  const it = await J('/api/item?key=' + encodeURIComponent(key)).catch(() => null);
  if (!it || it.error || me !== visit) return;
  const top = $('#panel').scrollTop, season = $('#panel .pill.on')?.dataset.s;
  current = reindex(it);
  drawCard(it, false, season);
  $('#panel').scrollTop = top;
}

function drawCard(it, loading = false, season = null) {
  const p = $('#panel'), video = it.kind === 'video';
  p.className = video ? 'single' : 'title'; p.style.cssText = '';
  if (video) { const box = info(it, loading); p.replaceChildren(box); return box; }
  const box = info(it, loading, season), poster = h('div', { class: 'poster' }, art(it));
  const back = h('div', { class: 'f-back' + (it.backdrop ? '' : ' none') });
  if (it.backdrop) back.style.backgroundImage = cssUrl(imgUrl(it.backdrop));
  p.replaceChildren(back, h('div', { class: 'f-body' }, h('div', { class: 'left' }, poster), box));
  const img = $('img', poster);
  if (img && document.documentElement.dataset.theme === 'verre') {
    const go = () => accentFrom(img);
    img.complete && img.naturalWidth ? go() : img.addEventListener('load', go);
  }
  return box;
}

function badgeRow(it) {
  const tags = (it.badges || []).map(n => h('span', { class: 'chip on' }, h('button', { class: 'plain', onclick: () => { closeP(); badge = n; render(); } }, n),
    isAdmin() ? h('button', { class: 'x2', title: 'Retirer ce badge', 'aria-label': `Retirer le badge ${n}`, onclick: async () => { if (await send('/api/badges/remove', { name: n, key: it.key })) refreshCard(); } }, icon('close')) : null));
  if (it.collection && !(it.badges || []).includes(it.collection)) tags.push(h('button', { class: 'chip', title: 'Saga TMDB', onclick: () => { closeP(); badge = it.collection; render(); } }, it.collection));
  return tags.length ? h('div', { class: 'row tags' }, ...tags) : null;
}
async function addBadge(it) {
  const name = await dialog({ title: 'Ajouter un badge', text: 'Un badge regroupe des titres d’un même univers. Reprends un nom existant ou inventes-en un.', input: '', ok: 'Ajouter' });
  if (name && await send('/api/badges', { name, keys: [it.key] })) refreshCard();
}
const ageText = a => a === null || a === undefined ? 'Âge non précisé' : a === 0 ? 'Tous publics' : `Dès ${a} ans`;
function pickAge(it) {
  const box = h('div', { class: 'row' }, h('span', { class: 'small' }, 'Âge conseillé :'), ...[['', 'Selon TMDB'], [0, 'Tous publics'], [10, '10 ans'], [12, '12 ans'], [16, '16 ans'], [18, '18 ans']].map(([v, t]) =>
    h('button', { class: 'btn' + (String(it.age_manual ?? '') === String(v) ? ' primary' : ''), onclick: async () => { if (await send('/api/age', { key: it.key, age: v })) refreshCard(); } }, t)));
  slot(box);
}
const slot = (...kids) => { const s = $('#panel .f-slot'); s.replaceChildren(...kids); s.scrollIntoView?.({ block: 'nearest', behavior: 'smooth' }); };

/* Corriger la fiche : cherche le bon titre sur TMDB */
function fixCard(it) {
  const res = h('div', { class: 'res' }), inp = h('input', { type: 'search', value: it.title, 'aria-label': 'Titre à chercher' });
  const go = async () => {
    res.textContent = 'Recherche…';
    const r = await J(`/api/search?kind=${it.kind === 'tv' ? 'tv' : 'movie'}&q=${encodeURIComponent(inp.value)}`);
    if (r.error) { res.textContent = r.error; return; }
    if (!r.length) { res.textContent = 'Aucun titre trouvé sur TMDB.'; return; }
    res.replaceChildren(...r.map(x => h('button', { class: 'pick', title: x.title, onclick: async () => {
      if (await send('/api/fix', { key: it.key, tmdb_id: x.id })) { toast('Fiche corrigée.'); await refreshCard(); poll(); }
    } }, x.poster ? h('img', { src: 'https://image.tmdb.org/t/p/w154' + x.poster, alt: '' }) : h('span', { class: 'noimg' }), h('small', {}, `${x.title} ${x.year}`))));
  };
  slot(h('form', { class: 'row', onsubmit: e => { e.preventDefault(); go(); } }, inp, h('button', { class: 'btn', type: 'submit' }, 'Chercher')), res);
  go();
}

function info(it, loading, keepSeason) {
  const show = it.kind === 'tv', video = it.kind === 'video';
  const meta = video ? [it.dur ? fmt(it.dur) : '', it.category || 'Sans catégorie'] : [it.year, runtimeText(it.runtime), it.genres, it.age === null || it.age === undefined ? '' : ageText(it.age)];
  const box = h('div', { id: 'info' }, h('h2', { class: 'f-title' }, it.title),
    h('div', { class: 'f-meta' }, meta.filter(Boolean).join(' · '), !video && it.vote ? h('span', { class: 'note' }, icon('star'), it.vote.toFixed(1)) : null));
  const actions = h('div', { class: 'row actions-row' }), feet = h('div', { class: 'f-slot' });
  box.append(actions);
  if (video) box.append(videoTools(it));
  else {
    box.append(loading ? h('div', { class: 'lines' }, h('i'), h('i'), h('i')) : h('p', { class: 'f-ov' }, it.overview || 'Pas de résumé.'));
    if (it.director) box.append(h('div', { class: 'f-meta' }, (show ? 'Créée par ' : 'De ') + it.director));
    const cast = (it.actors || '').split(', ').filter(Boolean).slice(0, 10);
    if (cast.length) box.append(h('div', { class: 'row people' }, h('span', { class: 'small' }, 'Avec'),
      ...cast.map(n => h('button', { class: 'chip', title: 'Tous les titres avec ' + n, onclick: () => searchFor(n) }, n))));
  }
  box.append(feet);
  box.start = () => {};
  if (loading) { actions.append(h('button', { class: 'btn primary', disabled: true }, icon('play'), 'Lecture')); return box; }

  const play = id => Player.open(it, id, { next: nextOf });
  let nextOf = () => null;
  const inCont = lib.cont.some(x => x.key === it.key);
  const admin = isAdmin() && !video ? [
    [it.poster ? 'Changer l’affiche' : 'Ajouter une affiche', () => chooseImage(async f => { if (await sendArt({ kind: 'poster', key: it.key }, f)) refreshCard(); })],
    [it.backdrop ? 'Changer l’image de fond' : 'Ajouter une image de fond', () => chooseImage(async f => { if (await sendArt({ kind: 'backdrop', key: it.key }, f)) refreshCard(); })],
    it.mine && (it.mine.poster || it.mine.backdrop) ? ['Rétablir les images d’origine', async () => { for (const k of ['poster', 'backdrop']) if (it.mine[k]) await removeArt({ kind: k, key: it.key }); refreshCard(); }] : null,
    ['Ajouter un badge', () => addBadge(it)], ['Âge conseillé', () => pickAge(it)], ['Corriger la fiche (mauvais titre)', () => fixCard(it)]] : [];

  if (!show) {
    let cur = it.item_id;
    const last = [...it.versions].sort((a, b) => (b.at || '').localeCompare(a.at || ''))[0];
    if (last && last.pos > 30) cur = last.item_id;
    const draw = () => {
      const v = idx[cur], resume = v.pos > 30 && !v.seen;
      actions.replaceChildren(
        v.ext_only ? h('button', { class: 'btn primary', onclick: () => ME.local ? send('/api/open/' + cur) : feet.replaceChildren(extMenu(cur)) }, icon('play'), 'Ouvrir dans le lecteur du PC')
          : h('button', { class: 'btn primary', onclick: () => play(cur) }, icon('play'), resume ? `Reprendre à ${fmt(v.pos)}` : 'Lecture'),
        resume && !v.ext_only ? h('button', { class: 'btn', onclick: () => { v.pos = 0; play(cur); } }, 'Depuis le début') : '',
        h('button', { class: 'btn' + (it.seen ? ' done' : ''), onclick: async () => { if (await send('/api/seen-many', { ids: it.versions.map(x => x.item_id), seen: it.seen ? 0 : 1 })) refreshCard(); } }, icon('check'), it.seen ? 'Vu' : 'Marquer vu'),
        moreMenu([ME.local ? ['Ouvrir dans le lecteur du PC', () => send('/api/open/' + cur)] : ['Ouvrir dans un autre lecteur', () => feet.replaceChildren(extMenu(cur))],
          inCont ? ['Retirer de « Reprendre »', () => dropCont(it)] : null, ...admin]));
    };
    draw();
    if (it.versions.length > 1) {
      const vs = h('select', { title: 'Version', 'aria-label': 'Version' }, ...it.versions.map(v => h('option', { value: v.item_id }, v.label)));
      vs.value = cur;
      vs.onchange = () => { cur = +vs.value; draw(); };
      actions.after(h('div', { class: 'row' }, vs));
    }
    if (it.label) box.append(h('div', { class: 'f-file' }, it.label));
    box.start = id => { cur = id; draw(); if (!idx[id].ext_only) play(id); };
  } else {
    const seasons = Object.keys(it.seasons).sort((a, b) => a - b), order = seasons.flatMap(s => it.seasons[s]);
    const list = h('div', { class: 'eps' }), head = h('div', { class: 'pills' });
    const cont = lib.cont.find(x => x.key === it.key), start = (cont && idx[cont.item_id]) || order.find(e => !e.seen) || order[0];
    let cs = keepSeason && it.seasons[keepSeason] ? keepSeason : String((start.entry || start).season);
    nextOf = id => order[order.indexOf(idx[id].entry) + 1] || null;
    const draw = () => {
      const l = it.seasons[cs], left = l.filter(e => !e.seen).length;
      head.replaceChildren(...seasons.map(s => h('button', { class: 'pill' + (s === cs ? ' on' : ''), 'data-s': s, onclick: () => { cs = s; draw(); } }, s === '0' ? 'Bonus' : 'Saison ' + s)),
        h('button', { class: 'link', onclick: async () => { if (await send('/api/seen-many', { ids: l.flatMap(e => e.versions.map(v => v.item_id)), seen: left ? 1 : 0 })) refreshCard(); } }, left ? 'Marquer la saison vue' : 'Marquer la saison non vue'));
      list.replaceChildren(...l.map(e => {
        const p = e.pos > 30 && !e.seen ? pct(e) : 0;
        return h('div', { class: 'ep' + (e.seen ? ' seen' : '') + (e === (start.entry || start) ? ' on' : '') },
          h('button', { class: 'ep-play', 'data-id': e.item_id, onclick: () => play(e.item_id) },
            h('span', { class: 'ep-pic' }, e.still ? h('img', { src: imgUrl(e.still, 300), alt: '', loading: 'lazy' }) : h('span', { class: 'noimg' }), e.seen ? h('span', { class: 'ok' }, icon('check')) : null, p ? bar(p) : null),
            h('span', { class: 'ep-txt' }, h('b', {}, `${e.episode ?? '?'}. ${e.name || 'Épisode ' + e.episode}`), h('small', {}, e.overview || ''))),
          moreMenu([[e.seen ? 'Marquer non vu' : 'Marquer vu', async () => { if (await send('/api/seen-many', { ids: e.versions.map(v => v.item_id), seen: e.seen ? 0 : 1 })) refreshCard(); }],
            ME.local ? ['Ouvrir dans le lecteur du PC', () => send('/api/open/' + e.item_id)] : ['Ouvrir dans un autre lecteur', () => slot(extMenu(e.item_id))],
            isAdmin() ? ['Changer l’image', () => chooseImage(async f => { if (await sendArt({ kind: 'still', key: it.key, season: e.season, episode: e.episode }, f)) refreshCard(); })] : null,
            isAdmin() && e.mine_still ? ['Rétablir l’image d’origine', async () => { await removeArt({ kind: 'still', key: it.key, season: e.season, episode: e.episode }); refreshCard(); }] : null], 'Actions pour cet épisode'));
      }));
    };
    draw();
    const resume = start.pos > 30 && !start.seen, se = start.entry || start;
    actions.append(h('button', { class: 'btn primary', onclick: () => play(start.item_id) }, icon('play'),
      it.left === 0 ? 'Revoir' : `${resume ? 'Reprendre' : it.left === it.total ? 'Commencer' : 'Continuer'} · S${se.season} É${se.episode}`),
    moreMenu([inCont ? ['Retirer de « Reprendre »', () => dropCont(it)] : null, ...admin,
      ['Marquer toute la série ' + (it.left ? 'vue' : 'non vue'), async () => { if (await send('/api/seen-many', { ids: order.flatMap(e => e.versions.map(v => v.item_id)), seen: it.left ? 1 : 0 })) refreshCard(); }]]),
    h('span', { class: 'small' }, it.left ? `${plural(it.left, 'épisode')} à voir sur ${it.total}` : 'Série terminée'));
    box.append(head, list);
    box.start = id => play(id);
  }
  if (video) return box;

  const tags = badgeRow(it);
  if (tags) feet.before(tags);
  const sim = new Set((it.similar || '').split(',').filter(Boolean));
  const like = (show ? lib.shows : lib.movies).filter(e => e.key !== it.key && e.tmdb_id && sim.has(String(e.tmdb_id))).slice(0, 12);
  if (like.length) box.append(h('h3', {}, 'Dans ta bibliothèque aussi'),
    h('div', { class: 'minis' }, ...like.map(e => h('button', { class: 'mini', title: e.title, onclick: () => openCard(e) }, art(e, 1)))));
  return box;
}

/* ===== Images personnelles ===== */
async function sendForm(url, fields, file) {
  const fd = new FormData();
  for (const [k, v] of Object.entries(fields)) fd.append(k, v);
  fd.append('file', file);
  const r = await fetch(url, { method: 'POST', body: fd }).catch(() => null);
  if (!r || !r.ok) { toast((await r?.json().catch(() => null))?.error || 'Image refusée.'); return false; }
  toast('Image enregistrée.');
  return true;
}
const sendArt = (fields, file) => sendForm('/api/art', fields, file);
async function removeArt(fields) { if (await send('/api/art/remove', fields)) toast('Image d’origine rétablie.'); }

/* ===== Ouvrir dans un lecteur externe ===== */
async function openExt(id, app) {
  const { k } = await J('/api/link/' + id), u = `${location.host}/stream/${id}?k=${k}`, full = `${location.protocol}//${u}`;
  const intent = (pkg, fb) => `intent://${u}#Intent;scheme=${location.protocol.slice(0, -1)};${pkg ? 'package=' + pkg + ';' : ''}type=video/*;${fb ? 'S.browser_fallback_url=' + encodeURIComponent(full) + ';' : ''}end`;
  if (app === 'copy') {
    const t = h('textarea'); t.value = full; $('#panel').append(t); t.select(); document.execCommand('copy'); t.remove();
    return 'Lien copié (valable 6 h). Dans ton lecteur, ouvre « Flux réseau » et colle-le.';
  }
  if (app === 'vlc') location.href = ANDROID ? intent('org.videolan.vlc') : 'vlc-x-callback://x-callback-url/stream?url=' + encodeURIComponent(full);
  else if (app === 'mx') location.href = intent('com.mxtech.videoplayer.ad');
  else if (app === 'any') location.href = intent('', true);
  else window.open(full, '_blank');
  return '';
}
function extMenu(id) {
  const msg = h('p', { class: 'small' }), item = (label, app) => h('button', { class: 'btn', onclick: async () => { msg.textContent = await openExt(id, app); } }, label);
  return h('div', {}, h('div', { class: 'row' }, MOBILE ? item('VLC', 'vlc') : '', ANDROID ? item('MX Player', 'mx') : '', ANDROID ? item('Autre application…', 'any') : '',
    item('Copier le lien', 'copy'), item('Navigateur', 'web')), msg);
}
