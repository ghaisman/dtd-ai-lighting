/* ══════════════════════════════════════════════════════════════════════
   tracks.js — the track headers and the cue lanes: the editing surface.
   docs/design/UX2.md §4.5, §7.4; LIGHTDESK.md 4.2.6, 4.2.7, 4.3.

   Vocabulary, pinned (4.3.1): a TRACK is one of tc.TRACKS, never a fixture.
   A CLIP does not exist — a show has CUES, and the clip metaphor implies
   trim/fade/ripple semantics the engine has no field for.  A GROUP is the
   visual affordance, stored in the sidecar.

   WHAT UX2 CHANGED HERE.

   * THE ROWS FILL THE BAND.  M1 gave every track a fixed 40 px row and
     left whatever was underneath as black (D3, D9).  The rows now share
     the band: a stored height is a WEIGHT, the slack is distributed over
     the unfolded rows, and a cue block is 30-80 px tall instead of 37 —
     which is what makes a cue legible without a label inside it.
   * A CUE IS A CLIP, NOT A SMEAR.  M1 printed `action + label` inside
     every block at every zoom, so at song fit the lanes read `patte
     pattern bed: movers step Step MOTION (` (D7).  A label is drawn only
     when the block is wider than the text plus its padding — measured,
     cached, and re-measured when the font changes.  Everywhere else the
     name is in the tooltip, the status line and the context panel.
   * SELECTION IS A SHAPE (§7.4.2).  A 1.5 px --ink outline, and the row
     the selection is on lifts to --s2.  No glow, no fill change, no
     colour change: the cue keeps its track colour, because the track
     colour is what identifies it.
   * COLOUR IS A SIGNAL (§7.1).  Lasers cyan, movers amber — the two
     accents the colour law names — and every other track in the neutral
     ink at two weights, derived from `store.trackColorVar` so the law is
     still the source and this file is not a second truth.
   * THE SECTION WASH IS GONE.  M1 painted a translucent red/green tint
     over the whole lane area, so the cue blocks competed with a colour
     that was not about them (D5).  A section is now one 1 px boundary
     line, and its name appears at the top of the band on hover.
   * SNAP HAS FEEDBACK.  A drag shows the instant it will land on, in the
     lane band, with the target and the strength written next to it — the
     answer to "why did it go there" that M1 never gave.
   * ONE OVERLAY.  The drag ghost, the resize ghost, the marquee and the
     snap line are painted into timeline.js's single stage overlay, so the
     playhead through them is one continuous line and there is no second
     live canvas inside the scroller.

   Every mutation leaves here as a typed R14 operation and comes back as a
   re-derived document.  Nothing in this file edits the show.

   Fast with thousands of cues: per-track sorted instants live in
   store.index, the visible slice is found by binary search, and only that
   slice is drawn.  The real Overthinker file is 725 source cues / 1386
   expanded events and the draw touches only what is on screen.
   ══════════════════════════════════════════════════════════════════════ */

import * as store from "./store.js";
import * as transport from "./transport.js";
import * as timeline from "./timeline.js";
import { geo, xOf, tOf, pxPerSec, sectionColor } from "./timeline.js";
import { $, el, clear, fitCanvas, crisp, cssVar, rgba, clamp, num, tip, untip,
         rafOnce, escapeHtml } from "./util.js";

let body = null, spacer = null, headers = null, cv = null, stack = null;
let rows = [];               // [{track, y, h, wireY, wireH}]
let drag = null;             // an in-flight gesture
let marquee = null;

const MIN_BLOCK_PX = 4;
const RESIZE_GRAB_PX = 5;
const WIRE_ROW_H = 12;
const FOLD_H = 18;
const ROW_PAD = 3;

/* ── the layout ───────────────────────────────────────────────────── */
/** How much of the band a track has earned.  M1 gave `look` (10 cues) the
 *  same 40 px row as `lasers` (493), then left the rest of the column
 *  black (D3, D9).  The rows fill the band, and the share is the cue
 *  count under a compressing exponent — a track with fifty times the work
 *  gets four times the room, not fifty and not one. */
