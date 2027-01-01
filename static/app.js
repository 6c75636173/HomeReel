/* HomeReel — démarrage : thèmes, connexion, chargement, raccourcis. Le reste de l'interface est dans static/js/. */
'use strict';

/* ================= Thèmes ================= */
const THEMES = [
  { id: 'cinema', name: 'Nuit de cinéma', sw: ['#0d0d10', '#e5484d', '#e8e6e1'] },
  { id: 'salle', name: 'Salle de projection', sw: ['#1a1016', '#d9a441', '#f1e6d2'] },
  { id: 'verre', name: 'Verre dépoli', sw: ['#14161a', '#7aa2ff', '#eceff4'] },
  { id: 'jour', name: 'Grand jour', sw: ['#eef1f0', '#0f7a6c', '#16211f'] },
];
function setTheme(id) {
  const t = THEMES.find(x => x.id === id) || THEMES[0];
  document.documentElement.dataset.theme = t.id;
  store.set('theme', t.id);
  $$('.theme-opt').forEach(b => { b.classList.toggle('on', b.dataset.t === t.id); b.setAttribute('aria-pressed', String(b.dataset.t === t.id)); });
  const meta = $('meta[name="theme-color"]');
  if (meta) meta.content = t.sw[0];
}
function buildThemes() {
  $('#themes').replaceChildren(...THEMES.map(t => h('button', { class: 'theme-opt', 'data-t': t.id, onclick: () => setTheme(t.id) },
    h('span', { class: 'sw' }, ...t.sw.map(c => h('i', { style: 'background:' + c }))), t.name)));
  setTheme(document.documentElement.dataset.theme);
}

/* ================= Profils et connexion ================= */
let first = true;
async function showLogin() {
  closeP(); closePops(); $('#app').hidden = true;
  const L = $('#login');
  L.hidden = false; ready = false;
  const ps = await fetch('/api/profiles').then(r => r.json()), box = h('div', { class: 'profiles' }), form = h('form', { class: 'row' }), msg = h('p', { class: 'err', role: 'alert' });
  const fail = async r => { const e = await r.json(); msg.textContent = e.error === 'auth' ? 'Un profil se crée depuis le PC qui héberge HomeReel.' : e.error; };
  const enter = async (p, pin) => { const r = await post('/api/login', { id: p.id, pin }); r.ok ? go() : fail(r); };
  const ask = (fn, ...kids) => { form.replaceChildren(...kids); form.onsubmit = e => { e.preventDefault(); fn(); }; kids[0].focus(); };
  for (const p of ps) {
    const b = h('button', { class: 'prof' }, face(p), h('span', {}, p.name, p.pin ? icon('lock') : ''));
    b.onclick = () => {
      if (!p.pin) { enter(p, ''); return; }
      const i = h('input', { type: 'password', placeholder: 'Code de ' + p.name, autocomplete: 'off', 'aria-label': 'Code de ' + p.name });
      ask(() => enter(p, i.value), i, h('button', { class: 'btn primary', type: 'submit' }, 'Entrer'));
    };
    box.append(b);
  }
  const add = h('button', { class: 'prof' }, h('span', { class: 'av' }, icon('plus')), h('span', {}, 'Ajouter un profil'));
  add.onclick = () => {
    const n = h('input', { type: 'text', placeholder: 'Nom', maxlength: 24 }), c = h('input', { type: 'password', placeholder: 'Code (facultatif)', autocomplete: 'off' });
    ask(async () => { const r = await post('/api/profiles', { name: n.value, pin: c.value }); if (!r.ok) fail(r); else (await fetch('/api/me').then(x => x.json())) ? go() : showLogin(); },
      n, c, h('button', { class: 'btn primary', type: 'submit' }, 'Créer'));
  };
  box.append(add);
  if (APP && first && ps.length === 1 && !ps[0].pin) { first = false; enter(ps[0], ''); return; }   // un seul profil sans code : on entre directement
  first = false;
  L.replaceChildren(h('h1', {}, 'Home', h('span', {}, 'Reel')), h('h2', {}, 'Qui regarde ?'), box, form, msg);
  if (isTv()) $('.prof', L).focus();
}
const go = async () => { const me = await fetch('/api/me').then(r => r.json()); me ? startApp(me) : showLogin(); };
function showMe() {
  $('#who').textContent = ME.name;
  const a = $('#avatar-btn');
  a.replaceChildren(ME.avatar ? h('img', { src: '/avatar/' + ME.avatar, alt: '' }) : (ME.name || '?')[0].toUpperCase());
  a.style.background = ME.color && !ME.avatar ? ME.color : ''; a.style.color = ME.color && !ME.avatar ? '#fff' : '';
  $$('[data-admin]').forEach(e => { e.hidden = !isAdmin(); });
}
async function startApp(me) {
  ME = me;
  $('#login').hidden = true; $('#app').hidden = false;
  $('#lang').value = me.lang || 'fre';
  showMe(); closePops(); skeleton();
  await load();
  if (deep) { openKey(deep); deep = ''; }
  poll();
  askClips().catch(() => {});   // serveur arrêté : tant pis, la question reviendra
}

