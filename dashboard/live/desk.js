// The desk: shows what the show says, asks it for what the DJ wants. See choreo/desk.py.
import { beat, connect, send, up } from "./link.js";
import { fader, letGo, listen } from "./touch.js";
import { Room } from "./room.js";

const $ = (q, el = document) => el.querySelector(q), $$ = (q, el = document) => [...el.querySelectorAll(q)];
const PARTS = { ceiling: "Ceiling", triangle: "Triangle", movers: "Heads", screen: "Screen" };
const FADERS = { master: "Master", ceiling: "Ceiling", triangle: "Triangle", booth: "Booth heads", mid: "Middle heads", screen: "Screen", energy: "Energy" };
const MOODS = { rest: "Waiting", calm: "Calm", groove: "Groove", peak: "Peak", build: "Building up", drop: "Drop" };
const DOWN_FROM = 64, NUMBER_FROM = 16;           // beats before a known drop: say so, then count
const cap = s => s ? s[0].toUpperCase() + s.slice(1) : "";

let S = {}, designs = [], scope = "all", blackWish = null;
const title = n => designs.find(d => d.name === n)?.title || cap(n);

// ── small tools: touch the page only where something changed ─────────
function text(el, s) { if (el.said !== s) el.textContent = el.said = s; }
function flag(el, name, on) { on = !!on; if (el["is" + name] !== on) { el["is" + name] = on; el.classList.toggle(name, on); } }
function css(el, name, v) { if (el["css" + name] !== v) el.style.setProperty(name, el["css" + name] = v); }
function make(html) { const t = document.createElement("template"); t.innerHTML = html; return t.content.firstElementChild; }

const toast = $("#toast");
let toastEnd = 0;
function say(what) {
  toast.textContent = cap(what);
  toast.hidePopover?.(); toast.showPopover?.();     // on top, also of the open setup
  toast.classList.add("on");
  clearTimeout(toastEnd);
  toastEnd = setTimeout(() => toast.classList.remove("on"), 3500);
}

// ── what can be chosen ───────────────────────────────────────────────
const setFader = {}, offKey = {};
for (const [name, label] of Object.entries(FADERS)) {
  const can = !["master", "energy"].includes(name), el = make(`<div class="fader" data-name="${name}"><span>${label}</span>
    <div class="track" role="slider" tabindex="0" aria-orientation="vertical" aria-label="${label}" aria-valuemin="0" aria-valuemax="100"><i></i><output></output></div></div>`);
  setFader[name] = fader(el, name, { rest: name === "energy" ? .5 : 1, show: (el, v) => {
    const p = Math.round(v * 100), said = name !== "energy" ? p + "%" : p === 50 ? "Normal" : (p > 50 ? "+" : "−") + Math.abs(p - 50) * 2;
    text($("output", el), said);
    $(".track", el).setAttribute("aria-valuetext", said);
  } });
  if (can) {
    offKey[name] = make(`<button class="onoff" aria-label="${label} on"></button>`);
    offKey[name].onclick = () => send("off", name, !S.off?.includes(name));
    el.append(offKey[name]);
  } else el.append(make(`<small>${name === "master" ? "Whole room" : "More or less"}</small>`));
  $("#faders").append(el);
}
const scopeKeys = Object.fromEntries(Object.entries({ all: "Whole room", ...PARTS }).map(([k, label]) => {
  const b = make(`<button class="pick" data-scope="${k}"><span>${label}</span><small></small></button>`);
  b.onclick = () => { scope = k; show(); };
  $(".scope").append(b);
  return [k, b];
}));
let designKeys = {}, paletteKeys = {};

async function catalogue() {
  let c;
  try { c = await (await fetch("/desk/catalogue")).json(); } catch { return; }
  if (!c.designs) return;
  designs = c.designs.sort((a, b) => (b.name === "forge") - (a.name === "forge") || a.title.localeCompare(b.title));
  $(".designs").replaceChildren(); $(".palettes").replaceChildren();
  designKeys = Object.fromEntries(designs.map((d, i) => {
    const b = make(`<button class="pick">${i < 4 ? `<kbd>${i + 1}</kbd>` : ""}<span></span></button>`);
    $("span", b).textContent = d.title;
    b.title = d.about;
    b.onclick = () => choose(d.name, scope);
    $(".designs").append(b);
    return [d.name, b];
  }));
  text($("#keys-designs"), "Whole room in " + designs.slice(0, 4).map(d => d.title).join(", "));
  paletteKeys = Object.fromEntries([{ name: "", swatch: [] }, ...c.palettes].map(p => {
    const b = make(`<button class="colour"><i></i><span></span></button>`);
    $("span", b).textContent = p.name ? cap(p.name) : "Automatic";
    p.swatch.forEach((c, k) => b.style.setProperty("--c" + k, c));
    b.onclick = () => send("palette", p.name || null);
    $(".palettes").append(b);
    return [p.name, b];
  }));
  if (S.designs) show();
}
const choose = (name, where) => name && send("design", where === "all" ? name : { [where]: name });

