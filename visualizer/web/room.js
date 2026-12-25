// The basement's shape and paint, built from room.json's "shell".
// Each surface is a flat rectangle facing into the room; some are cut to
// shape by `inside` (the raised ceiling and the hole for it).
import { Vector3 } from 'three';

export const KIND = { cream: 0, wall: 1, floor: 2, foam: 3, black: 4, front: 5, door: 6, bay: 7, booth: 8, tray: 9, soffit: 10 };
const CREAM = [0.74, 0.69, 0.6], ORANGE = [0.42, 0.125, 0.035], FOAM = [0.016, 0.016, 0.018],
  FLOOR = [0.3, 0.22, 0.13], BLACK = [0.02, 0.02, 0.021], WOOD = [0.055, 0.02, 0.012];
export const PAINT = { CREAM, ORANGE, FOAM, FLOOR, BLACK, WOOD };

// How far the tray's edge is from the front wall side, at x across the room.
export function bayEdge(t, x) {
  x = Math.abs(x);
  return x < t.x_corner ? t.z_mid + (t.z_corner - t.z_mid) * (x / t.x_corner) ** 2
    : t.z_corner + ((t.z_side - t.z_corner) * (x - t.x_corner)) / (t.half_width - t.x_corner);
}
export const inTray = (t, x, z) => Math.abs(x) < t.half_width && z < t.z_end && z > bayEdge(t, x);

export function buildRoom(room) {
  const S = room.shell, t = S.tray, [x0, x1] = S.x, [z0, z1] = S.z, so = S.soffit, top = S.ceiling, w = t.half_width;
  const out = [];
  // o: corner, u and v: edges, n: the way it faces
  const add = (name, kind, o, u, v, n, paint, inside) =>
    out.push({ name, kind, o: new Vector3(...o), u: new Vector3(...u), v: new Vector3(...v), n: new Vector3(...n).normalize(), paint, inside });
  const wallPaint = (p) => (p.y > S.rail ? ORANGE : CREAM);
  const upX = (name, kind, a, b, z, y0, y1, face, paint) => add(name, kind, [a, y0, z], [b - a, 0, 0], [0, y1 - y0, 0], [0, 0, face], paint);
  const upZ = (name, kind, a, b, x, y0, y1, face, paint) => add(name, kind, [x, y0, a], [0, 0, b - a], [0, y1 - y0, 0], [face, 0, 0], paint);
  const flat = (name, kind, xa, xb, za, zb, y, face, paint, inside) => add(name, kind, [xa, y, za], [xb - xa, 0, 0], [0, 0, zb - za], [0, face, 0], paint, inside);

  flat('floor', KIND.floor, x0, x1, z0, z1, 0, 1, () => FLOOR);
  flat('soffit', KIND.soffit, x0, x1, z0, z1, so, -1, () => CREAM, (p) => !inTray(t, p.x, p.z));
  flat('tray', KIND.tray, -w, w, t.z_mid, t.z_end, top, -1, () => CREAM, (p) => inTray(t, p.x, p.z));

  const pane = (p) => S.windows.some(([a, b]) => p.x > a && p.x < b) && p.y > S.window_sill;
  upX('front', KIND.front, x0, S.door_wall.x, z0, 0, so, 1, (p) => (pane(p) ? FOAM : wallPaint(p)));
  upZ('doorstep', KIND.wall, z0, S.door_wall.z, S.door_wall.x, 0, so, -1, wallPaint);
  upX('doorwall', KIND.door, S.door_wall.x, x1, S.door_wall.z, 0, so, 1, (p) => (p.x > S.door[0] && p.x < S.door[1] ? WOOD : wallPaint(p)));
  upZ('left', KIND.wall, S.door_wall.z, z1, x1, 0, so, -1, wallPaint);
  upX('back', KIND.wall, x0, x1, z1, 0, so, -1, wallPaint);
  const c = S.chimney;
  upZ('right-near', KIND.wall, z0, c.z[0], x0, 0, so, 1, wallPaint);
  upX('chimney-a', KIND.wall, x0, c.x, c.z[0], 0, so, -1, wallPaint);
  upZ('chimney', KIND.wall, c.z[0], c.z[1], c.x, 0, so, 1, wallPaint);
  upX('chimney-b', KIND.wall, x0, c.x, c.z[1], 0, so, 1, wallPaint);
  upZ('right-far', KIND.wall, c.z[1], z1, x0, 0, so, 1, wallPaint);

  // Upright sides of the raised ceiling
  upZ('fascia-left', KIND.foam, t.z_side, t.z_end, w, so, top, -1, () => FOAM);
  upZ('fascia-right', KIND.foam, t.z_side, t.z_end, -w, so, top, 1, () => FOAM);
  upX('fascia-back', KIND.foam, -w, w, t.z_end, so, top, -1, () => FOAM);
  const steps = [-w, -t.x_corner, -1.28, -0.85, -0.43, 0, 0.43, 0.85, 1.28, t.x_corner, w];
  for (let i = 0; i + 1 < steps.length; i++) {
    const a = [steps[i], bayEdge(t, steps[i])], b = [steps[i + 1], bayEdge(t, steps[i + 1])];
    const dx = b[0] - a[0], dz = b[1] - a[1];
    add(`bay${i}`, KIND.bay, [a[0], so, a[1]], [dx, 0, dz], [0, top - so, 0], [-dz, 0, dx], () => FOAM);
  }
  S.beams.forEach(([a, b], i) => {
    const y = S.beam_bottom;
    flat(`beam${i}`, KIND.cream, -w, w, a, b, y, -1, () => CREAM);
    upX(`beam${i}-front`, KIND.cream, -w, w, a, y, top, -1, () => CREAM);
    upX(`beam${i}-back`, KIND.cream, -w, w, b, y, top, 1, () => CREAM);
  });
  const box = (name, kind, [xa, xb], [za, zb], h) => {
    upX(`${name}-front`, kind, xa, xb, zb, 0, h, 1, () => BLACK);
    upX(`${name}-rear`, KIND.black, xa, xb, za, 0, h, -1, () => BLACK);
    upZ(`${name}-left`, KIND.black, za, zb, xb, 0, h, 1, () => BLACK);
    upZ(`${name}-right`, KIND.black, za, zb, xa, 0, h, -1, () => BLACK);
    flat(`${name}-top`, KIND.black, xa, xb, za, zb, h, 1, () => BLACK);
  };
  box('booth', KIND.booth, room.booth.x, room.booth.z, room.booth.top);
  S.platforms.forEach((p, i) => box(`platform${i}`, KIND.black, p.x, p.z, p.y));
  return out;
}

