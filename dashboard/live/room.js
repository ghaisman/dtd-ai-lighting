// The room from behind the DJ, looking up and out over the floor: near strips on top, the back
// wall at the bottom. Metres as in visualizer/room.json: x to the DJ's left, y up, z to the back.
//
// Cheap on purpose: the light on the walls is worked out for 44 x 24 points and stretched, each
// strip is one stretched picture of its 24 pixels, and what never changes is painted once.
const EYE_Z = -3.8, CEIL = 2.95, NEAR = 1.7, FAR = 8.3, WIDE = 3.33;
const ROWS = 8, COLS = 24, TRI = 48, GX = 44, GY = 24;
const CORNERS = [[1.12, 1.72], [-1.32, 1.72], [-0.1, 3.83]];
const HEADS = [1.31, .91, .51, .11, -.29, -.69, -1.09, -1.49].map(x => [x, 2.64, 3.13]).concat([1.12, .56, -.14, -.66].map(x => [x, 2.58, 5.78]));
const PEOPLE = [[1.3, 4.0], [-.75, 4.1], [.4, 4.9], [-2.2, 4.8], [1.95, 5.5], [-.85, 5.8], [1.05, 6.6], [-1.7, 6.9], [2.5, 4.3], [-2.9, 5.6], [-.1, 6.4], [2.6, 6.9], [.55, 7.4], [-.6, 7.6], [-2.6, 7.5], [1.7, 7.7]];
const WHEEL = { white: [255, 236, 210], red: [255, 40, 30], green: [60, 255, 70], blue: [50, 90, 255], yellow: [255, 220, 60], orange: [255, 130, 30], cyan: [70, 225, 255], magenta: [255, 60, 215] };
const LINEAR = Float32Array.from({ length: 256 }, (_, i) => (i / 255) ** 2.2);
const SCREEN = Uint8ClampedArray.from({ length: 1025 }, (_, i) => 205 * (i / 1024) ** (1 / 2.2));       // walls never full white: it is dark down there
const PROFILE = [0, .04, .12, .3, 1, .3, .12, .04, 0];         // a strip from top to bottom: glow, light, glow

const sheet = (w, h) => Object.assign(document.createElement("canvas"), { width: w, height: h });

export class Room {
  constructor(canvas) {
    this.canvas = canvas;
    this.g = canvas.getContext("2d", { alpha: false });
    this.wall = sheet(GX, GY); this.wg = this.wall.getContext("2d"); this.wi = this.wg.createImageData(GX, GY);
    this.leds = sheet(COLS, ROWS * PROFILE.length); this.lg = this.leds.getContext("2d"); this.li = this.lg.createImageData(COLS, ROWS * PROFILE.length);
    this.wi.data.fill(255); this.li.data.fill(255);
    this.lamps = Object.fromEntries(Object.entries(WHEEL).map(([k, c]) => [k, lamp(c)]));
    this.src = new Float32Array((ROWS * 6 + 12 + HEADS.length) * 3);
    this.was = "";
    new ResizeObserver(() => { this.lay(); this.was = ""; this.draw(this.last); }).observe(canvas);
    this.lay();
  }

  at(x, y, z) {
    const s = this.f / (z - EYE_Z);
    return [this.W / 2 - s * (x + .05), this.top + this.f * this.h / (NEAR - EYE_Z) - s * (y - CEIL + this.h), s];
  }

  lay() {
    const box = this.canvas.getBoundingClientRect(), dpr = Math.min(1.5, devicePixelRatio || 1);
    const W = this.W = Math.max(50, box.width), H = this.H = Math.max(50, box.height);
    this.canvas.width = W * dpr; this.canvas.height = H * dpr; this.dpr = dpr;
    const near = Math.min(W * .84, H * 2.3);
    this.f = near * (NEAR - EYE_Z) / WIDE;
    this.top = H * .1;
    this.h = H * .53 / (this.f * (1 / (NEAR - EYE_Z) - 1 / (FAR - EYE_Z)));
    this.strips = Array.from({ length: ROWS }, (_, i) => {
      const [x, y, s] = this.at(WIDE / 2, CEIL, NEAR + (FAR - NEAR) * i / (ROWS - 1));
      return { x, y, w: s * WIDE, t: Math.max(2, s * .04) };
    });
    this.tri = Array.from({ length: TRI + 1 }, (_, i) => {
      const L = CORNERS.map((c, k) => Math.hypot(c[0] - CORNERS[(k + 1) % 3][0], c[1] - CORNERS[(k + 1) % 3][1]));
      let d = (i % TRI) / TRI * (L[0] + L[1] + L[2]), k = 0;
      while (d > L[k]) d -= L[k++];
      const a = CORNERS[k], b = CORNERS[(k + 1) % 3], u = d / L[k];
      return this.at(a[0] + (b[0] - a[0]) * u, 2.78, a[1] + (b[1] - a[1]) * u);
    });
    this.heads = HEADS.map(p => this.at(...p));
    this.still();
    // How much every source of light gives to every point of the walls.
    const from = [];
    for (const r of this.strips) for (let i = 0; i < 6; i++) from.push([r.x + r.w * (i + .5) / 6, r.y, r.w / 6, .5]);
    for (let i = 0; i < 12; i++) from.push([...this.tri[i * 4 + 2], W * .05, .3].filter((_, k) => k !== 2));
    for (const [x, y] of this.heads) from.push([x, y + H * .05, W * .05, .35]);
    this.give = new Float32Array(GX * GY * from.length);
    let k = 0;
    for (let j = 0; j < GY; j++) for (let i = 0; i < GX; i++) for (const [x, y, r, much] of from) {
      const d = Math.hypot((i + .5) / GX * W - x, ((j + .5) / GY * H - y) * 1.15) / r;
      this.give[k++] = much / (1 + d * d * .8) + .006;
    }
  }

