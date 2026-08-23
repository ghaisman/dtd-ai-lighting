/* ══════════════════════════════════════════════════════════════════════
   main.js — the application shell.  docs/design/UX2.md is the layout;
   docs/design/LIGHTDESK.md is still the contract underneath it.

   Owns: the command bar, the stage layout, the context panel and the
   laser drawer, the status line, the sheets (shows, checks, keys,
   history, diff, publish), the open/save/publish flow, the animation
   loop, and the HOSTS the other builders' surfaces mount into.

   UX2 §3.1 — ONE adaptive layout, not task modes.  Three regions at rest
   (command bar, stage, status line); a fourth arrives with the selection;
   a fifth with a laser cue that has lanes.  Nothing floats: popovers are
   anchored, sheets take over the stage, the transport keeps running.

   Degrading loudly beats not starting (2.4.3).  Every optional module is
   loaded with a dynamic import inside a try/catch: an absent beam-space or
   lane stack leaves a host that names the missing file and the desk still
   opens, edits, plays and validates.
   ══════════════════════════════════════════════════════════════════════ */

import * as api from "./api.js";
import * as store from "./store.js";
import * as transport from "./transport.js";
import * as timeline from "./timeline.js";
import * as tracks from "./tracks.js";
import * as inspector from "./inspector.js";
import * as lawrail from "./lawrail.js";
import * as keys from "./keys.js";
import * as shell from "./shell.js";
import * as util from "./util.js";
import { $, el, clear, mmss, mmssShort, num, escapeHtml } from "./util.js";

const OFFSET_MAX_MS = 100;      /* 4.2.10: the slider's own range, view only */
const RIG_POLL_MS = 5000;
const STATUS_CLIP = 240;
const MIN_CTX_W = 300, MAX_CTX_W = 720;
const MIN_DRAWER_H = 96, MAX_DRAWER_H = 460;

/* ── the host contract for the other builders ─────────────────────── */
const HOSTS = [
  { name: "palette", module: "./palette.js", host: "browser-host",
    owner: "the shape browser, the gesture palette and the presets (5, 6.2, 6.6)" },
  { name: "lanes", module: "./lanes.js", host: "lanestack-host",
    owner: "the lane stack: step grid <-> step string, onset mode (6.4)" },
  { name: "beamspace", module: "./beamspace.js", host: "beamspace-host",
    owner: "the beam-space canvas at fidelity 1 (6.3)" },
];
/* room.js (4.2.12) is deliberately NOT mounted in M1: R17 forbids drawing a
   mover cone or a ceiling pixel for a span the desk has not rendered, and
   the render service is M2. */

const mounted = {};

/** UX2 §6 — the desk's own words.  The engine's sentences are never
 *  rewritten here; only our labels are. */
const ZQ_TEXT =
  "<b>This fixture picks from 85 wheel shapes. You choose which one is "
  + "showing, its colour, size, position and spin &mdash; you cannot draw "
  + "geometry.</b><br><br>The ZQ03251 is a pattern-select fixture, not an "
  + "ILDA projector. The authorable space is which of 85 bench-catalogued "
  + "wheel shapes is showing (CH4 group + CH5 select), its colour band, "
  + "size, X/Y placement, static angle or free-running spin, y-flip, "
  + "per-unit addressing and one of seven symmetry modes &mdash; all as "
  + "automation over time, inside hard safety rules.<br><br>So laser design "
  + "is three verbs: <b>CHOOSE</b> (the SHAPES tab), <b>COMPOSE</b> (the "
  + "LASER DETAIL drawer), <b>SEE</b> (the BEAM tab).";

const LAYER_WORDS = { all: "all", statement: "looks", tick: "beat hits", gesture: "moves" };

/**
 * The shell's public surface.  A hosted module receives this object and
 * mounts itself into its host element:
 *     export function init(hostEl, ctx) { ... }
 * ctx = {store, api, transport, timeline, tracks, util, profile, on, emit}
 */
export const ctx = {
  store, api, transport, timeline, tracks, util,
  get profile() { return store.state.profile; },
  get catalogs() { return store.state.catalogs; },
  get shapes() { return (store.state.catalogs || {}).preview_recipes || {}; },
  get palettes() { return (store.state.catalogs || {}).palettes || {}; },
  get songT() { return transport.songT(); },
  on: store.on, emit: store.emit,
  xOf: timeline.xOf, tOf: timeline.tOf,
};

/** A hosted module mounts through `init(hostEl, ctx)` or any `mount*`
 *  export — the shell adapts to the module, never the other way round. */
function entryOf(mod) {
  if (typeof mod.init === "function") return mod.init;
  for (const k of Object.keys(mod)) {
    if (k.indexOf("mount") === 0 && typeof mod[k] === "function") return mod[k];
  }
  return null;
}

async function mountHosts() {
  for (const h of HOSTS) {
    const hostEl = $(h.host);
    if (!hostEl) continue;
    try {
      const mod = await import(h.module);
      const entry = entryOf(mod);
      if (!entry) throw new Error("no init() or mount*() export");
      clear(hostEl);
      mounted[h.name] = entry(hostEl, ctx) || mod;
    } catch (e) {
      clear(hostEl);
      hostEl.appendChild(el("div", { class: "host-empty", html:
        "<b>" + h.name.toUpperCase() + " not mounted.</b><br>"
        + escapeHtml(h.owner) + "<br><br>"
        + "expected <code>lightdesk/web/js/" + h.module.replace("./", "") + "</code> "
        + "exporting <code>init(hostEl, ctx)</code>.<br>"
        + '<span class="dim">' + escapeHtml(String(e.message || e)) + "</span><br><br>"
        + "The desk still opens, edits, plays and validates without it." }));
    }
  }
  window.LIGHTDESK = Object.assign(window.LIGHTDESK || {}, { ctx, mounted });
}

/* ══ boot ═══════════════════════════════════════════════════════════ */
let checksPane = null;      /* detached while the checks sheet is closed */

