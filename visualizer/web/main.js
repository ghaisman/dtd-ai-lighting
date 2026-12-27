import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
import { Notes } from './notes.js';
import { RoomPass, places } from './rooms.js';
import { Live, Mix, Recording } from './source.js';
import { Stage } from './stage.js';

const $ = (id) => document.getElementById(id);
const fail = (e) => { $('error').textContent = e.message || String(e); $('error').hidden = false; console.error(e); };
const json = async (url) => { const r = await fetch(url); if (!r.ok) throw new Error(`Could not load ${url}.`); return r.json(); };
const clock = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;

const KEY = 'viz-settings';
const settings = { delay: 0, haze: 0, exposure: 0, soft: matchMedia('(prefers-reduced-motion: reduce)').matches, people: true, names: false, work: false, view: 'floor', way: 'sides', line: 0.5, ghost: false };
try { Object.assign(settings, JSON.parse(localStorage.getItem(KEY) || '{}')); } catch { /* storage may be blocked */ }
const save = () => { try { localStorage.setItem(KEY, JSON.stringify(settings)); } catch { /* same */ } };

async function start() {
  // The published copy keeps room.json beside the page; the local server serves it too.
  const [room, list] = await Promise.all([json('room.json'), json('recordings/index.json')]);
  const L = room.shell.z[1], booth = room.booth, mid = (booth.x[0] + booth.x[1]) / 2;
  const views = {
    floor: { label: 'Dance floor', eye: [0.25, 1.72, L - 1.3], at: [-0.05, 1.86, 1.5], fov: 62 },
    dj: { label: 'DJ booth', eye: [mid, booth.dj_floor + 1.66, booth.z[0] - 0.15], at: [mid * 0.5, 1.9, 7], fov: 78 },
    up: { label: 'Look up', eye: [0.1, 1.45, 7.1], at: [0, 2.75, 3.4], fov: 80 },
    outside: { label: 'Whole room', eye: [6.2, 7.2, 13.2], at: [-0.3, 1, 4.1], fov: 40 },
    screen: { label: 'Screen', eye: [mid * 0.5, 1.78, 4.35], at: [0, 2.24, 0.9], fov: 52 },
  };

  const renderer = new THREE.WebGLRenderer({ canvas: $('view'), powerPreference: 'high-performance' });
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  const camera = new THREE.PerspectiveCamera(70, 1, 0.05, 80);
  const controls = new OrbitControls(camera, $('view'));
  controls.enableDamping = true;
  const stage = new Stage(room);
  const target = new THREE.WebGLRenderTarget(1, 1, { type: THREE.HalfFloatType, samples: 4 });
  const composer = new EffectComposer(renderer, target);
  const bloom = new UnrealBloomPass(new THREE.Vector2(1, 1), 0.42, 0.55, 0.75);
  bloom.highPassUniforms.smoothWidth.value = 0.35;     // sets in softly: the screen has large even areas
  const rooms = new RoomPass(stage.scene, camera);
  composer.addPass(rooms);
  composer.addPass(bloom);
  composer.addPass(new OutputPass());

  let two = false, spots = [];         // are there two rooms, and where each picture goes
  function resize() {
    const w = $('room').clientWidth, h = Math.max(1, $('room').clientHeight), r = Math.min(devicePixelRatio, 1.5);
    spots = places(w, h, two, settings.way);
    renderer.setPixelRatio(r); renderer.setSize(w, h, false);
    composer.setPixelRatio(r); composer.setSize(spots[0][2], Math.max(1, spots[0][3]));
    camera.aspect = spots[0][2] / Math.max(1, spots[0][3]);
    setFov();
    signs();
  }
  // Views are framed for a wide window; a tall one opens up to keep the same width.
  function setFov() {
    const v = views[settings.view], wide = Math.tan((v.fov * Math.PI) / 360);
    camera.fov = Math.min(100, (Math.atan(wide * Math.max(1, 1.15 / camera.aspect)) * 360) / Math.PI);
    camera.updateProjectionMatrix();
    stage.ledUniforms.scale.value = (spots[0][3] * renderer.getPixelRatio()) / (2 * Math.tan((camera.fov * Math.PI) / 360));
  }
  function setView(name) {
    settings.view = views[name] ? name : 'floor';
    const v = views[settings.view];
    camera.position.set(...v.eye);
    controls.target.set(...v.at);
    setFov();
    controls.update();
    for (const b of $('views').children) b.setAttribute('aria-pressed', b.dataset.view === settings.view);
    save();
  }
  for (const [id, v] of Object.entries(views)) {
    const b = document.createElement('button');
    b.textContent = v.label; b.dataset.view = id; b.onclick = () => setView(id);
    $('views').append(b);
  }
  let source = null;                 // what is shown: a saved show, a mix or the live feed
  let rival = null;                  // what the second room shows
  let comparing = false;             // somebody wants to
  let marked = null;                 // the version that notes are about, null for both
  const fit = new ResizeObserver(resize);
  fit.observe($('room'));
  spots = places(1, 1);
  setView(settings.view);

  // ── Settings ───────────────────────────────────────────────────────
  const labels = stage.labels.map((l) => { const s = document.createElement('span'); s.textContent = l.text; $('labels').append(s); return { ...l, el: s }; });
  function apply() {
    stage.haze = settings.haze * 0.5;
    $('delaytext').textContent = settings.delay ? `Live lights are shown ${Math.round(settings.delay * 1000)} ms late` : 'Live only. Bluetooth headphones play late: move this until the lights sit on the beat.';
    if (source instanceof Live) source.delay = settings.delay;
    renderer.toneMappingExposure = 2 ** settings.exposure;
    stage.people.visible = settings.people;
    $('labels').hidden = !settings.names;
    save();
  }
  for (const id of ['delay', 'haze', 'exposure']) { $(id).value = settings[id]; $(id).oninput = () => { settings[id] = +$(id).value; apply(); }; }
  for (const id of ['soft', 'people', 'names', 'work']) { $(id).checked = settings[id]; $(id).onchange = () => { settings[id] = $(id).checked; apply(); }; }
  $('settings').onclick = () => { const open = $('panel').hidden; if (open) notes.toggle(false); $('panel').hidden = !open; $('settings').setAttribute('aria-expanded', open); };
  apply();

  // ── Player ─────────────────────────────────────────────────────────
  let shelf = [];                    // what is saved
  let writable = false;              // there is a server that keeps notes
  let audio = null, playing = false, t = 0, opening = 0;
  let shown = [null, null];          // the latest light of each room
  let mixing = false;                // the mix of designs is open
  let jump = [true, true];           // the next picture of each room comes at once
  const isRec = () => source instanceof Recording || source instanceof Mix;

  function setPlaying(on) {
    if (!isRec()) return;
    if (on && t >= source.seconds - 0.05) seek(0);
    playing = on;
    $('playicon').setAttribute('d', on ? 'M6 4.5h4v15H6zM14 4.5h4v15h-4z' : 'M7 4.5v15l12.5-7.5z');
    $('play').setAttribute('aria-label', on ? 'Pause' : 'Play');
    if (!audio) return;
    if (on) { audio.currentTime = t; audio.play().catch(() => setPlaying(false)); } else audio.pause();
  }
  function seek(s) {
    if (!isRec()) return;
    t = Math.min(source.seconds, Math.max(0, s));
    jump = [true, true];
    if (audio) audio.currentTime = t;
  }

  // Shows of the same song in different designs: change what the lights do, not the music.
  let family = [], chosen = [];      // chosen: the design of each surface
  let against = [];                  // the same for the second room
  const picks = [...$('mix').querySelectorAll('select')];        // ceiling, triangle, heads, screen
  const title = (d) => d[0].toUpperCase() + d.slice(1);
  const idOf = (a) => (new Set(a).size === 1 ? a[0] : 'mix');
  const all = (d) => [d, d, d, d];
  function choose(design) {
    const mix = design === 'mix', was = chosen;
    chosen = mix ? [...chosen] : all(design);
    if (!mix && design !== idOf(was) && (!comparing || design === idOf(against))) against = was;      // V goes back
    return dress();
  }
  async function wear(designs) {
    const shows = await Promise.all(designs.map(async (d) => { const r = family.find((x) => x.design === d); return (r.show ??= await Recording.open(r.id)); }));
    return new Set(designs).size === 1 ? shows[0] : new Mix(shows, room.ceiling.strips * room.ceiling.leds_per_strip * 3, room.triangle.leds * 3);
  }
  let dressing = 0;
  async function dress() {
    const turn = opening, last = ++dressing;
    const [one, other] = await Promise.all([wear(chosen), comparing ? wear(against) : null]);
    if (turn !== opening || last !== dressing) return;
    source = one; rival = other;
    jump = [true, true];
    captions();
    arrange();
  }
  function captions() {
    const m = source.meta;
    $('note').textContent = source instanceof Recording ? m.note || m.title : `${title(chosen[0])} on the ceiling, ${title(chosen[1])} on the triangle, ${title(chosen[2])} for the heads${$('mixscreen').hidden ? '' : `, ${title(chosen[3])} on the screen`}`;
    $('overview').src = (source.shows?.[0] ?? source).base + 'overview.png';
  }

  // ── Compare ────────────────────────────────────────────────────────
  // What can be compared here: { choices: [[id, title]], left, right }. Left, or alone, is what has the lights.
  function cast() {
    if (source instanceof Live) { const p = source.plays; return p?.versions && !p.why ? { choices: p.versions, left: p.version, right: p.other } : null; }
    if (!isRec() || family.length < 2) return null;
    const left = idOf(chosen), right = idOf(against), names = family.map((r) => r.design);
    return { choices: [...names, ...(left === 'mix' || right === 'mix' ? ['mix'] : [])].map((d) => [d, title(d)]), left, right };
  }
  const whyNot = () => (source instanceof Live ? source.plays?.why || (source.plays ? 'No song with a premade show is playing.' : 'The lighting software is not running.') : 'There is only one version of this saved show.');
  const called = (c, id) => c.choices.find(([k]) => k === id)?.[1] ?? '';
  const who = [...document.querySelectorAll('.who')];

  async function change(data) {      // live: the program decides, and says so on the line
    try {
      const r = await fetch('version', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(data) });
      if (!r.ok || !(await r.json()).ok) throw new Error();
    } catch { notes.say('The lighting software does not answer'); }
  }
  function flip() {                  // the other of the two, same moment
    const c = cast();
    if (!c) return notes.say(whyNot());
    if (source instanceof Live) {
      if (!comparing && c.choices.length < 3 && c.left !== 'auto') return notes.say(`${source.plays.title} has one version so far. Compare puts it beside the automatic show.`);
      return change({ version: null });
    }
    [chosen, against] = [against, chosen];
    mixing = idOf(chosen) === 'mix';
    if (!rival) return dress().catch(fail);
    [source, rival] = [rival, source];
    stage.swap(); shown.reverse();
    captions();
    arrange();
  }
  function pick(side, id) {
    const c = cast();
    if (!c || id === (side ? c.right : c.left)) return;
    if (id === (side ? c.left : c.right) && comparing) return flip();
    if (source instanceof Live) return change(side ? { version: null, against: id } : { version: id, against: comparing ? null : c.left });
    if (!side) return choose(id).catch(fail);
    against = all(id);
    dress().catch(fail);
  }
  function compare(on = !comparing) {
    if (on && !cast()) return notes.say(`Nothing to compare. ${whyNot()}`);
    comparing = on;
    if (source instanceof Live) { source.compare(on && !document.hidden); arrange(); } else if (family.length > 1) dress().catch(fail); else arrange();
  }
  document.addEventListener('visibilitychange', () => { if (source instanceof Live) { source.compare(comparing && !document.hidden); haunt(); arrange(); } });
  // A light that isn't built yet: a Pepper's ghost over the booth. Off: the room as it is.
  function haunt(on = settings.ghost) {
    settings.ghost = on; save();
    $('ghost').setAttribute('aria-pressed', on);
    stage.ghost.on(on);
    if (source instanceof Live) source.haunt(on && !document.hidden);
  }
  function ghost() {
    haunt(!settings.ghost);
    if (settings.ghost && !(source instanceof Live && source.plays?.ghost)) notes.say('The ghost is on. It has pictures for Ignition only: play that song to see it.');
  }
  $('ghost').onclick = () => { ghost(); $('ghost').blur(); };
  function setWay(way) { settings.way = way; save(); arrange(); }
  function mark(id) { marked = marked === id ? null : id; signs(); notes.meant(); }
  // Which one the notes are about.
  function about() {
    const c = two && cast();
    if (!c) return null;
    const [l, r] = [called(c, c.left), called(c, c.right)], one = marked === c.left ? l : marked === c.right ? r : '';
    return one ? { show: one, short: one } : { show: `${l} and ${r}, compared`, short: 'both' };
  }

  // Everything that depends on what is compared, after any change of it.
  function arrange() {
    const live = source instanceof Live, c = cast();
    if (live) rival = source.second;
    const now = !!(comparing && c && rival);
    if (now !== two) jump = [true, true];
    two = now;
    // One room: tabs to choose. Live only where there is a choice.
    const tabs = !c || comparing ? [] : live ? c.choices.filter(([id]) => id !== 'auto' || c.left === 'auto') : [...family.map((r) => [r.design, title(r.design)]), ['mix', 'Mix']];
    $('designs').hidden = tabs.length < 2;
    if ($('designs').dataset.are !== JSON.stringify(tabs)) {
      $('designs').dataset.are = JSON.stringify(tabs);
      $('designs').replaceChildren(...tabs.map(([id, name]) => {
        const b = document.createElement('button');
        b.textContent = name; b.dataset.design = id; b.title = live ? 'V' : '';
        b.onclick = () => { b.blur(); if (!live) { mixing = id === 'mix'; choose(id).catch(fail); } else pick(0, id); };
        return b;
      }));
    }
    const on = !live && mixing ? 'mix' : c?.left;
    for (const b of $('designs').children) b.setAttribute('aria-pressed', b.dataset.design === on);
    $('mix').hidden = live || comparing || !c || !mixing;
    if (!live) picks.forEach((s, i) => { s.value = chosen[i]; });
    $('compare').setAttribute('aria-pressed', comparing);
    for (const b of $('ways').querySelectorAll('[data-way]')) { b.hidden = !two; b.setAttribute('aria-pressed', b.dataset.way === settings.way); }
    $('why').hidden = !comparing || !!c;
    if (!c) $('why').textContent = whyNot();
    document.body.classList.toggle('two', two);
    if (two) who.forEach((el, k) => {
      const s = el.querySelector('select'), key = JSON.stringify(c.choices);
      if (s.dataset.are !== key) { s.dataset.are = key; s.replaceChildren(...c.choices.map(([id, name]) => new Option(name, id))); }
      s.value = k ? c.right : c.left;
    });
    resize();
  }
  who.forEach((el, k) => {
    const s = el.querySelector('select');
    s.onchange = () => { pick(k, s.value); s.blur(); };
    el.querySelector('button').onclick = (e) => { e.target.blur(); const c = cast(); if (c) mark(k ? c.right : c.left); };
  });
  $('compare').onclick = () => { $('compare').blur(); compare(); };
  for (const b of $('ways').querySelectorAll('[data-way]')) b.onclick = () => { b.blur(); setWay(b.dataset.way); };

  // The names of the rooms and the line, where they belong.
  function signs() {
    const line = two && settings.way === 'line', w = $('room').clientWidth, h = $('room').clientHeight, x = settings.line * w, c = two && cast();
    $('line').hidden = !line;
    $('line').style.left = `${x}px`;
    $('line').setAttribute('aria-valuenow', Math.round(settings.line * 100));
    const busy = $('choose').getBoundingClientRect(), top = $('room').getBoundingClientRect().top;
    who.forEach((el, k) => {
      el.hidden = !c;
      if (!c) return;
      el.querySelector('button').hidden = !notes.on;
      el.querySelector('button').setAttribute('aria-pressed', marked === (k ? c.right : c.left));
      const wide = el.offsetWidth, high = el.offsetHeight;
      let left, y;
      if (line) { left = k ? x + 30 : x - 30 - wide; y = h * 0.68 - high / 2; left = Math.min(w - wide - 8, Math.max(8, left)); }       // at the handle
      else {
        const [rx, ry] = spots[k];
        left = rx + (w < 640 ? 12 : 20); y = ry + 16;
        if (left + wide > busy.left - 8 && y < busy.bottom - top + 8) y = busy.bottom - top + 8;
        if (!k && !$('credit').hidden) y = Math.max(y, $('credit').parentElement.getBoundingClientRect().bottom - top + 8);
      }
      el.style.transform = `translate(${Math.round(left)}px, ${Math.round(y)}px)`;
    });
  }
  const drag = (x) => { settings.line = Math.min(0.98, Math.max(0.02, (x - $('room').getBoundingClientRect().left) / $('room').clientWidth)); signs(); };
  $('line').onpointerdown = (e) => { $('line').setPointerCapture(e.pointerId); e.preventDefault(); };
  $('line').onpointermove = (e) => { if ($('line').hasPointerCapture(e.pointerId)) drag(e.clientX); };
  $('line').onpointerup = save;
  $('line').onkeydown = (e) => { const d = { ArrowLeft: -0.02, ArrowRight: 0.02 }[e.key]; if (d) { settings.line = Math.min(0.98, Math.max(0.02, settings.line + d)); signs(); save(); e.stopPropagation(); e.preventDefault(); } };
  // A click on a room, not a turn of the camera: this one is meant.
  let press = null;
  $('view').addEventListener('pointerdown', (e) => { press = [e.clientX, e.clientY, e.timeStamp]; });
  $('view').addEventListener('pointerup', (e) => {
    if (!press || !two || e.button || Math.hypot(e.clientX - press[0], e.clientY - press[1]) > 5 || e.timeStamp - press[2] > 500) return;
    const b = $('room').getBoundingClientRect(), x = e.clientX - b.left, y = e.clientY - b.top, c = cast();
    const right = settings.way === 'line' ? x > settings.line * b.width : spots.findIndex(([l, u, w, h]) => x >= l && x < l + w && y >= u && y < u + h) === 1;
    if (c) mark(right ? c.right : c.left);
  });

  // ── Notes ──────────────────────────────────────────────────────────
  const part = () => source.meta.sections.filter(([at]) => at <= t).at(-1)?.[1] ?? '';
  const notes = new Notes({
    about,
    where: () => (isRec() ? { song: source.meta.song || source.meta.title, show: source instanceof Mix ? `${chosen.join(', ')} (mixed)` : source.meta.design ? title(source.meta.design) : 'saved show', at: t, part: part(), seconds: source.seconds } : null),
    delay: () => settings.delay,
    seek,
  });

  // Whose music this is: { text, title, url, licence, licence_url }.
  function credit(c) {
    const link = (text, href) => Object.assign(document.createElement('a'), { textContent: text, href, target: '_blank', rel: 'noopener' });
    $('credit').hidden = !c;
    if (c) $('credit').replaceChildren('Music: ', link(c.title, c.url), `, ${c.text}, `, link(c.licence, c.licence_url));
  }

  async function open(id) {
    const turn = ++opening;
    credit(null);
    const me = shelf.find((r) => r.id === id);
    family = me?.song ? shelf.filter((r) => r.song === me.song) : [];
    $('error').hidden = true;
    setPlaying(false);
    if (source instanceof Live) source.close();
    source = rival = null; audio = null; t = 0; jump = [true, true];
    const live = id === 'live';
    for (const e of ['play', 'track', 'time']) $(e).hidden = live;
    for (const e of ['status', 'record']) $(e).hidden = !live;
    if (live) { source = new Live(status, changed); source.compare(comparing); haunt(); arrange(); source.delay = settings.delay; status(null); $('note').textContent = 'Live: the packets your lights would receive right now'; notes.open(); return; }
    const rec = await Recording.open(id);
    if (turn !== opening) return;
    source = rec;
    const m = rec.meta;
    $('note').textContent = m.note || m.title;
    credit(m.credit);
    if (m.audio) { audio = new Audio(rec.base + m.audio); audio.preload = 'auto'; audio.onended = () => setPlaying(false); }
    $('overview').src = rec.base + 'overview.png';
    $('overview').hidden = false;
    $('sections').replaceChildren(...m.sections.map(([at, name], i) => {
      const s = document.createElement('span'), end = m.sections[i + 1]?.[0] ?? rec.seconds;
      s.textContent = name; s.style.left = `${(at / rec.seconds) * 100}%`; s.style.width = `${((end - at) / rec.seconds) * 100}%`;
      return s;
    }));
    $('track').setAttribute('aria-valuemax', Math.round(rec.seconds));
    seek(m.open_at || 0);
    if (family.length > 1) {
      const names = family.map((r) => r.design);
      $('mixscreen').hidden = !family.some((r) => r.screen);
      picks.forEach((s, i) => {
        s.replaceChildren(...names.map((d) => new Option(title(d), d)));
        s.onchange = () => { chosen = chosen.map((d, j) => (j === i ? s.value : d)); dress().catch(fail); s.blur(); };
      });
      me.show = rec;
      const keep = chosen.length === 4 && chosen.every((d) => names.includes(d));       // the same lights to the next song
      if (!keep) chosen = all(me.design);
      mixing = idOf(chosen) === 'mix';
      if (against.length !== 4 || !against.every((d) => names.includes(d)) || idOf(against) === idOf(chosen)) against = all(names.find((d) => d !== idOf(chosen)));
      await dress();
    } else arrange();
    if (writable && turn === opening) notes.open();
  }

  // Live: another song, or another version has the lights.
  function changed(now, was) {
    if (two && now && was && now.song === was.song && now.version === was.other && now.other === was.version && now.version !== was.version) { stage.swap(); shown.reverse(); }      // each picture stays with its room
    if (now?.song !== was?.song) marked = null;
    arrange();
  }

  let recording = false;
  function status(s) {
    const el = $('status');
    if (!s) { el.textContent = 'Waiting for the lighting software'; return; }
    const names = ['Ceiling', 'Triangle', 'Movers', 'Screen'];
    el.textContent = s.rates.some((r) => r) ? names.map((n, i) => `${n} ${s.rates[i] ? `${s.rates[i]} fps` : 'silent'}`).join('   ') : 'Connected. No light data yet: is the lighting software running?';
    recording = s.recording;
    $('record').textContent = recording ? 'Stop recording' : 'Record';
    $('record').classList.toggle('on', recording);
  }
  $('record').onclick = async () => {
    try {
      const r = await (await fetch(recording ? 'record/stop' : 'record/start', { method: 'POST' })).json();
      if (!r.ok) throw new Error(r.error);
      if (r.id) { await fill(); $('source').value = r.id; await open(r.id); }
    } catch (e) { fail(e); }
  };

  async function fill() {
    const l = await json('recordings/index.json'), opts = [], songs = new Set();
    shelf = l.recordings;
    writable = !!l.live;
    if (l.live) opts.push(new Option('Live', 'live'));
    for (const r of shelf) if (!r.song || !songs.has(r.song)) { songs.add(r.song); opts.push(new Option(r.song || r.title, r.id)); }
    $('source').replaceChildren(...opts);
    $('pick').hidden = opts.length < 2;
  }
  $('source').onchange = () => { open($('source').value).catch(fail); $('source').blur(); };
  $('play').onclick = () => setPlaying(!playing);
  const at = (e) => { const b = $('track').getBoundingClientRect(); return ((e.clientX - b.left) / b.width) * source.seconds; };
  $('track').onpointerdown = (e) => { if (!isRec()) return; $('track').setPointerCapture(e.pointerId); seek(at(e)); };
  $('track').onpointermove = (e) => { if (isRec() && $('track').hasPointerCapture(e.pointerId)) seek(at(e)); };
  addEventListener('keydown', (e) => {
    if (e.target.matches('select, input') || e.ctrlKey || e.metaKey || e.altKey) return;
    const k = e.key.toLowerCase(), n = Object.keys(views)[+k - 1];
    if (k === ' ' && !e.target.matches('button')) setPlaying(!playing);
    else if (k === 'arrowleft') seek(t - 5);
    else if (k === 'arrowright') seek(t + 5);
    else if (k === 'd' && family.length > 1 && !comparing) { const b = [...$('designs').children], i = b.findIndex((x) => x.getAttribute('aria-pressed') === 'true'); b[(i + 1) % (b.length - 1)].click(); }
    else if (n) setView(n);
    else if (k === 'c') compare();
    else if (k === 'v') flip();
    else if (k === 'p') ghost();
    else if (k === 's' && two) setWay(settings.way === 'line' ? 'sides' : 'line');
    else if (notes.key(k)) { /* done */ }
    else return;
    e.preventDefault();
  });

  // ── Frame loop ─────────────────────────────────────────────────────
  const p = new THREE.Vector3();
  let last = performance.now();
  // Gives what lights room k for this picture, null if it stays as it is.
  function light(src, k, step) {
    let bytes = src ? src.frame(t) : null;
    const held = isRec() && !bytes;                     // still loading: hold the picture
    if (held && !two) return null;
    if (held) bytes = shown[k];
    const how = { jump: jump[k], soft: settings.soft, side: k, picture: held ? undefined : src ? src.screen(t) : null };
    if (!held) jump[k] = false;
    shown[k] = bytes;
    return () => stage.update(bytes, held ? 0 : step, how);
  }
  function tick(now) {
    requestAnimationFrame(tick);
    const dt = Math.min(0.1, (now - last) / 1000);
    last = now;
    let step = dt;
    if (isRec()) {
      if (playing) {
        t += dt;
        // The audio clock moves in coarse steps, so follow it loosely.
        if (audio && Math.abs(audio.currentTime - t) > 0.05) t = audio.currentTime;
        if (t >= source.seconds) { t = source.seconds; setPlaying(false); }
      } else step = 0;
      $('head').style.left = `${(t / source.seconds) * 100}%`;
      $('time').textContent = `${clock(t)} / ${clock(source.seconds)}`;
      $('track').setAttribute('aria-valuenow', Math.round(t));
      const secs = source.meta.sections;
      [...$('sections').children].forEach((s, i) => s.classList.toggle('now', t >= secs[i][0] && t < (secs[i + 1]?.[0] ?? Infinity)));
    }
    const lit = (two ? [source, rival] : [source]).map((src, k) => light(src, k, step));
    stage.roomLights(settings.work ? 1 : isRec() || shown[0] ? 0 : 0.25);
    controls.update();
    if (settings.names) for (const l of labels) {
      p.copy(l.at).project(camera);
      l.el.hidden = p.z > 1;
      l.el.style.transform = `translate(${((p.x + 1) / 2) * spots[0][2]}px, ${((1 - p.y) / 2) * spots[0][3]}px) translate(-50%, -50%)`;
    }
    if (settings.ghost && source?.ghost) stage.ghost.show(source.ghost());
    rooms.cut = settings.line;
    const draw = (which) => { rooms.lit = which.map((f) => f ?? (() => {})); composer.render(dt); };
    if (spots.length < 2) draw(lit);
    else spots.forEach(([x, y, w, h], k) => {
      const place = [x, $('room').clientHeight - y - h, w, h];
      renderer.setViewport(...place); renderer.setScissor(...place); renderer.setScissorTest(true);       // each clears its own part only
      draw([lit[k]]);
      renderer.setScissorTest(false);
    });
  }

  await fill();
  // A link ending in #demo-track opens that saved show.
  const asked = location.hash.slice(1);
  if ([...$('source').options].some((o) => o.value === asked)) $('source').value = asked;
  const first = $('source').value;
  if (first) await open(first); else $('note').textContent = 'No saved shows yet';
  requestAnimationFrame(tick);
  const look = (eye, at, fov = camera.fov) => { camera.position.set(...eye); controls.target.set(...at); camera.fov = fov; camera.updateProjectionMatrix(); controls.update(); };
  window.viz = { look, stage, composer, renderer, camera, seek, play: setPlaying, view: setView, settings, apply, compare, flip, setWay, pick, mark, notes, live: () => source, rival: () => rival, cast, ready: () => !!shown[0] || source instanceof Live };   // for automated checks
}

start().catch(fail);
