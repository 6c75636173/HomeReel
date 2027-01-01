/* Réglages, profils et diagnostic. */
'use strict';

/* ===== Réglages (config.json) ===== */
const ENC = { auto: 'Automatique', cpu: 'Processeur', nvenc: 'Carte NVIDIA (NVENC)', qsv: 'Intel Quick Sync', amf: 'Carte AMD (AMF)', videotoolbox: 'Apple' };
function folderPicker(cb) {   // parcourt les dossiers du PC
  const list = h('div', { class: 'browse' }), where = h('p', { class: 'small' }), box = h('div', { class: 'picker' }, where, list);
  let cur = '';
  const choose = h('button', { class: 'btn primary', onclick: () => { if (cur) { cb(cur); box.remove(); } } }, 'Choisir ce dossier');
  const go = async path => {
    const r = await J('/api/browse?path=' + encodeURIComponent(path));
    if (r.error) { toast(r.error); return; }
    cur = r.path; where.textContent = cur || 'Ce PC'; choose.disabled = !cur;
    list.replaceChildren(...(r.parent !== null ? [h('button', { class: 'menu-item', onclick: () => go(r.parent) }, icon('back'), 'Dossier parent')] : []),
      ...r.dirs.map(d => h('button', { class: 'menu-item', onclick: () => go(d.path) }, icon('folder'), d.name)));
  };
  box.append(h('div', { class: 'row' }, choose, h('button', { class: 'btn', onclick: () => box.remove() }, 'Annuler')));
  go('');
  return box;
}
async function openSettings() {
  closePops();
  if (!ME.local) { openPage('settings', 'Réglages', h('p', { class: 'f-ov' }, 'Les réglages touchent aux dossiers du PC : ouvre HomeReel sur le PC qui l’héberge (http://127.0.0.1) pour les changer.')); return; }
  const [s, dk] = await Promise.all([J('/api/settings'), J('/api/desktop').catch(() => ({}))]);
  if (s.error && !s.folders) { toast(s.error); return; }
  // un dossier de vidéos n'est jamais aussi un dossier de films : le mettre dans une liste le retire de l'autre
  const flat = p => p.replace(/\\/g, '/').replace(/\/+$/, '').toLowerCase() + '/', inside = (p, dir) => flat(p).startsWith(flat(dir));
  const lists = { folders: s.folders.filter(f => !s.video_folders.some(v => inside(f, v))), video_folders: [...s.video_folders] }, draw = {};
  const addFolder = (key, f) => {
    if (key === 'folders' && lists.video_folders.some(v => inside(f, v))) { toast(`« ${f} » est réservé à l’onglet Vidéos. Retire-le d’abord de cette liste.`); return; }
    if (!lists[key].some(x => flat(x) === flat(f))) lists[key].push(f);
    if (key === 'video_folders' && lists.folders.some(x => inside(x, f))) {
      lists.folders = lists.folders.filter(x => !inside(x, f));
      toast(`« ${f} » n’apparaîtra plus dans Films ni dans Séries.`);
    }
    draw.folders(); draw.video_folders();
  };
  const folders = (key, title, help) => {
    const box = h('div', { class: 'folders', 'data-list': key }), hold = h('div');
    draw[key] = () => box.replaceChildren(...lists[key].map((f, i) => h('div', { class: 'folder' }, icon('folder'), h('span', {}, f), s.absent.includes(f) ? h('em', {}, 'introuvable') : '',
      h('button', { class: 'btn round', title: 'Retirer ce dossier', 'aria-label': 'Retirer ' + f, onclick: () => { lists[key].splice(i, 1); draw[key](); } }, icon('close')))));
    draw[key]();
    values.push(() => ({ [key]: lists[key] }));
    return h('section', { class: 'set' }, h('h3', {}, title), h('p', { class: 'small' }, help), box, hold,
      h('button', { class: 'btn', onclick: () => hold.replaceChildren(folderPicker(f => addFolder(key, f))) }, icon('plus'), 'Ajouter un dossier'));
  };
  const values = [];
  const input = (key, type, attrs = {}) => { const i = h('input', { type, value: s[key] ?? '', ...attrs }); values.push(() => ({ [key]: i.value })); return i; };
  const check = (key, text) => { const i = h('input', { type: 'checkbox' }); i.checked = !!s[key]; values.push(() => ({ [key]: i.checked })); return h('label', { class: 'check' }, i, text); };
  const select = (key, opts) => { const i = h('select', {}, ...opts.map(([v, t]) => h('option', { value: v }, t))); i.value = String(s[key]); values.push(() => ({ [key]: i.value })); return i; };
  const tmdb = input('tmdb_api_key', 'password', { placeholder: s.has_tmdb ? 'Clé enregistrée (laisser vide pour la garder)' : 'Colle ta clé ici', autocomplete: 'off' }), tres = h('span', { class: 'small' });
  const saveBtn = h('button', { class: 'btn primary', onclick: async () => {
    const r = await send('/api/settings', Object.assign({}, ...values.map(f => f())));
    if (!r) return;
    toast(r.restart ? 'Enregistré. Relance HomeReel pour changer d’adresse ou de port.' : r.scan ? 'Enregistré : analyse des dossiers en cours.' : 'Réglages enregistrés.');
    closeP(); if (r.scan) setTimeout(poll, 400);
  } }, 'Enregistrer');
  openPage('settings', 'Réglages',
    s.error ? h('p', { class: 'err' }, s.error) : '',
    s.ffmpeg ? '' : h('p', { class: 'err' }, 'ffmpeg n’est pas installé : les formats que le navigateur ne lit pas ne pourront pas être convertis. Dans un terminal : winget install ffmpeg, puis relance HomeReel.'),
    folders('folders', 'Films et séries', 'HomeReel reconnaît tout seul les films et les séries d’après les noms de fichiers.'),
    folders('video_folders', 'Vidéos', 'Clips personnels. Chaque sous-dossier devient une catégorie. Ces dossiers n’apparaissent ni dans Films ni dans Séries.'),
    h('section', { class: 'set' }, h('h3', {}, 'Fiches et affiches'), h('p', { class: 'small' }, 'Clé gratuite sur themoviedb.org : Paramètres, puis API.'),
      h('div', { class: 'row' }, tmdb, h('button', { class: 'btn', onclick: async () => {
        tres.textContent = 'Essai…';
        const r = await post('/api/tmdb-test', { key: tmdb.value }).then(x => x.json());
        tres.textContent = r.ok ? 'La clé fonctionne.' : r.error;
      } }, 'Tester'), tres),
      lab('Clé OpenSubtitles, pour chercher des sous-titres (facultatif)', input('opensubtitles_key', 'password', { placeholder: s.has_subs ? 'Clé enregistrée (laisser vide pour la garder)' : '', autocomplete: 'off' }))),
    dk.active ? h('section', { class: 'set' }, h('h3', {}, 'Application'),
      dk.windows ? (() => { const i = h('input', { type: 'checkbox', onchange: async () => { if (!await send('/api/desktop', { autostart: i.checked })) i.checked = !i.checked; } }); i.checked = dk.autostart; return h('label', { class: 'check' }, i, 'Démarrer avec Windows, sans ouvrir la fenêtre'); })() : '',
      lab('Quand je ferme la fenêtre', select('on_close', [['auto', 'Continuer seulement si la maison y a accès'], ['quit', 'Quitter complètement'], ['tray', 'Continuer près de l’horloge']])),
      dk.memory ? h('p', { class: 'small' }, `Mémoire utilisée : ${dk.memory.server} Mo pour HomeReel, ${dk.memory.window} Mo pour cette fenêtre.`) : '') : '',
    h('section', { class: 'set' }, h('h3', {}, 'Lecture'),
      lab(`Conversion par (utilisé : ${ENC[s.using] || s.using})`, select('encoder', Object.entries(ENC))),
      lab('Conversions en même temps, au maximum', input('max_transcodes', 'number', { min: 1, max: 10 })),
      lab('Lecteur du PC (vide : celui de Windows)', input('vlc_path', 'text', { placeholder: 'C:/Program Files/VideoLAN/VLC/vlc.exe' }))),
    h('section', { class: 'set' }, h('h3', {}, 'Accès et entretien'),
      lab('Qui peut ouvrir HomeReel', select('host', [['127.0.0.1', 'Ce PC seulement'], ['0.0.0.0', 'Tous les appareils de la maison']])),
      lab('Port', input('port', 'number', { min: 1, max: 65535 })), lab('Sauvegardes gardées', input('backups_keep', 'number', { min: 1, max: 100 })),
      check('watch_folders', 'Ajouter tout seul les nouveaux fichiers'), check('open_browser', 'Ouvrir le navigateur au lancement')),
    h('div', { class: 'row sticky' }, saveBtn, h('button', { class: 'btn', onclick: () => closeP() }, 'Annuler')));
}