function densityWeight(tr) {
  const ix = store.index.byTrack[tr];
  const n = (ix && ix.rows.length) || 0;
  return Math.pow(Math.max(1, n), DENSITY_EXP);
}
const DENSITY_EXP = 0.35;

export function layout() {
  rows = [];
  const order = store.trackOrder();
  const vp = body ? body.clientHeight : 0;
  const wire = store.state.view.wireRows;

  /* what is spoken for before anything is shared out */
  let fixed = 0, weight = 0;
  const auto = [];
  for (const tr of order) {
    const v = store.trackView(tr);
    if (v.folded) { fixed += FOLD_H; continue; }
    if (wire) fixed += WIRE_ROW_H;
    if (v.userH) { fixed += v.height; continue; }
    fixed += MIN_ROW_H;
    weight += densityWeight(tr);
    auto.push(tr);
  }
  const slack = Math.max(0, vp - fixed);
  const share = {};
  for (const tr of auto) {
    share[tr] = weight > 0 ? Math.round(slack * densityWeight(tr) / weight) : 0;
  }

  let y = 0;
  for (const tr of order) {
    const v = store.trackView(tr);
    let h;
    if (v.folded) h = FOLD_H;
    else if (v.userH) h = v.height;
    else h = Math.max(MIN_ROW_H, MIN_ROW_H + (share[tr] || 0));
    const wireH = wire && !v.folded ? WIRE_ROW_H : 0;
    rows.push({ track: tr, y, h, wireH, total: h + wireH });
    y += h + wireH;
  }
  if (spacer) spacer.style.height = Math.max(y, MIN_BODY_H) + "px";
  /* the sticky lane surface is exactly one viewport tall — it draws the
     visible slice and offsets by scrollTop, never the whole document */
  if (stack && body) stack.style.height = body.clientHeight + "px";
  return y;
}
const MIN_BODY_H = 80;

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
  if (!body || !cv) return;

  body.addEventListener("scroll", () => { scheduleDraw(); overlayNow(); });
  body.addEventListener("wheel", (e) => {
    if (e.ctrlKey || e.shiftKey) {
      e.preventDefault();
      const r = cv.getBoundingClientRect();
      if (e.ctrlKey) store.zoomAt(tOf(e.clientX - r.left), e.deltaY > 0 ? ZOOM_OUT : ZOOM_IN);
      else store.scrollBy((geo.t1 - geo.t0) * SCROLL_FRAC * Math.sign(e.deltaY));
    }
  }, { passive: false });

  /* the lane canvas is the hit target now: UX2 retires `lane-overlay`, so
     nothing transparent sits between the pointer and the cues */
  cv.addEventListener("pointerdown", onDown);
  cv.addEventListener("pointermove", onHover);
  cv.addEventListener("pointerleave", untip);
  cv.addEventListener("dblclick", onDoubleClick);

  timeline.registerLanePainter(paintLanes);

  new ResizeObserver(() => { layout(); scheduleDraw(); }).observe(body);
  store.on("project", () => { layout(); renderHeaders(true); scheduleDraw(); });
  store.on("view", () => { layout(); renderHeaders(); scheduleDraw(); });
  store.on("selection", () => { scheduleDraw(); overlayNow(); });
  store.on("laws", scheduleDraw);
  layout();
  renderHeaders(true);
}
const ZOOM_IN = 0.8, ZOOM_OUT = 1.25, SCROLL_FRAC = 0.12;

export const scheduleDraw = rafOnce(() => draw());

/* ══════════════════════════════════════════════════════════════════════
   COLOUR (§7.1) — two accents with a meaning, and neutral ink for the
   rest.  Derived from the colour law, never restated.
   ══════════════════════════════════════════════════════════════════════ */
const INK_FOR = {
  "--cyan": "--a-laser",           // lasers
  "--amber": "--a-mover",          // movers
  "--phosphor-dim": "--ink-3",     // the bed: ceiling, triangle
  "--phosphor": "--ink-2",         // everything else
};
export function trackInkVar(tr) {
  return INK_FOR[store.trackColorVar(tr)] || "--ink-2";
}
function trackInk(tr) { return cssVar(trackInkVar(tr)); }

