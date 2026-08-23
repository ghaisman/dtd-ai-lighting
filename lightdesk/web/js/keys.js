/* ══════════════════════════════════════════════════════════════════════
   keys.js — the keyboard map.  LIGHTDESK.md 4.4 plus UX2 §5.3.

   Merged from DAW consensus and CuePoints; where they disagree CuePoints
   wins, because it is the one tool designed for marking up a music track.

   EVERY M1 BINDING IS UNCHANGED.  UX2 adds only keys that were unbound —
   T, O, B, V, E, \, ?, Ctrl+K, Ctrl+O, Shift+Q — and those are the
   keyboard route for the controls §5 moved off the surface, so nothing
   that left the screen became unreachable.

   THE MAP IS DATA (below), and `?` prints it.  745 tooltips are not a
   keyboard map; this is.

   Keys never fire while the caret is in a field — Tab/Shift+Tab belong to
   the inspector (4.2.8) and Esc is the only key that reaches through.
   The shell's popovers swallow Esc first, in the capture phase, so Esc
   closes what is open before it clears the selection.
   ══════════════════════════════════════════════════════════════════════ */

import * as store from "./store.js";
import * as transport from "./transport.js";
import * as tracks from "./tracks.js";
import * as shell from "./shell.js";
import { modalOpen, closeModal, el, modal } from "./util.js";

const PER_BEAT = { "1/32": 8, "1/24": 6, "1/16": 4, "1/12": 3, "1/8": 2, "beat": 1 };

/* ── the map, as data.  `?` renders exactly this. ─────────────────── */
export const MAP = [
  ["transport", [
    ["Space", "play / pause"],
    [",", "stop and go back to the start"],
    ["Home / End", "jump to the start / the end"],
    ["R", "loop the section under the playhead"],
  ]],
  ["move", [
    ["← / →", "step by the snap subdivision"],
    ["↑ / ↓", "previous / next cue on the focused track"],
    ["[ / ]", "previous / next transcribed hit"],
    ["Ctrl+[ / Ctrl+]", "previous / next section boundary"],
    ["F", "fit the whole song"],
    ["Z", "zoom to the selection"],
    ["Ctrl+wheel", "zoom at the pointer"],
    ["Shift+wheel", "scroll through time"],
  ]],
  ["select", [
    ["click", "select a cue"],
    ["Ctrl+A", "select everything on the focused track"],
    ["Esc", "close what is open, then clear the selection"],
  ]],
  ["edit", [
    ["Ctrl+Z / Ctrl+Shift+Z", "undo / redo"],
    ["Ctrl+C / Ctrl+X", "copy / cut the selection"],
    ["Ctrl+V", "paste at the playhead"],
    ["Ctrl+D", "duplicate the selection"],
    ["Delete", "delete the selection"],
    ["Shift+← / →", "nudge the selection by one output frame"],
    ["Alt+← / →", "nudge the selection by one subdivision"],
    ["S", "snap the selection to the playhead"],
    ["L", "label the selected cue"],
    ["D", "drop template"],
    ["1 … 0", "drop the palette entry in that slot at the playhead"],
    ["Ctrl+S / Ctrl+Shift+S", "save / save as"],
  ]],
  ["view", [
    ["Q / Shift+Q", "cycle the snap target / the snap strength"],
    ["T", "MUSIC TIME ↔ OUTPUT TIME on the ruler"],
    ["O", "show / hide the transcribed-hit lanes"],
    ["B", "the SHAPES tab"],
    ["V", "the BEAM tab"],
    ["E", "the LASER DETAIL drawer"],
    ["\\", "focus mode — full-width stage, selection kept"],
    ["W", "output rows under the lanes"],
    ["Alt+1 / 2 / 3", "lasers: looks / beat hits / moves"],
    ["M / Y", "mute / solo the focused track"],
    ["Alt+M / Alt+Y", "clear every mute / every solo"],
    ["Ctrl+O", "open a show"],
    ["Ctrl+K", "go to anything — menus, shows, checks"],
    ["?", "this sheet"],
  ]],
  ["check", [
    ["G", "all the checks"],
    ["Ctrl+Shift+P", "precompute"],
    ["Ctrl+Enter", "render this section"],
  ]],
  ["safety", [
    ["Ctrl+.", "PANIC — stop the transport, clear the rig park, blank the preview"],
  ]],
];

