// Fingers, mouse and keys: things you tap, things you hold, and faders.
import { send, up } from "./link.js";

const REPEAT_MS = 100;           // the show lets go of a hold it hears nothing of for half a second
const TAP_MS = 220;
const held = new Map();          // hold -> Set of what holds it ("p3" a pointer, "KeyB" a key)
let timer = 0, say = () => {};

function start(what, by) {
  if (!up) return say("Not connected, so nothing was sent.");
  if (held.has(what)) return held.get(what).add(by);
  held.set(what, new Set([by]));
  paint(what);
  send("hold", what, true);
  timer ||= setInterval(() => { for (const w of held.keys()) send("hold", w, true); }, REPEAT_MS);
}

/** meant: a person let go. If not (the system took the finger away, the page was left), a build
    must not end in a drop nobody asked for: we just stop holding it and the show lets go by itself. */
function stop(by, meant) {
  for (const [what, who] of held) {
    if (!who.delete(by) || who.size) continue;
    held.delete(what);
    if (up && (meant || what !== "build")) send("hold", what, false);
    paint(what);
    if (!meant && what === "build") say("The build was let go, without a drop.");
  }
  if (!held.size) { clearInterval(timer); timer = 0; }
}

export function letGo() {
  for (const by of new Set([...held.values()].flatMap(s => [...s]))) stop(by, false);
}

const paint = what => document.querySelectorAll(`[data-hold="${what}"]`).forEach(b => b.classList.toggle("down", held.has(what)));

/** tap(el): something with data-tap was pressed. keys: {down(e) -> hold name, "" for done, null for not ours} */
export function listen({ tap, key, error }) {
  say = error;
  const since = new Map();
  addEventListener("pointerdown", e => {
    const el = e.target.closest("[data-hold], [data-tap]");
    if (!el || e.button) return;
    if (el.dataset.tap) return tap(el);               // at once, not when the finger leaves
    el.setPointerCapture(e.pointerId);                // sliding off doesn't let go
    since.set(e.pointerId, e.timeStamp);
    start(el.dataset.hold, "p" + e.pointerId);
  });
  const end = (e, meant) => {
    const t = since.get(e.pointerId);
    if (t === undefined) return;
    since.delete(e.pointerId);
    stop("p" + e.pointerId, meant);
    if (meant && e.timeStamp - t < TAP_MS) say(e.target.dataset.hold === "build" ? "Hold it to build, let go to drop." : "Keep it pressed: it lasts as long as you hold it.");
  };
  addEventListener("pointerup", e => end(e, true));
  addEventListener("pointercancel", e => end(e, false));
  addEventListener("lostpointercapture", e => end(e, false));
  // A click without a finger or mouse is Enter, or a screen reader.
  addEventListener("click", e => { const el = e.target.closest("[data-tap]"); if (el && !e.detail) tap(el); });
  // No long-press menu, no magnifier, no double-tap zoom on anything that is played.
  addEventListener("contextmenu", e => e.target.closest("button, .fader") && e.preventDefault());
  addEventListener("touchstart", e => e.target.closest("[data-hold], [data-tap], .fader") && e.cancelable && e.preventDefault(), { passive: false });

  addEventListener("keydown", e => {
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    const el = document.activeElement;
    let what = e.code === "Enter" && el?.dataset.hold || null;
    if (!what && !e.repeat) what = key(e);
    else if (!what && key(e, true) !== null) return e.preventDefault();
    if (what === null) return;
    e.preventDefault();
    if (what && !e.repeat) start(what, e.code);
  });
  addEventListener("keyup", e => { if (e.code === "Space") e.preventDefault(); stop(e.code, true); });
  for (const [where, what] of [[window, "blur"], [window, "pagehide"], [document, "freeze"]]) where.addEventListener(what, letGo);
  document.addEventListener("visibilitychange", () => document.hidden && letGo());
}

/** A column you drag anywhere. A mouse sets the level where it points; a finger moves it from
    where it is, so that a touch in the wrong place in the dark changes nothing. */
export function fader(el, name, { rest = 1, show }) {
  const track = el.querySelector(".track");
  let value = null, mine = 0, drag = null, sent = 0, later = 0;
  const put = v => {
    value = v;
    track.style.setProperty("--v", v);
    track.setAttribute("aria-valuenow", Math.round(v * 100));
    show(el, v);
  };
  const push = () => { later = 0; sent = performance.now(); send(name, Math.round(value * 1000) / 1000); };
  const set = v => {
    v = Math.min(1, Math.max(0, v));
    if (rest === 0.5 && Math.abs(v - 0.5) < 0.03) v = 0.5;
    mine = performance.now();
    if (v === value) return;
    put(v);
    if (performance.now() - sent > 40) push(); else later ||= setTimeout(push, 40);
  };
  track.addEventListener("pointerdown", e => {
    if (e.button || drag) return;
    if (!up) return say("Not connected, so nothing was sent.");
    track.setPointerCapture(e.pointerId);
    drag = { id: e.pointerId, y: e.clientY, from: value, box: track.getBoundingClientRect() };
    el.classList.add("down");
    if (e.pointerType === "mouse") set(drag.from = 1 - (e.clientY - drag.box.top) / drag.box.height);
  });
  track.addEventListener("pointermove", e => { if (drag?.id === e.pointerId) set(drag.from - (e.clientY - drag.y) / drag.box.height); });
  for (const what of ["pointerup", "pointercancel", "lostpointercapture"])
    track.addEventListener(what, e => { if (drag?.id === e.pointerId) { drag = null; mine = performance.now(); el.classList.remove("down"); } });
  track.addEventListener("keydown", e => {
    const step = { ArrowUp: .05, ArrowRight: .05, ArrowDown: -.05, ArrowLeft: -.05, PageUp: .2, PageDown: -.2 }[e.key];
    const to = step ? value + step : e.key === "Home" ? 0 : e.key === "End" ? 1 : null;
    if (to !== null) { e.preventDefault(); set(to); }
  });
  // What the show says is right, except while it hasn't had time to answer.
  return v => { if (!drag && !later && performance.now() - mine > 350 && v !== value) put(v); };
}
