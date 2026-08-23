/* ══════════════════════════════════════════════════════════════════════
   lawrail.js — the permanent law readout.  LIGHTDESK.md 4.5.

   check_laws() runs on every idle after an edit on a 250 ms debounce; the
   plan measured the whole 60-row pass, including the L11 dry render against
   two real ZQ03251 objects, at well inside "on every edit" on the real
   Overthinker file.  So the rail is live while you edit, not a report you
   run afterwards.

   Four rules this module must not break:
     * `detail` is free text — the UI MUST NOT paraphrase or parse it
       (4.5.1).  The row identity we key on is (law, name), which is stable,
       and the backend hands it to us as `key`.
     * a failing row is a SELECTION (4.5.2); a row that cannot be resolved
       to events SAYS SO rather than selecting nothing.
     * the known-explained rows are ANNOTATED, never suppressed (4.5.3),
       and the annotation is SERVED by /api/laws/known with its source
       cited — never invented here.
     * R8 — the app's own verdict is never READY.  It prints the two
       commands it does not run, in the engine's own words.
   ══════════════════════════════════════════════════════════════════════ */

import * as api from "./api.js";
import * as store from "./store.js";
import * as tracks from "./tracks.js";
import { $, el, clear, num, modal, escapeHtml } from "./util.js";

let rowsEl = null, chipsEl = null, metersEl = null, countEl = null, noteEl = null;
let known = null;

export function init() {
  rowsEl = $("law-rows");
  chipsEl = $("law-chips");
  metersEl = $("law-meters");
  countEl = $("law-count");
  noteEl = $("law-note");
  $("btn-laws").addEventListener("click", () => store.runLaws());
  $("btn-cuesheet").addEventListener("click", cueSheet);
  store.on("laws", render);
  store.on("chips", renderChips);
  api.lawsKnown().then((k) => { known = k; render(); }).catch(() => { known = null; });
  render();
  renderChips();
}

/** 4.5.3: the annotation is a lookup, and it never suppresses a row. */
function knownFor(r) {
  const rows = (known && known.rows) || [];
  for (const k of rows) {
    if (k.law === r.law && (!k.name || r.name.indexOf(k.name) >= 0)) return k;
  }
  return null;
}

export function render() {
  if (!rowsEl) return;
  clear(rowsEl);
  const rep = store.state.laws;
  if (!rep) {
    countEl.textContent = store.state.project ? "laws unavailable" : "no show open";
    countEl.className = "";
    if (metersEl) clear(metersEl);
    return;
  }
  const rows = rep.rows || [];
  countEl.textContent = rows.length + " rows · " + rep.failed + " failed · "
    + rep.warned + " warned" + (rep.ms ? "  (" + num(rep.ms, 0) + " ms)" : "");
  countEl.className = rep.failed ? "bad" : (rep.warned ? "warn" : "ok");

  /* R8: never our own verdict — name the two commands we do not run. */
  const cmds = rep.not_our_verdict || (store.state.notOurVerdict || {}).commands || [];
  noteEl.innerHTML = cmds.length
    ? cmds.map((c) => escapeHtml(c.what) + " <code>" + escapeHtml(c.cmd) + "</code>").join(" · ")
    : "the file is one verdict of three";

  /* The GROUPING is served (4.5.1): grouped for the author, not by law
     number, and each group carries its own reason. */
  const groups = rep.groups && rep.groups.length
    ? rep.groups.map((g) => g.id)
    : Array.from(new Set(rows.map((r) => r.group || "other")));
  const why = {};
  for (const g of (rep.groups || [])) why[g.id] = g.why;

  for (const gid of groups) {
    const list = rows.filter((r) => (r.group || "other") === gid);
    if (!list.length) continue;
    const bad = list.filter((r) => !r.ok).length;
    rowsEl.appendChild(el("div", { class: "law-group",
      text: gid + (why[gid] ? "  ·  " + why[gid] : "") + "  ·  " + list.length
        + " rows" + (bad ? "  ·  " + bad + " not passing" : "") }));
    for (const r of list) rowsEl.appendChild(lawRow(r));
  }
  const rest = rows.filter((r) => groups.indexOf(r.group || "other") < 0);
  if (rest.length) {
    rowsEl.appendChild(el("div", { class: "law-group", text: "other" }));
    for (const r of rest) rowsEl.appendChild(lawRow(r));
  }
  renderMeters(rep);
}

