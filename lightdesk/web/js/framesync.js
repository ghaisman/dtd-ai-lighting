/* lightdesk/web/js/framesync.js — the sync math, browser side.
 *
 * The audio clock is the master and everything else is derived
 * (RD-architecture.md §6.1). `AudioContext.currentTime` advances off the
 * audio device's own sample counter; `songT` is RECOMPUTED from it every
 * rAF and never integrated, so accumulated drift is structurally impossible
 * — including across a hidden tab, where rAF stops and audio does not.
 *
 * THE ONE LINE THAT MATTERS
 *
 *     i_surface = Math.round((songT - LEAD[surface]) * hz)
 *
 * The engine emits early on purpose so the photons land on the beat, so the
 * light SEEN at song time t came from the wire frame emitted at t - lead.
 * The shift is applied PER SURFACE, in the VIEW, in exactly one place — the
 * `frameIndex` call in `frameFor` below — and nowhere else. AUTHORING.md
 * §8.6 forbids compensating for it in the show file, and this app has no
 * control that could. Skip it and every surface runs 30–75 ms early, the
 * designer perceives the lasers as anticipating the kick, and "fixes" a
 * timing that was already correct.
 *
 * WHY THIS FILE PROVES ITSELF
 *
 * This module is a transliteration of `lightdesk/engine/sync.py`, which is
 * the normative implementation and the one the headless tests assert. Two
 * implementations of one piece of arithmetic is a drift risk, so the risk is
 * closed rather than argued: `selfTest()` runs the server's own golden
 * vectors (`GET /render/sync/vectors`) through the functions below on every
 * load and reports any mismatch OUT LOUD. A silent disagreement between the
 * preview's clock and the engine's is exactly the class of bug this app
 * exists to stop shipping.
 *
 * No engine constant is typed here. `hz` and the lead table arrive from the
 * frame pack header or `/render/rig` (LIGHTDESK.md R9).
 */

/** The pack frame whose bytes were SEEN at `songT` on this surface. */
export function frameIndex(songT, lead, hz, n) {
  // Math.round, not Math.floor: the frame boundary is a sample point, not a
  // bucket, and flooring biases every surface half a frame late.
  let i = Math.floor((songT - lead) * hz + 0.5);
  if (i < 0) i = 0;
  if (n !== undefined && n >= 0 && i > n - 1) i = Math.max(0, n - 1);
  return i;
}

/** The inverse: the song instant at which frame `i` is SEEN. */
export function songTimeOf(frameI, lead, hz) {
  return frameI / hz + lead;
}

/** Seed for the preview-offset slider — view only, never written. */
export function previewOffsetDefault(outputLatency, baseLatency) {
  const v = (outputLatency || 0) + (baseLatency || 0);
  return Math.max(-0.1, Math.min(0.1, v));
}

/**
 * `songT` for a transport state, recomputed from the audio clock.
 *
 *   st = { playing, t0, base, paused_at, loop:[a,b]|null, offset }
 *
 * `t0` is `ctx.currentTime` at which playback began and `base` is the song
 * offset it began from, so a seek is "stop, restart, recompute t0" and never
 * an adjustment to an accumulator.
 */
export function transportSongT(st, ctxNow) {
  const off = st.offset || 0;
  if (!st.playing) return (st.paused_at || 0) + off;
  let elapsed = ctxNow - (st.t0 || 0);
  if (elapsed < 0) elapsed = 0;          // scheduled start not reached yet
  const base = st.base || 0;
  const loop = st.loop;
  if (loop) {
    const a = loop[0], b = loop[1];
    const span = b - a;
    if (span > 1e-6) {
      // The loop happens in the AUDIO thread, sample-accurately, via the
      // source node's own loop / loopStart / loopEnd. The view derives the
      // same wrap so it cannot drift from what is being heard.
      const first = Math.max(0, b - base);
      if (elapsed < first) return base + elapsed + off;
      return a + ((elapsed - first) % span) + off;
    }
  }
  return base + elapsed + off;
}

/** The one call the room view makes per surface per rAF. */
export function frameFor(st, ctxNow, surface, hz, leadTable, n) {
  const t = transportSongT(st, ctxNow);
  return frameIndex(t, leadTable[surface] || 0, hz, n);
}

/** ← / → : one DMX frame. Quantise first, then step, so repeats walk the grid. */
export function stepFrames(songT, k, hz) {
  let i = Math.floor(songT * hz + 0.5) + k;
  if (i < 0) i = 0;
  return i / hz;
}