$$("[data-mood]").forEach(b => b.onclick = () => send("mood", b.dataset.mood || null));
$$("[data-source]").forEach(b => b.onclick = () => send("source", b.dataset.source));

// ── play ─────────────────────────────────────────────────────────────
function lit(el) { el.classList.remove("hit"); void el.offsetWidth; el.classList.add("hit"); }
const blackout = $("#blackout");
function dark() {
  const on = !(blackWish ?? S.blackout);
  if (!send("blackout", null, on)) return;
  blackWish = on;                                   // two quick presses are two presses
  setTimeout(() => blackWish = null, 400);
}
listen({
  error: say,
  tap: el => { if (send(el.dataset.tap, el.dataset.value)) lit(el); },
  key(e, repeated) {                                // a hold to start, "" for done, null for not ours
    if (e.code === "Escape" && $("dialog[open]")) return null;
    const hold = { KeyB: "build", KeyS: e.shiftKey ? "strobe_fast" : "strobe", KeyW: "white", KeyD: "dark", KeyF: "freeze" }[e.code];
    const once = { Space: () => { if (send("drop")) lit($("#drop")); }, KeyN: () => { if (send("next")) lit($("#next")); }, KeyV: turnVersion, Escape: dark }[e.code]
      || (/^(Digit|Numpad)[1-4]$/.test(e.code) && (() => choose(designs[e.code.at(-1) - 1]?.name, "all")));
    if (repeated) return hold || once ? "" : null;
    if (hold) return hold;
    if (!once) return null;
    once();
    return "";
  },
});
blackout.addEventListener("pointerdown", e => e.button || dark());
blackout.addEventListener("click", e => e.detail || dark());

// ── what isn't the show's own doing ──────────────────────────────────
const lights = s => Object.entries(s.designs || {}).filter(([k]) => s.screen || k !== "screen").map(([, d]) => d);
const mixed = s => new Set(lights(s)).size > 1;
function mostly(s) {                                // the design most of the room has
  const all = lights(s);
  return all.sort((a, b) => all.filter(x => x === b).length - all.filter(x => x === a).length)[0];
}
function yours(s) {
  const out = [], add = (label, ...undo) => out.push({ label, undo }), lv = s.levels || {};
  if (s.palette_pin) add("Colours: " + cap(s.palette_pin), "palette", null);
  if (s.mood_pin) add("Energy: " + cap(s.mood_pin), "mood", null);
  if (s.premade && !s.premade.on) add(`Premade show for ${s.premade.title} off`, "premade", null, true);
  if (mixed(s)) add("Mixed designs", "design", mostly(s));
  for (const [k, label] of Object.entries(FADERS)) {
    const v = k === "master" ? s.master : lv[k], rest = k === "energy" ? .5 : 1;
    if (s.off?.includes(k)) add(label + " off", "off", k, false);
    if (v == null || Math.abs(v - rest) < .005) continue;
    add(label + (k === "energy" ? (v > .5 ? " up" : " down") : ` ${Math.round(v * 100)}%`), k, rest);
  }
  return out;
}
let mine = [], chipsWere = "";
function showYours(s) {
  mine = yours(s);
  const key = JSON.stringify([mine, s.blackout, s.authored, s.on, s.premade?.title, s.premade?.on, s.premade?.version]), next = nextVersion(s);
  if (key === chipsWere) return;
  chipsWere = key;
  $("#chips").replaceChildren(...mine.map(m => {
    const b = make(`<button class="chip"><span></span><svg viewBox="0 0 10 10" aria-hidden="true"><path d="M1 1l8 8M9 1l-8 8"/></svg></button>`);
    $("span", b).textContent = m.label;
    b.setAttribute("aria-label", m.label + ", give back to the show");
    b.onclick = () => send(...m.undo);
    return b;
  }));
  $("#alone").hidden = mine.length > 0;
  text($("#alone"), s.blackout ? "Blackout is on. Behind it, the show runs by itself." : s.authored ? "An authored show is playing" : !s.on ? "The old dashboard has the room"
    : s.premade?.on ? `Premade show for ${s.premade.title}${version(s)}` : "The show runs by itself");
  $("#version").hidden = !next;
  $("#version").textContent = next ? `Use ${low(next[1])}` + (/version/i.test(next[1]) ? "" : " version") : "";
  $("#premade").hidden = !s.premade?.on || mine.length > 0;
  $("#premade").textContent = `Use ${title(mostly(s)) || "the design"} instead`;
  $("#handback").hidden = !mine.length;
  $("#handback").textContent = "Back to the show";
}
// Older versions of a premade show (choreo/songs/versions.py). The button and V go to the next one.
const low = s => s[0].toLowerCase() + s.slice(1);
const kept = s => s.premade?.on ? s.premade.versions.filter(v => v[0] !== "auto") : [];
function nextVersion(s) { const all = kept(s); return all.length > 1 ? all[(all.findIndex(v => v[0] === s.premade.version) + 1) % all.length] : null; }
function version(s) { const all = kept(s); return all.length > 1 && s.premade.version ? `, ${low(all.find(v => v[0] === s.premade.version)[1])}` : ""; }
const turnVersion = () => { const n = nextVersion(S); if (n) send("version", n[0]); };
$("#version").onclick = turnVersion;
$("#premade").onclick = () => send("premade", null, false);
$("#handback").onclick = () => mine.forEach(m => send(...m.undo));

