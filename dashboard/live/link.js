// The line to the show: state in, commands out, and a beat that runs on between two messages.
const LOST_MS = 1200;            // silence this long means the line is dead, even if the browser hasn't noticed
const AGAIN_MS = 800;
const LEAD_MS = 18;              // a message is about this old by the time it is on the screen

export const beat = {
  bars: 0, t: 0, bpm: 120,       // where the bar count was at time t
  at(now) { return this.bars + (now + LEAD_MS - this.t) * this.bpm / 240000; },
  sync(bars, bpm, now) {
    const off = bars - this.at(now) + LEAD_MS * bpm / 240000;
    this.bars = Math.abs(off) > 0.1 ? bars : this.at(now) - LEAD_MS * bpm / 240000 + off * 0.15;     // glide: messages come unevenly
    this.t = now; this.bpm = bpm;
  },
  untilNext(now) { return (1 - this.at(now) * 4 % 1) * 60000 / this.bpm; },
};

let ws = null, heard = 0, hello = {};
export let up = false;

export function send(what, value, on) {
  if (!up || ws.readyState !== 1) { hello.error("Not connected, so nothing was sent."); return false; }
  ws.send(JSON.stringify({ do: what, value, on }));
  return true;
}

function open() {
  if (ws || document.hidden) return;
  const line = ws = new WebSocket(`${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/ws/desk`);
  heard = performance.now();
  line.onmessage = e => {
    if (line !== ws) return;
    const now = heard = performance.now(), s = JSON.parse(e.data);
    if ("error" in s) return hello.error(s.error);
    if (s.bar != null) beat.sync(s.bar, s.bpm, now);
    if (!up) { up = true; hello.up(); }
    hello.state(s, now);
  };
  line.onclose = () => line === ws && drop();
}

function drop() {
  const old = ws;
  ws = null;
  if (old) { old.onclose = old.onmessage = null; old.close(); }
  if (up || !document.hidden) { up = false; hello.down(); }
}

/** on: {up(), down(), state(s, now), error(text)} */
export function connect(on) {
  hello = on;
  open();
  setInterval(() => {
    if (document.hidden) return;
    if (ws && performance.now() - heard > LOST_MS) drop();
    if (!ws) open();
  }, AGAIN_MS);
  // Nobody looks: no line, no work. Whatever was held is let go before it closes (see touch.js).
  document.addEventListener("visibilitychange", () => document.hidden ? setTimeout(() => document.hidden && drop()) : open());
}