async function boot() {
  wireStatus();
  await store.boot();

  timeline.init();
  tracks.init();
  inspector.init();
  lawrail.init();
  keys.init();

  /* UX2 §9.1 A10: the resting screen carries zero law rows.  lawrail.js
     has its element references now, so the whole checks surface leaves the
     document until G puts it back inside the sheet. */
  checksPane = $("checks-pane");
  if (checksPane && checksPane.parentNode) checksPane.parentNode.removeChild(checksPane);

  wireCommandBar();
  wireStage();
  wireContext();
  wireStatusLine();
  wireSplitters();
  wireDrop();
  window.addEventListener("resize", () => requestAnimationFrame(relayoutSurfaces));
  registerCommands();
  await mountHosts();

  store.on("view", paintTransport);
  store.on("transport", () => { paintTransport(); shell.closePops(); });
  store.on("project", () => {
    paintTransport(); paintShowChips(); paintClock(transport.songT());
    syncEmptyTracks(); paintOnsetLegend(); paintWelcome();
  });
  store.on("selection", onSelection);
  store.on("busy", (b) => { document.body.style.cursor = b ? "progress" : ""; });
  store.on("refused", (r) => setStatus("Refused: " + r.why, "bad"));
  store.on("panic", () => { transport.pause(); api.rigPreview(-1); });
  store.on("precompute", runPrecompute);
  store.on("edited", paintShowChips);
  store.on("ui", onUiIntent);
  store.on("render.section", () => setStatus(
    "the full render is M2 — until it lands, nothing outside beam space is drawn "
    + "for a span this desk has not rendered (R17)", "warn"));
  store.on("drop.template", () => setStatus(
    "the RL-BRIEF drop template is M2 (8.2 item 5)", "warn"));

  pollRig();
  setInterval(pollRig, RIG_POLL_MS);
  frame();

  const online = await api.ping();
  paintBackendChip(online);
  paintWelcome();
  if (online) {
    const cur = await store.adoptCurrent();
    if (cur) {
      afterOpen(cur);
    } else if (await openOnBoot()) {
      /* `python -m lightdesk --open <key>` opened it; no dialog */
    } else {
      showWelcome(await safeList());
    }
  }
}

/** `--open <key>` reaches the front end as `/api/status.open_on_boot`. */
async function openOnBoot() {
  try {
    const st = await api.status();
    const key = st && st.open_on_boot;
    if (!key) return false;
    await openShow({ key });
    return true;
  } catch (e) {
    return false;
  }
}

function afterOpen(p) {
  setStatus("opened " + (p.header && p.header.song ? p.header.song : p.path)
    + " — " + (p.source_cues || []).length + " cues, "
    + ((p.counts && p.counts.expanded) || 0) + " events");
  store.fitAll();
  transport.load(p.header && p.header.source_file);
  collapseEmptyTracks(true);
  paintWelcome();
  gateCheck(p);
}

/* ── the animation loop: one rAF, playhead only (7.3) ─────────────── */
let lastPaintT = -1;
function frame() {
  requestAnimationFrame(frame);
  const t = transport.songT();
  if (t !== lastPaintT) {
    lastPaintT = t;
    timeline.drawPlayhead();
    tracks.drawOverlay();
    paintClock(t);
    if (transport.isPlaying()) store.ensureVisible(t);
    for (const k in mounted) {
      const m = mounted[k];
      if (m && typeof m.onTime === "function") {
        try { m.onTime(t); } catch (e) { /* a hosted module never stops the clock */ }
      }
    }
  }
}

/* ══ 1. THE COMMAND BAR (UX2 §5.1) ══════════════════════════════════ */
function wireCommandBar() {
  $("btn-play").addEventListener("click", () => transport.toggle());
  $("clock").addEventListener("click", cycleClock);
  $("show-title").addEventListener("click", async () => showSheet(await safeList()));
  $("file-chip").addEventListener("click", publishFlow);
  $("btn-save").addEventListener("click", () => store.save({}));
  $("btn-loop").addEventListener("click", toggleLoop);
  $("btn-snap").addEventListener("click", () => shell.showPop("pop-snap", $("btn-snap")));
  $("btn-more").addEventListener("click", () => shell.menu($("btn-more"), deskMenu()));

  const snap = $("snap-target");
  const fillSnap = () => {
    clear(snap);
    for (const s of store.snapTargets()) {
      snap.appendChild(el("option", {
        value: s, text: snapWord(s), selected: s === store.state.view.snap }));
    }
  };
  fillSnap();
  store.on("catalog", fillSnap);
  store.on("project", fillSnap);
  snap.addEventListener("change", () => {
    store.state.view.snap = snap.value; store.emit("view");
  });
  $("snap-strength").addEventListener("change", (e) => {
    store.state.view.snapStrength = e.target.value;
    store.emit("view");
  });

  const off = $("offset-slider");
  off.min = String(-OFFSET_MAX_MS);
  off.max = String(OFFSET_MAX_MS);
  off.value = String(store.state.view.offsetMs || 0);
  off.addEventListener("input", () => {
    transport.setOffsetMs(Number(off.value));
    $("offset-val").textContent = off.value + " ms";
  });

  paintTransport();
  paintShowChips();
}

/** `ONSET:kick` is not a word.  `kick hits` is. */
function snapWord(s) {
  if (!s) return "—";
  if (String(s).indexOf("ONSET:") === 0) return String(s).slice("ONSET:".length) + " hits";
  return String(s);
}

const CLOCK_MODES = ["bars", "seconds", "output"];
let clockMode = 0;
function cycleClock() {
  clockMode = (clockMode + 1) % CLOCK_MODES.length;
  paintClock(transport.songT());
  setStatus("the small line now shows " + (CLOCK_MODES[clockMode] === "bars"
    ? "bars and beats" : (CLOCK_MODES[clockMode] === "seconds"
      ? "seconds" : "the instant the light leaves the desk")));
}

function toggleLoop() {
  const V = store.state.view;
  if (V.loop) transport.setLoop(0, 0);
  else {
    const s = store.sectionAt(transport.songT());
    if (s) transport.setLoop(s.t0, s.t1);
    else transport.setLoop(V.t0, V.t1);
  }
}

