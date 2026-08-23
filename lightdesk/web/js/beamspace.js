/* ══════════════════════════════════════════════════════════════════════
   beamspace.js — THE LIVE CLIP PREVIEW.
   docs/design/LIGHTDESK.md §6.3 · RD-laser-designer.md §6.

   A 2D BEAM-SPACE VIEW, NOT A 3D ROOM. The fixture's output is a plane; a
   3D render would be the same lie as a photographic glyph and would hide
   the one thing that matters — where the light is relative to the floor
   the user marked.

   What is on the canvas, and why each thing is there:

     THE Y BAND IS A SHADED REGION.  The vertical axis is the WHOLE CH14
     range, so the authorable strip is visibly 25 values out of 128, all in
     the bottom quarter. Below the floor is red hatch labelled *the marked
     floor*; above the ceiling is grey. That is what stops a designer
     authoring an invisible flyover.

     BOTH UNITS IN ONE ROOM SPACE, x = 0 house left, with a centre line.
     `laser_r` carries mirror=True and the bytes in the frame pack were
     written by the real mirrored fixture object, so the picture is the
     room's, not the author's. Getting this wrong is the class of bug that
     cost gate 7.

     THE EXTENT CAP IS DRAWN AS THE SHRINK.  Two outlines per unit: the
     AUTHORED size (thin, dashed) and the RENDERED size (solid) — both
     computed by `dmx.laser.preview_extent()` on the server, one per DMX
     frame. More than the profile's tolerance apart they turn amber with
     the delta. During an angle sweep the authored outline holds still and
     the rendered one pumps: that is L14, animated at authoring time
     instead of measured at gate time.

     BRIGHTNESS IS HONEST.  CH1 is binary. No opacity ramps, no dimmer:
     stroke width ∝ 1/size (shapes.js), white brightest, segment banks as
     N coloured arcs along the path. `alpha` appears exactly once, on the
     GHOST TRAILS, and says so.

     THE BYTE STRIP.  Two rows of 16 cells, CH1…CH16 per unit, the actual
     bytes at the playhead, changed bytes highlighted since the previous
     frame, pinned and banned channels marked. This is the wire-reading
     discipline that found every real defect in this project, moved from
     gate time to authoring time.

     THE REFUSAL BANNER.  `preview_state()`'s refusals and the engine
     counters that would increment. Zero on all of them is the shipping
     bar, so the banner is green and empty on a finished passage.

   Every number drawn here arrived from Python (R9). This file computes no
   cap, no band, no byte and no threshold.
   ══════════════════════════════════════════════════════════════════════ */

import { laserApiFrom, ensureLaserCss, contextPanel, popover, closePopover }
  from "./laserapi.js";
import { shapeGeometry, drawShape, strokeWidthFor, roomToCanvas, roomScale }
  from "./shapes.js";

/* UX2 7.1 - the four accents keep their one meaning each; everything
   structural in this canvas is neutral ink, because --phosphor-dim was a
   2.06:1 text colour and is never text again. The values are READ from the
   stylesheet, so the canvas and the panels around it cannot drift apart. */
function cssVar(name, fallback) {
  try {
    const v = getComputedStyle(document.documentElement)
      .getPropertyValue(name).trim();
    return v || fallback;
  } catch (e) { return fallback; }
}
const CSS = {
  laser: cssVar("--a-laser", "#5ce0ff"),
  amber: cssVar("--a-mover", "#ffb84d"),
  red: cssVar("--a-fail", "#ff3344"),
  phosphor: cssVar("--sel", "#2dff7f"),
  dim: cssVar("--line", "#2b312e"),
  bright: cssVar("--ink", "#e6ebe8"),
  ink2: cssVar("--ink-2", "#9fa9a4"),
  ink3: cssVar("--ink-3", "#6d7671"),
  bg: cssVar("--s1", "#121514"),
};

/** Colour names the fixture actually has -> something to paint with. The
 *  bytes are the fixture's; these are only ink. */
const INK = {
  white: "#ffffff", red: "#ff3344", blue: "#3a6bff", pink: "#ff6ad5",
  cyan: "#5ce0ff", yellow: "#ffe14d", green: "#2dff7f",
};

