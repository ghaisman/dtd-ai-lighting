// Where frames come from: a saved show, or the live packet feed.
// A frame is bytes: ceiling RGB, triangle RGB, then the DMX window.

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

// The ceiling of one saved show with the triangle of another and the heads of a third.
export class Mix {
  constructor(shows, ceiling, triangle) {
    this.shows = shows;
    this.cuts = [0, ceiling, ceiling + triangle, shows[0].meta.bytes_per_frame];
    this.bytes = new Uint8Array(this.cuts[3]);
    this.seconds = Math.min(...shows.map((s) => s.seconds));
    this.meta = shows[0].meta;
  }

  frame(t) {
    const parts = this.shows.map((s) => s.frame(t));
    if (parts.includes(null)) return null;
    parts.forEach((p, i) => this.bytes.set(p.subarray(this.cuts[i], this.cuts[i + 1]), this.cuts[i]));
    return this.bytes;
  }
}

export class Live {
  constructor(onStatus) {
    this.data = null;
    this.delay = 0;               // seconds behind, for headphones that play late
    this.past = [];               // [when, bytes], oldest first
    this.onStatus = onStatus;
    this.closed = false;
    this.connect();
  }

  connect() {
    const url = new URL('live', location.href);
    url.protocol = url.protocol === 'https:' ? 'wss:' : 'ws:';
    this.ws = new WebSocket(url);
    this.ws.binaryType = 'arraybuffer';
    this.ws.onmessage = (e) => {
      if (typeof e.data === 'string') this.onStatus(JSON.parse(e.data));
      else {
        this.data = new Uint8Array(e.data);
        if (this.delay) this.past.push([performance.now(), this.data]);
      }
    };
    this.ws.onclose = () => {
      if (this.closed) return;
      this.data = null;
      this.past = [];
      this.onStatus(null);
      setTimeout(() => this.closed || this.connect(), 1000);
    };
  }

  frame() {
    if (!this.delay || !this.data) { this.past = []; return this.data; }
    const then = performance.now() - this.delay * 1000;
    while (this.past.length > 1 && this.past[1][0] <= then) this.past.shift();
    return this.past.length ? this.past[0][1] : this.data;
  }

  close() { this.closed = true; this.ws.close(); }
}