function lawRow(r) {
  const cls = r.ok ? "" : (r.severity === "error" ? " fail" : " warned");
  const k = r.ok ? null : knownFor(r);
  return el("div", {
    class: "law-row" + cls + (k ? " known" : ""),
    onclick: () => locate(r, k),
    title: k ? (k.why + "\n\nsource: " + k.source)
             : "click to select the events this row names",
  }, [
    el("span", { class: "lid", text: r.law }),
    el("span", {}, [
      el("span", { class: "lname", text: r.name }),
      el("span", { class: "ldetail", text: r.detail || "" }),
    ]),
    el("span", { class: "lmark",
      text: r.ok ? "PASS" : (r.severity === "error" ? "FAIL" : "WARN") }),
  ]);
}

/**
 * 4.5.2 — a failing row is a selection.  The backend does not publish a
 * row -> instants map, so what we can honestly do is select by SCOPE: an
 * L5 row selects the unanswered onsets' neighbourhood, and any other row
 * says plainly that it cannot be resolved rather than selecting nothing.
 */
function locate(r, k) {
  for (const n of document.querySelectorAll(".law-row.selected")) n.classList.remove("selected");
  if (r.ok) { store.emit("status", { msg: r.law + " " + r.name + " — " + r.detail }); return; }
  if (k) {
    modal(r.law + " " + r.name, el("div", { class: "hint", html:
      "<b>known, not yours.</b><br><br>" + escapeHtml(k.why)
      + "<br><br><span class=\"dim\">source: " + escapeHtml(k.source) + "</span>"
      + "<br><br>" + escapeHtml(r.detail || "") }), [{ label: "CLOSE" }]);
    return;
  }
  if (r.law === "L5" && String(r.name).indexOf("onset") >= 0) {
    if (selectUnanswered()) return;
  }
  store.emit("status", { msg: r.law + " " + r.name
    + " cannot be resolved to events — read the detail, it names its own number",
    kind: "warn" });
}

/** Jump to the first unanswered onset L5 counts, and select what is near it. */
function selectUnanswered() {
  const ov = store.state.overlay;
  if (!ov || !ov.lanes) return false;
  const misses = [];
  for (const lane of (ov.counted_lanes || Object.keys(ov.lanes))) {
    const row = ov.lanes[lane];
    if (!row || !row.onsets) continue;
    for (const q of row.onsets) if (q[2] && !q[1]) misses.push(q[0]);
  }
  if (!misses.length) return false;
  misses.sort((a, b) => a - b);
  store.emit("status", { msg: misses.length + " onset(s) inside a drop that no "
    + "laser event answers within a 32nd — the first is at " + num(misses[0], 3) + " s" });
  tracks.selectInstants([misses[0]]);
  return true;
}

/* ── 4.5.4 the three meters that are pictures, not numbers ────────── */
function renderMeters(rep) {
  clear(metersEl);
  const m = rep.meters;
  const P = store.state.profile || {};
  const th = P.meters || {};
  if (!m) {
    /* 6.9 rule 5: the law meters are SERVED, never mirrored. We will not
       parse them out of a `detail` string (4.5.1), so we say what the
       engine publishes and what it does not. */
    metersEl.appendChild(el("div", { class: "hint",
      text: "the contrast HUD, the strobe budget bar and the bed bar are "
        + "SERVED, never mirrored (6.9 rule 5) — this law report carries no "
        + "`meters` block, and the UI will not parse a number out of a "
        + "detail string (4.5.1)." }));
    const targets = [];
    if (th.contrast_floor !== undefined) {
      targets.push("contrast: error line " + th.contrast_floor + "x, target " + th.contrast_target + "x");
    }
    if (th.escalation !== undefined) targets.push("escalation rung " + th.escalation + "x");
    if (th.dark_cap !== undefined) targets.push("dark share cap " + th.dark_cap);
    if (th.onset_answer_floor !== undefined) targets.push("L5 floor " + th.onset_answer_floor);
    for (const t of targets) {
      metersEl.appendChild(el("div", { class: "kv" }, [
        el("span", { class: "k", text: "target" }), el("span", { class: "v", text: t }),
      ]));
    }
    return;
  }
  for (const key of Object.keys(m)) {
    const v = m[key];
    if (!v || typeof v !== "object" || !("value" in v)) continue;
    metersEl.appendChild(meter(
      key.toUpperCase(), v.value, v.max || v.budget || 1,
      num(v.value, 2) + (v.budget ? " / " + num(v.budget, 1) : ""),
      [{ at: v.floor, cls: "" }, { at: v.target, cls: "target" }], v.note || ""));
  }
}

