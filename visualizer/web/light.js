// How the LEDs light the room. Surfaces are split into patches; the share of
// light from every LED segment to every patch, and between patches, never
// changes, so it is worked out once and each frame is only sums.
import { DataTexture, DataUtils, HalfFloatType, LinearFilter, RGBAFormat, Vector3 } from 'three';
import { KIND, buildRoom } from './room.js';

const PATCH = 0.72;               // metres
const LED_RUN = 20;              // LEDs per light source

export class RoomLight {
  // leds: [{ count, offset, points, normal }], or with its own rgb, power, run and normals; lamps: room lights [{ c, n }],
  // probes: small objects [{ c }], lit from six sides (+x -x +y -y +z -z).
  constructor(room, leds, lamps, probes) {
    this.surfaces = buildRoom(room);
    const P = this.patches = [];
    this.surfaces.forEach((s, si) => {
      s.uu = s.u.lengthSq(); s.vv = s.v.lengthSq(); s.d = s.o.dot(s.n);
      s.nu = Math.max(1, Math.round(Math.sqrt(s.uu) / PATCH));
      s.nv = Math.max(1, Math.round(Math.sqrt(s.vv) / PATCH));
      // Facets of the curved end blend into their neighbours: a texel per edge.
      s.curve = s.kind === KIND.bay;
      if (s.curve) s.nu = s.nv = 1;
      s.first = P.length;
      const area = Math.sqrt(s.uu * s.vv) / (s.nu * s.nv);
      for (let j = 0; j < s.nv; j++) for (let i = 0; i < s.nu; i++) {
        const at = (a, b) => s.o.clone().addScaledVector(s.u, (i + a) / s.nu).addScaledVector(s.v, (j + b) / s.nv);
        let on = 0; const paint = [0, 0, 0];        // paint and cut-outs, averaged over the patch
        for (const a of [0.125, 0.375, 0.625, 0.875]) for (const b of [0.125, 0.375, 0.625, 0.875]) {
          const q = at(a, b);
          if (s.inside && !s.inside(q)) continue;
          on++; s.paint(q).forEach((x, k) => { paint[k] += x; });
        }
        const c = at(0.5, 0.5);
        P.push({ s: si, n: s.n, area: (area * on) / 16, on: on > 0 && (!s.inside || s.inside(c)), c, albedo: paint.map((x) => x / Math.max(1, on)) });
      }
      s.tex = new DataTexture(new Uint16Array(s.nu * s.nv * 4 * (s.curve ? 2 : 1)), s.curve ? 2 : s.nu, s.nv, RGBAFormat, HalfFloatType);
      s.tex.magFilter = s.tex.minFilter = LinearFilter;
      s.tex.needsUpdate = true;
    });

    this.sources = [];
    for (const group of leds) {
      const run = group.run || LED_RUN;
      for (let i = 0; i < group.count; i += run) {
        const end = Math.min(group.count, i + run), mid = (i + end) >> 1;
        this.sources.push({ first: group.offset + i, count: end - i, n: group.normals?.[i] || group.normal, own: group.rgb, power: group.power,
          c: new Vector3().fromArray(group.points, mid * 3) });
      }
    }
    for (const l of lamps) this.sources.push({ lamp: true, count: 0, n: l.n, c: l.c, power: l.power });

    // Everything that receives light: patches, then six faces per probe.
    const axes = [[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]].map((v) => new Vector3(...v));
    const to = [...P];
    probes.forEach((p) => axes.forEach((n) => to.push({ s: -1, n, c: p.c, on: true })));
    const N = P.length, S = this.sources.length, M = to.length, d = new Vector3();
    const share = (c, n, p, soft) => {
      d.copy(p.c).sub(c);
      const r2 = d.lengthSq() + soft, r = Math.sqrt(r2);
      const k = (Math.max(0, d.dot(n) / r) * Math.max(0, -d.dot(p.n) / r)) / r2;
      return k > 1e-6 && this.sees(c, p.c) ? k : 0;
    };
    this.fromLed = new Float32Array(M * S);
    this.fromPatch = new Float32Array(M * N);
    for (let i = 0; i < M; i++) {
      if (!to[i].on) continue;
      for (let s = 0; s < S; s++) this.fromLed[i * S + s] = share(this.sources[s].c, this.sources[s].n, to[i], this.sources[s].lamp ? 0.5 : this.sources[s].own ? 0.12 : 0.04) / Math.PI;
      let sum = 0;
      for (let j = 0; j < N; j++) {
        if (P[j].on && P[j].s !== to[i].s) sum += this.fromPatch[i * N + j] = (share(P[j].c, P[j].n, to[i], 0.05) * P[j].area) / Math.PI;
      }
      // Coarse patches overshoot in corners; a patch can't receive more than all of it.
      if (sum > 1) for (let j = 0; j < N; j++) this.fromPatch[i * N + j] /= sum;
    }
    this.M = M;
    this.led = new Float32Array(S * 3);
    this.out = new Float32Array(M * 3);      // light arriving, from LEDs and bounces
    this.glow = new Float32Array(N * 3);     // light leaving each patch
    this.beam = new Float32Array(N * 3);     // mover spots, for their bounce only
    this.lamp = 0;                           // room lights, 0..1
  }

