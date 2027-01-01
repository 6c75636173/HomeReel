/* HomeReel — outils communs. Aucun framework, aucun CDN ; les fichiers se partagent leurs fonctions, dans l'ordre d'index.html. */
'use strict';

const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const h = (tag, attrs = {}, ...kids) => {
  const e = document.createElement(tag);
  for (const [n, v] of Object.entries(attrs)) {
    if (v === null || v === undefined || v === false) continue;
    if (n.startsWith('on')) e.addEventListener(n.slice(2), v);
    else if (n === 'class') e.className = v;
    else e.setAttribute(n, v === true ? '' : v);
  }
  e.append(...kids.flat().filter(k => k !== null && k !== undefined && k !== false && k !== ''));
  return e;
};

/* Icônes : tracés simples de 24 × 24, à la couleur du texte. */
const ICONS = {
  play: '<path d="M7 4.500l12 7.500-12 7.500z" fill="currentColor"/>', pause: '<path d="M8 5v14M16 5v14" stroke-width="3.500"/>',
  back: '<path d="M15 5l-7 7 7 7"/>', close: '<path d="M6 6l12 12M18 6L6 18"/>', check: '<path d="M5 12.500l4.500 4.500L19 7.500"/>',
  more: '<g fill="currentColor" stroke="none"><circle cx="5" cy="12" r="2"/><circle cx="12" cy="12" r="2"/><circle cx="19" cy="12" r="2"/></g>',
  search: '<circle cx="11" cy="11" r="6.500"/><path d="M20 20l-4.300-4.300"/>', filter: '<path d="M4 7h16M7 12h10M10 17h4"/>',
  film: '<rect x="4" y="5" width="16" height="14" rx="2"/><path d="M8 5v14M16 5v14M4 12h16"/>', tv: '<rect x="3" y="6" width="18" height="12" rx="2"/><path d="M9 21h6"/>',
  video: '<rect x="3" y="6" width="12" height="12" rx="2"/><path d="M15 11l6-3.500v9L15 13"/>', next: '<path d="M6 5l9 7-9 7z" fill="currentColor"/><path d="M18.500 5v14"/>',
  rew: '<path d="M4.500 9A8.500 8.500 0 1 1 4 14M4 4.500V9h4.500"/>', fwd: '<path d="M19.500 9A8.500 8.500 0 1 0 20 14M20 4.500V9h-4.500"/>',
  vol: '<path d="M4 9.500v5h3.500L12 19V5L7.500 9.500z" fill="currentColor"/><path d="M15.500 9a4.200 4.200 0 0 1 0 6M18 6.500a8 8 0 0 1 0 11"/>',
  mute: '<path d="M4 9.500v5h3.500L12 19V5L7.500 9.500z" fill="currentColor"/><path d="M16 9.500l5 5M21 9.500l-5 5"/>',
  gear: '<path d="M4 7h9M19 7h1M4 17h1M11 17h9"/><circle cx="16" cy="7" r="2.800"/><circle cx="8" cy="17" r="2.800"/>',
  full: '<path d="M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5"/>', pip: '<rect x="3" y="5" width="18" height="14" rx="2"/><rect x="12" y="11.500" width="6.500" height="5" rx="1" fill="currentColor"/>',
  image: '<rect x="4" y="5" width="16" height="14" rx="2"/><circle cx="9" cy="10" r="1.500"/><path d="M5 17l5-4 3 2.500 3-3 4 4"/>', undo: '<path d="M8 5L4 9l4 4M4 9h10a6 6 0 0 1 0 12h-3"/>',
  lock: '<rect x="6" y="11" width="12" height="9" rx="2"/><path d="M9 11V8a3 3 0 0 1 6 0v3"/>', plus: '<path d="M12 5v14M5 12h14"/>', folder: '<path d="M3.500 7a2 2 0 0 1 2-2H10l2 2.500h6.500a2 2 0 0 1 2 2V17a2 2 0 0 1-2 2h-13a2 2 0 0 1-2-2z"/>',
  star: '<path d="M12 4l2.500 5.200 5.700.8-4.100 4 1 5.700L12 17l-5.100 2.700 1-5.700-4.100-4 5.700-.8z" fill="currentColor"/>',
};
const icon = (name, cls = '') => {
  const s = document.createElement('span');
  s.className = 'i ' + cls; s.setAttribute('aria-hidden', 'true');
  s.innerHTML = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${ICONS[name]}</svg>`;
  return s;
};

const store = {   // préférences propres à cet appareil
  get(k, d = null) { try { return localStorage.getItem('hr-' + k) ?? d; } catch (e) { return d; } },
  set(k, v) { try { localStorage.setItem('hr-' + k, v); } catch (e) { /* stockage indisponible */ } },
};
const J = (url, opt) => fetch(url, opt).then(r => { if (r.status === 401) { showLogin(); throw new Error('auth'); } return r.json(); });
const post = (url, body, extra = {}) => fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body || {}), ...extra });
/* Envoie, et affiche l'explication du serveur en cas de refus. Renvoie la réponse, ou null. */
async function send(url, body, method = 'POST') {
  let r;
  try { r = method === 'POST' ? await post(url, body) : await fetch(url, { method }); } catch (e) { toast('HomeReel ne répond pas. Est-il toujours lancé sur le PC ?'); return null; }
  if (r.status === 401) { showLogin(); return null; }
  const d = await r.json().catch(() => ({}));
  if (!r.ok) { toast(d.error || 'Action refusée.'); return null; }
  return d;
}
const fmt = s => {
  s = Math.max(0, Math.floor(s || 0));
  const hh = Math.floor(s / 3600), m = Math.floor(s % 3600 / 60), x = s % 60, p = n => String(n).padStart(2, '0');
  return (hh ? hh + ':' + p(m) : m) + ':' + p(x);
};
const norm = s => (s || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim();
const debounce = (fn, ms) => { let t; return (...args) => { clearTimeout(t); t = setTimeout(() => fn(...args), ms); }; };
const runtimeText = m => !m ? '' : m < 60 ? `${m} min` : `${Math.floor(m / 60)} h ${String(m % 60).padStart(2, '0')}`;
function store0(k) { try { return sessionStorage.getItem('hr-' + k); } catch (e) { return null; } }
const plural = (n, w) => `${n} ${w}${n > 1 ? 's' : ''}`;
const ANDROID = /Android/i.test(navigator.userAgent), MOBILE = ANDROID || /iPhone|iPad/i.test(navigator.userAgent);
const SMALL = window.devicePixelRatio > 1.25 ? 300 : 200;   // une affiche deux fois trop grande coûte quatre fois trop de mémoire
const imgUrl = (name, w) => (name.startsWith('custom/') ? '/' + name : '/poster/' + name) + (w ? '?w=' + (w === 1 ? SMALL : w) : '');
const APP = new URLSearchParams(location.search).has('app') || store0('app') === '1';   // fenêtre de l'application de bureau
if (APP) { try { sessionStorage.setItem('hr-app', '1'); } catch (e) { /* tant pis */ } document.documentElement.setAttribute('data-app', ''); }
const cssUrl = u => `url("${u.replace(/["\\\n]/g, encodeURIComponent)}")`;
const art = (it, small) => it.poster
  ? h('img', { src: imgUrl(it.poster, small), alt: it.title, loading: 'lazy', decoding: 'async' })
  : h('div', { class: 'fb' }, it.title);
