// Everything visible in the 3D view.
import * as THREE from 'three';
import { RoomLight } from './light.js';
import { Mover } from './movers.js';
import { KIND, shellGLSL } from './room.js';
import { LedScreen } from './screen.js';
import { Ghost } from './ghost.js';

const MAX_SPOTS = 36;            // 12 heads, three beams each through a prism
const LED_POWER = 0.055;         // relative brightness, set by eye
const SPOT_POWER = 26;
const V = (a) => new THREE.Vector3(...a);

const spotsGLSL = (room) => /* glsl */`
  uniform float ambient;                    // a trace of light, so nothing is pure black
  uniform int spotCount;
  uniform vec3 spotPos[${MAX_SPOTS}];
  uniform vec3 spotDir[${MAX_SPOTS}];
  uniform vec3 spotColor[${MAX_SPOTS}];
  uniform vec2 spotShape[${MAX_SPOTS}];   // tan(half angle), gobo
  ${shellGLSL(room)}
  float gobo(int g, vec2 q) {
    float r = length(q);
    if (g == 1) { vec2 c = abs(fract(q * 2.2 + 0.5) - 0.5); return smoothstep(0.34, 0.26, length(c)); }
    if (g == 2) return smoothstep(0.1, 0.18, abs(fract(q.x * 2.2) - 0.5));
    if (g == 3) return smoothstep(0.45, 0.6, fract(sin(dot(floor(q * 3.0 + 9.0), vec2(12.9, 78.2))) * 43758.5) + 0.12);
    if (g == 4) return smoothstep(0.02, -0.06, r - (0.55 + 0.4 * cos(atan(q.y, q.x) * 5.0)));
    return 1.0;
  }
  vec3 spots(vec3 p, vec3 n) {
    vec3 sum = vec3(0.0);
    for (int i = 0; i < ${MAX_SPOTS}; i++) {
      if (i >= spotCount) break;
      vec3 v = p - spotPos[i];
      float along = dot(v, spotDir[i]);
      if (along <= 0.05) continue;
      vec3 side = v - spotDir[i] * along;
      float R = along * spotShape[i].x + 0.03;
      float r = length(side) / R;
      if (r > 1.15) continue;
      vec3 a = normalize(cross(spotDir[i], abs(spotDir[i].y) > 0.95 ? vec3(1.0, 0.0, 0.0) : vec3(0.0, 1.0, 0.0)));
      vec2 q = vec2(dot(side, a), dot(side, cross(a, spotDir[i]))) / R;
      float edge = smoothstep(1.1, 0.82, r) * (1.0 - 0.3 * r * r);
      float facing = max(0.0, dot(n, -spotDir[i])) * edge * gobo(int(spotShape[i].y + 0.5), q);
      if (facing > 0.0) sum += spotColor[i] * facing * clear(spotPos[i], p) / (along * along + 0.3);
    }
    return sum;
  }`;

export class Stage {
  constructor(room) {
    this.room = room;
    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color(0x000000);
    this.labels = [];
    this.placeLeds();
    // Two rooms at most, to compare: everything is shared but what changes with the light. Each is brought up to
    // date with update() right before it is drawn.
    this.sides = [this.side(), this.side()];
    this.movers = this.sides[0].movers;
    this.rgb = new Float32Array(this.nLeds * 3);
    this.shared = {
      spotCount: { value: 0 }, ambient: { value: 0.0025 },
      spotPos: { value: this.vectors() }, spotDir: { value: this.vectors() }, spotColor: { value: this.vectors() },
      spotShape: { value: Array.from({ length: MAX_SPOTS }, () => new THREE.Vector2()) },
    };
    this.haze = 0;
    this.spots = spotsGLSL(room);
    this.objects = [];                       // small things, lit as a whole
    this.buildLeds();
    this.buildObjects();
    this.buildMovers();
    this.screen = new LedScreen(room, (tone, at) => this.lit(tone, at));
    this.scene.add(...this.screen.meshes);
    this.ghost = new Ghost(room, (tone, at) => this.lit(tone, at), this.fronts);
    this.scene.add(this.ghost.group);
    this.labels.push({ text: 'Screen', at: this.screen.middle.clone().add(V([0, -0.22, 0])) });
    // Two ceiling fixtures and the downlights round the edge
    const down = V([0, -1, 0]), lamps = [];
    for (const [a, b, z] of room.shell.room_lights) for (let i = 0; i < 4; i++) lamps.push({ c: V([a + ((b - a) * (i + 0.5)) / 4, room.shell.ceiling - 0.06, z]), n: down, power: 6 });
    for (const [x, z] of [[-2.5, 1.3], [-0.7, 0.3], [0.75, 0.3], [2.3, 1.6], [2.3, 4.5], [2.3, 7.4], [-2.5, 5.4], [-2.5, 7.8]]) lamps.push({ c: V([x, room.shell.soffit - 0.02, z]), n: down, power: 4 });
    this.light = new RoomLight(room, [
      { count: this.nCeiling, offset: 0, points: this.ledPos, normal: down },
      { count: this.nTriangle, offset: this.nCeiling, points: this.ledPos.subarray(this.nCeiling * 3), normal: V(room.triangle.facing) },
      this.screen.light,
    ], lamps, this.objects.map((o) => ({ c: o.at })));
    this.buildRoom();
  }

