/* Onglet Vidéos : catégories et clips. */
'use strict';

const catLabel = n => n === '*' ? 'Toutes les vidéos' : n === '' ? 'Sans catégorie' : n;
const videoCover = v => v.thumb ? imgUrl(v.thumb, 1) : '/vthumb/' + v.item_id;
function withFallback(img, label) { img.onerror = () => img.replaceWith(h('div', { class: 'fb' }, label)); return img; }
function videoCard(v) {
  const b = h('button', { class: 'vcard', title: v.title },
    withFallback(h('img', { src: videoCover(v), alt: '', loading: 'lazy', decoding: 'async' }), ''), h('span', { class: 't' }, v.title));
  if (v.dur) b.append(h('span', { class: 'dur' }, fmt(v.dur)));
  if (v.seen) b.append(h('span', { class: 'ok' }, icon('check')));
  b.onclick = () => openCard(v);
  return b;
}
function catTile(c) {
  const src = c.cover ? imgUrl(c.cover, 480) : c.thumb_id ? '/vthumb/' + c.thumb_id : null;
  const b = h('button', { class: 'ctile', title: catLabel(c.name) },
    src ? withFallback(h('img', { src, alt: '', loading: 'lazy', decoding: 'async' }), '') : h('div', { class: 'fb' }),
    h('span', { class: 't' }, catLabel(c.name), h('small', {}, plural(c.count, 'vidéo'))));
  b.onclick = () => { vcat = c.name; render(); };
  return b;
}
async function createCat() {
  const name = await dialog({ title: 'Nouvelle catégorie', text: 'Par exemple « Garry’s Mod » ou « Minecraft ».', input: '', ok: 'Créer' });
  if (name && await send('/api/cats', { name })) await load();
}
function renderVideos() {
  for (const s of ['#hero', '#rails', '#chips', '#bulk', '#all-t']) $(s).hidden = true;
  $('#filters-dot').hidden = true;
  if (gridObserver) { gridObserver.disconnect(); gridObserver = null; }
  const q = $('#q').value.trim(), g = $('#grid'), top = $('#vbar'), admin = isAdmin();
  g.className = 'grid vgrid'; g.replaceChildren(); top.replaceChildren(); top.hidden = false;
  const empty = t => g.append(h('p', { class: 'empty' }, t));
  if (q) {
    const list = lib.videos.filter(v => match(v, q));
    top.append(h('h2', { class: 'sec2' }, `${plural(list.length, 'vidéo')} trouvée${list.length > 1 ? 's' : ''}`));
    if (!list.length) empty('Aucun résultat.');
    list.forEach(v => g.append(videoCard(v)));
    return;
  }
  if (vcat === null) {
    top.append(h('h2', { class: 'sec2' }, 'Vidéos'), ...(admin ? [h('button', { class: 'btn', onclick: createCat }, icon('plus'), 'Nouvelle catégorie')] : []));
    if (!lib.videos.length && !lib.cats.length) {
      empty(admin ? 'Aucune vidéo pour l’instant. Ajoute un dossier de vidéos dans les réglages : chaque sous-dossier devient une catégorie.' : 'Aucune vidéo pour l’instant.');
      if (admin && ME.local) g.append(h('button', { class: 'btn primary fit', onclick: openSettings }, 'Ouvrir les réglages'));
      return;
    }
    g.append(catTile({ name: '*', count: lib.videos.length, thumb_id: lib.videos[0]?.item_id, cover: null }));
    lib.cats.forEach(c => g.append(catTile(c)));
    return;
  }
  const cinfo = lib.cats.find(c => c.name === vcat), list = vcat === '*' ? lib.videos : lib.videos.filter(v => v.category === vcat);
  top.append(h('button', { class: 'btn ghost', onclick: () => { vcat = null; render(); } }, icon('back'), 'Catégories'), h('h2', { class: 'sec2' }, catLabel(vcat)));
  if (cinfo && admin) {
    top.append(moreMenu([
      [cinfo.cover ? 'Changer l’image' : 'Choisir une image', () => chooseImage(async f => { if (await sendArt({ kind: 'cat', key: vcat }, f)) load(); })],
      cinfo.cover ? ['Rétablir l’image d’origine', async () => { await removeArt({ kind: 'cat', key: vcat }); load(); }] : null,
      cinfo.manual ? ['Renommer', async () => {
        const n = await dialog({ title: 'Renommer la catégorie', input: vcat, ok: 'Renommer' });
        if (!n || n === vcat || !await send('/api/cats/rename', { name: vcat, new: n })) return;
        vcat = n; load();
      }] : null,
      cinfo.manual ? ['Supprimer', async () => {
        if (!await dialog({ title: `Supprimer « ${vcat} » ?`, text: 'Les vidéos reviennent dans leur catégorie d’origine ou dans « Sans catégorie ». Aucun fichier n’est supprimé.', ok: 'Supprimer' })) return;
        if (await send('/api/cats/delete', { name: vcat })) { vcat = null; load(); }
      }] : null], 'Modifier la catégorie'));
  }
  if (!list.length) empty('Aucune vidéo dans cette catégorie : ouvre une vidéo et choisis cette catégorie dans sa fiche.');
  list.forEach(v => g.append(videoCard(v)));
}
function videoTools(it) {
  if (!isAdmin()) return h('div', { class: 'f-file' }, it.label || '');
  const sel = h('select', { title: 'Catégorie' }, h('option', { value: '' }, 'Sans catégorie'),
    ...lib.cats.filter(c => c.name).map(c => h('option', { value: c.name }, c.name)), h('option', { value: '__new' }, '＋ Nouvelle catégorie…'));
  sel.value = it.category || '';
  sel.onchange = async () => {
    let v = sel.value;
    if (v === '__new') {
      v = await dialog({ title: 'Nouvelle catégorie', input: '', ok: 'Créer' });
      if (!v || !await send('/api/cats', { name: v })) { sel.value = it.category || ''; return; }
    }
    if (await send('/api/video/category', { key: it.key, category: v })) { toast('Catégorie enregistrée.'); refreshCard(); }
  };
  const kid = h('select', { title: 'Âge conseillé' }, ...[['', 'Cachée aux enfants'], [0, 'Tous publics'], [10, 'Dès 10 ans'], [12, 'Dès 12 ans'], [16, 'Dès 16 ans']].map(([x, t]) => h('option', { value: x }, t)));
  kid.value = String(it.age_manual ?? '');
  kid.onchange = async () => { if (await send('/api/age', { key: it.key, age: kid.value })) toast('Âge enregistré.'); };
  const row = h('div', { class: 'row' }, h('label', { class: 'inline' }, 'Catégorie', sel), h('label', { class: 'inline' }, 'Âge', kid),
    h('button', { class: 'btn ghost', onclick: () => chooseImage(async f => { if (await sendArt({ kind: 'vthumb', key: it.key }, f)) refreshCard(); }) }, 'Changer la miniature'));
  if (it.thumb) row.append(h('button', { class: 'btn ghost', onclick: async () => { await removeArt({ kind: 'vthumb', key: it.key }); refreshCard(); } }, 'Miniature d’origine'));
  return row;
}