function paintTransport() {
  const V = store.state.view;
  const play = $("btn-play");
  play.textContent = transport.isPlaying() ? "❚❚" : "▶";
  play.className = "cb-play" + (transport.isPlaying() ? " on" : "");
  const loop = $("btn-loop");
  loop.className = "cb-btn" + (V.loop ? " on" : "");
  $("loop-span").textContent = V.loop ? loopWord(V.loop) : "off";
  $("time-base").textContent = V.timeBase === "wire" ? "OUTPUT TIME" : "MUSIC TIME";
  $("time-base").className = "pill" + (V.timeBase === "wire" ? " on" : "");
  $("snap-label").textContent = snapWord(V.snap);
  $("snap-target").value = V.snap;
  $("snap-strength").value = V.snapStrength;
  $("layer-focus").value = V.layerFocus;
  $("offset-slider").value = String(V.offsetMs || 0);
  $("offset-val").textContent = (V.offsetMs || 0) + " ms";
  $("time-total").textContent = "/ " + mmssShort(store.duration());
}

/** `LOOP · build1 68→90` — the state is a word, not a highlight (§7.4). */
function loopWord(L) {
  const s = store.sectionAt(L.t0);
  const span = mmssShort(L.t0) + "→" + mmssShort(L.t1);
  return s ? (s.name + " " + span) : span;
}

function paintClock(t) {
  $("time-main").textContent = mmss(t);
  const b = store.barOf(t);
  const g = store.grid();
  const mode = CLOCK_MODES[clockMode];
  let small = "—";
  if (mode === "bars") small = g ? ("bar " + b.bar + "." + num(b.beat16, 2)) : "no grid";
  else if (mode === "seconds") small = num(t, 3) + " s";
  else {
    const i = transport.frameIndex(t, "lasers");
    small = i === null ? "no output clock" : ("light leaves at output row " + i);
  }
  $("time-bars").textContent = small;
  const s = store.sectionAt(t);
  $("time-base-note").textContent = s ? s.name : "";
}

/* ══ 2. THE STAGE ═══════════════════════════════════════════════════ */
function wireStage() {
  $("time-base").addEventListener("click", () => {
    const V = store.state.view;
    V.timeBase = V.timeBase === "sound" ? "wire" : "sound";
    store.emit("view");
    setStatus(V.timeBase === "wire"
      ? "OUTPUT TIME: the ruler now labels the frame that PRODUCED the light you "
        + "see. The file is unchanged — there is no control that compensates in it."
      : "MUSIC TIME: the authored instant, which is what the file says.");
  });

  $("btn-stems").addEventListener("click", () => shell.showPop("pop-stems", $("btn-stems")));
  $("empty-tracks").addEventListener("click", () => collapseEmptyTracks(!emptyHidden));
  $("btn-tracks").addEventListener("click", openTrackMenu);

  $("layer-focus").addEventListener("change", (e) => {
    store.state.view.layerFocus = e.target.value;
    store.emit("view");
    setStatus("Lasers: " + LAYER_WORDS[e.target.value]);
  });

  store.on("stems", paintStems);
  store.on("project", paintStems);
  store.on("view", paintOnsetLegend);
  paintStems();
  paintOnsetLegend();
  paintTrackFoot();
}

/**
 * 7.4 — the stem lanes are OPTIONAL and come from the cache
 * `tools/transcribe_lanes.py` already built.  The known separation
 * failures are shown, never papered over.
 */
function paintStems() {
  const host = $("stem-toggles");
  if (!host) return;
  const info = timeline.stems();
  const btn = $("btn-stems");
  if (btn) btn.hidden = !info;
  clear(host);
  const have = (info && info.stems) || {};
  const names = Object.keys(have);
  if (!names.length) {
    host.appendChild(el("span", { class: "dim", text: "none cached" }));
    return;
  }
  for (const nm of names) {
    if (!have[nm]) continue;
    const on = store.state.view.stems.indexOf(nm) >= 0;
    const caveat = (info.caveats || {})[nm] || "";
    host.appendChild(el("button", {
      class: "chip" + (on ? " ok" : ""),
      text: nm,
      title: caveat ? ("known separation failure: " + caveat) : "stem waveform lane",
      onclick: () => {
        const list = store.state.view.stems;
        const i = list.indexOf(nm);
        if (i >= 0) list.splice(i, 1); else list.push(nm);
        store.emit("view");
        paintStems();
      },
    }));
  }
}

/** UX2 §4.5 (D9): the onset lane names live in the gutter, not painted
 *  into the canvas at x=0, and the 208x266 block of black is gone. */
function paintOnsetLegend() {
  const host = $("onset-legend");
  if (!host) return;
  clear(host);
  for (const lane of store.onsetLanes()) {
    host.appendChild(el("div", { class: "onset-name", text: lane,
      title: onsetLaneWhy(lane) }));
  }
}

/** The ribbon draws two states and a newcomer cannot read either of them
    off the pixels.  One sentence per lane, in the tooltip, costs nothing on
    the screen: a HOLLOW tick is an onset no laser event answers within a
    1/32 (L5, and the contract calls that the most valuable thing on this
    screen); a filled tick is answered. */
function onsetLaneWhy(lane) {
  if (lane === "wub_lfo") {
    return "the wub LFO: each block is one measured rate segment, labelled "
      + "with the rate the transcriber published. Nothing here is authored.";
  }
  return lane + " hits, as the transcriber heard them. A FILLED tick is "
    + "answered by a laser event within a 1/32; a HOLLOW one is not (L5). "
    + "Height is how loud the hit is; a dim tick is a less confident one.";
}
/* ── empty tracks collapse into one summary row (UX2 §4.5) ────────── */
let emptyHidden = false;
let fullOrder = null;

/** store.js derives `trackCounts` when the cues land; the open payload
 *  itself carries none, so a foot row painted before then must say
 *  nothing rather than call every track empty. */
