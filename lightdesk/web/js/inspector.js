/* ══════════════════════════════════════════════════════════════════════
   inspector.js — THE CONTEXT PANEL.  LIGHTDESK.md 4.2.8 · UX2 §3.1, §5.2.

   UX2's organising idea in one file: there is ONE panel, it shows WHAT IS
   SELECTED AND NOTHING ELSE, and when nothing is selected it is not there.
   The shell publishes that panel and its three tabs (Cue · Shapes · Beam);
   this file fills the Cue tab, names the subject, and is the only thing
   that knows whether the Beam tab has anything to say — so it is the one
   that turns it off when the selection is not a laser cue.  When there is
   no shell panel at all, `contextPanel()` builds one and this file fills
   that instead; neither case is special-cased below.

   Three things this file must get right:

     * THE TYPE GATE IS PHYSICAL.  The field list is generated from the
       backend's own `track_actions`, so a pair offers exactly its required
       and optional keys and nothing else.  M1 read
       `actions[track][action]` and `spec.req` — the payload is
       `actions[track].actions[action]` with `required`/`optional`, so the
       lookup missed by one level and EVERY cue on EVERY show rendered a
       red "no action table from the backend" instead of a single field
       (UX2 §1.7).  Fixed here; it is the panel doing its declared job.

     * THE ENGINE'S SENTENCES ARE VERBATIM (F9).  A refused edit prints the
       loader's own words, unparsed and unparaphrased, against the field
       that caused it.  We rewrite our labels, never the engine's speech.

     * NOTHING NUMERIC IS TYPED HERE.  Every enumerated value comes from
       the live catalogue (5.1) and every range from the fixture profile
       (2.4.5) — R9.
   ══════════════════════════════════════════════════════════════════════ */

import * as store from "./store.js";
import * as transport from "./transport.js";
import { el, clear, num, mmss } from "./util.js";
import { contextPanel, firstOf, onDeskKey } from "./laserapi.js";

const MS_PER_S = 1000;
const COVERAGE_CLIP = 1200;
/** ids this module will use if the shell still publishes them (§2.4.3). */
const HOST_IDS = ["inspector-host"];
const TITLE_IDS = ["inspector-title"];

let host = null, titleEl = null, panel = null;
let lastRefusal = null;
/** optional params the author asked to see on THIS cue — a reveal, never
 *  a write: an unset key stays unset until it is given a value. */
let revealed = new Set();
let revealedFor = -1;

export function init() {
  panel = contextPanel();
  host = firstOf(HOST_IDS);
  if (!host) {
    /* no shell host: make one inside whatever panel we just got (2.4.3) */
    host = el("div", {});
    panel.body("cue").appendChild(host);
  }
  host.classList.add("ld-ins");
  titleEl = firstOf(TITLE_IDS);

  /* Enter commits the field you are in.  Every field writes on `change`,
     and a browser only raises `change` on blur; without this the value a
     person typed and pressed Enter on sat in the box, apparently accepted
     and actually unwritten, until they happened to click somewhere else. */
  host.addEventListener("keydown", (e) => {
    if (e.key !== "Enter") return;
    const t = e.target;
    if (!t || t.tagName !== "INPUT" || t.type === "range" || t.type === "checkbox") return;
    e.preventDefault();
    t.blur();
  });

  store.on("selection", () => { revealed = new Set(); lastRefusal = null; render(); });
  store.on("project", render);
  store.on("view", renderIfSectionOnly);
  store.on("catalog", render);
  store.on("transport", renderIfSectionOnly);
  store.on("refused", (r) => { lastRefusal = r && r.why ? String(r.why) : null; render(); });

  /* §5.3 — the focus toggle: collapse the panel without losing the
     selection, and bring it back.  `\` was unbound. */
  onDeskKey("\\", () => panel.toggle());

  render();
}

let lastWasSection = false;
function renderIfSectionOnly() { if (lastWasSection && panel.isOpen()) render(); }