const WARN_FRAC = 0.85;
const PCT = 100;

function meter(label, value, max, valueText, marks, note) {
  const frac = max ? Math.max(0, Math.min(1, value / max)) : 0;
  const bad = value > max;
  const bar = el("div", { class: "bar" }, [
    el("i", { class: bad ? "bad" : (frac > WARN_FRAC ? "warn" : ""),
              style: "width:" + (frac * PCT) + "%" }),
  ]);
  for (const mk of (marks || [])) {
    if (!mk || !isFinite(mk.at) || !max) continue;
    bar.appendChild(el("u", { class: mk.cls,
      style: "left:" + (Math.min(1, mk.at / max) * PCT) + "%" }));
  }
  return el("div", { class: "meter" }, [
    el("div", { class: "mlbl" }, [el("span", { text: label }), el("b", { text: valueText })]),
    bar,
    note ? el("div", { class: "note", text: note }) : null,
  ]);
}

/* ── 4.5.5 the five header chips ──────────────────────────────────── */
const CHIP_DEFS = [
  ["COVERAGE", "coverage", "with confirm_n the hard lock cannot arm before T — "
    + "the cues before it never fire on a fresh play. The single most "
    + "important number in the app."],
  ["KEY", "content_key", "a WAV absent from songbrain/db.npz is not poorly "
    + "recognised, it is ABSENT, and not one authored cue can fire."],
  ["ANCHORS", "anchors", "a stale .anchors.npz means the show never reaches "
    + "LOCKED_HARD and nothing fires at all."],
  ["ANNEX", "annex", "the transcription annex and its cross-checks."],
  ["WIRE", "wire", "the last logs/gate/wire_metrics.json, with its date — "
    + "the app's own preview never certifies a show."],
];

export function renderChips() {
  if (!chipsEl) return;
  clear(chipsEl);
  const s = store.state.chips || (store.state.laws && store.state.laws.chips);
  if (!s) {
    chipsEl.appendChild(el("span", { class: "chip dead", text: "STATUS ?" }));
    return;
  }
  for (const [label, key, why] of CHIP_DEFS) {
    const v = s[key];
    let cls = "dead", text = "?";
    if (v) {
      cls = v.ok === true ? "ok" : (v.ok === false ? "bad" : "warn");
      text = v.state || (v.pct !== undefined ? v.pct + " %" : (v.ok ? "ok" : "check"));
    }
    chipsEl.appendChild(el("span", {
      class: "chip " + cls,
      text: label + " " + text,
      title: (v && v.detail ? v.detail + "\n\n" : "") + why
        + (v && v.fix ? "\n\nfix: " + v.fix : ""),
      onclick: () => {
        if (!v) return;
        modal(label, el("div", { class: "hint", html:
          escapeHtml(v.detail || "") + "<br><br><span class=\"dim\">"
          + escapeHtml(why) + "</span>"
          + (v.fix ? "<br><br>fix: <code>" + escapeHtml(v.fix) + "</code>" : "")
          + (v.cmd ? "<br><br><code>" + escapeHtml(v.cmd) + "</code>" : "") }),
          [{ label: "CLOSE" }]);
      },
    }));
  }
}

async function cueSheet() {
  try {
    const r = await api.cuesheet(false);
    const md = typeof r === "string" ? r : (r.markdown || r.md || r.text || JSON.stringify(r));
    modal("CUE SHEET", el("pre", { text: md }), [{ label: "CLOSE" }]);
  } catch (e) {
    store.emit("status", { msg: "cue sheet unavailable: " + (e.detail || e.message), kind: "warn" });
  }
}
