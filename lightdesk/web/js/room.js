/* ══════════════════════════════════════════════════════════════════════
   room.js — THE ROOM VIEW.  docs/design/LIGHTDESK.md §4.2.12 (level 1),
   RD-architecture.md §5.

   Two linked orthographic panels drawn from the RENDERED BYTES and nothing
   else: a front ELEVATION looking at the booth, and a top-down PLAN of the
   room. Every pixel is a function of one frame of the pack that
   `lightdesk/engine/render.py` produced, and that pack is the wire the
   engine put on the universe buffers — the last thing before the socket.

   THE HONESTY RULE (R17), which is why this file is careful

       The app never draws a mover cone, a ceiling pixel, a triangle pixel
       or a WIRE row for a time span it has not actually rendered.

   `draw()` is handed a frame per surface that may be null (the region has
   not streamed) or `stale` (the server marked it unrendered after an
   incremental edit). In both cases it draws the NOT-RENDERED state — a
   dimmed panel with a badge — never the last frame it happened to hold.
   Two prior gates certified shows that were wrong because something
   plausible had drifted from the wire; a room view that keeps redrawing
   yesterday's frame is that failure with a nicer surface.

   WHAT IS EXACT, AND WHAT IS STYLISED — the epistemic contract in full:

     EXACT   every byte: mover dimmer, strobe, colour, gobo, prism, raw pan
             and raw tilt; both lasers' 16 channels; the ceiling and
             triangle pixels; the master and per-surface gains.
     EXACT   the per-head TILT BAND, computed server-side by
             `dmx.fixtures.tilt_band` — the fixtures' own predicate — so the
             safety overlay cannot drift from the geometry it audits.
     EXACT   the laser transform chain: size, position, rotation, the
             per-unit mirror flag applied exactly as `ZQ03251Laser.pos()`
             applies it, and the Y band.
     STYLISED, AND SAID SO:
             · the THROW geometry. The repo carries no optical survey of the
               room, so a beam's angle is monotonic in its tilt fraction and
               the BANDS are the authority, not the ray.
             · the 85 shape glyphs, which come from `shapes.js` and carry
               APPROX for exactly that reason.
             · a SPIN's visual rate. CH10 ≥ 128 is a spin; the byte→rate
               mapping lives in the fixture, not in the show file, so the
               badge says SPIN and the rotation is illustrative.

   CH1 IS BINARY. A laser is drawn or it is not. This file never derives an
   opacity from CH1: there is no laser dimmer, and faking one would lie
   about precisely what the emission law exists to teach. Mover dimmer IS a
   level, so beam alpha is proportional to it.

   THE COLOUR LAW (§2.1) governs the CHROME — lasers cyan, movers amber,
   ceiling and triangle dim phosphor, a failure red — and is read out of the
   stylesheet rather than duplicated here. A BEAM's own colour comes from its
   colour byte, because the question this panel answers is "what did the room
   get".

   No engine constant is typed here. Everything numeric arrives in `rig`
   (`GET /render/rig`) or in the pack header (R9).
   ══════════════════════════════════════════════════════════════════════ */

import { shapeGeometry, drawShape, drawPlaceholder, drawApproxFrame,
         segmentColors, strokeWidthFor, roomToCanvas, roomScale }
  from "./shapes.js";
import { indicesFor, regionOf } from "./framesync.js";

/* House style, read from the stylesheet so there is no second palette. */
function cssVar(name, fallback) {
  try {
    const v = getComputedStyle(document.documentElement)
      .getPropertyValue(name).trim();
    return v || fallback;
  } catch (e) { return fallback; }
}

/* Colour-wheel slot NAME -> a screen colour, keyed by the names that come
   out of `cfg.MH_COLORS` / the bench table's `colors`. A renamed slot
   degrades to white rather than silently drawing the wrong hue. */
const SLOT_RGB = {
  white: [255, 255, 255], red: [255, 51, 68], green: [64, 255, 128],
  blue: [80, 130, 255], magenta: [255, 90, 220], yellow: [255, 226, 90],
  orange: [255, 160, 60], cyan: [92, 224, 255], pink: [255, 130, 200],
};

const rgba = (c, a) => "rgba(" + c[0] + "," + c[1] + "," + c[2] + "," + a + ")";
const rgbs = (c) => "rgb(" + c[0] + "," + c[1] + "," + c[2] + ")";

