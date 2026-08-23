/* ══════════════════════════════════════════════════════════════════════
   timeline.js — the ruler, the grid, the sections, the waveform and the
   onset ribbons.  docs/design/LIGHTDESK.md 4.2.2-4.2.5, 7.3-7.6.

   Two waveforms, always (7.3): a whole-track overview that finds the
   transitions, and a zoomed detail waveform with the playhead.  Both are
   drawn from the server's own peak pyramid — an `LDPK` blob whose 24-byte
   header carries the bin size and the SOURCE's own sample rate — onto a
   backing canvas when the view range changes, never per frame.  The
   playhead is a single line on its own overlay.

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
import { $, fitCanvas, crisp, cssVar, rgba, clamp, mmssShort, num, tip, untip,
         debounce, rafOnce, escapeHtml, nearestIndex } from "./util.js";

/* ── geometry: the ONE place x <-> t is decided ───────────────────── */
export const geo = { w: 0, t0: 0, t1: 1 };

export function xOf(t) {
  return (t - geo.t0) / Math.max(1e-9, geo.t1 - geo.t0) * geo.w;
}
export function tOf(x) {
  return geo.t0 + (x / Math.max(1, geo.w)) * (geo.t1 - geo.t0);
}
export function pxPerSec() { return geo.w / Math.max(1e-9, geo.t1 - geo.t0); }

/* ── colours ──────────────────────────────────────────────────────── */
const LANE_VAR = {
  kick: "--amber", snare: "--phosphor", wub: "--red",
  wub_lfo: "--red", vocal: "--cyan", lead: "--phosphor-bright",
};
const SECTION_VAR = {
  drop: "--red", drop_body: "--red", fill: "--amber", build: "--amber",
  breakdown: "--cyan", groove: "--phosphor", verse: "--phosphor",
  intro: "--phosphor-dim", speech: "--phosphor-dim", ambient: "--phosphor-dim",
  outro: "--phosphor-dim", void: "--phosphor-dim",
};
const STEM_VAR = { drums: "--amber", bass: "--red", vocals: "--cyan", other: "--phosphor" };

/* the profile publishes the lane colours; LANE_VAR is only the fallback
   that keeps the ribbons readable with the backend down */
export function laneColor(l) {
  return cssVar(store.laneColorVar(l) || LANE_VAR[l] || "--phosphor");
}
export function sectionColor(k) { return cssVar(SECTION_VAR[k] || "--phosphor-dim"); }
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

/* ── init ─────────────────────────────────────────────────────────── */
let els = null;

