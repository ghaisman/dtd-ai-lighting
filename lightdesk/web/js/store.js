/* ══════════════════════════════════════════════════════════════════════
   store.js — the app state, the event bus, and the ONE path a mutation
   may take.  docs/design/LIGHTDESK.md 3.

   The show file IS the document (0.1).  This module never mutates it:
   every change is a typed R14 operation POSTed to /api/project/edit, and
   the server answers with the re-derived document.  An operation the
   grammar refuses (R15) leaves the document untouched and comes back as
   the loader's own message, which the shell prints in place.

   Mute, solo, fold, zoom, selection and the preview offset are VIEW state
   and never file state (R13).  Mute and solo are not even in the sidecar:
   they die with the session, because a muted track that silently ships is
   a bug class this repo has already paid for.

   Everything numeric about the rig arrives from GET /api/profile/fixture,
   and everything the laws measure arrives already measured: the
   answered/unanswered overlay is SERVED by /api/project/onsets, computed
   by the same `_Laws.count_laser` partition L5 counts on, never
   re-derived here (6.9 rule 5).
   ══════════════════════════════════════════════════════════════════════ */

import * as api from "./api.js";
import { debounce, lowerBound, upperBound } from "./util.js";

/* ── the event bus ────────────────────────────────────────────────── */
const subs = new Map();
export function on(evt, fn) {
  if (!subs.has(evt)) subs.set(evt, new Set());
  subs.get(evt).add(fn);
  return () => subs.get(evt).delete(fn);
}
export function emit(evt, arg) {
  const s = subs.get(evt);
  if (s) for (const fn of Array.from(s)) {
    try { fn(arg); } catch (e) { console.error("[lightdesk] handler for " + evt, e); }
  }
}

/* ── the state ────────────────────────────────────────────────────── */
export const state = {
  profile: null,          // GET /api/profile/fixture — every number the UI draws
  catalogs: {},           // GET /api/catalog — one flat dict of every library
  actions: {},            // catalogs.track_actions (tc.TRACK_ACTIONS)
  laneKinds: {},          // catalogs.lane_kinds

  project: null,          // the open payload + cues (see openShow)
  laws: null,             // LawReport.as_json()
  warns: [],              // validate_file()'s non-law warnings
  chips: null,            // the five header chips (4.5.5)
  annex: null,            // the annex summary — read-only (10.2)
  overlay: null,          // /api/project/onsets — L5's answered overlay
  laneDetail: {},         // lane -> the annex's own per-onset columns
  audio: null,            // {duration, cache meta, stems}
  notOurVerdict: null,    // R8: the commands the app does not run

  view: {
    t0: 0, t1: 0,                 // the zoom window, seconds
    snap: "",                     // from the profile's own snap list
    snapStrength: "near",
    timeBase: "sound",            // sound | wire  (4.2.10 — labels only)
    layerFocus: "all",
    offsetMs: 0,                  // view only, never written to the show
    focusTrack: "lasers",
    trackOrder: [],
    tracks: {},                   // name -> {height, folded}
    stems: [],
    wireRows: false,
    loop: null,
  },

  session: {                      // dies with the session (R13)
    mute: new Set(),
    solo: new Set(),
  },

  selection: new Set(),           // authored indices (Cue.i) of source cues
  focus: -1,
  clipboard: [],
  degraded: [],
};

/* ── derived indexes, rebuilt only when the document changes ──────── */
export const index = {
  byTrack: {},        // track -> {t: Float64Array, i: Int32Array, rows: []}
  cueByI: new Map(),
  sections: [],
  landmarks: [],
  anchors: [],
};

function rebuildIndex() {
  index.byTrack = {};
  index.cueByI = new Map();
  const p = state.project;
  if (!p) return;
  const per = {};
  for (const c of p.source_cues || []) {
    index.cueByI.set(c.i, c);
    (per[c.track] = per[c.track] || []).push(c);
  }
  for (const tr in per) {
    const rows = per[tr];
    rows.sort((a, b) => a.t_s - b.t_s || a.i - b.i);
    const t = new Float64Array(rows.length);
    const ii = new Int32Array(rows.length);
    for (let k = 0; k < rows.length; k++) { t[k] = rows[k].t_s; ii[k] = rows[k].i; }
    index.byTrack[tr] = { t, i: ii, rows };
  }
  const h = p.header || {};
  index.sections = h.sections || [];
  index.anchors = (h.hard_lock && h.hard_lock.anchors) || [];
  index.landmarks = (state.annex && state.annex.landmarks) || [];
}

