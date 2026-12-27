// The LED screen over the booth. A picture is sRGB bytes, four per pixel, row by row from
// the top left as the crowd sees it. sRGB, because a texture of that kind is averaged as light.
import * as THREE from 'three';
import { bayEdge } from './room.js';

const GLOW = 1.7;                // how bright a full white picture looks, beside the other LEDs' 3.2 at their centre
const POWER = 20;                // light it throws into the room, all white; the ceiling's is 88
const PARTS = 8;                 // light sources across it
const DEPTH = 0.04;              // off the wall

const TO_LIGHT = Float32Array.from({ length: 256 }, (_, i) => { const u = i / 255; return u <= 0.04045 ? u / 12.92 : ((u + 0.055) / 1.055) ** 2.4; });
const TO_SRGB = Uint8Array.from({ length: 256 }, (_, i) => { const u = i / 255; return Math.round(255 * (u <= 0.0031308 ? u * 12.92 : 1.055 * u ** (1 / 2.4) - 0.055)); });

// The bytes the lights receive (linear RGB) as a picture.
export function picture(rgb) {
  const out = new Uint8Array((rgb.length / 3) * 4);
  for (let i = 0, o = 0; i < rgb.length; i += 3, o += 4) {
    out[o] = TO_SRGB[rgb[i]]; out[o + 1] = TO_SRGB[rgb[i + 1]]; out[o + 2] = TO_SRGB[rgb[i + 2]]; out[o + 3] = 255;
  }
  return out;
}

export class LedScreen {
  constructor(room, lit) {
    const { rows, cols } = room.screen, [y0, y1] = room.shell.led_screen.y, t = room.shell.tray;
    this.rows = rows; this.cols = cols;
    // Follow the wall in steps of one arc length: the pixels are square, so the height gives the width.
    const width = ((y1 - y0) * cols) / rows, steps = 64, pts = [];
    const arc = (x) => { let s = 0; for (let i = 0; i < 200; i++) s += Math.hypot(x / 200, bayEdge(t, (x * (i + 1)) / 200) - bayEdge(t, (x * i) / 200)); return s; };
    for (let i = 0; i <= steps; i++) {
      const want = Math.abs(i / steps - 0.5) * width;
      let a = 0, b = width;
      for (let k = 0; k < 30; k++) { const m = (a + b) / 2; if (arc(m) < want) a = m; else b = m; }
      const x = Math.sign(i - steps / 2) * a, e = 0.001, slope = (bayEdge(t, x + e) - bayEdge(t, x - e)) / (2 * e);
      const n = new THREE.Vector3(-slope, 0, 1).normalize();
      pts.push({ n, wall: new THREE.Vector3(x, 0, bayEdge(t, x)), face: new THREE.Vector3(x, 0, bayEdge(t, x)).addScaledVector(n, DEPTH) });
    }
    const at = (p, y) => [p.x, y, p.z], half = pts[steps / 2];
    this.middle = half.face.clone().setY((y0 + y1) / 2);

    const strip = (a, b) => {            // a surface between two lines along the wall, a's side first
      const g = new THREE.BufferGeometry(), pos = [], uv = [], nor = [], idx = [];
      pts.forEach((p, i) => {
        pos.push(...a(p), ...b(p)); uv.push(i / steps, 0, i / steps, 1); nor.push(...p.n.toArray(), ...p.n.toArray());
        if (i < steps) idx.push(2 * i, 2 * i + 1, 2 * i + 2, 2 * i + 2, 2 * i + 1, 2 * i + 3);
      });
      g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
      g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
      g.setAttribute('normal', new THREE.Float32BufferAttribute(nor, 3));
      g.setIndex(idx);
      return g;
    };

    const body = lit([0.016, 0.016, 0.018], this.middle.clone().addScaledVector(half.n, 0.05));
    this.map = { value: null };
    const face = new THREE.ShaderMaterial({
      uniforms: { map: this.map, around: body.uniforms.around, size: { value: new THREE.Vector2(cols, rows) } },
      vertexShader: `varying vec2 vUv; varying vec3 vN, vV;
        void main() { vUv = uv; vec4 p = modelViewMatrix * vec4(position, 1.0); vN = normalMatrix * normal; vV = -p.xyz; gl_Position = projectionMatrix * p; }`,
      fragmentShader: `uniform sampler2D map; uniform vec2 size; uniform vec3 around[6]; varying vec2 vUv; varying vec3 vN, vV;
        // The picture averaged over a rectangle w LEDs wide: exact while it is at most one LED, by mipmaps beyond.
        vec3 area(vec2 q, vec2 w, vec2 dx, vec2 dy) {
          vec2 edge = floor(q + 0.5), p = edge - 0.5 + clamp((q - edge) / min(w, vec2(1.0)) + 0.5, 0.0, 1.0);
          return textureGrad(map, p / size, dx / size, dy / size).rgb;
        }
        const float LIT = 0.6;               // the glowing part of a pixel's width; the rest is black between them
        vec2 dots(vec2 x) { return floor(x) * LIT + clamp(fract(x) - (1.0 - LIT) * 0.5, 0.0, LIT); }
        void main() {
          vec2 q = vUv * size, dx = dFdx(q), dy = dFdy(q), w = max(abs(dx) + abs(dy), vec2(1e-4));
          float far = max(w.x, w.y);
          vec3 c = vec3(0.0);
          if (far < 0.4) c = area(q, w, dx, dy);
          else {                             // small: 16 looks over a wide pixel, else fine patterns beat against the screen's own
            float sum = 0.0;
            for (int i = 0; i < 4; i++) for (int j = 0; j < 4; j++) {
              vec2 o = (vec2(i, j) - 1.5) * 0.6, k = 1.0 - abs(o) * 0.6;
              c += area(q + dx * o.x + dy * o.y, w * 0.6, dx * 0.85, dy * 0.85) * k.x * k.y; sum += k.x * k.y;
            }
            c /= sum;
          }
          vec2 on = (dots(q + w * 0.5) - dots(q - w * 0.5)) / (w * LIT);
          float each = mix(on.x * on.y * 0.6, 1.0, smoothstep(0.2, 0.5, far));       // from near the eye is used to it: no glare over the dots
          float facing = max(0.0, dot(normalize(vN), normalize(vV)));
          gl_FragColor = vec4(c * each * ${GLOW.toFixed(2)} * mix(0.55, 1.0, smoothstep(0.0, 0.6, facing)) + around[4] * 0.012 + 0.0005, 1.0); }`,
    });
    const bar = (a, b) => { const m = new THREE.Mesh(strip(a, b), body); body.side = THREE.DoubleSide; return m; };
    const end = (p) => { const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute([...at(p.wall, y0), ...at(p.face, y0), ...at(p.face, y1), ...at(p.wall, y1)], 3)); g.setAttribute('normal', new THREE.Float32BufferAttribute([0, 0, 1, 0, 0, 1, 0, 0, 1, 0, 0, 1], 3)); g.setIndex([0, 1, 2, 0, 2, 3]); return new THREE.Mesh(g, body); };
    this.meshes = [
      new THREE.Mesh(strip((p) => at(p.face, y1), (p) => at(p.face, y0)), face),
      bar((p) => at(p.wall, y0), (p) => at(p.face, y0)), bar((p) => at(p.wall, y1), (p) => at(p.face, y1)),
      end(pts[0]), end(pts[steps]),
    ];

