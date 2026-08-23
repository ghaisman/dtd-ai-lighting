/* ══════════════════════════════════════════════════════════════════════
   transport.js — the master clock.  docs/design/LIGHTDESK.md 2.1, 4.2.10.

   The clock is the browser's Web Audio device clock.  `songT` is
   RECOMPUTED from AudioContext.currentTime every animation frame and never
   integrated, so drift is structurally impossible.  The craft this desk
   displays is a four-frame white hit and a 150 ms chop floor; a media
   backend quantised to a 30-50 ms tick would eat a third of a chop before
   the designer saw it.

   The per-surface wire lead (4.2.10) is applied HERE, in the view, in
   exactly one line — `frameIndex()` — and nowhere else.  There is no
   control that compensates for it in the file: AUTHORING.md 8.6 forbids
   exactly that, and the designer who "fixes" a timing that was already
   correct is the failure this rule exists to prevent.
   ══════════════════════════════════════════════════════════════════════ */

import * as api from "./api.js";
import * as store from "./store.js";

const MS_PER_S = 1000;

let ctx = null;
let buffer = null;
let src = null;
let playing = false;
let startCtxT = 0;      // ctx.currentTime when the current run began
let startOffset = 0;    // song seconds at that instant
let pausedAt = 0;
let loadedSong = "";

export function ready() { return !!buffer; }
export function isPlaying() { return playing; }
export function duration() { return buffer ? buffer.duration : store.duration(); }

function ac() {
  if (!ctx) {
    ctx = new (window.AudioContext || window.webkitAudioContext)();
    /* Seed the preview offset from the device's own reported latency — the
       user's audio path, not the show's (4.2.10: view only). */
    const lat = (ctx.outputLatency || 0) + (ctx.baseLatency || 0);
    if (lat > 0 && !store.state.view.offsetMs) {
      store.state.view.offsetMs = Math.round(lat * MS_PER_S);
      store.emit("view");
    }
  }
  return ctx;
}

/** Song time as the DESIGNER hears it, with the view-only offset applied. */
export function songT() {
  const off = (store.state.view.offsetMs || 0) / MS_PER_S;
  if (!playing) return pausedAt + off;
  const t = startOffset + (ac().currentTime - startCtxT);
  const L = store.state.view.loop;
  if (L && t >= L.t1) return L.t0 + ((t - L.t0) % Math.max(1e-6, L.t1 - L.t0)) + off;
  return t + off;
}

/** The raw audio position, without the view offset — for seeking maths. */
export function rawT() {
  if (!playing) return pausedAt;
  return startOffset + (ac().currentTime - startCtxT);
}

/**
 * THE ONE LINE (4.2.10).  The light SEEN at song time t was emitted at
 * t - lead[surface]; this maps a song instant to the wire frame that
 * produced it.  Applied per surface, in the view, and nowhere else.
 */
export function frameIndex(songTime, surface) {
  const P = store.state.profile || {};
  const leads = P.lead_s || {};
  const fps = P.dmx_fps;
  if (!fps) return null;
  return Math.round((songTime - (leads[surface] || 0)) * fps);
}

/** The instant a wire frame index is SEEN at, for the WIRE ruler mode. */
export function frameTime(i, surface) {
  const P = store.state.profile || {};
  const leads = P.lead_s || {};
  const fps = P.dmx_fps;
  if (!fps) return null;
  return i / fps + (leads[surface] || 0);
}

export function frameStep() {
  const P = store.state.profile || {};
  return P.frame_s || (P.dmx_fps ? 1 / P.dmx_fps : 0);
}

/* ── loading the mix (7.2: only the mix is decoded) ───────────────── */
/** `song` is the show header's own `source_file` — the route that serves
 *  the master takes the path, not the project key (7.2). */
export async function load(song) {
  if (!song || song === loadedSong) return !!buffer;
  loadedSong = song;
  buffer = null;
  store.emit("audio");
  try {
    const bytes = await api.audioBytes({ song });
    buffer = await ac().decodeAudioData(bytes);
    store.state.audio = Object.assign(store.state.audio || {}, {
      duration: buffer.duration, rate: buffer.sampleRate, channels: buffer.numberOfChannels,
    });
    store.emit("audio");
    return true;
  } catch (e) {
    buffer = null;
    store.degrade("the WAV did not decode (" + e.message + ") — the timeline "
      + "still edits, but there is no sound to author to (7.2)");
    return false;
  }
}

/* ── play / pause / seek ──────────────────────────────────────────── */
export function play() {
  if (playing) return;
  if (!buffer) { store.emit("status", { msg: "no audio loaded — nothing to play", kind: "warn" }); return; }
  const c = ac();
  if (c.state === "suspended") c.resume();
  src = c.createBufferSource();
  src.buffer = buffer;
  const L = store.state.view.loop;
  if (L && L.t1 > L.t0) { src.loop = true; src.loopStart = L.t0; src.loopEnd = L.t1; }
  src.connect(c.destination);
  let at = pausedAt;
  if (L && (at < L.t0 || at >= L.t1)) at = L.t0;
  startOffset = at;
  startCtxT = c.currentTime;
  src.start(0, at);
  src.onended = () => { if (playing && !src.loop) { playing = false; pausedAt = duration(); store.emit("transport"); } };
  playing = true;
  store.emit("transport");
}

export function pause() {
  if (!playing) return;
  pausedAt = Math.min(duration() || Infinity, rawT());
  try { src.onended = null; src.stop(); } catch (e) { /* already ended */ }
  src = null;
  playing = false;
  store.emit("transport");
}

export function toggle() { if (playing) pause(); else play(); }

export function stop() { pause(); seek(0); }

export function seek(t) {
  const dur = duration();
  t = Math.max(0, dur ? Math.min(dur, t) : t);
  const wasPlaying = playing;
  if (wasPlaying) pause();
  pausedAt = t;
  if (wasPlaying) play(); else store.emit("transport");
}

export function nudgeFrames(n) { seek(rawT() + n * frameStep()); }

export function setLoop(t0, t1) {
  if (t1 === undefined || t1 <= t0) store.state.view.loop = null;
  else store.state.view.loop = { t0, t1 };
  if (playing) { const t = rawT(); pause(); pausedAt = t; play(); }
  store.emit("view");
}

export function setOffsetMs(v) {
  store.state.view.offsetMs = v;
  store.emit("view");
}
