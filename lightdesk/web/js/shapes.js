/* ══════════════════════════════════════════════════════════════════════
   shapes.js — THE SHARED SHAPE-DRAWING MODULE.
   docs/design/LIGHTDESK.md §6.2 · RD-laser-designer.md §4.2, §4.2.1.

   Two consumers, one module, and that is deliberate (§6.9 rule 3: "glyph
   source and transform chain stay separate modules"): the shape BROWSER
   (palette.js) and the beam-space canvas (beamspace.js) draw the glyph
   here, and so does the ROOM VIEW (room.js) — the same 85 approximations,
   the same transform chain, the same APPROX badge, so the two pictures can
   never disagree about what a `saw_wheel` looks like.

   WHAT THIS MODULE IS
     A pure geometry generator + a 2D-canvas painter. It takes a RECIPE
     (an array out of `dmx/laser_preview.json`, served by the backend) and
     returns polylines and dots inside a unit box, x ∈ [-1,+1],
     y ∈ [-1,+1], centre (0,0), y UP.

   WHAT THIS MODULE IS NOT
     It is not a picture of the fixture's output, and it never computes a
     cap, a class or a byte. Seventy-seven of the eighty-five descriptions
     were inferred from the shape's own NAME; eight were written by someone
     looking at light on a wall. Hence:
       · every glyph that is not a photo carries APPROX, permanently;
       · a user-observed desc gets a SOLID frame, an inferred one a DASHED
         frame (`drawApproxFrame`);
       · a recipe the file does not carry renders as a DASHED PLACEHOLDER
         at the correct extent with its name — never as a guessed shape
         (`drawPlaceholder`).

   THE TRANSFORM CHAIN IS REAL EVEN WHEN THE GLYPH IS NOT (rule 4):
   `size` scales about the centre, `angle` rotates about the centre,
   `yflip` mirrors in the horizontal axis, `x`/`y` translate in room space.
   The rendered size and y come from `dmx.laser.preview_extent()` over the
   wire — this module draws whatever number it is handed and computes none
   of them.

   BRIGHTNESS IS NOT A VARIABLE (rule 7). CH1 is binary. There is no
   opacity ramp and no dimmer here: apparent brightness is stroke width
   (`strokeWidthFor`, ∝ 1/size), white being brightest, and a segment bank
   drawn as N coloured arcs ALONG the path. `alpha` exists for ONE thing —
   ghost trails of past frames — and is documented as such at its use site.
   ══════════════════════════════════════════════════════════════════════ */

/** The nine generators of RD §4.2. A recipe's head is one of these. */
export const GENERATORS = ["fan", "bar", "dotrow", "ring", "arc", "poly",
  "radial", "spiral", "special"];

/** The nine visual families — a BROWSING taxonomy, and the third one.
 *  It is allowed to disagree with the safety class and the chop family;
 *  where it does, the tile says so (the backend computes `disagree`). */
export const VISUAL_FAMILIES = ["FAN", "BAR", "DOTROW", "RING", "ARC",
  "POLY", "RADIAL", "CROSS", "SPECIAL"];

const TAU = Math.PI * 2;
const DEG = Math.PI / 180;
const RING_STEPS = 96;          // path resolution, a drawing choice only
const _cache = new Map();

/* ── tiny helpers ──────────────────────────────────────────────────── */
const num = (v, d) => (typeof v === "number" && isFinite(v) ? v : d);
const isArr = Array.isArray;
const head = (v) => (isArr(v) ? String(v[0]) : String(v));
const arg = (v, i, d) => (isArr(v) ? num(v[i], d) : d);

function ellipsePath(rx, ry, mod, steps) {
  const pts = [];
  const n = steps || RING_STEPS;
  for (let i = 0; i <= n; i++) {
    const a = (i / n) * TAU;
    let r = 1;
    if (mod) {
      const kind = head(mod), k = arg(mod, 1, 1), amp = arg(mod, 2, 0);
      if (kind === "wave") r += amp * Math.sin(a * k);
      else if (kind === "saw") r += amp * ((a * k / TAU) % 1);
      else if (kind === "spike") r += amp * (Math.abs(((a * k / TAU) % 1) - 0.5) > 0.25 ? 1 : 0);
    }
    pts.push([Math.cos(a) * rx * r, Math.sin(a) * ry * r]);
  }
  return pts;
}

