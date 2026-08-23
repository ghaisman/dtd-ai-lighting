/* ══════════════════════════════════════════════════════════════════════
   tracks.js — the track headers and the cue lanes: the editing surface.
   docs/design/LIGHTDESK.md 4.2.6, 4.2.7, 4.3.

   Vocabulary, pinned (4.3.1): a TRACK is one of tc.TRACKS, never a fixture.
   A CLIP does not exist — a show has CUES, and the clip metaphor implies
   trim/fade/ripple semantics the engine has no field for.  A GROUP is the
   visual affordance, stored in the sidecar.

   Every mutation leaves here as a typed R14 operation and comes back as a
   re-derived document.  Nothing in this file edits the show.

   Fast with thousands of cues: per-track sorted instants live in
   store.index, the visible slice is found by binary search, and only that
   slice is drawn.  The real Overthinker file is 725 source cues / 1386
   expanded events and the draw touches only what is on screen.
   ══════════════════════════════════════════════════════════════════════ */

import * as store from "./store.js";
import * as transport from "./transport.js";
import { geo, xOf, tOf, pxPerSec, sectionColor } from "./timeline.js";
import { $, el, clear, fitCanvas, crisp, cssVar, rgba, clamp, num, tip, untip,
         rafOnce, escapeHtml } from "./util.js";

let body = null, spacer = null, headers = null, cv = null, ov = null, stack = null;
let rows = [];               // [{track, y, h, wireY, wireH}]
let drag = null;             // an in-flight gesture
let marquee = null;

const MIN_BLOCK_PX = 3;
const RESIZE_GRAB_PX = 4;
const WIRE_ROW_H = 9;
const FOLD_H = 14;
const ROW_PAD = 1;

/* ── the layout ───────────────────────────────────────────────────── */
export function layout() {
  rows = [];
  let y = 0;
  for (const tr of store.trackOrder()) {
    const v = store.trackView(tr);
    const h = v.folded ? FOLD_H : v.height;
    const wireH = store.state.view.wireRows && !v.folded ? WIRE_ROW_H : 0;
    rows.push({ track: tr, y, h, wireH, total: h + wireH });
    y += h + wireH;
  }
  if (spacer) spacer.style.height = Math.max(y, MIN_BODY_H) + "px";
  /* the sticky lane surface is exactly one viewport tall — it draws the
     visible slice and offsets by scrollTop, never the whole document */
  if (stack && body) stack.style.height = body.clientHeight + "px";
  return y;
}
const MIN_BODY_H = 120;

export function rowAt(yPix) {
  for (const r of rows) if (yPix >= r.y && yPix < r.y + r.total) return r;
  return null;
}

/* ── init ─────────────────────────────────────────────────────────── */
export function init() {
  body = $("timeline-body");
  spacer = $("tl-spacer");
  headers = $("track-headers");
  stack = $("lane-stack");
  cv = $("lane-canvas");
  ov = $("lane-overlay");

  body.addEventListener("scroll", () => { scheduleDraw(); });
  body.addEventListener("wheel", (e) => {
    if (e.ctrlKey || e.shiftKey) {
      e.preventDefault();
      const r = cv.getBoundingClientRect();
      if (e.ctrlKey) store.zoomAt(tOf(e.clientX - r.left), e.deltaY > 0 ? 1.25 : 0.8);
      else store.scrollBy((geo.t1 - geo.t0) * 0.12 * Math.sign(e.deltaY));
    }
  }, { passive: false });

  ov.addEventListener("pointerdown", onDown);
  ov.addEventListener("pointermove", onHover);
  ov.addEventListener("pointerleave", untip);
  ov.addEventListener("dblclick", onDoubleClick);

  new ResizeObserver(() => { layout(); scheduleDraw(); }).observe(body);
  store.on("project", () => { layout(); renderHeaders(); scheduleDraw(); });
  store.on("view", () => { layout(); renderHeaders(); scheduleDraw(); });
  store.on("selection", scheduleDraw);
  store.on("laws", scheduleDraw);
  layout();
  renderHeaders();
}

export const scheduleDraw = rafOnce(() => draw());