const MS_PER_S = 1000;
const num = (v, d) => (typeof v === "number" && isFinite(v) ? v : d);
const clamp01 = (v) => Math.min(1, Math.max(0, num(v, 0)));

function inkFor(name, palettes) {
  let n = String(name || "white");
  if (palettes && palettes[n]) n = String(palettes[n]);
  if (INK[n]) return INK[n];
  return CSS.laser;                       // a segment bank, or an unknown
}

function segCount(name) {
  const m = /^seg(\d+)$/.exec(String(name || ""));
  return m ? Math.max(1, parseInt(m[1], 10)) : 1;
}

/* ══════════════════════════════════════════════════════════════════════
   The frame pack (POST /laser/frames) — struct of arrays, one entry per
   DMX frame. `at(i)` unpacks one unit's frame into a plain object.
   ══════════════════════════════════════════════════════════════════════ */
export class FramePack {
  constructor(payload) {
    this.p = payload || null;
  }
  get ok() { return Boolean(this.p && this.p.n); }
  get n() { return this.ok ? this.p.n : 0; }
  /** SOUND time -> frame index (the view's ONE lead line lives in the
   *  caller: the pack is indexed in the same time the file is authored in). */
  index(t) {
    if (!this.ok) return -1;
    const i = Math.round((num(t, 0) - this.p.t0) / this.p.frame_s);
    return Math.min(this.p.n - 1, Math.max(0, i));
  }
  time(i) { return this.ok ? this.p.t[Math.min(this.p.n - 1, Math.max(0, i))] : 0; }
  symmetry(i) {
    if (!this.ok) return "";
    return this.p.names[this.p.symmetry[Math.min(this.p.n - 1, Math.max(0, i))]] || "";
  }
  at(unit, i) {
    if (!this.ok) return null;
    const c = this.p.units[unit];
    if (!c) return null;
    const k = Math.min(this.p.n - 1, Math.max(0, i));
    return {
      lit: Boolean(c.lit[k]),
      pattern: this.p.names[c.pattern[k]] || "",
      color: this.p.names[c.color[k]] || "",
      size: c.size[k], sizeRendered: c.size_rendered[k],
      y: c.y[k], yRendered: c.y_rendered[k],
      x: c.x[k], angle: c.angle[k], spin: c.spin[k], yflip: c.yflip[k],
      cap: c.cap[k], tall: Boolean(c.tall[k]),
      overCap: Boolean(c.over_cap[k]),
      bytes: c.bytes[k],
    };
  }
}

/* ══════════════════════════════════════════════════════════════════════
   The canvas painter — also used by the gesture palette's mini preview
   ══════════════════════════════════════════════════════════════════════ */
/**
 * @param {CanvasRenderingContext2D} g
 * @param {object} rect   {x,y,w,h} the whole beam canvas in px
 * @param {object} o      {profile, shapes, palettes, trails, canonLagS,
 *                         labels:boolean}
 * @param {object} frames {L, R} unpacked unit frames (FramePack.at)
 * @param {Array}  trail  optional [[Lframe,Rframe], …] older frames
 */