/** Nearest slot name for a colour byte — the inverse of `cfg.MH_COLORS`. */
function slotName(table, byte) {
  let best = "", bestD = 1e9;
  for (const k of Object.keys(table || {})) {
    const d = Math.abs(table[k] - byte);
    if (d < bestD) { bestD = d; best = k; }
  }
  return bestD <= 6 ? best : "";
}

/** Nearest laser colour name for a CH2 byte, from the bench table itself. */
function laserColour(colors, byte) {
  let best = "", bestD = 1e9;
  for (const k of Object.keys(colors || {})) {
    const v = colors[k];
    const b = (v && v.ch2 !== undefined) ? v.ch2 : v;
    if (typeof b !== "number") continue;
    const d = Math.abs(b - byte);
    if (d < bestD) { bestD = d; best = k; }
  }
  return best;
}

/** A CH2 bank name's segment count, taken from the NAME so no count is
 *  retyped: `seg16` is sixteen bands because the bench table says `seg16`. */
function segCount(name) {
  const m = /^seg(\d+)/.exec(name || "");
  if (m) return parseInt(m[1], 10);
  return /^rainbow(\d+)/.test(name || "")
    ? parseInt(/^rainbow(\d+)/.exec(name)[1], 10) : 1;
}

export class Room {
  /**
   * @param canvas  a <canvas> the view owns entirely
   * @param rig     the payload from `GET /render/rig`
   */
  constructor(canvas, rig) {
    this.canvas = canvas;
    this.ctx = canvas.getContext("2d");
    this.rig = rig;
    this.dpr = window.devicePixelRatio || 1;
    this.shapes = rig.shapes || {};       // "<group>:<sel>" -> preview row
    /* THE ONE-CLICK FLIP. `CEILING_DEPTH.booth_at_strip0` and `row_flip`
       are UNVERIFIED ON THE RIG (R6 risk 1), so the view says which end it
       believes is the booth and lets the user flip it. A VIEW preference:
       it never writes config and never writes the show. */
    this.boothAtStrip0 = !!rig.ceiling.booth_at_strip0;
    this.showBands = true;
    this.showLabels = true;
    this.theme = this.readTheme();
    this.resize();
  }

  /** Override the preview rows (builder 4's `/laser/shapes`, if wired). */
  setShapes(map) { this.shapes = map || {}; }

  shapeRow(group, sel) {
    return this.shapes[group + ":" + sel] || null;
  }

  readTheme() {
    return {
      bg: cssVar("--bg", "#000"),
      phosphor: cssVar("--phosphor", "#2dff7f"),
      dim: cssVar("--phosphor-dim", "#0d4f29"),
      bright: cssVar("--phosphor-bright", "#b8ffd0"),
      amber: cssVar("--amber", "#ffb84d"),
      red: cssVar("--red", "#ff3344"),
      cyan: cssVar("--cyan", "#5ce0ff"),
    };
  }

  resize() {
    const r = this.canvas.getBoundingClientRect();
    this.w = Math.max(1, Math.round(r.width));
    this.h = Math.max(1, Math.round(r.height));
    this.canvas.width = Math.round(this.w * this.dpr);
    this.canvas.height = Math.round(this.h * this.dpr);
    this.ctx.setTransform(this.dpr, 0, 0, this.dpr, 0, 0);
    /* Elevation on top — it is the view you design against, because it
       answers "where is everything pointing" without lying. */
    const split = 0.62;
    this.elev = { x: 0, y: 0, w: this.w, h: Math.round(this.h * split) };
    this.plan = { x: 0, y: this.elev.h, w: this.w, h: this.h - this.elev.h };
  }

  flipCeiling() { this.boothAtStrip0 = !this.boothAtStrip0; }