  // Nothing solid between two points (ignoring what they sit on)?
  sees(a, b) {
    const dx = b.x - a.x, dy = b.y - a.y, dz = b.z - a.z;
    for (const s of this.surfaces) {
      const nd = dx * s.n.x + dy * s.n.y + dz * s.n.z;
      if (nd > -1e-9 && nd < 1e-9) continue;
      const t = (s.d - (a.x * s.n.x + a.y * s.n.y + a.z * s.n.z)) / nd;
      if (t < 0.004 || t > 0.996) continue;
      if (this.onSurface(s, a.x + dx * t, a.y + dy * t, a.z + dz * t)) return false;
    }
    return true;
  }

  onSurface(s, x, y, z) {
    const qx = x - s.o.x, qy = y - s.o.y, qz = z - s.o.z;
    const a = (qx * s.u.x + qy * s.u.y + qz * s.u.z) / s.uu, b = (qx * s.v.x + qy * s.v.y + qz * s.v.z) / s.vv;
    return a >= 0 && a <= 1 && b >= 0 && b <= 1 && (!s.inside || s.inside({ x, y, z }));
  }

  patchAt(point, si) {
    const s = this.surfaces[si], q = point.clone().sub(s.o);
    const i = Math.min(s.nu - 1, Math.max(0, Math.floor((q.dot(s.u) / s.u.lengthSq()) * s.nu)));
    const j = Math.min(s.nv - 1, Math.max(0, Math.floor((q.dot(s.v) / s.v.lengthSq()) * s.nv)));
    return s.first + j * s.nu + i;
  }

  // First wall, floor or ceiling a ray from inside the room meets.
  hit(origin, dir) {
    let best = null;
    this.surfaces.forEach((s, si) => {
      const nd = dir.dot(s.n);
      if (nd >= -1e-6) return;
      const t = s.o.clone().sub(origin).dot(s.n) / nd;
      if (t > 0 && (!best || t < best.t)
        && this.onSurface(s, origin.x + dir.x * t, origin.y + dir.y * t, origin.z + dir.z * t)) best = { t, si };
    });
    return best;
  }

  // rgb: linear 0..1 per LED. ledPower and spotPower: relative brightness.
  update(rgb, ledPower, movers, spotPower) {
    const { led, sources, fromLed, fromPatch, patches, out, glow, beam, M } = this;
    const N = patches.length, S = sources.length;
    for (let s = 0; s < S; s++) {
      const { first, count, lamp, own, power } = sources[s];
      if (lamp) { led[s * 3] = power * this.lamp; led[s * 3 + 1] = 0.94 * power * this.lamp; led[s * 3 + 2] = 0.84 * power * this.lamp; continue; }
      const from = own || rgb, each = power ?? ledPower;
      let r = 0, g = 0, b = 0;
      for (let k = first * 3, e = k + count * 3; k < e; k += 3) { r += from[k]; g += from[k + 1]; b += from[k + 2]; }
      led[s * 3] = r * each; led[s * 3 + 1] = g * each; led[s * 3 + 2] = b * each;
    }
    beam.fill(0);
    for (const m of movers) {
      if (!m.level || !m.reach) continue;
      const p = this.patchAt(m.end, m.reach.si), k = spotPower / Math.max(0.05, patches[p].area);
      for (let c = 0; c < 3; c++) beam[p * 3 + c] += m.color[c] * k;
    }
    for (let i = 0; i < M; i++) {
      let r = 0, g = 0, b = 0, o = i * S;
      for (let s = 0; s < S; s++) { const w = fromLed[o + s]; r += w * led[s * 3]; g += w * led[s * 3 + 1]; b += w * led[s * 3 + 2]; }
      o = i * N;
      for (let j = 0; j < N; j++) { const w = fromPatch[o + j]; r += w * glow[j * 3]; g += w * glow[j * 3 + 1]; b += w * glow[j * 3 + 2]; }
      out[i * 3] = r; out[i * 3 + 1] = g; out[i * 3 + 2] = b;
    }
    for (let i = 0; i < N; i++) for (let c = 0; c < 3; c++) {
      const k = i * 3 + c;
      glow[k] = patches[i].albedo[c] * (out[k] + beam[k]);
    }
    const half = DataUtils.toHalfFloat;
    for (let si = 0; si < this.surfaces.length; si++) {
      const s = this.surfaces[si], t = s.tex.image.data;
      if (s.curve) {
        for (const e of [0, 1]) {
          const o = this.surfaces[si + (e ? 1 : -1)], a = s.first * 3, b = (o.curve ? o.first : s.first) * 3;
          for (let c = 0; c < 3; c++) t[e * 4 + c] = half((out[a + c] + out[b + c]) / 2);
          t[e * 4 + 3] = 15360;
        }
        s.tex.needsUpdate = true;
        continue;
      }
      for (let i = 0, n = s.nu * s.nv; i < n; i++) {
        for (let c = 0; c < 3; c++) t[i * 4 + c] = half(Math.min(out[(s.first + i) * 3 + c], 60000));
        t[i * 4 + 3] = this.patches[s.first + i].on ? 15360 : 0;     // the shader divides by this
      }
      s.tex.needsUpdate = true;
    }
  }

  // Light on probe k's six sides.
  around(k, target) {
    for (let f = 0; f < 6; f++) target[f].fromArray(this.out, (this.patches.length + k * 6 + f) * 3);
  }
}