  side() {
    const { room } = this;
    return { movers: room.movers.map((m) => new Mover(m, room.profiles[m.profile], room.dmx_window.first)), rgb: new Float32Array(this.nLeds * 3), glow: undefined, late: false };
  }

  // What was left is on the right now, heads and all.
  swap() { this.sides.reverse(); this.screen.swap(); }

  vectors() { return Array.from({ length: MAX_SPOTS }, () => new THREE.Vector3()); }

  placeLeds() {
    const { ceiling: c, triangle: t } = this.room;
    this.nCeiling = c.strips * c.leds_per_strip;
    this.nTriangle = t.leds;
    this.nLeds = this.nCeiling + this.nTriangle;
    const pos = this.ledPos = new Float32Array(this.nLeds * 3);
    let k = 0;
    for (let s = 0; s < c.strips; s++) {
      const z = c.z_first + ((c.z_last - c.z_first) * s) / (c.strips - 1);
      const leftFirst = c.first_led_at_dj_left !== c.row_flip[s];
      for (let i = 0; i < c.leds_per_strip; i++, k += 3) {
        const x = (i / (c.leds_per_strip - 1) - 0.5) * c.strip_length;
        pos[k] = leftFirst ? -x : x; pos[k + 1] = c.y; pos[k + 2] = z;
      }
      this.labels.push({ text: `Strip ${s}`, at: V([c.strip_length / 2 + 0.12, c.y, z]) });
    }
    const corner = t.corners.map(V), edge = corner.map((p, i) => p.distanceTo(corner[(i + 1) % 3]));
    const total = edge[0] + edge[1] + edge[2], p = new THREE.Vector3();
    for (let i = 0; i < t.leds; i++, k += 3) {
      let d = (i / t.leds) * total, e = 0;
      while (e < 2 && d > edge[e]) d -= edge[e++];
      p.lerpVectors(corner[e], corner[(e + 1) % 3], d / edge[e]).toArray(pos, k);
    }
    this.labels.push({ text: 'Triangle', at: corner[2].clone().add(V([0, -0.25, 0])) });
  }

