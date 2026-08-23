/* ══════════════════════════════════════════════════════════════════════
   main.js — the application shell.  LIGHTDESK.md 4.1, 4.2.1, 2.4.3.

   Owns: the transport bar, the pane layout and its splitters, the status
   bar, the open/save/publish/diff flow, the animation loop, and the HOSTS
   the other builders' surfaces mount into.

   Mamba Black's principle applies (4.1): no pop-ups, no overlaying windows.
   The one modal in the shell is a confirmation that changes a file on disk.

   Degrading loudly beats not starting (2.4.3).  Every optional module is
   loaded with a dynamic import inside a try/catch: an absent beam-space or
   lane stack leaves a panel that names the missing file and the desk still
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
import * as util from "./util.js";
import { $, el, clear, mmss, mmssShort, num, modal, escapeHtml } from "./util.js";

const OFFSET_MAX_MS = 100;      /* 4.2.10: the slider's own range, view only */
const RIG_POLL_MS = 5000;
const MS_PER_S = 1000;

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

/* ── boot ─────────────────────────────────────────────────────────── */
async function boot() {
  wireStatus();
  await store.boot();

  timeline.init();
  tracks.init();
  inspector.init();
  lawrail.init();
  keys.init();

  wireTransport();
  wireFileButtons();
  wireSplitters();
  wireDrop();
  await mountHosts();

  store.on("view", paintTransport);
  store.on("transport", paintTransport);
  store.on("project", () => {
    paintTransport(); paintFileChip(); paintClock(transport.songT());
  });
  store.on("chips", paintFileChip);
  store.on("busy", (b) => { document.body.style.cursor = b ? "progress" : ""; });
  store.on("refused", (r) => setStatus("REFUSED: " + r.why, "bad"));
  store.on("panic", () => { transport.pause(); api.rigPreview(-1); });
  store.on("precompute", runPrecompute);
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
  if (online) {
    const cur = await store.adoptCurrent();
    if (cur) {
      setStatus("opened " + cur.path + " — " + (cur.source_cues || []).length
        + " source cues, " + ((cur.counts && cur.counts.expanded) || 0)
        + " expanded events");
      store.fitAll();
      transport.load(cur.header && cur.header.source_file);
      gateCheck(cur);
    } else if (await openOnBoot()) {
      /* `python -m lightdesk --open <key>` opened it; no dialog */
    } else {
      openDialog(await safeList());
    }
  }
}

/** `--open <key>` reaches the front end as `/api/status.open_on_boot`.
 *  Without this the flag set an environment variable nobody read. */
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

/* ── transport bar ────────────────────────────────────────────────── */
function wireTransport() {
  $("btn-play").addEventListener("click", () => transport.toggle());
  $("btn-stop").addEventListener("click", () => transport.stop());
  $("btn-loop").addEventListener("click", () => {
    const V = store.state.view;
    if (V.loop) transport.setLoop(0, 0);
    else {
      const s = store.sectionAt(transport.songT());
      if (s) transport.setLoop(s.t0, s.t1);
      else transport.setLoop(store.state.view.t0, store.state.view.t1);
    }
  });

  const snap = $("snap-target");
  const fillSnap = () => {
    clear(snap);
    for (const s of store.snapTargets()) {
      snap.appendChild(el("option", { value: s, text: s, selected: s === store.state.view.snap }));
    }
  };
  fillSnap();
  store.on("catalog", fillSnap);
  store.on("project", fillSnap);
  snap.addEventListener("change", () => { store.state.view.snap = snap.value; store.emit("view"); });

  $("snap-strength").addEventListener("change", (e) => {
    store.state.view.snapStrength = e.target.value;
    store.emit("view");
  });

  $("time-base").addEventListener("click", () => {
    const V = store.state.view;
    V.timeBase = V.timeBase === "sound" ? "wire" : "sound";
    store.emit("view");
    setStatus(V.timeBase === "wire"
      ? "WIRE time: the ruler now labels the frame that PRODUCED the light you "
        + "see. The file is unchanged — there is no control that compensates in it."
      : "SOUND time: the authored instant, which is what the file says.");
  });

  $("layer-focus").addEventListener("change", (e) => {
    store.state.view.layerFocus = e.target.value;
    store.emit("view");
  });

  store.on("stems", paintStems);
  store.on("project", paintStems);
  paintStems();

  const off = $("offset-slider");
  off.min = String(-OFFSET_MAX_MS);
  off.max = String(OFFSET_MAX_MS);
  off.value = String(store.state.view.offsetMs || 0);
  off.addEventListener("input", () => {
    transport.setOffsetMs(Number(off.value));
    $("offset-val").textContent = off.value + " ms";
  });

  paintTransport();
}

