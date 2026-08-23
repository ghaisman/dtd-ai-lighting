/* ══════════════════════════════════════════════════════════════════════
   timeline.js — THE STAGE: the whole-song strip, the ruler, the waveform,
   the onset lanes and the ONE overlay they share.
   docs/design/UX2.md §4.5, §7; LIGHTDESK.md 4.2.2-4.2.5, 7.3-7.6.

   WHAT UX2 CHANGED HERE.  M1 stacked SIX time surfaces in the centre
   column and painted EIGHT canvases into them — overview + its overlay,
   ruler, waveform + its overlay, onset ribbon, cue lanes + their overlay —
   with three of the bands indented by a 208 px column of pure black (D9)
   and the playhead drawn three separate times, once per live layer, so
   the one moving object on the screen read as three unrelated lines (D5).

   UX2 §4.5 asks for a layered arrangement instead.  The shell's markup
   gives five bands; this module gives them FIVE canvases and ONE overlay:

       overview     the whole song and its section names, FULL WIDTH, and
                    a bright window you drag.  Its static half is cached
                    off-document and blitted, so the frame loop costs one
                    drawImage instead of 1900 fillRects.
       ruler        bars, ticks, anchors, and NOTHING else.  The section
                    names moved up to the overview (D6); the tint moved
                    out of the lane area and became a 4 px strip (§7.1).
       waveform     the mix, coloured by the bands the LAW measures.
       onsets       ticks only — the lane names live in the shell's gutter
                    (`#onset-legend`) instead of being painted at x = 0
                    where the first cue of the song covers them (D7).
       cue lanes    tracks.js owns everything inside.
       overlay      ONE canvas across all four detail bands, so the
                    playhead is a single continuous line from the ruler
                    down through the cue lanes (§7.4.3), the loop is one
                    region rather than three tints, and the snap feedback
                    and the drag ghost are drawn where the eye already is.

   RETIRED, DELIBERATELY: `overview-overlay`, `wave-overlay` and
   `lane-overlay`.  They are removed from the document at init by the two
   lines that name them, so the ids stay honest in the markup and the
   canvas count on the resting screen is six, not thirteen.

   Two waveforms, always (7.3): a whole-track overview that finds the
   transitions, and a zoomed detail waveform with the playhead.  Both are
   drawn from the server's own peak pyramid — an `LDPK` blob whose 24-byte
   header carries the bin size and the SOURCE's own sample rate — onto a
   backing canvas when the view range changes, never per frame.

   The band colouring is NOT Serato's crossovers: it is the bands the LAW
   measures (kick 30-110, snare 180-450 + 2-8k, the wub band roles), served
   as `LDBD` and drawn in the same colours as the onset lanes, so the low
   band spike and the kick tick read in one glance.

   The answered/unanswered overlay is SERVED (/api/project/onsets), built
   on the same `_Laws.count_laser` partition L5 counts on.  A hollow tick
   is an onset no laser event answers within a 32nd.  It is the single most
   valuable thing on the screen, and it must never be a local guess.

   The grid is READ-ONLY (7.5).  No tempo detection, no grid editing.
   ══════════════════════════════════════════════════════════════════════ */

import * as api from "./api.js";
import * as store from "./store.js";
import * as transport from "./transport.js";
import { $, el, clear, fitCanvas, crisp, cssVar, rgba, clamp, mmssShort, num,
         tip, untip, debounce, rafOnce, escapeHtml, nearestIndex } from "./util.js";

/* ── geometry: the ONE place x <-> t is decided ───────────────────── */
export const geo = { w: 0, t0: 0, t1: 1 };

export function xOf(t) {
  return (t - geo.t0) / Math.max(1e-9, geo.t1 - geo.t0) * geo.w;
}
export function tOf(x) {
  return geo.t0 + (x / Math.max(1, geo.w)) * (geo.t1 - geo.t0);
}
export function pxPerSec() { return geo.w / Math.max(1e-9, geo.t1 - geo.t0); }

/* ── colour, §7.1: four accents, each with exactly one meaning ────── */
const LANE_VAR = {
  kick: "--amber", snare: "--phosphor", wub: "--red",
  wub_lfo: "--red", vocal: "--cyan", lead: "--phosphor-bright",
};
/* Sections stop being six saturated hues washed over the work.  They are a
   4 px strip under the ruler and one boundary line through the lanes, in
   the neutral ink at four weights: RANK, not colour. */
const SECTION_WEIGHT = {
  drop: "--ink", drop_body: "--ink", fill: "--ink-2", build: "--ink-2",
  breakdown: "--ink-3", groove: "--ink-3", verse: "--ink-3",
  intro: "--line-strong", speech: "--line-strong", ambient: "--line-strong",
  outro: "--line-strong", void: "--line-strong",
};
const STEM_VAR = { drums: "--amber", bass: "--red", vocals: "--cyan", other: "--phosphor" };

/* the profile publishes the lane colours; LANE_VAR is only the fallback
   that keeps the ribbons readable with the backend down */
export function laneColor(l) {
  return cssVar(store.laneColorVar(l) || LANE_VAR[l] || "--phosphor");
}
/** A section's weight in the neutral ramp (§7.1). */
export function sectionColor(k) { return cssVar(SECTION_WEIGHT[k] || "--ink-3"); }
function stemColor(s) { return cssVar(STEM_VAR[s] || "--phosphor"); }

/* ── the peak pyramid ─────────────────────────────────────────────── */
let meta = null;           // /api/audio/cache
let building = false;
let overviewPeaks = null;  // the whole song, one coarse fetch
let detailPeaks = null;    // the view window
let detailBands = null;
let stemPeaks = {};
let stemInfo = null;