// Room geometry and paint for the shaders. Shapes match the functions above.
export function shellGLSL(room) {
  const S = room.shell, t = S.tray, b = room.booth, f = (x) => Number(x).toFixed(4);
  const [w1, w2] = S.windows;
  return /* glsl */`
  float bayEdge(float x) { x = abs(x);
    return x < ${f(t.x_corner)} ? ${f(t.z_mid)} + ${f(t.z_corner - t.z_mid)} * (x / ${f(t.x_corner)}) * (x / ${f(t.x_corner)})
      : ${f(t.z_corner)} + (x - ${f(t.x_corner)}) * ${f((t.z_side - t.z_corner) / (t.half_width - t.x_corner))}; }
  float trayEdge(vec2 q) { return min(min(${f(t.half_width)} - abs(q.x), ${f(t.z_end)} - q.y), (q.y - bayEdge(q.x)) * 0.8); }  // >0 inside
  // Can light at a get to p? Checks the edge of the raised ceiling and the booth.
  float clear(vec3 a, vec3 p) {
    float ok = 1.0;
    if (a.y > ${f(S.soffit)} && p.y < ${f(S.soffit)} + 0.0005) {
      vec3 q = mix(a, p, (a.y - ${f(S.soffit)}) / (a.y - p.y));
      ok = smoothstep(-0.015, 0.015, trayEdge(q.xz));
    }
    vec3 lo = vec3(${f(b.x[0])}, -1.0, ${f(b.z[0])}), hi = vec3(${f(b.x[1])}, ${f(b.top)}, ${f(b.z[1])}), d = p - a;
    d += vec3(1e-5); vec3 u = (lo - a) / d, v = (hi - a) / d, mn = min(u, v), mx = max(u, v);
    float near = max(max(mn.x, mn.y), mn.z), far = min(min(mx.x, mx.y), mx.z);
    if (near < far && near > 0.0 && near < 0.985) ok = 0.0;
    return ok;
  }
  float h21(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
  float noise(vec2 p) { vec2 i = floor(p), g = fract(p); g = g * g * (3.0 - 2.0 * g);
    return mix(mix(h21(i), h21(i + vec2(1, 0)), g.x), mix(h21(i + vec2(0, 1)), h21(i + vec2(1, 1)), g.x), g.y); }
  float line(float x, float at, float w) { return 1.0 - smoothstep(w, w + 0.006, abs(x - at)); }
  float box(vec2 p, vec2 a, vec2 b) { vec2 s = smoothstep(a - 0.003, a + 0.003, p) * (1.0 - smoothstep(b - 0.003, b + 0.003, p)); return s.x * s.y; }
  vec3 wallPaint(float s, float y) {
    vec3 cream = vec3(${CREAM}), c = mix(cream, vec3(${ORANGE}), smoothstep(${f(S.rail)} - 0.003, ${f(S.rail)} + 0.003, y));
    c *= 1.0 - 0.45 * max(line(y, ${f(S.rail - 0.07)}, 0.004), max(line(y, ${f(S.rail - 0.32)}, 0.005), line(y, 0.17, 0.005)));
    return c * (1.0 - 0.3 * line(fract(s / 1.15) * 1.15, 0.5, 0.003) * step(y, ${f(S.rail - 0.07)}));
  }
  vec3 foam(float s, float y) {      // 30 cm tiles, ribs turned alternate ways
    vec2 q = vec2(s, y - ${f(S.soffit)}) / 0.305; float turn = mod(floor(q.x) + floor(q.y), 2.0);
    float rib = abs(fract((turn > 0.5 ? s : y) / 0.034) - 0.5) * 2.0;
    vec2 e = abs(fract(q) - 0.5); return vec3(${FOAM}) * (0.35 + 1.9 * rib) * (1.0 - 0.6 * smoothstep(0.485, 0.495, max(e.x, e.y)));
  }
  vec3 paint(int kind, vec3 p, vec3 n, sampler2D logo, out vec3 emit) {
    emit = vec3(0.0);
    float s = abs(n.x) > abs(n.z) ? p.z : p.x, y = p.y; vec3 cream = vec3(${CREAM});
    if (kind == ${KIND.wall}) return wallPaint(s, y);
    if (kind == ${KIND.floor}) { vec2 g = abs(fract(p.xz / 0.305) - 0.5);
      return vec3(${FLOOR}) * (0.55 + 0.55 * noise(p.xz * 2.1) + 0.35 * noise(p.xz * 26.0)) * (0.85 + 0.2 * h21(floor(p.xz / 0.305))) * (1.0 - 0.25 * smoothstep(0.488, 0.496, max(g.x, g.y))); }
    if (kind == ${KIND.foam} || kind == ${KIND.bay}) {
      float lip = max(1.0 - smoothstep(${f(S.soffit + 0.035)}, ${f(S.soffit + 0.04)}, y), smoothstep(${f(S.ceiling - 0.11)}, ${f(S.ceiling - 0.105)}, y));
      vec3 c = foam(s, y);
      if (kind == ${KIND.bay}) {
        float on = box(vec2(p.x, y), vec2(-${f(S.led_screen.half_width)}, ${f(S.led_screen.y[0])}), vec2(${f(S.led_screen.half_width)}, ${f(S.led_screen.y[1])}));
        c = mix(c, cream, 1.0 - smoothstep(${f(S.led_screen.half_width + 0.1)}, ${f(S.led_screen.half_width + 0.11)}, abs(p.x)));
        c = mix(c, vec3(0.012, 0.013, 0.016), on); lip *= 1.0 - on;
      }
      return mix(c, cream * (1.0 - 0.3 * line(y, ${f(S.ceiling - 0.05)}, 0.004)), lip);
    }
    if (kind == ${KIND.black}) return vec3(${BLACK}) * (0.7 + 0.6 * noise(p.xz * 9.0 + y * 7.0));
    if (kind == ${KIND.front}) {
      vec3 c = wallPaint(s, y);
      vec4 w[2]; w[0] = vec4(${f(w1[0])}, ${f(w1[1])}, 0, 0); w[1] = vec4(${f(w2[0])}, ${f(w2[1])}, 0, 0);
      for (int i = 0; i < 2; i++) {
        c = mix(c, cream, box(p.xy, vec2(w[i].x - 0.11, ${f(S.window_sill - 0.13)}), vec2(w[i].y + 0.11, 9.0)));
        c *= 1.0 - 0.5 * box(p.xy, vec2(w[i].x - 0.14, ${f(S.window_sill - 0.035)}), vec2(w[i].y + 0.14, ${f(S.window_sill - 0.025)}));
        c = mix(c, foam(s, y) * 0.8, box(p.xy, vec2(w[i].x, ${f(S.window_sill)}), vec2(w[i].y, 9.0)));
      }
      return c;
    }
    if (kind == ${KIND.door}) {
      vec3 c = wallPaint(s, y), wood = vec3(${WOOD}) * (0.75 + 0.5 * noise(vec2(p.x * 40.0, y * 2.5)));
      float a = ${f(S.door[0])}, b = ${f(S.door[1])}, m = (a + b) * 0.5, hw = (b - a) * 0.5;
      c = mix(c, wood * 0.8, box(p.xy, vec2(a - 0.12, -1.0), vec2(b + 0.12, 9.0)));
      float leaf = box(p.xy, vec2(a, 0.01), vec2(b, ${f(S.door[2])})); c = mix(c, wood, leaf);
      vec2 q = abs(vec2(p.x - m, 0.0)); float inset = abs(q.x - hw * 0.68);
      c *= 1.0 - 0.6 * leaf * (1.0 - smoothstep(0.008, 0.014, inset)) * step(0.2, y) * step(y, ${f(S.door[2] - 0.15)});
      c = mix(c, vec3(0.012), box(p.xy, vec2(a + 0.05, 1.0), vec2(b - 0.05, 1.07)));
      float sign = box(p.xy, vec2(b + 0.08, 2.22), vec2(b + 0.35, 2.41));
      vec2 e = (p.xy - vec2(b + 0.08, 2.22)) / vec2(0.27, 0.19), l = vec2(fract((e.x - 0.1) / 0.205), (e.y - 0.2) / 0.6); float k = floor((e.x - 0.1) / 0.205), on = 0.0;
      if (l.y > 0.0 && l.y < 1.0 && k >= 0.0 && k < 4.0 && l.x < 0.8) { vec2 z = vec2(l.x / 0.8, l.y);
        if (k == 0.0) on = max(step(z.x, 0.28), max(step(abs(z.y - 0.5), 0.09), step(0.41, abs(z.y - 0.5))));
        if (k == 1.0) on = step(abs(abs(z.x - 0.5) - abs(z.y - 0.5)), 0.15);
        if (k == 2.0) on = step(abs(z.x - 0.5), 0.16);
        if (k == 3.0) on = max(step(abs(z.x - 0.5), 0.15), step(0.82, z.y)); }
      emit = vec3(0.75, 0.012, 0.015) * sign * on; return mix(c, vec3(0.1), sign);
    }
    if (kind == ${KIND.booth}) {
      vec2 q = (p.xy - vec2(${f(b.logo[0])}, ${f(b.logo[1])})) / vec2(${f(b.logo[2] - b.logo[0])}, ${f(b.logo[3] - b.logo[1])});
      vec3 c = vec3(${BLACK}) * (0.8 + 0.4 * noise(p.xy * 11.0)) * (1.0 - 0.6 * line(y, 0.49, 0.004));
      return c + (q.x > 0.0 && q.x < 1.0 && q.y > 0.0 && q.y < 1.0 ? vec3(0.78) * pow(texture2D(logo, q).r, 2.0) : vec3(0.0));
    }
    return cream * (0.94 + 0.1 * noise(p.xz * 1.3));
  }`.replace(/vec3\(([^()]*,[^()]*)\)/g, (m, a) => `vec3(${a.split(',').map((x) => (/^\s*-?\d+$/.test(x) ? `${x}.0` : x)).join(',')})`);
}