function resample(path, n) {
  const out = [];
  for (let i = 0; i < n; i++) {
    const f = (i / n) * (path.length - 1);
    out.push(path[Math.round(f)]);
  }
  return out;
}

/** Break one polyline into `n` dashes with a gap between them. */
function dashPath(path, n, duty) {
  const out = [];
  const d = num(duty, 0.62);
  const seg = Math.max(1, Math.floor((path.length - 1) / n));
  for (let i = 0; i < n; i++) {
    const a = i * seg;
    const b = Math.min(path.length - 1, a + Math.max(1, Math.round(seg * d)));
    out.push(path.slice(a, b + 1));
  }
  return out;
}

function polyPoints(n, r, phaseDeg) {
  const pts = [];
  const ph = num(phaseDeg, 0) * DEG - Math.PI / 2;
  for (let i = 0; i < n; i++) {
    const a = ph + (i / n) * TAU;
    pts.push([Math.cos(a) * r, Math.sin(a) * r]);
  }
  return pts;
}

function closed(pts) { return pts.concat([pts[0]]); }

const emptyGeom = (gen) => ({ gen, polylines: [], dots: [], flat: false });

/* ══════════════════════════════════════════════════════════════════════
   1. THE NINE GENERATORS
   Each returns {polylines: [[[x,y],…],…], dots: [[x,y],…]} in the unit box.
   ══════════════════════════════════════════════════════════════════════ */