/* Un dossier « Videos » analysé comme des films : ses clips prennent l'affiche des films du même nom. On propose, une fois, de le réserver à l'onglet Vidéos. */
let askedClips = false;
async function askClips() {
  if (askedClips || !isAdmin() || !ME.local) return;
  askedClips = true;
  const s = await J('/api/settings');
  if (!s.clips || store.get('not-clips') === s.clips) return;
  if (!await dialog({ title: `Réserver « ${s.clips} » à l’onglet Vidéos ?`, ok: 'Oui, seulement dans Vidéos', no: 'Non, ce sont des films',
    text: 'Ce dossier est analysé comme des films et des séries : ses vidéos peuvent prendre l’affiche et le résumé d’un film du même nom.' })) { store.set('not-clips', s.clips); return; }
  if (await send('/api/settings', { folders: s.folders, video_folders: [...s.video_folders, s.clips] })) { toast('C’est fait : analyse des dossiers en cours.'); setTimeout(poll, 400); }
}

/* ===== Profils ===== */
const COLORS = ['#e5484d', '#d9a441', '#3f9d6b', '#3b7dd8', '#8b5cf6', '#d6569b', '#64748b'];
function face(p, cls = 'av') {
  const e = h('span', { class: cls }, p.avatar ? h('img', { src: '/avatar/' + p.avatar, alt: '' }) : (p.name || '?')[0].toUpperCase());
  if (p.color && !p.avatar) { e.style.background = p.color; e.style.color = '#fff'; }
  return e;
}
async function openMe() {
  const old = h('input', { type: 'password', placeholder: 'Code actuel', autocomplete: 'off' }), pin = h('input', { type: 'password', placeholder: 'Nouveau code (vide : aucun)', autocomplete: 'off' });
  const done = async () => { ME = await J('/api/me'); showMe(); openMe(); };
  openPage('me', 'Mon profil', h('div', { class: 'row' }, face(ME, 'av big'), h('div', {},
    h('button', { class: 'btn', onclick: () => chooseImage(async f => { if (await sendForm('/api/avatar', {}, f)) done(); }) }, icon('image'), 'Choisir une photo'),
    ME.avatar ? h('button', { class: 'btn ghost', onclick: async () => { await send('/api/avatar'); done(); } }, 'Retirer la photo') : '')),
  h('h3', {}, 'Couleur'), h('div', { class: 'row' }, ...COLORS.map(c => h('button', { class: 'dotc' + (ME.color === c ? ' on' : ''), style: 'background:' + c, 'aria-label': 'Couleur ' + c, onclick: async () => { if (await send('/api/prefs', { color: c })) done(); } }))),
  h('h3', {}, 'Code'), h('div', { class: 'row' }, ME.pin ? old : '', pin, h('button', { class: 'btn', onclick: async () => { if (await send('/api/prefs', { pin: pin.value, old: old.value })) { toast(pin.value ? 'Code enregistré.' : 'Code retiré.'); done(); } } }, 'Enregistrer')),
  ME.role === 'child' ? '' : h('p', {}, h('button', { class: 'link', onclick: async () => {
    if (await dialog({ title: `Supprimer « ${ME.name} » ?`, text: 'Sa progression et ses « vus » seront perdus. Les films ne sont pas touchés.', ok: 'Supprimer' }) && await send('/api/profiles/' + ME.id, null, 'DELETE')) { closeP(); showLogin(); }
  } }, 'Supprimer mon profil')));
}
async function openProfiles() {
  const ps = await J('/api/profiles');
  const line = p => {
    const role = h('select', { 'aria-label': 'Rôle de ' + p.name }, ...[['admin', 'Administrateur'], ['user', 'Utilisateur'], ['child', 'Enfant']].map(([v, t]) => h('option', { value: v }, t)));
    const age = h('select', { 'aria-label': 'Âge limite de ' + p.name }, ...[[0, 'Tous publics'], [10, 'Jusqu’à 10 ans'], [12, 'Jusqu’à 12 ans'], [16, 'Jusqu’à 16 ans']].map(([v, t]) => h('option', { value: v }, t)));
    role.value = p.role; age.value = String(p.max_age ?? 10); age.hidden = p.role !== 'child';
    const put = async () => { if (await send('/api/profiles/' + p.id, { role: role.value, max_age: +age.value })) toast('Profil mis à jour.'); if (p.id === ME.id) { ME = await J('/api/me'); showMe(); } ME.role === 'admin' ? openProfiles() : closeP(); };
    role.onchange = put; age.onchange = put;
    return h('div', { class: 'folder' }, face(p, 'avatar'), h('span', {}, p.name, p.pin ? icon('lock') : ''), role, age,
      p.id === ME.id ? '' : h('button', { class: 'btn round', title: 'Supprimer ce profil', 'aria-label': 'Supprimer ' + p.name, onclick: async () => {
        if (await dialog({ title: `Supprimer « ${p.name} » ?`, text: 'Sa progression et ses « vus » seront perdus.', ok: 'Supprimer' }) && await send('/api/profiles/' + p.id, null, 'DELETE')) openProfiles();
      } }, icon('close')));
  };
  const open = ps.some(p => p.role === 'child') && ps.some(p => p.role !== 'child' && !p.pin);
  openPage('profiles', 'Profils', h('p', { class: 'f-ov' }, 'Un administrateur gère la bibliothèque. Un utilisateur regarde et garde sa progression. Un enfant ne voit que les titres autorisés pour son âge ; ceux dont l’âge est inconnu lui sont cachés.'),
    open ? h('p', { class: 'err' }, 'Un profil adulte n’a pas de code : un enfant peut l’ouvrir. Ajoute-lui un code dans « Mon profil ».') : '', ...ps.map(line), h('p', { class: 'small' }, 'Pour ajouter un profil : menu, « Changer de profil », depuis le PC.'));
}