/** The cues of one track whose instant falls in [t0, t1]. */
export function cuesInRange(track, t0, t1) {
  const ix = index.byTrack[track];
  if (!ix) return [];
  const a = lowerBound(ix.t, t0), b = upperBound(ix.t, t1);
  return ix.rows.slice(a, b);
}

/* ── grid arithmetic (the ruler's own drawing maths, not a law) ─────
   The grid is READ-ONLY (4.3.7): it is copied verbatim from the annex,
   and if it is wrong, the annex is wrong. */
const SEC_PER_MIN = 60;

export function grid() {
  const h = state.project && state.project.header;
  const g = h && h.grid;
  if (!g || !g.bpm) return null;
  const beat = g.beat_s || (SEC_PER_MIN / g.bpm);
  const bpb = g.beats_per_bar;
  return { bpm: g.bpm, beat, bpb, bar: g.bar_s || beat * bpb,
           t0: g.downbeat0_s, note: g.why_not || "" };
}

export function tOf(bar, beat16) {
  const g = grid();
  if (!g) return 0;
  return g.t0 + (bar * g.bpb + (beat16 || 0) / 4) * g.beat;
}
export function barOf(t) {
  const g = grid();
  if (!g) return { bar: 0, beat16: 0 };
  const beats = (t - g.t0) / g.beat;
  const bar = Math.floor(beats / g.bpb);
  return { bar, beat16: (beats - bar * g.bpb) * 4 };
}

/* ── loading ──────────────────────────────────────────────────────── */
export async function boot() {
  try {
    state.profile = await api.profile();
  } catch (e) {
    degrade("fixture profile unavailable (" + e.detail + ") — the desk cannot "
      + "draw a number it has not been given. Start the backend: "
      + ".venv\\Scripts\\python.exe -m lightdesk");
  }
  try {
    /* engine/catalog.py::catalog() is one flat dict — shapes, colors,
       gestures, track_actions, lane_kinds, section_kinds, units, … */
    const c = await api.catalogAll();
    state.catalogs = c.catalog || c;
    state.actions = state.catalogs.track_actions || {};
    state.laneKinds = state.catalogs.lane_kinds || {};
  } catch (e) {
    degrade("catalogs unavailable (" + e.detail + ") — the inspector cannot "
      + "type itself and the browser has nothing to offer");
  }
  try { state.notOurVerdict = await api.notOurVerdict(); } catch (e) { /* R8 text is a nicety */ }
  if (!state.view.snap) state.view.snap = snapDefault();
  emit("catalog");
}

export async function openShow(what) {
  const p = await api.open(what);
  await adopt(p, true);
  emit("project");
  runLaws();
  return state.project;
}

/** Adopt whatever the backend already has open — it is the stateful half,
 *  and a reload of the page must not lose the session. */
export async function adoptCurrent() {
  try {
    const p = await api.project(true);
    if (!p || !p.key) return null;
    await adopt(p, true);
    emit("project");
    runLaws();
    return state.project;
  } catch (e) { return null; }
}

/**
 * Adopt a payload from any route that returns the project.  `full` also
 * re-reads the cue list, the annex and the overlay; an edit reply carries
 * its own cues and needs neither.
 */
export async function adopt(p, full) {
  if (!p) return;
  /* Build the whole document, THEN publish it: no reader may ever see a
     project whose cues have not arrived yet. */
  const next = Object.assign({}, state.project || {}, p);
  const pending = {};
  if (p.laws) pending.laws = p.laws;
  if (p.warnings) pending.warns = p.warnings;
  if (p.chips) pending.chips = p.chips;
  if (p.annex) pending.annex = p.annex;

  if (full) {
    try {
      const c = await api.cues();
      next.source_cues = c.source || [];
      next.expanded = c.expanded || [];
      next.counts = c.counts || {};
      next.trackCounts = c.tracks || {};
    } catch (e) { degrade("cue list unavailable (" + e.detail + ")"); }
  } else if (p.cues) {
    next.source_cues = p.cues.source || next.source_cues;
    next.expanded = p.cues.expanded || next.expanded;
    next.counts = p.cues.counts || next.counts;
  }

  state.project = next;
  if (pending.laws) state.laws = pending.laws;
  if (pending.warns) state.warns = pending.warns;
  if (pending.chips) state.chips = pending.chips;
  if (pending.annex) state.annex = pending.annex;
  if (p.sidecar && p.sidecar.view) applySidecarView(p.sidecar.view);
  rebuildIndex();

  if (full) {
    state.laneDetail = {};
    try { state.overlay = await api.onsetOverlay(); }
    catch (e) { state.overlay = null; }
    if (state.view.t1 <= state.view.t0) fitAll();
    emit("chips");
    emit("overlay");
  }
}