const GEN = {

  /* n rays from a virtual apex above the box down to a baseline of n
     points spaced across [-spread, +spread] at y = 0, clipped to the box.
     `dash` breaks each ray into k segments. The FAN family is drawn flat:
     the baseline IS the shape, and the rays are how it arrives. */
  fan(rec) {
    const n = Math.max(1, Math.round(arg(rec, 1, 10)));
    const spread = arg(rec, 2, 0.85);
    const dash = Math.max(1, Math.round(arg(rec, 3, 1)));
    const o = (isArr(rec) && typeof rec[rec.length - 1] === "object")
      ? rec[rec.length - 1] : {};
    const clusters = Math.max(1, Math.round(num(o.clusters, 1)));
    const gap = num(o.gap, spread);
    const apexY = 1.6;
    const out = [];
    for (let c = 0; c < clusters; c++) {
      const off = clusters === 1 ? 0
        : (-gap / 2) + gap * (c / (clusters - 1));
      const half = clusters === 1 ? spread : spread / clusters;
      for (let i = 0; i < n; i++) {
        const f = n === 1 ? 0 : (i / (n - 1)) * 2 - 1;
        const bx = off + f * half;
        // clip the apex ray to the top of the box
        const t0 = (apexY - 1) / apexY;
        const ax = bx * t0, ay = 1;
        if (dash <= 1) { out.push([[ax, ay], [bx, 0]]); continue; }
        for (let d = 0; d < dash; d++) {
          const u0 = d / dash, u1 = u0 + (1 / dash) * 0.62;
          out.push([
            [ax + (bx - ax) * u0, ay + (0 - ay) * u0],
            [ax + (bx - ax) * u1, ay + (0 - ay) * u1]]);
        }
      }
    }
    return { polylines: out, dots: [] };
  },

  /* horizontal segment(s) on y = 0, or two rows offset ±0.25. */
  bar(rec) {
    const len = arg(rec, 1, 1);
    const style = isArr(rec) ? rec[2] : "solid";
    const rows = Math.max(1, Math.round(arg(rec, 3, 1)));
    const out = [], dots = [];
    const ys = rows === 1 ? [0] : [0.25, -0.25];
    for (const y of ys) {
      const line = [[-len, y], [len, y]];
      const kind = head(style);
      if (kind === "dashed") {
        const n = Math.max(1, Math.round(arg(style, 1, 9)));
        for (let i = 0; i < n; i++) {
          const a = -len + (2 * len) * (i / n);
          out.push([[a, y], [a + (2 * len / n) * 0.62, y]]);
        }
      } else if (kind === "endpoints") {
        out.push(line); dots.push([-len, y], [len, y]);
      } else if (kind === "squares") {
        const n = Math.max(1, Math.round(arg(style, 1, 7)));
        const w = (2 * len / n) * 0.62, h = w;
        for (let i = 0; i < n; i++) {
          const cx = -len + (2 * len) * ((i + 0.5) / n);
          out.push(closed([[cx - w / 2, y - h / 2], [cx + w / 2, y - h / 2],
            [cx + w / 2, y + h / 2], [cx - w / 2, y + h / 2]]));
        }
      } else if (kind === "rect") {
        const h = arg(style, 1, 0.14);
        out.push(closed([[-len, y - h], [len, y - h], [len, y + h],
          [-len, y + h]]));
      } else if (kind === "frame") {
        out.push(closed([[-len, y - len / 2], [len, y - len / 2],
          [len, y + len / 2], [-len, y + len / 2]]));
      } else {
        out.push(line);
      }
    }
    return { polylines: out, dots };
  },

  /* n points evenly across [-spread, +spread] at y = 0. */
  dotrow(rec) {
    const n = Math.max(1, Math.round(arg(rec, 1, 8)));
    const spread = arg(rec, 2, 0.9);
    const dots = [];
    for (let i = 0; i < n; i++) {
      const f = n === 1 ? 0 : (i / (n - 1)) * 2 - 1;
      dots.push([f * spread, 0]);
    }
    return { polylines: [], dots };
  },

  /* ellipse, optionally modulated, in five styles. */
  ring(rec) {
    const rx = arg(rec, 1, 1), ry = arg(rec, 2, 0.55);
    const mod = isArr(rec) ? rec[3] : "none";
    const style = isArr(rec) ? rec[4] : "solid";
    const o = (isArr(rec) && typeof rec[rec.length - 1] === "object")
      ? rec[rec.length - 1] : {};
    const rings = Math.max(1, Math.round(num(o.rings, 1)));
    const inner = num(o.inner, 0.55);
    const out = [], dots = [];
    for (let r = 0; r < rings; r++) {
      const k = r === 0 ? 1 : inner;
      const path = ellipsePath(rx * k, ry * k,
        head(mod) === "none" ? null : mod);
      const kind = head(style);
      if (kind === "dashed") {
        for (const d of dashPath(path, Math.max(1, arg(style, 1, 16)))) {
          out.push(d);
        }
      } else if (kind === "dotted") {
        for (const p of resample(path, Math.max(1, arg(style, 1, 16)))) {
          dots.push(p);
        }
      } else if (kind === "segmented") {
        const n = Math.max(1, Math.round(arg(style, 1, 4)));
        const gapF = arg(style, 2, 0.18);
        for (const d of dashPath(path, n, 1 - gapF)) out.push(d);
      } else if (kind === "points") {
        out.push(path);
        for (const p of resample(path, Math.max(1, arg(style, 1, 8)))) {
          dots.push(p);
        }
      } else {
        out.push(path);
      }
    }
    return { polylines: out, dots };
  },

  /* an arc, optionally with vertical legs (the arch). */
  arc(rec) {
    const rx = arg(rec, 1, 1), ry = arg(rec, 2, 0.7);
    const a0 = arg(rec, 3, 0), a1 = arg(rec, 4, 180);
    const style = isArr(rec) ? rec[5] : "solid";
    const legs = isArr(rec) ? Boolean(rec[6]) : false;
    const o = (isArr(rec) && typeof rec[rec.length - 1] === "object")
      ? rec[rec.length - 1] : {};
    const copies = Math.max(1, Math.round(num(o.copies, 1)));
    const scale = num(o.scale, 1), dx = num(o.dx, 0);
    const out = [], dots = [];
    for (let c = 0; c < copies; c++) {
      const off = copies === 1 ? 0 : (-dx + (2 * dx) * (c / (copies - 1)));
      const k = copies === 1 ? 1 : scale;
      const path = [];
      const n = RING_STEPS;
      for (let i = 0; i <= n; i++) {
        const a = (a0 + (a1 - a0) * (i / n)) * DEG;
        path.push([off + Math.cos(a) * rx * k, Math.sin(a) * ry * k]);
      }
      const kind = head(style);
      if (kind === "dashed") {
        for (const d of dashPath(path, Math.max(1, arg(style, 1, 9)))) {
          out.push(d);
        }
      } else if (kind === "dotted") {
        for (const p of resample(path, Math.max(1, arg(style, 1, 9)))) {
          dots.push(p);
        }
      } else if (kind === "endpoints") {
        out.push(path); dots.push(path[0], path[path.length - 1]);
      } else {
        out.push(path);
      }
      if (legs) {
        const foot = -ry * k;
        out.push([path[0], [path[0][0], foot]]);
        const last = path[path.length - 1];
        out.push([last, [last[0], foot]]);
      }
    }
    return { polylines: out, dots };
  },

  /* a regular n-gon, in the three styles the CH4 group implies:
     geo = outline, edge = outline + a filled dot at every vertex,
     dots = the vertices only, or the outline sampled into dots. */
  poly(rec) {
    const n = Math.max(3, Math.round(arg(rec, 1, 3)));
    const r = arg(rec, 2, 0.85);
    const phase = arg(rec, 3, 0);
    const style = isArr(rec) ? rec[4] : "outline";
    const pts = polyPoints(n, r, phase);
    const kind = head(style);
    if (kind === "vertices") return { polylines: [closed(pts)], dots: pts };
    if (kind === "dots_only") return { polylines: [], dots: pts };
    if (kind === "dotted") {
      const want = Math.max(n, Math.round(arg(style, 1, 12)));
      const dots = [];
      for (let i = 0; i < want; i++) {
        const f = (i / want) * n;
        const a = pts[Math.floor(f) % n], b = pts[(Math.floor(f) + 1) % n];
        const u = f - Math.floor(f);
        dots.push([a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u]);
      }
      return { polylines: [], dots };
    }
    return { polylines: [closed(pts)], dots: [] };
  },

  /* petals, blades, arms, clock hands, or a ring of a sub-shape. */
  radial(rec) {
    const n = Math.max(1, Math.round(arg(rec, 1, 5)));
    const kindRaw = isArr(rec) ? rec[2] : "arm";
    const r = arg(rec, 3, 0.85);
    const o = (isArr(rec) && typeof rec[rec.length - 1] === "object")
      ? rec[rec.length - 1] : {};
    const phase = num(o.phase, 0) * DEG;
    const out = [], dots = [];
    const kind = head(kindRaw);
    if (kind === "ring_of") {
      const sub = String(isArr(kindRaw) ? kindRaw[1] : "triangle");
      const sides = sub === "triangle" ? 3 : (sub === "square" ? 4 : 5);
      const rr = r / (n / Math.PI);
      for (let i = 0; i < n; i++) {
        const a = phase + (i / n) * TAU;
        const cx = Math.cos(a) * r, cy = Math.sin(a) * r;
        out.push(closed(polyPoints(sides, rr, 0)
          .map((p) => [p[0] + cx, p[1] + cy])));
      }
      return { polylines: out, dots };
    }
    for (let i = 0; i < n; i++) {
      const a = phase + (i / n) * TAU - Math.PI / 2;
      const tip = [Math.cos(a) * r, Math.sin(a) * r];
      if (kind === "petal") {
        const w = r / 3;
        const l = [Math.cos(a - 0.35) * w, Math.sin(a - 0.35) * w];
        const rgt = [Math.cos(a + 0.35) * w, Math.sin(a + 0.35) * w];
        out.push([[0, 0], l, tip, rgt, [0, 0]]);
      } else if (kind === "blade") {
        const straight = Boolean(o.straight);
        if (straight) {
          const w = r / 8;
          const s = [Math.cos(a + Math.PI / 2) * w,
            Math.sin(a + Math.PI / 2) * w];
          out.push(closed([[s[0], s[1]], [tip[0] + s[0], tip[1] + s[1]],
            [tip[0] - s[0], tip[1] - s[1]], [-s[0], -s[1]]]));
        } else {
          const mid = [Math.cos(a + 0.45) * r * 0.62,
            Math.sin(a + 0.45) * r * 0.62];
          out.push([[0, 0], mid, tip]);
        }
      } else if (kind === "hand") {
        out.push([[0, 0], [tip[0] * (i === 0 ? 1 : 0.62),
          tip[1] * (i === 0 ? 1 : 0.62)]]);
      } else {                                   // "arm"
        const kite = Boolean(o.kite);
        const rr = kite && (i % 2) ? r * 0.45 : r;
        out.push([[0, 0], [Math.cos(a) * rr, Math.sin(a) * rr]]);
        if (o.branches) {
          const m = [Math.cos(a) * rr * 0.62, Math.sin(a) * rr * 0.62];
          const w = rr / 4;
          out.push([m, [m[0] + Math.cos(a + 1) * w, m[1] + Math.sin(a + 1) * w]]);
          out.push([m, [m[0] + Math.cos(a - 1) * w, m[1] + Math.sin(a - 1) * w]]);
        }
      }
    }
    if (kind === "hand") out.push(ellipsePath(r, r, null));
    return { polylines: out, dots };
  },

  /* archimedean, centre outward. */
  spiral(rec) {
    const turns = arg(rec, 1, 2.5), r = arg(rec, 2, 1);
    const path = [];
    const n = Math.round(RING_STEPS * turns);
    for (let i = 0; i <= n; i++) {
      const f = i / n, a = f * turns * TAU;
      path.push([Math.cos(a) * r * f, Math.sin(a) * r * f]);
    }
    return { polylines: [path], dots: [] };
  },

  /* the hand-drawn few, each named in dmx/laser_preview.json. */
  special(rec) {
    const name = String(isArr(rec) ? rec[1] : rec);
    const out = [], dots = [];
    if (name === "heart") {
      const path = [];
      for (let i = 0; i <= RING_STEPS; i++) {
        const t = (i / RING_STEPS) * TAU;
        const x = 16 * Math.pow(Math.sin(t), 3) / 16;
        const y = (13 * Math.cos(t) - 5 * Math.cos(2 * t)
          - 2 * Math.cos(3 * t) - Math.cos(4 * t)) / 16;
        path.push([x, y]);
      }
      out.push(path);
    } else if (name === "picture_frame") {
      const rect = (w, h) => closed([[-w, -h], [w, -h], [w, h], [-w, h]]);
      out.push(rect(0.95, 0.7), rect(0.62, 0.45));
    } else if (name === "four_squares") {
      const s = 0.38, g = 0.12;
      for (const sx of [-1, 1]) {
        for (const sy of [-1, 1]) {
          const cx = sx * (s + g) / 1, cy = sy * (s + g) / 1;
          out.push(closed([[cx - s / 2, cy - s / 2], [cx + s / 2, cy - s / 2],
            [cx + s / 2, cy + s / 2], [cx - s / 2, cy + s / 2]]));
        }
      }
    } else if (name === "hourglass") {
      out.push(closed([[-0.7, 0.8], [0.7, 0.8], [0, 0]]));
      out.push(closed([[-0.7, -0.8], [0.7, -0.8], [0, 0]]));
    } else if (name === "plus") {
      const a = 0.24, b = 0.9;
      out.push(closed([[-a, -b], [a, -b], [a, -a], [b, -a], [b, a], [a, a],
        [a, b], [-a, b], [-a, a], [-b, a], [-b, -a], [-a, -a]]));
    } else if (name === "thin_plus") {
      out.push([[-0.9, 0], [0.9, 0]], [[0, -0.9], [0, 0.9]]);
    } else if (name === "v_shape") {
      out.push([[-0.85, 0.85], [0, -0.85], [0.85, 0.85]]);
    }
    return { polylines: out, dots };
  },
};