export function drawBeamScene(g, rect, frames, o) {
  const prof = (o && o.profile) || {};
  // NO NUMERIC FALLBACKS. The band, the CH14 range and the extent
  // tolerance are the fixture profile's, and a profile that has not
  // arrived yet means the canvas has nothing honest to draw (R9) — better
  // an empty box that says so than a picture drawn from a guess.
  const band = prof.y_band || [prof.laser_y_min, prof.laser_y_max];
  const range = prof.ch14_range;
  const tol = prof.extent_tol;
  const labels = !(o && o.labels === false);
  if (!range || band[0] === undefined || band[1] === undefined) {
    g.save();
    g.fillStyle = CSS.bg;
    g.fillRect(rect.x, rect.y, rect.w, rect.h);
    g.fillStyle = CSS.amber;
    g.font = "11px 'JetBrains Mono', monospace";
    g.fillText("no fixture profile — GET /laser/profile has not answered",
      rect.x + 6, rect.y + 16);
    g.restore();
    return;
  }
  const yOf = (byte) => rect.y + rect.h * (1 - clamp01(byte / range));
  const floorY = yOf(band[0]);
  const ceilY = yOf(band[1]);

  g.save();
  g.clearRect(rect.x, rect.y, rect.w, rect.h);
  g.fillStyle = CSS.bg;
  g.fillRect(rect.x, rect.y, rect.w, rect.h);

  /* above the band: not authorable */
  g.fillStyle = "rgba(140,140,140,0.10)";
  g.fillRect(rect.x, rect.y, rect.w, ceilY - rect.y);
  /* below the band: THE MARKED FLOOR, red hatch */
  hatch(g, { x: rect.x, y: floorY, w: rect.w, h: rect.y + rect.h - floorY },
    "rgba(255,51,68,0.55)");
  /* the band itself is the only clear area */
  g.strokeStyle = "rgba(45,255,127,0.35)";
  g.lineWidth = 1;
  g.beginPath();
  g.moveTo(rect.x, floorY + 0.5); g.lineTo(rect.x + rect.w, floorY + 0.5);
  g.moveTo(rect.x, ceilY + 0.5); g.lineTo(rect.x + rect.w, ceilY + 0.5);
  g.stroke();

  /* centre line, house left / house right */
  g.strokeStyle = "rgba(45,255,127,0.18)";
  g.setLineDash([2, 5]);
  g.beginPath();
  g.moveTo(rect.x + rect.w / 2, rect.y);
  g.lineTo(rect.x + rect.w / 2, rect.y + rect.h);
  g.stroke();
  g.setLineDash([]);

  if (labels) {
    /* UX2 6 - the three bands say what they are in the words a lighting
       person uses. The CHANNEL NUMBERS stay, because they are the fact;
       what changed is the sentence around them. */
    g.font = "11px 'JetBrains Mono', monospace";
    g.fillStyle = CSS.ink2;
    g.textAlign = "left";
    g.textBaseline = "top";
    g.fillText("you can't author here — CH14 " + (band[1] + 1) + "–"
      + (range - 1), rect.x + 6, rect.y + 4);
    g.fillStyle = CSS.red;
    g.textBaseline = "bottom";
    g.fillText("THE MARKED FLOOR — no light below CH14 " + band[0],
      rect.x + 6, rect.y + rect.h - 4);
    g.fillStyle = CSS.ink2;
    g.textBaseline = "top";
    g.fillText("the usable Y band — CH14 " + band[0] + "–" + band[1]
      + ", " + (band[1] - band[0] + 1) + " of " + range + " steps",
      rect.x + 6, ceilY + 4);
    g.textAlign = "left";
    g.fillStyle = CSS.ink3;
    g.textBaseline = "bottom";
    g.fillText("house left", rect.x + 6, ceilY - 5);
    g.textAlign = "right";
    g.fillText("house right", rect.x + rect.w - 6, ceilY - 5);
  }

  const inner = { x: rect.x, y: ceilY, w: rect.w, h: floorY - ceilY };

  /* ghost trails first, so the live frame paints over them. `alpha` is
     used HERE and nowhere else: it is the age of a past frame, never a
     brightness (CH1 is binary). */
  const trail = (o && o.trail) || [];
  for (let k = 0; k < trail.length; k++) {
    const age = (k + 1) / (trail.length + 1);
    for (const u of ["L", "R"]) {
      paintUnit(g, inner, trail[k][u], u, o, { ghost: age });
    }
  }
  for (const u of ["L", "R"]) {
    paintUnit(g, inner, frames && frames[u], u, o, { tol });
  }
  g.restore();
}

function hatch(g, r, color) {
  if (r.h <= 0) return;
  g.save();
  g.beginPath();
  g.rect(r.x, r.y, r.w, r.h);
  g.clip();
  g.fillStyle = "rgba(255,51,68,0.10)";
  g.fillRect(r.x, r.y, r.w, r.h);
  g.strokeStyle = color;
  g.lineWidth = 1;
  const step = 9;
  g.beginPath();
  for (let x = r.x - r.h; x < r.x + r.w + r.h; x += step) {
    g.moveTo(x, r.y + r.h);
    g.lineTo(x + r.h, r.y);
  }
  g.stroke();
  g.restore();
}