function applySidecarView(v) {
  const V = state.view;
  if (Array.isArray(v.track_order)) V.trackOrder = v.track_order.slice();
  if (v.zoom && isFinite(v.zoom.t0) && v.zoom.t1 > v.zoom.t0) { V.t0 = v.zoom.t0; V.t1 = v.zoom.t1; }
  if (v.snap) V.snap = v.snap;
  if (v.snap_strength) V.snapStrength = v.snap_strength;
  if (v.layer_focus) V.layerFocus = String(v.layer_focus).toLowerCase();
  if (Array.isArray(v.stems_shown)) V.stems = v.stems_shown.slice();
  if (typeof v.wire_rows === "boolean") V.wireRows = v.wire_rows;
  if (isFinite(v.preview_offset_ms)) V.offsetMs = v.preview_offset_ms;
  if (v.lane_height) for (const k in v.lane_height) trackView(k).height = v.lane_height[k];
  if (v.folds) for (const k in v.folds) trackView(k).folded = !!v.folds[k];
}

/** R12/R13: view state only, and it reaches disk on SAVE, never a keystroke. */
export function sidecarView() {
  const V = state.view, folds = {}, heights = {};
  for (const k in V.tracks) { folds[k] = !!V.tracks[k].folded; heights[k] = V.tracks[k].height; }
  return {
    track_order: trackOrder(), folds, lane_height: heights,
    zoom: { t0: V.t0, t1: V.t1 }, snap: V.snap, snap_strength: V.snapStrength,
    layer_focus: V.layerFocus.toUpperCase(), stems_shown: V.stems,
    wire_rows: V.wireRows, preview_offset_ms: V.offsetMs,
  };
}
export const pushSidecar = debounce(async () => {
  if (!state.project) return;
  try { await api.sidecarPut({ view: sidecarView() }); } catch (e) { /* advisory in full */ }
}, 900);

/* ── tracks (4.2.6: one header per ENGINE track, never per fixture) ─ */
const DEFAULT_LANE_H = 26;

export function trackOrder() {
  if (state.view.trackOrder.length) return state.view.trackOrder;
  return (state.catalogs && state.catalogs.tracks) || Object.keys(state.actions);
}
export function trackView(name) {
  if (!state.view.tracks[name]) {
    state.view.tracks[name] = { height: DEFAULT_LANE_H, folded: false };
  }
  return state.view.tracks[name];
}

/** The colour law (2.1) — lasers cyan, movers amber, the bed dim phosphor. */
export function trackColorVar(name) {
  if (name === "lasers") return "--cyan";
  if (name === "movers") return "--amber";
  if (name === "ceiling" || name === "triangle") return "--phosphor-dim";
  return "--phosphor";
}

export function visible(track) {
  const S = state.session;
  if (S.solo.size) return S.solo.has(track);
  return !S.mute.has(track);
}
export function toggleMute(track) {
  const S = state.session;
  if (S.mute.has(track)) S.mute.delete(track); else S.mute.add(track);
  emit("view");
}
export function toggleSolo(track) {
  const S = state.session;
  if (S.solo.has(track)) S.solo.delete(track); else S.solo.add(track);
  emit("view");
}

/* ── the zoom window ──────────────────────────────────────────────── */
const MIN_SPAN_S = 0.05;
const EDGE_PAD = 0.12;

