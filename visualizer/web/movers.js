// DMX bytes -> where each moving head points and what light it makes.
import { Vector3 } from 'three';

// Rough colours of the wheel's glass filters, in linear light.
const GEL = {
  white: [1, 0.96, 0.9], red: [1, 0.02, 0.01], green: [0.05, 0.9, 0.08], blue: [0.03, 0.1, 1],
  magenta: [0.95, 0.04, 0.6], yellow: [1, 0.72, 0.03], orange: [1, 0.28, 0.02], cyan: [0.05, 0.8, 0.95],
};
export const GOBO_ID = { open: 0, dots: 1, lines: 2, break: 3, star: 4 };
const RAD = Math.PI / 180;

const nearest = (table, byte) =>
  Object.keys(table).reduce((a, b) => (Math.abs(table[b] - byte) < Math.abs(table[a] - byte) ? b : a));

export class Mover {
  constructor(spec, profile, first) {
    this.spec = spec;
    this.p = profile;
    this.at = spec.address - first;
    this.position = new Vector3(...spec.position);
    this.dir = new Vector3(0, -1, 0);
    this.color = [0, 0, 0];        // linear, 0..1, after dimmer and strobe
    this.level = 0;
    this.gobo = 0;
    this.prism = 0;                // 0 off, 1 on
    this.spin = 0;                 // prism angle
    this.pan = null;
    this.tilt = null;
    this.phase = 0;
  }

  // dt is show time since the last call. A jump (seek) lands instantly.
  update(dmx, dt, jump) {
    const { p, at } = this;
    const ch = (i) => dmx[at + i];
    const axis = ([hi, lo]) => (lo === undefined ? ch(hi) / 255 : (ch(hi) * 256 + ch(lo)) / 65535);
    const pan = axis(p.pan) * p.pan_deg, tilt = axis(p.tilt) * p.tilt_deg;
    if (this.pan === null || jump) { this.pan = pan; this.tilt = tilt; }
    else {
      const go = (from, to, max) => from + Math.max(-max * dt, Math.min(max * dt, to - from));
      this.pan = go(this.pan, pan, p.max_pan_deg_s);
      this.tilt = go(this.tilt, tilt, p.max_tilt_deg_s);
    }
    // Hanging head: tilt 0 is level, 90 degrees is straight down.
    // Pan up swings toward the DJ's right (-x) for heads that face the room.
    const az = (this.pan - this.spec.forward_pan * p.pan_deg) * RAD, el = this.tilt * RAD, f = this.spec.faces;
    this.az = az;
    this.dir.set(-Math.sin(az) * Math.cos(el) * f, -Math.sin(el), Math.cos(az) * Math.cos(el) * f);

    let level = ch(p.dimmer) / 255;
    const s = ch(p.strobe);
    if (s >= p.strobe_onset) {
      const [lo, hi] = p.strobe_hz;
      this.phase = (this.phase + dt * (lo + ((hi - lo) * (s - p.strobe_onset)) / (255 - p.strobe_onset))) % 1;
      if (this.phase > 0.35) level = 0;
    } else this.phase = 0;
    this.level = level;
    const gel = GEL[nearest(p.colors, ch(p.color))] || GEL.white;
    for (let i = 0; i < 3; i++) this.color[i] = gel[i] * level;
    this.gobo = GOBO_ID[nearest(p.gobos, ch(p.gobo))] || 0;
    const pr = ch(p.prism);
    this.prism = pr >= 100 ? 1 : 0;
    if (pr >= 128) {
      const speed = p.prism_inverted ? (255 - pr) / 127 : (pr - 128) / 127;
      this.spin = (this.spin + dt * (0.3 + 5 * speed)) % (2 * Math.PI);
    }
  }
}