/* ── track headers (4.2.6, §5.2) ──────────────────────────────────── */
/** WHAT THE HEADER COLUMN ACTUALLY DEPENDS ON.  `view` fires on every
 *  scroll of the zoom window, and while the transport is running that is
 *  sixty times a second (`ensureVisible`).  M1 rebuilt all nine header
 *  subtrees on each one: a DOM churn nothing needed, and — worse — a
 *  button that is replaced between the press and the release, so during
 *  playback the mute, the solo and the fold could not be clicked at all.
 *  The column is rebuilt when one of its OWN inputs changes. */
function headerSignature() {
  const S = store.state.session;
  const V = store.state.view;
  const parts = [V.focusTrack, V.layerFocus, V.wireRows ? 1 : 0];
  for (const r of rows) {
    const v = store.trackView(r.track);
    const ix = store.index.byTrack[r.track];
    parts.push(r.track, r.y, r.total, v.folded ? 1 : 0,
               S.mute.has(r.track) ? 1 : 0, S.solo.has(r.track) ? 1 : 0,
               (ix && ix.rows.length) || 0, countInView(r.track).inView);
  }
  return parts.join("|");
}
let headSig = "";

export function renderHeaders(force) {
  if (!headers) return;
  const sig = headerSignature();
  if (!force && sig === headSig) return;
  headSig = sig;
  clear(headers);
  const S = store.state.session;
  for (const r of rows) {
    const tr = r.track;
    const v = store.trackView(tr);
    const count = countInView(tr);
    const dis = disabledReason(tr);
    const kids = [
      el("div", { class: "row1" }, [
        el("button", {
          class: "fold", text: v.folded ? "▸" : "▾",
          title: v.folded ? "unfold this track" : "fold this track",
          onclick: (e) => {
            e.stopPropagation();
            v.folded = !v.folded;
            store.emit("view");
          },
        }),
        el("i", { class: "swatch", style: "background:" + trackInk(tr) }),
        el("span", { class: "name", text: tr }),
        el("span", {
          class: "count", text: String(count.total),
          title: count.inView + " of " + count.total + " cues are in view",
        }),
        el("button", {
          class: "mini" + (S.mute.has(tr) ? " on" : ""), text: "M",
          title: "mute — view state only, dies with the session (R13)",
          onclick: (e) => { e.stopPropagation(); store.toggleMute(tr); },
        }),
        el("button", {
          class: "mini solo" + (S.solo.has(tr) ? " on" : ""), text: "Y",
          title: "solo — the same question wire_gate.py --loo asks",
          onclick: (e) => { e.stopPropagation(); store.toggleSolo(tr); },
        }),
      ]),
    ];
    /* UX2 §5.1: the laser layer filter lives beside the lasers, not 900 px
       away in a command bar.  The shell owns the value; this is its chip. */
    if (tr === "lasers" && !v.folded && r.h > CHIP_MIN_H) kids.push(layerChip());
    if (dis) kids.push(el("div", { class: "why", text: dis, title: dis }));
    kids.push(el("div", { class: "grip", onpointerdown: (e) => startHeaderResize(e, tr) }));

    headers.appendChild(el("div", {
      class: "track-head" + (store.state.view.focusTrack === tr ? " focused" : "")
        + (dis ? " disabled" : "") + (S.mute.has(tr) ? " muted" : ""),
      style: "top:" + r.y + "px;height:" + (r.total - 1) + "px",
      onpointerdown: (e) => {
        if (e.target.closest("button")) return;
        store.state.view.focusTrack = tr;
        store.emit("view");
      },
    }, kids));
  }
}
const CHIP_MIN_H = 34;

const LAYER_LABEL = { all: "all", statement: "looks", tick: "beat hits", gesture: "moves" };
const LAYER_ORDER = ["all", "statement", "tick", "gesture"];

function layerChip() {
  const f = store.state.view.layerFocus || "all";
  return el("button", {
    class: "chip" + (f === "all" ? "" : " ok"),
    text: "lasers: " + (LAYER_LABEL[f] || f),
    title: "show only one kind of laser cue — looks, beat hits or moves. "
         + "Alt+1/2/3, or click to cycle.",
    onclick: (e) => {
      e.stopPropagation();
      const next = LAYER_ORDER[(LAYER_ORDER.indexOf(f) + 1) % LAYER_ORDER.length];
      const L = window.LIGHTDESK || {};
      if (typeof L.setLayerFocus === "function") L.setLayerFocus(next);
      else { store.state.view.layerFocus = next; store.emit("view"); }
    },
  });
}

