/* ══════════════════════════════════════════════════════════════════════
   lawrail.js — THE CHECKS.  LIGHTDESK.md 4.5 · UX2 §5.2, §7.5.

   M1 gave the law rail 172 px (15.8 % of the window, 91 % black) to show
   FOUR of its 68 rows: `#law-rows` had a 2020 px scrollHeight inside a
   137 px window.  UX2 turns that into ONE LINE:

       ✓ 60 checks · 1 warning      contrast —      2.3% of cues can't
                                                    fire at the start    ⌄

   …and puts all 60 rows in a sheet that takes over the stage on `G`.  The
   verdict is always on screen; the detail is one keystroke away; the
   resting screen carries ZERO law rows (UX2 9.1 A10), which is why the
   rows are built when the sheet is attached and not before.

   Four rules this module must not break:
     * `detail` is free text — the UI MUST NOT paraphrase or parse it
       (4.5.1).  Every row's detail, and every chip's, is printed VERBATIM.
       The plain sentences UX2 §6 asks for are OUR labels beside them,
       never a rewrite of theirs.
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
import { el, clear, num, modal } from "./util.js";
import { firstOf, onDeskKey, popover } from "./laserapi.js";

const MS_PER_S = 1000;
const NEXT_TICK = 0;

/* The ids the shell publishes.  UX2's names first, M1's after, so this
   module works against either markup and names both (2.4.3). */
const ID = {
  verdict: ["law-verdict"],
  contrast: ["law-contrast"],
  chip: ["law-chip"],
  expand: ["status-expand"],
  rows: ["law-rows"],
  meters: ["law-meters"],
  chips: ["law-chips"],
  count: ["law-count"],
  note: ["law-note"],
  run: ["btn-laws"],
  cuesheet: ["btn-cuesheet"],
  metersTab: ["checks-tabs"],
  pane: ["checks-pane"],
};

let rowsEl = null, chipsEl = null, metersEl = null, countEl = null, noteEl = null;
let verdictEl = null, contrastEl = null, chipEl = null, expandEl = null;
let paneEl = null;
let known = null;

export function init() {
  verdictEl = firstOf(ID.verdict);
  contrastEl = firstOf(ID.contrast);
  chipEl = firstOf(ID.chip);
  expandEl = firstOf(ID.expand);
  rowsEl = firstOf(ID.rows);
  chipsEl = firstOf(ID.chips);
  metersEl = firstOf(ID.meters);
  countEl = firstOf(ID.count);
  noteEl = firstOf(ID.note);
  paneEl = firstOf(ID.pane);

  const run = firstOf(ID.run);
  if (run) run.addEventListener("click", () => store.runLaws());
  const cs = firstOf(ID.cuesheet);
  if (cs) cs.addEventListener("click", cueSheet);

  /* the verdict IS the way in — clicking it presses the shell's own
     expander, so one handler decides what "the sheet is open" means */
  if (verdictEl) verdictEl.addEventListener("click", openSheet);
  if (contrastEl) contrastEl.addEventListener("click", (e) => {
    openSheet();
    raiseSheetTab("meters");
    if (!sheetIsUp()) explainContrast(e.currentTarget);
  });
  if (chipEl) chipEl.addEventListener("click", (e) => explainChip(e.currentTarget));
  if (expandEl) expandEl.addEventListener("click", later);

  /* G already runs the laws in keys.js; here it is also what builds the
     rows, so one key means "check, and show me" (UX2 §5.2). */
  onDeskKey("g", later);
  /* whatever closes the sheet — Esc, the Close button, another surface
     taking the stage — the rows go with it. UX2 9.1 A10 is a statement
     about the resting screen, not only about the first paint. */
  window.addEventListener("keydown", (e) => { if (e.key === "Escape") later(); });
  store.on("ui", later);

  store.on("laws", render);
  store.on("chips", render);
  api.lawsKnown().then((k) => { known = k; render(); }).catch(() => { known = null; });
  render();
}

