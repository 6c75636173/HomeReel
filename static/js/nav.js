/* Adresses et bouton Retour : liste (0) → fiche (1) → lecteur (2). Et navigation à la télécommande. */
'use strict';

const Nav = {
  pending: false, wanted: null,
  depth: () => history.state?.d || 0,
  enter(d, data = {}) {
    if (this.pending) { this.wanted = [d, data]; return; }   // un retour est en cours : on attend qu'il soit fini
    const cur = this.depth(), state = { d, ...data }, url = data.card ? '#/' + encodeURIComponent(data.card) : '#/';
    if (cur < d) {
      if (d === 2 && cur === 0) history.pushState({ d: 1, card: data.card }, '', url);
      history.pushState(state, '', url);
    } else if (cur === d) history.replaceState(state, '', url);
  },
  leave(to) {
    this.wanted = null;
    const cur = this.depth();
    if (this.pending || cur <= to) return;
    this.pending = true;
    history.go(to - cur);
  },
  init() {
    const m = location.hash.match(/^#\/(.+)/);
    history.replaceState({ d: 0 }, '', location.pathname);
    window.addEventListener('popstate', () => {
      if (this.pending) {
        this.pending = false;
        const w = this.wanted;
        this.wanted = null;
        if (w) this.enter(...w);
        return;
      }
      const s = history.state || {};
      if ((s.d || 0) < 2 && Player.on) Player.close(true);
      if ((s.d || 0) < 1) { if (!$('#ov').hidden) closeP(true); } else if ($('#ov').hidden) openKey(s.card, true);
    });
    try { return m ? decodeURIComponent(m[1]) : ''; } catch (e) { return ''; }
  },
};

/* Mode TV : les flèches vont à l'élément le plus proche dans la direction voulue. */
const isTv = () => document.documentElement.hasAttribute('data-tv');
function setTv(on) {
  document.documentElement.toggleAttribute('data-tv', on);
  store.set('tv', on ? '1' : '0');
  const c = $('#tv');
  if (c) c.checked = on;
}
const FOCUSABLE = 'button:not([disabled]), a[href], input:not([type=file]), select, [tabindex="0"]';
function zone() {
  if (!$('#dlg').hidden) return $('#dlg');
  if (Player.on) return $('#player');
  if ($('#ctx')) return $('#ctx');
  const pop = $$('.more-pop, .pop').find(p => !p.hidden);
  if (pop) return pop;
  if (!$('#ov').hidden) return $('#ov');
  return $('#login').hidden ? $('#app') : $('#login');
}
function moveFocus(dir, root = zone()) {
  const cur = root.contains(document.activeElement) && document.activeElement.matches(FOCUSABLE) ? document.activeElement : null;
  const all = $$(FOCUSABLE, root).filter(e => e !== cur && e.getClientRects().length);
  if (!cur || cur === document.body) { (all.find(e => e.matches('.primary, .card')) || all[0])?.focus(); return true; }
  const a = cur.getBoundingClientRect(), ax = a.left + a.width / 2, ay = a.top + a.height / 2;
  let best = null, score = Infinity;
  for (const e of all) {
    const b = e.getBoundingClientRect(), dx = b.left + b.width / 2 - ax, dy = b.top + b.height / 2 - ay;
    const side = dir === 'ArrowLeft' || dir === 'ArrowRight';
    const along = { ArrowLeft: a.left - b.right, ArrowRight: b.left - a.right, ArrowUp: a.top - b.bottom, ArrowDown: b.top - a.bottom }[dir];
    if (along < -8) continue;
    const overlap = side ? b.top < a.bottom && b.bottom > a.top : b.left < a.right && b.right > a.left;
    if (side && !overlap) continue;   // gauche / droite : on reste sur la même rangée
    const s = Math.max(0, along) + (overlap ? 0 : 2 * Math.abs(side ? dy : dx)) + .15 * Math.abs(side ? dy : dx);
    if (s < score) { score = s; best = e; }
  }
  if (!best) return false;
  best.focus({ preventScroll: true });
  best.scrollIntoView({ block: 'center', inline: 'center', behavior: 'smooth' });
  return true;
}
function goBack() {
  if (!$('#dlg').hidden) $('#dlg-no').click();
  else if ($('#ctx')) $('#ctx').remove();
  else if ($$('.more-pop').some(p => !p.hidden)) $$('.more-pop').forEach(p => { p.hidden = true; });
  else if (POPS.some(s => !$(s).hidden)) closePops();
  else if (Player.on) Player.back();
  else if (!$('#ov').hidden) closeP();
  else if (badge) closeSaga();
  else return false;
  return true;
}
/* Tab reste dans la fenêtre ouverte */
function trapTab(e) {
  if ($('#dlg').hidden && $('#ov').hidden && !Player.on) return;
  const all = $$(FOCUSABLE, zone()).filter(x => x.getClientRects().length);
  if (!all.length) return;
  const i = all.indexOf(document.activeElement);
  if (i === -1 || (e.shiftKey && i === 0) || (!e.shiftKey && i === all.length - 1)) { e.preventDefault(); all[e.shiftKey ? all.length - 1 : 0].focus(); }
}