/* ===== Diagnostic ===== */
const override = async (path, kind) => { if (await send('/api/override', { path, kind })) { closeP(); poll(); } };
async function openDiag() {
  closePops();
  const d = await J('/api/diagnostic'), R = d.report, row = t => h('div', { class: 'dg' }, t);
  const sec = (t, l, n) => [h('h3', {}, `${t} (${n})`), ...(n ? l : [row('Rien à signaler.')])];
  const un = d.unmatched.slice(0, 100).map(f => h('div', { class: 'dg' }, `${f.title} · ${f.path}`, h('div', { class: 'row' },
    h('button', { class: 'btn', onclick: () => openKey(f.key) }, 'Fiche'),
    h('button', { class: 'btn', onclick: () => override(f.path, 'movie') }, 'C’est un film'),
    h('button', { class: 'btn', onclick: () => override(f.path, 'tv') }, 'C’est une série'))));
  openPage('diag', 'Diagnostic', row(`${plural(d.total, 'fichier')} reconnus · dernier scan : ${R.at || '—'}`),
    ...sec('Dossiers introuvables (disque débranché ? la bibliothèque est conservée)', (R.missing || []).map(row), (R.missing || []).length),
    ...sec('Erreurs de scan', R.errors.map(e => row(`${e.path} : ${e.error}`)), R.errors.length),
    ...sec('Formats ignorés (.vob, .rmvb…)', R.skipped.map(row), R.skipped.length),
    ...sec('Même film en plusieurs fichiers (regroupés en versions)', d.duplicates.map(x => row(`${x.title} : ${x.paths.join(' | ')}`)), d.duplicates.length),
    ...sec('Fichiers différents sur la même fiche TMDB (souvent une mauvaise reconnaissance)', d.same_card.map(g => h('div', { class: 'dg' }, g.title,
      ...g.files.map(f => h('div', { class: 'dg' }, f.path + ' ', h('button', { class: 'btn', onclick: () => openKey(f.key) }, 'Corriger'))))), d.same_card.length),
    ...sec('Non reconnus sur TMDB', un, d.unmatched.length));
}