function srcMeta(src) {
  const m = meta && meta.meta && meta.meta.sources;
  return (m && m[src]) || null;
}

/** Pick the pyramid level whose bin is closest to one pixel (7.3). */
function levelFor(src, spanS, widthPx, hop, levels) {
  const sm = srcMeta(src);
  const sr = (sm && sm.sr) || (meta && meta.meta && meta.meta.sr) || 0;
  if (!sr || !widthPx) return { level: 0, sr, bin: hop };
  const want = spanS * sr / widthPx;
  let level = Math.round(Math.log2(Math.max(1, want / hop)));
  level = clamp(level, 0, (levels || 1) - 1);
  return { level, sr, bin: hop * Math.pow(2, level) };
}

async function loadMeta() {
  meta = null; overviewPeaks = null; detailPeaks = null; detailBands = null;
  stemPeaks = {}; stemInfo = null;
  try { meta = await api.audioCache({}); } catch (e) { meta = null; }
  if (meta && !meta.present && !building) {
    building = true;
    store.emit("status", { msg: "building the waveform pyramids — a few seconds "
      + "for a 4½-minute song, and cached forever after" });
    try {
      const job = await api.audioBuild({});
      await pollJob(job && (job.id || job.job));
      meta = await api.audioCache({});
      store.emit("status", { msg: "waveform ready" });
    } catch (e) {
      store.degrade("the peak pyramid could not be built (" + (e.detail || e.message)
        + ") — the timeline still edits, but there is no waveform to author to");
    }
    building = false;
  }
  try { stemInfo = await api.stems({}); } catch (e) { stemInfo = null; }
  store.emit("stems", stemInfo);
  syncOnsetBand();
  invalidate();
  scheduleDraw();
}

async function pollJob(id) {
  if (!id) return;
  for (let k = 0; k < JOB_POLLS; k++) {
    const j = await api.job(id);
    if (j && (j.done || j.state === "done" || j.state === "error")) return j;
    await new Promise((res) => setTimeout(res, JOB_WAIT_MS));
  }
}
const JOB_POLLS = 120, JOB_WAIT_MS = 500;

async function fetchWindow(src, t0, t1, widthPx) {
  if (!meta || !meta.present) return null;
  const pick = levelFor(src, t1 - t0, widthPx, meta.base_bin, meta.levels);
  if (!pick.sr) return null;
  const binS = pick.bin / pick.sr;
  const i0 = Math.max(0, Math.floor(t0 / binS));
  const i1 = Math.ceil(t1 / binS) + 1;
  try {
    const p = await api.peaks({ source: src, level: pick.level, i0, i1 });
    return p;
  } catch (e) { return null; }
}

async function fetchBands(src, t0, t1, widthPx) {
  if (!meta || !meta.present) return null;
  const pick = levelFor(src, t1 - t0, widthPx, meta.band_hop, meta.band_levels);
  if (!pick.sr) return null;
  const binS = pick.bin / pick.sr;
  const i0 = Math.max(0, Math.floor(t0 / binS));
  const i1 = Math.ceil(t1 / binS) + 1;
  try {
    const b = await api.bands({ source: src, level: pick.level, i0, i1 });
    const sm = srcMeta(src);
    b.laneNames = (sm && sm.lanes) || Object.keys((meta.bands || {}));
    return b;
  } catch (e) { return null; }
}

export function stems() { return stemInfo; }
function stemCaveat(s) {
  const c = stemInfo && stemInfo.caveats;
  return (c && (c[s] || c[s + "_caveat"])) || "";
}

/* ══════════════════════════════════════════════════════════════════════
   INIT — the shell owns the markup; this module owns what is painted in
   it.  Every node comes from an id the shell declares.
   ══════════════════════════════════════════════════════════════════════ */
let els = null;
let ovCache = null;        // the static overview, off-document, blitted

export function init() {
  /* The three live layers M1 needed are retired: the overview caches its
     static half instead, and one overlay now spans every detail band. */
  for (const dead of [$("overview-overlay"), $("wave-overlay"), $("lane-overlay")]) {
    if (dead && dead.parentNode) dead.parentNode.removeChild(dead);
  }

  els = {
    grid: $("stage-grid"),
    stage: $("stage"),
    ovWrap: $("overview-wrap"), ov: $("overview-canvas"),
    rulerWrap: $("ruler-wrap"), ruler: $("ruler-canvas"),
    waveWrap: $("wave-wrap"), wave: $("wave-canvas"),
    ribWrap: $("ribbon-wrap"), rib: $("ribbon-canvas"),
    legend: $("onset-legend"),
    body: $("timeline-body"),
    overlay: null,
  };
  if (!els.ov || !els.ruler || !els.wave || !els.rib) { els = null; return; }

  /* ONE overlay over the ruler, the waveform, the onsets and the lanes.
     It is absolutely positioned against #stage (the shell's only
     positioned ancestor here), never hit-tested, and laid out from the
     bands' own rectangles so it cannot drift when the shell's tokens
     change under a media query. */
  els.overlay = el("canvas", { style: OVERLAY_STYLE });
  (els.stage || document.body).appendChild(els.overlay);

  const relayout = () => { layoutOverlay(); invalidate(); scheduleDraw(); };
  new ResizeObserver(relayout).observe(els.stage || document.body);
  if (els.grid) new ResizeObserver(relayout).observe(els.grid);

  wireOverview();
  wireRuler();
  wireOnsets();

  /* Ctrl+wheel zooms at the pointer, Shift+wheel scrolls time (4.4) */
  for (const node of [els.ovWrap, els.rulerWrap, els.waveWrap, els.ribWrap]) {
    if (node) node.addEventListener("wheel", onWheel, { passive: false });
  }

  store.on("view", () => { invalidate(); scheduleDraw(); });
  store.on("project", () => { loadMeta(); invalidate(); scheduleDraw(); });
  store.on("overlay", () => { invalidate(); scheduleDraw(); });
  store.on("lanedetail", () => { invalidate(); scheduleDraw(); });
  store.on("annex", () => { invalidate(); syncOnsetBand(); scheduleDraw(); });
  store.on("audio", () => { invalidate(); scheduleDraw(); });
  store.on("catalog", syncOnsetBand);

  layoutOverlay();
  syncOnsetBand();
}
const OVERLAY_STYLE = "position:absolute;pointer-events:none;z-index:5;"
  + "left:0;top:0;width:0;height:0;display:block";