/* ── plain language (UX2 §6) ──────────────────────────────────────── */
const TRACK_WORD = {
  lasers: "Lasers", movers: "Movers", ceiling: "Ceiling",
  triangle: "Triangle", look: "Look", room: "Room", accent: "Accent",
  moment: "Moment", ceremony: "Ceremony",
};
const LASER_ACTION_WORD = {
  state: "look", step: "step", pattern: "pattern", gesture: "move",
  cue: "named cue", dim: "brightness", arm: "on / off",
};
const ACTION_HELP = {
  "lasers.state": "the sustained picture — what the two units hold until "
    + "something changes it",
  "lasers.step": "one change to one lane, at this instant",
  "lasers.pattern": "a repeating figure over a span of bars",
  "lasers.gesture": "a named move from the catalogue, expanded by the engine",
};

/** Our label for a parameter.  The engine's key is kept as a small tag
 *  beside it, because that is the word the show file uses. */
const LABEL = {
  label: "name", name: "name", pattern: "shape", color: "colour",
  palette: "colour set", size: "size", x: "across", y: "height",
  angle: "angle", spin: "spin", lit: "lit", unit: "which units",
  yflip: "flip", symmetry: "pair mode", canon_offset: "canon delay",
  hero: "hero", level: "brightness", on: "on", dim: "what changes",
  value: "to", dur_ms: "over (ms)", env: "curve", hz: "rate (Hz)",
  ms: "milliseconds", base: "from", of: "of", src_label: "source label",
  onsets: "beat hits", kind: "move", beats: "beats", bars: "bars",
  span: "span", frames: "frames", crossed: "crossed", to: "to",
  from: "from", offset: "offset", steps: "steps", lanes: "lanes",
  grid: "grid", vary: "variation", len_bars: "length (bars)",
  repeat: "repeat", quantize: "quantize", flow: "flow", wave: "wave",
  draw: "draw", surfaces: "surfaces", arc: "arc", hit: "hit",
  carrier: "carrier", moment: "moment", follow: "follow", keys: "keys",
  tokens: "tokens", white: "white",
};
const GROUPS = [
  ["Look", "what the light does",
    ["pattern", "color", "palette", "size", "x", "y", "angle", "spin",
     "lit", "yflip", "flow", "wave", "draw", "hero", "white", "level"]],
  ["The pair", "how the two units differ",
    ["unit", "symmetry", "canon_offset", "crossed"]],
  ["Timing", "when and for how long",
    ["dur_ms", "env", "hz", "ms", "beats", "bars", "span", "frames",
     "len_bars", "repeat", "grid", "quantize", "onsets", "offset", "steps"]],
];
function groupOf(key) {
  for (const g of GROUPS) if (g[2].indexOf(key) >= 0) return g[0];
  return "Other";
}
function labelOf(key) { return LABEL[key] || key.split("_").join(" "); }

/* ── which catalogue an enumerated param draws from ─────────────────
   The KEYS are engine/catalog.py's own, so a catalogue that grows a member
   grows the dropdown with no change here (R18). */
const CATALOG_FOR = {
  "lasers.state.pattern": ["shapes"],
  "lasers.state.color": ["colors", "palette_colors"],
  "lasers.state.symmetry": ["symmetries"],
  "lasers.state.palette": ["palettes"],
  "lasers.state.flow": ["capabilities"],
  "lasers.state.wave": ["capabilities"],
  "lasers.state.draw": ["capabilities"],
  "lasers.step.dim": ["laser_lanes"],
  "lasers.gesture.kind": ["gestures"],
  "lasers.gesture.color": ["colors", "palette_colors"],
  "lasers.gesture.pattern": ["shapes"],
  "lasers.cue.name": ["legacy_laser_cues"],
  "movers.program.name": ["mover_programs", "mover_scenes"],
  "movers.pose.name": ["mover_poses"],
  "ceiling.program.name": ["led_programs"],
  "look.look.name": ["looks"],
  "look.palette.name": ["palettes"],
  "triangle.moment.name": ["moments"],
  "moment.fire.name": ["moments"],
  "room.hold.carrier": ["carriers"],
  "room.release.carrier": ["carriers"],
  "accent.hit.moment": ["moments"],
  "accent.hit.surfaces": ["fixtures"],
  "ceremony.drop.arc": ["arcs"],
  "ceremony.drop.hit": ["hits"],
};