/* ── track headers (4.2.6) ────────────────────────────────────────── */
export function renderHeaders() {
  if (!headers) return;
  clear(headers);
  const S = store.state.session;
  for (const r of rows) {
    const tr = r.track;
    const v = store.trackView(tr);
    const count = countInView(tr);
    const dis = disabledReason(tr);
    const node = el("div", {
      class: "track-head" + (store.state.view.focusTrack === tr ? " focused" : "")
        + (dis ? " disabled" : "") + (S.mute.has(tr) ? " muted" : ""),
      style: "top:" + r.y + "px;height:" + (r.total - ROW_PAD) + "px",
      onpointerdown: (e) => {
        if (e.target.closest("button")) return;
        store.state.view.focusTrack = tr;
        store.emit("view");
      },
    }, [
      el("div", { class: "row1" }, [
        el("button", { class: "fold", text: v.folded ? "▸" : "▾", title: "fold",
          onclick: () => { v.folded = !v.folded; store.emit("view"); } }),
        el("i", { class: "swatch", style: "background:" + cssVar(store.trackColorVar(tr)) }),
        el("span", { class: "name", text: tr }),
        el("span", { class: "count", text: count.inView + "/" + count.total }),
        el("button", { class: "mini" + (S.mute.has(tr) ? " on" : ""), text: "M",
          title: "mute — view state only, dies with the session (R13)",
          onclick: () => store.toggleMute(tr) }),
        el("button", { class: "mini solo" + (S.solo.has(tr) ? " on" : ""), text: "Y",
          title: "solo — the same question wire_gate.py --loo asks",
          onclick: () => store.toggleSolo(tr) }),
      ]),
      dis ? el("div", { class: "why", text: dis, title: dis }) : null,
      el("div", { class: "grip", onpointerdown: (e) => startHeaderResize(e, tr) }),
    ]);
    headers.appendChild(node);
  }
}

function startHeaderResize(e, tr) {
  e.stopPropagation();
  e.preventDefault();
  const v = store.trackView(tr);
  const y0 = e.clientY, h0 = v.height;
  const mv = (ev) => { v.height = clamp(h0 + (ev.clientY - y0), MIN_ROW_H, MAX_ROW_H); store.emit("view"); };
  const up = () => { window.removeEventListener("pointermove", mv); window.removeEventListener("pointerup", up); };
  window.addEventListener("pointermove", mv);
  window.addEventListener("pointerup", up);
}
const MIN_ROW_H = 14, MAX_ROW_H = 224;

function countInView(tr) {
  const ix = store.index.byTrack[tr];
  if (!ix) return { inView: 0, total: 0 };
  /* the VIEW window, not the canvas geometry: the headers are laid out
     before the first canvas draw sets it */
  const V = store.state.view;
  return { inView: store.cuesInRange(tr, V.t0, V.t1).length, total: ix.rows.length };
}

/** 4.2.6: `ceremony` is drawn but permanently disabled under `exclusive`. */
function disabledReason(tr) {
  const P = store.state.profile || {};
  const h = store.state.project && store.state.project.header;
  const map = P.track_disabled || {};
  if (map[tr]) return map[tr];
  if (tr === "ceremony" && h && h.authority === "exclusive") {
    return "L1 forbids ceremony.drop under exclusive authority";
  }
  return "";
}

/* ── what a cue occupies in time (4.3.3) ──────────────────────────── */
export function cueSpan(c) {
  if (c.dur_s > 0) return c.dur_s;
  if (c.dur > 0) return c.dur;
  const p = c.params || {};
  const g = store.grid();
  if (p.dur !== undefined) return Number(p.dur) || 0;
  if (p.dur_ms !== undefined) return Number(p.dur_ms) / MS_PER_S;
  if (p.ms !== undefined && c.action !== "gesture") return Number(p.ms) / MS_PER_S;
  if (g) {
    if (c.action === "pattern") {
      const lb = p.len_bars === undefined ? 1 : Number(p.len_bars);
      const rep = p.repeat === undefined ? 1 : Number(p.repeat);
      return lb * rep * g.bar;
    }
    if (p.bars !== undefined) return Number(p.bars) * g.bar;
    if (p.beats !== undefined) return Number(p.beats) * g.beat;
  }
  const P = store.state.profile || {};
  if (p.frames !== undefined && P.frame_s) return Number(p.frames) * P.frame_s;
  if (p.ms !== undefined) return Number(p.ms) / MS_PER_S;
  return 0;
}
const MS_PER_S = 1000;