function startHeaderResize(e, tr) {
  e.stopPropagation();
  e.preventDefault();
  const v = store.trackView(tr);
  const r = rows.find((q) => q.track === tr);
  const y0 = e.clientY, h0 = (r ? r.h : v.height);
  const mv = (ev) => {
    v.userH = true;
    v.height = clamp(h0 + (ev.clientY - y0), MIN_ROW_H, MAX_ROW_H);
    store.emit("view");
  };
  const up = () => {
    window.removeEventListener("pointermove", mv);
    window.removeEventListener("pointerup", up);
  };
  window.addEventListener("pointermove", mv);
  window.addEventListener("pointerup", up);
}
const MIN_ROW_H = 18, MAX_ROW_H = 224;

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
  if (f === "all" || c.track !== "lasers") return 1;
  return layerOf(c) === f ? 1 : DIM_ALPHA;
}
const DIM_ALPHA = 0.2;

/* ══════════════════════════════════════════════════════════════════════
   DRAW — the cue lanes.  Static: it repaints on a view, scroll, selection
   or document change, never per frame.  The playhead and the gestures
   live on timeline.js's one overlay.
   ══════════════════════════════════════════════════════════════════════ */
export function draw() {
  if (!cv) return;
  const { ctx, w, h } = fitCanvas(cv);
  geo.w = w;
  const scroll = body.scrollTop;
  ctx.clearRect(0, 0, w, h);
  ctx.fillStyle = cssVar("--s1");
  ctx.fillRect(0, 0, w, h);
  ctx.font = BLOCK_FONT;
  ctx.textBaseline = "middle";

  /* rows first, so every line and every block sits on its own ground */
  const sel = store.state.selection;
  for (const r of rows) {
    const y = r.y - scroll;
    if (y + r.total < 0 || y > h) continue;
    if (rowHasSelection(r.track, sel)) {
      ctx.fillStyle = cssVar("--s2");
      ctx.fillRect(0, y, w, r.h);
    }
    ctx.strokeStyle = cssVar("--line");
    ctx.beginPath();
    ctx.moveTo(0, crisp(y + r.total)); ctx.lineTo(w, crisp(y + r.total)); ctx.stroke();
  }

  /* Bar lines, faint, for reading a cue against the grid — and STEPPED,
     so that at song fit they are phrase lines instead of the 100-line
     hatch M1 drew straight through the work. */
  const g = store.grid();
  if (g) {
    const spb = pxPerSec() * g.bar;
    const everyN = spb >= BAR_LINE_PX ? 1 : Math.pow(2,
      Math.ceil(Math.log2(BAR_LINE_PX / Math.max(1e-6, spb))));
    if (spb * everyN >= BAR_LINE_PX) {
      ctx.strokeStyle = cssVar("--line");
      let b = Math.floor((geo.t0 - g.t0) / g.bar);
      b -= ((b % everyN) + everyN) % everyN;
      for (let t = store.tOf(b, 0); t <= geo.t1; b += everyN, t = store.tOf(b, 0)) {
        const x = crisp(xOf(t));
        ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, h); ctx.stroke();
      }
    }
  }

  /* §7.1: a section is ONE boundary line here.  The wash that used to
     cover the whole lane area, and compete with the cue blocks it was
     supposed to be behind, is a 4 px strip under the ruler now. */
  ctx.strokeStyle = cssVar("--line-strong");
  for (const s of store.index.sections) {
    const x0 = xOf(s.t0);
    if (x0 < 0 || x0 > w) continue;
    ctx.beginPath(); ctx.moveTo(crisp(x0), 0); ctx.lineTo(crisp(x0), h); ctx.stroke();
  }

  for (const r of rows) {
    const y = r.y - scroll;
    if (y + r.total < 0 || y > h) continue;
    drawRow(ctx, r, y, w);
  }
  overlayNow();
}
const BLOCK_FONT = '11px Inter, system-ui, "Segoe UI", sans-serif';
const BAR_LINE_PX = 26;