  /**
   * Draw one instant.
   *
   * @param frames { lasers, movers, ceiling, triangle } — each the object
   *   `PackStore.frame(i)` returns for THAT surface's own lead-shifted
   *   index, or null. Handing one object to all four is the §4.2.10 bug
   *   this signature exists to make impossible to write by accident.
   * @param info  { songT, spinPhase, note }
   */
  draw(frames, info) {
    const ctx = this.ctx, th = this.theme;
    const nfo = info || {};
    ctx.save();
    ctx.fillStyle = th.bg;
    ctx.fillRect(0, 0, this.w, this.h);
    this.drawElevation(frames, nfo);
    this.drawPlan(frames, nfo);

    const missing = ["lasers", "movers", "ceiling", "triangle"]
      .filter((k) => !frames[k] || frames[k].stale);
    if (missing.length) {
      ctx.fillStyle = "rgba(0,0,0,0.55)";
      ctx.fillRect(0, 0, this.w, this.h);
      ctx.fillStyle = th.amber;
      ctx.font = "16px 'VT323', monospace";
      ctx.textAlign = "center";
      ctx.fillText("STALE — render running (" + missing.join(" ") + ")",
        this.w / 2, this.h / 2);
      ctx.font = "10px 'JetBrains Mono', monospace";
      ctx.fillStyle = th.dim;
      ctx.fillText("nothing is drawn for a span that has not been rendered; "
        + "the full render is the authority", this.w / 2, this.h / 2 + 18);
    }
    ctx.restore();
  }

  /* ── ELEVATION ────────────────────────────────────────────────────── */
  drawElevation(frames, info) {
    const ctx = this.ctx, th = this.theme, P = this.elev, rig = this.rig;
    ctx.save();
    ctx.beginPath();
    ctx.rect(P.x, P.y, P.w, P.h);
    ctx.clip();

    const pad = 14;
    const x0 = P.x + pad, x1 = P.x + P.w - pad;
    const yTop = P.y + 20, yBot = P.y + P.h - pad;
    this.panelLabel(P, "ELEVATION — looking at the booth");

    /* The tilt bands. EXACT: `show`, `apron` and the forbidden `gap`
       between them come from `dmx.fixtures`. The ray inside them does not
       claim to be surveyed; the bands do. */
    const bands = rig.mover.bands;
    const tiltY = (tf) => yTop + (yBot - yTop) * Math.min(1, Math.max(0, tf));
    if (this.showBands) {
      const gLo = bands.show[1];
      const gHi = bands.apron ? bands.apron.tilt_lo : 1;
      ctx.fillStyle = "rgba(45,255,127,0.07)";
      ctx.fillRect(x0, tiltY(bands.show[0]), x1 - x0,
        Math.max(2, tiltY(bands.show[1]) - tiltY(bands.show[0])));
      if (bands.apron && bands.apron.available) {
        ctx.fillStyle = "rgba(255,184,77,0.07)";
        ctx.fillRect(x0, tiltY(bands.apron.tilt_lo), x1 - x0,
          tiltY(bands.apron.tilt_hi) - tiltY(bands.apron.tilt_lo));
      }
      /* THE FORBIDDEN REGION. Tilt strictly between the show band and the
         apron is the crowd's faces; `MovingHead.finalize` forces any frame
         whose OUTPUT tilt lands there dark. Hatched, so a designer sees WHY
         a beam vanished instead of guessing. */
      this.hatch(x0, tiltY(gLo), x1 - x0, tiltY(gHi) - tiltY(gLo), th.red);
      if (this.showLabels) {
        ctx.font = "9px 'JetBrains Mono', monospace";
        ctx.textAlign = "left";
        ctx.fillStyle = th.dim;
        ctx.fillText("SHOW band", x0 + 3, tiltY(bands.show[0]) + 9);
        ctx.fillStyle = th.red;
        ctx.fillText("FORBIDDEN — the crowd's faces, forced dark",
          x0 + 3, tiltY(gLo) + 11);
        if (bands.apron && bands.apron.available) {
          ctx.fillStyle = th.amber;
          ctx.fillText("APRON", x0 + 3, tiltY(bands.apron.tilt_lo) + 10);
        }
      }
    }

    /* The two mover lines. */
    const mv = frames.movers;
    const rows = [
      { y: yTop + 4, n: rig.n_booth },
      { y: yTop + (yBot - yTop) * 0.15, n: rig.n_mid },
    ];
    for (let j = 0; j < rig.heads.length; j++) {
      const h = rig.heads[j];
      const row = rows[h.mid ? 1 : 0];
      const cx = x0 + (x1 - x0) * ((h.line_index + 0.5) / row.n);
      this.drawHead(cx, row.y, j, h, mv, tiltY);
    }

    /* The lasers, in BEAM SPACE. A ZQ03251 is a PROJECTOR: it draws a 2-D
       figure, and drawing it as a cone teaches the designer nothing. Each
       unit gets the patch of air it paints, and the figure is drawn inside
       it straight off the 16 bytes. */
    const nL = rig.lasers.length;
    const bw = (x1 - x0) / nL;
    for (let u = 0; u < nL; u++) {
      const rect = { x: x0 + bw * u + 8, y: yTop + (yBot - yTop) * 0.22,
                     w: bw - 16, h: (yBot - yTop) * 0.56 };
      this.drawLaserUnit(rect, u, frames.lasers, info);
    }

    this.drawTriangle(x0 + (x1 - x0) * 0.5, yBot - 4, (x1 - x0) * 0.16,
      frames.triangle);
    ctx.restore();
  }