/**
 * Refused means REFUSED, in the catalogue's own words.  Each list flags it
 * differently because each asks a different question of the rig, and the
 * entry is greyed and kept — never hidden.  A name in the palette that
 * nothing renders is the mechanism of this repo's two most expensive bugs.
 */
function refusedOf(e) {
  if (!e || typeof e !== "object") return "";
  if (e.verified === false) return e.reason || "bench-unverified";
  if (e.available === false) return e.reason || "unavailable on this rig";
  if (e.renders === false) return e.reason || "no renderer consumes it";
  if (e.legal_under_exclusive === false) return e.reason || "L1: illegal under exclusive authority";
  if (e.refused === true) return e.reason || "refused";
  return "";
}
const BOOL_PARAMS = new Set(["on", "lit", "yflip", "hero", "crossed", "white"]);
const UNIT_PARAMS = new Set(["unit"]);
const STRUCT_PARAMS = new Set(["lanes", "vary", "env", "steps", "tokens", "spin",
                               "surfaces", "keys", "grid", "follow"]);
const NORM_PARAMS = new Set(["size", "x", "y", "angle", "level", "to", "from", "base", "of"]);

function catalogList(names) {
  const c = store.state.catalogs || {};
  const out = [];
  for (const name of [].concat(names || [])) {
    const raw = c[name];
    if (!raw) continue;
    if (Array.isArray(raw)) {
      for (const e of raw) out.push(typeof e === "object" ? e : { name: e });
    } else {
      for (const k of Object.keys(raw)) {
        out.push(Object.assign({ name: k }, typeof raw[k] === "object" ? raw[k] : {}));
      }
    }
  }
  return out.length ? out : null;
}

function entryOf(list, name) {
  if (!list) return null;
  for (const e of list) if ((e.name || e) === name) return typeof e === "object" ? e : { name: e };
  return null;
}

/**
 * §1.7 — the payload is `track_actions[track] = {actions, lanes, enabled,
 * reason}` and each action is `{required, optional, state, vocab}`.  Both
 * levels are normalised here so the rest of the file reads one shape.
 */
export function actionSpec(track, action) {
  const t = (store.state.actions || {})[track];
  if (!t) return null;
  const table = t.actions || t;
  const a = table[action];
  if (!a || typeof a !== "object") return null;
  return {
    required: a.required || a.req || [],
    optional: a.optional || a.opt || [],
    state: a.state, vocab: a.vocab || {},
    lanes: t.lanes || [], enabled: t.enabled !== false, reason: t.reason || "",
  };
}

/* UX2 D6 — the engine's own sentence is printed ONCE.  A gesture's `doc`
   is both the cue's note and the selected `kind` option's note; printing
   both put ~120 duplicate words in a 380 px panel.  Every prose block goes
   through here, so the second copy is dropped, never the first. */
const shownProse = new Set();
function proseOnce(text) {
  const k = String(text || "").replace(/\s+/g, " ").trim();
  if (!k) return false;
  if (shownProse.has(k)) return false;
  shownProse.add(k);
  return true;
}