/** Which param a resize gesture writes, or "" when the grammar has none. */
export function resizeField(c) {
  const p = c.params || {};
  if (c.track === "room" && c.action === "hold") return "dur";
  if (p.dur_ms !== undefined) return "dur_ms";
  if (p.frames !== undefined) return "frames";
  if (p.beats !== undefined) return "beats";
  if (p.bars !== undefined) return "bars";
  if (p.ms !== undefined) return "ms";
  if (c.action === "pattern") return "len_bars";
  return "";
}

/* ── the layer focus (4.4: Alt+1/2/3) ─────────────────────────────── */
function layerOf(c) {
  if (c.action === "state") return "statement";
  if (c.action === "pattern" || c.action === "step") return "tick";
  if (c.action === "gesture") return "gesture";
  return "other";
}
function focusAlpha(c) {
  const f = store.state.view.layerFocus;
  if (f === "all") return 1;
  return layerOf(c) === f ? 1 : DIM_ALPHA;
}
const DIM_ALPHA = 0.28;

/* ── draw ─────────────────────────────────────────────────────────── */
export function draw() {
  if (!cv) return;
  const { ctx, w, h } = fitCanvas(cv);
  geo.w = w;
  const scroll = body.scrollTop;
  ctx.clearRect(0, 0, w, h);
  ctx.font = BLOCK_FONT;

  /* section bands behind the rows, so the metering bucket is always read */
  for (const s of store.index.sections) {
    const x0 = xOf(s.t0), x1 = xOf(s.t1);
    if (x1 < 0 || x0 > w) continue;
    ctx.fillStyle = rgba(sectionColor(s.kind), 0.07);
    ctx.fillRect(x0, 0, Math.max(1, x1 - x0), h);
    ctx.strokeStyle = rgba(sectionColor(s.kind), 0.4);
    ctx.beginPath(); ctx.moveTo(crisp(x0), 0); ctx.lineTo(crisp(x0), h); ctx.stroke();
  }

  /* bar lines, faint, for reading the cue against the grid */
  const g = store.grid();
  if (g && pxPerSec() * g.bar > MIN_BAR_PX) {
    ctx.strokeStyle = rgba(cssVar("--phosphor"), 0.1);
    let b = Math.floor((geo.t0 - g.t0) / g.bar);
    for (let t = store.tOf(b, 0); t <= geo.t1; b++, t = store.tOf(b, 0)) {
      const x = crisp(xOf(t));
      ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, h); ctx.stroke();
    }
  }

  for (const r of rows) {
    const y = r.y - scroll;
    if (y + r.total < 0 || y > h) continue;
    drawRow(ctx, r, y, w);
  }
  drawOverlay();
}
const BLOCK_FONT = "9px JetBrains Mono, monospace";
const MIN_BAR_PX = 8;