export function duration() {
  const p = state.project;
  return (p && p.header && p.header.duration_s)
    || (state.audio && state.audio.duration) || 0;
}
export function fitAll() { setWindow(0, duration() || 1); }
export function setWindow(t0, t1) {
  const dur = duration() || 1;
  let span = Math.max(MIN_SPAN_S, t1 - t0);
  if (span > dur) span = dur;
  if (t0 < 0) t0 = 0;
  if (t0 + span > dur) t0 = Math.max(0, dur - span);
  state.view.t0 = t0; state.view.t1 = t0 + span;
  emit("view");
  pushSidecar();
}
export function zoomAt(tAnchor, factor) {
  const V = state.view;
  const span = (V.t1 - V.t0) * factor;
  const frac = (tAnchor - V.t0) / Math.max(1e-9, V.t1 - V.t0);
  setWindow(tAnchor - frac * span, tAnchor - frac * span + span);
}
export function scrollBy(dt) { setWindow(state.view.t0 + dt, state.view.t1 + dt); }
export function centerOn(t) {
  const span = state.view.t1 - state.view.t0;
  setWindow(t - span / 2, t + span / 2);
}
export function ensureVisible(t) {
  const V = state.view;
  const pad = (V.t1 - V.t0) * EDGE_PAD;
  if (t < V.t0 + pad || t > V.t1 - pad) centerOn(t);
}

/* ── selection ────────────────────────────────────────────────────── */
export function select(ids, mode) {
  const S = state.selection;
  const list = [].concat(ids || []);
  if (mode === "toggle") { for (const i of list) { if (S.has(i)) S.delete(i); else S.add(i); } }
  else if (mode === "add") { for (const i of list) S.add(i); }
  else { S.clear(); for (const i of list) S.add(i); }
  state.focus = list.length ? list[list.length - 1] : (S.size ? Array.from(S)[0] : -1);
  emit("selection");
}
export function clearSelection() { state.selection.clear(); state.focus = -1; emit("selection"); }
export function selectedCues() {
  const out = [];
  for (const i of state.selection) { const c = index.cueByI.get(i); if (c) out.push(c); }
  out.sort((a, b) => a.t_s - b.t_s);
  return out;
}

/* ── mutation — the one path (R14/R15) ─────────────────────────────
   `ops` is a LIST, so a compound gesture is one undo step, one
   verification pass and one re-derived document. */
let _busy = false;
export function busy() { return _busy; }

/**
 * The undo stack is the SERVER's, and only a full project fetch carries
 * it.  An edit reply does not, so without this the save chip ("3 unsaved")
 * and the status line's undo button -- which UX2 5.1 makes the only undo
 * affordance on the screen -- kept showing whatever was true when the show
 * was opened: after the first edit the desk still said "saved" and no undo
 * button ever appeared.
 */
async function refreshHistory() {
  if (!state.project) return;
  try {
    const h = await api.history();
    if (h && state.project) state.project.undo = h;
  } catch (e) { /* the chip keeps its last known value */ }
}

export async function applyEdit(ops, label) {
  if (!state.project) return { ok: false, why: "no show open" };
  _busy = true;
  emit("busy", true);
  try {
    const r = await api.edit(ops, label);
    if (r && r.ok === false) {
      emit("refused", { ops, why: r.why || r.detail || "refused" });
      return { ok: false, why: r.why || r.detail || "refused" };
    }
    await adopt(r, false);
    if (!r.cues) {
      try {
        const c = await api.cues();
        state.project.source_cues = c.source || [];
        state.project.expanded = c.expanded || [];
        state.project.counts = c.counts || {};
        rebuildIndex();
      } catch (e) { /* the document is still the server's */ }
    }
    if (r && r.dirty !== undefined) state.project.dirty = r.dirty;
    await refreshHistory();
    emit("project");
    emit("edited", { ops, result: r });
    scheduleLaws();
    scheduleOverlay();
    return { ok: true, result: r };
  } catch (e) {
    /* R15: the document is untouched and this is the loader's own message. */
    emit("refused", { ops, why: e.detail || e.message });
    return { ok: false, why: e.detail || e.message };
  } finally {
    _busy = false;
    emit("busy", false);
  }
}

export async function undo() { return _timeTravel(api.undo, "undo"); }
export async function redo() { return _timeTravel(api.redo, "redo"); }
async function _timeTravel(fn, what) {
  if (!state.project) return;
  try {
    const r = await fn();
    if (r && r.ok === false) {
      emit("status", { msg: what + ": " + (r.why || "nothing to " + what), kind: "warn" });
      return;
    }
    await adopt(r, true);
    await refreshHistory();
    emit("project");
    emit("status", { msg: what + ": " + (r.label || r.op || "(unnamed)") });
    scheduleLaws();
  } catch (e) {
    emit("status", { msg: what + " unavailable: " + (e.detail || e.message), kind: "warn" });
  }
}