function rowHasSelection(track, sel) {
  if (!sel.size) return false;
  for (const c of store.selectedCues()) if (c.track === track) return true;
  return false;
}

/* measuring a label is not free at 725 cues; the width of a string in one
   font never changes, so it is measured once and kept */
const textW = new Map();
function labelWidth(ctx, s) {
  let w = textW.get(s);
  if (w === undefined) { w = ctx.measureText(s).width; textW.set(s, w); }
  return w;
}

function drawRow(ctx, r, y, w) {
  const tr = r.track;
  const shown = store.visible(tr);
  const col = trackInk(tr);

  if (!shown) {
    ctx.fillStyle = rgba(cssVar("--ink-3"), 0.08);
    ctx.fillRect(0, y, w, r.h);
    ctx.fillStyle = cssVar("--ink-3");
    ctx.textAlign = "left";
    ctx.fillText(store.state.session.solo.size ? "not soloed" : "muted", 8, y + r.h / 2);
    return;
  }

  /* the WIRE row (4.2.7) — honest about what has not been rendered (R17) */
  if (r.wireH) {
    const wy = y + r.h;
    ctx.fillStyle = rgba(cssVar("--a-mover"), 0.08);
    ctx.fillRect(0, wy, w, r.wireH);
    ctx.fillStyle = cssVar("--a-mover");
    ctx.fillText("not rendered — the full render is M2, so nothing here is real yet",
                 8, wy + r.wireH / 2);
  }

  if (r.h < FOLD_H + 1) {         /* folded: one line of ink, no blocks */
    const ix = store.index.byTrack[tr];
    ctx.fillStyle = rgba(col, 0.7);
    for (const c of store.cuesInRange(tr, geo.t0, geo.t1)) {
      ctx.fillRect(xOf(c.t_s), y + r.h / 2 - 2, MIN_BLOCK_PX, 4);
    }
    if (!ix || !ix.rows.length) return;
    return;
  }

  const top = y + ROW_PAD, hBlock = Math.max(MIN_BLOCK_H, r.h - ROW_PAD * 2);
  const midY = top + hBlock / 2;
  const sel = store.state.selection;
  ctx.textAlign = "left";

  /* Widest first.  A sustained `state` that runs eight bars is the ground
     the beat hits sit on, and painting it after them would bury them. */
  const cues = store.cuesInRange(tr, geo.t0 - MAX_SPAN_LOOKBACK, geo.t1)
    .map((c) => {
      const span = cueSpan(c);
      const x = xOf(c.t_s);
      return { c, span, x, w: span > 0 ? xOf(c.t_s + span) - x : 0 };
    })
    .filter((q) => q.x <= geo.w && q.x + Math.max(q.w, MIN_BLOCK_PX) >= 0)
    .sort((a, b) => b.w - a.w);

  /* DENSITY BECOMES TONE.  493 laser cues across 268 s put a mark every
     2.6 px on a laptop.  At full weight that is a solid cyan flag again,
     just built out of ticks instead of one rectangle.  The weight of a
     mark falls with the room it has, so a burst reads as a shade and a
     sparse passage reads as separate events — which is the difference a
     person is actually looking for.  The same room decides whether the
     off-grid and delay marks are drawn at all: a 3 px flag repeated four
     hundred times is a horizontal line, not a warning. */
  const room = cues.length ? geo.w / cues.length : geo.w;
  const markA = clamp(room / DENSE_PX, MARK_A_MIN, 1) * MARK_A_MAX;
  const decor = room >= DECOR_PX;

  for (const q of cues) {
    const c = q.c, x = q.x;
    const on = sel.has(c.i);
    ctx.globalAlpha = focusAlpha(c);

    /* THE WALL, AND WHY IT IS GONE.  M1 filled every cue's whole span at
       every zoom, so 493 abutting laser cues over four and a half minutes
       painted one solid cyan slab: 1788 px of colour that answered no
       question.  A cue narrower than DENSE_PX cannot be a clip — there is
       no inside to see — so it is drawn as what it is at that zoom: a MARK
       at its instant, with a hairline for however long it lasts.  The gaps
       come back and the lane reads as rhythm again.  Wider than that and
       it is a clip, with a 1 px gutter so two neighbours never merge into
       one shape. */
    if (q.w < DENSE_PX) {
      const mh = Math.max(MIN_BLOCK_H, Math.round(hBlock * MARK_FRAC));
      const my = top + Math.round((hBlock - mh) / 2);
      if (q.w > MIN_BLOCK_PX) {
        ctx.fillStyle = rgba(col, BODY_A);
        ctx.fillRect(x, my, q.w, mh);
      }
      ctx.fillStyle = rgba(col, on ? 1 : markA);
      ctx.fillRect(x, my, MARK_W, mh);
      if (on) {
        ctx.strokeStyle = cssVar("--ink");
        ctx.lineWidth = SEL_LINE;
        ctx.strokeRect(crisp(x - 1), crisp(my), MARK_W + 2, mh);
        ctx.lineWidth = 1;
      }
    } else {
      const wpx = Math.max(MIN_BLOCK_PX, q.w - 1);
      ctx.fillStyle = rgba(col, q.span > 0 ? BODY_A : 0.9);
      ctx.fillRect(x, top, wpx, hBlock);
      ctx.fillStyle = rgba(col, CAP_A);
      ctx.fillRect(x, top, wpx, 1);
      ctx.fillRect(x, top + hBlock - 1, wpx, 1);
      /* the head of a clip, so its instant is findable however long it is */
      ctx.fillStyle = rgba(col, 0.95);
      ctx.fillRect(x, top, MARK_W, hBlock);
      if (on) {
        ctx.strokeStyle = cssVar("--ink");
        ctx.lineWidth = SEL_LINE;
        ctx.strokeRect(crisp(x), crisp(top), Math.max(1, wpx), hBlock);
        ctx.lineWidth = 1;
      }

      /* §4.5 (D7): the label is drawn ONLY when the block is wider than
         the label plus its padding.  Otherwise it is in the tooltip, the
         status line and the context panel — never smeared over the
         neighbour M1 printed it across. */
      if (hBlock >= LABEL_MIN_H) {
        const txt = c.label || c.action;
        if (wpx >= labelWidth(ctx, txt) + LABEL_PAD) {
          ctx.fillStyle = cssVar(on ? "--ink" : "--ink-2");
          ctx.fillText(txt, x + LABEL_INSET, midY);
        }
      }
    }

    if (c.impact) {  /* an impact instant: the thing state cues defer to */
      ctx.fillStyle = cssVar("--a-fail");
      ctx.fillRect(x - 1, top, 2, hBlock);
    }
    if (c.off_grid && decor) {  /* authored to t_s, never snapped after */
      ctx.fillStyle = cssVar("--ink");
      ctx.fillRect(x, top, MARK_W, 3);
    }
    if (c.delay_s && decor) {  /* impact ordering — shown, never "fixed" */
      ctx.strokeStyle = cssVar("--a-mover");
      const dx = crisp(xOf(c.t_s + c.delay_s));
      ctx.beginPath(); ctx.moveTo(dx, top); ctx.lineTo(dx, top + hBlock); ctx.stroke();
    }
    ctx.globalAlpha = 1;
  }
}
const MAX_SPAN_LOOKBACK = 120;   /* seconds: the longest authored span we redraw from */
const MIN_BLOCK_H = 6, LABEL_MIN_H = 14, LABEL_PAD = 18, LABEL_INSET = 6;
const DENSE_PX = 7, MARK_W = 2, BODY_A = 0.12, CAP_A = 0.5, MARK_FRAC = 0.62;
const MARK_A_MIN = 0.3, MARK_A_MAX = 0.9, DECOR_PX = 6;
const SEL_LINE = 1.5;

