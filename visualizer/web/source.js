// Where frames come from: a saved show, or the live packet feed.
// A frame is bytes: ceiling RGB, triangle RGB, then the DMX window. The LED screen comes
// apart from it: screen(t) gives its picture (see screen.js), null for dark, undefined while it loads.
import { picture } from './screen.js';

export class Recording {
  static async open(id) {
    const base = `recordings/${id}/`;
    const r = await fetch(base + 'meta.json');
    if (!r.ok) throw new Error('This saved show could not be opened.');
    const meta = await r.json();
    return new Recording(base, meta);
  }

  constructor(base, meta) {
    this.base = base;
    this.meta = meta;
    this.seconds = meta.frames / meta.fps;
    this.parts = new Map();       // file index -> Uint8Array, or a Promise while loading
    this.sheets = new Map();      // the same for the screen: file index -> canvas
    this.pictured = null;         // [number, picture] on the screen now
  }

  async load(i) {
    const { files, bytes_per_frame: bpf } = this.meta;
    if (i < 0 || i >= files.length) return;
    if (this.parts.has(i)) return this.parts.get(i);
    const job = (async () => {
      const r = await fetch(this.base + files[i]);
      if (!r.ok) throw new Error('Part of this saved show is missing.');
      const bmp = await createImageBitmap(await r.blob(), { colorSpaceConversion: 'none', premultiplyAlpha: 'none' });
      const c = document.createElement('canvas');
      c.width = bmp.width; c.height = bmp.height;
      const g = c.getContext('2d', { willReadFrequently: true });
      g.drawImage(bmp, 0, 0);
      const px = g.getImageData(0, 0, c.width, c.height).data;
      const out = new Uint8Array(bmp.height * bpf);
      for (let y = 0, o = 0; y < bmp.height; y++) {
        let p = y * bmp.width * 4;
        for (let b = 0; b < bpf; p += 4) {
          for (let k = 0; k < 3 && b < bpf; k++, b++) out[o++] = px[p + k];
        }
      }
      bmp.close();
      this.parts.set(i, out);
      return out;
    })();
    this.parts.set(i, job);
    job.catch(() => this.parts.delete(i));
    return job;
  }

  async loadSheet(i) {
    const { files } = this.meta.screen;
    if (i < 0 || i >= files.length || this.sheets.has(i)) return;
    this.sheets.set(i, null);
    try {
      const r = await fetch(this.base + files[i]);
      if (!r.ok) throw new Error();
      const bmp = await createImageBitmap(await r.blob(), { colorSpaceConversion: 'none', premultiplyAlpha: 'none' });
      const c = document.createElement('canvas');
      c.width = bmp.width; c.height = bmp.height;
      c.getContext('2d', { willReadFrequently: true }).drawImage(bmp, 0, 0);
      bmp.close();
      this.sheets.set(i, c);
    } catch { setTimeout(() => this.sheets.delete(i), 2000); }        // again later; the other lights go on
  }

  screen(t) {
    const s = this.meta.screen;
    if (!s) return null;
    // The lights show frame floor(t * fps), so the screen shows what belongs to that frame, not to t.
    const f = Math.min(this.meta.frames - 1, Math.max(0, Math.floor(t * this.meta.fps)));
    const n = Math.min(s.frames - 1, Math.floor((f * s.fps) / this.meta.fps + 1e-6)), i = Math.floor(n / s.per_file);
    if (this.pictured?.[0] === n) return this.pictured[1];
    for (const k of [i, i + 1, i + 2]) if (!this.sheets.has(k)) this.loadSheet(k);
    for (const k of this.sheets.keys()) if (k < i - 1 || k > i + 4) this.sheets.delete(k);
    const sheet = this.sheets.get(i);
    if (!sheet) return undefined;
    this.pictured = [n, sheet.getContext('2d').getImageData(0, (n % s.per_file) * s.rows, s.cols, s.rows).data];
    return this.pictured[1];
  }

  // The frame at time t, or null while its part is still loading.
  frame(t) {
    const { frames, fps, rows_per_file: rows, bytes_per_frame: bpf } = this.meta;
    const f = Math.min(frames - 1, Math.max(0, Math.floor(t * fps)));
    const i = Math.floor(f / rows);
    const near = [i, i + 1];
    for (const k of near) if (!this.parts.has(k)) this.load(k).catch(() => {});
    for (const k of this.parts.keys()) if (Math.abs(k - i) > 3) this.parts.delete(k);
    const part = this.parts.get(i);
    if (!(part instanceof Uint8Array)) return null;
    const o = (f % rows) * bpf;
    return part.subarray(o, o + bpf);
  }
}

