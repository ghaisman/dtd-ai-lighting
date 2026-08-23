/* ══════════════════════════════════════════════════════════════════════
   inspector.js — typed per (track, action).  LIGHTDESK.md 4.2.8.

   The field list is GENERATED from tc.TRACK_ACTIONS plus the four optional
   parameter sets, so it offers exactly the required and optional keys for
   that pair and nothing else.  For a `lasers.gesture` it offers exactly the
   macro's own `reads` list with its `defaults` — a parameter the macro does
   not read is a LOAD ERROR, so the type gate is physical, not a convention.

   Every enumerated value comes from the live catalogue (5.1) and every
   range from the fixture profile (2.4.5).  Nothing numeric is typed here.

   The read-only block is the other half of the panel's job: the authored
   index, the resolved t_s, off_grid with the offset from the nearest bar
   AND the nearest 16th, the delay_s impact-ordering hairline (shown, and
   never "fixable"), and the section bucket the cue is metered in.
   ══════════════════════════════════════════════════════════════════════ */

import * as store from "./store.js";
import * as transport from "./transport.js";
import { $, el, clear, num, escapeHtml } from "./util.js";

let host = null, titleEl = null;

export function init() {
  host = $("inspector-host");
  titleEl = $("inspector-title");
  store.on("selection", render);
  store.on("project", render);
  store.on("view", renderIfSectionOnly);
  store.on("catalog", render);
  render();
}

let lastWasSection = false;
function renderIfSectionOnly() { if (lastWasSection) render(); }

/* ── which catalogue an enumerated param draws from ─────────────────
   The KEYS are engine/catalog.py's own, so a catalogue that grows a member
   grows the dropdown with no change here (R18).  A value may draw from more
   than one list where the grammar accepts both (a mover `program` name is a
   program OR a manual scene). */