/* ══════════════════════════════════════════════════════════════════════
   THE OVERLAY — the lane band's share of timeline.js's single canvas.
   Coordinates arrive translated so y = 0 is the top of the cue lanes.
   ══════════════════════════════════════════════════════════════════════ */
export function drawOverlay() { timeline.paintOverlay(); }
function overlayNow() { timeline.overlayChanged(); timeline.paintOverlay(); }

function paintLanes(ctx, w, h) {
  const scroll = body ? body.scrollTop : 0;
  ctx.font = BLOCK_FONT;
  ctx.textBaseline = "middle";
  ctx.textAlign = "left";

  if (drag && drag.kind === "move" && drag.preview !== null) {
    const dx = xOf(drag.preview) - xOf(drag.t0);
    ctx.strokeStyle = cssVar("--ink");
    ctx.setLineDash(DASH);
    for (const c of drag.cues) {
      const r = rows.find((q) => q.track === c.track);
      if (!r) continue;
      const y = r.y - scroll + ROW_PAD;
      const span = cueSpan(c);
      const x = xOf(c.t_s) + dx;
      const wpx = Math.max(MIN_BLOCK_PX, span > 0 ? span * pxPerSec() : MIN_BLOCK_PX);
      ctx.strokeRect(crisp(x), crisp(y), wpx, Math.max(MIN_BLOCK_H, r.h - ROW_PAD * 2));
    }
    ctx.setLineDash([]);
    snapMark(ctx, h, drag.preview);
  }

  if (drag && drag.kind === "resize" && drag.preview !== null) {
    ctx.strokeStyle = cssVar("--a-mover");
    const c = drag.cues[0];
    const r = rows.find((q) => q.track === c.track);
    if (r) {
      const y = r.y - scroll + ROW_PAD;
      ctx.strokeRect(crisp(xOf(c.t_s)), crisp(y),
                     Math.max(1, xOf(drag.preview) - xOf(c.t_s)),
                     Math.max(MIN_BLOCK_H, r.h - ROW_PAD * 2));
      const secs = drag.preview - c.t_s;
      chip(ctx, xOf(drag.preview) + 6, y + 8,
           num(secs, 3) + " s · " + (drag.field || "no resizable field"),
           cssVar("--a-mover"));
    }
  }

  if (marquee) {
    ctx.strokeStyle = cssVar("--ink-2");
    ctx.fillStyle = rgba(cssVar("--ink"), 0.06);
    const x = Math.min(marquee.x0, marquee.x1), y = Math.min(marquee.y0, marquee.y1);
    const mw = Math.abs(marquee.x1 - marquee.x0), mh = Math.abs(marquee.y1 - marquee.y0);
    ctx.fillRect(x, y, mw, mh);
    ctx.strokeRect(crisp(x), crisp(y), mw, mh);
  }
}
const DASH = [4, 3];