function drawRow(ctx, r, y, w) {
  const tr = r.track;
  const shown = store.visible(tr);
  const col = cssVar(store.trackColorVar(tr));

  ctx.strokeStyle = rgba(cssVar("--phosphor-dim"), 0.55);
  ctx.beginPath();
  ctx.moveTo(0, crisp(y + r.total)); ctx.lineTo(w, crisp(y + r.total)); ctx.stroke();

  if (!shown) {
    ctx.fillStyle = rgba(cssVar("--phosphor-dim"), 0.14);
    ctx.fillRect(0, y, w, r.h);
    return;
  }

  /* the WIRE row (4.2.7) — honest about what has not been rendered (R17) */
  if (r.wireH) {
    const wy = y + r.h;
    ctx.fillStyle = rgba(cssVar("--phosphor-dim"), 0.2);
    ctx.fillRect(0, wy, w, r.wireH);
    ctx.fillStyle = cssVar("--phosphor-dim");
    ctx.fillText("WIRE — stale: the render is M2, nothing here has been rendered", 4, wy + r.wireH - 1);
  }

  const cues = store.cuesInRange(tr, geo.t0 - MAX_SPAN_LOOKBACK, geo.t1);
  const top = y + 1, hBlock = Math.max(4, r.h - 3);
  for (const c of cues) {
    const span = cueSpan(c);
    const x = xOf(c.t_s);
    const wpx = Math.max(MIN_BLOCK_PX, span > 0 ? xOf(c.t_s + span) - x : MIN_BLOCK_PX);
    if (x > geo.w || x + wpx < 0) continue;
    const sel = store.state.selection.has(c.i);
    ctx.globalAlpha = focusAlpha(c);
    ctx.fillStyle = rgba(col, span > 0 ? 0.34 : 0.85);
    ctx.fillRect(x, top, wpx, hBlock);
    ctx.strokeStyle = sel ? cssVar("--phosphor-bright") : rgba(col, 0.9);
    ctx.lineWidth = sel ? 2 : 1;
    ctx.strokeRect(crisp(x), crisp(top), Math.max(1, wpx), hBlock);
    ctx.lineWidth = 1;

    if (c.impact) {  /* an impact instant: the thing state cues defer to */
      ctx.fillStyle = cssVar("--red");
      ctx.fillRect(x - 1, top, 2, hBlock);
    }
    if (c.off_grid) {  /* authored to t_s and never snapped afterwards */
      ctx.fillStyle = cssVar("--phosphor-bright");
      ctx.fillRect(x, top, 2, 2);
    }
    if (c.delay_s) {   /* impact ordering's 25 ms hairline — shown, never "fixed" */
      ctx.strokeStyle = cssVar("--amber");
      const dx = crisp(xOf(c.t_s + c.delay_s));
      ctx.beginPath(); ctx.moveTo(dx, top); ctx.lineTo(dx, top + hBlock); ctx.stroke();
    }
    if (wpx > LABEL_MIN_PX && r.h > LABEL_MIN_H) {
      ctx.fillStyle = cssVar("--phosphor-bright");
      ctx.save();
      ctx.beginPath(); ctx.rect(x, top, wpx, hBlock); ctx.clip();
      ctx.fillText(c.action + (c.label ? "  " + c.label : ""), x + 3, top + LABEL_BASE);
      ctx.restore();
    }
    ctx.globalAlpha = 1;
  }
}
const MAX_SPAN_LOOKBACK = 120;   /* seconds: the longest authored span we redraw from */
const LABEL_MIN_PX = 26, LABEL_MIN_H = 15, LABEL_BASE = 10;

