/* ══════════════════════════════════════════════════════════════════════
   keys.js — the keyboard map.  LIGHTDESK.md 4.4, verbatim.

   Merged from DAW consensus and CuePoints; where they disagree CuePoints
   wins, because it is the one tool designed for marking up a music track.

   Keys never fire while the caret is in a field — Tab/Shift+Tab belong to
   the inspector (4.2.8) and Esc is the only key that reaches through.
   ══════════════════════════════════════════════════════════════════════ */

import * as store from "./store.js";
import * as transport from "./transport.js";
import * as tracks from "./tracks.js";
import { modalOpen, closeModal, el, modal } from "./util.js";

const PER_BEAT = { "1/32": 8, "1/24": 6, "1/16": 4, "1/12": 3, "1/8": 2, "beat": 1 };

function typing(e) {
  const t = e.target;
  return t && (t.tagName === "INPUT" || t.tagName === "SELECT" ||
               t.tagName === "TEXTAREA" || t.isContentEditable);
}

function subdivStep() {
  const g = store.grid();
  if (!g) return transport.frameStep() || 0;
  const snap = store.state.view.snap;
  if (snap === "bar") return g.bar;
  const per = PER_BEAT[snap];
  if (per) return g.beat / per;
  return g.beat / PER_BEAT["1/16"];
}

export function init(app) {
  window.addEventListener("keydown", (e) => onKey(e, app));
}

async function onKey(e, app) {
  if (e.key === "Escape") {
    if (modalOpen()) { closeModal(); return; }
    store.clearSelection();
    return;
  }
  if (typing(e)) return;
  const ctrl = e.ctrlKey || e.metaKey;

  /* PANIC first, always available (4.4) */
  if (ctrl && e.key === ".") {
    e.preventDefault();
    transport.pause();
    store.emit("panic");
    store.emit("status", { msg: "PANIC — transport stopped, rig park cleared, preview blanked", kind: "warn" });
    return;
  }

  switch (e.key) {
    case " ":
      e.preventDefault(); transport.toggle(); return;
    case "Home":
      e.preventDefault(); transport.seek(0); return;
    case "End":
      e.preventDefault(); transport.seek(store.duration()); return;
    case ",":
      transport.seek(0); return;
    case "ArrowLeft":
    case "ArrowRight": {
      e.preventDefault();
      const dir = e.key === "ArrowRight" ? 1 : -1;
      if (e.shiftKey) { tracks.nudgeFrames(dir); return; }
      if (e.altKey) { tracks.nudgeSubdiv(dir); return; }
      transport.seek(transport.songT() + dir * subdivStep());
      store.ensureVisible(transport.songT());
      return;
    }
    case "ArrowUp":
      e.preventDefault(); tracks.gotoCue(-1); return;
    case "ArrowDown":
      e.preventDefault(); tracks.gotoCue(1); return;
    case "[":
    case "]": {
      e.preventDefault();
      const dir = e.key === "]" ? 1 : -1;
      if (ctrl) gotoSectionBoundary(dir); else gotoOnset(dir);
      return;
    }
    case "Delete":
    case "Backspace":
      e.preventDefault(); tracks.deleteSelection(); return;
    case "Tab":
      return;   /* the inspector's own field order */
    default: break;
  }

  const k = e.key.toLowerCase();

  if (ctrl) {
    switch (k) {
      case "z": e.preventDefault(); if (e.shiftKey) store.redo(); else store.undo(); return;
      case "y": e.preventDefault(); store.redo(); return;
      case "s": e.preventDefault(); store.save(e.shiftKey ? { save_as: true } : {}); return;
      case "c": e.preventDefault(); tracks.copySelection(false); return;
      case "x": e.preventDefault(); tracks.copySelection(true); return;
      case "v": e.preventDefault(); tracks.pasteAtPlayhead(); return;
      case "d": e.preventDefault(); tracks.duplicateSelection(); return;
      case "a": e.preventDefault(); tracks.selectAllInFocusedTrack(); return;
      case "enter": e.preventDefault(); store.emit("render.section"); return;
      case "p":
        if (e.shiftKey) {
          e.preventDefault();
          store.emit("precompute");
        }
        return;
      default: break;
    }
    if (e.key === "Enter") { e.preventDefault(); store.emit("render.section"); return; }
    return;
  }

  if (e.altKey) {
    if (k === "1") { setLayer("statement"); return; }
    if (k === "2") { setLayer("tick"); return; }
    if (k === "3") { setLayer("gesture"); return; }
    if (k === "m") { store.state.session.mute.clear(); store.emit("view"); return; }
    if (k === "y") { store.state.session.solo.clear(); store.emit("view"); return; }
    return;
  }

  switch (k) {
    case "q": cycleSnap(); return;
    case "f": store.fitAll(); return;
    case "z": zoomToSelection(); return;
    case "w":
      store.state.view.wireRows = !store.state.view.wireRows;
      store.emit("view");
      store.emit("status", { msg: store.state.view.wireRows
        ? "WIRE rows on — nothing has been rendered yet, so they are stale by construction (R17)"
        : "WIRE rows off" });
      return;
    case "g": store.runLaws(); document.getElementById("law-rows").scrollTop = 0; return;
    case "m": store.toggleMute(store.state.view.focusTrack); return;
    case "y": store.toggleSolo(store.state.view.focusTrack); return;
    case "s": tracks.snapSelectionToPlayhead(); return;
    case "l": labelSelected(); return;
    case "r": loopSection(); return;
    case "d": store.emit("drop.template"); return;
    default: break;
  }

  if (k >= "0" && k <= "9") {
    /* 1-0 drop the palette entry in that slot at the playhead.  The palette
       is builder 4's; the shell publishes the intent with the instant. */
    const slot = k === "0" ? 10 : Number(k);
    store.emit("palette.slot", { slot, t: transport.songT() });
  }
}