// The ceiling of one saved show with the triangle of another, the heads of a third and the screen of a fourth.
export class Mix {
  constructor(shows, ceiling, triangle) {
    this.shows = shows;
    this.cuts = [0, ceiling, ceiling + triangle, shows[0].meta.bytes_per_frame];
    this.bytes = new Uint8Array(this.cuts[3]);
    this.seconds = Math.min(...shows.map((s) => s.seconds));
    this.meta = shows[0].meta;
  }

  frame(t) {
    const parts = this.shows.slice(0, 3).map((s) => s.frame(t));
    if (parts.includes(null)) return null;
    parts.forEach((p, i) => this.bytes.set(p.subarray(this.cuts[i], this.cuts[i + 1]), this.cuts[i]));
    return this.bytes;
  }

  screen(t) { return this.shows[3].screen(t); }
}

// Messages of one websocket, reconnecting by itself, each kept until it is time to show it.
class Feed {
  constructor(path, live, read, onText = () => {}) {
    Object.assign(this, { path, live, read, onText, data: null, past: [], closed: false });
    this.connect();
  }

  connect() {
    const url = new URL(this.path, location.href);
    url.protocol = url.protocol === 'https:' ? 'wss:' : 'ws:';
    this.ws = new WebSocket(url);
    this.ws.binaryType = 'arraybuffer';
    this.ws.onmessage = (e) => {
      if (typeof e.data === 'string') return this.onText(JSON.parse(e.data));
      this.data = this.read(new Uint8Array(e.data));
      if (!this.live.delay) return;
      const now = performance.now();
      this.past.push([now, this.data]);
      while (this.past.length > 1 && this.past[1][0] < now - 1000) this.past.shift();      // nobody asks while the page is in the background
    };
    this.ws.onclose = () => {
      if (this.closed) return;
      this.data = null;
      this.past = [];
      this.onText(null);
      setTimeout(() => this.closed || this.connect(), 1000);
    };
  }

  now() {
    const { delay } = this.live;
    if (!delay || !this.past.length) { this.past = []; return this.data; }
    const then = performance.now() - delay * 1000;
    while (this.past.length > 1 && this.past[1][0] <= then) this.past.shift();
    return this.past[0][1];
  }

  close() { this.closed = true; this.ws.close(); }
}

export class Live {
  // onPlays: another song or another version of its show has the lights, see `plays`.
  constructor(onStatus, onPlays = () => {}) {
    this.delay = 0;               // seconds behind, for headphones that play late
    this.plays = null;            // { song, title, version, other, versions: [[name, title]], why }, null without the program
    this.second = null;           // the room beside this one, while somebody compares
    this.ghosts = null;           // the ghost over the booth, while somebody wants to see it
    const text = (s) => {
      if (s && !('plays' in s)) return onStatus(s);
      if (!s) onStatus(null);
      const say = () => { const was = this.plays; this.plays = s && s.plays; onPlays(this.plays, was); };
      if (this.delay && s) setTimeout(say, this.delay * 1000); else say();      // with the picture it belongs to
    };
    this.lights = new Feed('live', this, (b) => b, text);
    this.pictures = new Feed('live/screen', this, (b) => (b.length ? picture(b) : null));
  }

  // The program draws the other version only while this line is open.
  compare(on) {
    if (on === !!this.second) return;
    if (!on) { this.second.close(); this.second = null; return; }
    const lights = new Feed('live/second', this, (b) => (b.length ? b : null)), pictures = new Feed('live/second/screen', this, (b) => (b.length ? picture(b) : null));
    this.second = { frame: () => lights.now(), screen: () => pictures.now(), close() { lights.close(); pictures.close(); } };
  }

  haunt(on) {
    if (on === !!this.ghosts) return;
    if (on) this.ghosts = new Feed('live/ghost', this, (b) => (b.length ? picture(b) : null)); else { this.ghosts.close(); this.ghosts = null; }
  }

  ghost() { return this.ghosts && this.ghosts.now(); }

  get data() { return this.lights.data; }
  frame() { return this.lights.now(); }
  screen() { return this.pictures.now(); }
  close() { this.lights.close(); this.pictures.close(); this.compare(false); this.haunt(false); }
}