/* ── the overlay: playhead, drag ghost, marquee ───────────────────── */
export function drawOverlay() {
  if (!ov) return;
  const { ctx, w, h } = fitCanvas(ov);
  ctx.clearRect(0, 0, w, h);
  const V = store.state.view;

  if (V.loop) {
    ctx.fillStyle = rgba(cssVar("--amber"), 0.07);
    ctx.fillRect(xOf(V.loop.t0), 0, Math.max(1, xOf(V.loop.t1) - xOf(V.loop.t0)), h);
  }

  if (drag && drag.kind === "move" && drag.preview !== null) {
    const dx = xOf(drag.preview) - xOf(drag.t0);
    ctx.strokeStyle = cssVar("--phosphor-bright");
    ctx.setLineDash(DASH);
    for (const c of drag.cues) {
      const r = rows.find((q) => q.track === c.track);
      if (!r) continue;
      const y = r.y - body.scrollTop + 1;
      const span = cueSpan(c);
      const x = xOf(c.t_s) + dx;
      const wpx = Math.max(MIN_BLOCK_PX, span > 0 ? span * pxPerSec() : MIN_BLOCK_PX);
      ctx.strokeRect(crisp(x), crisp(y), wpx, Math.max(4, r.h - 3));
    }
    ctx.setLineDash([]);
    const b = store.barOf(drag.preview);
    ctx.fillStyle = cssVar("--phosphor-bright");
    ctx.fillText("→ " + num(drag.preview, 3) + " s  bar " + b.bar + "." + num(b.beat16, 2),
                 xOf(drag.preview) + 4, GHOST_LABEL_Y);
  }

  if (drag && drag.kind === "resize" && drag.preview !== null) {
    ctx.strokeStyle = cssVar("--amber");
    const c = drag.cues[0];
    const r = rows.find((q) => q.track === c.track);
    if (r) {
      const y = r.y - body.scrollTop + 1;
      ctx.strokeRect(crisp(xOf(c.t_s)), crisp(y),
                     Math.max(1, xOf(drag.preview) - xOf(c.t_s)), Math.max(4, r.h - 3));
    }
  }

  if (marquee) {
    ctx.strokeStyle = cssVar("--phosphor");
    ctx.fillStyle = rgba(cssVar("--phosphor"), 0.08);
    const x = Math.min(marquee.x0, marquee.x1), y = Math.min(marquee.y0, marquee.y1);
    const mw = Math.abs(marquee.x1 - marquee.x0), mh = Math.abs(marquee.y1 - marquee.y0);
    ctx.fillRect(x, y, mw, mh);
    ctx.strokeRect(crisp(x), crisp(y), mw, mh);
  }

  const x = crisp(xOf(transport.songT()));
  ctx.strokeStyle = cssVar("--phosphor-bright");
  ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, h); ctx.stroke();
}
const DASH = [3, 3], GHOST_LABEL_Y = 10;

/* ── hit testing ──────────────────────────────────────────────────── */
export function cueAt(px, py) {
  const r = rowAt(py + body.scrollTop);
  if (!r || !store.visible(r.track)) return null;
  const t = tOf(px);
  const cues = store.cuesInRange(r.track, geo.t0 - MAX_SPAN_LOOKBACK, geo.t1);
  let best = null, bestD = Infinity;
  for (const c of cues) {
    const x0 = xOf(c.t_s);
    const span = cueSpan(c);
    const x1 = x0 + Math.max(MIN_BLOCK_PX, span > 0 ? span * pxPerSec() : MIN_BLOCK_PX);
    if (px >= x0 - HIT_SLOP && px <= x1 + HIT_SLOP) {
      const d = Math.abs(px - x0);
      if (d < bestD) { bestD = d; best = { cue: c, row: r, x0, x1 }; }
    }
  }
  return best;
}
const HIT_SLOP = 3;

/* ── gestures (4.3.2, 4.3.3) ──────────────────────────────────────── */
function onDown(e) {
  const r = ov.getBoundingClientRect();
  const px = e.clientX - r.left, py = e.clientY - r.top;
  const hit = cueAt(px, py);
  ov.setPointerCapture(e.pointerId);

  if (!hit) {
    /* rubber-band over the timeline, filtered to the visible tracks */
    marquee = { x0: px, y0: py, x1: px, y1: py, add: e.shiftKey || e.ctrlKey };
    const mv = (ev) => {
      marquee.x1 = ev.clientX - r.left; marquee.y1 = ev.clientY - r.top;
      drawOverlay();
    };
    const up = () => {
      window.removeEventListener("pointermove", mv);
      window.removeEventListener("pointerup", up);
      commitMarquee();
    };
    window.addEventListener("pointermove", mv);
    window.addEventListener("pointerup", up);
    return;
  }

  const mode = e.shiftKey ? "add" : (e.ctrlKey ? "toggle" : null);
  if (mode || !store.state.selection.has(hit.cue.i)) {
    store.select([hit.cue.i], mode || "set");
  }
  store.state.view.focusTrack = hit.cue.track;

  const rz = resizeField(hit.cue);
  const wantResize = rz && Math.abs(px - hit.x1) <= RESIZE_GRAB_PX && cueSpan(hit.cue) > 0;
  drag = {
    kind: wantResize ? "resize" : "move",
    t0: hit.cue.t_s,
    px0: px,
    cues: wantResize ? [hit.cue] : store.selectedCues(),
    preview: hit.cue.t_s,
    moved: false,
    field: rz,
  };
  const mv = (ev) => onDragMove(ev, r);
  const up = (ev) => {
    window.removeEventListener("pointermove", mv);
    window.removeEventListener("pointerup", up);
    onDragEnd(ev, r);
  };
  window.addEventListener("pointermove", mv);
  window.addEventListener("pointerup", up);
}

