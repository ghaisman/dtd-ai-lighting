// An idea for a new light: a Pepper's ghost on the booth. An LED panel lies flat on the front edge, facing up; a clear
// pane leans over it at 45 degrees, its top towards the crowd. Whoever stands in front sees the panel's picture upright
// in the air, just behind the pane. Black is nothing at all: the DJ shows through it.
import * as THREE from 'three';

const BRIGHT = 0.95;             // beside the LED screen's 1.7: a bright panel in a pane with a thin mirror film
const LIP = 0.03;                // hides the panel from the crowd

export class Ghost {
  constructor(room, lit, front) {
    const { rows, cols, width: wide } = room.ghost, { booth } = room, [x0, x1] = booth.x, z1 = booth.z[1], mid = (x0 + x1) / 2;
    const deep = (wide * rows) / cols, y = booth.top + 0.012, foot = z1 - deep;       // where the pane stands
    this.front = front;
    this.group = new THREE.Group();
    this.group.visible = false;
    const px = this.px = new Uint8Array(rows * cols * 4), map = this.map = new THREE.DataTexture(px, cols, rows, THREE.RGBAFormat, THREE.UnsignedByteType);
    map.colorSpace = THREE.SRGBColorSpace;
    map.magFilter = THREE.LinearFilter; map.minFilter = THREE.LinearMipmapLinearFilter; map.generateMipmaps = true; map.anisotropy = 8; map.needsUpdate = true;

    // The picture hangs where the mirrored panel is: upright over the pane's foot. The pane is what lights up, so nothing
    // behind it can hide the picture: every point of it follows the line from the eye to the picture.
    const ghost = new THREE.ShaderMaterial({
      transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, side: THREE.DoubleSide,
      uniforms: { map: { value: map }, foot: { value: foot }, y0: { value: y }, deep: { value: deep }, left: { value: mid - wide / 2 }, wide: { value: wide } },
      vertexShader: `varying vec3 at; void main() { vec4 p = modelMatrix * vec4(position, 1.0); at = p.xyz; gl_Position = projectionMatrix * viewMatrix * p; }`,
      fragmentShader: `uniform sampler2D map; uniform float foot, y0, deep, left, wide; varying vec3 at;
        void main() {
          vec3 d = at - cameraPosition;                                   // from the eye on through the pane
          if (d.z > -0.001 || d.y - d.z < 0.0) discard;                   // from behind or above there is nothing to see
          vec3 p = at + d * ((foot - at.z) / d.z);
          vec2 uv = vec2((p.x - left) / wide, 1.0 - (p.y - y0) / deep);
          vec2 in1 = smoothstep(0.0, 0.004, uv) * smoothstep(0.0, 0.004, 1.0 - uv);
          vec3 c = texture2D(map, uv).rgb * in1.x * in1.y;
          uv.y += 0.05;                                                    // the pane's other side mirrors it once more, faintly
          if (uv.y < 1.0 && uv.x > 0.0 && uv.x < 1.0) c += 0.18 * texture2D(map, uv).rgb;
          gl_FragColor = vec4(c * ${BRIGHT.toFixed(2)}, 1.0); }`,
    });
    const tilted = (w, m) => { const p = new THREE.Mesh(new THREE.PlaneGeometry(w, deep * Math.SQRT2), m); p.position.set(mid, y + deep / 2, foot + deep / 2); p.rotation.x = Math.PI / 4; return p; };
    const show = tilted(wide + 0.02, ghost);
    show.renderOrder = 5;

    const glass = new THREE.MeshBasicMaterial({ color: 0x8fa5a8, transparent: true, opacity: 0.05, side: THREE.DoubleSide, depthWrite: false });
    const pane = tilted(wide + 0.02, glass);
    const edge = new THREE.Mesh(new THREE.BoxGeometry(wide + 0.02, 0.006, 0.006), new THREE.MeshBasicMaterial({ color: 0x1a2426 }));
    edge.position.set(mid, y + deep, foot + deep);
    const dark = lit([0.016, 0.016, 0.018], new THREE.Vector3(mid, y, z1 + 0.05));
    const lip = new THREE.Mesh(new THREE.BoxGeometry(wide + 0.03, LIP, 0.012), dark);
    lip.position.set(mid, booth.top + LIP / 2, z1 + 0.004);
    const bed = new THREE.Mesh(new THREE.BoxGeometry(wide, 0.012, deep), dark);
    bed.position.set(mid, booth.top + 0.006, foot + deep / 2);
    this.group.add(show, pane, edge, lip, bed);
    const side = (x1 - x0 - wide) / 2 - 0.02;                    // left and right of it the booth keeps its glass
    if (side > 0.05) for (const s of [-1, 1]) {
      const p = new THREE.Mesh(new THREE.PlaneGeometry(side, 0.24), front.material);
      p.position.set(mid + (s * (x1 - x0 - side)) / 2, booth.top + 0.12, z1 - 0.03);
      this.group.add(p);
    }
  }

  on(yes) { this.group.visible = yes; this.front.visible = !yes; }

  // px: sRGB bytes, four per pixel, or null for nothing.
  show(px) {
    if (px === this.shown) return;
    this.shown = px;
    if (px) this.px.set(px); else this.px.fill(0);
    this.map.needsUpdate = true;
  }
}
