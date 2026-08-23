/* ══════════════════════════════════════════════════════════════════════
   lanes.js — THE LANE STACK and THE STEP SEQUENCER.
   docs/design/LIGHTDESK.md §6.4 · RD-laser-designer.md §5.3–§5.5, §5.7.

   THE STEP GRID AND THE STEP STRING ARE ONE VALUE, edited from either
   side, always in sync. That is not a power-user nicety; it is the
   principle the repo runs on. A designer who learns `"3.4.5.5.6.6.7.7."`
   in the UI can paste it into a builder, a bug report or AUTHORING.md, and
   the app never becomes a layer of mystery over the grammar.

   The characters are the ENGINE's, served in the fixture profile:
     .  rest          x  hit at the lane's `hit`      -  sustain (extends
     _  forced return to base                            the previous event,
     1-9 level        0-9 a-f  16 places across `range`  no new event)
     s  gate burst at `hz` for `ms`

   THE WINDOW IS grid × len_bars AND CANNOT BE THE WRONG LENGTH. A step
   string that does not fill its window is a LOAD ERROR — "a miscount is a
   rhythm you did not write" — so resizing re-fills with `.` and this
   editor never emits a short string.

   ONSET MODE IS THE REASON THIS APP EXISTS. A lane's grid selector is
   `16 | 12 | onsets:<lane>`. In onset mode THE CELLS STOP BEING EVENLY
   SPACED: each cell is one transcribed onset in the window, drawn at its
   REAL time, in the lane's colour, with the CYCLE INDEX under it — because
   the step string cycles over successive onsets and the skip is
   POSITIONAL, not by distance, so `"x96x9x."` answers six of every seven
   and the designer has to be able to see WHICH one is skipped. An
   `offgrid` onset offers exactly one action: AUTHOR TO `t_s`.

   PER-UNIT L/R splits any lane, and the editor enforces the trap AT THE
   SPLIT: a per-unit `x`/`angle` op is room space ONLY under `unison`, and
   the loader refuses it under any other symmetry. Y is explicitly
   different — there is no `sym_pair_y`, so a per-unit `y` op is room space
   under every symmetry, which is why `fan_bounce` is per-unit-expandable
   everywhere. Both sentences are printed where the split happens.

   Nothing here computes a floor, a cap or a refusal (R9): an edit is
   staged, the server is asked, and whatever it says is shown verbatim.
   ══════════════════════════════════════════════════════════════════════ */

import { laserApiFrom, ensureLaserCss } from "./laserapi.js";