  /** What doesn't change: how the room takes the light, and the outlines of the lamps. */
  still() {
    const { W, H, dpr } = this, make = () => { const c = sheet(this.canvas.width, this.canvas.height), g = c.getContext("2d"); g.scale(dpr, dpr); return [c, g]; };
    const area = (g, pts, fill) => { g.beginPath(); pts.forEach(p => g.lineTo(...this.at(...p))); g.closePath(); g.fillStyle = fill; g.fill(); };
    const [room, g] = make();
    g.fillStyle = "#1c1c1c"; g.fillRect(0, 0, W, H);
    const L = 3.4, R = -2.95, F = -2.5, B = 9;
    area(g, [[L, 3, F], [R, 3, F], [R, 3, B], [L, 3, B]], "#565656");
    area(g, [[L, 3, F], [L, 3, B], [L, 0, B], [L, 0, F]], "#3a3a3a");
    area(g, [[R, 3, F], [R, 3, B], [R, 0, B], [R, 0, F]], "#3a3a3a");
    area(g, [[L, 3, B], [R, 3, B], [R, 0, B], [L, 0, B]], "#777");
    for (const z of [3.0, 5.64]) area(g, [[L, 2.88, z], [R, 2.88, z], [R, 2.88, z + .28], [L, 2.88, z + .28]], "#6a6a6a");
    const dark = g.createLinearGradient(0, H * .62, 0, H);
    dark.addColorStop(0, "#0000"); dark.addColorStop(1, "#000d");
    g.fillStyle = dark; g.fillRect(0, H * .62, W, H);
    g.fillStyle = "#070707";
    for (const [x, z] of [...PEOPLE].sort((a, b) => b[1] - a[1])) {          // the floor is full
      const [X, Y, s] = this.at(x * .8, 1.75, z), r = s * .11, y = Y + s * .1;
      g.beginPath(); g.ellipse(X, y, r * .82, r, 0, 0, 7); g.fill();
      g.beginPath(); g.moveTo(X - r * 1.9, H); g.lineTo(X - r * 1.9, y + r * 1.9);
      g.quadraticCurveTo(X - r * 1.8, y + r * 1.15, X - r * .4, y + r * .75); g.lineTo(X + r * .4, y + r * .75);
      g.quadraticCurveTo(X + r * 1.8, y + r * 1.15, X + r * 1.9, y + r * 1.9); g.lineTo(X + r * 1.9, H); g.fill();
    }
    this.room = room;
    const [bones, b] = make();
    b.strokeStyle = "#ffffff12"; b.lineWidth = 1;
    for (const r of this.strips) b.strokeRect(r.x, r.y - r.t / 2, r.w, r.t);
    b.lineWidth = 3; b.strokeStyle = "#ffffff14";
    b.beginPath(); this.tri.slice(0, TRI).forEach(p => b.lineTo(p[0], p[1])); b.closePath(); b.stroke();
    this.heads.forEach(([x, y, s]) => { b.fillStyle = "#ffffff16"; b.beginPath(); b.roundRect(x - s * .07, y - s * .15, s * .14, s * .22, s * .05); b.fill(); });
    this.bones = bones;
  }

