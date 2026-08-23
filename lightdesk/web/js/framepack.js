/* lightdesk/web/js/framepack.js — the binary frame format, browser side.
 *
 * The server sends one pack per region as application/octet-stream with
 * Content-Encoding: deflate. `fetch` un-deflates it before we see it, so the
 * only work here is reading the header and pointing typed arrays at the
 * bytes. There is NO per-frame allocation and no copy: every layer is a view
 * over the response ArrayBuffer, which is why a 60 Hz draw loop can read a
 * 4-minute show without touching the garbage collector.
 *
 * THE FORMAT  (lightdesk/engine/render.py, FramePack)
 *
 *     bytes  0.. 3   magic  "LDFP"
 *     bytes  4.. 7   u32 LE  version
 *     bytes  8..11   u32 LE  header length
 *     bytes 12..     that many bytes of UTF-8 JSON
 *     then           padded to a 16-byte boundary
 *     then           each array in header.arrays order, each 16-byte aligned
 *
 * Every number the drawing code needs — the frame rate, the per-surface
 * leads, the LED bin counts, the fixture counts, the flag bits, the band
 * ids, the interned name table — travels IN THE HEADER. Nothing in this
 * package retypes an engine constant as a literal (LIGHTDESK.md R9).
 *
 * The header carries the sha of the show that produced it. A client holding
 * packs from two shas is holding a mix of two shows, and `PackStore` throws
 * the old ones away rather than drawing them.
 */

const MAGIC = 0x5046444c;          // "LDFP" read as u32 little-endian
// Header field offsets, named rather than counted, so the reader and
// `FramePack.to_bytes()` can be diffed line for line.
const OFF_VERSION = 4;
const OFF_HLEN = OFF_VERSION + 4;
const OFF_HEADER = OFF_HLEN + 4;

const CTOR = {
  "|u1": Uint8Array, "<u1": Uint8Array, "u1": Uint8Array,
  "<u2": Uint16Array, "u2": Uint16Array,
  "<i4": Int32Array, "<f4": Float32Array, "<f8": Float64Array,
};

/** Decode one pack. `buf` is an ArrayBuffer straight off `res.arrayBuffer()`. */
export function decodePack(buf) {
  const dv = new DataView(buf);
  if (dv.getUint32(0, true) !== MAGIC) {
    throw new Error("not a frame pack (bad magic)");
  }
  const version = dv.getUint32(OFF_VERSION, true);
  const hlen = dv.getUint32(OFF_HLEN, true);
  const json = new TextDecoder("utf-8")
    .decode(new Uint8Array(buf, OFF_HEADER, hlen));
  const header = JSON.parse(json);
  if (header.endian !== "little") {
    throw new Error("frame pack is not little-endian; this build assumes LE");
  }
  const arrays = {};
  for (const m of header.arrays) {
    const Ctor = CTOR[m.dtype];
    if (!Ctor) throw new Error("frame pack dtype " + m.dtype + " unknown");
    let count = 1;
    for (const d of m.shape) count *= d;
    arrays[m.name] = new Ctor(buf, m.offset, count);
    arrays[m.name + "_shape"] = m.shape;
  }
  return { version, header, arrays };
}

/* ── strides ─────────────────────────────────────────────────────────
 * Every layer is flat. `stride(name)` is how many elements one frame
 * occupies, so a draw reads `arr.subarray(i * s, i * s + s)` and allocates
 * nothing beyond the view object itself.
 */
export function strideOf(shape) {
  let s = 1;
  for (let k = 1; k < shape.length; k++) s *= shape[k];
  return s;
}

/**
 * One show's frames, assembled from however many region packs have landed.
 *
 * A pack is not required to arrive in order and is not required to arrive at
 * all: `frame(i)` returns null for a region that has not streamed yet, and
 * the room view draws its "not rendered" state rather than the last frame it
 * happened to hold. That is R17, the honesty rule, expressed in the client:
 * the app never draws a mover cone or a ceiling pixel for a span it has not
 * actually rendered.
 */
export class PackStore {
  constructor() {
    this.showSha = "";
    this.header = null;
    this.regions = new Map();      // i0 -> {header, arrays, i0, n}
    this.n = 0;
    this.hz = 0;
    this.leads = {};
  }

  /** Drop everything: a new show, or an edit that changed the sha. */
  reset(showSha) {
    this.showSha = showSha || "";
    this.regions.clear();
    this.header = null;
    this.n = 0;
  }

  /** Take a decoded pack. Returns false if it belongs to another show. */
  put(pack) {
    const h = pack.header;
    if (this.showSha && h.show_sha !== this.showSha) return false;
    if (!this.showSha) this.showSha = h.show_sha;
    this.header = h;
    this.hz = h.hz;
    this.leads = h.leads || {};
    this.regions.set(h.i0, { header: h, arrays: pack.arrays, i0: h.i0,
                             n: h.n });
    const end = h.i0 + h.n;
    if (end > this.n) this.n = end;
    return true;
  }

  /** True when frame `i` has actually been rendered AND has arrived. */
  has(i) {
    return this._find(i) !== null;
  }

  _find(i) {
    for (const r of this.regions.values()) {
      if (i >= r.i0 && i < r.i0 + r.n) return r;
    }
    return null;
  }

  /**
   * One frame, as subarray views. Returns null when the region is missing.
   * `stale` is true when the SERVER marked the frame unrendered — an
   * incremental region render marks everything after its tail stale until
   * the background full render lands.
   */
  frame(i) {
    const r = this._find(i);
    if (!r) return null;
    const k = i - r.i0;
    const a = r.arrays;
    const h = r.header;
    const out = { i, region: r.i0, header: h, stale: false };
    for (const m of h.arrays) {
      const s = strideOf(m.shape);
      out[m.name] = a[m.name].subarray(k * s, k * s + s);
    }
    if (out.flags) {
      out.stale = (out.flags[0] & h.flag_bits.stale) !== 0;
      out.armed = (out.flags[0] & h.flag_bits.armed) !== 0;
      out.blackout = (out.flags[0] & h.flag_bits.blackout) !== 0;
    }
    return out;
  }

  /** The interned name behind an id column (cue / led / mover_program / …). */
  nameOf(id) {
    const names = this.header && this.header.names;
    return names && id < names.length ? names[id] : "";
  }
}