function trackCounts() {
  const p = store.state.project || {};
  if (p.trackCounts && Object.keys(p.trackCounts).length) return p.trackCounts;
  const out = {};
  for (const c of (p.source_cues || [])) out[c.track] = (out[c.track] || 0) + 1;
  return out;
}

/** The full track list is the catalogue's, never the collapsed view's —
 *  otherwise one collapse would swallow the tracks it just hid. */
function allTracks() {
  const cat = (store.state.catalogs && store.state.catalogs.tracks) || null;
  return (cat && cat.length ? cat : store.trackOrder()).slice();
}

function collapseEmptyTracks(hide) {
  const p = store.state.project;
  if (!p) return;
  const counts = trackCounts();
  if (!Object.keys(counts).length) return;   /* the cues are not in yet */
  fullOrder = allTracks();
  const empties = fullOrder.filter((t) => !counts[t]);
  emptyHidden = !!hide && empties.length > 0;
  store.state.view.trackOrder = emptyHidden
    ? fullOrder.filter((t) => counts[t]) : fullOrder.slice();
  store.emit("view");
  paintTrackFoot();
}

/** Re-run when the cue list arrives, so the summary row is right whether
 *  the show was opened here or adopted from a desk that was already up. */
function syncEmptyTracks() {
  if (!store.state.project) {
    fullOrder = null; emptyHidden = false; paintTrackFoot(); return;
  }
  if (fullOrder === null) { collapseEmptyTracks(true); return; }
  paintTrackFoot();
}

function paintTrackFoot() {
  const btn = $("empty-tracks");
  if (!btn) return;
  const p = store.state.project;
  const counts = trackCounts();
  if (!p || !Object.keys(counts).length) { btn.textContent = ""; return; }
  const empties = (fullOrder || allTracks()).filter((t) => !counts[t]);
  if (!empties.length) { btn.textContent = ""; return; }
  btn.textContent = emptyHidden
    ? (empties.length + " empty tracks — " + empties.join(", "))
    : ("hide " + empties.length + " empty tracks");
  btn.title = emptyHidden
    ? "these tracks have no cues on this show — click to show them anyway"
    : "click to collapse them back into one row";
}

/** The track menu: the laser layer filter, the mutes and the solos.
 *  UX2 §5.1 puts the layer filter beside the lasers; it is here because
 *  the track column is builder B's markup — the chip lands on the LASERS
 *  header the moment tracks.js calls `LIGHTDESK.setLayerFocus`. */
function openTrackMenu() {
  const host = $("track-menu");
  clear(host);
  const S = store.state.session;
  host.appendChild(el("div", { class: "pop-head", text: "tracks" }));
  for (const tr of store.trackOrder()) {
    host.appendChild(el("button", {
      class: "menu-item", onclick: () => {
        store.toggleMute(tr); openTrackMenu();
      },
    }, [
      el("span", { text: tr }),
      el("kbd", { text: S.mute.has(tr) ? "muted" : (S.solo.has(tr) ? "solo" : "on") }),
    ]));
  }
  host.appendChild(el("div", { class: "pop-sep" }));
  host.appendChild(el("button", {
    class: "menu-item",
    onclick: () => { S.mute.clear(); S.solo.clear(); store.emit("view"); openTrackMenu(); },
  }, [el("span", { text: "Unmute and unsolo everything" }), el("kbd", { text: "Alt+M" })]));
  shell.showPop("pop-tracks", $("btn-tracks"));
}

/* ══ 3. THE CONTEXT PANEL AND THE DRAWER (UX2 §3.1) ═════════════════ */
let ctxTab = "cue";
let ctxPinned = false;      /* the panel was opened by hand, not by a selection */
let focusMode = false;      /* `\` — full-width stage without losing the selection */

function wireContext() {
  for (const b of document.querySelectorAll("#ctx-tabs .tab")) {
    b.addEventListener("click", () => setTab(b.dataset.tab));
  }
  $("ctx-close").addEventListener("click", () => { ctxPinned = false; focusMode = true; layoutPanels(); });
  $("ctx-help").addEventListener("click", () => shell.sheet(
    "What this fixture can and cannot do",
    el("div", { class: "hint", html: ZQ_TEXT }), [{ label: "Close" }]));
  $("drawer-close").addEventListener("click", () => { drawerOff = true; layoutPanels(); });
  layoutPanels();
}

function setTab(name) {
  ctxTab = name;
  ctxPinned = true;
  focusMode = false;
  layoutPanels();
}

let drawerOff = false;

function selectedLaserCue() {
  for (const c of store.selectedCues()) if (c.track === "lasers") return c;
  return null;
}

function onSelection() {
  const cues = store.selectedCues();
  if (cues.length) {
    focusMode = false;
    drawerOff = false;
    if (ctxTab === "shapes") ctxTab = "cue";
    if (ctxTab === "beam" && !selectedLaserCue()) ctxTab = "cue";
  }
  layoutPanels();
}

/** Mechanical and predictable, never clever (UX2 §3.1's table). */
function layoutPanels() {
  const sel = store.selectedCues();
  const laser = selectedLaserCue();
  const wantCtx = !focusMode && (ctxPinned || sel.length > 0);
  const wantDrawer = !focusMode && !drawerOff && !!laser;

  const geometryChanged = (wantCtx !== lastCtx || wantDrawer !== lastDrawer);
  lastCtx = wantCtx; lastDrawer = wantDrawer;

  $("context").hidden = !wantCtx;
  $("ctx-split").hidden = !wantCtx;
  $("drawer").hidden = !wantDrawer;
  $("drawer-split").hidden = !wantDrawer;

  for (const b of document.querySelectorAll("#ctx-tabs .tab")) {
    b.className = "tab" + (b.dataset.tab === ctxTab ? " on" : "");
  }
  for (const p of document.querySelectorAll(".ctx-pane")) {
    p.className = "ctx-pane" + (p.dataset.pane === ctxTab ? " on" : "");
  }
  /* the drawer header names the CUE, not the window: lanes.js already
     prints the bars/BPM/events line, and printing it twice is D6 */
  if (wantDrawer) {
    const b = store.barOf(laser.t_s);
    $("lanestack-title").textContent = laser.track + " · " + laser.action
      + " #" + laser.i + (store.grid() ? ("  ·  bar " + b.bar + "." + num(b.beat16, 2)) : "");
  }
  /* Every surface below the panel just changed size.  A canvas that was
     measured while its host was hidden — or that was fitted to the taller
     stage before the drawer opened — is stale by exactly the delta, and a
     stale lane canvas draws the rows at the wrong pitch.  Re-measure after
     the browser has applied the new grid, not before. */
  /* only when the stage actually changed size: re-measuring on every
     selection would re-read the peak pyramid and blank the waveform for a
     frame each time a cue is clicked */
  if (geometryChanged) requestAnimationFrame(relayoutSurfaces);
}
let lastCtx = false, lastDrawer = false;