/* ── the sheet: the rows exist only while it is attached ──────────── */
function sheetIsUp() {
  const n = paneEl || rowsEl;
  if (!n || !n.isConnected) return false;
  return n.getBoundingClientRect().height > 0;
}
function syncSheet() {
  if (!rowsEl) return;
  if (sheetIsUp()) renderSheet();
  else clear(rowsEl);
}
function later() { setTimeout(syncSheet, NEXT_TICK); }
function openSheet() { if (expandEl) expandEl.click(); later(); }
function raiseSheetTab(which) {
  const tabs = firstOf(ID.metersTab);
  if (!tabs) return;
  const b = tabs.querySelector('[data-sheet="' + which + '"]');
  if (b) b.click();
}

/** 4.5.3: the annotation is a lookup, and it never suppresses a row. */
function knownFor(r) {
  const rows = (known && known.rows) || [];
  for (const k of rows) {
    if (k.law === r.law && (!k.name || r.name.indexOf(k.name) >= 0)) return k;
  }
  return null;
}

/* ══ 1. THE LINE (UX2 §7.5) ═══════════════════════════════════════ */
export function render() {
  const rep = store.state.laws;
  paintVerdict(rep);
  paintContrast(rep);
  paintChip();
  if (sheetIsUp()) renderSheet();
}

function paintVerdict(rep) {
  if (!verdictEl) return;
  if (!rep) {
    verdictEl.textContent = store.state.project
      ? "checks have not run yet" : "no show open";
    verdictEl.className = "st-verdict";
    return;
  }
  const rows = rep.rows || [];
  const bad = rows.filter((r) => !r.ok && r.severity === "error");
  let text, cls;
  if (rep.failed) {
    /* when it is failing the left slot also names the first two */
    const names = bad.slice(0, 2).map((r) => r.law).join(", ");
    text = "✕ " + rep.failed + " failing" + (names ? " — " + names : "");
    cls = "st-verdict bad";
  } else if (rep.warned) {
    text = "⚠ " + rows.length + " checks · " + rep.warned + " warning"
      + (rep.warned === 1 ? "" : "s");
    cls = "st-verdict warn";
  } else {
    text = "✓ " + rows.length + " checks";
    cls = "st-verdict ok";
  }
  verdictEl.textContent = text;
  verdictEl.className = cls;
  verdictEl.title = "every check the engine runs on this show — click, or "
    + "press G, for all of them";
  if (countEl) {
    countEl.textContent = rows.length + " checks · " + rep.failed + " failing · "
      + rep.warned + " warning" + (rep.warned === 1 ? "" : "s")
      + (rep.ms ? "   (" + num(rep.ms, 0) + " ms)" : "");
  }
}

/**
 * The contract wants the contrast HUD permanently on screen and UX2 says
 * the NUMBER satisfies that.  When the report carries no `meters` block we
 * say so instead of inventing one: 6.9 rule 5 forbids mirroring a meter,
 * and 4.5.1 forbids parsing a number out of a detail string.
 */
function paintContrast(rep) {
  if (!contrastEl) return;
  const m = (rep && rep.meters) || null;
  const c = m && (m.contrast || m.CONTRAST);
  const P = store.state.profile || {};
  const th = P.meters || {};
  if (c && typeof c.value === "number") {
    const floor = th.contrast_floor;
    const target = th.contrast_target;
    contrastEl.textContent = "contrast " + num(c.value, 2) + "×";
    contrastEl.className = "st-contrast"
      + (floor !== undefined && c.value < floor ? " bad"
        : (target !== undefined && c.value < target ? " warn" : " ok"));
    contrastEl.title = "how far the brightest moment is above the quietest";
    return;
  }
  /* honest, and not a broken-looking dash: the check ran, the engine
     published no meters block, and we will not read a number out of a
     sentence to fill the slot (4.5.1, 6.9 rule 5). */
  contrastEl.textContent = "contrast not measured";
  contrastEl.className = "st-contrast";
  contrastEl.title = "this check run published no measured meters — the "
    + "lines it would be measured against are in the checks sheet";
}