function paintUnit(g, rect, f, unit, o, mode) {
  if (!f) return;
  const prof = (o && o.profile) || {};
  const shapes = (o && o.shapes) || {};
  const row = shapes[f.pattern] || null;
  const geom = shapeGeometry(row && row.recipe, row && row.flat);
  const [cx, cy] = roomToCanvas(rect, f.x, f.y);
  const scale = roomScale(rect, num(o && o.sizeFrac, 0.28));
  const ink = inkFor(f.color, o && o.palettes);
  // the amber threshold IS L14's tolerance, served: with no profile there
  // is no threshold, and nothing is flagged rather than everything
  const tol = (mode && mode.tol !== undefined) ? mode.tol : prof.extent_tol;
  const ghost = mode && mode.ghost;

  if (!f.lit) {
    if (!ghost) {
      g.save();
      g.strokeStyle = "rgba(120,120,120,0.35)";
      g.setLineDash([1, 4]);
      g.lineWidth = 1;
      g.beginPath();
      g.arc(cx, cy, scale * Math.max(0.12, f.size), 0, Math.PI * 2);
      g.stroke();
      g.restore();
    }
    return;
  }

  const drift = Math.abs(f.size - f.sizeRendered);
  const amber = (tol !== undefined && tol !== null) && drift > tol;

  /* the RENDERED outline — solid, and the one the room gets */
  drawShape(g, geom, {
    cx, cy, scale, size: f.sizeRendered, angle: f.angle, yflip: f.yflip > 0,
    color: amber ? CSS.amber : ink,
    segments: segCount(f.color),
    lineWidth: strokeWidthFor(f.sizeRendered, ghost ? 1 : 1.6),
    dotRadius: Math.max(1, strokeWidthFor(f.sizeRendered, 1.6)),
    alpha: ghost ? (1 - ghost) * 0.35 : undefined,
  });
  if (ghost) return;

  /* the AUTHORED outline — thin, dashed, so the shrink is a picture */
  if (drift > 1e-4) {
    g.save();
    g.setLineDash([3, 3]);
    drawShape(g, geom, {
      cx, cy, scale, size: f.size, angle: f.angle, yflip: f.yflip > 0,
      color: amber ? CSS.amber : "rgba(180,180,180,0.55)",
      lineWidth: 1, dotRadius: 1,
    });
    g.restore();
  }

  /* the cap, when this shape has one: a tall shape hangs below its centre
     at every rotation, so its cap is the ring it may not exceed */
  if (f.tall) {
    g.save();
    g.strokeStyle = "rgba(255,184,77,0.25)";
    g.setLineDash([1, 5]);
    g.lineWidth = 1;
    g.beginPath();
    g.arc(cx, cy, scale * f.cap, 0, Math.PI * 2);
    g.stroke();
    g.restore();
  }

  g.save();
  g.font = "9px 'JetBrains Mono', monospace";
  g.fillStyle = amber ? CSS.amber : "rgba(140,200,180,0.75)";
  g.textAlign = unit === "L" ? "left" : "right";
  g.textBaseline = "top";
  const tag = unit + " " + f.pattern
    + (amber ? "  " + f.size.toFixed(2) + "→" + f.sizeRendered.toFixed(2)
      + " Δ" + drift.toFixed(2) : "");
  g.fillText(tag, unit === "L" ? rect.x + 4 : rect.x + rect.w - 4,
    rect.y + (unit === "L" ? 14 : 26));
  g.restore();
}

/* ══════════════════════════════════════════════════════════════════════
   The mounted panel: canvas + byte strip + refusal banner
   ══════════════════════════════════════════════════════════════════════ */