/* ================= Chargement et état du scan ================= */
async function load() {
  lib = await J('/api/library?lite=1');
  idx = {};
  for (const x of [...lib.movies, ...lib.videos]) reindex(x);
  if (current?.versions || current?.seasons) reindex(current);
  ready = true;
  render();
}
function setStatus(s) {
  $('#st').textContent = s.msg; $('#menu-status').textContent = s.msg;
  $('#scanbar').hidden = !s.running && !/erreur|manquante|refus/i.test(s.msg || '');
}
let pollTick = 0, polling = false, rev = null;
async function poll() {
  if (polling) return;
  polling = true;
  try {
    let moved = false;
    for (;;) {
      const s = await J('/api/status');
      setStatus(s);
      moved = rev !== null && s.rev !== rev;   // des titres sont arrivés ou partis : on l'affiche tout de suite
      rev = s.rev;
      if (!s.running) break;
      if (pollTick++ % 8 === 7 || moved) await load();
      await new Promise(r => setTimeout(r, 1500));
    }
    if (pollTick || moved) await load();
  } catch (e) { /* serveur arrêté ou déconnexion : on réessaiera */ }
  pollTick = 0; polling = false;
}

/* ================= Branchements ================= */
function selectTab(t) {
  tab = t; badge = ''; vcat = null;
  $$('.tabs button').forEach(x => { const on = x.id === 't-' + t; x.classList.toggle('on', on); x.setAttribute('aria-current', on ? 'page' : 'false'); });
}
function wire() {
  $$('[data-i]').forEach(e => e.prepend(icon(e.dataset.i)));
  $$('.tabs button').forEach(b => { b.onclick = () => { selectTab(b.id.slice(2)); render(); try { window.scrollTo(0, 0); } catch (e) { /* rien */ } }; });
  $('#q').oninput = debounce(render, 140);
  for (const s of ['#genre', '#sort', '#lf', '#uf']) $(s).oninput = render;
  $('#search-btn').onclick = () => { $('.top').classList.toggle('searching'); $('#q').focus(); };
  $('#filters-btn').onclick = () => togglePop('#filters');
  $('#avatar-btn').onclick = () => togglePop('#menu');
  $('#scan').onclick = async () => { closePops(); if (await send('/api/scan')) { toast('Analyse des dossiers en cours.'); setTimeout(poll, 300); } };
  $('#diag').onclick = openDiag; $('#settings').onclick = openSettings; $('#people').onclick = openProfiles; $('#mine').onclick = openMe;
  $('#logout').onclick = async () => { await post('/api/logout'); showLogin(); };
  $('#lang').onchange = async () => { ME.lang = $('#lang').value; await send('/api/prefs', { lang: ME.lang }); render(); };
  $('#quit').hidden = !APP;
  $('#quit').onclick = async () => { if (await send('/api/desktop/quit')) document.body.replaceChildren(h('p', { class: 'bye' }, 'HomeReel est fermé.')); };
  $('#tv').onchange = () => setTv($('#tv').checked);
  $('#close').onclick = () => closeP();
  $('#ov').onclick = e => { if (e.target.id === 'ov') closeP(); };
  document.addEventListener('click', e => {
    if (!e.target.closest('.pop, #filters-btn, #avatar-btn')) POPS.forEach(s => { $(s).hidden = true; });
    if (!e.target.closest('.more')) $$('.more-pop').forEach(p => { p.hidden = true; });
    if (!e.target.closest('#ctx')) $('#ctx')?.remove();
  });
  document.addEventListener('keydown', e => {
    const field = ['INPUT', 'SELECT', 'TEXTAREA'].includes(e.target.tagName);
    if (e.key === 'Escape' || e.key === 'GoBack' || e.key === 'BrowserBack' || (e.key === 'Backspace' && isTv() && !field)) { if (goBack()) e.preventDefault(); }
    else if (e.key === 'Tab') trapTab(e);
    else if (e.ctrlKey && !e.altKey && !$('#app').hidden && !Player.on && ['f', ',', '1', '2', '3'].includes(e.key) && (APP || e.key === 'f')) {   // raccourcis de bureau
      if (e.key === ',' && !isAdmin()) return;
      e.preventDefault();
      if (e.key === ',') { openSettings(); return; }
      closeP();
      if (e.key === 'f') { $('.top').classList.add('searching'); $('#q').focus(); $('#q').select(); } else { selectTab(['movies', 'shows', 'videos'][e.key - 1]); render(); }
    } else if (/^Arrow/.test(e.key) && !isTv() && !Player.on && e.target.matches('.card, .wide, .vcard, .ctile, #ctx *') && moveFocus(e.key)) e.preventDefault();
    else if (e.key === '/' && !field && $('#ov').hidden && !$('#app').hidden) { e.preventDefault(); $('.top').classList.add('searching'); $('#q').focus(); }
    else if (isTv() && /^Arrow/.test(e.key) && !(field && (/^Arrow(Left|Right)$/.test(e.key) || e.target.tagName === 'SELECT')) && moveFocus(e.key)) e.preventDefault();
  });
  // de retour sur la page (téléphone rallumé, autre appareil utilisé entre-temps) : on rafraîchit
  let away = 0, idleT = 0;
  document.addEventListener('visibilitychange', () => {
    clearTimeout(idleT);
    if (document.hidden) { away = Date.now(); idleT = setTimeout(() => { if (!Player.on) park(); }, 30000); return; }
    if (!Player.on) unpark();
    if (away && Date.now() - away > 60000 && ready && !Player.on) load().catch(() => {});
  });
}

let deep = Nav.init();
buildThemes();
wire();
setTv(store.get('tv') === null ? /\b(TV|SmartTV|BRAVIA|AFT[A-Z])\b|GoogleTV|Web0S|Tizen.*TV/i.test(navigator.userAgent) : store.get('tv') === '1');
go();