// ── where are we ─────────────────────────────────────────────────────
const room = new Room($("#picture")), beats = $$("#beats i"), phrase = $$("#phrase i"), count = $("#count");
let sureSince = 0, soundSince = 0, dropAt = Infinity, beatTimer = 0, landed = 0;

const note = $("#note"), noteKey = $("button", note), noteLink = $("a", note);
let noteWas = "";
function tell(id, head = "", body = "", key, press, href) {
  if (id === noteWas) return;
  noteWas = id;
  note.hidden = !id;
  note.dataset.id = id;
  $("strong", note).textContent = head;
  $("span", note).textContent = body;
  noteKey.hidden = !key || !!href; noteLink.hidden = !href;
  (href ? noteLink : noteKey).textContent = key || "";
  noteLink.href = href || "#";
  noteKey.onpointerdown = e => e.button || press?.();
  noteKey.onclick = e => e.detail || press?.();
}

function notes(s, now) {
  if (!s.silent) soundSince = now;
  if (s.lock > .5 || s.silent) sureSince = now;
  if (!up) return tell("lost", "No connection to the show", "The lights go on by themselves. Trying again every second. If this stays, check that the show program runs and that this device is on the same network.");
  if (!s.running) return tell("not", "The new show is not running", "Choose a design in config.py (CHOREO) and start the program again, or use the old dashboard.", "Old dashboard", null, "/old");
  if (s.blackout) return tell("black", "Blackout", "Every light is off, and stays off until you bring it back.", "Lights back on", dark);
  if (s.authored) return tell("authored", "An authored show has the room", "Drops, holds, colours and designs wait until it is over. Master and blackout work.", "Old dashboard", null, "/old");
  if (!s.on) return tell("other", "Something from the old dashboard has the room", `“${cap(s.effect)}” is playing, so most of this desk does nothing.`, `Start ${title(mostly(s)) || "Forge"}`, () => choose(mostly(s) || "forge", "all"));
  if (s.silent && now - soundSince > 4000) return tell("quiet", "No sound is coming in", "Start the music. If it plays already, choose another sound source.", "Sound source", () => $("#setup").showModal());
  if (!s.silent && now - sureSince > 8000) return tell("beat", "Not sure of the beat", "The lights follow the kicks until it is found. To help, tap along.", "Tap the beat", () => send("tap"));
  tell("");
}

function onBeat() {
  clearTimeout(beatTimer);
  if (!up || document.hidden) return;
  const now = performance.now(), sure = S.lock > .5 && !S.silent, b = Math.floor(beat.at(now) * 4 + .02), here = ((b % 4) + 4) % 4;
  beats.forEach((el, i) => flag(el, "on", sure && i === here));
  beatTimer = setTimeout(() => requestAnimationFrame(onBeat), Math.max(8, beat.untilNext(now) - 6));      // the next frame after that is the beat
}