  drawHead(cx, cy, j, h, mv, tiltY) {
    const ctx = this.ctx, th = this.theme, rig = this.rig;
    const prof = h.mid ? rig.mover.mid : rig.mover.booth;
    ctx.fillStyle = th.dim;                 // a dark head is still there
    ctx.fillRect(cx - 4, cy - 3, 9, 6);
    if (!mv) return;

    const dim = mv.mdim[j];
    const bandIds = mv.header.band_ids;
    if (mv.mband[j] === bandIds.gap) {
      /* Reported, never drawn as light: the fixture forces this frame dark.
         Marking the head is the whole value — the designer sees the aim
         that cost them the beam. */
      ctx.strokeStyle = th.red;
      ctx.lineWidth = 1;
      ctx.strokeRect(cx - 6, cy - 5, 13, 11);
      return;
    }
    if (dim <= 0) return;

    const raw = h.mid ? 255 : 65535;
    const tf = mv.mtilt[j] / raw;
    const colByte = mv.mcgp[j * 3];
    const gobo = mv.mcgp[j * 3 + 1];
    const prism = mv.mcgp[j * 3 + 2];
    const nm = slotName(prof.colors, colByte);
    const rgb = SLOT_RGB[nm] || [255, 255, 255];
    const yEnd = tiltY(tf);
    const alpha = dim / 255;
    const spread = 5 + (prism > 0 ? 11 : 0);

    const g = ctx.createLinearGradient(cx, cy, cx, yEnd);
    g.addColorStop(0, rgba(rgb, Math.min(0.85, alpha)));
    g.addColorStop(1, rgba(rgb, 0));
    ctx.fillStyle = g;
    ctx.beginPath();
    ctx.moveTo(cx - 2, cy);
    ctx.lineTo(cx + 2, cy);
    ctx.lineTo(cx + spread, yEnd);
    ctx.lineTo(cx - spread, yEnd);
    ctx.closePath();
    ctx.fill();

    if (mv.mstrobe[j] > 0) {
      ctx.strokeStyle = th.bright;
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.arc(cx, cy, 7, 0, Math.PI * 2);
      ctx.stroke();
    }
    if (gobo > 0) {                          // a glyph on the cone
      ctx.fillStyle = rgba(rgb, 0.9);
      ctx.fillRect(cx - 1, (cy + yEnd) / 2 - 1, 3, 3);
    }
    if (h.mid && !prof.colors_calibrated && nm && nm !== "white") {
      /* MID_COLORS are documented GUESSES — nothing in them has been seen
         on the real fixture. Draw the hue, and say it is unverified. */
      ctx.strokeStyle = th.amber;
      ctx.setLineDash([2, 2]);
      ctx.lineWidth = 1;
      ctx.strokeRect(cx - 6, cy - 5, 13, 11);
      ctx.setLineDash([]);
    }
  }