export function init() {
  els = {
    ovWrap: $("overview-wrap"), ov: $("overview-canvas"), ovOv: $("overview-overlay"),
    rulerWrap: $("ruler-wrap"), ruler: $("ruler-canvas"),
    waveWrap: $("wave-wrap"), wave: $("wave-canvas"), waveOv: $("wave-overlay"),
    ribWrap: $("ribbon-wrap"), rib: $("ribbon-canvas"),
  };

  new ResizeObserver(() => { invalidate(); scheduleDraw(); }).observe(els.waveWrap);

  /* overview: click / drag to locate (4.2.2) */
  els.ovOv.addEventListener("pointerdown", (e) => {
    const r = els.ovOv.getBoundingClientRect();
    const dur = store.duration() || 1;
    const go = (ev) => {
      const f = clamp((ev.clientX - r.left) / r.width, 0, 1);
      transport.seek(f * dur);
      store.ensureVisible(f * dur);
    };
    go(e);
    const mv = (ev) => go(ev);
    const up = () => {
      window.removeEventListener("pointermove", mv);
      window.removeEventListener("pointerup", up);
    };
    window.addEventListener("pointermove", mv);
    window.addEventListener("pointerup", up);
  });

  /* ruler: scrub */
  els.ruler.addEventListener("pointerdown", (e) => {
    const r = els.ruler.getBoundingClientRect();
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
  els.ruler.addEventListener("pointermove", rulerHover);
  els.ruler.addEventListener("pointerleave", untip);

  els.rib.addEventListener("pointermove", ribbonHover);
  els.rib.addEventListener("pointerleave", untip);
  els.rib.addEventListener("pointerdown", (e) => {
    const hit = ribbonHit(e);
    if (hit) transport.seek(hit.t);
  });

  /* Ctrl+wheel zooms at the pointer, Shift+wheel scrolls time (4.4) */
  for (const node of [els.waveWrap, els.ribWrap, els.rulerWrap]) {
    node.addEventListener("wheel", onWheel, { passive: false });
  }

  store.on("view", () => { invalidate(); scheduleDraw(); });
  store.on("project", () => { loadMeta(); invalidate(); scheduleDraw(); });
  store.on("overlay", () => { invalidate(); scheduleDraw(); });
  store.on("lanedetail", () => { invalidate(); scheduleDraw(); });
  store.on("audio", () => { invalidate(); scheduleDraw(); });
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
  }
  drawPlayhead();
}

/* ── 4.2.2 OVERVIEW ───────────────────────────────────────────────── */
const OV_BAND = 0.34, OV_LABEL_MIN = 46, SMALL_FONT = "9px JetBrains Mono, monospace";

function drawOverview() {
  const { ctx, w, h } = fitCanvas(els.ov);
  ctx.clearRect(0, 0, w, h);
  ctx.font = SMALL_FONT;
  const dur = store.duration() || 1;
  const bandH = h * OV_BAND;
  const waveH = h - bandH;
  const mid = waveH / 2;

  if (overviewPeaks) {
    ctx.fillStyle = rgba(cssVar("--phosphor"), 0.6);
    const p = overviewPeaks;
    for (let i = 0; i < p.n; i++) {
      const x = ((p.i0 + i) * p.bin_s) / dur * w;
      const a = Math.abs(p.pairs[i * 2]) / PCM_MAX;
      const b = Math.abs(p.pairs[i * 2 + 1]) / PCM_MAX;
      const amp = Math.max(a, b) * mid;
      ctx.fillRect(x, mid - amp, Math.max(1, w / p.n), Math.max(1, amp * 2));
    }
  } else {
    ctx.fillStyle = cssVar("--phosphor-dim");
    ctx.fillText(meta && meta.present ? "waveform: loading the peak pyramid"
      : "waveform: no peak cache yet", 4, mid);
  }

  /* sections as coloured bands beneath — the show's own structure */
  for (const s of store.index.sections) {
    const x0 = s.t0 / dur * w, x1 = s.t1 / dur * w;
    ctx.fillStyle = rgba(sectionColor(s.kind), 0.55);
    ctx.fillRect(x0, h - bandH, Math.max(1, x1 - x0), bandH);
    ctx.strokeStyle = cssVar("--bg");
    ctx.beginPath(); ctx.moveTo(crisp(x0), h - bandH); ctx.lineTo(crisp(x0), h); ctx.stroke();
    if (x1 - x0 > OV_LABEL_MIN) {
      ctx.fillStyle = cssVar("--bg");
      ctx.fillText(String(s.name || s.kind).toUpperCase(), x0 + 3, h - 2);
    }
  }

  ctx.strokeStyle = cssVar("--cyan");
  for (const a of store.index.anchors) {
    const x = crisp((a.t || 0) / dur * w);
    ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, waveH); ctx.stroke();
  }
}
const PCM_MAX = 32768;

/* ── 4.2.3 RULER ──────────────────────────────────────────────────── */
const RULER_SEC_Y = 9, RULER_BAR_Y = 20, RULER_SEC2_Y = 30;
const TICK_SUB = 4, TICK_BEAT = 7, TICK_BAR = 12;
const MIN_TICK_PX = 5, BAR_LABEL_PX = 34, SEC_LABELS = 9;
const LM_Y = 11, LM_H = 8, ANCHOR_W = 4, ANCHOR_H = 6;
const MS_PER_S = 1000;