export async function save(opts) {
  try {
    const r = await api.save(opts || {});
    await adopt(r, false);
    if (r && r.dirty !== undefined) state.project.dirty = r.dirty;
    await refreshHistory();
    emit("project");
    emit("status", { msg: "saved " + (r.path || "")
      + (r.draft ? "  (DRAFT — load_registry() skips it, so it can never arm)" : "") });
    refreshChips();
    return r;
  } catch (e) {
    emit("status", { msg: "SAVE REFUSED: " + (e.detail || e.message), kind: "bad" });
    return null;
  }
}

export async function publish(dryRun) {
  try {
    const r = await api.publish(dryRun);
    if (r && r.ok === false) {
      emit("status", { msg: "PUBLISH REFUSED: " + (r.why || "the gate failed"), kind: "bad" });
      return r;
    }
    await adopt(r, true);
    emit("project");
    emit("status", { msg: (dryRun ? "publish dry run: " : "PUBLISHED ") + (r.path || "") });
    refreshChips();
    runLaws();
    return r;
  } catch (e) {
    emit("status", { msg: "PUBLISH REFUSED: " + (e.detail || e.message), kind: "bad" });
    return null;
  }
}

/* ── the laws, on the debounce the plan measured as affordable (4.5.1) */
export async function runLaws() {
  if (!state.project) return;
  try {
    state.laws = await api.laws();
    emit("laws");
  } catch (e) {
    state.laws = null;
    emit("laws");
    emit("status", { msg: "laws unavailable: " + (e.detail || e.message), kind: "warn" });
  }
}
export const scheduleLaws = debounce(runLaws, 250);

async function refreshOverlay() {
  try { state.overlay = await api.onsetOverlay(); emit("overlay"); }
  catch (e) { /* the overlay simply does not draw */ }
}
export const scheduleOverlay = debounce(refreshOverlay, 400);

export async function refreshChips() {
  try {
    const p = await api.project(false);
    if (p && p.chips) { state.chips = p.chips; emit("chips"); }
  } catch (e) { /* the chips keep their last honest value */ }
}

/* ── loud degradation (2.4.3: degrading loudly beats not starting) ── */
export function degrade(msg) {
  if (state.degraded.indexOf(msg) < 0) state.degraded.push(msg);
  emit("status", { msg, kind: "warn" });
  emit("degraded");
}

/* ── snapping (4.3.3) — ONSET first, and t_s is never snapped after ─ */
export function onsetsCfg() { return (state.profile || {}).onsets || {}; }

export function snapTargets() {
  const o = onsetsCfg();
  if (o.snap_targets) return o.snap_targets;
  const lanes = (o.lanes || []).map((l) => "ONSET:" + l);
  return lanes.concat(["1/32", "1/24", "1/16", "1/12", "1/8", "beat", "bar", "OFF"]);
}
export function snapDefault() { return onsetsCfg().snap_default || snapTargets()[0] || "OFF"; }
export function snapStrengths() { return onsetsCfg().snap_strength || ["strong", "near", "off"]; }

/** Divisions of a beat per grid target — musical, not a fixture cap. */
const PER_BEAT = { "1/32": 8, "1/24": 6, "1/16": 4, "1/12": 3, "1/8": 2, "beat": 1 };
export function perBeat(target) { return PER_BEAT[target] || 0; }

/**
 * Resolve a dragged instant to the snap target, and return the `at` block
 * the grammar demands: a bar/beat16 snap writes {bar, beat16}; an onset or
 * a free placement writes {t_s} verbatim and the cue is off-grid.
 * `t_s` is never snapped afterwards (4.3.3).
 */
export function snapInstant(t, targetOverride) {
  const target = targetOverride || state.view.snap;
  const strength = state.view.snapStrength;
  if (strength === "off" || target === "OFF") return { t_s: round6(t) };
  const g = grid();
  if (target.indexOf("ONSET:") === 0) {
    const lane = target.slice("ONSET:".length);
    const t2 = nearestOnset(lane, t, strength);
    return { t_s: round6(t2 === null ? t : t2) };
  }
  if (!g) return { t_s: round6(t) };
  if (target === "bar") return { bar: Math.round((t - g.t0) / g.bar), beat16: 0 };
  const per = PER_BEAT[target];
  if (!per) return { t_s: round6(t) };
  const step = g.beat / per;
  const n = Math.round((t - g.t0) / step);
  const beats = n / per;
  const bar = Math.floor(beats / g.bpb);
  const beat16 = (beats - bar * g.bpb) * 4;
  /* Only an exact 16th can be SAID as beat16; anything finer that does not
     land on one is authored to t_s, never rounded onto the grid. */
  if (Math.abs(beat16 - Math.round(beat16)) < 1e-6) {
    return { bar, beat16: Math.round(beat16) };
  }
  return { t_s: round6(g.t0 + beats * g.beat) };
}
function round6(v) { return Math.round(v * 1e6) / 1e6; }