/** The overlay's rectangle: from the top of the ruler to the bottom of the
 *  cue lanes, starting where the time axis starts. */
function layoutOverlay() {
  if (!els || !els.overlay) return;
  const host = (els.stage || document.body).getBoundingClientRect();
  const a = (els.rulerWrap || els.waveWrap).getBoundingClientRect();
  const b = (els.body || els.waveWrap).getBoundingClientRect();
  const w = Math.max(1, a.width), h = Math.max(1, b.bottom - a.top);
  const s = els.overlay.style;
  s.left = (a.left - host.left) + "px";
  s.top = (a.top - host.top) + "px";
  s.width = w + "px";
  s.height = h + "px";
  overlayBands = {
    ruler: bandOf(a, a),
    wave: bandOf(a, (els.waveWrap || a).getBoundingClientRect()),
    ons: bandOf(a, (els.ribWrap || a).getBoundingClientRect()),
    lanes: bandOf(a, b),
  };
  lastToken = "";
}
let overlayBands = null;
function bandOf(top, r) { return { y: r.top - top.top, h: r.height }; }

/** Where the cue lanes sit inside the overlay — tracks.js draws there. */
export function laneBand() {
  return (overlayBands && overlayBands.lanes) || { y: 0, h: 0 };
}

const ZOOM_IN = 0.8, ZOOM_OUT = 1.25, SCROLL_FRAC = 0.12;

export function onWheel(e) {
  if (e.ctrlKey) {
    e.preventDefault();
    const host = e.currentTarget.getBoundingClientRect();
    store.zoomAt(tOf(e.clientX - host.left), e.deltaY > 0 ? ZOOM_OUT : ZOOM_IN);
  } else if (e.shiftKey) {
    e.preventDefault();
    store.scrollBy((geo.t1 - geo.t0) * SCROLL_FRAC * Math.sign(e.deltaY));
  }
}

/* ── the overview is a NAVIGATOR: drag the window, click to jump ───── */
function wireOverview() {
  els.ov.addEventListener("pointerdown", (e) => {
    const r = els.ov.getBoundingClientRect();
    const dur = store.duration() || 1;
    const at = (ev) => clamp((ev.clientX - r.left) / r.width, 0, 1) * dur;
    const V = store.state.view;
    const span = V.t1 - V.t0;
    if (span < dur && at(e) >= V.t0 && at(e) <= V.t1) {
      const grab = at(e) - V.t0;
      const pan = (ev) => store.setWindow(at(ev) - grab, at(ev) - grab + span);
      const up = () => {
        window.removeEventListener("pointermove", pan);
        window.removeEventListener("pointerup", up);
      };
      window.addEventListener("pointermove", pan);
      window.addEventListener("pointerup", up);
      return;
    }
    const go = (ev) => { transport.seek(at(ev)); store.ensureVisible(at(ev)); };
    go(e);
    const mv = (ev) => go(ev);
    const up = () => {
      window.removeEventListener("pointermove", mv);
      window.removeEventListener("pointerup", up);
    };
    window.addEventListener("pointermove", mv);
    window.addEventListener("pointerup", up);
  });
  els.ov.addEventListener("pointermove", overviewHover);
  els.ov.addEventListener("pointerleave", untip);
}

function wireRuler() {
  const scrub = (node) => {
    node.addEventListener("pointerdown", (e) => {
      const r = node.getBoundingClientRect();
      const go = (ev) => transport.seek(tOf(ev.clientX - r.left));
      go(e);
      const mv = (ev) => go(ev);
      const up = () => {
        window.removeEventListener("pointermove", mv);
        window.removeEventListener("pointerup", up);
      };
      window.addEventListener("pointermove", mv);
      window.addEventListener("pointerup", up);
    });
  };
  scrub(els.ruler);
  /* the waveform scrubs too: it is the biggest band and the one people
     point at, and M1 made you find the 34 px ruler instead */
  scrub(els.wave);
  els.ruler.addEventListener("pointermove", rulerHover);
  els.ruler.addEventListener("pointerleave", untip);
}

function wireOnsets() {
  els.rib.addEventListener("pointermove", ribbonHover);
  els.rib.addEventListener("pointerleave", untip);
  els.rib.addEventListener("pointerdown", (e) => {
    const hit = ribbonHit(e);
    if (hit) transport.seek(hit.t);
  });
}

/* ══════════════════════════════════════════════════════════════════════
   THE ONSET BAND'S HEIGHT.  §4.5 moved the lane names into the shell's
   gutter (`#onset-legend`, painted by main.js) instead of into the canvas
   at x = 0, where the first cue of the song covered them (D7).  Only this
   module knows how many lanes the annex published, so only this module can
   say how tall the band has to be for six 11 px names to fit without being
   clipped (C3) and for each name to sit on its own row of ticks.  The
   shell's `body.no-onsets` fold overrides the whole row template, so it
   still wins over the custom property set here.
   ══════════════════════════════════════════════════════════════════════ */