function onDragMove(ev, r) {
  if (!drag) return;
  const px = ev.clientX - r.left;
  if (Math.abs(px - drag.px0) > DRAG_SLOP) drag.moved = true;
  if (!drag.moved) return;
  if (drag.kind === "move") {
    const raw = drag.t0 + (px - drag.px0) / pxPerSec();
    const at = store.snapInstant(raw);
    drag.at = at;
    drag.preview = at.t_s !== undefined ? at.t_s : store.tOf(at.bar, at.beat16);
  } else {
    drag.preview = Math.max(drag.t0, tOf(px));
  }
  drawOverlay();
}
const DRAG_SLOP = 2;

async function onDragEnd(ev, r) {
  const d = drag;
  drag = null;
  drawOverlay();
  if (!d || !d.moved) return;

  if (d.kind === "resize") {
    const c = d.cues[0];
    const newSpan = Math.max(0, d.preview - c.t_s);
    const value = spanToField(c, d.field, newSpan);
    if (value === null) return;
    /* `dur` is a CUE-level field; everything else is a param (4.3.3) */
    const op = d.field === "dur"
      ? { op: "cue.set_dur", args: { i: c.i, dur: value } }
      : { op: "cue.set_param", args: { i: c.i, key: d.field, value } };
    const res = await store.applyEdit(op,
      "resize " + c.track + "." + c.action + " " + d.field + " = " + value);
    if (!res.ok) store.emit("status", { msg: "REFUSED: " + res.why, kind: "bad" });
    return;
  }

  const delta = d.preview - d.t0;
  if (Math.abs(delta) < MIN_DELTA_S) return;
  if (d.cues.length === 1) {
    const c = d.cues[0];
    const res = await store.applyEdit(
      { op: "cue.move", args: { i: c.i, to: d.at } },
      "drag " + c.track + "." + c.action + " to " + num(d.preview, 3) + " s");
    if (!res.ok) store.emit("status", { msg: "REFUSED: " + res.why, kind: "bad" });
  } else {
    await shiftSelection(delta, "drag " + d.cues.length + " cues");
  }
}
const MIN_DELTA_S = 1e-4;

function spanToField(c, field, span) {
  const g = store.grid();
  const P = store.state.profile || {};
  if (field === "dur") return round4(span);
  if (field === "dur_ms" || field === "ms") return round1(span * MS_PER_S);
  if (field === "frames" && P.frame_s) return Math.max(1, Math.round(span / P.frame_s));
  if (field === "beats" && g) return round4(span / g.beat);
  if (field === "bars" && g) return round4(span / g.bar);
  if (field === "len_bars" && g) return Math.max(1, Math.round(span / g.bar));
  return null;
}
const round4 = (v) => Math.round(v * 1e4) / 1e4;
const round1 = (v) => Math.round(v * 10) / 10;

function commitMarquee() {
  const m = marquee;
  marquee = null;
  if (!m) { drawOverlay(); return; }
  const x0 = Math.min(m.x0, m.x1), x1 = Math.max(m.x0, m.x1);
  const y0 = Math.min(m.y0, m.y1) + body.scrollTop, y1 = Math.max(m.y0, m.y1) + body.scrollTop;
  if (x1 - x0 < DRAG_SLOP && y1 - y0 < DRAG_SLOP) {
    store.clearSelection();
    transport.seek(tOf(x0));
    drawOverlay();
    return;
  }
  const t0 = tOf(x0), t1 = tOf(x1);
  const picked = [];
  for (const r of rows) {
    if (r.y + r.total < y0 || r.y > y1) continue;
    if (!store.visible(r.track)) continue;
    for (const c of store.cuesInRange(r.track, t0, t1)) picked.push(c.i);
  }
  store.select(picked, m.add ? "add" : "set");
  drawOverlay();
}