function drawRuler() {
  const { ctx, w, h } = fitCanvas(els.ruler);
  geo.w = w;
  ctx.clearRect(0, 0, w, h);
  ctx.font = SMALL_FONT;
  const g = store.grid();
  const V = store.state.view;

  for (const s of store.index.sections) {
    const x0 = xOf(s.t0), x1 = xOf(s.t1);
    if (x1 < 0 || x0 > w) continue;
    ctx.fillStyle = rgba(sectionColor(s.kind), 0.16);
    ctx.fillRect(x0, 0, Math.max(1, x1 - x0), h);
    ctx.fillStyle = rgba(sectionColor(s.kind), 0.95);
    ctx.fillText(String(s.name || s.kind), x0 + 4, RULER_SEC_Y);
  }

  if (g) {
    const per = store.perBeat(V.snap);
    if (per && pxPerSec() * (g.beat / per) > MIN_TICK_PX) {
      ctx.strokeStyle = rgba(cssVar("--phosphor"), 0.22);
      const step = g.beat / per;
      const k0 = Math.ceil((geo.t0 - g.t0) / step);
      for (let t = g.t0 + k0 * step; t <= geo.t1; t += step) {
        const x = crisp(xOf(t));
        ctx.beginPath(); ctx.moveTo(x, h - TICK_SUB); ctx.lineTo(x, h); ctx.stroke();
      }
    }
    /* beats white, downbeats red — rekordbox's convention (7.5) */
    if (pxPerSec() * g.beat > MIN_TICK_PX) {
      let k = Math.ceil((geo.t0 - g.t0) / g.beat);
      for (let t = g.t0 + k * g.beat; t <= geo.t1; t += g.beat, k++) {
        const x = crisp(xOf(t));
        const down = ((k % g.bpb) + g.bpb) % g.bpb === 0;
        ctx.strokeStyle = down ? cssVar("--red") : cssVar("--phosphor-bright");
        ctx.beginPath();
        ctx.moveTo(x, h - (down ? TICK_BAR : TICK_BEAT));
        ctx.lineTo(x, h);
        ctx.stroke();
      }
    }
    const spb = pxPerSec() * g.bar;
    const everyN = spb > BAR_LABEL_PX ? 1 : Math.ceil(BAR_LABEL_PX / Math.max(1, spb));
    let b0 = Math.floor((geo.t0 - g.t0) / g.bar);
    b0 -= ((b0 % everyN) + everyN) % everyN;
    ctx.fillStyle = cssVar("--phosphor");
    for (let b = b0; store.tOf(b, 0) <= geo.t1; b += everyN) {
      const t = store.tOf(b, 0);
      if (t < geo.t0 - g.bar) continue;
      ctx.fillText(String(b), xOf(t) + 2, RULER_BAR_Y);
    }
  } else {
    ctx.fillStyle = cssVar("--phosphor-dim");
    ctx.fillText("no grid in the show header", 4, RULER_BAR_Y);
  }

  /* seconds on the same ruler: bars/beats AND seconds, always */
  ctx.fillStyle = cssVar("--phosphor-dim");
  const secStep = niceStep((geo.t1 - geo.t0) / SEC_LABELS);
  for (let t = Math.ceil(geo.t0 / secStep) * secStep; t <= geo.t1; t += secStep) {
    ctx.fillText(mmssShort(t), xOf(t) + 2, RULER_SEC2_Y);
  }

  /* landmarks with their ± as brackets, never hairlines (7.6) */
  for (const L of store.index.landmarks) {
    if (L.t < geo.t0 || L.t > geo.t1) continue;
    const prec = (L.precision_ms || 0) / MS_PER_S;
    const x = xOf(L.t), xa = xOf(L.t - prec), xb = xOf(L.t + prec);
    ctx.strokeStyle = cssVar("--cyan");
    ctx.globalAlpha = L.confidence === "high" ? 1 : (L.confidence === "med" ? 0.7 : 0.45);
    ctx.beginPath();
    ctx.moveTo(crisp(xa), LM_Y); ctx.lineTo(crisp(xa), LM_Y + LM_H);
    ctx.moveTo(crisp(xa), LM_Y + LM_H / 2); ctx.lineTo(crisp(xb), LM_Y + LM_H / 2);
    ctx.moveTo(crisp(xb), LM_Y); ctx.lineTo(crisp(xb), LM_Y + LM_H);
    ctx.stroke();
    ctx.globalAlpha = 1;
    ctx.fillStyle = cssVar("--cyan");
    ctx.fillRect(crisp(x) - 1, LM_Y, 2, LM_H);
  }

  /* hard-lock anchors get their own glyph (7.6) */
  ctx.fillStyle = cssVar("--phosphor-bright");
  for (const a of store.index.anchors) {
    if (a.t < geo.t0 || a.t > geo.t1) continue;
    const x = xOf(a.t);
    ctx.beginPath();
    ctx.moveTo(x, 0); ctx.lineTo(x + ANCHOR_W, ANCHOR_H); ctx.lineTo(x - ANCHOR_W, ANCHOR_H);
    ctx.closePath(); ctx.fill();
  }
}