/* ══════════════════════════════════════════════════════════════════════
   2. GEOMETRY — the cached public entry
   ══════════════════════════════════════════════════════════════════════ */
/**
 * @param {Array} recipe  a `dmx/laser_preview.json` recipe array
 * @param {boolean} flat  the file's DRAWING hint (not the safety class)
 * @returns {{gen:string, polylines:Array, dots:Array, flat:boolean,
 *            box:{x0,y0,x1,y1}, ok:boolean}}
 */
export function shapeGeometry(recipe, flat) {
  const key = JSON.stringify(recipe || null) + "|" + (flat ? "f" : "");
  const got = _cache.get(key);
  if (got) return got;
  const gen = head(recipe || "");
  const fn = GEN[gen];
  let g;
  if (!fn) {
    g = emptyGeom(gen);
    g.ok = false;
  } else {
    g = Object.assign(emptyGeom(gen), fn(recipe));
    g.ok = true;
  }
  g.flat = Boolean(flat);
  g.box = bounds(g);
  _cache.set(key, g);
  return g;
}

function bounds(g) {
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
  const see = (p) => {
    if (!p) return;
    if (p[0] < x0) x0 = p[0];
    if (p[0] > x1) x1 = p[0];
    if (p[1] < y0) y0 = p[1];
    if (p[1] > y1) y1 = p[1];
  };
  for (const line of g.polylines) for (const p of line) see(p);
  for (const p of g.dots) see(p);
  if (!isFinite(x0)) return { x0: 0, y0: 0, x1: 0, y1: 0 };
  return { x0, y0, x1, y1 };
}