    // For the room's light: the average of each eighth.
    const mids = Array.from({ length: PARTS }, (_, i) => pts[Math.round(((i + 0.5) / PARTS) * steps)]);
    this.light = { count: PARTS, offset: 0, run: 1, power: POWER / PARTS, rgb: new Float32Array(PARTS * 3), normals: mids.map((p) => p.n),
      points: Float32Array.from(mids.flatMap((p) => at(p.face.clone().addScaledVector(p.n, 0.01), (y0 + y1) / 2))) };
    this.sides = [];
    this.side(0);
  }

  // Each of two compared rooms has its picture. From here on it is about this one.
  side(k) {
    const { rows, cols } = this;
    if (!this.sides[k]) {
      const data = new Uint8Array(rows * cols * 4), map = new THREE.DataTexture(data, cols, rows, THREE.RGBAFormat, THREE.UnsignedByteType);
      map.colorSpace = THREE.SRGBColorSpace;
      map.magFilter = THREE.LinearFilter;
      map.minFilter = THREE.LinearMipmapLinearFilter;
      map.generateMipmaps = true;
      map.anisotropy = 8;
      map.needsUpdate = true;
      this.sides[k] = { data, map, shown: null, slow: undefined, rgb: new Float32Array(PARTS * 3) };
    }
    const s = this.now = this.sides[k];
    this.map.value = s.map;
    this.light.rgb.set(s.rgb);
  }

  swap() { this.side(1); this.sides.reverse(); }

  // keep: 0 shows it at once, towards 1 it follows slowly.
  show(px, keep = 0) {
    const { rows, cols, light, now } = this, { data } = now;
    if (px === now.shown && !keep) return;
    now.shown = px;
    if (keep) {
      const slow = now.slow ??= Float32Array.from(data);
      for (let i = 0; i < data.length; i++) data[i] = slow[i] = slow[i] * keep + (px ? px[i] : 0) * (1 - keep);
    } else {
      now.slow = undefined;
      if (px) data.set(px); else data.fill(0);
    }
    now.map.needsUpdate = true;
    const wide = cols / PARTS, n = (wide / 4) * (rows / 2);
    for (let part = 0; part < PARTS; part++) {
      let r = 0, g = 0, b = 0;
      for (let y = 0; y < rows; y += 2) for (let x = part * wide + (y >> 1) % 4, e = (part + 1) * wide; x < e; x += 4) {
        const k = (y * cols + x) * 4;
        r += TO_LIGHT[data[k]]; g += TO_LIGHT[data[k + 1]]; b += TO_LIGHT[data[k + 2]];
      }
      light.rgb[part * 3] = r / n; light.rgb[part * 3 + 1] = g / n; light.rgb[part * 3 + 2] = b / n;
    }
    now.rgb.set(light.rgb);
  }
}