function niceStep(x) {
  const pow = Math.pow(10, Math.floor(Math.log10(Math.max(1e-6, x))));
  const n = x / pow;
  return (n <= 1 ? 1 : n <= 2 ? 2 : n <= 5 ? 5 : 10) * pow;
}

/* ── 4.2.4 / 7.3 WAVEFORM ─────────────────────────────────────────── */
function drawWave() {
  const { ctx, w, h } = fitCanvas(els.wave);
  geo.w = w;
  ctx.clearRect(0, 0, w, h);
  const shown = store.state.view.stems;
  const rows = 1 + shown.length;
  const rowH = h / rows;

  drawPeakRow(ctx, w, 0, rowH, detailPeaks, "mix", detailBands);
  shown.forEach((s, k) => drawPeakRow(ctx, w, rowH * (k + 1), rowH, stemPeaks[s], s, null));

  ctx.globalCompositeOperation = "destination-over";
  for (const s of store.index.sections) {
    const x0 = xOf(s.t0), x1 = xOf(s.t1);
    if (x1 < 0 || x0 > w) continue;
    ctx.fillStyle = rgba(sectionColor(s.kind), 0.08);
    ctx.fillRect(x0, 0, Math.max(1, x1 - x0), h);
  }
  ctx.globalCompositeOperation = "source-over";
}

function drawPeakRow(ctx, w, y0, hRow, p, name, bands) {
  const mid = y0 + hRow / 2;
  ctx.font = SMALL_FONT;
  ctx.strokeStyle = rgba(cssVar("--phosphor-dim"), 0.8);
  ctx.beginPath(); ctx.moveTo(0, crisp(mid)); ctx.lineTo(w, crisp(mid)); ctx.stroke();

  if (!p || !p.n) {
    ctx.fillStyle = cssVar("--phosphor-dim");
    ctx.fillText(name === "mix" ? "no peak data for this window"
                                : (name + ": no cached stem peaks"), 4, mid - 4);
    return;
  }
  const amp = hRow / 2 - 1;
  const colW = Math.max(1, pxPerSec() * p.bin_s);
  const coloured = !!(bands && bands.n && name === "mix");

  /* With bands, the envelope is the FRAME and the colour carries the
     information; without them it is the picture.  Five additive lanes at
     full strength wash to white, which teaches nothing. */
  ctx.fillStyle = name !== "mix" ? rgba(stemColor(name), 0.7)
    : rgba(cssVar("--phosphor"), coloured ? 0.16 : 0.6);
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
      ctx.fillStyle = rgba(cols[best] || cssVar("--phosphor"),
                           BAND_ALPHA_MIN + share * BAND_ALPHA_SPAN);
      ctx.fillRect(x, mid - a, bw, Math.max(1, a * 2));
    }
  }

  if (name !== "mix") {
    const caveat = stemCaveat(name);
    ctx.fillStyle = stemColor(name);
    ctx.fillText(name.toUpperCase() + (caveat ? "  ! " + caveat : ""), 4, y0 + 9);
  }
}
const BYTE_MAX = 255;
const BAND_ALPHA_MIN = 0.45, BAND_ALPHA_SPAN = 0.5;

/* ── 4.2.5 ONSET RIBBONS ──────────────────────────────────────────── */
const RIB_LABEL_Y = 8, RIB_TOP = 9, LFO_LABEL_MIN = 26, HIT_PX = 5;
let ribbonRows = [];