/** The glyph's own drawn half-height. NOT a safety number: the size cap
 *  comes from `dmx.laser.worst_dev_size_cap()` over the wire, and where
 *  this disagrees with the bench's `extent_class` the tile says so. */
export function drawnHalfHeight(geom) {
  const b = geom.box;
  return Math.max(Math.abs(b.y0), Math.abs(b.y1));
}

/* ══════════════════════════════════════════════════════════════════════
   3. THE TRANSFORM CHAIN
   ══════════════════════════════════════════════════════════════════════ */
/**
 * size scales about the centre · angle rotates about the centre ·
 * yflip mirrors in the horizontal axis. `angle` is the authored 0..1
 * across CH10's angle band, which the fixture spends over half a turn.
 */
export function transformPoint(p, o) {
  const s = num(o.size, 1);
  const fl = o.yflip ? -1 : 1;
  let x = p[0] * s, y = p[1] * s * fl;
  const a = num(o.angle, 0) * Math.PI;      // 0..1 -> 0..180°
  if (a) {
    const c = Math.cos(a), sn = Math.sin(a);
    const nx = x * c - y * sn;
    y = x * sn + y * c;
    x = nx;
  }
  return [x, y];
}

export function transformPoints(pts, o) {
  return pts.map((p) => transformPoint(p, o));
}