export function mountBeamSpace(el, opts) {
  const o = opts || {};
  const state = {
    profile: o.profile || {},
    shapes: o.shapes || {},
    palettes: o.palettes || {},
    pack: new FramePack(null),
    t: 0, trailN: 6, canon: 0, sym: "",
    refusals: null, wireTime: false,
  };

  /* UX2 D6: the pane's chrome already carries the title, so the module
     does not print it a second time.  What is left in the header is the
     only thing that changes: where the playhead is, and how the pair is
     paired.  Everything set-and-forget lives behind the one ⋯ button. */
  el.classList.add("ld-beam");
  el.innerHTML = ""
    + '<div class="ld-beam-head">'
    + '  <span class="ld-beam-sym"></span>'
    + '  <span class="ld-spring"></span>'
    + '  <button class="ld-beam-more" title="Beam view options">⋯</button>'
    + '</div>'
    + '<canvas class="ld-beam-canvas"></canvas>'
    + '<div class="ld-beam-say"></div>'
    + '<div class="ld-beam-lead"></div>'
    + '<div class="ld-beam-bytes" hidden></div>'
    + '<div class="ld-beam-refusals ld-ok">Nothing refused.</div>';

  const canvas = el.querySelector(".ld-beam-canvas");
  const bytesEl = el.querySelector(".ld-beam-bytes");
  const symEl = el.querySelector(".ld-beam-sym");
  const leadEl = el.querySelector(".ld-beam-lead");
  const sayEl = el.querySelector(".ld-beam-say");
  const refEl = el.querySelector(".ld-beam-refusals");
  const moreEl = el.querySelector(".ld-beam-more");
  moreEl.addEventListener("click", () => openMore(moreEl));

  /** §5.2 — `fidelity 1 · schedule + preview_extent` was permanent chrome
   *  nobody could decode. It is a set-and-forget fact about the picture,
   *  so it lives in the ⋯ menu with the byte table and the honest note
   *  about what this view is and is not. */
  function openMore(anchor) {
    const box = document.createElement("div");
    box.className = "ld-pop-body";
    const detail = document.createElement("div");
    detail.className = "ld-kv";
    detail.innerHTML = '<span class="ld-k">Preview detail</span>'
      + '<span class="ld-v">exact at the playhead (1 of 3)</span>';
    box.appendChild(detail);
    const note = document.createElement("div");
    note.className = "ld-pop-note";
    note.textContent = "An exact answer to a different question: the "
      + "schedule picture at this instant, built from the engine's own "
      + "schedule with the extent rule applied. It is not an approximation "
      + "of the render.";
    box.appendChild(note);
    const btn = document.createElement("button");
    btn.className = "ld-btn";
    btn.textContent = bytesEl.hidden ? "show the raw channel values"
      : "hide the raw channel values";
    btn.addEventListener("click", () => {
      bytesEl.hidden = !bytesEl.hidden;
      closePopover();
      draw();
    });
    box.appendChild(btn);
    popover(anchor, box, "Beam view");
  }
  const g = canvas.getContext("2d");
  let raf = 0;

  function resize() {
    const r = canvas.getBoundingClientRect();
    const dpr = window.devicePixelRatio || 1;
    canvas.width = Math.max(1, Math.round(r.width * dpr));
    canvas.height = Math.max(1, Math.round(r.height * dpr));
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
    draw();
  }

  function trailFrames(i) {
    const out = [];
    for (let k = state.trailN; k > 0; k--) {
      const j = i - k;
      if (j < 0) continue;
      out.push({ L: state.pack.at("L", j), R: state.pack.at("R", j) });
    }
    return out;
  }

  function draw() {
    const r = canvas.getBoundingClientRect();
    const rect = { x: 0, y: 0, w: r.width, h: r.height };
    const i = state.pack.index(state.t);
    const frames = { L: state.pack.at("L", i), R: state.pack.at("R", i) };
    drawBeamScene(g, rect, frames, {
      profile: state.profile, shapes: state.shapes,
      palettes: state.palettes, trail: trailFrames(i),
    });
    paintBytes(i, frames);
    /* UX2 §6: `symmetry mirror` reads as jargon; the word we own is "pair",
       and the MODE is the engine's own token, kept verbatim. */
    symEl.textContent = state.pack.ok
      ? "pair · " + (state.pack.symmetry(i) || "—")
        + (state.canon ? "   R is " + Math.round(state.canon * MS_PER_S)
          + " ms behind" : "")
      : "nothing loaded for this passage";
    /* §7.4 rule 7 — empty is a sentence, not a void. */
    sayEl.textContent = litSentence(frames);
    const anyLit = Boolean((frames.L && frames.L.lit) || (frames.R && frames.R.lit));
    sayEl.className = "ld-beam-say" + (anyLit ? "" : " ld-dim");
    const lead = num(state.profile.schedule_lead_s, 0);
    leadEl.textContent = "music " + state.t.toFixed(3) + " s  ·  light leaves "
      + Math.round(lead * MS_PER_S) + " ms earlier  ·  shown here only, "
      + "never written to the show";
  }

  /** What the pair is drawing, in one sentence a lighting person reads. */
  function litSentence(frames) {
    if (!state.pack.ok) return "no passage loaded — play, or select a laser cue";
    const parts = [];
    for (const u of ["L", "R"]) {
      const f = frames[u];
      if (!f) continue;
      if (!f.lit) { parts.push(u + " dark"); continue; }
      parts.push(u + " " + (f.pattern || "?") + " in " + (f.color || "?")
        + (f.overCap ? " — larger than the safe cap, drawn at the cap" : ""));
    }
    if (!parts.length) return "nothing lit at this instant";
    if (parts.every((p) => p.indexOf(" dark") > 0)) {
      return "nothing lit at " + state.t.toFixed(3) + " s — the room is dark here";
    }
    return parts.join("   ·   ");
  }

  function paintBytes(i, frames) {
    if (bytesEl.hidden || !state.pack.ok) { bytesEl.innerHTML = ""; return; }
    const names = state.profile.channel_names
      || (o.channelNames || []);
    const pins = state.profile.pins || {};
    const prev = { L: state.pack.at("L", i - 1), R: state.pack.at("R", i - 1) };
    let html = "";
    for (const u of ["L", "R"]) {
      const f = frames[u], p = prev[u];
      if (!f) continue;
      html += '<div class="ld-byterow"><span class="ld-byteunit">' + u
        + "</span>";
      f.bytes.forEach((b, k) => {
        const changed = p && p.bytes[k] !== b;
        const pin = pins[String(k)];
        html += '<span class="ld-byte' + (changed ? " ld-byte-changed" : "")
          + (pin ? " ld-byte-pinned" : "") + '" title="'
          + (names[k] || ("CH" + (k + 1)))
          + (pin ? " · " + pin : "") + '">' + b + "</span>";
      });
      html += "</div>";
    }
    bytesEl.innerHTML = html;
  }

  const api = {
    setProfile(p) { state.profile = p || {}; draw(); },
    setShapes(rows) {
      const map = {};
      (rows || []).forEach((r) => { map[r.name] = r; });
      state.shapes = map;
      draw();
    },
    setPalettes(p) { state.palettes = p || {}; draw(); },
    setPack(payload) {
      state.pack = new FramePack(payload);
      state.canon = 0;
      draw();
    },
    setCanonLag(s) { state.canon = num(s, 0); draw(); },
    setTrails(n) { state.trailN = Math.max(0, num(n, 0)); draw(); },
    seek(t) { state.t = num(t, 0); draw(); },
    /** Drive from the transport: pass the SOUND time each rAF. The lead is
     *  applied per surface in the VIEW, in one line, and nowhere else. */
    follow(getT) {
      cancelAnimationFrame(raf);
      const tick = () => {
        api.seek(getT());
        raf = requestAnimationFrame(tick);
      };
      raf = requestAnimationFrame(tick);
    },
    stop() { cancelAnimationFrame(raf); raf = 0; },
    setRefusals(r) {
      state.refusals = r || null;
      const counters = (r && r.counters) || {};
      const bad = Object.keys(counters).filter(
        (k) => k !== "frames" && k !== "excursion_frames" && counters[k]);
      const reasons = Object.keys((r && r.reasons) || {});
      if (!bad.length && !reasons.length) {
        /* 7.4 rule 1: state is a word, not a colour. Nothing is wrong, so
           nothing is highlighted; only a refusal is coloured. */
        refEl.className = "ld-beam-refusals ld-quiet";
        refEl.textContent = "Nothing refused in this passage.";
      } else {
        refEl.className = "ld-beam-refusals ld-bad";
        /* the reasons are the engine's own words, printed verbatim (F9) */
        refEl.textContent = "The rig refused part of this passage — "
          + bad.map((k) => k + " " + counters[k]).join(" · ")
          + (reasons.length ? "  ·  " + reasons.join(" · ") : "");
      }
    },
    resize,
    destroy() { api.stop(); el.innerHTML = ""; },
  };

  window.addEventListener("resize", resize);
  requestAnimationFrame(resize);
  return api;
}

