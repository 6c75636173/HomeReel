/* Lecteur plein cadre : mêmes commandes que le film soit lu tel quel ou converti (HLS) par le PC. */
'use strict';

const SPEEDS = [0.5, 0.75, 1, 1.25, 1.5, 2];
const plays = mime => { const t = `video/mp4; codecs="${mime}"`; return !!mime && (document.createElement('video').canPlayType(t) !== '' || !!window.MediaSource?.isTypeSupported?.(t)); };
const canAudio = a => a.web || ((a.codec === 'ac3' || a.codec === 'eac3')
  && !!document.createElement('video').canPlayType(`audio/mp4; codecs="${a.codec === 'ac3' ? 'ac-3' : 'ec-3'}"`));

const Player = {
  on: false, back() { this.close(); }, close() {},

  async open(it, id, { next = () => null } = {}) {
    if (this.on) this.close(true, true);
    this.on = true;
    const box = $('#player'), e = idx[id], entry = e.entry, show = !!entry;
    park();
    box.hidden = false; box.className = ''; document.body.classList.add('noscroll');
    Nav.enter(2, { card: it.key, play: id });
    box.replaceChildren(h('div', { class: 'pl-wait' }, h('i', { class: 'spin' })));
    let dead = false, hls = null, sid = null, timers = [];
    this.close = () => { dead = true; this.on = false; box.hidden = true; box.replaceChildren(); unpark(); };   // si on quitte pendant le chargement
    this.back = () => { this.close(); Nav.leave(1); };
    const T = await J('/api/tracks/' + id).catch(() => ({ ok: false, ff: true, audio: [], subs: [], dur: 0, default: 0 }));
    if (dead) return;
    if (T.error) { this.close(); Nav.leave(1); toast(T.error); return; }

    /* --- éléments --- */
    const v = h('video', { autoplay: true, playsinline: true }), note = h('p', { class: 'pl-note', role: 'status' });
    const cb = (name, title, fn, cls = '') => h('button', { class: 'cb ' + cls, title, 'aria-label': title, onclick: fn }, icon(name));
    const seek = h('input', { type: 'range', min: 0, max: Math.max(1, Math.floor(T.dur) || 1), step: 1, value: 0, class: 'sk', 'aria-label': 'Position dans la vidéo' });
    const pvImg = h('img', { alt: '' }), pvT = h('span'), pv = h('div', { class: 'pv', hidden: true }, pvImg, pvT);
    const vol = h('input', { type: 'range', min: 0, max: 1, step: .05, value: 1, class: 'vl', title: 'Volume', 'aria-label': 'Volume' });
    const tm = h('span', { class: 'tm' }, '0:00 / 0:00'), busy = h('i', { class: 'spin' }), hud = h('div', { class: 'hud', hidden: true }), cv = h('canvas', { class: 'freeze', hidden: true });
    const skipBtn = h('button', { class: 'btn primary skip', hidden: true }, 'Passer l’intro'), upBtn = h('button', { class: 'btn primary skip', hidden: true }, icon('next'), 'Épisode suivant');
    const pp = cb('pause', 'Lecture / pause (espace)', () => toggle()), mu = cb('vol', 'Couper le son (m)', () => { v.muted = !v.muted; }, 'mute');
    const follow = next(id);

    /* --- réglages --- */
    const opt = (title, ...o) => h('select', { title, 'aria-label': title }, ...o.map(([x, t]) => h('option', { value: x }, t)));
    const aSel = opt('Langue audio', ...T.audio.map(a => [a.n, a.label])), mSel = opt('Mixage', ['original', 'Son d’origine'], ['stereo', 'Stéréo']);
    const sSel = opt('Sous-titres', ['', 'Sans sous-titres'], ...T.subs.map((s, i) => [i, s.label]));
    const srcH = T.video?.h || 0, qSel = opt('Qualité', [0, 'Origine' + (srcH ? ` (${srcH}p)` : '')], ...[1080, 720, 480].filter(x => x < srcH).map(x => [x, x + 'p']));
    const spSel = opt('Vitesse', ...SPEEDS.map(x => [x, x === 1 ? 'Normale' : x + '×']));
    const cs = opt('Taille des sous-titres', [70, 'Petite'], [100, 'Normale'], [140, 'Grande'], [190, 'Très grande']), cbg = opt('Fond des sous-titres', ['1', 'Fond sombre'], ['0', 'Contour seul']);
    let rate = +store.get('speed', 1) || 1;
    spSel.value = String(rate);
    aSel.value = T.ff && T.want_audio != null ? T.want_audio : T.default;
    aSel.hidden = mSel.hidden = !T.audio.length; qSel.hidden = !T.ff || qSel.options.length < 2;
    if (T.want_sub != null) sSel.value = T.want_sub;
    if (MOBILE) mSel.value = 'original';
    if (T.want_audio != null && !T.ff && T.want_audio !== T.default) note.textContent = `Piste en ${T.lang_name} disponible : installe ffmpeg sur le PC pour l’utiliser.`;
    else if (T.missing && T.want_sub == null) note.textContent = `Aucune piste en ${T.lang_name} dans ce fichier.`;
    const cue = () => {
      const size = store.get('subsize', '100'), bg = store.get('subbg', '1') === '1';
      cs.value = size; cbg.value = bg ? '1' : '0';
      $('#cue-style').textContent = `#player video::cue { font-size: ${size}%; ${bg ? 'background: rgba(0,0,0,.7)' : 'background: transparent; text-shadow: 0 0 4px #000, 0 0 4px #000, 1px 1px 2px #000'}; color: #fff }`;
    };
    cue();
    cs.onchange = () => { store.set('subsize', cs.value); cue(); }; cbg.onchange = () => { store.set('subbg', cbg.value); cue(); };

    /* --- état --- */
    let off = 0, mode = 'direct', level = 0, t0 = 0, drag = false, chk = 0, tgt = null, tmr = 0, lastNudge = 0, wasBurn = null, hudT = 0, mark = null, run = 0, retries = 0, hideT = 0, ended = false, pos = 0;
    const abs = () => off + (v.currentTime || 0), total = () => T.dur || (mode === 'direct' && isFinite(v.duration) ? v.duration : 0);
    const flash = msg => { hud.textContent = msg; hud.hidden = false; clearTimeout(hudT); hudT = setTimeout(() => { hud.hidden = true; }, 900); };
    const swap = (b, name) => b.replaceChildren(icon(name));
    const paint = () => { const d = total(), c = drag ? +seek.value : pos; seek.style.setProperty('--p', d ? c / d * 100 + '%' : '0%'); tm.textContent = `${fmt(c)} / ${fmt(d)}`; };
    const ui = () => { if (!drag && tgt === null) seek.value = pos; paint(); };
    const save = (seen = 0) => {
      const d = total();
      if (!d || (!pos && !seen)) return;
      e.pos = seen ? 0 : pos; e.dur = d;
      if (seen || pos / d > .92) e.seen = 1;
      post('/api/progress/' + id, { pos: seen ? d : pos, dur: d, seen }, { keepalive: true }).catch(() => {});
    };
    const burn = () => { const s = T.subs[sSel.value]; return s && s.image ? s.n : null; };
    const canDirect = () => {
      if (!T.ff) return true;
      if (!T.ok) return level === 0;
      const a = T.audio[aSel.value], pic = T.video ? (['h264', 'vp8'].includes(T.video.codec) ? T.vok : plays(T.video.mime)) : T.vok;
      return level === 0 && T.container && pic && burn() === null && !+qSel.value && mSel.value === 'original' && (!a || (+aSel.value === T.default && canAudio(a)));
    };
    const freeze = () => {   // garde la dernière image à l'écran pendant un redémarrage, au lieu d'un écran noir
      try {
        if (!v.videoWidth || !cv.getContext) return;
        cv.width = v.videoWidth; cv.height = v.videoHeight;
        cv.getContext('2d').drawImage(v, 0, 0);
        cv.hidden = false;
      } catch (err) { /* pas d'image figée : l'écran reste noir un instant */ }
    };
    const thaw = () => { cv.hidden = true; busy.hidden = true; };
    const loadSub = async () => {
      const r0 = run;
      v.querySelectorAll('track').forEach(x => x.remove());
      const s = T.subs[sSel.value];
      if (!s || s.image) return;
      const url = s.url + (off ? '?t=' + off : '');
      note.textContent = 'Chargement des sous-titres…';
      const ok = await fetch(url).then(r => r.ok).catch(() => false);
      if (dead || r0 !== run || T.subs[sSel.value] !== s) return;
      note.textContent = ok ? '' : 'Sous-titres indisponibles.';
      if (!ok) return;
      const track = h('track', { kind: 'subtitles', label: s.label, src: url, default: true });
      v.append(track);
      if (track.track) track.track.mode = 'showing';
    };
    const toggle = () => { if (ended) { ended = false; start(0); return; } v.paused ? v.play()?.catch?.(() => {}) : v.pause(); };
    const applyRate = () => { v.defaultPlaybackRate = rate; v.playbackRate = rate; };
    const drop = () => { if (hls) { hls.destroy(); hls = null; } };
    const start = async at => {
      const me = ++run;
      ended = false; count.hidden = true;
      if (v.getAttribute('src') || hls) freeze();
      busy.hidden = false; wasBurn = burn(); pos = at; seek.value = at; paint(); drop();
      if (canDirect()) {
        mode = 'direct'; off = 0;
        v.onloadedmetadata = () => { if (!T.dur && isFinite(v.duration)) seek.max = Math.floor(v.duration); if (at > 1) v.currentTime = at; applyRate(); };
        v.src = '/stream/' + id;
      } else {
        mode = 'hls'; v.pause();
        const r = await post('/api/hls/' + id, { t: at, a: +aSel.value || 0, mix: mSel.value, burn: wasBurn, height: +qSel.value, vc: plays(T.video?.mime), force: level > 1, old: sid }).then(x => x.json()).catch(() => ({ error: 'Le PC ne répond pas.' }));
        if (dead || me !== run) { if (r.sid) post(`/api/hls/${r.sid}/stop`); return; }
        if (r.error) { note.textContent = r.error; thaw(); return; }
        sid = r.sid; off = r.start;
        await script('/static/vendor/hls.light.min.js').catch(() => {});
        if (dead || me !== run) return;
        const rel = Math.max(0, at - off);
        if (window.Hls?.isSupported()) {
          hls = new Hls({ startPosition: rel, maxBufferLength: 24, maxMaxBufferLength: 30, maxBufferSize: 40e6, backBufferLength: 20, liveDurationInfinity: false, enableWorker: false });
          hls.on(Hls.Events.ERROR, (_, d) => { if (d.fatal && me === run) failed(d.type === Hls.ErrorTypes.NETWORK_ERROR); });
          hls.on(Hls.Events.MANIFEST_PARSED, () => v.play()?.catch?.(() => {}));
          v.onloadedmetadata = applyRate;
          hls.loadSource(r.url + '?fast=1'); hls.attachMedia(v);
        } else {
          v.onloadedmetadata = () => { if (Math.abs(v.currentTime - rel) > 1) v.currentTime = rel; applyRate(); };
          v.src = `${r.url}?at=${rel}`;
        }
      }
      applyRate(); loadSub();
      v.play()?.catch?.(err => { if (err?.name === 'NotAllowedError') { thaw(); wake(); } });
    };
    const failed = network => {
      if (dead) return;
      if (network && retries < 3) { retries++; start(pos); return; }   // session expirée (téléphone en veille) : on repart au même endroit
      if (!T.ff) { note.textContent = 'Ce navigateur ne sait pas lire ce fichier. Installe ffmpeg sur le PC, ou ouvre-le dans un lecteur externe.'; thaw(); return; }
      if (level < 2) { level = mode === 'direct' ? 1 : 2; note.textContent = 'Format non lu tel quel : le PC le convertit.'; setTimeout(() => { if (!dead) note.textContent = ''; }, 4000); start(pos); return; }
      note.textContent = 'Lecture impossible ici : ouvre le film dans un lecteur externe (menu ⋯ de la fiche).'; thaw();
    };
    const seekTo = x => {
      x = Math.max(0, Math.min(x, (total() || x) - (total() ? 1 : 0)));
      pos = x; ended = false; count.hidden = true;
      if (mode === 'direct') { v.currentTime = x; ui(); return; }
      const rel = x - off, sk = v.seekable, end = sk?.length ? sk.end(sk.length - 1) : 0;
      if (rel >= Math.max(0, v.currentTime - 110) && rel < end - 2) v.currentTime = rel;   // déjà converti : saut immédiat
      else start(x);
    };

    /* --- intro et épisode suivant --- */
    const introOf = () => (show && (it.intro || T.intro)) || null;
    const marks = () => {
      const I = introOf();
      skipBtn.hidden = !(I && pos >= I.start - .5 && pos < I.end - 1);
      upBtn.hidden = !follow || !total() || total() - pos > 40 || total() < 300 || !count.hidden || !skipBtn.hidden;
    };
    const count = h('div', { class: 'count', hidden: true });
    let left = 0, countT = 0;
    const goNext = () => { if (follow) { save(total() && pos / total() > .85 ? 1 : 0); Player.open(it, follow.item_id, { next }); } };
    const countdown = () => {
      clearInterval(countT); left = 8;
      const n = h('b', {}, '8');
      count.replaceChildren(h('span', { class: 'eyebrow' }, 'Épisode suivant dans ', n, ' s'), h('strong', {}, `${follow.episode}. ${follow.name || 'Épisode ' + follow.episode}`),
        h('div', { class: 'row' }, h('button', { class: 'btn primary', onclick: goNext }, icon('play'), 'Lire maintenant'), h('button', { class: 'btn', onclick: () => { clearInterval(countT); count.hidden = true; } }, 'Annuler')));
      count.hidden = false; $('.btn', count).focus();
      countT = setInterval(() => { n.textContent = --left; if (left <= 0) { clearInterval(countT); goNext(); } }, 1000);
    };
    skipBtn.onclick = () => { const I = introOf(); if (I) seekTo(I.end); };
    upBtn.onclick = goNext;

    /* --- événements vidéo --- */
    const silent = () => v.webkitAudioDecodedByteCount === 0 || (v.audioTracks && v.audioTracks.length === 0);
    v.ontimeupdate = () => { if (v.seeking || (mode === 'hls' && !hls && !v.src)) return; pos = abs(); ui(); marks(); if (Date.now() - t0 > 5000) { t0 = Date.now(); save(); } };
    v.onplay = v.onpause = () => { swap(pp, v.paused ? 'play' : 'pause'); if (v.paused && !v.ended) { if (!dead && busy.hidden) save(); wake(); } else wake(); };
    v.onwaiting = v.onseeking = () => { busy.hidden = false; };
    v.oncanplay = v.onseeked = thaw;
    v.onended = () => { ended = true; pos = total(); save(1); if (follow) countdown(); else if (!document.fullscreenElement) wake(); };
    v.onplaying = () => {
      thaw(); retries = 0; clearTimeout(chk);
      if (mode !== 'direct' || (T.ok && !T.audio.length)) return;
      chk = setTimeout(() => {   // son illisible (AC3/DTS) : aucun octet audio décodé, on bascule en conversion
        if (dead || v.paused || v.muted || !silent()) return;
        if (T.ff) { level = 1; note.textContent = 'Son non lu par ce navigateur : le PC le convertit.'; setTimeout(() => { if (!dead) note.textContent = ''; }, 4000); start(pos); }
        else note.textContent = 'Ce navigateur ne sait pas lire ce son (AC3/DTS). Installe ffmpeg sur le PC, ou ouvre le film dans VLC.';
      }, 3000);
    };
    v.onerror = () => { if (!hls && v.getAttribute('src') && v.error) failed(false); };
    v.onvolumechange = () => { vol.value = v.muted ? 0 : v.volume; swap(mu, v.muted || !v.volume ? 'mute' : 'vol'); vol.style.setProperty('--p', vol.value * 100 + '%'); store.set('volume', v.volume); };
    v.volume = Math.min(1, Math.max(0, +store.get('volume', 1)));
    v.onvolumechange();

    /* --- commandes --- */
    const full = () => {
      if (document.fullscreenElement) document.exitFullscreen();
      else if (box.requestFullscreen) box.requestFullscreen().catch(() => {});
      else if (v.webkitEnterFullscreen) v.webkitEnterFullscreen();
    };
    const nudge = (d, repeat) => {
      const now = Date.now();
      if (repeat && now - lastNudge < 120) return;   // touche maintenue : un pas toutes les 120 ms
      lastNudge = now;
      tgt = Math.max(0, Math.min((tgt ?? (mode === 'direct' ? abs() : pos)) + d, total() || 1e9));
      flash(`${d > 0 ? '+' : '−'} ${fmt(tgt)}`);
      seek.value = tgt; tm.textContent = `${fmt(tgt)} / ${fmt(total())}`; wake();
      clearTimeout(tmr);
      tmr = setTimeout(() => { const x = tgt; tgt = null; if (!dead) seekTo(x); }, 350);   // un seul saut, après la dernière pression
    };
    const setRate = x => { rate = x; spSel.value = String(x); applyRate(); store.set('speed', x); flash(`Vitesse ${x}×`); };
    const speed = dir => setRate(SPEEDS[Math.max(0, Math.min(SPEEDS.length - 1, SPEEDS.indexOf(rate) + dir))]);
    const setVol = d => { v.muted = false; v.volume = Math.max(0, Math.min(1, Math.round((v.volume + d) * 20) / 20)); flash(`Volume ${Math.round(v.volume * 100)} %`); };
    vol.oninput = () => { v.volume = +vol.value; v.muted = false; };
    seek.oninput = () => { drag = true; paint(); showPv(+seek.value); };
    seek.onchange = () => { drag = false; pv.hidden = true; seekTo(+seek.value); };
    const askPv = debounce(n => { if (!dead && !pv.hidden) pvImg.src = `/preview/${id}/${n}`; }, 90);
    pvImg.onload = () => { pvImg.hidden = false; }; pvImg.onerror = () => { pvImg.hidden = true; };
    const showPv = x => {
      const d = total();
      if (!d) return;
      pv.hidden = false; pvT.textContent = fmt(x);
      const ch = (T.chapters || []).find(c => x >= c.start && x < c.end);
      if (ch?.title) pvT.textContent += ' · ' + ch.title;
      pv.style.left = `clamp(90px, ${x / d * 100}%, calc(100% - 90px))`;
      if (T.ff && T.ok) askPv(Math.floor(x / 10));
    };
    seek.onpointermove = ev => { if (ev.pointerType === 'mouse') { const r = seek.getBoundingClientRect(); showPv(Math.max(0, Math.min(1, (ev.clientX - r.left) / r.width)) * total()); } };
    seek.onpointerleave = () => { if (!drag) pv.hidden = true; };
    aSel.onchange = mSel.onchange = qSel.onchange = () => { level = Math.min(level, 1); start(pos); };
    sSel.onchange = () => { if (burn() !== wasBurn) start(pos); else loadSub(); };   // un sous-titre image oblige à convertir
    spSel.onchange = () => setRate(+spSel.value);
    const findSubs = h('button', { class: 'btn', onclick: async () => {
      subsRes.textContent = 'Recherche…';
      const r = await J('/api/subs/' + id).catch(() => ({ error: 'Recherche impossible.' }));
      if (r.error) { subsRes.textContent = r.error; return; }
      subsRes.replaceChildren(...(r.length ? r.slice(0, 8).map(x => h('button', { class: 'menu-item', onclick: async () => {
        if (!await send('/api/subs/' + id, x)) return;
        const fresh = await J('/api/tracks/' + id);
        T.subs = fresh.subs;
        sSel.replaceChildren(h('option', { value: '' }, 'Sans sous-titres'), ...T.subs.map((s, i) => h('option', { value: i }, s.label)));
        sSel.value = String(T.subs.findLastIndex(s => /téléchargé/.test(s.label)));
        subsRes.textContent = 'Sous-titres ajoutés.'; loadSub();
      } }, x.name, h('small', {}, ` ${x.count} téléchargements`))) : ['Aucun sous-titre trouvé.']));
    } }, 'Chercher en ligne'), subsRes = h('div', { class: 'small' });
    const introTools = show && ME.role !== 'child' ? h('div', { class: 'row' }, h('span', { class: 'small' }, 'Intro de la série :'),
      h('button', { class: 'btn', onclick: () => { mark = pos; flash('Début noté'); } }, 'Début ici'),
      h('button', { class: 'btn', onclick: async () => {
        const s0 = mark ?? 0, e0 = pos;
        if (e0 <= s0) { flash('La fin doit venir après le début'); return; }
        if (await send('/api/intro', { key: it.key, start: s0, end: e0 })) { it.intro = { start: s0, end: e0 }; flash('Intro enregistrée'); marks(); }
      } }, 'Fin ici'),
      h('button', { class: 'btn', onclick: async () => { if (await send('/api/intro', { key: it.key })) { it.intro = null; skipBtn.hidden = true; flash('Intro effacée'); } } }, 'Effacer')) : '';
    const versions = entry ? entry.versions : it.versions, vsel = versions.length > 1 ? opt('Version', ...versions.map(x => [x.item_id, x.label])) : null;
    if (vsel) { vsel.value = id; vsel.onchange = () => { idx[+vsel.value].pos = pos; save(); Player.open(it, +vsel.value, { next }); }; }
    const settings = h('div', { class: 'settings', hidden: true }, lab('Langue audio', aSel), lab('Mixage', mSel), lab('Qualité', qSel), lab('Vitesse', spSel), vsel ? lab('Version', vsel) : '',
      lab('Sous-titres', sSel), lab('Taille', cs), lab('Fond', cbg), ME.role !== 'child' && it.kind !== 'video' ? h('div', {}, findSubs, subsRes) : '', introTools);
    const gear = cb('gear', 'Langue, son, sous-titres', () => { settings.hidden = !settings.hidden; wake(); });
    const canPip = document.pictureInPictureEnabled;
    const chapters = T.dur && (T.chapters || []).length > 1 ? h('div', { class: 'chaps' }, ...T.chapters.slice(1).map(c => h('i', { style: `left:${c.start / T.dur * 100}%` }))) : '';
    const sub = entry ? `Saison ${entry.season} · Épisode ${entry.episode}${entry.name ? ' — ' + entry.name : ''}` : '';
    const shade = h('div', { class: 'pl-touch' });
    box.replaceChildren(v, cv, shade, h('div', { class: 'pl-busy' }, busy), hud,
      h('div', { class: 'pl-top' }, cb('back', 'Retour', () => Player.back()), h('div', {}, h('strong', {}, it.title), sub ? h('small', {}, sub) : '')), note, skipBtn, upBtn, count, settings,
      h('div', { class: 'pl-bot' }, h('div', { class: 'sk-box' }, pv, seek, chapters),
        h('div', { class: 'ctl' }, pp, cb('rew', 'Reculer de 10 secondes (←)', () => nudge(-10)), cb('fwd', 'Avancer de 10 secondes (→)', () => nudge(10)), follow ? cb('next', 'Épisode suivant (n)', goNext) : '',
          mu, vol, tm, h('span', { class: 'gap' }), gear, canPip ? cb('pip', 'Fenêtre flottante', () => (document.pictureInPictureElement ? document.exitPictureInPicture() : v.requestPictureInPicture()).catch(() => {}), 'pip') : '', cb('full', 'Plein écran (f)', full))));

    /* Les commandes s'effacent après 3 secondes sans bouger */
    const wake = () => {
      box.classList.remove('idle'); clearTimeout(hideT);
      hideT = setTimeout(() => { if (!dead && !v.paused && settings.hidden && count.hidden && !drag && !(isTv() && box.contains(document.activeElement) && document.activeElement.closest('.pl-bot'))) box.classList.add('idle'); }, 3000);
    };
    let tap = 0, tapT = 0;
    shade.onpointerup = ev => {
      if (!settings.hidden) { settings.hidden = true; return; }
      if (ev.pointerType === 'mouse') {
        if (ev.button) return;
        clearTimeout(tapT);
        if (Date.now() - tap < 260) { tap = 0; full(); } else { tap = Date.now(); tapT = setTimeout(toggle, 260); }
        return;
      }
      const x = ev.clientX / box.clientWidth;   // au doigt : un appui montre les commandes, deux avancent ou reculent
      if (Date.now() - tap < 320) { clearTimeout(tapT); tap = Date.now(); x < .38 ? nudge(-10) : x > .62 ? nudge(10) : full(); return; }
      tap = Date.now();
      const idle = box.classList.contains('idle');
      tapT = setTimeout(() => { idle ? wake() : v.paused ? wake() : box.classList.add('idle'); }, 320);
    };
    box.onpointermove = ev => { if (ev.pointerType === 'mouse') wake(); };

    /* Clavier et télécommande */
    const keys = ev => {
      if (!$('#dlg').hidden) return;
      const el = ev.target, k = ev.key, field = el.tagName === 'SELECT' || el.tagName === 'TEXTAREA' || (el.tagName === 'INPUT' && el.type !== 'range');
      if (ev.ctrlKey || ev.altKey || ev.metaKey || (field && k !== 'Escape')) return;
      const inside = el.tagName === 'BUTTON' && box.contains(el);
      if (inside && (k === ' ' || k === 'Enter')) { wake(); return; }
      const idle = box.classList.contains('idle');
      if (isTv() && /^Arrow/.test(k) && !idle && (k === 'ArrowUp' || k === 'ArrowDown' || (inside && !el.matches('.sk')))) { moveFocus(k, box); wake(); }
      else if (isTv() && k === 'Enter') { idle ? (wake(), pp.focus()) : toggle(); }
      else if (k === ' ' || k === 'k' || k === 'MediaPlayPause') toggle();
      else if (k === 'ArrowRight' || k === 'MediaFastForward') nudge(10, ev.repeat);
      else if (k === 'ArrowLeft' || k === 'MediaRewind') nudge(-10, ev.repeat);
      else if (k === 'ArrowUp') { isTv() ? wake() : setVol(.05); }
      else if (k === 'ArrowDown') { isTv() ? wake() : setVol(-.05); }
      else if (k === ']') speed(1);
      else if (k === '[') speed(-1);
      else if (k === 'f') full();
      else if (k === 'm') v.muted = !v.muted;
      else if (k === 'n' && follow) goNext();
      else return;
      ev.preventDefault(); ev.stopPropagation();
    };
    document.addEventListener('keydown', keys, true);
    const onFull = () => {
      if (document.fullscreenElement) screen.orientation?.lock?.('landscape')?.catch(() => {});
      else screen.orientation?.unlock?.();
    };
    document.addEventListener('fullscreenchange', onFull);
    const bye = () => { save(); if (sid) navigator.sendBeacon?.(`/api/hls/${sid}/stop`); };
    window.addEventListener('pagehide', bye);
    timers.push(setInterval(() => { if (sid && mode === 'hls') post(`/api/hls/${sid}/ping`).then(r => { if (r.status === 404 && !dead) sid = null; }).catch(() => {}); }, 20000));
    if (navigator.mediaSession && window.MediaMetadata) {
      const ms = navigator.mediaSession, poster = it.poster ? [{ src: new URL(imgUrl(it.poster), location.href).href }] : [];
      ms.metadata = new MediaMetadata({ title: entry ? (entry.name || `Épisode ${entry.episode}`) : it.title, artist: entry ? it.title : 'HomeReel', artwork: poster });
      for (const [a, fn] of [['seekbackward', () => nudge(-10)], ['seekforward', () => nudge(10)], ['nexttrack', follow ? goNext : null]]) { try { ms.setActionHandler(a, fn); } catch (err) { /* action inconnue */ } }
    }

    /* Fermeture : silent = le bouton Retour ou un autre épisode s'occupe déjà de l'historique */
    this.close = (silent, chain) => {
      if (dead) return;
      if (!ended) save();
      dead = true; this.on = false; run++;
      drop(); v.onerror = v.onpause = v.ontimeupdate = null; v.pause(); v.removeAttribute('src'); v.load();   // libère la connexion
      if (sid) post(`/api/hls/${sid}/stop`, {}, { keepalive: true }).catch(() => {});
      [chk, tmr, hudT, hideT, tapT].forEach(clearTimeout); clearInterval(countT); timers.forEach(clearInterval);
      document.removeEventListener('keydown', keys, true); document.removeEventListener('fullscreenchange', onFull); window.removeEventListener('pagehide', bye);
      if (navigator.mediaSession) navigator.mediaSession.metadata = null;
      if (chain) return;
      if (document.fullscreenElement) document.exitFullscreen();
      box.hidden = true; box.replaceChildren(); unpark();
      if (silent !== true) Nav.leave(1);
      if (!$('#ov').hidden) { setTimeout(refreshCard, 150); (isTv() ? $('#panel .btn.primary') : $('#panel'))?.focus({ preventScroll: true }); } else document.body.classList.remove('noscroll');
    };
    this.back = () => this.close();
    start(e.pos > 20 ? e.pos : 0);
    wake(); (isTv() ? pp : box).focus({ preventScroll: true });
    if (note.textContent) setTimeout(() => { if (!dead && /piste/i.test(note.textContent)) note.textContent = ''; }, 6000);
  },
};