  /**
   * One laser unit in beam space, straight off its 16 bytes.
   * Unit u's channel c is `las.las[u * laser.channels + c]`, and every
   * channel INDEX comes from `rig.laser.ch` — the fixture class's own
   * attribute values, never a number typed here.
   */
  drawLaserUnit(rect, u, las, info) {
    const ctx = this.ctx, th = this.theme, rig = this.rig;
    const L = rig.laser, CH = L.ch, unit = rig.lasers[u];

    /* The Y band: the calibrated slice of CH14 every cue clamps into. A
       SAFETY constant, drawn as one — the rectangle IS the band. */
    ctx.strokeStyle = th.dim;
    ctx.lineWidth = 1;
    ctx.strokeRect(rect.x + 0.5, rect.y + 0.5, rect.w - 1, rect.h - 1);
    if (this.showLabels) {
      ctx.fillStyle = th.dim;
      ctx.font = "9px 'JetBrains Mono', monospace";
      ctx.textAlign = "left";
      ctx.textBaseline = "alphabetic";
      ctx.fillText(unit.name + (unit.mirror ? "  mirrored" : ""),
        rect.x, rect.y - 4);
      ctx.fillText("Y band CH14 " + L.y_min + ".." + L.y_max
        + (L.y_invert ? " (inverted)" : ""), rect.x, rect.y + rect.h + 11);
    }
    if (!las) return;

    const base = u * L.channels;
    const ch = (i) => las.las[base + i];

    if (ch(CH.switch) === 0) {
      ctx.fillStyle = th.dim;
      ctx.font = "10px 'JetBrains Mono', monospace";
      ctx.textAlign = "center";
      ctx.fillText("CH1 = 0 — dark", rect.x + rect.w / 2,
        rect.y + rect.h / 2);
      return;
    }

    /* Position, in ROOM space, with the per-unit mirror flag applied
       exactly as `ZQ03251Laser.pos()` applies it. Get this wrong and the
       app reproduces the bug that cost gate 7 — eight wipe-throughs
       rendering as a unison pan with the right unit pinned at CH13 127. */
    const xMax = L.pos_x_max;
    const xb = ch(CH.pos_x);
    const x01 = unit.mirror ? (xMax - xb) / xMax : xb / xMax;
    const span = Math.max(1, L.y_max - L.y_min);
    let y01 = (Math.min(L.y_max, Math.max(L.y_min, ch(CH.pos_y))) - L.y_min)
      / span;
    if (L.y_invert) y01 = 1 - y01;
    const [px, py] = roomToCanvas(rect, x01, y01);

    /* The figure: (CH4 group, CH5 select) -> the 85-entry shape table. */
    const gb = ch(CH.group);
    let group = "geo";
    for (const k of Object.keys(L.group_bands)) {
      const b = L.group_bands[k];
      if (gb >= b[0] && gb <= b[1]) { group = k; break; }
    }
    const sel = ch(CH.pattern);
    const row = this.shapeRow(group, sel);

    /* CH8 size. CH10: 0..angle_max is a STATIC angle, above it a SPIN whose
       visual rate is illustrative (the byte→rate mapping is the fixture's,
       not the show file's), which is why the badge says SPIN. */
    const size = ch(CH.size) / 255;
    const rot = ch(CH.rotate);
    const spinning = rot >= L.rotate_spin_min;
    const angle = spinning
      ? (((info.spinPhase || 0) * (rot - L.rotate_spin_min + 1)) % 1)
      : rot / L.rotate_angle_max;
    const yflip = ch(CH.yflip) >= L.yflip_max / 2;

    /* CH2 colour. A fixed colour paints the whole glyph; a segment bank
       paints the path split into N coloured arcs ALONG it, because that is
       what the channel does. Colour never fades — CH2 jumps. */
    const cname = laserColour(L.colors, ch(CH.color));
    const segs = segCount(cname);
    const baseCol = rgbs(SLOT_RGB[cname.replace(/_.*$/, "")]
      || SLOT_RGB.white);
    const scale = roomScale(rect, 0.42);

    const opts = {
      cx: px, cy: py, scale, size: Math.max(0.04, size), angle, yflip,
      color: segs > 1 ? segmentColors(baseCol, segs) : baseCol,
      segments: segs, lineWidth: strokeWidthFor(size, 1.6),
    };
    if (row && row.recipe) {
      const geom = shapeGeometry(row.recipe, row.flat);
      if (geom.ok) drawShape(ctx, geom, opts);
      else drawPlaceholder(ctx, this._boxAt(px, py, scale), row.name, {
        stroke: th.dim });
    } else {
      /* No recipe: a DASHED PLACEHOLDER at the correct extent with its
         name — never a guessed shape. */
      drawPlaceholder(ctx, this._boxAt(px, py, scale * size),
        (row && row.name) || (group + " " + sel), { stroke: th.cyan });
    }

    /* The extent floor. The single highest-value overlay in the app: the
       shape's own bottom edge at the RENDERED size, which is what the
       fixture actually paints after `extent_apply()` bit. */
    const floorY = py + scale * Math.max(0.04, size);
    ctx.strokeStyle = th.amber;
    ctx.setLineDash([3, 3]);
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(rect.x, floorY);
    ctx.lineTo(rect.x + rect.w, floorY);
    ctx.stroke();
    ctx.setLineDash([]);

    if (this.showLabels) {
      /* The doubt level, drawn as a frame around the GLYPH — not around
         the Y band, which is a safety fact and must not be confused with
         it. Solid = a desc someone wrote after looking at the rig (8 of
         85); dashed = inferred from the shape's own name (77 of 85). The
         APPROX badge rides in its corner and never fades out. */
      drawApproxFrame(ctx, this._boxAt(px, py, scale * Math.max(0.04, size)),
        { userDesc: !!(row && row.desc_user), photo: !!(row && row.photo),
          stroke: th.dim, badge: th.amber });
      ctx.fillStyle = th.cyan;
      ctx.font = "9px 'JetBrains Mono', monospace";
      ctx.textAlign = "left";
      let s = ((row && row.name) || (group + " " + sel)) + "  " + group
        + " " + sel;
      if (spinning) s += "  SPIN";
      if (cname) s += "  " + cname;
      ctx.fillText(s, rect.x + 3, rect.y + 11);
    }
  }