export function nearestOnset(lane, t, strength) {
  const arr = onsetTimes(lane);
  if (!arr || !arr.length) return null;
  let lo = 0, hi = arr.length - 1, best = 0;
  while (lo <= hi) {
    const mid = (lo + hi) >> 1;
    if (arr[mid] < t) { best = mid; lo = mid + 1; } else hi = mid - 1;
  }
  let cand = arr[best];
  if (best + 1 < arr.length && Math.abs(arr[best + 1] - t) < Math.abs(cand - t)) {
    cand = arr[best + 1];
  }
  if (strength === "near") {
    const g = grid();
    const win = g ? g.beat / PER_BEAT["1/8"] : 0;
    if (win && Math.abs(cand - t) > win) return null;
  }
  return cand;
}

/* ── the onset lanes (4.2.5) ──────────────────────────────────────── */
const _onsetCache = new Map();

export function onsetLanes() {
  const o = onsetsCfg();
  if (o.lanes) return o.lanes;
  if (state.catalogs && state.catalogs.onset_lanes) return state.catalogs.onset_lanes;
  return [];
}

/** The lane's colour, as the profile publishes it (the colour law, 2.1). */
export function laneColorVar(lane) {
  return (onsetsCfg().colors || {})[lane] || "--phosphor";
}

/** Raw onset instants, from the SERVED overlay — the authored instants. */
export function onsetTimes(lane) {
  if (_onsetCache.has(lane)) return _onsetCache.get(lane);
  const row = state.overlay && state.overlay.lanes && state.overlay.lanes[lane];
  let arr = null;
  if (row && Array.isArray(row.onsets)) {
    arr = new Float64Array(row.onsets.length);
    for (let i = 0; i < row.onsets.length; i++) arr[i] = row.onsets[i][0];
  }
  _onsetCache.set(lane, arr);
  return arr;
}

/** L5's answered/unanswered flags — SERVED, never re-derived (6.9 rule 5). */
export function onsetAnswered(lane) {
  const row = state.overlay && state.overlay.lanes && state.overlay.lanes[lane];
  if (!row || !Array.isArray(row.onsets)) return null;
  const out = new Uint8Array(row.onsets.length);
  for (let i = 0; i < row.onsets.length; i++) out[i] = row.onsets[i][1] ? 1 : 0;
  return out;
}
/** Whether each onset falls in a drop — the only span L5 counts. */
export function onsetInDrop(lane) {
  const row = state.overlay && state.overlay.lanes && state.overlay.lanes[lane];
  if (!row || !Array.isArray(row.onsets)) return null;
  const out = new Uint8Array(row.onsets.length);
  for (let i = 0; i < row.onsets.length; i++) out[i] = row.onsets[i][2] ? 1 : 0;
  return out;
}

/** The annex's own per-onset columns, fetched once per lane, per show. */
export function onsetDetail(lane) {
  const d = state.laneDetail[lane];
  if (d !== undefined) return d;
  state.laneDetail[lane] = null;
  const key = state.project && state.project.key;
  if (!key) return null;
  api.annexLane(key, lane).then((r) => {
    state.laneDetail[lane] = (r && r.detail) || null;
    if (state.laneDetail[lane]) {
      state.laneDetail[lane].key = (r && r.detail_key) || {};
      emit("lanedetail", lane);
    }
  }).catch(() => { state.laneDetail[lane] = null; });
  return null;
}

/** The wub_lfo rate segments, drawn as segments and never as ticks. */
export function lfoSegments() {
  const a = state.annex;
  return (a && Array.isArray(a.wub_lfo)) ? a.wub_lfo : null;
}

export function sectionAt(t) {
  for (const s of index.sections) if (t >= s.t0 && t < s.t1) return s;
  return null;
}

on("project", () => _onsetCache.clear());
on("overlay", () => _onsetCache.clear());