/* ══════════════════════════════════════════════════════════════════════
   MiniBeam — the gesture palette's engine-generated preview
   ══════════════════════════════════════════════════════════════════════ */
/**
 * Animates an `expand_gesture()` result over a base statement. THE PALETTE
 * PREVIEW IS NEVER AN ARTIST'S IMPRESSION OF A MACRO: the events it plays
 * came out of the engine's own expander for the statement in force.
 */
export class MiniBeam {
  constructor(canvas, profile, shapes) {
    this.canvas = canvas;
    this.g = canvas.getContext("2d");
    this.profile = profile || {};
    this.shapes = shapes || {};
    this.raf = 0;
  }

  /** @param {Array} events  `/gesture/expand`'s `events`
   *  @param {object} base   the statement in force (a unit frame) */
  play(events, base) {
    this.stop();
    const evs = (events || []).slice().sort((a, b) => a.t_s - b.t_s);
    if (!evs.length || !base) return;
    const t0 = evs[0].t_s;
    const t1 = Math.max(t0 + 0.4,
      Math.max.apply(null, evs.map((e) => e.t_s + (e.dur_s || 0))));
    const started = performance.now();
    const step = () => {
      const f = ((performance.now() - started) / 1000) % (t1 - t0);
      const t = t0 + f;
      const frame = applyEvents(base, evs, t);
      const r = this.canvas.getBoundingClientRect();
      const dpr = window.devicePixelRatio || 1;
      if (this.canvas.width !== Math.round(r.width * dpr)) {
        this.canvas.width = Math.round(r.width * dpr);
        this.canvas.height = Math.round(r.height * dpr);
        this.g.setTransform(dpr, 0, 0, dpr, 0, 0);
      }
      drawBeamScene(this.g, { x: 0, y: 0, w: r.width, h: r.height },
        { L: frame.L, R: frame.R },
        { profile: this.profile, shapes: this.shapes, labels: false });
      this.raf = requestAnimationFrame(step);
    };
    this.raf = requestAnimationFrame(step);
  }