function setLayer(name) {
  store.state.view.layerFocus = name;
  store.emit("view");
  const sel = document.getElementById("layer-focus");
  if (sel) sel.value = name;
}

function cycleSnap() {
  const list = store.snapTargets();
  const i = list.indexOf(store.state.view.snap);
  store.state.view.snap = list[(i + 1) % list.length];
  store.emit("view");
  store.emit("status", { msg: "snap → " + store.state.view.snap });
}

function zoomToSelection() {
  const cues = store.selectedCues();
  if (!cues.length) return;
  const t0 = cues[0].t_s, t1 = cues[cues.length - 1].t_s;
  const pad = Math.max((t1 - t0) * ZOOM_PAD, MIN_PAD_S);
  store.setWindow(t0 - pad, t1 + pad);
}
const ZOOM_PAD = 0.15, MIN_PAD_S = 0.25;

function gotoOnset(dir) {
  const lane = focusedOnsetLane();
  const ts = store.onsetTimes(lane);
  if (!ts || !ts.length) {
    store.emit("status", { msg: "no onsets for lane " + lane + " — the annex has none", kind: "warn" });
    return;
  }
  const t = transport.songT();
  let pick = null;
  if (dir > 0) { for (let i = 0; i < ts.length; i++) if (ts[i] > t + EPS) { pick = ts[i]; break; } }
  else { for (let i = ts.length - 1; i >= 0; i--) if (ts[i] < t - EPS) { pick = ts[i]; break; } }
  if (pick === null) return;
  transport.seek(pick);
  store.ensureVisible(pick);
  store.emit("status", { msg: lane + " onset @ " + pick + " s" });
}
const EPS = 1e-4;

function focusedOnsetLane() {
  const snap = store.state.view.snap;
  if (snap.indexOf("ONSET:") === 0) return snap.slice("ONSET:".length);
  const lanes = store.onsetLanes();
  return lanes[0] || "kick";
}

function gotoSectionBoundary(dir) {
  const t = transport.songT();
  const edges = [];
  for (const s of store.index.sections) { edges.push(s.t0); edges.push(s.t1); }
  edges.sort((a, b) => a - b);
  let pick = null;
  if (dir > 0) { for (const e of edges) if (e > t + EPS) { pick = e; break; } }
  else { for (let i = edges.length - 1; i >= 0; i--) if (edges[i] < t - EPS) { pick = edges[i]; break; } }
  if (pick === null) return;
  transport.seek(pick);
  store.ensureVisible(pick);
}

function loopSection() {
  const s = store.sectionAt(transport.songT());
  if (!s) {
    transport.setLoop(0, 0);
    store.emit("status", { msg: "no section under the playhead — loop cleared", kind: "warn" });
    return;
  }
  const L = store.state.view.loop;
  if (L && Math.abs(L.t0 - s.t0) < EPS && Math.abs(L.t1 - s.t1) < EPS) transport.setLoop(0, 0);
  else transport.setLoop(s.t0, s.t1);
}

function labelSelected() {
  const c = store.index.cueByI.get(store.state.focus);
  if (!c) return;
  const input = el("input", { type: "text", value: c.label || "", style: "width:100%" });
  modal("LABEL CUE #" + c.i, input, [
    { label: "CANCEL" },
    { label: "SET", fn: () => {
      store.applyEdit({ op: "cue.set_label", args: { i: c.i, label: input.value } },
                      "label cue #" + c.i);
    } },
  ]);
  setTimeout(() => input.focus(), 0);
}