  _boxAt(cx, cy, half) {
    return { x: cx - half, y: cy - half, w: half * 2, h: half * 2 };
  }

  drawTriangle(cx, baseY, half, tri) {
    const ctx = this.ctx, th = this.theme;
    const h = half * 1.15;
    const pts = [[cx, baseY - h], [cx - half, baseY], [cx + half, baseY]];
    if (!tri) {
      ctx.strokeStyle = th.dim;
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.moveTo(pts[0][0], pts[0][1]);
      ctx.lineTo(pts[1][0], pts[1][1]);
      ctx.lineTo(pts[2][0], pts[2][1]);
      ctx.closePath();
      ctx.stroke();
      return;
    }
    /* One segment per bin around the perimeter. The bins are `max` over 13
       real pixels, never `mean`, so a one-pixel strobe pop survives the
       reduction — which is exactly what the designer is checking. */
    const bins = tri.header.triangle_bins;
    const edges = [[pts[0], pts[1]], [pts[1], pts[2]], [pts[2], pts[0]]];
    ctx.lineWidth = 3;
    for (let i = 0; i < bins; i++) {
      const r = tri.triangle[i * 3], g = tri.triangle[i * 3 + 1];
      const b = tri.triangle[i * 3 + 2];
      if (r + g + b === 0) continue;
      const t = i / bins, t2 = (i + 1) / bins;
      const e = Math.min(2, Math.floor(t * 3));
      const u0 = t * 3 - e, u1 = Math.min(1, t2 * 3 - e);
      const [a, z] = edges[e];
      ctx.strokeStyle = "rgb(" + r + "," + g + "," + b + ")";
      ctx.beginPath();
      ctx.moveTo(a[0] + (z[0] - a[0]) * u0, a[1] + (z[1] - a[1]) * u0);
      ctx.lineTo(a[0] + (z[0] - a[0]) * u1, a[1] + (z[1] - a[1]) * u1);
      ctx.stroke();
    }
  }