function explainContrast(anchor) {
  const P = store.state.profile || {};
  const th = P.meters || {};
  const box = el("div", { class: "ld-pop-body" });
  box.appendChild(el("div", { class: "ld-pop-note",
    text: "The contrast picture, the strobe budget bar and the bed bar are "
      + "SERVED by the engine, never mirrored here, and this run published "
      + "no meters block. These are the lines they are measured against:" }));
  const targets = [];
  if (th.contrast_floor !== undefined) {
    targets.push(["contrast", "below " + th.contrast_floor + "× fails, "
      + th.contrast_target + "× is the target"]);
  }
  if (th.escalation !== undefined) targets.push(["escalation", th.escalation + "× a rung"]);
  if (th.dark_cap !== undefined) targets.push(["dark share", "at most " + th.dark_cap]);
  if (th.onset_answer_floor !== undefined) {
    targets.push(["beat hits answered", "at least " + th.onset_answer_floor]);
  }
  for (const t of targets) {
    box.appendChild(el("div", { class: "ld-kv" }, [
      el("span", { class: "ld-k", text: t[0] }),
      el("span", { class: "ld-v", text: t[1] }),
    ]));
  }
  popover(anchor, box, "Contrast");
}

/* ── the one chip, and only when it is not fine (UX2 §7.5) ────────── */
const CHIP_ORDER = ["content_key", "anchors", "annex", "wire", "coverage"];
const CHIP_LABEL = {
  coverage: "how much of the show can fire",
  content_key: "recognising the song",
  anchors: "the sync points",
  annex: "the timeline notes",
  wire: "the last full render",
};
const CHIP_WHY = {
  coverage: "the show can't lock onto the music instantly, so the cues "
    + "before it never fire on a fresh play. The single most important "
    + "number in the app.",
  content_key: "a WAV absent from the fingerprint database is not poorly "
    + "recognised, it is ABSENT, and not one authored cue can fire.",
  anchors: "stale sync points mean the show never locks hard, and nothing "
    + "fires at all.",
  annex: "the transcription notes and their cross-checks.",
  wire: "the last full render, with its date — this app's own preview "
    + "never certifies a show.",
};

function chipSentence(key, v) {
  if (!v) return "";
  if (key === "coverage") {
    if (v.pct === undefined) return "coverage unknown";
    return v.pct + "% of cues can't fire at the start";
  }
  if (key === "content_key") {
    return v.ok ? "Song recognised"
      : "Song not in the fingerprint database — nothing will fire";
  }
  if (key === "anchors") {
    return v.ok ? "Sync points fresh"
      : "Sync points stale — the show will never lock, nothing fires";
  }
  if (key === "annex") {
    return v.ok ? "Timeline notes found" : "No timeline notes for this song";
  }
  if (key === "wire") {
    const when = v.mtime ? new Date(v.mtime * MS_PER_S)
      .toLocaleDateString(undefined, { day: "numeric", month: "short" }) : "";
    const age = v.age_days === undefined ? ""
      : " (" + num(v.age_days, 1) + " days old)";
    return (v.ok ? "Last full render: " : "The render is stale: ")
      + (when || v.state || "unknown") + age;
  }
  return v.state || (v.ok ? "ok" : "check");
}

/** The chip the line shows: the worst thing that is not fine, and when
 *  everything is fine, coverage — but only while it is above zero. */
function worstChip() {
  const s = store.state.chips || (store.state.laws && store.state.laws.chips);
  if (!s) return null;
  for (const k of CHIP_ORDER) {
    const v = s[k];
    if (v && v.ok === false) return { key: k, v: v, bad: true };
  }
  const cov = s.coverage;
  if (cov && cov.pct) return { key: "coverage", v: cov, bad: false };
  return null;
}

function paintChip() {
  if (!chipEl) return;
  const w = worstChip();
  if (!w) { chipEl.hidden = true; chipEl.textContent = ""; return; }
  chipEl.hidden = false;
  chipEl.textContent = chipSentence(w.key, w.v);
  chipEl.className = "st-chip" + (w.bad ? " bad" : " warn");
  chipEl.title = CHIP_WHY[w.key] || "";
}