let relayouting = false;
function relayoutSurfaces() {
  if (relayouting) return;      /* the synthetic resize must not re-enter */
  relayouting = true;
  window.dispatchEvent(new Event("resize"));
  timeline.invalidate();
  timeline.scheduleDraw();
  /* layout() shares the viewport out by track density, so the HEADERS
     have to be re-placed with it or the name column drifts off its lane */
  try { tracks.layout(); tracks.renderHeaders(); }
  catch (e) { /* the shell never dies on a redraw */ }
  tracks.scheduleDraw();
  for (const k in mounted) {
    const m = mounted[k];
    if (m && typeof m.onResize === "function") {
      try { m.onResize(); } catch (e) { /* nor on a hosted module's */ }
    }
  }
  relayouting = false;
}

/** keys.js publishes intents rather than importing the shell, so the two
 *  modules never form a cycle. */
function onUiIntent(m) {
  const what = m && m.do;
  if (what === "panel") { ctxPinned = true; focusMode = false; layoutPanels(); }
  else if (what === "shapes") setTab("shapes");
  else if (what === "beam") setTab("beam");
  else if (what === "cue") setTab("cue");
  else if (what === "drawer") { drawerOff = !drawerOff; focusMode = false; layoutPanels(); }
  else if (what === "focus") { focusMode = !focusMode; layoutPanels(); }
  else if (what === "onsets") {
    document.body.classList.toggle("no-onsets");
    timeline.invalidate(); timeline.scheduleDraw();
    setStatus(document.body.classList.contains("no-onsets")
      ? "onset lanes hidden — O brings them back" : "onset lanes shown");
  }
  else if (what === "timebase") $("time-base").click();
  else if (what === "snap") shell.showPop("pop-snap", $("btn-snap"));
  else if (what === "checks") openChecks();
  else if (what === "keys") keys.showKeys();
  else if (what === "palette") shell.openPalette();
  else if (what === "menu") shell.menu($("btn-more"), deskMenu());
  else if (what === "open") openShowSheet();
}

/* ══ 4. THE STATUS LINE (UX2 §7.5) ══════════════════════════════════ */
function wireStatusLine() {
  /* The three law slots — the verdict, the contrast figure and the one
     chip — are PUBLISHED here and FILLED by lawrail.js, which owns the
     law report and the engine's own words for it (4.5.1, F9).  The shell
     owns exactly one of them: the expander, because "the sheet is open"
     is a layout state, not a law state. */
  $("status-expand").addEventListener("click", () => openChecks());
  $("btn-undo").addEventListener("click", () => store.undo());
  $("btn-redo").addEventListener("click", () => store.redo());
  $("btn-keys").addEventListener("click", () => keys.showKeys());
  $("chip-backend").addEventListener("click", connectionsSheet);
  $("chip-rig").addEventListener("click", connectionsSheet);
}

/* ── row 2: the message line ──────────────────────────────────────── */
function wireStatus() {
  store.on("status", (s) => setStatus(s.msg, s.kind));
  store.on("degraded", () => {
    const n = store.state.degraded.length;
    $("status-cmds").innerHTML = n ? "<code>" + n + " degraded</code>" : "";
    paintWelcome();
  });
}

export function setStatus(msg, kind) {
  const n = $("status-msg");
  if (!n) return;
  n.textContent = msg;
  n.className = kind || "";
}

/* ══ 5. FILE: open / save / publish / diff / history ════════════════ */
async function safeList() {
  try {
    const r = await api.listShows();
    return r.shows || r || [];
  } catch (e) {
    setStatus("cannot list shows: " + (e.detail || e.message), "bad");
    return null;
  }
}

async function openShowSheet() { showSheet(await safeList()); }

/** UX2 §8: artist and title first, the key second, the path a tooltip;
 *  ARMED shows first, drafts behind one disclosure with the reason. */
function showList(list, onPick) {
  const box = el("div", { class: "show-list" });
  if (!list || !list.length) {
    box.appendChild(el("div", { class: "cmdk-empty", text: "no shows in docs/shows/" }));
    return box;
  }
  const armed = [], drafts = [];
  for (const s of list) {
    const path = s.path || String(s);
    const draft = s.draft !== undefined ? !!s.draft
      : String(path).split(/[\\/]/).pop().charAt(0) === "_";
    (draft ? drafts : armed).push(s);
  }
  const row = (s, draft) => el("button", {
    class: "show-row " + (draft ? "draft" : "armed"),
    title: s.path || "",
    onclick: () => onPick(s),
  }, [
    el("span", { class: "s-title", text: s.song || s.key || s.path }),
    el("span", { class: "s-key", text: s.key || "" }),
    el("span", { class: "s-state", text: draft ? "DRAFT" : "ARMED" }),
  ]);
  for (const s of armed) box.appendChild(row(s, false));
  if (drafts.length) {
    const holder = el("div");
    const dis = el("button", { class: "show-disclose", onclick: () => {
      const open = holder.childElementCount > 0;
      clear(holder);
      if (!open) for (const s of drafts) holder.appendChild(row(s, true));
      dis.firstChild.textContent = (open ? "▸ " : "▾ ") + drafts.length + " drafts";
    } }, [
      el("span", { text: "▸ " + drafts.length + " drafts" }),
      el("span", { class: "s-key", text: "filenames start with _, so the rig will never play them" }),
    ]);
    box.appendChild(dis);
    box.appendChild(holder);
  }
  return box;
}