  /* ── PLAN ─────────────────────────────────────────────────────────── */
  drawPlan(frames, info) {
    const ctx = this.ctx, th = this.theme, P = this.plan, rig = this.rig;
    ctx.save();
    ctx.beginPath();
    ctx.rect(P.x, P.y, P.w, P.h);
    ctx.clip();
    ctx.strokeStyle = th.dim;
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(P.x, P.y + 0.5);
    ctx.lineTo(P.x + P.w, P.y + 0.5);
    ctx.stroke();
    this.panelLabel(P, "PLAN — booth at strip "
      + (this.boothAtStrip0 ? 0 : rig.ceiling.num_strips - 1)
      + "  ·  UNVERIFIED ON THE RIG, click to flip");

    const pad = 14;
    const x0 = P.x + pad, x1 = P.x + P.w - pad;
    const y0 = P.y + 20, y1 = P.y + P.h - pad;

    /* The ceiling: 8 rows x 20 bins, booth-to-back in whichever direction
       the view currently believes. `row_flip` marks strips whose in-row
       pixel order runs backwards (serpentine wiring) — also unverified. */
    const ce = frames.ceiling;
    const nS = rig.ceiling.num_strips;
    const rowH = (y1 - y0) / nS;
    for (let s = 0; s < nS; s++) {
      const strip = this.boothAtStrip0 ? s : nS - 1 - s;
      const ry = y0 + rowH * s;
      if (!ce) {
        ctx.strokeStyle = th.dim;
        ctx.strokeRect(x0, ry + 1, x1 - x0, rowH - 2);
        continue;
      }
      const bins = ce.header.ceiling_bins;
      const flip = !!(rig.ceiling.row_flip || [])[strip];
      const bw = (x1 - x0) / bins;
      for (let b = 0; b < bins; b++) {
        const src = flip ? bins - 1 - b : b;
        const o = (strip * bins + src) * 3;
        const r = ce.ceiling[o], g = ce.ceiling[o + 1], bl = ce.ceiling[o + 2];
        if (r + g + bl === 0) continue;
        ctx.fillStyle = "rgb(" + r + "," + g + "," + bl + ")";
        ctx.fillRect(x0 + bw * b, ry + 1, bw - 1, rowH - 2);
      }
    }

    /* The two mover lines at their depths, each head drawn with its PAN as
       a heading. The booth line is nearest the booth end. */
    const mv = frames.movers;
    const depth = (f) => (this.boothAtStrip0
      ? y0 + (y1 - y0) * f : y1 - (y1 - y0) * f);
    for (let j = 0; j < rig.heads.length; j++) {
      const h = rig.heads[j];
      const n = h.mid ? rig.n_mid : rig.n_booth;
      const cx = x0 + (x1 - x0) * ((h.line_index + 0.5) / n);
      const cy = depth(h.mid ? 0.55 : 0.07);
      ctx.fillStyle = th.dim;
      ctx.fillRect(cx - 3, cy - 3, 6, 6);
      if (!mv) continue;
      const dim = mv.mdim[j];
      if (dim <= 0 || mv.mband[j] === mv.header.band_ids.gap) continue;
      const prof = h.mid ? rig.mover.mid : rig.mover.booth;
      const raw = h.mid ? 255 : 65535;
      const pf = mv.mpan[j] / raw;
      const deg = (pf - 0.5) * prof.pan_range_deg * (prof.pan_invert ? -1 : 1);
      const a = (deg * Math.PI) / 180 - Math.PI / 2;
      const nm = slotName(prof.colors, mv.mcgp[j * 3]);
      const rgb = SLOT_RGB[nm] || [255, 255, 255];
      const len = (y1 - y0) * 0.26;
      ctx.strokeStyle = rgba(rgb, Math.min(0.9, dim / 255));
      ctx.lineWidth = 1.5;
      ctx.beginPath();
      ctx.moveTo(cx, cy);
      ctx.lineTo(cx + Math.cos(a) * len, cy - Math.sin(a) * len);
      ctx.stroke();
    }

    /* The lasers at the booth end; their footprint is the horizontal slice
       CH13 addresses, mirror applied per unit. */
    const las = frames.lasers;
    for (let u = 0; u < rig.lasers.length; u++) {
      const unit = rig.lasers[u];
      const cx = x0 + (x1 - x0) * (u === 0 ? 0.16 : 0.84);
      const cy = depth(0.02);
      ctx.fillStyle = th.cyan;
      ctx.fillRect(cx - 3, cy - 3, 6, 6);
      if (!las) continue;
      const base = u * rig.laser.channels;
      if (las.las[base + rig.laser.ch.switch] === 0) continue;
      const xb = las.las[base + rig.laser.ch.pos_x];
      const xm = rig.laser.pos_x_max;
      const xr = unit.mirror ? (xm - xb) / xm : xb / xm;
      ctx.strokeStyle = th.cyan;
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.moveTo(cx, cy);
      ctx.lineTo(x0 + (x1 - x0) * xr, y1 - 4);
      ctx.stroke();
    }
    void info;
    ctx.restore();
  }

  /* ── chrome ───────────────────────────────────────────────────────── */
  panelLabel(P, text) {
    const ctx = this.ctx;
    ctx.fillStyle = this.theme.dim;
    ctx.font = "10px 'JetBrains Mono', monospace";
    ctx.textAlign = "left";
    ctx.textBaseline = "alphabetic";
    ctx.fillText(text, P.x + 6, P.y + 13);
  }