function drawRibbons() {
  const { ctx, w, h } = fitCanvas(els.rib);
  geo.w = w;
  ctx.clearRect(0, 0, w, h);
  ctx.font = SMALL_FONT;
  const lanes = store.onsetLanes();
  ribbonRows = [];
  if (!lanes.length) {
    ctx.fillStyle = cssVar("--phosphor-dim");
    ctx.fillText("no annex — 7.1 gate 3: no annex, no timeline. The onset "
      + "ribbons are the reason this desk exists.", 5, h / 2);
    return;
  }
  const rowH = h / lanes.length;

  lanes.forEach((lane, k) => {
    const y0 = k * rowH, yb = y0 + rowH - 1;
    ribbonRows.push({ lane, y0, y1: y0 + rowH });
    ctx.strokeStyle = rgba(cssVar("--phosphor-dim"), 0.5);
    ctx.beginPath(); ctx.moveTo(0, crisp(yb)); ctx.lineTo(w, crisp(yb)); ctx.stroke();
    ctx.fillStyle = rgba(laneColor(lane), 0.9);
    ctx.fillText(lane, 3, y0 + RIB_LABEL_Y);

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
      const hTick = Math.max(2, (rowH - RIB_TOP) * lvl);
      ctx.globalAlpha = conf === 0 ? 1 : (conf === 1 ? 0.66 : 0.4);
      const c = off16 ? cssVar("--phosphor-bright") : col;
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
    ctx.fillStyle = cssVar("--phosphor-dim");
    ctx.fillText("no LFO segments published — the documented fallback is "
      + 'grid: {"onsets": "wub"}, never an invented rate', 34, y0 + RIB_LABEL_Y);
    return;
  }
  for (const s of segs) {
    if (s.t1 < geo.t0 || s.t0 > geo.t1) continue;
    const x0 = xOf(s.t0), x1 = xOf(s.t1);
    ctx.fillStyle = rgba(laneColor("wub_lfo"), 0.28);
    ctx.strokeStyle = laneColor("wub_lfo");
    ctx.fillRect(x0, y0 + RIB_TOP, Math.max(1, x1 - x0), rowH - RIB_TOP - 2);
    ctx.strokeRect(crisp(x0), y0 + RIB_TOP, Math.max(1, x1 - x0), rowH - RIB_TOP - 2);
    if (x1 - x0 > LFO_LABEL_MIN) {
      ctx.fillStyle = cssVar("--phosphor-bright");
      ctx.fillText(String(s.rate || ""), x0 + 3, y0 + rowH - 4);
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

/* ── the playhead: one line, its own overlay, per frame ───────────── */
export function drawPlayhead() {
  if (!els) return;
  const t = transport.songT();
  const { ctx, w, h } = fitCanvas(els.waveOv);
  ctx.clearRect(0, 0, w, h);
  const V = store.state.view;

  if (V.loop) {
    ctx.fillStyle = rgba(cssVar("--amber"), 0.1);
    ctx.fillRect(xOf(V.loop.t0), 0, Math.max(1, xOf(V.loop.t1) - xOf(V.loop.t0)), h);
    ctx.strokeStyle = cssVar("--amber");
    for (const q of [V.loop.t0, V.loop.t1]) {
      ctx.beginPath(); ctx.moveTo(crisp(xOf(q)), 0); ctx.lineTo(crisp(xOf(q)), h); ctx.stroke();
    }
  }
  ctx.strokeStyle = cssVar("--phosphor-bright");
  ctx.beginPath(); ctx.moveTo(crisp(xOf(t)), 0); ctx.lineTo(crisp(xOf(t)), h); ctx.stroke();

  const o = fitCanvas(els.ovOv);
  o.ctx.clearRect(0, 0, o.w, o.h);
  const dur = store.duration() || 1;
  const bx = geo.t0 / dur * o.w;
  const bw = Math.max(2, (geo.t1 - geo.t0) / dur * o.w);
  o.ctx.fillStyle = rgba(cssVar("--phosphor"), 0.14);
  o.ctx.fillRect(bx, 0, bw, o.h);
  o.ctx.strokeStyle = cssVar("--phosphor");
  o.ctx.strokeRect(crisp(bx), 0.5, bw, o.h - 1);
  o.ctx.strokeStyle = cssVar("--phosphor-bright");
  o.ctx.beginPath();
  o.ctx.moveTo(crisp(t / dur * o.w), 0);
  o.ctx.lineTo(crisp(t / dur * o.w), o.h);
  o.ctx.stroke();
}