  /** Paints a picture from the show. Nothing new: nothing done. */
  draw(pic) {
    if (!pic) return false;
    const key = (pic.leds || "") + JSON.stringify(pic.heads || 0);
    if (key === this.was) return false;
    this.was = key; this.last = pic;
    const px = Uint8Array.from(atob(pic.leds || ""), c => c.charCodeAt(0)), any = px.length >= 720, heads = pic.heads || [];
    const { g, W, H, src, give } = this, light = (i, c) => any ? LINEAR[px[i * 3 + c]] : 0, tri = ROWS * COLS;

    let n = 0;
    for (let i = 0; i < ROWS * 6; i++, n++) for (let c = 0; c < 3; c++) src[n * 3 + c] = (light(i * 4, c) + light(i * 4 + 1, c) + light(i * 4 + 2, c) + light(i * 4 + 3, c)) / 4;
    for (let i = 0; i < 12; i++, n++) for (let c = 0; c < 3; c++) src[n * 3 + c] = (light(tri + i * 4, c) + light(tri + i * 4 + 1, c) + light(tri + i * 4 + 2, c) + light(tri + i * 4 + 3, c)) / 4;
    for (let i = 0; i < HEADS.length; i++, n++) { const [dim, color] = heads[i] || [0], w = WHEEL[color] || WHEEL.white; for (let c = 0; c < 3; c++) src[n * 3 + c] = dim * LINEAR[w[c]]; }
    const out = this.wi.data;
    for (let p = 0, k = 0; p < out.length; p += 4) {
      let r = 0, v = 0, b = 0;
      for (let s = 0; s < n * 3; s += 3, k++) { const w = give[k]; r += w * src[s]; v += w * src[s + 1]; b += w * src[s + 2]; }
      out[p] = SCREEN[Math.min(1024, r * 1024) | 0]; out[p + 1] = SCREEN[Math.min(1024, v * 1024) | 0]; out[p + 2] = SCREEN[Math.min(1024, b * 1024) | 0];
    }
    this.wg.putImageData(this.wi, 0, 0);
    if (any) {
      const d = this.li.data;
      for (let r = 0, q = 0; r < ROWS; r++) for (const glow of PROFILE) for (let x = 0; x < COLS; x++) { const i = (r * COLS + x) * 3, much = glow < 1 && (x < 1 || x > COLS - 2) ? glow * .35 : glow; d[q++] = px[i] * much; d[q++] = px[i + 1] * much; d[q++] = px[i + 2] * much; q++; }
      this.lg.putImageData(this.li, 0, 0);
    }

    g.setTransform(this.dpr, 0, 0, this.dpr, 0, 0);
    g.globalAlpha = 1;
    g.globalCompositeOperation = "copy"; g.drawImage(this.wall, 0, 0, W, H);
    g.globalCompositeOperation = "multiply"; g.drawImage(this.room, 0, 0, W, H);
    g.globalCompositeOperation = "lighter"; g.drawImage(this.bones, 0, 0, W, H);
    if (any) {
      const h = PROFILE.length;
      this.strips.forEach((r, i) => {
        g.drawImage(this.leds, 0, i * h, COLS, h, r.x, r.y - r.t * 3.5, r.w, r.t * 7);
        g.drawImage(this.leds, 0, i * h + 4, COLS, 1, r.x, r.y - r.t / 2, r.w, r.t);
      });
      g.lineCap = "butt";
      for (let i = 0; i < TRI; i++) {
        const o = (tri + i) * 3, r = px[o], v = px[o + 1], b = px[o + 2];
        if (r + v + b < 12) continue;
        const p = this.tri[i], q = this.tri[i + 1];
        g.strokeStyle = `rgb(${r},${v},${b})`;
        g.beginPath(); g.moveTo(p[0], p[1]); g.lineTo(q[0], q[1]);
        for (const [much, w] of [[.07, .19], [.1, .12], [.16, .07]]) { g.globalAlpha = much; g.lineWidth = p[2] * w; g.stroke(); }
        g.globalAlpha = 1; g.lineWidth = Math.max(2.5, p[2] * .032); g.stroke();
      }
    }
    this.heads.forEach(([x, y, s], i) => {
      const [dim, color] = heads[i] || [0];
      if (dim <= .01) return;
      const r = s * .42;
      g.globalAlpha = Math.min(1, dim ** .6);
      g.drawImage(this.lamps[color] || this.lamps.white, x - r, y - r, r * 2, r * 2);
    });
    return true;
  }
}

function lamp([r, g, b]) {
  const c = sheet(96, 96), k = c.getContext("2d"), a = k.createRadialGradient(48, 48, 0, 48, 48, 48);
  for (const [at, how] of [[0, 1], [.13, 1], [.2, .55], [.45, .16], [1, 0]]) {
    const white = at < .14 ? .7 : 0;
    a.addColorStop(at, `rgba(${[r, g, b].map(v => v + (255 - v) * white)},${how})`);
  }
  k.fillStyle = a; k.fillRect(0, 0, 96, 96);
  return c;
}