/** Apparent brightness, honestly (rule 7): a small pattern puts the same
 *  power through less line, so it reads brighter. There is no dimmer and
 *  no opacity ramp — CH1 is binary 0 or on. */
export function strokeWidthFor(size, base) {
  const s = Math.max(0.04, num(size, 1));   // a divide-by-zero guard only
  return Math.max(0.55, num(base, 1.4) / Math.sqrt(s));
}

/* ══════════════════════════════════════════════════════════════════════
   4. PAINTING
   ══════════════════════════════════════════════════════════════════════ */
/**
 * Draw one glyph.
 *
 * @param {CanvasRenderingContext2D} ctx
 * @param {object} geom   from `shapeGeometry()`
 * @param {object} o
 *   cx, cy      centre, in canvas px
 *   scale       px per unit-box unit
 *   size        0..1 (scales about the centre)
 *   angle       0..1 across the angle band
 *   yflip       0 | 1
 *   color       a CSS colour, or an array of them for a segment bank
 *   segments    N coloured arcs along the path (seg2 / seg8 / seg16 / …)
 *   lineWidth   px (see strokeWidthFor)
 *   dotRadius   px
 *   alpha       ghost trails ONLY — never brightness
 */
export function drawShape(ctx, geom, o) {
  if (!geom || (!geom.polylines.length && !geom.dots.length)) return;
  const cx = num(o.cx, 0), cy = num(o.cy, 0), sc = num(o.scale, 1);
  const seg = Math.max(1, Math.round(num(o.segments, 1)));
  const cols = Array.isArray(o.color) ? o.color
    : segmentColors(o.color, seg);
  const lw = num(o.lineWidth, strokeWidthFor(o.size, 1.4));
  const dr = num(o.dotRadius, Math.max(1, lw));
  ctx.save();
  if (o.alpha !== undefined) ctx.globalAlpha = num(o.alpha, 1);
  ctx.lineWidth = lw;
  ctx.lineCap = "round";
  ctx.lineJoin = "round";
  const to = (p) => {
    const q = transformPoint(p, o);
    return [cx + q[0] * sc, cy - q[1] * sc];      // canvas y is DOWN
  };
  let si = 0;
  for (const line of geom.polylines) {
    if (seg <= 1) {
      ctx.strokeStyle = cols[0];
      ctx.beginPath();
      line.forEach((p, i) => {
        const q = to(p);
        if (i === 0) ctx.moveTo(q[0], q[1]); else ctx.lineTo(q[0], q[1]);
      });
      ctx.stroke();
      continue;
    }
    // a segment bank paints the path split into N coloured arcs ALONG it,
    // because that is what CH2's bank does. Colour never fades: it jumps.
    const per = Math.max(1, Math.floor((line.length - 1) / seg));
    for (let a = 0; a < line.length - 1; a += per) {
      ctx.strokeStyle = cols[si++ % cols.length];
      ctx.beginPath();
      for (let i = a; i <= Math.min(line.length - 1, a + per); i++) {
        const q = to(line[i]);
        if (i === a) ctx.moveTo(q[0], q[1]); else ctx.lineTo(q[0], q[1]);
      }
      ctx.stroke();
    }
  }
  geom.dots.forEach((p, i) => {
    const q = to(p);
    ctx.fillStyle = cols[i % cols.length];
    ctx.beginPath();
    ctx.arc(q[0], q[1], dr, 0, TAU);
    ctx.fill();
  });
  ctx.restore();
}