/* ── render ───────────────────────────────────────────────────────── */
export function render() {
  if (!host) return;
  clear(host);
  shownProse.clear();
  const c = store.index.cueByI.get(store.state.focus);
  if (!c) { renderSection(); return; }
  lastWasSection = false;
  if (revealedFor !== c.i) { revealed = new Set(); revealedFor = c.i; }

  const track = TRACK_WORD[c.track] || c.track;
  const act = c.track === "lasers"
    ? (LASER_ACTION_WORD[c.action] || c.action) : c.action;
  const subject = track + " · " + act;
  const meta = "#" + c.i + "    " + mmss(c.t_s) + barSuffix(c.t_s);
  panel.setSubject(subject, meta);
  setTitle(subject, meta);
  /* §3.1 — the Beam tab is live for a laser cue and says so otherwise */
  panel.enable("beam", c.track === "lasers",
    c.track === "lasers" ? "what the two units are drawing at the playhead"
      : "the beam view is for laser cues");

  const help = ACTION_HELP[c.track + "." + c.action];
  if (help && proseOnce(help)) host.appendChild(el("div", { class: "ld-ins-help", text: help }));
  if (lastRefusal) host.appendChild(refusalBlock(lastRefusal));

  const spec = actionSpec(c.track, c.action);
  if (!spec) {
    host.appendChild(el("div", { class: "ld-refusal" }, [
      el("b", { text: "this desk has no type for " + c.track + "." + c.action + "." }),
      el("div", { class: "ld-refusal-why",
        text: "GET /api/catalog answered without a track_actions entry for "
          + "it, so the panel will not guess a field list. Reload the "
          + "catalogue, or open a show this build knows." }),
    ]));
    renderReadOnly(c);
    return;
  }
  if (!spec.enabled && spec.reason) {
    host.appendChild(el("div", { class: "ld-ins-warn", text: spec.reason }));
  }

  /* the name is a first-class field: the cue sheet is what a human diffs */
  host.appendChild(field("name", "label", el("input", {
    type: "text", value: c.label || "",
    title: c.label || "",
    placeholder: "what this cue is, in your words",
    onchange: async (e) => {
      const r = await store.applyEdit(
        { op: "cue.set_label", args: { i: c.i, label: e.target.value } },
        "name cue #" + c.i);
      if (!r.ok) fail(e.target, r.why);
    },
  }), false));

  /* WHAT IS SELECTED AND NOTHING ELSE: every required key, plus every
     optional key this cue actually carries.  The rest is one disclosure
     away and is listed by name, so nothing is hidden — only quiet. */
  let keys = spec.required.slice();
  const set = [], unset = [];
  let optional = spec.optional.slice();
  if (c.track === "lasers" && c.action === "gesture") {
    const g = entryOf(catalogList("gestures"), (c.params || {}).kind);
    if (g && g.reads) optional = g.reads.slice();
    if (g && g.doc && proseOnce(g.doc))
      host.appendChild(el("div", { class: "ld-ins-help", text: g.doc }));
  }
  for (const k of optional) {
    if (keys.indexOf(k) >= 0) continue;
    if ((c.params || {})[k] !== undefined || revealed.has(k)) set.push(k);
    else unset.push(k);
  }
  keys = keys.concat(set);
  for (const k of keys) host.appendChild(paramField(c, k, spec.required.indexOf(k) >= 0));

  if (unset.length) host.appendChild(addSetting(c, unset));

  /* the structured half belongs to the laser detail drawer, not a text box */
  if ((c.params || {}).lanes) {
    host.appendChild(el("div", { class: "ld-ins-help",
      text: "lanes: " + Object.keys(c.params.lanes).join(", ")
        + " — drawn and edited in LASER DETAIL, where the step grid and the "
        + "step string are one value." }));
  }

  renderReadOnly(c);
}

/** The shell's own title element, when it publishes one. */
function setTitle(subject, meta) {
  if (!titleEl) return;
  clear(titleEl);
  titleEl.appendChild(el("b", { text: subject }));
  if (meta) titleEl.appendChild(el("span", { class: "ld-ins-meta", text: meta }));
}

function barSuffix(t) {
  const g = store.grid();
  if (!g) return "";
  const b = store.barOf(t);
  return "   bar " + b.bar + "." + num(b.beat16, 0);
}

/** F9 — the engine's own words, unparsed and unparaphrased. */
function refusalBlock(why) {
  return el("div", { class: "ld-refusal" }, [
    el("b", { text: "the engine refused that edit — nothing changed." }),
    el("div", { class: "ld-refusal-why", text: why }),
  ]);
}

function fail(input, why) {
  const f = input.closest(".ld-field");
  if (f) f.classList.add("ld-field-bad");
  lastRefusal = why;
  const box = input.closest(".ld-ins");
  if (box && !box.querySelector(".ld-refusal")) {
    box.insertBefore(refusalBlock(why), box.firstChild);
  }
  store.emit("status", { msg: "REFUSED: " + why, kind: "bad" });
}