function showSheet(list) {
  if (!list) return;
  shell.sheet("Open a show", showList(list, (s) => { shell.closeSheet(); openShow(s); }),
    [{ label: "Close" }]);
}

/** First run: the stage IS the welcome screen — no desk behind it (§8). */
function showWelcome(list) {
  const host = $("welcome-list");
  clear(host);
  host.appendChild(showList(list, (s) => openShow(s)));
  paintWelcome();
}

function paintWelcome() {
  const w = $("welcome");
  const open = !!store.state.project;
  w.hidden = open;
  document.body.classList.toggle("no-show", !open);
  const d = $("welcome-degraded");
  const list = store.state.degraded || [];
  d.textContent = list.length ? list.join("  ·  ") : "";
  /* closing a show puts the welcome screen back, and it must not come
     back empty: fill the list the first time it is needed */
  if (!open && !$("welcome-list").childElementCount) {
    safeList().then((l) => { if (l && !store.state.project) showWelcome(l); });
  }
}

async function openShow(s) {
  const what = typeof s === "string" ? { key: s } : (s.key ? { key: s.key } : { path: s.path });
  try {
    shell.closeSheet();
    setStatus("opening " + (what.key || what.path) + " …");
    const p = await store.openShow(what);
    afterOpen(p);
  } catch (e) {
    setStatus("open refused: " + (e.detail || e.message), "bad");
  }
}

/** 7.1's gates, surfaced as loud state rather than as a blocked app. */
function gateCheck(p) {
  const missing = [];
  const chips = store.state.chips || {};
  if (!store.state.annex || store.state.annex.present === false) {
    missing.push("the transcription annex (docs/shows/&lt;song&gt;_timeline.json)");
  }
  if (chips.content_key && chips.content_key.ok === false) {
    missing.push("a content key in songbrain/db.npz");
  }
  if (chips.anchors && chips.anchors.ok === false) {
    missing.push("a fresh .anchors.npz — run precompute (Ctrl+Shift+P)");
  }
  if (!missing.length) return;
  shell.sheet("This show is not ready to fire", el("div", { class: "hint", html:
    "This show is missing:<br><b>" + missing.map(escapeHtml).join("</b><br><b>") + "</b><br><br>"
    + "CHOREO_PROCESS 1.3: <b>no annex, no timeline.</b> A song absent from the "
    + "fingerprint index is not poorly recognised, it is ABSENT, and not one "
    + "authored cue can fire.<br><br>"
    + "The file still opens and edits; the onset ribbons, the answered/unanswered "
    + "overlay and PUBLISH stay unavailable until the pipeline is complete." }),
    [{ label: "Understood" }]);
}

function paintShowChips() {
  const p = store.state.project;
  const title = $("show-title"), chip = $("file-chip"), save = $("btn-save");
  /* UX2 §8 (E1): before a show is open the bar carries four things —
     play, the clock, the title button and the desk menu.  A loop span and
     a snap target with no show to apply them to are noise. */
  if (!p) {
    title.textContent = "no show open";
    chip.hidden = true;
    save.hidden = true;
    $("btn-loop").hidden = true;
    $("btn-snap").hidden = true;
    $("btn-undo").hidden = true;
    $("btn-redo").hidden = true;
    return;
  }
  chip.hidden = false;
  save.hidden = false;
  $("btn-loop").hidden = false;
  $("btn-snap").hidden = false;
  const base = String(p.path || "").split(/[\\/]/).pop();
  const draft = p.draft !== undefined ? p.draft : base.charAt(0) === "_";
  title.textContent = (p.header && p.header.song) || p.key || base;
  title.title = p.path || "";
  chip.textContent = draft ? "DRAFT" : "ARMED";
  chip.className = "cb-state " + (draft ? "draft" : "armed");
  chip.title = draft
    ? "filename starts with _, so the rig will never play it. Publish to arm."
    : "the rig will play this show. Saving re-runs expand and precompute (R2).";
  const u = (p.undo && p.undo.undo) || [];
  const r = (p.undo && p.undo.redo) || [];
  save.textContent = p.dirty ? (u.length ? u.length + " unsaved" : "unsaved") : "saved";
  save.className = "cb-save" + (p.dirty ? " dirty" : "");
  const undo = $("btn-undo"), redo = $("btn-redo");
  undo.hidden = !u.length;
  redo.hidden = !r.length;
  if (u.length) undo.textContent = String(u[u.length - 1].label || u[u.length - 1].op || "undo") + " · undo";
}

function publishFlow() {
  const p = store.state.project;
  if (!p) return;
  shell.sheet("Publish — drop the _ and arm it", el("div", { class: "hint", html:
    "PUBLISH is a rename. The button runs <code>expand</code>, "
    + "<code>precompute</code> and <code>laws</code> in that order and "
    + "<b>refuses to rename if any of them fails or if laws is not READY</b> (R1)."
    + "<br><br>That turns the most dangerous failure this repo has — shipping a "
    + "show whose .anchors.npz is stale, which means the show never reaches "
    + "LOCKED_HARD and <b>not one cue fires, invisibly</b> — into a button that "
    + "cannot be pressed wrong." }),
    [{ label: "Cancel" }, { label: "Run the gate", kind: "warn", fn: () => { store.publish(); } }]);
}

async function showDiff() {
  try {
    const d = await api.diff();
    const text = typeof d === "string" ? d : (d.diff || "");
    const box = el("div", { class: "mono" });
    if (!text.trim()) box.appendChild(el("div", { class: "hint", text: "no change against the file on disk." }));
    for (const line of text.split("\n")) {
      const cls = line.startsWith("+") ? "add" : (line.startsWith("-") ? "del"
        : (line.startsWith("@@") ? "hunk" : ""));
      box.appendChild(el("div", { class: cls, text: line }));
    }
    shell.sheet("Compare with the saved file", box, [{ label: "Close" }]);
  } catch (e) {
    setStatus("compare unavailable: " + (e.detail || e.message), "warn");
  }
}