function countdown(s, now) {
  const left = up && !s.blackout && s.to_drop != null ? s.to_drop : Infinity, el = $("b", count), near = left <= NUMBER_FROM;
  flag(count, "on", left <= DOWN_FROM);
  if (left > DOWN_FROM) return;
  flag(count, "near", near);
  text($("small", count), near ? "Drop in" : "Drop in " + Math.ceil(left / 4) + " bars");
  text(el, near ? String(Math.max(1, Math.ceil(left))) : "");
  css(count, "--left", Math.min(1, left / NUMBER_FROM).toFixed(3));
}

// ── everything the show says ─────────────────────────────────────────
function show(now = performance.now()) {
  const s = S;
  if (!s.designs) return notes(s, now);
  if (room.draw(s.picture)) document.body.dataset.drawn = 1;
  s.swatch.forEach((c, i) => css(document.documentElement, "--show" + i, c));
  flag(document.body, "no-screen", !s.screen);        // no LED screen to send to: nothing to set
  css(document.documentElement, "--on-show", bright(s.swatch[0]) > .32 ? "#0b0a09" : "#fff");
  const sure = s.lock > .5 && !s.silent, building = s.held.includes("build");
  text($("#section"), s.silent && s.mood === "rest" ? "Silence" : s.mood === "calm" && s.section === "breakdown" ? "Breakdown" : MOODS[s.mood] || cap(s.mood));
  text($("#song"), s.premade?.on ? `${s.premade.title}${version(s) || ", its own show"}` : s.know?.title || s.song?.title || (s.since_drop >= 8 && s.since_drop < 400 && s.mood !== "drop" ? `Last drop ${Math.floor(s.since_drop / 4)} bars ago` : ""));
  text($("#known"), s.premade?.on || s.authored ? "" : s.know?.text || "");
  const known = s.lock > .2 && !s.silent;
  text($("#bpm"), known ? s.bpm.toFixed(0) : "");
  text($(".tempo span"), known ? "BPM" : s.silent ? "" : "No beat yet");
  flag($(".tempo"), "unsure", !sure);
  flag($("#beats"), "unsure", !sure);
  const turned = Math.min(7, Math.floor(s.phrase * 8)), wait = 8 - turned;
  phrase.forEach((el, i) => flag(el, "on", i <= turned));
  text($("#turn"), s.silent || s.blackout ? "" : wait === 1 ? "New look next bar" : `New look in ${wait} bars`);
  countdown(s, now);
  notes(s, now);

  for (const b of $$("[data-hold]")) {
    flag(b, "on", s.held.includes(b.dataset.hold));
    b.setAttribute("aria-pressed", s.held.includes(b.dataset.hold));
  }
  css($("#build"), "--fill", building ? Math.max(.02, s.build).toFixed(3) : 0);
  text($("#build .hint"), building ? s.build >= 1 ? "Full. Let go to drop" : "Let go to drop" : "Hold, let go to drop");
  if (s.drops !== landed) { if (landed) lit($("#drop")); landed = s.drops; }
  flag(document.body, "black", s.blackout);
  flag(document.body, "asleep", s.authored || !s.on);
  blackout.setAttribute("aria-pressed", s.blackout);
  text($("span", blackout), s.blackout ? "Lights back on" : "Blackout");

  const now_ = scope === "all" ? (mixed(s) ? null : s.designs.ceiling) : s.designs[scope];
  for (const [k, b] of Object.entries(scopeKeys)) {
    text($("small", b), k === "all" ? (mixed(s) ? "Mixed" : title(s.designs.ceiling)) : title(s.designs[k]));
    flag(b, "aim", k === scope);
  }
  for (const [k, b] of Object.entries(designKeys)) flag(b, "on", k === now_);
  for (const [k, b] of Object.entries(paletteKeys)) {
    flag(b, "on", k === (s.palette_pin || ""));
    flag(b, "now", k === s.colors && !s.palette_pin);
    if (!k) s.swatch.forEach((c, i) => css(b, "--c" + i, s.palette_pin ? ["#4a443e", "#3a3530", "#5c554d"][i] : c));     // automatic shows what the show picked
  }
  for (const b of $$("[data-mood]")) { flag(b, "on", b.dataset.mood === (s.mood_pin || "")); flag(b, "now", !s.mood_pin && b.dataset.mood === s.mood); }
  for (const k in FADERS) {
    const off = s.off.includes(k);
    setFader[k](k === "master" ? s.master : s.levels[k]);
    const el = $(`[data-name=${k}]`);
    flag(el, "off", off);
    flag(el, "yours", Math.abs((k === "master" ? s.master : s.levels[k]) - (k === "energy" ? .5 : 1)) > .005);
    if (offKey[k]) { text(offKey[k], off ? "Off" : "On"); offKey[k].setAttribute("aria-pressed", !off); }
  }
  showYours(s);
  setup(s, now);
}