  stop() {
    if (this.raf) cancelAnimationFrame(this.raf);
    this.raf = 0;
  }
}

/** Fold the expander's own rows onto a base frame at time t. This moves
 *  values the ENGINE produced; it invents none of its own. */
function applyEvents(base, evs, t) {
  const out = { L: Object.assign({}, base), R: Object.assign({}, base) };
  for (const e of evs) {
    if (e.t_s > t + 1e-6) break;
    if (e.control) continue;
    const live = t < e.t_s + Math.max(e.dur_s || 0, 1e-6);
    if (!live) continue;
    const units = (e.unit === "both" || e.unit === "alt")
      ? ["L", "R"] : [e.unit];
    for (const u of units) {
      const f = out[u];
      if (!f) continue;
      if (e.dim === "gate") { f.lit = false; continue; }
      if (e.dim === "lit") { f.lit = Boolean(Number(e.value)); continue; }
      if (e.dim === "color" || e.dim === "pattern") {
        f[e.dim] = String(e.value);
        continue;
      }
      const v = Number(e.value);
      if (!isFinite(v)) continue;
      if (e.dim === "size") { f.size = v; f.sizeRendered = v; }
      else if (e.dim === "x") f.x = v;
      else if (e.dim === "y") { f.y = v; f.yRendered = v; }
      else if (e.dim === "angle") f.angle = v;
      else if (e.dim === "yflip") f.yflip = v;
    }
  }
  return out;
}