const ONS_ROW_H = 14, ONS_MIN_H = 28, ONS_MAX_H = 98, ONS_SHARE = 0.11;

function onsetsOpen() { return !document.body.classList.contains("no-onsets"); }

function syncOnsetBand() {
  if (!els || !els.grid) return;
  const n = store.onsetLanes().length;
  const stageH = els.grid.getBoundingClientRect().height || 0;
  const cap = Math.max(ONS_MIN_H, Math.min(ONS_MAX_H, Math.round(stageH * ONS_SHARE)));
  const px = n ? clamp(n * ONS_ROW_H, ONS_MIN_H, cap) : 0;
  els.grid.style.setProperty("--ribbon-h", px + "px");
  if (els.ribWrap && els.ribWrap.parentNode) {
    els.ribWrap.parentNode.style.display = px ? "" : "none";
  }
}

/* ── redraw plumbing ──────────────────────────────────────────────── */
let dirty = true;
export function invalidate() { dirty = true; }
export const scheduleDraw = rafOnce(() => draw());

const requestDetail = debounce(async () => {
  const w = Math.max(1, Math.round(geo.w));
  const t0 = geo.t0, t1 = geo.t1;
  detailPeaks = await fetchWindow("mix", t0, t1, w);
  detailBands = await fetchBands("mix", t0, t1, w);
  const next = {};
  for (const s of store.state.view.stems) next[s] = await fetchWindow(s, t0, t1, w);
  stemPeaks = next;
  dirty = true;
  draw();
}, 80);

const requestOverview = debounce(async () => {
  const dur = store.duration();
  if (!dur || !els) return;
  const w = Math.max(1, Math.round(els.ov.getBoundingClientRect().width));
  overviewPeaks = await fetchWindow("mix", 0, dur, w);
  dirty = true;
  draw();
}, 60);

/* ── the full draw ────────────────────────────────────────────────── */
export function draw() {
  if (!els) return;
  const V = store.state.view;
  const r = els.waveWrap.getBoundingClientRect();
  geo.w = r.width; geo.t0 = V.t0; geo.t1 = V.t1;
  if (dirty) {
    if (!overviewPeaks) requestOverview();
    requestDetail();
    drawOverview();
    drawRuler();
    drawWave();
    drawRibbons();
    dirty = false;
    lastToken = "";
  }
  drawPlayhead();
}

/* ── 4.2.2 OVERVIEW — the whole song and the section names, ONCE ───── */
const OV_BAND = 13, OV_LABEL_MIN = 46;
const META_FONT = '11px Inter, system-ui, "Segoe UI", sans-serif';
const DATA_FONT = '11px "JetBrains Mono", ui-monospace, monospace';

/** The static half goes to a canvas that is never in the document, so the
 *  frame loop blits it instead of redrawing 1900 columns 60 times a
 *  second, and §4.4's canvas count stays honest. */
function drawOverview() {
  const r = els.ov.getBoundingClientRect();
  const dpr = window.devicePixelRatio || 1;
  const w = Math.max(1, r.width), h = Math.max(1, r.height);
  if (!ovCache) ovCache = document.createElement("canvas");
  ovCache.width = Math.round(w * dpr);
  ovCache.height = Math.round(h * dpr);
  const ctx = ovCache.getContext("2d");
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, w, h);
  ctx.font = META_FONT;
  ctx.textBaseline = "alphabetic";
  ctx.fillStyle = cssVar("--s1");
  ctx.fillRect(0, 0, w, h);

  const dur = store.duration() || 1;
  const waveH = h - OV_BAND;
  const mid = waveH / 2;

  if (overviewPeaks) {
    ctx.fillStyle = cssVar("--ink-3");
    const p = overviewPeaks;
    for (let i = 0; i < p.n; i++) {
      const x = ((p.i0 + i) * p.bin_s) / dur * w;
      const a = Math.abs(p.pairs[i * 2]) / PCM_MAX;
      const b = Math.abs(p.pairs[i * 2 + 1]) / PCM_MAX;
      const amp = Math.max(a, b) * mid;
      ctx.fillRect(x, mid - amp, Math.max(1, w / p.n), Math.max(1, amp * 2));
    }
  } else {
    ctx.fillStyle = cssVar("--ink-3");
    ctx.fillText(meta && meta.present ? "reading the peak pyramid…"
      : "no waveform cached for this song yet", 8, mid + 4);
  }

  /* the section band: rank in the neutral ramp, ONE set of names (D6) */
  for (const s of store.index.sections) {
    const x0 = s.t0 / dur * w, x1 = s.t1 / dur * w;
    ctx.fillStyle = sectionColor(s.kind);
    ctx.fillRect(x0, h - OV_BAND, Math.max(1, x1 - x0), OV_BAND);
    ctx.strokeStyle = cssVar("--s0");
    ctx.beginPath();
    ctx.moveTo(crisp(x0), h - OV_BAND); ctx.lineTo(crisp(x0), h);
    ctx.stroke();
    if (x1 - x0 > OV_LABEL_MIN) {
      ctx.fillStyle = cssVar("--s0");
      ctx.save();
      ctx.beginPath();
      ctx.rect(x0, h - OV_BAND, Math.max(1, x1 - x0 - 4), OV_BAND);
      ctx.clip();
      ctx.fillText(String(s.name || s.kind), x0 + 4, h - 3);
      ctx.restore();
    }
  }

  /* hard-lock anchors: the instants the whole show hangs on */
  ctx.strokeStyle = cssVar("--a-laser");
  for (const a of store.index.anchors) {
    const x = crisp((a.t || 0) / dur * w);
    ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, waveH); ctx.stroke();
  }
}
const PCM_MAX = 32768;