/**
 * 7.4 — the stem lanes are OPTIONAL and come from the cache
 * `tools/transcribe_lanes.py` already built.  The known separation
 * failures are shown, never papered over: the lane header carries the
 * annex's own caveat.
 */
function paintStems() {
  const host = $("stem-toggles");
  if (!host) return;
  const info = timeline.stems();
  const group = $("stem-group");
  if (group) group.style.display = info ? "" : "none";
  clear(host);
  const have = (info && info.stems) || {};
  const names = Object.keys(have);
  if (!names.length) {
    host.appendChild(el("span", { class: "ro", text: "none cached" }));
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

function paintTransport() {
  const V = store.state.view;
  $("btn-play").textContent = transport.isPlaying() ? "‖" : "▶";
  $("btn-play").className = "tbtn" + (transport.isPlaying() ? " on" : "");
  $("btn-loop").className = V.loop ? "on" : "";
  $("loop-span").textContent = V.loop
    ? (mmssShort(V.loop.t0) + " → " + mmssShort(V.loop.t1)) : "off";
  $("time-base").textContent = V.timeBase === "wire" ? "WIRE" : "SOUND";
  $("snap-target").value = V.snap;
  $("snap-strength").value = V.snapStrength;
  $("layer-focus").value = V.layerFocus;
  $("offset-slider").value = String(V.offsetMs || 0);
  $("offset-val").textContent = (V.offsetMs || 0) + " ms";
  $("time-total").textContent = "/ " + mmssShort(store.duration());
}

function paintClock(t) {
  $("time-main").textContent = mmss(t);
  const b = store.barOf(t);
  const g = store.grid();
  $("time-bars").textContent = g ? ("bar " + b.bar + "." + num(b.beat16, 2)) : "no grid";
  /* 4.2.10: in WIRE mode the readout names the frame that produced the light. */
  const V = store.state.view;
  if (V.timeBase === "wire") {
    const i = transport.frameIndex(t, "lasers");
    $("time-base-note").textContent = i === null ? "WIRE" : ("laser frame " + i);
  } else {
    const s = store.sectionAt(t);
    $("time-base-note").textContent = s ? (s.kind + " · " + s.name) : "SOUND";
  }
}

/* ── file: open / save / publish / diff / history ─────────────────── */
function wireFileButtons() {
  $("btn-open").addEventListener("click", async () => openDialog(await safeList()));
  $("btn-save").addEventListener("click", () => store.save({}));
  $("btn-diff").addEventListener("click", showDiff);
  $("btn-undo").addEventListener("click", () => store.undo());
  $("btn-redo").addEventListener("click", () => store.redo());
  $("btn-history").addEventListener("click", showHistory);
  $("file-chip").addEventListener("click", publishFlow);
  paintFileChip();
}

async function safeList() {
  try {
    const r = await api.listShows();
    return r.shows || r || [];
  } catch (e) {
    setStatus("cannot list shows: " + (e.detail || e.message), "bad");
    return null;
  }
}

function openDialog(list) {
  if (!list) return;
  const box = el("div");
  if (!list.length) box.appendChild(el("div", { class: "hint", text: "no shows in docs/shows/" }));
  for (const s of list) {
    const name = s.name || s.path || s;
    const draft = String(name).split(/[\\/]/).pop().charAt(0) === "_";
    box.appendChild(el("div", {
      class: "cat-item", onclick: () => { util.closeModal(); openShow(s); },
    }, [
      el("span", { class: "cname", text: name }),
      el("span", { class: "cid", text: draft ? "DRAFT" : "ARMED" }),
      s.song ? el("span", { class: "cdesc", text: s.song }) : null,
    ]));
  }
  modal("OPEN A SHOW", box, [{ label: "CANCEL" }]);
}

async function openShow(s) {
  const what = typeof s === "string" ? { key: s } : (s.key ? { key: s.key } : { path: s.path });
  try {
    setStatus("opening " + (what.key || what.path) + " …");
    const p = await store.openShow(what);
    store.fitAll();
    setStatus("opened " + p.path + " — " + (p.source_cues || []).length
      + " source cues, " + ((p.counts && p.counts.expanded) || 0) + " expanded events");
    gateCheck(p);
    /* the decode is long; do not block the UI on it */
    transport.load(p.header && p.header.source_file);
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
  modal("PIPELINE GATE", el("div", { class: "hint", html:
    "This show is missing:<br><b>" + missing.map(escapeHtml).join("</b><br><b>") + "</b><br><br>"
    + "CHOREO_PROCESS 1.3: <b>no annex, no timeline.</b> A song absent from the "
    + "fingerprint index is not poorly recognised, it is ABSENT, and not one "
    + "authored cue can fire.<br><br>"
    + "The file still opens and edits; the onset ribbons, the answered/unanswered "
    + "overlay and PUBLISH stay unavailable until the pipeline is complete." }),
    [{ label: "UNDERSTOOD" }]);
}

async function showDiff() {
  try {
    const d = await api.diff();
    const text = typeof d === "string" ? d : (d.diff || "");
    const box = el("div");
    if (!text.trim()) box.appendChild(el("div", { class: "hint", text: "no change against the file on disk." }));
    for (const line of text.split("\n")) {
      const cls = line.startsWith("+") ? "add" : (line.startsWith("-") ? "del"
        : (line.startsWith("@@") ? "hunk" : ""));
      box.appendChild(el("div", { class: cls, text: line }));
    }
    modal("DIFF vs DISK", box, [{ label: "CLOSE" }]);
  } catch (e) {
    setStatus("diff unavailable: " + (e.detail || e.message), "warn");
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
  modal("EDIT HISTORY", list, [{ label: "CLOSE" }]);
}

function paintFileChip() {
  const chip = $("file-chip");
  const p = store.state.project;
  if (!p) { chip.textContent = "NO SHOW"; chip.className = "chip"; return; }
  const base = String(p.path || "").split(/[\\/]/).pop();
  const draft = p.draft !== undefined ? p.draft : base.charAt(0) === "_";
  chip.textContent = (draft ? "DRAFT " : "ARMED ") + base;
  chip.className = "chip " + (draft ? "draft" : "armed");
  chip.title = draft
    ? "load_registry() skips docs/shows/_*.timecode.json, so a draft can never "
      + "arm. PUBLISH renames it — and refuses if expand, precompute or laws fails (R1)."
    : "published. Saving re-runs expand and precompute automatically (R2).";
}

function publishFlow() {
  const p = store.state.project;
  if (!p) return;
  modal("PUBLISH", el("div", { class: "hint", html:
    "PUBLISH is a rename. The button runs <code>expand</code>, "
    + "<code>precompute</code> and <code>laws</code> in that order and "
    + "<b>refuses to rename if any of them fails or if laws is not READY</b> (R1)."
    + "<br><br>That turns the most dangerous failure this repo has — shipping a "
    + "show whose .anchors.npz is stale, which means the show never reaches "
    + "LOCKED_HARD and <b>not one cue fires, invisibly</b> — into a button that "
    + "cannot be pressed wrong." }),
    [{ label: "CANCEL" }, { label: "RUN THE GATE", kind: "warn", fn: () => { store.publish(); } }]);
}

async function runPrecompute() {
  try {
    setStatus("precompute …");
    const r = await api.precompute();
    setStatus("precompute: " + (r.summary || JSON.stringify(r)).slice(0, STATUS_CLIP));
    store.refreshChips();
  } catch (e) { setStatus("precompute failed: " + (e.detail || e.message), "bad"); }
}
const STATUS_CLIP = 240;

/* ── splitters ────────────────────────────────────────────────────── */
function wireSplitters() {
  splitter("split-left", "--browser-w", 1);
  splitter("split-right", "--right-w", -1);
}
function splitter(id, varName, sign) {
  const node = $(id);
  if (!node) return;
  node.addEventListener("pointerdown", (e) => {
    e.preventDefault();
    const x0 = e.clientX;
    const w0 = parseFloat(getComputedStyle(document.documentElement).getPropertyValue(varName));
    const mv = (ev) => {
      const w = Math.max(MIN_PANE_W, Math.min(MAX_PANE_W, w0 + sign * (ev.clientX - x0)));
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
const MIN_PANE_W = 168, MAX_PANE_W = 640;

/* ── WAV import (7.1) ─────────────────────────────────────────────── */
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
  modal("IMPORT GATES (7.1)", el("div", { class: "hint", html:
    "<b>" + escapeHtml(name) + "</b> was dropped, and LIGHTDESK does not "
    + "copy it in.<br><br>The pipeline needs it in <code>music/</code> and "
    + "indexed, in this order, each a visible gate:<br><br>"
    + "1. confirm the master — the published title, the published duration "
    + "and the WAV's own length, side by side<br>"
    + "2. <code>.venv\Scripts\python.exe -m songbrain.build_db</code> — "
    + "a song absent from the index is not poorly recognised, it is ABSENT, "
    + "and not one authored cue can fire<br>"
    + "3. <code>docs/shows/&lt;song&gt;_timeline.json</code> — <b>no annex, "
    + "no timeline</b> (CHOREO_PROCESS 1.3)<br>"
    + "4. <code>tools/transcribe_lanes.py</code>, and the operator listens "
    + "to <code>logs/gate/lanes_&lt;tag&gt;_click.wav</code> before the drop "
    + "tools unlock — the one stage where a human ear is the gate"
    + (list.length ? "<br><br><span class=\"dim\">music/ currently holds "
        + list.length + " WAV(s)</span>" : "") }),
    [{ label: "UNDERSTOOD" }]);
}

/* ── status bar ───────────────────────────────────────────────────── */
function wireStatus() {
  store.on("status", (s) => setStatus(s.msg, s.kind));
  store.on("degraded", () => {
    const n = store.state.degraded.length;
    $("status-cmds").innerHTML = n
      ? "<code>" + n + " degraded</code>" : "";
  });
}

export function setStatus(msg, kind) {
  const n = $("status-msg");
  if (!n) return;
  n.textContent = msg;
  n.className = kind || "";
}

function paintBackendChip(ok) {
  const c = $("chip-backend");
  c.textContent = ok ? ("BACKEND OK" + (api.missing.size ? " · " + api.missing.size + " routes missing" : ""))
                     : "BACKEND DOWN";
  c.className = "chip " + (ok ? (api.missing.size ? "warn" : "ok") : "bad");
  c.title = ok
    ? (api.missing.size ? Array.from(api.missing).join("\n") : "every route this shell uses answered")
    : "start it: .venv\\Scripts\\python.exe -m lightdesk";
}

async function pollRig() {
  const c = $("chip-rig");
  const s = await api.rigStatus();
  const ok = s && (s.ok === true || s.running === true);
  c.textContent = ok ? "RIG OK" : "RIG OFF";
  c.className = "chip " + (ok ? "ok" : "dead");
  c.title = ok
    ? "soundserver is up on 8765 — audition parks the rig through the one "
      + "process that owns universe 0 (2.4.4)"
    : "soundserver is not running. LIGHTDESK never opens an Art-Net socket (0.2), "
      + "so there is no fallback and there must not be one.";
  paintBackendChip(api.online());
}

boot();