/* ══════════════════════════════════════════════════════════════════════
   THE SHELL ADAPTER — beamspace-host.

   The pack is fetched for the VISIBLE WINDOW and the canvas is driven off
   the transport's SOUND time. The 75 ms schedule lead is applied in the
   VIEW, in the one line inside `mountBeamSpace`, and nowhere else: the
   file never carries it and there is no control to compensate for it
   (§4.2.10).
   ══════════════════════════════════════════════════════════════════════ */
export function init(host, ctx) {
  ensureLaserCss();
  const api = laserApiFrom(ctx);
  const panel = mountBeamSpace(host, {});
  /* THE PROFILE THIS CANVAS DRAWS FROM IS `GET /laser/profile`, NOT THE
     SHELL'S `GET /api/profile/fixture`. They are two different objects that
     share a word: the fixture profile carries `laser.y_band` as a BLOCK and
     no `ch14_range` at all, while `drawBeamScene` needs `ch14_range`,
     `laser_y_min/max` and `extent_tol` at the top level — handed the wrong
     one it draws its honest "no fixture profile" box forever, which is
     exactly what it did. Fetched once, here, and pushed into the panel. */
  const laserProfile = api.profile().then((pf) => {
    panel.setProfile(pf || {});
    return pf || {};
  }).catch(() => ({}));

  async function reload() {
    const v = (ctx && ctx.store && ctx.store.state.view) || {};
    const body = (v.t1 > v.t0) ? { t0: v.t0, t1: v.t1 } : { whole: true };
    try {
      panel.setProfile(await laserProfile);
      const cat = await api.shapes();
      panel.setShapes(cat.shapes || []);
      const pack = await api.frames(body);
      panel.setPack(pack);
      panel.setRefusals(await api.refusals());
      // the palette animates its macros against the statement in force
      window.LIGHTDESK = Object.assign(window.LIGHTDESK || {}, {
        laserFrame: framePeek(pack, v.t0 || pack.t0),
      });
    } catch (e) {
      panel.setRefusals({ counters: { load: 1 },
        reasons: { [String(e.message || e)]: 1 } });
    }
  }

  /* §3.1 — "a region appears when it has something to say". The beam view
     is one of three tabs in the contextual panel, so it is on screen only
     when a laser cue is selected; here we also stop the animation loop
     whenever the tab is not the one showing, because a panel nobody can
     see should not be asking the clock for the time sixty times a second. */
  const desk = contextPanel();
  const live = () => desk.isOpen() && desk.current() === "beam";
  function follow() {
    if (live()) panel.follow(() => (ctx && ctx.songT) || 0);
    else { panel.stop(); }
  }
  desk.onShow(follow);
  if (ctx && ctx.on) {
    ctx.on("project", reload);
    ctx.on("view", reload);
    ctx.on("selection", follow);
    ctx.on("transport", follow);
  }
  if (ctx && ctx.songT !== undefined) panel.follow(() => ctx.songT);
  reload();
  return panel;
}

/** One unpacked L frame, for the palette's mini animations. */
function framePeek(pack, t) {
  if (!pack || !pack.n) return null;
  const i = Math.min(pack.n - 1, Math.max(0,
    Math.round((t - pack.t0) / pack.frame_s)));
  const c = pack.units.L;
  return {
    lit: Boolean(c.lit[i]), pattern: pack.names[c.pattern[i]],
    color: pack.names[c.color[i]], size: c.size[i],
    sizeRendered: c.size_rendered[i], y: c.y[i], yRendered: c.y_rendered[i],
    x: c.x[i], angle: c.angle[i], spin: c.spin[i], yflip: c.yflip[i],
    cap: c.cap[i], tall: Boolean(c.tall[i]),
    overCap: Boolean(c.over_cap[i]), bytes: c.bytes[i],
  };
}