function field(label, key, ctl, required) {
  const lab = el("label", {}, [
    el("span", { class: "ld-field-name", text: label }),
    key && key !== label ? el("span", { class: "ld-field-key", text: key }) : null,
  ]);
  return el("div", { class: "ld-field" + (required ? " ld-req" : "") }, [
    lab, el("div", { class: "ld-field-ctl" }, [ctl]),
  ]);
}

/** The unset optional keys, by name, grouped — a reveal, never a write. */
function addSetting(c, unset) {
  const wrap = el("details", { class: "ld-more" }, [
    el("summary", { text: "more settings  ·  " + unset.length + " not set" }),
  ]);
  const byGroup = {};
  for (const k of unset) (byGroup[groupOf(k)] = byGroup[groupOf(k)] || []).push(k);
  for (const g of GROUPS.map((x) => x[0]).concat(["Other"])) {
    if (!byGroup[g]) continue;
    const why = (GROUPS.find((x) => x[0] === g) || [])[1] || "";
    wrap.appendChild(el("div", { class: "ld-more-group" }, [
      el("b", { text: g }), why ? el("i", { text: why }) : null,
    ]));
    const row = el("div", { class: "ld-more-keys" });
    for (const k of byGroup[g]) {
      row.appendChild(el("button", {
        class: "ld-chip", text: labelOf(k), title: "engine key: " + k,
        onclick: () => { revealed.add(k); render(); },
      }));
    }
    wrap.appendChild(row);
  }
  return wrap;
}

function paramField(c, key, required) {
  const params = c.params || {};
  const v = params[key];
  const path = c.track + "." + c.action + "." + key;
  const commit = async (value, input) => {
    const r = await store.applyEdit(
      { op: "cue.set_param", args: { i: c.i, key, value } },
      "set " + key + " = " + JSON.stringify(value));
    if (!r.ok) fail(input, r.why);
  };

  /* enumerated: the catalogue is the truth about the fixture, including
     what it will not do — refused entries are shown, greyed, with reason */
  const catName = CATALOG_FOR[path];
  if (catName) {
    const list = catalogList(catName) || [];
    const sel = el("select", {
      onchange: (e) => commit(e.target.value === "" ? null : e.target.value, e.target),
    });
    sel.appendChild(el("option", { value: "", text: required ? "— choose —" : "— not set —" }));
    for (const e of list) {
      const nm = e.name || e;
      const why = refusedOf(e);
      const bits = [nm];
      if (e.extent_class) bits.push("[" + e.extent_class + "]");
      if (why) bits.push("blocked on this rig: " + why);
      const opt = el("option", { value: nm, text: bits.join("  ") });
      if (why) opt.disabled = true;
      if (nm === v) opt.selected = true;
      sel.appendChild(opt);
    }
    if (v !== undefined && !entryOf(list, v)) {
      const opt = el("option", { value: v, text: v + "  (not in the live catalogue)" });
      opt.selected = true;
      sel.appendChild(opt);
    }
    const wrap = field(labelOf(key), key, sel, required);
    const e = entryOf(list, v);
    if (e && (e.desc || e.doc || e.reason)) {
      const note = (e.desc || e.doc || "") + (e.reason ? "  ·  " + e.reason : "");
      if (proseOnce(note)) wrap.appendChild(el("div", { class: "ld-field-note", text: note }));
    }
    return wrap;
  }

  if (BOOL_PARAMS.has(key)) {
    const sel = el("select", { onchange: (e) => commit(e.target.value === "true", e.target) });
    for (const b of ["true", "false"]) {
      const o = el("option", { value: b, text: b === "true" ? "yes" : "no" });
      if (String(!!v) === b) o.selected = true;
      sel.appendChild(o);
    }
    return field(labelOf(key), key, sel, required);
  }

  if (UNIT_PARAMS.has(key)) {
    /* the unit vocabulary is the catalogue's, never this file's (R3) */
    const units = (store.state.catalogs || {}).units || ["both", "L", "R", "alt"];
    const sel = el("select", { onchange: (e) => commit(e.target.value, e.target) });
    for (const u of units) {
      const o = el("option", { value: u, text: u === "both" ? "both units" : u });
      if ((v === undefined ? "both" : v) === u) o.selected = true;
      sel.appendChild(o);
    }
    return field(labelOf(key), key, sel, required);
  }

  if (STRUCT_PARAMS.has(key)) {
    const txt = el("input", {
      type: "text", value: v === undefined ? "" : JSON.stringify(v),
      onchange: (e) => {
        let parsed;
        try { parsed = e.target.value === "" ? null : JSON.parse(e.target.value); }
        catch (err) { fail(e.target, "not JSON: " + err.message); return; }
        commit(parsed, e.target);
      },
    });
    const w = field(labelOf(key), key, txt, required);
    w.appendChild(el("div", { class: "ld-field-note",
      text: "written as JSON — this value is a structure, not a number" }));
    return w;
  }

  /* A value that is a word is edited as a word.  M1 sent every key
     without a catalogue to a number box, so `dim: "size"` rendered as an
     EMPTY number field and the author could not see, let alone keep, the
     value that was already there. */
  if (typeof v === "string") {
    const txt = el("input", {
      type: "text", value: v,
      onchange: (e) => commit(e.target.value === "" ? null : e.target.value,
                              e.target),
    });
    return field(labelOf(key), key, txt, required);
  }

  /* numbers: the range comes from the profile, never from this file */
  const P = store.state.profile || {};
  const rng = (P.param_ranges || {})[key] || (NORM_PARAMS.has(key) ? P.norm_range : null);
  const inp = el("input", {
    type: "number",
    value: v === undefined ? "" : v,
    step: (rng && rng.step) || "any",
    min: rng ? rng.lo : null,
    max: rng ? rng.hi : null,
    onchange: (e) => {
      const raw = e.target.value;
      commit(raw === "" ? null : Number(raw), e.target);
    },
  });
  const wrap = field(labelOf(key), key, inp, required);
  if (rng) {
    wrap.appendChild(el("div", { class: "ld-field-note",
      text: rng.lo + " to " + rng.hi + (rng.note ? "  ·  " + rng.note : "") }));
  }
  return wrap;
}