function onHover(e) {
  if (drag || marquee) return;
  const r = ov.getBoundingClientRect();
  const hit = cueAt(e.clientX - r.left, e.clientY - r.top);
  if (!hit) { untip(); ov.style.cursor = "crosshair"; return; }
  const c = hit.cue;
  const rz = resizeField(c);
  ov.style.cursor = (rz && Math.abs((e.clientX - r.left) - hit.x1) <= RESIZE_GRAB_PX)
    ? "ew-resize" : "crosshair";
  const b = store.barOf(c.t_s);
  const lines = [
    "<b>" + escapeHtml(c.track + "." + c.action) + "</b> &nbsp;#" + c.i,
    escapeHtml(c.label || ""),
    '<span class="dim">t_s</span> ' + c.t_s + "  <span class=\"dim\">bar</span> "
      + b.bar + "." + num(b.beat16, 2) + (c.off_grid ? "  <b>OFF-GRID</b>" : ""),
  ];
  if (c.section) lines.push('<span class="dim">section</span> ' + escapeHtml(c.section));
  if (c.delay_s) lines.push('<span class="dim">delay_s</span> ' + c.delay_s
    + " <span class=\"dim\">(impact ordering — shown, never 'fixed')</span>");
  const ps = Object.keys(c.params || {});
  if (ps.length) {
    lines.push('<span class="dim">' + ps.map((k) =>
      escapeHtml(k + "=" + JSON.stringify(c.params[k])).slice(0, PARAM_CLIP)).join("  ") + "</span>");
  }
  tip(lines.join("<br>"), e);
}
const PARAM_CLIP = 60;

function onDoubleClick(e) {
  const r = ov.getBoundingClientRect();
  const hit = cueAt(e.clientX - r.left, e.clientY - r.top);
  if (hit) { store.select([hit.cue.i], "set"); store.emit("inspect", hit.cue.i); }
}

/* ── the edit verbs the keyboard map calls (4.3.4, 4.3.5) ─────────── */
export async function shiftSelection(delta, label) {
  const cues = store.selectedCues();
  if (!cues.length) return;
  const g = store.grid();
  /* 4.3.5's TYPED shift — the safe replacement for ripple edit. A cue
     authored on the grid needs the grid to be shifted off it, and the
     engine writes t_s when it lands off: never a silent re-snap. */
  const res = await store.applyEdit({
    op: "selection.shift",
    args: {
      i: cues.map((c) => c.i),
      dt_s: Math.round(delta * 1e6) / 1e6,
      grid: g ? { bpm: g.bpm, downbeat0_s: g.t0, bpb: g.bpb } : null,
    },
  }, label || ("shift " + cues.length + " cues " + Math.round(delta * MS_PER_S) + " ms"));
  if (!res.ok) store.emit("status", { msg: "REFUSED: " + res.why, kind: "bad" });
}

export async function nudgeFrames(n) {
  const P = store.state.profile || {};
  if (!P.frame_s) { store.emit("status", { msg: "no fixture profile — nudge unavailable", kind: "warn" }); return; }
  await shiftSelection(n * P.frame_s, "nudge " + n + " DMX frame(s)");
}

export async function nudgeSubdiv(n) {
  const g = store.grid();
  if (!g) return;
  const per = { "1/32": 8, "1/24": 6, "1/16": 4, "1/12": 3, "1/8": 2, "beat": 1 }[store.state.view.snap] || 4;
  await shiftSelection(n * g.beat / per, "nudge " + n + " x " + store.state.view.snap);
}

export async function deleteSelection() {
  const cues = store.selectedCues();
  if (!cues.length) return;
  /* descending, so each index is still valid as the ops are applied in
     order to the one deep copy the server verifies */
  const ops = cues.map((c) => c.i).sort((a, b) => b - a)
    .map((i) => ({ op: "cue.remove", args: { i } }));
  const res = await store.applyEdit(ops, "delete " + cues.length + " cue(s)");
  if (res.ok) store.clearSelection();
  else store.emit("status", { msg: "REFUSED: " + res.why, kind: "bad" });
}