  buildRoom() {
    const logo = this.logo = new THREE.TextureLoader().load('logo.png');
    logo.anisotropy = 8;
    for (const s of this.light.surfaces) {
      const g = new THREE.BufferGeometry(), c = s.o;
      const pts = [c, c.clone().add(s.u), c.clone().add(s.u).add(s.v), c.clone().add(s.v)];
      g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(pts.flatMap((p) => p.toArray())), 3));
      g.setAttribute('uv', new THREE.BufferAttribute(new Float32Array(s.curve ? [0.25, 0, 0.75, 0, 0.75, 1, 0.25, 1] : [0, 0, 1, 0, 1, 1, 0, 1]), 2));
      const inward = new THREE.Vector3().crossVectors(s.u, s.v).dot(s.n) > 0;
      g.setIndex(inward ? [0, 1, 2, 0, 2, 3] : [0, 2, 1, 0, 3, 2]);
      const cut = s.kind === KIND.tray ? 'if (trayEdge(vP.xz) < 0.0) discard;' : s.kind === KIND.soffit ? 'if (trayEdge(vP.xz) > 0.0) discard;' : '';
      this.scene.add(new THREE.Mesh(g, new THREE.ShaderMaterial({
        uniforms: { ...this.shared, map: { value: s.tex }, logo: { value: logo }, n: { value: s.n } },
        vertexShader: `varying vec2 vUv; varying vec3 vP;
          void main() { vUv = uv; vP = position; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`,
        fragmentShader: `uniform sampler2D map, logo; uniform vec3 n; varying vec2 vUv; varying vec3 vP; ${this.spots}
          void main() { ${cut}
            vec4 l = texture2D(map, vUv); vec3 emit, a = paint(${s.kind}, vP, n, logo, emit);
            gl_FragColor = vec4(a * (l.rgb / max(l.a, 0.05) + ambient + spots(vP, n)) + emit, 1.0); }`,
      })));
    }
  }

  buildLeds() {
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(this.ledPos, 3));
    this.ledColor = new THREE.BufferAttribute(this.rgb, 3);
    this.ledColor.setUsage(THREE.DynamicDrawUsage);
    g.setAttribute('color', this.ledColor);
    this.ledUniforms = { scale: { value: 800 } };
    this.scene.add(new THREE.Points(g, new THREE.ShaderMaterial({
      uniforms: this.ledUniforms, vertexColors: true, transparent: true, blending: THREE.AdditiveBlending, depthWrite: false,
      vertexShader: `uniform float scale; varying vec3 c; varying float k;
        void main() { vec4 p = modelViewMatrix * vec4(position, 1.0); gl_Position = projectionMatrix * p;
          float s = 0.022 * scale / -p.z; gl_PointSize = clamp(s, 1.6, 26.0); k = min(1.0, s / 1.6); c = color; }`,
      fragmentShader: `varying vec3 c; varying float k;
        void main() { float r = length(gl_PointCoord - 0.5) * 2.0; if (r > 1.0) discard;
          gl_FragColor = vec4(c * 3.2 * k * (1.0 - r * r) , 1.0); }`,
    })));
    // The strips' own backing, so the rig is visible when it is dark.
    const { ceiling: c, triangle: t } = this.room;
    const dark = new THREE.MeshBasicMaterial({ color: 0x050505 });
    for (let s = 0; s < c.strips; s++) {
      const bar = new THREE.Mesh(new THREE.BoxGeometry(c.strip_length, 0.012, 0.02), dark);
      bar.position.set(0, c.y + 0.012, c.z_first + ((c.z_last - c.z_first) * s) / (c.strips - 1));
      this.scene.add(bar);
    }
    t.corners.forEach((p, i) => {            // white pipe, LEDs underneath
      const a = V(p), b = V(t.corners[(i + 1) % 3]), mid = a.clone().lerp(b, 0.5), up = V(t.facing).multiplyScalar(-0.026);
      const pipe = new THREE.Mesh(new THREE.CylinderGeometry(0.023, 0.023, a.distanceTo(b), 12).rotateX(Math.PI / 2), this.lit([0.6, 0.58, 0.54], mid));
      pipe.position.copy(mid).add(up);
      pipe.lookAt(b.clone().add(up));
      this.scene.add(pipe);
    });
    this.lampMaterial = new THREE.MeshBasicMaterial({ color: 0xffffff });
    for (const [x0, x1, z] of this.room.shell.room_lights) {
      const bar = new THREE.Mesh(new THREE.BoxGeometry(x1 - x0, 0.03, 0.065), this.lampMaterial);
      bar.position.set((x0 + x1) / 2, this.room.shell.ceiling - 0.015, z);
      this.scene.add(bar);
    }
  }

  lit(tone, at) {
    const around = Array.from({ length: 6 }, () => new THREE.Vector3());
    const m = new THREE.ShaderMaterial({
      uniforms: { ...this.shared, around: { value: around }, tone: { value: new THREE.Color(...tone) } },
      vertexShader: `varying vec3 vN, vP;
        void main() { vec4 w = modelMatrix * vec4(position, 1.0); vP = w.xyz; vN = mat3(modelMatrix) * normal;
          gl_Position = projectionMatrix * viewMatrix * w; }`,
      fragmentShader: `uniform vec3 around[6], tone; varying vec3 vN, vP; ${this.spots}
        void main() { vec3 n = normalize(vN), k = n * n;
          vec3 e = k.x * (n.x > 0.0 ? around[0] : around[1]) + k.y * (n.y > 0.0 ? around[2] : around[3]) + k.z * (n.z > 0.0 ? around[4] : around[5]);
          gl_FragColor = vec4(tone * (e + ambient + spots(vP, n)), 1.0); }`,
    });
    this.objects.push({ around, at: at.clone() });
    return m;
  }

  buildObjects() {
    const { booth, people, shell } = this.room, [bx0, bx1] = booth.x, [bz0, bz1] = booth.z, mid = (bx0 + bx1) / 2;
    const add3 = (geo, tone, x, y, z, ry = 0) => {
      const m = new THREE.Mesh(geo, this.lit(tone, V([x, y, z])));
      m.position.set(x, y, z); m.rotation.y = ry;
      this.scene.add(m);
      return m;
    };
    const deckAt = V([mid, booth.top + 0.25, bz0 + 0.4]);
    for (const [x, w, h] of [[-0.62, 0.4, 0.09], [0, 0.34, 0.11], [0.62, 0.4, 0.09]]) {
      const deck = new THREE.Mesh(new THREE.BoxGeometry(w, h, 0.42), this.lit([0.03, 0.03, 0.032], deckAt));
      deck.position.set(mid + x, booth.top + h / 2, bz0 + 0.4);
      this.scene.add(deck);
    }
    const glass = this.glass = new THREE.MeshBasicMaterial({ color: 0xbfd0d0, transparent: true, opacity: 0.035, side: THREE.DoubleSide, depthWrite: false });
    for (const [w, x, z, ry] of [[bx1 - bx0, mid, bz1 - 0.03, 0], [0.5, bx0 + 0.03, bz1 - 0.28, Math.PI / 2], [0.5, bx1 - 0.03, bz1 - 0.28, Math.PI / 2]]) {
      const g = new THREE.Mesh(new THREE.PlaneGeometry(w, 0.24), glass);
      g.position.set(x, booth.top + 0.12, z); g.rotation.y = ry;
      this.scene.add(g);
      if (!ry) this.fronts = g;             // the ghost takes its place
    }
    const black = [0.022, 0.022, 0.024];
    add3(new THREE.BoxGeometry(0.36, 0.66, 0.36), black, shell.x[0] + 0.62, 1.88, 0.75, 0.6);        // speaker on its stand
    add3(new THREE.CylinderGeometry(0.018, 0.018, 1.55, 8), black, shell.x[0] + 0.62, 0.78, 0.75);
    add3(new THREE.BoxGeometry(0.3, 0.6, 0.34), black, shell.x[1] - 0.2, 1.75, 0.75, -0.6);
    for (const [x, z] of [[-1.98, 2.8], [1.98, 3.1]]) add3(new THREE.BoxGeometry(0.26, 0.17, 0.2), black, x, shell.soffit - 0.14, z);   // lasers, unlit
    this.people = new THREE.Group();
    const tones = [[0.3, 0.27, 0.25], [0.12, 0.13, 0.16], [0.42, 0.4, 0.38], [0.2, 0.12, 0.11], [0.1, 0.1, 0.11]];
    const add = (x, z, i, turn, floor = 0) => {
      const h = 1.62 + ((i * 37) % 10) * 0.022, at = V([x, floor + 1.1, z]), cloth = this.lit(tones[i % 5], at), skin = this.lit([0.42, 0.29, 0.22], at);
      const p = new THREE.Group();
      const part = (geo, mat, px, py, pz = 0, rz = 0) => { const m = new THREE.Mesh(geo, mat); m.position.set(px, py, pz); m.rotation.z = rz; p.add(m); };
      part(new THREE.SphereGeometry(0.105, 18, 14), skin, 0, h - 0.11);
      part(new THREE.CapsuleGeometry(0.155, h * 0.24, 6, 16), cloth, 0, h * 0.66);
      for (const s of [-1, 1]) {
        part(new THREE.CapsuleGeometry(0.072, h * 0.38, 4, 10), cloth, s * 0.09, h * 0.24);
        part(new THREE.CapsuleGeometry(0.045, h * 0.28, 4, 10), i % 3 ? cloth : skin, s * 0.24, h * 0.62, 0.02, s * 0.16);
      }
      p.position.set(x, floor, z);
      p.rotation.y = turn;
      this.people.add(p);
    };
    this.dj = new THREE.Vector3(mid, booth.dj_floor, bz0 - 0.4);
    add(mid, this.dj.z, 1, 0, booth.dj_floor);
    people.forEach(([x, z], i) => add(x, z, i + 2, Math.PI + ((i * 53) % 9) * 0.12 - 0.5));
    this.scene.add(this.people);
  }

  buildMovers() {
    const cone = new THREE.CylinderGeometry(1, 0, 1, 28, 1, true).translate(0, 0.5, 0).rotateX(Math.PI / 2);
    this.beams = Array.from({ length: MAX_SPOTS }, () => {
      const m = new THREE.Mesh(cone, new THREE.ShaderMaterial({
        uniforms: { color: { value: new THREE.Vector3() }, haze: { value: 0 }, len: { value: 1 } },
        transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.DoubleSide,
        vertexShader: `varying vec3 vN, vV; varying float d; uniform float len;
          void main() { vec4 p = modelViewMatrix * vec4(position, 1.0); vN = normalMatrix * normal; vV = -p.xyz; d = position.z * len; gl_Position = projectionMatrix * p; }`,
        fragmentShader: `varying vec3 vN, vV; varying float d; uniform vec3 color; uniform float haze;
          void main() { float f = abs(dot(normalize(vN), normalize(vV)));
            gl_FragColor = vec4(color * haze * pow(f, 1.6) / (0.6 + d * 0.55), 1.0); }`,
      }));
      m.visible = false;
      this.scene.add(m);
      return m;
    });
    const body = new THREE.BoxGeometry(0.24, 0.09, 0.2), head = new THREE.CylinderGeometry(0.068, 0.085, 0.22, 20).rotateX(Math.PI / 2);
    const arm = new THREE.BoxGeometry(0.035, 0.21, 0.1), bridge = new THREE.BoxGeometry(0.24, 0.035, 0.11);
    for (const m of this.movers) {
      const mat = this.lit([0.035, 0.035, 0.038], m.position);
      const base = new THREE.Mesh(body, mat);
      base.position.copy(m.position).add(V([0, m.spec.profile === 'mid11' ? 0.16 : 0.2, 0]));
      m.yoke = new THREE.Group();
      for (const side of [-1, 1]) { const a = new THREE.Mesh(arm, mat); a.position.set(side * 0.105, 0.045, 0); m.yoke.add(a); }
      const cross = new THREE.Mesh(bridge, mat); cross.position.y = 0.137; m.yoke.add(cross);
      m.yoke.position.copy(m.position);
      m.head = new THREE.Mesh(head, mat);
      m.head.position.copy(m.position);
      m.lens = new THREE.Mesh(new THREE.CircleGeometry(0.058, 24), new THREE.ShaderMaterial({
        uniforms: { color: { value: new THREE.Vector3() } },
        vertexShader: `varying vec3 vN, vV; void main() { vec4 p = modelViewMatrix * vec4(position, 1.0); vN = normalMatrix * normal; vV = -p.xyz; gl_Position = projectionMatrix * p; }`,
        fragmentShader: `varying vec3 vN, vV; uniform vec3 color;
          void main() { float f = max(0.0, dot(normalize(vN), normalize(vV))); gl_FragColor = vec4(color * (0.9 + 60.0 * pow(f, 90.0)) + 0.004, 1.0); }`,
      }));
      if (m.spec.profile === 'mid11') for (const o of [base, m.yoke, m.head, m.lens]) o.scale.setScalar(0.8);
      m.lensAt = m.spec.profile === 'mid11' ? 0.09 : 0.112;
      this.scene.add(base, m.yoke, m.head, m.lens);
      this.labels.push({ text: m.spec.name, at: m.position.clone().add(V([0, -0.28, 0])) });
    }
    for (const side of this.sides) side.movers.forEach((m, i) => {
      const { yoke, head, lens, lensAt } = this.movers[i];
      Object.assign(m, { yoke, head, lens, lensAt, end: new THREE.Vector3(), reach: null });
    });
    this.look = new THREE.Vector3();
  }

  // bytes: one frame, or null for darkness. dt: show time. soft: smooth flashes.
  // picture: what is on the LED screen (see screen.js), null for darkness, undefined to leave it.
  // side: which of the two rooms.
  update(bytes, dt, { jump = false, soft = false, picture = null, side: which = 0 } = {}) {
    const { nLeds } = this, side = this.sides[which], { rgb, movers } = side;
    const keep = soft && !jump ? Math.exp(-dt / 0.3) : 0, add = (1 - keep) / 255;
    for (let i = 0, n = nLeds * 3; i < n; i++) rgb[i] = rgb[i] * keep + (bytes ? bytes[i] * add : 0);
    this.rgb.set(rgb);
    this.ledColor.needsUpdate = true;
    this.screen.side(which);
    if (picture !== undefined) this.screen.show(picture, side.late ? 0 : keep);      // one that had to load comes at once
    side.late = picture === undefined;

    const dmx = bytes ? bytes.subarray(nLeds * 3) : this.noDmx ??= new Uint8Array(this.room.dmx_window.count);
    const u = this.shared;
    let k = 0;
    for (const m of movers) {
      const before = [...m.color], was = m.level;
      m.update(dmx, dt, jump);
      if (keep) { for (let c = 0; c < 3; c++) m.color[c] = before[c] * keep + m.color[c] * (1 - keep); m.level = was * keep + m.level * (1 - keep); }
      this.look.copy(m.position).add(m.dir);
      m.head.lookAt(this.look);
      m.yoke.rotation.y = -m.az;
      m.lens.position.copy(m.position).addScaledVector(m.dir, m.lensAt);
      m.lens.lookAt(this.look.addScaledVector(m.dir, 1));
      m.lens.material.uniforms.color.value.fromArray(m.color).multiplyScalar(4);
      m.reach = this.light.hit(m.position, m.dir);
      if (m.reach) m.end.copy(m.position).addScaledVector(m.dir, m.reach.t);
      if (m.level < 0.002) continue;
      const n = m.prism ? 3 : 1, tan = Math.tan((m.p.half_angle_deg * Math.PI) / 180);
      const a = new THREE.Vector3(0, Math.abs(m.dir.y) > 0.95 ? 0 : 1, Math.abs(m.dir.y) > 0.95 ? 1 : 0).cross(m.dir).normalize();
      const b = new THREE.Vector3().crossVectors(m.dir, a);
      for (let i = 0; i < n; i++, k++) {
        const d = u.spotDir.value[k].copy(m.dir);
        if (n > 1) { const t = m.spin + (i * 2 * Math.PI) / 3; d.addScaledVector(a, 0.075 * Math.cos(t)).addScaledVector(b, 0.075 * Math.sin(t)).normalize(); }
        u.spotPos.value[k].copy(m.position);
        u.spotColor.value[k].fromArray(m.color).multiplyScalar(SPOT_POWER / n);
        u.spotShape.value[k].set(tan, m.gobo);
        const beam = this.beams[k], hit = this.light.hit(m.position, d), len = hit ? hit.t : 10;
        beam.visible = this.haze > 0.001;
        beam.position.copy(m.position);
        beam.lookAt(this.look.copy(m.position).add(d));
        beam.scale.set(len * tan + 0.03, len * tan + 0.03, len);
        beam.material.uniforms.color.value.fromArray(m.color).multiplyScalar(1.5 / n);
        beam.material.uniforms.haze.value = this.haze;
        beam.material.uniforms.len.value = len;
      }
    }
    u.spotCount.value = k;
    for (; k < MAX_SPOTS; k++) this.beams[k].visible = false;

    side.glow ??= new Float32Array(this.light.glow.length);
    this.light.glow = side.glow;
    this.light.update(rgb, LED_POWER, movers, SPOT_POWER * Math.PI * Math.tan((2.6 * Math.PI) / 180) ** 2);
    this.objects.forEach((o, i) => this.light.around(i, o.around));
    const near = this.objects[0].around[4];              // the booth's glass shows only as much as there is light
    this.glass.color.setRGB(0.5, 0.62, 0.62).multiplyScalar(Math.min(1, 0.06 + 0.4 * (near.x + near.y + near.z)));
  }

  roomLights(level) {
    this.light.lamp = level;
    this.lampMaterial.color.setRGB(1, 0.94, 0.85).multiplyScalar(0.02 + 5 * level);
  }
}