/* ── where it sits (4.2.8's read-only half, in plain words) ───────── */
function renderReadOnly(c) {
  const g = store.grid();
  const rows = [];
  rows.push(["cue number", "#" + c.i]);
  rows.push(["time", mmss(c.t_s) + "   (" + c.t_s + " s)"]);
  if (g) {
    const b = store.barOf(c.t_s);
    rows.push(["bar", b.bar + "." + num(b.beat16, 3)]);
    const nearestBar = Math.round((c.t_s - g.t0) / g.bar);
    const dBar = c.t_s - (g.t0 + nearestBar * g.bar);
    const step16 = g.beat / 4;
    const d16 = c.t_s - (g.t0 + Math.round((c.t_s - g.t0) / step16) * step16);
    rows.push(["off the nearest bar", (dBar * MS_PER_S).toFixed(1) + " ms"]);
    rows.push(["off the nearest 1/16", (d16 * MS_PER_S).toFixed(1) + " ms"]);
  }
  rows.push(["on the grid", c.off_grid
    ? "no — authored to an exact time, and never snapped afterwards" : "yes"]);
  if (c.delay_s) {
    rows.push(["impact delay", c.delay_s + " s — worked out from the impact "
      + "ordering, not authored, and not fixable here"]);
  }
  if (c.section) rows.push(["section", c.section + (c.rank ? "   rank " + c.rank : "")]);
  if (c.impact) rows.push(["impact", "yes — held cues at this instant defer to it"]);

  const d = el("details", { class: "ld-more" }, [
    el("summary", { text: "where it sits" }),
  ]);
  for (const r of rows) {
    d.appendChild(el("div", { class: "ld-kv" }, [
      el("span", { class: "ld-k", text: r[0] }),
      el("span", { class: "ld-v", text: r[1] }),
    ]));
  }
  d.appendChild(el("div", { class: "ld-kv" }, [
    el("span", { class: "ld-k", text: "written as" }),
    el("span", { class: "ld-v", text: JSON.stringify(c.at || {}) }),
  ]));
  d.appendChild(el("div", { class: "ld-field-note",
    text: "a bar snap writes {bar, beat16}; a beat hit or a free placement "
      + "writes {t_s} verbatim." }));
  host.appendChild(d);
}