/** The live half: blit, then the window you can drag, then the playhead. */
function paintOverview(t) {
  const { ctx, w, h } = fitCanvas(els.ov);
  ctx.clearRect(0, 0, w, h);
  if (ovCache && ovCache.width) ctx.drawImage(ovCache, 0, 0, w, h);
  const dur = store.duration() || 1;
  const bx = geo.t0 / dur * w;
  const bw = Math.max(2, (geo.t1 - geo.t0) / dur * w);
  ctx.fillStyle = rgba(cssVar("--ink"), 0.09);
  ctx.fillRect(bx, 0, bw, h - OV_BAND);
  ctx.strokeStyle = cssVar("--ink-2");
  ctx.lineWidth = 1;
  ctx.strokeRect(crisp(bx), 0.5, bw, h - OV_BAND - 1);
  ctx.strokeStyle = cssVar("--sel");
  const px = crisp(t / dur * w);
  ctx.beginPath(); ctx.moveTo(px, 0); ctx.lineTo(px, h); ctx.stroke();
}

/* ── 4.2.3 RULER — bars, ticks, anchors, and nothing else (§4.5) ──── */
const RULER_BAR_Y = 15;
const TICK_SUB = 3, TICK_BEAT = 5, TICK_BAR = 9;
const MIN_TICK_PX = 5, BAR_LABEL_PX = 40;
const SEC_STRIP = 4, LM_H = 7, ANCHOR_W = 4, ANCHOR_H = 6;
const MS_PER_S = 1000;

function leadS() {
  const P = store.state.profile || {};
  return (P.lead_s || {}).lasers || 0;
}

function drawRuler() {
  const { ctx, w, h } = fitCanvas(els.ruler);
  geo.w = w;
  ctx.clearRect(0, 0, w, h);
  ctx.fillStyle = cssVar("--s1");
  ctx.fillRect(0, 0, w, h);
  ctx.font = DATA_FONT;
  ctx.textBaseline = "alphabetic";
  const g = store.grid();
  const V = store.state.view;
  const base = h - SEC_STRIP;
  /* 4.2.10: OUTPUT TIME labels the ruler with the wire frame that made
     the light.  The lead is the profile's, never a literal (R9). */
  const lead = V.timeBase === "wire" ? leadS() : 0;

  /* §7.1: the section tint LEAVES the lane area and becomes a 4 px strip */
  for (const s of store.index.sections) {
    const x0 = xOf(s.t0), x1 = xOf(s.t1);
    if (x1 < 0 || x0 > w) continue;
    ctx.fillStyle = sectionColor(s.kind);
    ctx.fillRect(x0, h - SEC_STRIP, Math.max(1, x1 - x0), SEC_STRIP);
    ctx.strokeStyle = cssVar("--s1");
    ctx.beginPath();
    ctx.moveTo(crisp(x0), h - SEC_STRIP); ctx.lineTo(crisp(x0), h);
    ctx.stroke();
  }

  if (g) {
    const per = store.perBeat(V.snap);
    if (per && pxPerSec() * (g.beat / per) > MIN_TICK_PX) {
      ctx.strokeStyle = cssVar("--line");
      const step = g.beat / per;
      const k0 = Math.ceil((geo.t0 - g.t0) / step);
      for (let t = g.t0 + k0 * step; t <= geo.t1; t += step) {
        const x = crisp(xOf(t));
        ctx.beginPath(); ctx.moveTo(x, base - TICK_SUB); ctx.lineTo(x, base); ctx.stroke();
      }
    }
    if (pxPerSec() * g.beat > MIN_TICK_PX) {
      let k = Math.ceil((geo.t0 - g.t0) / g.beat);
      for (let t = g.t0 + k * g.beat; t <= geo.t1; t += g.beat, k++) {
        const x = crisp(xOf(t));
        const down = ((k % g.bpb) + g.bpb) % g.bpb === 0;
        ctx.strokeStyle = down ? cssVar("--ink-3") : cssVar("--line-strong");
        ctx.beginPath();
        ctx.moveTo(x, base - (down ? TICK_BAR : TICK_BEAT));
        ctx.lineTo(x, base);
        ctx.stroke();
      }
    }
    const spb = pxPerSec() * g.bar;
    const everyN = spb > BAR_LABEL_PX ? 1 : Math.ceil(BAR_LABEL_PX / Math.max(1, spb));
    let b0 = Math.floor((geo.t0 - g.t0) / g.bar);
    b0 -= ((b0 % everyN) + everyN) % everyN;
    ctx.fillStyle = cssVar("--ink-2");
    for (let b = b0; store.tOf(b, 0) <= geo.t1; b += everyN) {
      const t = store.tOf(b, 0);
      if (t < geo.t0 - g.bar) continue;
      ctx.fillText(String(b), xOf(t - lead) + 3, RULER_BAR_Y);
    }
  } else {
    ctx.fillStyle = cssVar("--ink-3");
    ctx.fillText("no grid in the show header", 6, RULER_BAR_Y);
  }

  /* landmarks with their ± as brackets, never hairlines (7.6) */
  for (const L of store.index.landmarks) {
    if (L.t < geo.t0 || L.t > geo.t1) continue;
    const prec = (L.precision_ms || 0) / MS_PER_S;
    const x = xOf(L.t), xa = xOf(L.t - prec), xb = xOf(L.t + prec);
    ctx.strokeStyle = cssVar("--ink-3");
    ctx.globalAlpha = L.confidence === "high" ? 1 : (L.confidence === "med" ? 0.7 : 0.45);
    ctx.beginPath();
    ctx.moveTo(crisp(xa), 1); ctx.lineTo(crisp(xa), LM_H);
    ctx.moveTo(crisp(xa), LM_H / 2); ctx.lineTo(crisp(xb), LM_H / 2);
    ctx.moveTo(crisp(xb), 1); ctx.lineTo(crisp(xb), LM_H);
    ctx.stroke();
    ctx.globalAlpha = 1;
    ctx.fillStyle = cssVar("--ink-3");
    ctx.fillRect(crisp(x) - 1, 1, 2, LM_H);
  }

  /* hard-lock anchors get their own glyph (7.6) */
  ctx.fillStyle = cssVar("--a-laser");
  for (const a of store.index.anchors) {
    if (a.t < geo.t0 || a.t > geo.t1) continue;
    const x = xOf(a.t);
    ctx.beginPath();
    ctx.moveTo(x, 0); ctx.lineTo(x + ANCHOR_W, ANCHOR_H); ctx.lineTo(x - ANCHOR_W, ANCHOR_H);
    ctx.closePath(); ctx.fill();
  }
}