const num = (v, d) => (typeof v === "number" && isFinite(v) ? v : d);
const esc = (s) => String(s === undefined || s === null ? "" : s)
  .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
  .replace(/"/g, "&quot;");

/** The lane order the fixture and the laws think in (§6.4). Any lane the
 *  grammar allows but this list omits is appended after them, so a new
 *  LANE_KINDS entry appears without an app change. */
const LANE_ORDER = ["pattern", "color", "size", "size_follow", "x", "y",
  "angle", "yflip", "lit", "gate", "draw", "symmetry", "canon", "freeze"];

/** What each symmetry mode DOES — craft notes, not numbers. The list of
 *  modes itself comes from `tc.SYMMETRIES` through the fixture profile. */
const SYM_NOTE = {
  mirror: "reads as ONE object twice the width — the default",
  unison: "both heads do the same thing in room space; the ONLY symmetry "
    + "under which a per-unit x / angle op is room space",
  opposed: "the pair pulls apart",
  crossed: "reads as VOLUME — the only depth cue two heads have. Impacts "
    + "and hero bars only",
  canon: "R replays L an offset later; the lag is measured, correct and "
    + "surprising",
  solo_L: "R stands down",
  solo_R: "L stands down",
};

/** The onset lanes' colours are the WAVEFORM's colours, so a low-band
 *  spike and a kick tick read in one glance (§7.3). */
const LANE_INK = {
  kick: "#ffb84d", snare: "#2dff7f", wub: "#ff3344", wub_lfo: "#ff3344",
  vocal: "#5ce0ff", lead: "#b8ffd0",
};

/* ══════════════════════════════════════════════════════════════════════
   Step-string helpers — the STRING is the value; these only move around it
   ══════════════════════════════════════════════════════════════════════ */
export function stepsToString(steps) {
  const s = Array.isArray(steps) ? steps.join("|") : String(steps || "");
  return s.replace(/[|\s]/g, "");
}

export function setChar(str, i, ch) {
  if (i < 0 || i >= str.length) return str;
  return str.slice(0, i) + ch + str.slice(i + 1);
}

export function padTo(str, want, rest) {
  const r = rest || ".";
  let s = String(str || "").slice(0, want);
  while (s.length < want) s += r;
  return s;
}

/** Split a flat string back into per-bar rows — how a long pattern stays
 *  readable in the file. `parse_steps` accepts either. */
export function toBars(str, grid) {
  const out = [];
  for (let i = 0; i < str.length; i += grid) out.push(str.slice(i, i + grid));
  return out;
}

/* ══════════════════════════════════════════════════════════════════════
   The mounted lane stack
   ══════════════════════════════════════════════════════════════════════ */
/**
 * @param {HTMLElement} el
 * @param {object} ctx
 *   profile       the fixture profile (the step characters, the lane kinds,
 *                 the symmetries, the onset lane names)
 *   onsets        {lane: [{t, lvl, conf, agree, sub, res_ms, off16,
 *                          offgrid, db, step_db}, …]} from the annex
 *   onEdit(patch) staged edit: {i, lane, field, value} — the caller asks
 *                 the server and renders whatever it answers
 *   onPickShape(lane, ch, carrier)  open the shape browser on a token cell
 *   onAuthorToTs(onset, lane)       the one action an offgrid cell offers
 *   onSplit(lane, unit)             per-unit L/R, checked server-side
 */
export function mountLaneStack(el, ctx) {
  const state = {
    clip: null, findings: [], drag: null,
    profile: (ctx && ctx.profile) || {},
    onsets: (ctx && ctx.onsets) || {},
  };

  el.classList.add("ld-lanes");
  /* the drawer is hidden until a laser cue is selected: re-fit the bands
     the moment it has a width, and again whenever it is resized */
  if (typeof ResizeObserver === "function") {
    new ResizeObserver(() => fitBandText(el)).observe(el);
  }

  function chars() {
    return state.profile.step_chars || {};
  }

  function kindOf(lane) {
    const k = state.profile.lane_kinds || {};
    for (const name of Object.keys(k)) {
      if ((k[name] || []).indexOf(lane) >= 0) return name;
    }
    return lane === "size_follow" ? "follow" : "control";
  }

  /* ── one cell's character cycle, straight out of the grammar ────── */
  function cycle(lane, ch, dir) {
    const c = chars();
    const kind = kindOf(lane);
    if (kind === "gate") {
      const ring = [c.rest, c.hit, c.burst, c.sustain, c.base];
      return ring[(Math.max(0, ring.indexOf(ch)) + dir + ring.length)
        % ring.length];
    }
    if (kind === "bool") {
      const ring = [c.rest, "1", "0", c.sustain, c.base];
      return ring[(Math.max(0, ring.indexOf(ch)) + dir + ring.length)
        % ring.length];
    }
    if (kind === "position") {
      const hex = String(c.hex || "");
      const j = hex.indexOf(ch);
      if (j < 0) return hex[0] || c.rest;
      const n = j + dir;
      if (n < 0) return c.rest;
      return hex[Math.min(hex.length - 1, n)];
    }
    if (kind === "level") {
      const ring = [c.rest, "1", "2", "3", "4", "5", "6", "7", "8", "9",
        c.hit, c.sustain, c.base];
      return ring[(Math.max(0, ring.indexOf(ch)) + dir + ring.length)
        % ring.length];
    }
    // token lanes spell their values out in `tokens`; the browser picks
    return ch === c.rest ? c.hit : c.rest;
  }

  /* ── render ─────────────────────────────────────────────────────── */
  function render() {
    if (!state.clip) { el.innerHTML = ""; return; }
    const clip = state.clip;
    let html = '<div class="ld-lane-top">';
    html += '<span class="ld-lane-title">' + esc(clip.name || clip.section)
      + "</span>";
    html += '<span class="ld-lane-meta">bars ' + clip.bar0 + "–" + clip.bar1
      + " · " + (clip.bars || 0).toFixed(2) + " bars · " + clip.beats_per_bar
      + "/4 at " + (clip.bpm || 0).toFixed(3) + " BPM</span>";
    html += '<span class="ld-lane-cost">' + clip.cost.events + " events · "
      + clip.cost.per_bar + "/bar · " + clip.cost.rows + " wire rows · "
      + clip.cost.dark_events + " dark · " + clip.cost.strobe_s
      + " s gate</span>";
    html += "</div>";

    html += statementBand(clip);
    html += symmetryLane(clip);

    (clip.lanes || []).forEach((pat) => {
      html += patternBlock(pat, clip);
    });
    if (!(clip.lanes || []).length) {
      html += '<div class="ld-lane-empty">no tick lanes in this passage — '
        + "drag a shape onto a pattern lane, or arm an onset lane on "
        + "`size`</div>";
    }
    html += gestureTrack(clip);
    html += stepTrack(clip);
    html += findingsHtml();
    el.innerHTML = html;
    fitBandText(el);
    wire();
  }

  /* THE STATEMENT BAND is a band of SEGMENTS, not a lane. Each segment is
     one `lasers.state`; a boundary is a statement change. It shows its
     length in bars and the dimensions it NAMES, dimming the ones it does
     not — because a statement is CUMULATIVE, and that is the trap that
     cost the integration probe an off-grid angle hit. */
  function statementBand(clip) {
    const span = Math.max(1e-6, clip.t1 - clip.t0);
    let h = '<div class="ld-band"><div class="ld-band-label">STATEMENT</div>'
      + '<div class="ld-band-track">';
    const sts = (clip.statements || []).slice().sort((a, b) => a.t_s - b.t_s);
    const lefts = sts.map((q) => ((q.t_s - clip.t0) / span) * 100);
    sts.forEach((st, k) => {
      const left = lefts[k];
      const pv = st.preview || {};
      const drift = num(pv.size_delta, 0);
      const amber = drift > num(state.profile.extent_tol, 1);
      const dims = (st.dims || []).join(" ");
      h += '<div class="ld-seg' + (amber ? " ld-warn" : "")
        + (st.warnings && st.warnings.length ? " ld-hold" : "")
        + '" style="' + slotStyle(lefts, k) + '" data-i="' + st.i
        + '" title="' + esc(st.label) + "\n" + esc(dims)
        + (amber ? "\nauthored " + pv.size_authored + " renders "
          + pv.size_rendered : "")
        + (st.warnings || []).map((w) => "\n" + w).join("")
        + '">'
        + '<span class="ld-seg-bars">' + (st.hold_bars || 0).toFixed(1)
        + " bars</span>"
        + '<span class="ld-seg-dims">' + esc(dims) + "</span>"
        + (amber ? '<span class="ld-seg-drift">Δ' + drift.toFixed(2)
          + "</span>" : "")
        + "</div>";
    });
    h += "</div></div>";
    return h;
  }

  /* SYMMETRY is a STATEMENT variable, not a per-note one (L10). The modes
     come from the profile; the notes say what each one does. */
  function symmetryLane(clip) {
    const modes = state.profile.symmetries || [];
    let h = '<div class="ld-symlane"><div class="ld-band-label">SYMMETRY'
      + "</div><div class=\"ld-sym-modes\">";
    modes.forEach((m) => {
      const on = (clip.symmetry || []).some((s) => s.symmetry === m);
      h += '<button class="ld-chip ld-sym' + (on ? " ld-on" : "")
        + '" data-sym="' + esc(m) + '" title="' + esc(SYM_NOTE[m] || "")
        + '">' + esc(m) + "</button>";
    });
    h += '</div><div class="ld-sym-changes">'
      + (clip.symmetry || []).map((s) => s.symmetry
        + (s.canon_offset ? " " + s.canon_offset : "")
        + " @ " + s.t_s.toFixed(3)).join("  →  ")
      + (clip.symmetry && clip.symmetry.length
        ? "   (" + clip.symmetry.length + " change"
          + (clip.symmetry.length === 1 ? "" : "s")
          + " — L10 wants 2–4 in a drop)" : "")
      + "</div></div>";
    return h;
  }

  function patternBlock(pat, clip) {
    const onsetMode = pat.onset_grid;
    let h = '<div class="ld-pattern" data-i="' + pat.i + '">';
    h += '<div class="ld-pattern-head">'
      + '<span class="ld-chip ld-identity">len ' + pat.len_bars
      + " bars × " + pat.repeat + "</span>"
      + '<span class="ld-chip">grid ' + (onsetMode
        ? "onsets:" + esc(pat.onset_lane) + " q" + pat.quantize
        : pat.grid) + "</span>"
      + '<span class="ld-chip">unit ' + esc(pat.unit) + "</span>"
      + (pat.vary ? '<span class="ld-chip ld-vary">vary '
        + esc((pat.vary.cycle || []).join("")) + "</span>" : "")
      + '<span class="ld-pattern-label">' + esc(pat.label) + "</span>"
      + "</div>";
    (pat.rows || []).forEach((row) => {
      h += laneRow(row, pat, clip);
    });
    if (pat.vary) h += varyStrip(pat);
    h += "</div>";
    return h;
  }

  /* the cycle strip: [A][A][B][A] with swap_units_every_bars and
     cycle_beats beside it, and the live readout L7d wants */
  function varyStrip(pat) {
    const v = pat.vary || {};
    const cyc = v.cycle || [];
    const cb = num(v.cycle_beats, 0);
    let h = '<div class="ld-vary-strip">';
    cyc.forEach((name, i) => {
      h += '<span class="ld-vary-cell" data-variant="' + esc(name)
        + '">' + esc(name) + "</span>";
      if (i === cyc.length - 1) h += "";
    });
    if (cb) {
      h += '<span class="ld-vary-note">cycle_beats ' + cb
        + " · composite repeats every " + (cb * cyc.length) + " beats"
        + (pat.repeat > 1 ? "" : " — inert: it needs repeat > 1 to re-phase")
        + (pat.onset_grid ? " · inert in onset mode" : "") + "</span>";
    }
    if (v.swap_units_every_bars) {
      h += '<span class="ld-vary-note">swap_units_every_bars '
        + v.swap_units_every_bars + "</span>";
    }
    h += "</div>";
    return h;
  }

  function laneRow(row, pat, clip) {
    const kind = row.kind;
    const onsetMode = pat.onset_grid;
    const win = onsetMode ? row.steps.length : pat.window;
    let h = '<div class="ld-lane" data-lane="' + esc(row.lane)
      + '" data-i="' + pat.i + '" data-unit="' + esc(row.unit) + '">';
    h += '<div class="ld-lane-head">'
      + '<span class="ld-lane-name">' + esc(row.lane) + "</span>"
      + '<span class="ld-chip ld-lane-kind">' + esc(kind) + "</span>"
      + '<button class="ld-chip ld-unit" data-unit="' + esc(row.unit)
      + '" title="per-unit L/R. A per-unit x or angle op is ROOM SPACE ONLY '
      + 'UNDER unison — the renderer re-maps it by the pair rule otherwise. '
      + 'Y is different: there is no sym_pair_y, so a per-unit y op is room '
      + 'space under every symmetry.">' + esc(row.unit) + "</button>"
      + laneKeys(row)
      + '<span class="ld-lane-events">' + row.events + " ev</span>"
      + "</div>";
    h += '<div class="ld-lane-body">';
    h += onsetMode ? onsetCells(row, pat, clip) : gridCells(row, pat);
    h += '<input class="ld-lane-string" spellcheck="false" value="'
      + esc(row.steps) + '" data-want="' + win + '">';
    h += '<span class="ld-lane-window">' + row.steps.length + "/" + win
      + (onsetMode ? " onsets" : " steps") + "</span>";
    h += "</div></div>";
    return h;
  }

  function laneKeys(row) {
    const bits = [];
    if (row.base !== null && row.base !== undefined) bits.push("base " + row.base);
    if (row.hit !== null && row.hit !== undefined) bits.push("hit " + row.hit);
    if (row.env) bits.push("env [" + row.env.join(",") + "]");
    if (row.range) bits.push("range [" + row.range.join(",") + "]");
    if (row.ms) bits.push("ms " + row.ms);
    if (row.hz) bits.push("hz " + row.hz);
    if (row.follow) {
      bits.push("follow " + row.follow.lane + " amp " + row.follow.amp);
    }
    const toks = Object.keys(row.tokens || {});
    if (toks.length) {
      bits.push(toks.map((k) => k + "→" + row.tokens[k]).join(" "));
    }
    return '<span class="ld-lane-keys">' + esc(bits.join(" · ")) + "</span>";
  }

  function gridCells(row, pat) {
    const g = num(pat.grid, 16);
    let h = '<div class="ld-cells">';
    for (let i = 0; i < row.steps.length; i++) {
      const ch = row.steps[i];
      const beat = (i % g) / (g / (state.clip.beats_per_bar || 4));
      const cls = ["ld-cell"];
      if (i % g === 0) cls.push("ld-cell-bar");
      else if (Math.abs(beat - Math.round(beat)) < 1e-9) cls.push("ld-cell-beat");
      if (ch !== (chars().rest || ".")) cls.push("ld-cell-on");
      if (ch === chars().sustain) cls.push("ld-cell-sustain");
      if (ch === chars().base) cls.push("ld-cell-base");
      if (ch === chars().burst) cls.push("ld-cell-burst");
      h += '<span class="' + cls.join(" ") + '" data-i="' + i + '">'
        + esc(ch) + "</span>";
    }
    h += "</div>";
    return h;
  }

  /* ONSET MODE: the cells stop being evenly spaced. Each is one
     transcribed onset at its REAL time, with the CYCLE INDEX under it. */
  function onsetCells(row, pat, clip) {
    const lane = pat.onset_lane;
    const all = (state.onsets && state.onsets[lane]) || [];
    const inWin = all.filter((o) => o.t >= clip.t0 - 1e-9 && o.t < clip.t1);
    const span = Math.max(1e-6, clip.t1 - clip.t0);
    const ink = LANE_INK[lane] || "#2dff7f";
    let h = '<div class="ld-onsets" style="--lane-ink:' + ink + '">';
    if (!inWin.length) {
      h += '<span class="ld-onset-none">the annex publishes no ' + esc(lane)
        + " onsets in this window — the step string has nothing to cycle "
        + "over</span>";
    }
    inWin.forEach((o, k) => {
      const ch = row.steps[k % Math.max(1, row.steps.length)] || ".";
      const left = ((o.t - clip.t0) / span) * 100;
      const cls = ["ld-onset"];
      if (ch !== (chars().rest || ".")) cls.push("ld-onset-on");
      if (o.offgrid) cls.push("ld-onset-offgrid");
      if (num(o.conf, 3) <= 1) cls.push("ld-onset-low");
      // TICK OPACITY = confidence: a low-confidence onset is ONE detector's
      // word, and it should look like it (§4.2.5)
      const conf = Math.min(1, num(o.conf, 2) / 3);
      h += '<span class="' + cls.join(" ") + '" style="left:'
        + left.toFixed(3) + '%;opacity:' + (0.3 + 0.7 * conf).toFixed(2)
        + '" data-k="' + k + '" data-t="' + o.t + '" title="t ' + o.t
        + "\nconf " + o.conf + " agree " + o.agree + "\nsub " + esc(o.sub)
        + " res " + o.res_ms + " ms" + (o.offgrid
          ? "\nOFFGRID — more than a frame off EVERY authorable subdivision;"
            + " author this one to t_s" : "")
        + "\ndb " + o.db + " step_db " + o.step_db + " lvl " + o.lvl
        + '"><b>' + esc(ch) + "</b><i>" + (k % Math.max(1, row.steps.length))
        + "</i></span>";
    });
    h += "</div>";
    return h;
  }

  function gestureTrack(clip) {
    const span = Math.max(1e-6, clip.t1 - clip.t0);
    let h = '<div class="ld-band ld-gband">'
      + '<div class="ld-band-label">GESTURES</div>'
      + '<div class="ld-band-track" data-drop="gesture">';
    const gs = (clip.gestures || []).slice().sort((a, b) => a.t_s - b.t_s);
    const glefts = gs.map((q) => ((q.t_s - clip.t0) / span) * 100);
    gs.forEach((g, k) => {
      h += '<span class="ld-gest' + (g.impact ? " ld-impact" : "")
        + (g.disabled ? " ld-refused" : "") + '" style="'
        + slotStyle(glefts, k) + '" data-i="' + g.i + '" title="' + esc(g.label)
        + "\n" + esc(g.doc) + '">' + esc(g.kind) + "</span>";
    });
    h += "</div></div>";
    return h;
  }

  function stepTrack(clip) {
    const span = Math.max(1e-6, clip.t1 - clip.t0);
    let h = '<div class="ld-band ld-sband">'
      + '<div class="ld-band-label">HAND STEPS</div>'
      + '<div class="ld-band-track">';
    const sps = (clip.steps || []).slice().sort((a, b) => a.t_s - b.t_s);
    const slefts = sps.map((q) => ((q.t_s - clip.t0) / span) * 100);
    sps.forEach((s, k) => {
      const dark = s.dim === "lit" && !Number(s.value);
      h += '<span class="ld-hstep' + (dark ? " ld-dark" : "")
        + '" style="' + slotStyle(slefts, k) + '" data-i="' + s.i
        /* the dim and the onset lane are separate spans so a narrow slot
           can drop the lane and still say WHICH DIMENSION moves (D7) */
        + '" title="' + esc(s.label) + '"><span>' + esc(s.dim) + "</span>"
        + (s.onsets ? "<span> ·" + esc(s.onsets) + "</span>" : "")
        + "</span>";
    });
    h += "</div></div>";
    return h;
  }

  function findingsHtml() {
    if (!state.findings.length) {
      return '<div class="ld-findings ld-ok">no inline refusals in this '
        + "passage</div>";
    }
    return '<div class="ld-findings">' + state.findings.map((f) =>
      '<div class="ld-finding ld-' + esc(f.severity) + '" data-t="' + f.t_s
      + '"><b>' + esc(f.law) + " " + esc(f.code) + "</b> "
      + f.t_s.toFixed(3) + " s — " + esc(f.message)
      + (f.fix && f.fix.kind ? ' <button class="ld-fix" data-fix="'
        + esc(JSON.stringify(f.fix)) + '">' + esc(f.fix.kind)
        + "</button>" : "")
      + "</div>").join("") + "</div>";
  }

  /* ── interaction ────────────────────────────────────────────────── */
  function wire() {
    el.querySelectorAll(".ld-cell").forEach((cell) => {
      const laneEl = cell.closest(".ld-lane");
      const lane = laneEl.dataset.lane;
      const i = Number(cell.dataset.i);
      cell.addEventListener("mousedown", (e) => {
        e.preventDefault();
        const row = findRow(laneEl);
        if (!row) return;
        if (kindOf(lane) === "token") {
          if (ctx.onPickShape) ctx.onPickShape(row, i, laneEl);
          return;
        }
        if (e.shiftKey) {
          commit(laneEl, setChar(row.steps, i, chars().base || "_"));
          return;
        }
        state.drag = { laneEl, i, y0: e.clientY, x0: e.clientX,
          steps: row.steps, moved: false };
      });
      cell.addEventListener("click", () => {
        if (state.drag && state.drag.moved) return;
        const row = findRow(laneEl);
        if (!row || kindOf(lane) === "token") return;
        const c = chars();
        const cur = row.steps[i];
        commit(laneEl, setChar(row.steps, i,
          cur === (c.rest || ".") ? (c.hit || "x") : (c.rest || ".")));
      });
    });

    window.addEventListener("mousemove", onMove);
    window.addEventListener("mouseup", onUp);

    el.querySelectorAll(".ld-lane-string").forEach((inp) => {
      inp.addEventListener("change", () => {
        const laneEl = inp.closest(".ld-lane");
        const want = Number(inp.dataset.want);
        const body = stepsToString(inp.value);
        if (body.length !== want && want > 0) {
          // the loader's rule, shown before the loader has to say it:
          // a step string states the WHOLE window
          inp.classList.add("ld-bad");
          inp.title = "this lane's window is " + want + " steps; a miscount "
            + "is a rhythm you did not write. Pad with '.' or resize.";
          return;
        }
        inp.classList.remove("ld-bad");
        commit(laneEl, body);
      });
    });

    el.querySelectorAll(".ld-unit").forEach((b) => {
      b.addEventListener("click", () => {
        const laneEl = b.closest(".ld-lane");
        const order = state.profile.units || ["both", "L", "R", "alt"];
        const cur = laneEl.dataset.unit;
        const nxt = order[(order.indexOf(cur) + 1) % order.length];
        if (ctx.onSplit) ctx.onSplit(findRow(laneEl), nxt, laneEl);
      });
    });

    el.querySelectorAll(".ld-onset").forEach((o) => {
      o.addEventListener("click", (e) => {
        const laneEl = o.closest(".ld-lane");
        const row = findRow(laneEl);
        if (!row) return;
        const k = Number(o.dataset.k) % Math.max(1, row.steps.length);
        if (o.classList.contains("ld-onset-offgrid") && e.altKey) {
          if (ctx.onAuthorToTs) {
            ctx.onAuthorToTs(Number(o.dataset.t), laneEl.dataset.lane);
          }
          return;
        }
        const c = chars();
        const cur = row.steps[k];
        commit(laneEl, setChar(row.steps, k,
          cur === (c.rest || ".") ? (c.hit || "x") : (c.rest || ".")));
      });
    });

    el.querySelectorAll(".ld-fix").forEach((b) => {
      b.addEventListener("click", () => {
        if (ctx.onFix) ctx.onFix(JSON.parse(b.dataset.fix));
      });
    });

    el.querySelectorAll(".ld-seg,.ld-gest,.ld-hstep").forEach((s) => {
      s.addEventListener("click", () => {
        if (ctx.onSelectCue) ctx.onSelectCue(Number(s.dataset.i));
      });
    });
  }

  function onMove(e) {
    const d = state.drag;
    if (!d) return;
    const row = findRow(d.laneEl);
    if (!row) return;
    const lane = d.laneEl.dataset.lane;
    const dy = d.y0 - e.clientY, dx = e.clientX - d.x0;
    const cellW = 14;
    if (Math.abs(dx) > cellW && Math.abs(dx) > Math.abs(dy)) {
      // drag RIGHT extends the previous event: `-`, drawn as a bar, and it
      // makes NO new event
      d.moved = true;
      let s = d.steps;
      const n = Math.min(Math.floor(dx / cellW), s.length - d.i - 1);
      for (let k = 1; k <= n; k++) {
        s = setChar(s, d.i + k, chars().sustain || "-");
      }
      commit(d.laneEl, s, true);
      return;
    }
    if (Math.abs(dy) > 6) {
      d.moved = true;
      const steps = Math.round(dy / 6);
      let ch = d.steps[d.i];
      for (let k = 0; k < Math.abs(steps); k++) {
        ch = cycle(lane, ch, steps > 0 ? 1 : -1);
      }
      commit(d.laneEl, setChar(d.steps, d.i, ch), true);
    }
  }

  function onUp() {
    if (state.drag && state.drag.moved) {
      const row = findRow(state.drag.laneEl);
      if (row) commit(state.drag.laneEl, row.steps);
    }
    state.drag = null;
  }

  function findRow(laneEl) {
    if (!laneEl || !state.clip) return null;
    const i = Number(laneEl.dataset.i);
    const lane = laneEl.dataset.lane;
    const pat = (state.clip.lanes || []).find((p) => p.i === i);
    if (!pat) return null;
    return (pat.rows || []).find((r) => r.lane === lane) || null;
  }

  /** Stage one lane edit. The STRING is the value: the grid and the field
   *  are two views of it, and both go through here. */
  function commit(laneEl, steps, live) {
    const row = findRow(laneEl);
    if (!row) return;
    row.steps = steps;
    const inp = laneEl.querySelector(".ld-lane-string");
    if (inp) inp.value = steps;
    laneEl.querySelectorAll(".ld-cell").forEach((c, i) => {
      c.textContent = steps[i] || "";
      c.className = "ld-cell"
        + (i % num(state.clip.beats_per_bar, 4) === 0 ? " ld-cell-beat" : "")
        + (steps[i] && steps[i] !== (chars().rest || ".") ? " ld-cell-on" : "");
    });
    if (!live && ctx.onEdit) {
      const i = Number(laneEl.dataset.i);
      const pat = (state.clip.lanes || []).find((p) => p.i === i) || {};
      const g = typeof pat.grid === "number" ? pat.grid : 0;
      ctx.onEdit({ i, lane: laneEl.dataset.lane, unit: laneEl.dataset.unit,
        steps, steps_bars: g > 0 ? toBars(steps, g) : [steps] });
    }
  }

  return {
    setProfile(p) { state.profile = p || {}; render(); },
    setOnsets(o) { state.onsets = o || {}; render(); },
    setClip(c) { state.clip = c; render(); },
    setFindings(f) { state.findings = f || []; render(); },
    clip: () => state.clip,
    render,
    destroy() {
      window.removeEventListener("mousemove", onMove);
      window.removeEventListener("mouseup", onUp);
      el.innerHTML = "";
    },
  };
}

/* ══════════════════════════════════════════════════════════════════════
   THE SHELL ADAPTER (lanestack-host owns lanes.js AND curves.js)
   ══════════════════════════════════════════════════════════════════════ */
/* ══════════════════════════════════════════════════════════════════════
   BAND ITEMS DO NOT OVERLAP — UX2 D7.

   The STATEMENT, GESTURES and HAND STEPS bands place their items by
   `left: <percent>` with no width, so an item is as wide as its own text.
   Two events a sixteenth apart therefore printed their labels ON TOP of
   one another, and the measured result was the wall the redesign brief
   names: `whi..hn:midss|stairs|strobe_burst`, and a HAND STEPS row that
   was a single unreadable smear.

   An item is given exactly the room between itself and the next item.
   `overflow: hidden` then clips instead of colliding, and `fitBandText`
   takes the words away entirely from a slot too narrow to hold them —
   the tick stays, and the sentence is still in the item's `title`, which
   is where the drawer's own tooltip reads it from.
   ══════════════════════════════════════════════════════════════════════ */
function slotStyle(lefts, k) {
  const left = lefts[k];
  const next = k + 1 < lefts.length ? lefts[k + 1] : 100;
  const w = Math.max(MIN_SLOT_PCT, next - left);
  return "left:" + left.toFixed(3) + "%;width:" + w.toFixed(3) + "%";
}
const MIN_SLOT_PCT = 0.35;
const MIN_LABEL_PX = 34;

/** Post-layout, in pixels.  A slot keeps as many of its parts as fit,
 *  dropping them from the right: `0.5 bars pattern color size` becomes
 *  `0.5 bars` and then a bare tick, rather than a sentence printed over
 *  its neighbour.  Whatever is dropped is still in the item's `title`.
 *
 *  IT IS REVERSIBLE, AND IT REFUSES TO MEASURE A HIDDEN DRAWER.  The
 *  drawer arrives with the selection (UX2 3.1), so the first render
 *  happens while it is still `display: none` and every width is zero — a
 *  one-way pass would strip every label in the panel and never put one
 *  back.  Each call restores first, then measures, and a ResizeObserver
 *  runs it again the moment the drawer is real. */
function fitBandText(root) {
  if (!root || !root.clientWidth) return;
  const items = root.querySelectorAll(".ld-seg, .ld-gest, .ld-hstep");
  for (const n of items) {
    if (n.dataset.text !== undefined && !n.children.length) {
      n.textContent = n.dataset.text;
      delete n.dataset.text;
    }
    for (const kid of n.children) kid.hidden = false;
    const fits = () => n.scrollWidth <= n.clientWidth + 1;
    if (n.clientWidth >= MIN_LABEL_PX && fits()) continue;
    const parts = Array.from(n.children);
    for (let k = parts.length - 1; k >= 0 && !fits(); k--) parts[k].hidden = true;
    if (!fits() || n.clientWidth < MIN_TICK_PX) {
      if (parts.length) {
        for (const kid of parts) kid.hidden = true;
      } else {
        if (n.dataset.text === undefined) n.dataset.text = n.textContent;
        n.textContent = "";
      }
    }
  }
}
const MIN_TICK_PX = 12;
const CURVE_OPEN_H = 224;

/** The annex publishes its per-onset columns struct-of-arrays; the lane
 *  stack wants one object per onset. Reshaping is not computing: every
 *  value here is the annex's own, unrounded. */
export function onsetRows(detail) {
  const out = {};
  Object.keys(detail || {}).forEach((lane) => {
    const c = detail[lane] || {};
    const t = c.t || [];
    const rows = [];
    for (let i = 0; i < t.length; i++) {
      rows.push({
        t: t[i],
        lvl: (c.lvl || [])[i], conf: (c.conf || [])[i],
        agree: (c.agree || [])[i], sub: (c.sub || [])[i],
        res_ms: (c.res_ms || [])[i], off16: (c.off16 || [])[i],
        offgrid: (c.offgrid || [])[i], db: (c.db || [])[i],
        step_db: (c.step_db || [])[i],
      });
    }
    out[lane] = rows;
  });
  return out;
}

export function init(host, ctx) {
  ensureLaserCss();
  const api = laserApiFrom(ctx);
  host.innerHTML = '<div class="ld-host-lanes"></div>'
    + '<div class="ld-curve-bar"></div>'
    + '<div class="ld-host-curves"></div>';

  /* CURVES ARE STILL REACHABLE.  M1 mounted curves.js on `mouseenter` of
     its host, which worked while the lane stack was a 168 px pane with
     room to spare underneath it.  In UX2 the stack is the LASER DETAIL
     drawer, the host is the last child of a scrolling 200 px box, and a
     zero-height element cannot be hovered — so the whole curve editor
     became unreachable rather than merely hidden.  It gets a named
     control instead: one chip that gives the host its height and mounts
     the module, and a ResizeObserver so that ANY route to giving it room
     mounts it too. */
  const curveBar = host.querySelector(".ld-curve-bar");
  const curvesEl = host.querySelector(".ld-host-curves");
  const openCurves = document.createElement("button");
  openCurves.className = "ld-chip";
  openCurves.type = "button";
  openCurves.textContent = "curve editor";
  openCurves.title = "automation curves for size, x, y and angle, with the "
    + "bench's own smooth corridors drawn behind them (6.5)";
  curveBar.appendChild(openCurves);
  /* `/laser/profile`, not the shell's `/api/profile/fixture`: the step
     alphabet, the lane kinds, the symmetries and the unit names live on
     the laser profile and are absent from the fixture one (§2.4.5 serves
     both; they are not the same object). */
  const laserProfile = api.profile().then((pf) => {
    stack.setProfile(pf || {});
    return pf || {};
  }).catch(() => ({}));

  const stack = mountLaneStack(host.querySelector(".ld-host-lanes"), {
    profile: {},
    onsets: onsetRows(ctx && ctx.store && ctx.store.state
      ? ctx.store.state.laneDetail : {}),
    onEdit: (patch) => emitOp(ctx, "lane.set_steps",
      { i: patch.i, lane: patch.lane, steps: patch.steps },
      "steps " + patch.lane + " → " + patch.steps),
    onPickShape: (row, i, laneEl) => {
      if (ctx && ctx.emit) ctx.emit("laser.chopfrom", carrier(stack));
      if (ctx && ctx.emit) ctx.emit("laser.cell", { row, i, laneEl });
    },
    /* the third argument is the lane element, and it is the ONLY carrier of
       the cue index — a `lane.set_field` without `i` names no cue at all */
    onSplit: (row, unit, laneEl) => emitOp(ctx, "lane.set_field",
      { i: Number(laneEl && laneEl.dataset ? laneEl.dataset.i : NaN),
        lane: row && row.lane, key: "unit", value: unit },
      "unit " + (row && row.lane) + " → " + unit),
    onAuthorToTs: (t, lane) => emitOp(ctx, "cue.add",
      { cue: { at: { t_s: t }, track: "lasers", action: "step",
               params: { dim: "size", onsets: lane } } },
      "author to t_s " + t),
    onSelectCue: (i) => ctx && ctx.emit && ctx.emit("select.cue", i),
  });

  const curves = mountCurvesLazy(curvesEl, ctx, api, () => stack.clip());

  openCurves.addEventListener("click", () => {
    const on = !curvesEl.style.height || curvesEl.style.height === "0px";
    curvesEl.style.height = on ? CURVE_OPEN_H + "px" : "0px";
    curvesEl.style.overflow = "auto";
    openCurves.className = "ld-chip" + (on ? " ld-on" : "");
    if (on) {
      curves.start().then(() => curvesEl.scrollIntoView({ block: "nearest" }));
    }
  });

  async function reload() {
    const v = (ctx && ctx.store && ctx.store.state.view) || {};
    const body = (v.t1 > v.t0) ? { t0: v.t0, t1: v.t1 } : { whole: true };
    try {
      const clip = await api.clip(body);
      stack.setClip(clip);
      const got = await api.clipCheck(body);
      stack.setFindings(got.findings || []);
    } catch (e) {
      stack.setFindings([{ code: "load", severity: "warn", law: "",
        t_s: 0, message: String(e.message || e), cues: [], measured: {},
        fix: {} }]);
    }
  }

  if (ctx && ctx.on) {
    ctx.on("project", reload);
    ctx.on("view", reload);
    ctx.on("annex", () => stack.setOnsets(onsetRows(
      ctx.store.state.laneDetail)));
  }
  reload();
  return { stack, curves, reload };
}

function carrier(stack) {
  const c = stack.clip();
  if (!c || !c.statements.length) return "";
  const st = c.statements[c.statements.length - 1];
  return String((st.params || {}).pattern || "");
}

function emitOp(ctx, name, args, label) {
  // ALL MUTATION GOES THROUGH model/edits.py (R14). The lane stack proposes;
  // the shell's document layer applies, undoes and journals.
  //
  // R14's envelope is `{op, args, label}` and `edits.apply_to()` reads
  // `rec["args"]` — a record whose fields sit at the top level arrives with
  // NO arguments at all, so it is built here and never by a call site.
  //
  // `store.applyEdit` is preferred over the bare API call because it is
  // what re-adopts the returned document, re-runs the law rail and records
  // the undo step: an edit that went straight to the route would change the
  // file while the desk kept drawing the old one.
  const rec = { op: name, args: args || {}, label: label || name };
  if (ctx && ctx.store && typeof ctx.store.applyEdit === "function") {
    return ctx.store.applyEdit(rec, rec.label);
  }
  if (ctx && ctx.api && typeof ctx.api.edit === "function") {
    return ctx.api.edit([rec], rec.label);
  }
  if (ctx && ctx.emit) ctx.emit("laser.op", rec);
  return null;
}

/** curves.js is mounted lazily: it only has something to say once a lane
 *  is in CURVE view, and it asks the server for every number it draws. */
function mountCurvesLazy(el, ctx, api, clipFn) {
  let made = null;
  const start = async () => {
    if (made) return made;
    const mod = await import("./curves.js");
    made = mod.mountCurves(el, {
      api, profile: (window.LIGHTDESK && window.LIGHTDESK.laserProfile) || {},
      clip: clipFn,
      state: () => (window.LIGHTDESK && window.LIGHTDESK.laserFrame) || null,
      onCommit: (plan, points) => emitOp(ctx, "cue.add",
        { cue: { at: { t_s: points.length ? points[0][0] : 0 },
                 track: "lasers",
                 action: plan.form === "gesture" ? "gesture" : "step",
                 params: plan.form === "gesture" ? { kind: plan.gesture }
                   : { dim: plan.lane,
                       value: points[points.length - 1][1] } } },
        plan.lane + " curve → " + plan.form),
    });
    return made;
  };
  el.addEventListener("mouseenter", start, { once: true });
  if (typeof ResizeObserver === "function") {
    const ro = new ResizeObserver(() => {
      if (el.clientHeight > 0) { ro.disconnect(); start(); }
    });
    ro.observe(el);
  }
  return { start, get: () => made };
}