async function showHistory() {
  let items = [];
  try { const h = await api.history(); items = h.entries || h || []; }
  catch (e) { setStatus("history unavailable: " + (e.detail || e.message), "warn"); return; }
  const list = el("div", { id: "history-list" });
  items.forEach((it, i) => {
    list.appendChild(el("div", {
      class: "hist-item" + (it.future ? " future" : ""),
      text: (i + 1) + ".  " + (it.label || it.op || "(unnamed)"),
    }));
  });
  shell.sheet("History", list, [{ label: "Close" }]);
}

async function runPrecompute() {
  try {
    setStatus("precompute …");
    const r = await api.precompute();
    setStatus("precompute: " + (r.summary || JSON.stringify(r)).slice(0, STATUS_CLIP));
    store.refreshChips();
  } catch (e) { setStatus("precompute failed: " + (e.detail || e.message), "bad"); }
}

/* ══ 6. THE CHECKS SHEET ════════════════════════════════════════════ */
export function openChecks(tab) {
  if (!checksPane) return;
  const body = el("div", { style: "height:100%" });
  body.appendChild(checksPane);
  checksPane.classList.add("open");
  shell.sheet("Checks", body, [{ label: "Close" }]);
  wireChecksTabs();
  setChecksTab(tab || "rows");
  store.runLaws();
}

let checksWired = false;
function wireChecksTabs() {
  if (checksWired) return;
  checksWired = true;
  for (const b of checksPane.querySelectorAll("#checks-tabs .tab")) {
    b.addEventListener("click", () => setChecksTab(b.dataset.sheet));
  }
}

function setChecksTab(name) {
  const map = { rows: "law-rows", meters: "law-meters", header: "law-chips" };
  for (const b of checksPane.querySelectorAll("#checks-tabs .tab")) {
    b.className = "tab" + (b.dataset.sheet === name ? " on" : "");
  }
  for (const k in map) {
    const n = checksPane.querySelector("#" + map[k]);
    if (n) n.className = (k === name ? "on" : "");
  }
}

function connectionsSheet() {
  const rows = el("div", { class: "hint" });
  rows.appendChild(el("div", { text: $("chip-backend").hidden
    ? "Desk ↔ server: connected." : "Desk lost the server. Start it: .venv\\Scripts\\python.exe -m lightdesk" }));
  rows.appendChild(el("div", { text: $("chip-rig").hidden
    ? "Rig: soundserver is listening on 8765."
    : "Rig not listening — soundserver is down. LIGHTDESK never opens an Art-Net "
      + "socket, so there is no fallback and there must not be one." }));
  shell.sheet("Connections", rows, [{ label: "Close" }]);
}

/* ══ 7. THE DESK MENU (UX2 §5.1) ════════════════════════════════════ */
function deskMenu() {
  return [
    { head: "show" },
    { label: "Open…", kbd: "Ctrl+O", fn: openShowSheet },
    { label: "Save", kbd: "Ctrl+S", fn: () => store.save({}) },
    { label: "Save as…", kbd: "Ctrl+Shift+S", fn: () => store.save({ save_as: true }) },
    { label: "Compare with saved file", fn: showDiff },
    { label: "History…", fn: showHistory },
    { sep: true },
    { head: "edit" },
    { label: "Undo", kbd: "Ctrl+Z", fn: () => store.undo() },
    { label: "Redo", kbd: "Ctrl+Shift+Z", fn: () => store.redo() },
    { sep: true },
    { head: "go" },
    { label: "Go to start", kbd: ",", fn: () => transport.stop() },
    { label: "Fit the whole song", kbd: "F", fn: () => store.fitAll() },
    { label: "Go to anything…", kbd: "Ctrl+K", fn: () => shell.openPalette() },
    { sep: true },
    { head: "this machine" },
    { label: "Audio delay…", fn: () => shell.showPop("pop-delay", $("btn-more")) },
    { label: "Preview detail…", fn: previewDetail },
    { label: "Connections", fn: connectionsSheet },
    { sep: true },
    { head: "check" },
    { label: "Check now", kbd: "G", fn: () => openChecks() },
    { label: "Cue sheet (what a human diffs)", fn: () => { openChecks(); $("btn-cuesheet").click(); } },
    { label: "Run precompute", kbd: "Ctrl+Shift+P", fn: () => store.emit("precompute") },
    { sep: true },
    { label: "Keyboard…", kbd: "?", fn: () => keys.showKeys() },
    { label: "What this fixture can do", fn: () => shell.sheet(
      "What this fixture can and cannot do",
      el("div", { class: "hint", html: ZQ_TEXT }), [{ label: "Close" }]) },
    { label: "About LIGHTDESK", fn: aboutSheet },
  ];
}

function previewDetail() {
  shell.sheet("Preview detail", el("div", { class: "hint", html:
    "<b>Exact at the playhead.</b><br><br>The beam view is built from the "
    + "engine's own schedule, with the extent rule applied — it is not a "
    + "re-implementation and it is not an approximation.<br><br>"
    + "Detail level: <b>exact (1 of 3)</b>. The coarser levels exist for spans "
    + "the desk has not rendered, and R17 forbids drawing those at all until "
    + "the render service lands." }), [{ label: "Close" }]);
}

function aboutSheet() {
  shell.sheet("LIGHTDESK", el("div", { class: "hint", html:
    "<b>LIGHTDESK</b> — the show authoring desk.<br><br>"
    + "It edits <code>docs/shows/&lt;song&gt;.timecode.json</code>, the same "
    + "file the engine plays, on one ruler with the music.<br><br>"
    + "It never opens an Art-Net socket and it never says READY: the file is "
    + "one verdict of three, and the desk prints the two commands it does not "
    + "run (R8).<br><br>Layout: docs/design/UX2.md. Contract: "
    + "docs/design/LIGHTDESK.md." }), [{ label: "Close" }]);
}