/* ── 4.2.4 / 7.3 WAVEFORM ─────────────────────────────────────────── */
function drawWave() {
  const { ctx, w, h } = fitCanvas(els.wave);
  geo.w = w;
  ctx.clearRect(0, 0, w, h);
  ctx.fillStyle = cssVar("--s1");
  ctx.fillRect(0, 0, w, h);
  const shown = store.state.view.stems;
  const rows = 1 + shown.length;
  const rowH = h / rows;

  drawPeakRow(ctx, w, 0, rowH, detailPeaks, "mix", detailBands);
  shown.forEach((s, k) => drawPeakRow(ctx, w, rowH * (k + 1), rowH, stemPeaks[s], s, null));
}

function drawPeakRow(ctx, w, y0, hRow, p, name, bands) {
  const mid = y0 + hRow / 2;
  ctx.font = META_FONT;
  ctx.strokeStyle = cssVar("--line");
  ctx.beginPath(); ctx.moveTo(0, crisp(mid)); ctx.lineTo(w, crisp(mid)); ctx.stroke();

  if (!p || !p.n) {
    ctx.fillStyle = cssVar("--ink-3");
    ctx.fillText(name === "mix" ? "no peak data for this window"
                                : (name + ": no cached stem peaks"), 8, mid - 6);
    return;
  }
  const amp = hRow / 2 - 2;
  const colW = Math.max(1, pxPerSec() * p.bin_s);
  const coloured = !!(bands && bands.n && name === "mix");

  /* With bands, the envelope is the FRAME and the colour carries the
     information; without them it is the picture.  Five additive lanes at
     full strength wash to white, which teaches nothing. */
  ctx.fillStyle = name !== "mix" ? rgba(stemColor(name), 0.7)
    : (coloured ? cssVar("--line-strong") : cssVar("--ink-3"));
  for (let i = 0; i < p.n; i++) {
    const x = xOf((p.i0 + i) * p.bin_s);
    if (x > w) break;
    if (x + colW < 0) continue;
    const lo = p.pairs[i * 2] / PCM_MAX, hi = p.pairs[i * 2 + 1] / PCM_MAX;
    ctx.fillRect(x, mid - hi * amp, colW, Math.max(1, (hi - lo) * amp));
  }

  /* The law's own bands, in the onset lanes' colours (7.3): each column is
     painted by the band that OWNS it, so the picture answers "which lane is
     this" at a glance.  Five additive lanes wash to white and teach nothing;
     the dominant band is what the metric counts, and it is what you see. */
  if (coloured) {
    const bw = Math.max(1, pxPerSec() * bands.bin_s);
    const cols = [];
    for (const nm of bands.laneNames) cols.push(laneColor(nm));
    for (let i = 0; i < bands.n; i++) {
      const x = xOf((bands.i0 + i) * bands.bin_s);
      if (x > w) break;
      if (x + bw < 0) continue;
      let best = -1, bestV = 0, total = 0;
      for (let j = 0; j < bands.lanes; j++) {
        const v = bands.u8[i * bands.lanes + j];
        total += v;
        if (v > bestV) { bestV = v; best = j; }
      }
      if (best < 0 || !bestV) continue;
      /* the envelope this column sits in, from the peak pyramid */
      const k = Math.round(((bands.i0 + i) * bands.bin_s) / p.bin_s) - p.i0;
      let a = (bestV / BYTE_MAX) * amp;
      if (k >= 0 && k < p.n) {
        const lo = p.pairs[k * 2] / PCM_MAX, hi = p.pairs[k * 2 + 1] / PCM_MAX;
        a = Math.max(Math.abs(lo), Math.abs(hi)) * amp;
      }
      /* how clearly it wins decides how saturated the colour is */
      const share = total ? bestV / total : 1;
      ctx.fillStyle = rgba(cols[best] || cssVar("--ink-2"),
                           BAND_ALPHA_MIN + share * BAND_ALPHA_SPAN);
      ctx.fillRect(x, mid - a, bw, Math.max(1, a * 2));
    }
  }

  if (name !== "mix") {
    const caveat = stemCaveat(name);
    ctx.fillStyle = stemColor(name);
    ctx.fillText(name + (caveat ? "  ! " + caveat : ""), 8, y0 + 11);
  }
}
const BYTE_MAX = 255;
const BAND_ALPHA_MIN = 0.28, BAND_ALPHA_SPAN = 0.34;

/* ── 4.2.5 ONSET LANES — ticks here, names in the gutter ───────────── */
const RIB_PAD = 2, LFO_LABEL_MIN = 26, HIT_PX = 5;
let ribbonRows = [];