/** UX2 asks for snap FEEDBACK: where it will land, and why it landed
 *  there.  The target and the strength are the profile's own words. */
function snapMark(ctx, h, t) {
  const x = crisp(xOf(t));
  ctx.strokeStyle = cssVar("--a-laser");
  ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, h); ctx.stroke();
  const b = store.barOf(t);
  const V = store.state.view;
  const off = V.snapStrength === "off" || !V.snap || V.snap === "OFF";
  const what = off ? "free — no snap"
    : (String(V.snap).replace("ONSET:", "") + " · " + STRENGTH[V.snapStrength]);
  chip(ctx, x + 6, CHIP_Y, "bar " + b.bar + "." + num(b.beat16, 2) + "  ·  " + what,
       cssVar("--a-laser"));
}
const STRENGTH = { strong: "exact", near: "close", off: "off" };
const CHIP_Y = 11;

function chip(ctx, x, y, text, colour) {
  const w = ctx.measureText(text).width + CHIP_PAD * 2;
  ctx.fillStyle = cssVar("--s3");
  ctx.fillRect(x, y - CHIP_H / 2, w, CHIP_H);
  ctx.strokeStyle = colour;
  ctx.strokeRect(crisp(x), crisp(y - CHIP_H / 2), w, CHIP_H);
  ctx.fillStyle = cssVar("--ink");
  ctx.fillText(text, x + CHIP_PAD, y);
}
const CHIP_PAD = 6, CHIP_H = 18;