function bright(hex) {
  const [r, g, b] = [1, 3, 5].map(i => (parseInt(hex.slice(i, i + 2), 16) / 255) ** 2.2);
  return .2126 * r + .7152 * g + .0722 * b;
}

// ── setup ────────────────────────────────────────────────────────────
const WHAT_TO_DO = {
  ceiling: ["Ceiling", "Doesn't answer. Check its power and that it is on the same network as this PC."],
  triangle: ["Triangle", "Doesn't answer. Check its power and that it is on the same network as this PC."],
  heads: ["Moving heads", "Nothing is being sent. Check the light box (Art-Net) and its cable, then restart the program."],
  apc: ["Pads (APC)", "Not connected. Plug in the USB cable. Everything also works from this page."],
};
let healthWas = "";
function setup(s) {
  const bad = ["ceiling", "triangle", "heads"].filter(k => s.health[k] === false);
  text($("#open-setup span"), bad.length === 1 ? WHAT_TO_DO[bad[0]][0] + " not answering" : bad.length ? bad.length + " lights not answering" : "Setup");
  flag($("#open-setup"), "bad", bad.length);
  if (!$("#setup").open) return;
  for (const b of $$("[data-source]")) flag(b, "on", b.dataset.source === s.sound.source);
  css($("#ear"), "--v", s.silent ? 0 : s.loud.toFixed(2));
  const device = s.sound.device ? `Listening to ${s.sound.device}. ` : "";
  text($("#ear-text"), device + (s.silent ? "Nothing to hear. Start the music, or try the other source." : "Sound is coming in."));
  text($("#beat-text"), s.lock > .5 ? `The beat is found: ${s.bpm.toFixed(1)} BPM.` : s.silent ? "No beat without music." : "Still looking for the beat. Tap along to help.");
  const songs = s.know?.songs;
  text($("#songs-text"), !s.know ? "Learning songs is switched off in config.py." : (songs === 1 ? "One song is" : (songs || "No") + " songs are") + " known. A song that plays to its end while the lights run is known the next time: its drops, builds and breaks.");
  $("#forget").hidden = !s.know?.id;
  text($("#forget small"), s.know?.title || "");
  const key = JSON.stringify([s.health, s.apc]);
  if (key === healthWas) return;
  healthWas = key;
  $("#health").replaceChildren(...Object.entries(WHAT_TO_DO).map(([k, [name, todo]]) => {
    const ok = k === "apc" ? s.apc : s.health[k];
    const li = make(`<li class="${ok ? "ok" : ok === null || k === "apc" ? "none" : "bad"}"><i></i><div><b></b><span></span></div></li>`);
    $("b", li).textContent = name;
    $("span", li).textContent = ok ? (k === "apc" ? "Connected." : "Working.") : ok === null ? "Not set up in config.py." : todo;
    return li;
  }));
}
$("#open-setup").onclick = () => { $("#setup").showModal(); show(); };
$("#forget").onclick = () => send("forget", S.know?.id);
$("#open-keys").onclick = () => $("#keys").showModal();
$$("dialog").forEach(d => d.addEventListener("click", e => (e.target === d || e.target.closest(".close")) && d.close()));
$$("nav button").forEach(b => b.onclick = () => document.body.dataset.tab = b.dataset.tab);

// ── go ───────────────────────────────────────────────────────────────
const away = on => { document.body.classList.toggle("away", on); $("main").toggleAttribute("data-away", on); };
let frame = 0;
connect({
  up() { away(false); sureSince = soundSince = performance.now(); catalogue(); requestAnimationFrame(onBeat); },
  down() { letGo(); away(true); clearTimeout(beatTimer); beats.forEach(el => flag(el, "on", false)); countdown(S); if (!document.hidden) notes(S, performance.now()); },
  state(s) { S = s; frame ||= requestAnimationFrame(now => { frame = 0; if (up) show(now); }); },
  error: say,
});