function drawRibbons() {
  const { ctx, w, h } = fitCanvas(els.rib);
  geo.w = w;
  ctx.clearRect(0, 0, w, h);
  ctx.fillStyle = cssVar("--s1");
  ctx.fillRect(0, 0, w, h);
  ctx.font = META_FONT;
  const lanes = onsetsOpen() ? store.onsetLanes() : [];
  ribbonRows = [];
  if (!lanes.length) {
    if (!store.onsetLanes().length && h > ONS_SHUT_H) {
      ctx.fillStyle = cssVar("--ink-3");
      ctx.fillText("no annex for this song — 7.1 gate 3: no annex, no timeline. "
        + "The onset lanes are the reason this desk exists.", 8, h / 2 + 4);
    }
    return;
  }
  const rowH = h / lanes.length;

  lanes.forEach((lane, k) => {
    const y0 = k * rowH, yb = y0 + rowH - 1;
    ribbonRows.push({ lane, y0, y1: y0 + rowH });
    if (k) {
      ctx.strokeStyle = cssVar("--line");
      ctx.beginPath(); ctx.moveTo(0, crisp(y0)); ctx.lineTo(w, crisp(y0)); ctx.stroke();
    }

    if (lane === "wub_lfo") { drawLfo(ctx, y0, rowH); return; }

    const ts = store.onsetTimes(lane);
    if (!ts || !ts.length) return;
    const det = store.onsetDetail(lane);      /* fetched once, then redrawn */
    const answered = store.onsetAnswered(lane);
    const inDrop = store.onsetInDrop(lane);
    const col = laneColor(lane);
    const start = Math.max(0, nearestIndex(ts, geo.t0) - 1);
    for (let i = start; i < ts.length; i++) {
      const t = ts[i];
      if (t > geo.t1) break;
      if (t < geo.t0) continue;
      const x = crisp(xOf(t));
      const lvl = det && det.lvl ? clamp(det.lvl[i], 0, 1) : 1;
      const conf = det && det.conf ? det.conf[i] : 0;
      const off16 = det && det.off16 ? det.off16[i] : 0;
      const hTick = Math.max(2, (rowH - RIB_PAD) * lvl);
      ctx.globalAlpha = conf === 0 ? 1 : (conf === 1 ? 0.66 : 0.4);
      const c = off16 ? cssVar("--ink") : col;
      if (answered && !answered[i]) {
        /* hollow = no laser event answers it within a 32nd (L5) */
        ctx.strokeStyle = c;
        ctx.strokeRect(x - 1, yb - hTick, 2, hTick);
      } else {
        ctx.fillStyle = c;
        ctx.fillRect(x - 1, yb - hTick, 2, hTick);
      }
      if (inDrop && inDrop[i]) {
        ctx.fillStyle = rgba(c, 0.5);
        ctx.fillRect(x - 1, yb - 1, 2, 1);
      }
      ctx.globalAlpha = 1;
    }
  });
}

function drawLfo(ctx, y0, rowH) {
  const segs = store.lfoSegments();
  if (!segs) {
    ctx.fillStyle = cssVar("--ink-3");
    ctx.fillText("no LFO segments published — the documented fallback is "
      + 'grid: {"onsets": "wub"}, never an invented rate', 8, y0 + rowH - 3);
    return;
  }
  for (const s of segs) {
    if (s.t1 < geo.t0 || s.t0 > geo.t1) continue;
    const x0 = xOf(s.t0), x1 = xOf(s.t1);
    ctx.fillStyle = rgba(laneColor("wub_lfo"), 0.24);
    ctx.strokeStyle = laneColor("wub_lfo");
    ctx.fillRect(x0, y0 + RIB_PAD, Math.max(1, x1 - x0), Math.max(1, rowH - RIB_PAD * 2));
    ctx.strokeRect(crisp(x0), y0 + RIB_PAD, Math.max(1, x1 - x0),
                   Math.max(1, rowH - RIB_PAD * 2));
    if (x1 - x0 > LFO_LABEL_MIN) {
      ctx.fillStyle = cssVar("--ink");
      ctx.fillText(String(s.rate || ""), x0 + 4, y0 + rowH - 3);
    }
  }
}

/* ── hover readouts ───────────────────────────────────────────────── */
function ribbonHit(e) {
  const r = els.rib.getBoundingClientRect();
  const y = e.clientY - r.top, x = e.clientX - r.left;
  const row = ribbonRows.find((q) => y >= q.y0 && y < q.y1);
  if (!row || row.lane === "wub_lfo") return null;
  const ts = store.onsetTimes(row.lane);
  if (!ts || !ts.length) return null;
  const i = nearestIndex(ts, tOf(x));
  if (i < 0 || Math.abs(xOf(ts[i]) - x) > HIT_PX) return null;
  return { lane: row.lane, i, t: ts[i] };
}

const DETAIL_COLS = ["conf", "agree", "methods", "sub", "res_ms", "sub_res_ms",
                     "off16", "offgrid", "db", "step_db", "step2_db", "lvl", "z", "relaxed"];

function ribbonHover(e) {
  const hit = ribbonHit(e);
  if (!hit) { untip(); return; }
  const det = store.onsetDetail(hit.lane);
  const answered = store.onsetAnswered(hit.lane);
  const inDrop = store.onsetInDrop(hit.lane);
  const rows = ["<b>" + escapeHtml(hit.lane) + "</b> onset #" + hit.i
                + " @ <b>" + hit.t + "</b> s"];
  if (det) {
    for (const c of DETAIL_COLS) {
      if (!det[c]) continue;
      rows.push('<span class="dim">' + c + "</span> " + escapeHtml(String(det[c][hit.i])));
    }
  } else {
    rows.push('<span class="dim">annex columns loading…</span>');
  }
  if (answered) {
    rows.push(answered[hit.i]
      ? '<span class="dim">answered by a laser event within a 32nd (L5)</span>'
      : "<b>UNANSWERED</b> — no laser event within a 32nd (L5)");
  }
  if (inDrop) {
    rows.push('<span class="dim">' + (inDrop[hit.i]
      ? "inside a drop — L5 counts this one" : "outside every drop") + "</span>");
  }
  tip(rows.join("<br>"), e);
}