export function copySelection(cut) {
  const cues = store.selectedCues();
  if (!cues.length) return;
  const t0 = cues[0].t_s;
  store.state.clipboard = cues.map((c) => ({
    dt: c.t_s - t0, track: c.track, action: c.action,
    params: JSON.parse(JSON.stringify(c.params || {})), label: c.label,
  }));
  store.emit("status", { msg: (cut ? "cut " : "copied ") + cues.length + " cue(s)" });
  if (cut) deleteSelection();
}

export async function pasteAtPlayhead() {
  const clip = store.state.clipboard;
  if (!clip || !clip.length) return;
  const base = transport.songT();
  /* paste at the playhead PRESERVING relative timing (4.3.5) */
  const ops = clip.map((c) => ({
    op: "cue.add",
    args: { cue: { at: store.snapInstant(base + c.dt), track: c.track,
                   action: c.action, params: c.params, label: c.label } },
  }));
  const res = await store.applyEdit(ops,
    "paste " + ops.length + " cue(s) at " + num(base, 3) + " s");
  if (!res.ok) store.emit("status", { msg: "REFUSED: " + res.why, kind: "bad" });
}

export async function duplicateSelection() {
  const g = store.grid();
  const cues = store.selectedCues();
  if (!cues.length || !g) return;
  const ops = cues.map((c) => ({
    op: "cue.add",
    args: { cue: { at: store.snapInstant(c.t_s + g.bar), track: c.track,
                   action: c.action,
                   params: JSON.parse(JSON.stringify(c.params || {})),
                   label: c.label } },
  }));
  const res = await store.applyEdit(ops, "duplicate " + ops.length + " cue(s) at +1 bar");
  if (!res.ok) store.emit("status", { msg: "REFUSED: " + res.why, kind: "bad" });
}

export async function snapSelectionToPlayhead() {
  const cues = store.selectedCues();
  if (cues.length !== 1) {
    if (cues.length) await shiftSelection(transport.songT() - cues[0].t_s, "snap selection to playhead");
    return;
  }
  const at = store.snapInstant(transport.songT());
  const res = await store.applyEdit({ op: "cue.move", args: { i: cues[0].i, to: at } },
    "snap to playhead");
  if (!res.ok) store.emit("status", { msg: "REFUSED: " + res.why, kind: "bad" });
}

/* ── navigation ───────────────────────────────────────────────────── */
export function gotoCue(dir) {
  const tr = store.state.view.focusTrack;
  const ix = store.index.byTrack[tr];
  if (!ix || !ix.rows.length) return;
  const t = transport.songT();
  let pick = null;
  if (dir > 0) { for (const c of ix.rows) if (c.t_s > t + EPS) { pick = c; break; } }
  else { for (let k = ix.rows.length - 1; k >= 0; k--) if (ix.rows[k].t_s < t - EPS) { pick = ix.rows[k]; break; } }
  if (!pick) return;
  transport.seek(pick.t_s);
  store.ensureVisible(pick.t_s);
  store.select([pick.i], "set");
  scrollRowIntoView(tr);
}
const EPS = 1e-4;

export function scrollRowIntoView(track) {
  const r = rows.find((q) => q.track === track);
  if (!r || !body) return;
  if (r.y < body.scrollTop) body.scrollTop = r.y;
  else if (r.y + r.total > body.scrollTop + body.clientHeight) {
    body.scrollTop = r.y + r.total - body.clientHeight;
  }
}

export function selectAllInFocusedTrack() {
  const ix = store.index.byTrack[store.state.view.focusTrack];
  if (!ix) return;
  store.select(ix.rows.map((c) => c.i), "set");
}

/** Select the cues a failing law row names (4.5.2). */
export function selectInstants(instants) {
  if (!instants || !instants.length) return false;
  const picked = [];
  for (const t of instants) {
    for (const tr of store.trackOrder()) {
      for (const c of store.cuesInRange(tr, t - INSTANT_TOL, t + INSTANT_TOL)) picked.push(c.i);
    }
  }
  if (!picked.length) return false;
  store.select(picked, "set");
  store.ensureVisible(instants[0]);
  transport.seek(instants[0]);
  return true;
}
const INSTANT_TOL = 0.002;