/** N colours along the path for a CH2 segment bank. The bank's own hues
 *  are the fixture's; this rotates the authored colour's hue so the eye
 *  reads "banded", and never cross-fades. */
export function segmentColors(color, n) {
  const base = color || "#5ce0ff";
  if (n <= 1) return [base];
  const out = [];
  for (let i = 0; i < n; i++) {
    out.push("hsl(" + Math.round((i / n) * 360) + ",100%,72%)");
  }
  return out;
}

/* ══════════════════════════════════════════════════════════════════════
   5. THE HONESTY FURNITURE — required on every glyph that is not a photo
   ══════════════════════════════════════════════════════════════════════ */
/**
 * The frame + the APPROX badge. TWO FRAME STYLES FOR TWO DOUBT LEVELS:
 * solid = the desc was written by someone looking at the rig (8 shapes),
 * dashed = the desc was inferred from the shape's own name (77 shapes).
 * The badge does not fade out once the user is used to it.
 */
export function drawApproxFrame(ctx, box, o) {
  const userDesc = Boolean(o && o.userDesc);
  const photo = Boolean(o && o.photo);
  const stroke = (o && o.stroke) || "#0d4f29";
  ctx.save();
  ctx.strokeStyle = stroke;
  ctx.lineWidth = 1;
  ctx.setLineDash(userDesc || photo ? [] : [3, 3]);
  ctx.strokeRect(box.x + 0.5, box.y + 0.5, box.w - 1, box.h - 1);
  ctx.setLineDash([]);
  if (!photo) {
    ctx.fillStyle = (o && o.badge) || "#0d4f29";
    ctx.font = "9px 'JetBrains Mono', monospace";
    ctx.textAlign = "right";
    ctx.textBaseline = "bottom";
    ctx.fillText("APPROX", box.x + box.w - 3, box.y + box.h - 2);
  }
  ctx.restore();
}