/** UX2 §5.3: the map has to be discoverable in the app, not only in the
 *  README.  `?` and the status line's "? for keys" both land here. */
export function showKeys() {
  const grid = el("div", { class: "keys-grid" });
  for (const [name, rows] of MAP) {
    const g = el("div", { class: "keys-group" + (name === "safety" ? " safety" : "") });
    g.appendChild(el("h3", { text: name }));
    for (const [k, what] of rows) {
      g.appendChild(el("div", { class: "keys-row" }, [
        el("kbd", { text: k }), el("span", { text: what }),
      ]));
    }
    grid.appendChild(g);
  }
  modal("Keyboard", grid, [{ label: "Close" }]);
}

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
    if (shell.popOpen()) { shell.closePops(); return; }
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
    case "?":
      e.preventDefault(); showKeys(); return;
    case "\\":
      e.preventDefault(); store.emit("ui", { do: "focus" }); return;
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
      case "k": e.preventDefault(); store.emit("ui", { do: "palette" }); return;
      case "o": e.preventDefault(); store.emit("ui", { do: "open" }); return;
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
    case "q":
      if (e.shiftKey) cycleSnapStrength(); else cycleSnap();
      return;
    case "f": store.fitAll(); return;
    case "z": zoomToSelection(); return;
    case "w":
      store.state.view.wireRows = !store.state.view.wireRows;
      store.emit("view");
      store.emit("status", { msg: store.state.view.wireRows
        ? "output rows on — nothing has been rendered yet, so they are stale by construction (R17)"
        : "output rows off" });
      return;
    case "t": store.emit("ui", { do: "timebase" }); return;
    case "o": store.emit("ui", { do: "onsets" }); return;
    case "b": store.emit("ui", { do: "shapes" }); return;
    case "v": store.emit("ui", { do: "beam" }); return;
    case "e": store.emit("ui", { do: "drawer" }); return;
    case "g": store.emit("ui", { do: "checks" }); return;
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

/* UX2 6: the desk says what it means.  `tick` is a lane name, not a word
   a lighting person uses; `beat hits` is. */
const LAYER_WORDS = { all: "all", statement: "looks", tick: "beat hits", gesture: "moves" };
const SNAP_WORDS = { strong: "exact", near: "close", off: "off" };

function snapWord(s) {
  if (!s) return "nothing";
  return String(s).indexOf("ONSET:") === 0
    ? String(s).slice("ONSET:".length) + " hits" : String(s);
}

function setLayer(name) {
  store.state.view.layerFocus = name;
  const sel = document.getElementById("layer-focus");
  if (sel) sel.value = name;
  store.emit("view");
  store.emit("status", { msg: "Lasers: " + (LAYER_WORDS[name] || name) });
}

function cycleSnap() {
  const list = store.snapTargets();
  const i = list.indexOf(store.state.view.snap);
  store.state.view.snap = list[(i + 1) % list.length];
  store.emit("view");
  store.emit("status", { msg: "Snap to: " + snapWord(store.state.view.snap) });
}

function cycleSnapStrength() {
  const list = store.snapStrengths ? store.snapStrengths() : ["strong", "near", "off"];
  const i = list.indexOf(store.state.view.snapStrength);
  store.state.view.snapStrength = list[(i + 1) % list.length];
  store.emit("view");
  store.emit("status", { msg: "Snap strength: "
    + (SNAP_WORDS[store.state.view.snapStrength] || store.state.view.snapStrength) });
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
    store.emit("status", { msg: "no hits transcribed for " + lane, kind: "warn" });
    return;
  }
  const t = transport.songT();
  let pick = null;
  if (dir > 0) { for (let i = 0; i < ts.length; i++) if (ts[i] > t + EPS) { pick = ts[i]; break; } }
  else { for (let i = ts.length - 1; i >= 0; i--) if (ts[i] < t - EPS) { pick = ts[i]; break; } }
  if (pick === null) return;
  transport.seek(pick);
  store.ensureVisible(pick);
  store.emit("status", { msg: lane + " hit at " + pick.toFixed(3) + " s" });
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
  modal("Label cue #" + c.i, input, [
    { label: "Cancel" },
    { label: "Set", fn: () => {
      store.applyEdit({ op: "cue.set_label", args: { i: c.i, label: input.value } },
                      "label cue #" + c.i);
    } },
  ]);
  setTimeout(() => input.focus(), 0);
}