/* ── hit testing ──────────────────────────────────────────────────── */
export function cueAt(px, py) {
  const r = rowAt(py + body.scrollTop);
  if (!r || !store.visible(r.track)) return null;
  const cues = store.cuesInRange(r.track, geo.t0 - MAX_SPAN_LOOKBACK, geo.t1);
  let best = null, bestD = Infinity;
  let edge = null, edgeD = Infinity;
  for (const c of cues) {
    const x0 = xOf(c.t_s);
    const span = cueSpan(c);
    const x1 = x0 + Math.max(MIN_BLOCK_PX, span > 0 ? span * pxPerSec() : MIN_BLOCK_PX);
    if (px < x0 - HIT_SLOP || px > x1 + HIT_SLOP) continue;
    const d = Math.abs(px - x0);
    if (d < bestD) { bestD = d; best = { cue: c, row: r, x0, x1 }; }
    /* A CLIP'S TRAILING EDGE IS REACHABLE, AND ONLY FROM INSIDE.  Ranking
       on the leading edge alone means that wherever cue B starts exactly
       where cue A ends — which is what a tiled bed looks like everywhere —
       B always wins and A can never be resized.  Preferring the trailing
       edge outright is the opposite mistake: B's own first pixel becomes
       unclickable.  So the grab zone is the last few pixels INSIDE A, and
       the boundary pixel itself belongs to B, which is where a person
       aiming at B is pointing. */
    const de = x1 - px;
    if (de > 0 && de <= RESIZE_GRAB_PX && span > 0 && resizeField(c) && de < edgeD) {
      edgeD = de; edge = { cue: c, row: r, x0, x1 };
    }
  }
  return edge ? edge : best;
}
const HIT_SLOP = 3;

/* ── gestures (4.3.2, 4.3.3) ──────────────────────────────────────── */
function onDown(e) {
  const r = cv.getBoundingClientRect();
  const px = e.clientX - r.left, py = e.clientY - r.top;
  const hit = cueAt(px, py);
  cv.setPointerCapture(e.pointerId);

  if (!hit) {
    /* rubber-band over the timeline, filtered to the visible tracks */
    marquee = { x0: px, y0: py, x1: px, y1: py, add: e.shiftKey || e.ctrlKey };
    const mv = (ev) => {
      marquee.x1 = ev.clientX - r.left; marquee.y1 = ev.clientY - r.top;
      overlayNow();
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
  overlayNow();
}
const DRAG_SLOP = 2;

async function onDragEnd(ev, r) {
  const d = drag;
  drag = null;
  overlayNow();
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
  if (!m) { overlayNow(); return; }
  const x0 = Math.min(m.x0, m.x1), x1 = Math.max(m.x0, m.x1);
  const y0 = Math.min(m.y0, m.y1) + body.scrollTop, y1 = Math.max(m.y0, m.y1) + body.scrollTop;
  if (x1 - x0 < DRAG_SLOP && y1 - y0 < DRAG_SLOP) {
    store.clearSelection();
    transport.seek(tOf(x0));
    overlayNow();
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
  overlayNow();
}

function onHover(e) {
  if (drag || marquee) return;
  const r = cv.getBoundingClientRect();
  const px = e.clientX - r.left, py = e.clientY - r.top;
  const hit = cueAt(px, py);
  if (!hit) {
    cv.style.cursor = "default";
    const s = store.sectionAt(tOf(px));
    if (s) {
      tip("<b>" + escapeHtml(String(s.name || s.kind)) + "</b> "
        + '<span class="dim">' + escapeHtml(String(s.kind)) + "</span>", e);
    } else { untip(); }
    return;
  }
  const c = hit.cue;
  const rz = resizeField(c);
  cv.style.cursor = (rz && Math.abs(px - hit.x1) <= RESIZE_GRAB_PX)
    ? "ew-resize" : "pointer";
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
  const r = cv.getBoundingClientRect();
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
  if (!P.frame_s) {
    store.emit("status", { msg: "no fixture profile — nudge unavailable", kind: "warn" });
    return;
  }
  await shiftSelection(n * P.frame_s, "nudge " + n + " DMX frame(s)");
}

export async function nudgeSubdiv(n) {
  const g = store.grid();
  if (!g) return;
  const per = store.perBeat(store.state.view.snap) || DEFAULT_PER_BEAT;
  await shiftSelection(n * g.beat / per, "nudge " + n + " x " + store.state.view.snap);
}
const DEFAULT_PER_BEAT = 4;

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
    if (cues.length) {
      await shiftSelection(transport.songT() - cues[0].t_s, "snap selection to playhead");
    }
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