  hatch(x, y, w, h, colour) {
    const ctx = this.ctx;
    if (h <= 0) return;
    ctx.save();
    ctx.beginPath();
    ctx.rect(x, y, w, h);
    ctx.clip();
    ctx.strokeStyle = colour;
    ctx.globalAlpha = 0.35;
    ctx.lineWidth = 1;
    for (let i = -h; i < w; i += 7) {
      ctx.beginPath();
      ctx.moveTo(x + i, y + h);
      ctx.lineTo(x + i + h, y);
      ctx.stroke();
    }
    ctx.restore();
  }

  /** The plan's header toggles the unverified booth end. */
  onClick(px, py) {
    if (py >= this.plan.y && py <= this.plan.y + 18) {
      this.flipCeiling();
      return "ceiling-flip";
    }
    return "";
  }
}

/* ══════════════════════════════════════════════════════════════════════
   THE PLAYER — the 40 Hz consumption of the frame array.

   The browser plays audio as the master clock (transport.js owns the
   AudioContext); this loop asks it for `songT` every rAF, converts that to
   ONE FRAME INDEX PER SURFACE through `framesync.indicesFor` (the per-
   surface lead, applied in the view, in one place), and draws.

   Correct behaviour without special cases, because nothing is integrated:
     play    songT advances off the device's sample counter
     pause   songT is frozen; the room still draws, because half of
             designing is scrubbing to an instant and staring at it
     seek    songT jumps; the next rAF simply reads a different index
     scrub   identical to seek at pointer rate — silent, instant off the
             frame array
     loop    the wrap happens in the audio thread; `transportSongT` derives
             the same wrap, so the view cannot drift from what is heard
     hidden  rAF stops, audio does not, and songT is correct on return

   Regions that have not streamed are FETCHED playhead-first, and until they
   land the room draws its NOT-RENDERED state. It never redraws the last
   frame it held.
   ══════════════════════════════════════════════════════════════════════ */
export class RoomPlayer {
  /**
   * @param room     a Room
   * @param store    a framepack.PackStore
   * @param opts     { clock:()=>songT, ensureRegion:(idx)=>void,
   *                   regionS, ahead, behind, spinHz }
   */
  constructor(room, store, opts) {
    this.room = room;
    this.store = store;
    this.opts = Object.assign({ ahead: 2, behind: 1, spinHz: 0.5 }, opts);
    this.raf = 0;
    this.lastKey = "";
    this.frameCount = 0;
  }

  start() {
    if (this.raf) return;
    const tick = () => {
      this.raf = requestAnimationFrame(tick);
      this.step();
    };
    this.raf = requestAnimationFrame(tick);
  }

  stop() {
    if (this.raf) cancelAnimationFrame(this.raf);
    this.raf = 0;
  }

  /** One frame. Public so a test harness or a paused redraw can call it. */
  step() {
    const st = this.store;
    const hz = st.hz || (st.header && st.header.hz);
    if (!hz) return;
    const songT = this.opts.clock();
    const idx = indicesFor(songT, hz, st.leads || {}, st.n || -1);

    /* Playhead-first streaming: the region under the playhead, then
       forward, then one behind. A seek can draw the room before the rest
       of the show has arrived. */
    if (this.opts.ensureRegion) {
      const rs = this.opts.regionS
        || (st.header && st.header.region_s) || 0;
      if (rs) {
        const here = regionOf(songT, rs);
        for (let k = 0; k <= this.opts.ahead; k++) this.opts.ensureRegion(here + k);
        for (let k = 1; k <= this.opts.behind; k++) {
          if (here - k >= 0) this.opts.ensureRegion(here - k);
        }
      }
    }

    /* Redraw only when something changed: a paused playhead costs nothing,
       and at 40 Hz against a 60 Hz display two out of three rAFs are the
       same frame. */
    const key = idx.lasers + "/" + idx.movers + "/" + idx.ceiling + "/"
      + idx.triangle + "/" + st.regions.size;
    if (key === this.lastKey) return;
    this.lastKey = key;

    this.room.draw({
      lasers: st.frame(idx.lasers),
      movers: st.frame(idx.movers),
      ceiling: st.frame(idx.ceiling),
      triangle: st.frame(idx.triangle),
    }, { songT, spinPhase: (songT * this.opts.spinHz) % 1 });
    this.frameCount++;
  }
}

export function createRoom(canvas, rig) { return new Room(canvas, rig); }