/* ══ 8. Ctrl+K — every menu item, every show, every check row ═══════ */
function registerCommands() {
  shell.registerCommands(() => deskMenu()
    .filter((m) => m.label)
    .map((m) => ({ label: m.label, group: "menu", kbd: m.kbd, run: m.fn })));

  shell.registerCommands(() => (store.state.laws && store.state.laws.rows ? store.state.laws.rows : [])
    .map((r) => ({
      label: r.name, group: "check " + r.law,
      kbd: r.ok ? "" : (r.severity === "error" ? "FAIL" : "WARN"),
      run: () => { openChecks("rows"); },
    })));

  shell.registerCommands(() => cachedShows.map((s) => ({
    label: s.song || s.key, group: "show", kbd: s.draft ? "draft" : "",
    run: () => openShow(s),
  })));

  shell.registerCommands(() => store.trackOrder().map((t) => ({
    label: "Focus track: " + t, group: "track",
    run: () => { store.state.view.focusTrack = t; store.emit("view"); },
  })));

  safeList().then((l) => { cachedShows = l || []; });
}
let cachedShows = [];

/* ══ 9. splitters ═══════════════════════════════════════════════════ */
function wireSplitters() {
  drag("ctx-split", "--ctx-w", -1, MIN_CTX_W, MAX_CTX_W, "x");
  drag("drawer-split", "--drawer-h", -1, MIN_DRAWER_H, MAX_DRAWER_H, "y");
}
function drag(id, varName, sign, lo, hi, axis) {
  const node = $(id);
  if (!node) return;
  node.addEventListener("pointerdown", (e) => {
    e.preventDefault();
    const p0 = axis === "x" ? e.clientX : e.clientY;
    const w0 = parseFloat(getComputedStyle(document.documentElement).getPropertyValue(varName));
    const mv = (ev) => {
      const p = axis === "x" ? ev.clientX : ev.clientY;
      const w = Math.max(lo, Math.min(hi, w0 + sign * (p - p0)));
      document.documentElement.style.setProperty(varName, w + "px");
      timeline.invalidate();
      timeline.scheduleDraw();
      tracks.scheduleDraw();
    };
    const up = () => {
      window.removeEventListener("pointermove", mv);
      window.removeEventListener("pointerup", up);
    };
    window.addEventListener("pointermove", mv);
    window.addEventListener("pointerup", up);
  });
}

/* ══ 10. WAV import (7.1) ═══════════════════════════════════════════ */
function wireDrop() {
  window.addEventListener("dragover", (e) => { e.preventDefault(); });
  window.addEventListener("drop", async (e) => {
    e.preventDefault();
    const f = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0];
    if (!f) return;
    if (!/\.wav$/i.test(f.name)) { setStatus("only a WAV can be imported (7.1)", "warn"); return; }
    importGates(f.name);
  });
}

async function importGates(name) {
  /* 7.1: the pipeline requires the WAV to live in music/ and to be indexed
     by songbrain.build_db, so the browser must NOT be able to open a file
     anywhere — a native dialog would invite the exact mistake
     CHOREO_PROCESS 1.2 warns about. The desk names the gates instead. */
  let list = [];
  try { const r = await api.audioInfo({}); list = (r && r.wavs) || []; } catch (e) { list = []; }
  shell.sheet("Before this WAV can be used", el("div", { class: "hint", html:
    "<b>" + escapeHtml(name) + "</b> was dropped, and LIGHTDESK does not "
    + "copy it in.<br><br>The pipeline needs it in <code>music/</code> and "
    + "indexed, in this order, each a visible gate:<br><br>"
    + "1. confirm the master — the published title, the published duration "
    + "and the WAV's own length, side by side<br>"
    + "2. <code>.venv\\Scripts\\python.exe -m songbrain.build_db</code> — "
    + "a song absent from the index is not poorly recognised, it is ABSENT, "
    + "and not one authored cue can fire<br>"
    + "3. <code>docs/shows/&lt;song&gt;_timeline.json</code> — <b>no annex, "
    + "no timeline</b> (CHOREO_PROCESS 1.3)<br>"
    + "4. <code>tools/transcribe_lanes.py</code>, and the operator listens "
    + "to <code>logs/gate/lanes_&lt;tag&gt;_click.wav</code> before the drop "
    + "tools unlock — the one stage where a human ear is the gate"
    + (list.length ? "<br><br><span class=\"dim\">music/ currently holds "
        + list.length + " WAV(s)</span>" : "") }),
    [{ label: "Understood" }]);
}

/* ══ 11. connections ════════════════════════════════════════════════ */
function paintBackendChip(ok) {
  const c = $("chip-backend");
  const partial = ok && api.missing.size;
  c.hidden = !!ok && !partial;
  c.textContent = ok ? (api.missing.size + " routes missing") : "Desk lost the server";
  c.className = "st-alarm" + (partial ? " warn" : "");
  c.title = ok
    ? Array.from(api.missing).join("\n")
    : "start it: .venv\\Scripts\\python.exe -m lightdesk";
}

async function pollRig() {
  const c = $("chip-rig");
  const s = await api.rigStatus();
  const ok = s && (s.ok === true || s.running === true);
  c.hidden = !!ok;
  c.textContent = "Rig not listening — soundserver is down";
  c.className = "st-alarm warn";
  c.title = "soundserver is not running. LIGHTDESK never opens an Art-Net socket "
    + "(0.2), so there is no fallback and there must not be one.";
  paintBackendChip(api.online());
}

/* the shell's own back door for builder B: a filter chip drawn on the
   LASERS track header can set the layer focus without importing main.js */
window.LIGHTDESK = Object.assign(window.LIGHTDESK || {}, {
  setLayerFocus(name) {
    store.state.view.layerFocus = name;
    const sel = $("layer-focus");
    if (sel) sel.value = name;
    store.emit("view");
  },
  layerWords: LAYER_WORDS,
});

boot();