function explainChip(anchor) {
  const w = worstChip();
  if (!w) return;
  const box = el("div", { class: "ld-pop-body" });
  box.appendChild(el("div", { class: "ld-pop-note", text: CHIP_WHY[w.key] || "" }));
  /* 4.5.1 — the engine's own sentence, verbatim */
  if (w.v.detail) box.appendChild(el("div", { class: "ld-verbatim", text: w.v.detail }));
  if (w.v.fix) box.appendChild(el("code", { class: "ld-cmd", text: w.v.fix }));
  if (w.v.cmd) box.appendChild(el("code", { class: "ld-cmd", text: w.v.cmd }));
  popover(anchor, box, CHIP_LABEL[w.key] || w.key);
}

/* ══ 2. THE SHEET (UX2 §7.5) ══════════════════════════════════════ */
const GROUP_WORD = {
  density: "Density", music: "The music", variety: "Variety",
  space: "Space", pair: "The pair", fixture: "The fixture",
  contract: "The file's own promises", other: "Other",
};

/** Called when the sheet is (or has just been) attached.  Exported so a
 *  shell can build the rows the instant it opens the sheet. */
export function renderSheet() {
  if (!rowsEl) return;
  clear(rowsEl);
  renderChips();
  const rep = store.state.laws;
  if (!rep) {
    rowsEl.appendChild(el("div", { class: "ld-empty",
      text: store.state.project
        ? "the checks have not run yet — press Check now"
        : "no show open" }));
    if (metersEl) clear(metersEl);
    return;
  }
  const rows = rep.rows || [];

  /* R8: never our own verdict — name the two commands we do not run. */
  if (noteEl) {
    clear(noteEl);
    const cmds = rep.not_our_verdict || (store.state.notOurVerdict || {}).commands || [];
    if (!cmds.length) {
      noteEl.appendChild(el("span", { class: "ld-pop-note",
        text: "this file is one verdict of three" }));
    }
    for (const c of cmds) {
      noteEl.appendChild(el("div", { class: "ld-cmdrow" }, [
        el("span", { class: "ld-k", text: c.what }),
        el("code", { class: "ld-cmd", text: c.cmd }),
        el("button", { class: "ld-btn", text: "copy",
          onclick: () => copy(c.cmd) }),
      ]));
    }
  }

  /* The GROUPING is served (4.5.1): grouped for the author, not by law
     number, and each group carries its own reason.  Collapsed by default;
     every group with a failure or a warning opens itself. */
  const groups = rep.groups && rep.groups.length
    ? rep.groups.map((g) => g.id)
    : Array.from(new Set(rows.map((r) => r.group || "other")));
  const why = {};
  for (const g of (rep.groups || [])) why[g.id] = g.why;

  for (const gid of groups.concat(["__rest"])) {
    const list = gid === "__rest"
      ? rows.filter((r) => groups.indexOf(r.group || "other") < 0)
      : rows.filter((r) => (r.group || "other") === gid);
    if (!list.length) continue;
    const bad = list.filter((r) => !r.ok).length;
    const fail = list.filter((r) => !r.ok && r.severity === "error").length;
    const d = el("details", { class: "ld-lawgroup" });
    if (bad) d.setAttribute("open", "");
    d.appendChild(el("summary", {}, [
      el("b", { text: GROUP_WORD[gid] || gid }),
      el("i", { text: why[gid] || "" }),
      el("span", {
        class: "ld-lawcount" + (fail ? " bad" : (bad ? " warn" : "")),
        text: bad ? (fail ? fail + " failing" : bad + " to look at")
          : list.length + " pass",
      }),
    ]));
    for (const r of list) d.appendChild(lawRow(r));
    rowsEl.appendChild(d);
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
    el("span", { class: "lmark",
      text: r.ok ? "PASS" : (r.severity === "error" ? "FAIL" : "WARN") }),
    el("span", {}, [
      el("span", { class: "lname", text: r.name }),
      el("span", { class: "lid", text: r.law }),
      /* 4.5.1 — free text, printed and never parsed */
      el("span", { class: "ldetail", text: r.detail || "" }),
    ]),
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
    modal(r.law + " " + r.name, el("div", { class: "ld-pop-body" }, [
      el("b", { text: "known, not yours." }),
      el("div", { class: "ld-pop-note", text: k.why }),
      el("div", { class: "ld-dim", text: "source: " + k.source }),
      el("div", { class: "ld-verbatim", text: r.detail || "" }),
    ]), [{ label: "CLOSE" }]);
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
  store.emit("status", { msg: misses.length + " beat hit(s) inside a drop that "
    + "no laser event answers within a 32nd — the first is at "
    + num(misses[0], 3) + " s" });
  tracks.selectInstants([misses[0]]);
  return true;
}

/* ── 4.5.4 the meters that are pictures, not numbers ──────────────── */
function renderMeters(rep) {
  if (!metersEl) return;
  clear(metersEl);
  const m = rep.meters;
  const P = store.state.profile || {};
  const th = P.meters || {};
  if (!m) {
    /* 6.9 rule 5: the law meters are SERVED, never mirrored. We will not
       parse them out of a `detail` string (4.5.1), so we say what the
       engine publishes and what it does not. */
    metersEl.appendChild(el("div", { class: "ld-empty",
      text: "The contrast picture, the strobe budget bar and the bed bar "
        + "are drawn from numbers the engine publishes. This run published "
        + "none, and the desk will not read a number out of a sentence. "
        + "These are the lines they are measured against:" }));
    const targets = [];
    if (th.contrast_floor !== undefined) {
      targets.push(["contrast", "below " + th.contrast_floor + "× fails, "
        + th.contrast_target + "× is the target"]);
    }
    if (th.escalation !== undefined) targets.push(["escalation", th.escalation + "× a rung"]);
    if (th.dark_cap !== undefined) targets.push(["dark share", "at most " + th.dark_cap]);
    if (th.onset_answer_floor !== undefined) {
      targets.push(["beat hits answered", "at least " + th.onset_answer_floor]);
    }
    for (const t of targets) {
      metersEl.appendChild(el("div", { class: "ld-kv" }, [
        el("span", { class: "ld-k", text: t[0] }),
        el("span", { class: "ld-v", text: t[1] }),
      ]));
    }
    return;
  }
  for (const key of Object.keys(m)) {
    const v = m[key];
    if (!v || typeof v !== "object" || !("value" in v)) continue;
    metersEl.appendChild(meter(
      key.split("_").join(" "), v.value, v.max || v.budget || 1,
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

/* ── 4.5.5 the five header chips, in plain sentences ──────────────── */
export function renderChips() {
  if (!chipsEl) return;
  clear(chipsEl);
  const s = store.state.chips || (store.state.laws && store.state.laws.chips);
  if (!s) {
    chipsEl.appendChild(el("div", { class: "ld-empty",
      text: "no show open, so there is nothing to check" }));
    return;
  }
  for (const key of CHIP_ORDER) {
    const v = s[key];
    const ok = v ? (v.ok === true) : null;
    const row = el("div", {
      class: "ld-headchip " + (v === undefined ? "dead" : (ok === true ? "ok"
        : (ok === false ? "bad" : "warn"))),
    }, [
      el("div", { class: "ld-headchip-top" }, [
        el("b", { text: chipSentence(key, v) || CHIP_LABEL[key] }),
        el("span", { class: "ld-k", text: CHIP_LABEL[key] }),
      ]),
      /* 4.5.1 — the engine's own sentence, verbatim and unparsed */
      v && v.detail ? el("div", { class: "ld-verbatim", text: v.detail }) : null,
      el("div", { class: "ld-pop-note", text: CHIP_WHY[key] || "" }),
      v && v.fix ? el("code", { class: "ld-cmd", text: v.fix }) : null,
      v && v.cmd ? el("code", { class: "ld-cmd", text: v.cmd }) : null,
    ]);
    chipsEl.appendChild(row);
  }
}

function copy(text) {
  try {
    navigator.clipboard.writeText(text);
    store.emit("status", { msg: "copied: " + text });
  } catch (e) {
    store.emit("status", { msg: "could not copy — select it by hand", kind: "warn" });
  }
}

async function cueSheet() {
  try {
    const r = await api.cuesheet(false);
    const md = typeof r === "string" ? r : (r.markdown || r.md || r.text || JSON.stringify(r));
    modal("Cue sheet (what a human diffs)", el("pre", { text: md }), [{ label: "CLOSE" }]);
  } catch (e) {
    store.emit("status", { msg: "cue sheet unavailable: " + (e.detail || e.message), kind: "warn" });
  }
}
