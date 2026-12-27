// Where the pictures go when two versions of a show are compared: beside each other, over each other,
// or as one picture cut by a line. The room is drawn from one scene; what differs is lit just before.
import { Pass } from 'three/addons/postprocessing/Pass.js';

const GAP = 2;

// [[x, y, width, height], ...] in CSS pixels from the top left. Half the picture each, so two cost no more than one.
export function places(w, h, two, way) {
  if (!two || way === 'line') return [[0, 0, w, h]];
  if (w > h) { const half = Math.floor((w - GAP) / 2); return [[0, 0, half, h], [w - half, 0, half, h]]; }
  const half = Math.floor((h - GAP) / 2);
  return [[0, 0, w, half], [0, h - half, w, half]];
}

// lit: one function per room that puts its light into the scene. Two of them share the picture, the
// second right of `cut` (0..1); every pixel is still drawn once.
export class RoomPass extends Pass {
  constructor(scene, camera) {
    super();
    Object.assign(this, { scene, camera, needsSwap: false, lit: [], cut: 0.5 });
  }

  render(renderer, _, to) {
    const auto = renderer.autoClear, two = this.lit.length > 1, at = two ? Math.round(to.width * this.cut) : to.width;
    renderer.autoClear = false;
    [[0, at], [at, to.width - at]].forEach(([x, wide], k) => {
      if (wide <= 0 || k >= this.lit.length) return;
      this.lit[k]();
      to.scissor.set(x, 0, wide, to.height);
      to.scissorTest = two;
      renderer.setRenderTarget(to);
      renderer.clear();
      renderer.render(this.scene, this.camera);
    });
    to.scissorTest = false;
    renderer.autoClear = auto;
  }
}
