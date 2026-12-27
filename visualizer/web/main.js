import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
import { Notes } from './notes.js';
import { Live, Mix, Recording } from './source.js';
import { Stage } from './stage.js';

const $ = (id) => document.getElementById(id);
const fail = (e) => { $('error').textContent = e.message || String(e); $('error').hidden = false; console.error(e); };
const json = async (url) => { const r = await fetch(url); if (!r.ok) throw new Error(`Could not load ${url}.`); return r.json(); };
const clock = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;

const KEY = 'viz-settings';
const settings = { delay: 0, haze: 0, exposure: 0, soft: matchMedia('(prefers-reduced-motion: reduce)').matches, people: true, names: false, work: false, view: 'floor' };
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
  composer.addPass(new RenderPass(stage.scene, camera));
  composer.addPass(bloom);
  composer.addPass(new OutputPass());

  function resize() {
    const w = $('room').clientWidth, h = Math.max(1, $('room').clientHeight), r = Math.min(devicePixelRatio, 1.5);
    renderer.setPixelRatio(r); renderer.setSize(w, h, false);
    composer.setPixelRatio(r); composer.setSize(w, h);
    camera.aspect = w / h;
    setFov();
  }
  // Views are framed for a wide window; a tall one opens up to keep the same width.
  function setFov() {
    const v = views[settings.view], wide = Math.tan((v.fov * Math.PI) / 360);
    camera.fov = Math.min(100, (Math.atan(wide * Math.max(1, 1.15 / camera.aspect)) * 360) / Math.PI);
    camera.updateProjectionMatrix();
    stage.ledUniforms.scale.value = ($('room').clientHeight * renderer.getPixelRatio()) / (2 * Math.tan((camera.fov * Math.PI) / 360));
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
  const fit = new ResizeObserver(resize);
  fit.observe($('room'));
  resize();
  setView(settings.view);

  let source = null;                 // what is shown: a saved show, a mix or the live feed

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
  let audio = null, playing = false, t = 0, jump = true, opening = 0;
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
    jump = true;
    if (audio) audio.currentTime = t;
  }

  // Shows of the same song in different designs: change what the lights do, not the music.
  let family = [], chosen = [];
  const picks = [...$('mix').querySelectorAll('select')];        // ceiling, triangle, heads, screen
  const title = (d) => d[0].toUpperCase() + d.slice(1);
  function choose(design) {
    const mix = design === 'mix';
    if (!mix) chosen = [design, design, design, design];
    for (const b of $('designs').children) b.setAttribute('aria-pressed', b.dataset.design === design);
    $('mix').hidden = !mix;
    picks.forEach((s, i) => { s.value = chosen[i]; });
    return dress();
  }
  async function dress() {
    const turn = opening;
    const shows = await Promise.all(chosen.map(async (d) => { const r = family.find((x) => x.design === d); return (r.show ??= await Recording.open(r.id)); }));
    if (turn !== opening) return;
    const one = new Set(chosen).size === 1, m = shows[0].meta;
    source = one ? shows[0] : new Mix(shows, room.ceiling.strips * room.ceiling.leds_per_strip * 3, room.triangle.leds * 3);
    $('note').textContent = one ? m.note || m.title : `${title(chosen[0])} on the ceiling, ${title(chosen[1])} on the triangle, ${title(chosen[2])} for the heads${$('mixscreen').hidden ? '' : `, ${title(chosen[3])} on the screen`}`;
    $('overview').src = shows[0].base + 'overview.png';
    jump = true;
  }

  // ── Notes ──────────────────────────────────────────────────────────
  const part = () => source.meta.sections.filter(([at]) => at <= t).at(-1)?.[1] ?? '';
  const notes = new Notes({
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
    $('designs').hidden = family.length < 2;
    $('mix').hidden = true;
    $('error').hidden = true;
    setPlaying(false);
    if (source instanceof Live) source.close();
    source = null; audio = null; t = 0; jump = true;
    const live = id === 'live';
    for (const e of ['play', 'track', 'time']) $(e).hidden = live;
    for (const e of ['status', 'record']) $(e).hidden = !live;
    if (live) { source = new Live(status); source.delay = settings.delay; status(null); $('note').textContent = 'Live: the packets your lights would receive right now'; notes.open(); return; }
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
      $('designs').replaceChildren(...[...names, 'mix'].map((d) => {
        const b = document.createElement('button');
        b.textContent = title(d); b.dataset.design = d;
        b.onclick = () => { choose(d).catch(fail); };
        return b;
      }));
      $('mixscreen').hidden = !family.some((r) => r.screen);
      picks.forEach((s, i) => {
        s.replaceChildren(...names.map((d) => new Option(title(d), d)));
        s.onchange = () => { chosen[i] = s.value; dress().catch(fail); s.blur(); };
      });
      me.show = rec;
      const keep = chosen.length === 4 && chosen.every((d) => names.includes(d));       // the same lights to the next song
      await choose(!keep ? me.design : new Set(chosen).size > 1 ? 'mix' : chosen[0]);
    }
    if (writable && turn === opening) notes.open();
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
    else if (k === 'd' && family.length > 1) { const b = [...$('designs').children], i = b.findIndex((x) => x.getAttribute('aria-pressed') === 'true'); b[(i + 1) % (b.length - 1)].click(); }
    else if (n) setView(n);
    else if (notes.key(k)) { /* done */ }
    else return;
    e.preventDefault();
  });

  // ── Frame loop ─────────────────────────────────────────────────────
  const p = new THREE.Vector3();
  let last = performance.now(), shown = null;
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
    let bytes = source ? source.frame(t) : null;
    stage.roomLights(settings.work ? 1 : isRec() || bytes ? 0 : 0.25);
    if (isRec() && !bytes) bytes = shown;               // still loading: hold the picture
    else if (bytes || !isRec()) { stage.update(bytes, step, { jump, soft: settings.soft, picture: source ? source.screen(t) : null }); jump = false; }
    shown = bytes;
    controls.update();
    if (settings.names) for (const l of labels) {
      p.copy(l.at).project(camera);
      l.el.hidden = p.z > 1;
      l.el.style.transform = `translate(${((p.x + 1) / 2) * $('room').clientWidth}px, ${((1 - p.y) / 2) * $('room').clientHeight}px) translate(-50%, -50%)`;
    }
    composer.render(dt);
  }

  await fill();
  // A link ending in #demo-track opens that saved show.
  const asked = location.hash.slice(1);
  if ([...$('source').options].some((o) => o.value === asked)) $('source').value = asked;
  const first = $('source').value;
  if (first) await open(first); else $('note').textContent = 'No saved shows yet';
  requestAnimationFrame(tick);
  const look = (eye, at, fov = camera.fov) => { camera.position.set(...eye); controls.target.set(...at); camera.fov = fov; camera.updateProjectionMatrix(); controls.update(); };
  window.viz = { look, stage, composer, renderer, camera, seek, play: setPlaying, view: setView, settings, apply, live: () => source, ready: () => !!shown || source instanceof Live };   // for automated checks
}

start().catch(fail);