const lab = (text, el) => { const l = h('label', {}, text, el); l.hidden = !!el.hidden; return l; };
const isAdmin = () => ME.role === 'admin';

function toast(msg) {
  const t = $('#toast');
  t.textContent = msg; t.hidden = false;
  clearTimeout(toast.t); toast.t = setTimeout(() => { t.hidden = true; }, 3600);
}
function dialog({ title, text = '', input = null, ok = 'Valider', no = 'Annuler' }) {   // boîte de saisie ou de confirmation
  return new Promise(resolve => {
    const dlg = $('#dlg'), form = $('#dlg-form'), inp = $('#dlg-in'), before = document.activeElement;
    $('#dlg-t').textContent = title; $('#dlg-x').textContent = text; $('#dlg-x').hidden = !text;
    inp.hidden = input === null; inp.value = input ?? ''; $('#dlg-ok').textContent = ok; $('#dlg-no').textContent = no;
    dlg.hidden = false;
    (input === null ? $('#dlg-ok') : inp).focus();
    const done = v => { dlg.hidden = true; form.onsubmit = null; $('#dlg-no').onclick = null; dlg.onclick = null; before?.focus?.(); resolve(v); };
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
/* Charge un script une seule fois, au moment où il sert */
const scripts = {};
const script = src => scripts[src] || (scripts[src] = new Promise((ok, no) => document.head.append(h('script', { src, onload: ok, onerror: () => { delete scripts[src]; no(); } }))));
/* Menu du clic droit : items = [libellé, action] */
function contextMenu(ev, items) {
  ev.preventDefault();
  $$('.more-pop').forEach(p => { p.hidden = true; });
  $('#ctx')?.remove();
  const pop = h('div', { class: 'more-pop', id: 'ctx', role: 'menu' }, ...items.filter(Boolean).map(([t, fn]) => h('button', { class: 'menu-item', role: 'menuitem', onclick: () => { pop.remove(); fn(); } }, t)));
  document.body.append(pop);
  const r = pop.getBoundingClientRect(), b = ev.clientX || ev.clientY ? null : ev.currentTarget.getBoundingClientRect();
  const x = b ? b.left + 20 : ev.clientX, y = b ? b.top + 20 : ev.clientY;
  pop.style.left = Math.max(8, Math.min(x, innerWidth - r.width - 8)) + 'px'; pop.style.top = Math.max(8, Math.min(y, innerHeight - r.height - 8)) + 'px';
  $('button', pop).focus();
}
/* Petit menu « ⋯ » : items = [libellé, action] */
function moreMenu(items, label = 'Plus d’actions') {
  const pop = h('div', { class: 'more-pop', hidden: true, role: 'menu' });
  pop.append(...items.filter(Boolean).map(([t, fn, cls]) => h('button', { class: 'menu-item ' + (cls || ''), role: 'menuitem', onclick: () => { pop.hidden = true; fn(); } }, t)));
  const b = h('button', { class: 'btn round', title: label, 'aria-label': label, 'aria-haspopup': 'true', onclick: e => {
    e.stopPropagation();
    const was = pop.hidden;
    $$('.more-pop').forEach(p => { p.hidden = true; });
    pop.hidden = !was;
    if (was) $('button', pop)?.focus();
  } }, icon('more'));
  return h('div', { class: 'more' }, b, pop);
}