/** shift+← / → : one sixteenth of the show's own grid. */
export function stepSixteenths(songT, k, bpm, beatsPerBar, downbeat0S) {
  const beat = 60 / Math.max(1e-6, bpm);
  const six = beat / 4;
  const rel = songT - (downbeat0S || 0);
  const i = Math.floor(rel / six + 0.5) + k;
  return (downbeat0S || 0) + i * six;
}

/** Which FramePack region a song instant falls in. */
export function regionOf(songT, regionS) {
  return Math.floor(Math.max(0, songT) / regionS);
}

/** Playhead-first region fetch order: here, then forward, then behind. */
export function regionsFor(st, ctxNow, regionS, ahead, behind, nRegions) {
  const r = regionOf(transportSongT(st, ctxNow), regionS);
  const out = [r];
  for (let k = 1; k <= ahead; k++) out.push(r + k);
  for (let k = 1; k <= behind; k++) out.push(r - k);
  return out.filter((x) => x >= 0 && x < nRegions);
}

/* ── the seam with transport.js ──────────────────────────────────────
 *
 * `transport.js` owns the AudioContext, the buffer source and the session
 * (play / pause / seek / scrub / loop / frame step). This module owns the
 * ARITHMETIC those actions are judged by, and `room.js` reads it. The two
 * must not each keep their own copy, so `transport.js` should delegate:
 *
 *     import { frameIndex, songTimeOf, stepFrames } from "./framesync.js";
 *
 * Two notes for whoever wires that up, both found by running the golden
 * vectors against the two implementations:
 *
 *   1. `Math.round((t - lead) * fps)` and this module's `frameIndex` agree
 *      exactly — JS `Math.round` and Python `floor(x + 0.5)` both round a
 *      half toward +infinity, which is why the vectors pass either way.
 *   2. `frameIndex` here CLAMPS to [0, n-1]; the transport's own version
 *      does not. At t = 0 a 75 ms laser lead gives index -3, and an
 *      unclamped -3 makes `PackStore.frame()` return null, which the room
 *      view then draws as NOT RENDERED even though frame 0 is the honest
 *      answer. Pass `n` and take the clamp.
 */

/** The one call the room view makes: every surface's frame for one instant. */
export function indicesFor(songT, hz, leadTable, n) {
  const out = {};
  for (const k of Object.keys(leadTable)) {
    out[k] = frameIndex(songT, leadTable[k], hz, n);
  }
  return out;
}


/* ── the self test ──────────────────────────────────────────────────── */

const FNS = {
  frame_index: (a) => frameIndex(a[0], a[1], a[2], a[3]),
  song_time_of: (a) => songTimeOf(a[0], a[1], a[2]),
  transport_song_t: (a) => transportSongT(a[0], a[1]),
  step_frames: (a) => stepFrames(a[0], a[1], a[2]),
  step_sixteenths: (a) => stepSixteenths(a[0], a[1], a[2], a[3], a[4]),
  region_of: (a) => regionOf(a[0], a[1]),
  regions_for: (a) => regionsFor(a[0], a[1], a[2], a[3], a[4], a[5]),
};

function near(a, b) {
  if (Array.isArray(a) && Array.isArray(b)) {
    return a.length === b.length && a.every((x, i) => near(x, b[i]));
  }
  if (typeof a === "number" && typeof b === "number") {
    return Math.abs(a - b) <= 1e-9 * Math.max(1, Math.abs(b));
  }
  return a === b;
}

/**
 * Run the server's golden vectors through this module.
 *
 * Returns { ok, ran, failures:[{name, got, want}] }. The caller MUST show a
 * failure in the status bar. "The preview's clock disagrees with the
 * engine's" is not a warning to swallow: every timing judgement the designer
 * makes downstream of it would be made against the wrong frame.
 */
export function selfTest(vectors) {
  const failures = [];
  let ran = 0;
  for (const c of vectors.cases) {
    const fn = FNS[c.fn];
    if (!fn) { failures.push({ name: c.name, got: "no such function",
                               want: c.want }); continue; }
    let got;
    try { got = fn(c.args); }
    catch (e) { got = String(e); }
    ran++;
    if (!near(got, c.want)) failures.push({ name: c.name, got, want: c.want });
  }
  return { ok: failures.length === 0, ran, failures };
}