/**
 * A select `dmx/laser_preview.json` does not map: a DASHED PLACEHOLDER at
 * the correct extent with its name — never a guessed shape.
 */
export function drawPlaceholder(ctx, box, label, o) {
  const stroke = (o && o.stroke) || "#0d4f29";
  ctx.save();
  ctx.strokeStyle = stroke;
  ctx.setLineDash([2, 4]);
  ctx.lineWidth = 1;
  const m = Math.min(box.w, box.h) / 5;
  ctx.strokeRect(box.x + m, box.y + m, box.w - 2 * m, box.h - 2 * m);
  ctx.setLineDash([]);
  ctx.fillStyle = stroke;
  ctx.font = "9px 'JetBrains Mono', monospace";
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.fillText(String(label || "unmapped"), box.x + box.w / 2,
    box.y + box.h / 2);
  ctx.restore();
}

/* ══════════════════════════════════════════════════════════════════════
   6. ONE-CALL TILE — what both the browser and the room view actually use
   ══════════════════════════════════════════════════════════════════════ */
/**
 * Draw a shape row (a `/laser/shapes` entry) into a box, with its frame
 * and badge. Returns nothing; it is pure paint.
 *
 * @param {object} row   {recipe, flat, desc_user, photo, name}
 * @param {object} box   {x, y, w, h} in canvas px
 * @param {object} o     drawShape options minus cx/cy/scale, plus
 *                       {pad, frame:false} to suppress the frame
 */
export function drawTile(ctx, row, box, o) {
  const opt = Object.assign({}, o || {});
  const pad = num(opt.pad, 8);
  const geom = shapeGeometry(row && row.recipe, row && row.flat);
  const cx = box.x + box.w / 2, cy = box.y + box.h / 2;
  const scale = Math.min(box.w, box.h) / 2 - pad;
  if (!geom.ok || (!geom.polylines.length && !geom.dots.length)) {
    drawPlaceholder(ctx, box, (row && row.name) || "?", opt);
  } else {
    drawShape(ctx, geom, Object.assign(opt, { cx, cy, scale }));
  }
  if (opt.frame !== false) {
    drawApproxFrame(ctx, box, {
      userDesc: Boolean(row && row.desc_user),
      photo: Boolean(row && row.photo),
      stroke: opt.frameStroke, badge: opt.badgeColor,
    });
  }
}

/* ══════════════════════════════════════════════════════════════════════
   7. ROOM SPACE — the mapping both the beam canvas and the room view use
   ══════════════════════════════════════════════════════════════════════ */
/**
 * Room coordinates -> canvas pixels. x is 0 = HOUSE LEFT … 1 = house
 * right; y is 0..1 across the AUTHORABLE CH14 BAND, and the band's own
 * byte bounds arrive from the fixture profile — this module is handed the
 * rect and never decides where the band is.
 */
export function roomToCanvas(rect, x01, y01) {
  return [rect.x + rect.w * Math.min(1, Math.max(0, x01)),
    rect.y + rect.h * (1 - Math.min(1, Math.max(0, y01)))];
}

/** The unit-box scale that makes `size = 1` fill `frac` of the rect's
 *  width. One number, one place, so the browser tile, the beam canvas and
 *  the room view all draw a `size 0.35` fan the same size. */
export function roomScale(rect, frac) {
  return (rect.w * num(frac, 0.28)) / 2;
}