const CATALOG_FOR = {
  "lasers.state.pattern": ["shapes"],
  "lasers.state.color": ["colors", "palette_colors"],
  "lasers.state.symmetry": ["symmetries"],
  "lasers.state.palette": ["palettes"],
  "lasers.state.flow": ["capabilities"],
  "lasers.state.wave": ["capabilities"],
  "lasers.state.draw": ["capabilities"],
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

/* ── render ───────────────────────────────────────────────────────── */
export function render() {
  if (!host) return;
  clear(host);
  const c = store.index.cueByI.get(store.state.focus);
  if (!c) { renderSection(); return; }
  lastWasSection = false;
  titleEl.textContent = c.track + "." + c.action + "  #" + c.i;

  const spec = ((store.state.actions || {})[c.track] || {})[c.action];
  if (!spec) {
    host.appendChild(el("div", { class: "hint bad",
      text: "no action table from the backend — the inspector cannot type "
        + "itself. GET /catalog/actions is missing." }));
    return;
  }

  /* the label is a first-class field: the cue sheet is what a human diffs */
  host.appendChild(field("label", el("input", {
    type: "text", value: c.label || "",
    onchange: async (e) => {
      const r = await store.applyEdit(
        { op: "cue.set_label", args: { i: c.i, label: e.target.value } },
        "label cue #" + c.i);
      if (!r.ok) fail(e.target, r.why);
    },
  }), false));

  host.appendChild(el("div", { class: "subhead", text: "params" }));

  let keys = spec.req.concat(spec.opt);
  if (c.track === "lasers" && c.action === "gesture") {
    const kind = (c.params || {}).kind;
    const g = entryOf(catalogList("gestures"), kind);
    if (g && g.reads) keys = ["kind"].concat(g.reads);
    if (g && g.doc) host.appendChild(el("div", { class: "hint", text: g.doc }));
  }

  for (const k of keys) {
    const required = spec.req.indexOf(k) >= 0;
    host.appendChild(paramField(c, k, required));
  }

  /* the structured half belongs to the lane stack, not to a text box */
  if ((c.params || {}).lanes) {
    host.appendChild(el("div", { class: "subhead", text: "lanes" }));
    host.appendChild(el("div", { class: "hint",
      text: Object.keys(c.params.lanes).join(", ")
        + "  —  edited in the LANE STACK, where the step grid and the step "
        + "string are one value (6.4)." }));
  }

  renderReadOnly(c);
}

function fail(input, why) {
  const f = input.closest(".field");
  if (f) f.classList.add("bad");
  store.emit("status", { msg: "REFUSED: " + why, kind: "bad" });
}

function field(label, ctl, required) {
  return el("div", { class: "field" + (required ? " req" : "") }, [
    el("label", { text: label }),
    el("div", { class: "ctl" }, [ctl]),
  ]);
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
    sel.appendChild(el("option", { value: "", text: required ? "— choose —" : "— unset —" }));
    for (const e of list) {
      const nm = e.name || e;
      const why = refusedOf(e);
      const bits = [nm];
      if (e.extent_class) bits.push("[" + e.extent_class + "]");
      if (why) bits.push("REFUSED: " + why);
      const opt = el("option", { value: nm, text: bits.join(" ") });
      if (why) opt.disabled = true;
      if (nm === v) opt.selected = true;
      sel.appendChild(opt);
    }
    if (v !== undefined && !entryOf(list, v)) {
      const opt = el("option", { value: v, text: v + "  (not in the live catalogue)" });
      opt.selected = true;
      sel.appendChild(opt);
    }
    const wrap = field(key, sel, required);
    const e = entryOf(list, v);
    if (e && (e.desc || e.doc || e.reason)) {
      wrap.appendChild(el("div", { class: "hint", style: "grid-column:2",
        text: (e.desc || e.doc || "") + (e.reason ? "  ·  " + e.reason : "") }));
    }
    return wrap;
  }

  if (BOOL_PARAMS.has(key)) {
    const sel = el("select", { onchange: (e) => commit(e.target.value === "true", e.target) });
    for (const b of ["true", "false"]) {
      const o = el("option", { value: b, text: b });
      if (String(!!v) === b) o.selected = true;
      sel.appendChild(o);
    }
    return field(key, sel, required);
  }

  if (UNIT_PARAMS.has(key)) {
    /* the unit vocabulary is the catalogue's, never this file's (R3) */
    const units = (store.state.catalogs || {}).units || ["both", "L", "R", "alt"];
    const sel = el("select", { onchange: (e) => commit(e.target.value, e.target) });
    for (const u of units) {
      const o = el("option", { value: u, text: u });
      if ((v === undefined ? "both" : v) === u) o.selected = true;
      sel.appendChild(o);
    }
    return field(key, sel, required);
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
    return field(key, txt, required);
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
  const wrap = field(key, inp, required);
  if (rng) {
    wrap.appendChild(el("div", { class: "hint", style: "grid-column:2",
      text: "range " + rng.lo + " … " + rng.hi + (rng.note ? "  ·  " + rng.note : "") }));
  }
  return wrap;
}

/* ── the read-only half (4.2.8) ───────────────────────────────────── */
function renderReadOnly(c) {
  const g = store.grid();
  host.appendChild(el("div", { class: "subhead", text: "resolved (read-only)" }));
  const rows = [];
  rows.push(["authored index", "#" + c.i]);
  rows.push(["t_s", String(c.t_s)]);
  if (g) {
    const b = store.barOf(c.t_s);
    rows.push(["bar.beat16", b.bar + "." + num(b.beat16, 3)]);
    const nearestBar = Math.round((c.t_s - g.t0) / g.bar);
    const dBar = c.t_s - (g.t0 + nearestBar * g.bar);
    const step16 = g.beat / 4;
    const d16 = c.t_s - (g.t0 + Math.round((c.t_s - g.t0) / step16) * step16);
    rows.push(["off nearest bar", (dBar * MS_PER_S).toFixed(1) + " ms"]);
    rows.push(["off nearest 1/16", (d16 * MS_PER_S).toFixed(1) + " ms"]);
  }
  rows.push(["off_grid", c.off_grid ? "yes — authored to t_s, never snapped" : "no"]);
  if (c.delay_s) rows.push(["delay_s", c.delay_s + "  (impact ordering — derived, not authored)"]);
  if (c.section) rows.push(["section", c.section + (c.rank ? "  rank " + c.rank : "")]);
  if (c.impact) rows.push(["impact", "yes — state cues at this instant defer to it"]);
  for (const [k, v] of rows) {
    host.appendChild(el("div", { class: "kv" }, [
      el("span", { class: "k", text: k }), el("span", { class: "v", text: v }),
    ]));
  }
  host.appendChild(el("div", { class: "subhead", text: "at" }));
  host.appendChild(el("div", { class: "hint",
    text: JSON.stringify(c.at || {}) + "  —  a bar/beat16 snap writes {bar, beat16}; "
      + "an onset or a free placement writes {t_s} verbatim (4.3.3)." }));
}
const MS_PER_S = 1000;

/* ── with nothing selected: the section under the playhead (7.6) ──── */
function renderSection() {
  lastWasSection = true;
  const t = transport.songT();
  const s = store.sectionAt(t);
  titleEl.textContent = s ? ("section: " + s.name) : "no selection";
  if (!store.state.project) {
    host.appendChild(el("div", { class: "hint",
      text: "no show open. OPEN a show, or drop a WAV on the window to start "
        + "the import gates (7.1)." }));
    return;
  }
  if (!s) {
    host.appendChild(el("div", { class: "hint",
      text: "Nothing selected, and the playhead is outside every section. "
        + "Sections are the metering buckets: every density floor, "
        + "anti-periodicity window and escalation score is per section, and a "
        + "wrong kind is worse than no section (7.6)." }));
    return;
  }
  const kinds = (store.state.catalogs || {}).section_kinds || [];
  host.appendChild(field("name", el("input", {
    type: "text", value: s.name || "",
    onchange: (e) => sectionEdit(s, { name: e.target.value }, e.target),
  }), true));
  const sel = el("select", { onchange: (e) => sectionEdit(s, { kind: e.target.value }, e.target) });
  for (const k of kinds) {
    const o = el("option", { value: k, text: k });
    if (k === s.kind) o.selected = true;
    sel.appendChild(o);
  }
  host.appendChild(field("kind", sel, true));
  host.appendChild(field("rank", el("input", {
    type: "number", value: s.rank || 0, step: 1,
    onchange: (e) => sectionEdit(s, { rank: Number(e.target.value) }, e.target),
  }), false));
  host.appendChild(el("div", { class: "kv" }, [
    el("span", { class: "k", text: "span" }),
    el("span", { class: "v", text: num(s.t0, 3) + " … " + num(s.t1, 3) + " s" }),
  ]));
  if (s.note) host.appendChild(el("div", { class: "hint", text: s.note }));
  host.appendChild(el("div", { class: "hint warn",
    text: "A section edit re-runs the laws immediately — every metric is "
      + "measured per section (7.6)." }));

  const cov = coverageProposals();
  if (cov) {
    host.appendChild(el("div", { class: "subhead", text: "annex coverage (the proposal source)" }));
    host.appendChild(el("div", { class: "hint", html: escapeHtml(cov) }));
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
const COVERAGE_CLIP = 1200;