/* ── with nothing selected: the section under the playhead (7.6) ────
   The panel is CLOSED when nothing is selected (UX2 §3.1) — this is what
   it holds when a person opens it anyway, which is the only way the desk
   can express "a section is selected". */
function renderSection() {
  lastWasSection = true;
  revealedFor = -1;
  const t = transport.songT();
  const s = store.sectionAt(t);
  panel.enable("beam", false, "the beam view is for laser cues");
  if (!store.state.project) {
    panel.setSubject("No show open", "");
    setTitle("No show open", "");
    host.appendChild(el("div", { class: "ld-ins-help",
      text: "Open a show to begin, or drop a WAV on the window to start the "
        + "import checks." }));
    return;
  }
  if (!s) {
    panel.setSubject("Nothing selected", "the playhead is outside every section");
    setTitle("Nothing selected", "the playhead is outside every section");
    host.appendChild(el("div", { class: "ld-ins-help",
      text: "Click a cue on the timeline to edit it. Sections are the "
        + "buckets every check is measured in — a wrong kind is worse than "
        + "no section." }));
    return;
  }
  panel.setSubject("Section · " + s.name,
    mmss(s.t0) + " to " + mmss(s.t1) + "   " + (s.kind || ""));
  setTitle("Section · " + s.name,
    mmss(s.t0) + " to " + mmss(s.t1) + "   " + (s.kind || ""));
  if (lastRefusal) host.appendChild(refusalBlock(lastRefusal));

  const kinds = (store.state.catalogs || {}).section_kinds || [];
  host.appendChild(field("name", "name", el("input", {
    type: "text", value: s.name || "",
    onchange: (e) => sectionEdit(s, { name: e.target.value }, e.target),
  }), true));
  const sel = el("select", { onchange: (e) => sectionEdit(s, { kind: e.target.value }, e.target) });
  for (const k of kinds) {
    const o = el("option", { value: k, text: k });
    if (k === s.kind) o.selected = true;
    sel.appendChild(o);
  }
  host.appendChild(field("kind", "kind", sel, true));
  host.appendChild(field("rank", "rank", el("input", {
    type: "number", value: s.rank || 0, step: 1,
    onchange: (e) => sectionEdit(s, { rank: Number(e.target.value) }, e.target),
  }), false));
  host.appendChild(el("div", { class: "ld-kv" }, [
    el("span", { class: "ld-k", text: "span" }),
    el("span", { class: "ld-v", text: num(s.t0, 3) + " to " + num(s.t1, 3) + " s" }),
  ]));
  if (s.note) host.appendChild(el("div", { class: "ld-field-note", text: s.note }));
  host.appendChild(el("div", { class: "ld-ins-warn",
    text: "Changing a section re-runs every check straight away — each one "
      + "is measured per section." }));

  const cov = coverageProposals();
  if (cov) {
    const d = el("details", { class: "ld-more" }, [
      el("summary", { text: "where the section proposals come from" }),
      el("div", { class: "ld-field-note", text: cov }),
    ]);
    host.appendChild(d);
  }
}

async function sectionEdit(s, patch, input) {
  /* sections are addressed by INDEX in the header's own array (7.6) */
  const i = store.index.sections.indexOf(s);
  if (i < 0) { fail(input, "that section is no longer in the header"); return; }
  const r = await store.applyEdit(
    { op: "section.edit", args: { i, patch } },
    "section " + (s.name || i) + ": " + Object.keys(patch).join(", "));
  if (!r.ok) fail(input, r.why);
}

function coverageProposals() {
  const a = store.state.annex;
  const cov = a && a.lanes && a.lanes.coverage;
  if (!cov) return "";
  try { return JSON.stringify(cov).slice(0, COVERAGE_CLIP); } catch (e) { return ""; }
}