function overviewHover(e) {
  const r = els.ov.getBoundingClientRect();
  const dur = store.duration() || 1;
  const t = clamp((e.clientX - r.left) / r.width, 0, 1) * dur;
  const s = store.sectionAt(t);
  const rows = ["<b>" + mmssShort(t) + "</b>"];
  if (s) {
    rows.push("<b>" + escapeHtml(String(s.name || s.kind)) + "</b> "
      + '<span class="dim">' + escapeHtml(String(s.kind)) + "</span>");
    rows.push('<span class="dim">' + mmssShort(s.t0) + " → " + mmssShort(s.t1) + "</span>");
  }
  rows.push('<span class="dim">drag the bright window to move the view, '
    + "click anywhere else to jump there</span>");
  tip(rows.join("<br>"), e);
}

function rulerHover(e) {
  const g = store.grid();
  if (!g) return;
  const r = els.ruler.getBoundingClientRect();
  const px = e.clientX - r.left;
  const t = tOf(px);
  const b = store.barOf(t);
  const rows = [
    "<b>bar " + b.bar + "." + num(b.beat16, 2) + "</b> &nbsp; " + num(t, 3) + " s",
    '<span class="dim">' + num(g.bpm, 3) + " BPM, downbeat0 " + num(g.t0, 4)
      + ", " + g.bpb + "/4</span>",
  ];
  if (store.state.view.timeBase === "wire") {
    rows.push('<span class="dim">OUTPUT TIME — light leaves '
      + Math.round(leadS() * MS_PER_S) + " ms earlier; shown here only</span>");
  }
  if (g.note) rows.push('<span class="dim">' + escapeHtml(g.note) + "</span>");
  const lm = store.index.landmarks.find((L) => Math.abs(xOf(L.t) - px) < HIT_PX);
  if (lm) {
    rows.push("<b>" + escapeHtml(lm.name || lm.kind || "landmark") + "</b> "
      + num(lm.t, 3) + " s &plusmn; " + (lm.precision_ms || 0) + " ms ("
      + escapeHtml(lm.confidence || "") + ")");
  }
  const an = store.index.anchors.find((a) => Math.abs(xOf(a.t) - px) < HIT_PX);
  if (an) {
    rows.push("<b>hard-lock anchor</b> " + num(an.t, 3) + " s");
    if (an.note) rows.push('<span class="dim">' + escapeHtml(an.note) + "</span>");
  }
  tip(rows.join("<br>"), e);
}

/* ══════════════════════════════════════════════════════════════════════
   THE OVERLAY — one canvas across the ruler, the waveform, the onsets and
   the cue lanes.  tracks.js registers the painter for its own band; the
   shell's frame loop calls drawPlayhead() and tracks.drawOverlay(), and
   the token below makes whichever runs second free.
   ══════════════════════════════════════════════════════════════════════ */
let lanePainter = null;
export function registerLanePainter(fn) { lanePainter = fn; }
/** Anything that changes what the overlay shows without moving the clock
 *  (a drag, a marquee, a new selection) calls this. */
export function overlayChanged() { lastToken = ""; }

let lastToken = "";

export function paintOverlay() {
  if (!els || !els.overlay) return;
  const t = transport.songT();
  const V = store.state.view;
  const token = t + "|" + V.t0 + "|" + V.t1 + "|"
    + (V.loop ? V.loop.t0 + ":" + V.loop.t1 : "");
  if (token === lastToken) return;
  lastToken = token;

  const { ctx, w, h } = fitCanvas(els.overlay);
  geo.w = w;
  ctx.clearRect(0, 0, w, h);

  if (V.loop) {
    const x0 = xOf(V.loop.t0), x1 = xOf(V.loop.t1);
    ctx.fillStyle = rgba(cssVar("--a-mover"), 0.06);
    ctx.fillRect(x0, 0, Math.max(1, x1 - x0), h);
    ctx.strokeStyle = rgba(cssVar("--a-mover"), 0.75);
    for (const q of [x0, x1]) {
      ctx.beginPath(); ctx.moveTo(crisp(q), 0); ctx.lineTo(crisp(q), h); ctx.stroke();
    }
  }

  if (lanePainter) {
    const lb = laneBand();
    ctx.save();
    ctx.beginPath(); ctx.rect(0, lb.y, w, lb.h); ctx.clip();
    ctx.translate(0, lb.y);
    try { lanePainter(ctx, w, lb.h); } catch (e) { /* never stop the clock */ }
    ctx.restore();
  }

  /* §7.4.3: the playhead is the only thing that glows, and it is ONE line
     from the ruler down through the cue lanes. */
  const x = crisp(xOf(t));
  ctx.strokeStyle = rgba(cssVar("--sel"), 0.2);
  ctx.lineWidth = 3;
  ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, h); ctx.stroke();
  ctx.lineWidth = 1;
  ctx.strokeStyle = cssVar("--sel");
  ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, h); ctx.stroke();
  ctx.fillStyle = cssVar("--sel");
  ctx.beginPath();
  ctx.moveTo(x - PH_HEAD, 0); ctx.lineTo(x + PH_HEAD, 0); ctx.lineTo(x, PH_HEAD);
  ctx.closePath(); ctx.fill();
}
const PH_HEAD = 5;

/** The frame loop's entry point (main.js calls it every rAF). */
export function drawPlayhead() {
  if (!els) return;
  paintOverview(transport.songT());
  paintOverlay();
}
