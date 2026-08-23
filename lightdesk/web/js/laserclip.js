/* ══════════════════════════════════════════════════════════════════════
   laserclip.js — THE LASER CLIP EDITOR.
   docs/design/LIGHTDESK.md §0.1, §6 · RD-laser-designer.md §5.

   A CLIP IS A SELECTION GROUP, NOT A STORAGE UNIT (§0.1). The show file is
   the document; this panel is a view of one laser PASSAGE of it — the
   statement band, the lane stack, the curve set and the gesture track —
   and every edit it makes leaves through `ctx.onOperation()` as a typed
   R14 operation for `model/edits.py` to apply. This file never mutates a
   document and never writes one.

   What it composes:
     lanes.js      the lane stack + the step sequencer (grid ↔ string)
     curves.js     automation with the measured corridors drawn
     beamspace.js  the live preview: both units, the Y band, the shrink
     palette.js    the shape browser (chop filter) and the gesture palette

   THE THREE THINGS THIS PANEL EXISTS TO MAKE TRUE

   1. WHAT YOU SEE IS THE ENGINE. Every glyph, cap, byte, family, floor and
      refusal on screen arrived from Python. When an edit is staged, the
      server is asked again and its answer — including its sentences — is
      what appears (R3, R15).

   2. THE REFUSAL IS AT THE GESTURE. The eleven inline refusals of §4.5.6
      arrive as findings from `/laser/clip/check` and are rendered where
      the edit happened, each naming its own number and offering its
      documented fallback as a one-click fix.

   3. EMIT IS THE IDENTITY. `/laser/clip/emit` returns the cues this
      passage would write. On an untouched clip those are the document's
      own dicts, so a clip opened from a shipped show re-emits
      byte-identically — which is what makes "edit a real show" safe.
   ══════════════════════════════════════════════════════════════════════ */

import { mountLaneStack } from "./lanes.js";
import { mountCurves } from "./curves.js";
import { mountBeamSpace } from "./beamspace.js";
import { mountShapeBrowser, mountGesturePalette } from "./palette.js";

const esc = (s) => String(s === undefined || s === null ? "" : s)
  .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
  .replace(/"/g, "&quot;");
const num = (v, d) => (typeof v === "number" && isFinite(v) ? v : d);

/**
 * @param {HTMLElement} el
 * @param {object} ctx
 *   api          makeLaserApi(...)
 *   song         the show key (used when no project is open)
 *   onsets       {lane: [onset rows]} from the annex
 *   songTime()   () => the transport's SOUND time, for the live preview
 *   onOperation(op)  a typed R14 operation the model layer applies
 *   onStatus(msg)    optional status-bar line
 */
export function mountLaserClip(el, ctx) {
  const api = ctx.api;
  const state = {
    profile: null, clip: null, findings: [], pack: null,
    shapes: [], shapeByName: {}, emit: null, chopCell: null,
  };

  el.classList.add("ld-clip");
  el.innerHTML = ""
    + '<div class="ld-clip-head">'
    + '  <span class="ld-clip-name">no passage</span>'
    + '  <span class="ld-clip-where"></span>'
    + '  <button class="ld-btn ld-check">check</button>'
    + '  <button class="ld-btn ld-showemit">emit ▾</button>'
    + '  <span class="ld-clip-verdict"></span>'
    + "</div>"
    + '<div class="ld-clip-body">'
    + '  <div class="ld-clip-left">'
    + '    <div class="ld-clip-lanes"></div>'
    + '    <div class="ld-clip-curves"></div>'
    + "  </div>"
    + '  <div class="ld-clip-right">'
    + '    <div class="ld-clip-beam"></div>'
    + '    <div class="ld-clip-palette"></div>'
    + "  </div>"
    + "</div>"
    + '<div class="ld-clip-browser" hidden></div>'
    + '<pre class="ld-clip-emit" hidden></pre>';

  const nameEl = el.querySelector(".ld-clip-name");
  const whereEl = el.querySelector(".ld-clip-where");
  const verdictEl = el.querySelector(".ld-clip-verdict");
  const emitEl = el.querySelector(".ld-clip-emit");
  const browserEl = el.querySelector(".ld-clip-browser");

  const lanes = mountLaneStack(el.querySelector(".ld-clip-lanes"), {
    profile: null,
    onsets: ctx.onsets || {},
    onEdit: onLaneEdit,
    onPickShape: onPickShape,
    onSplit: onSplit,
    onAuthorToTs: onAuthorToTs,
    onFix: onFix,
    onSelectCue: (i) => ctx.onSelectCue && ctx.onSelectCue(i),
  });

  const beam = mountBeamSpace(el.querySelector(".ld-clip-beam"), {});

  const curves = mountCurves(el.querySelector(".ld-clip-curves"), {
    api,
    profile: null,
    clip: () => state.clip,
    state: () => baseFrame(),
    onCommit: onCurveCommit,
  });

  const gestures = mountGesturePalette(el.querySelector(".ld-clip-palette"), {
    api,
    profile: null,
    shapes: {},
    at: () => (state.clip ? state.clip.t0 : 0),
    baseFrame,
    onDrop: onGestureDrop,
  });

  const browser = mountShapeBrowser(browserEl, {
    api,
    onPick: onShapePicked,
    usedInShow: new Set(),
    usedEarlier: new Set(),
  });

  el.querySelector(".ld-check").addEventListener("click", () => check());
  el.querySelector(".ld-showemit").addEventListener("click", async () => {
    if (!emitEl.hidden) { emitEl.hidden = true; return; }
    const got = await api.clipEmit(clipBody());
    state.emit = got;
    emitEl.hidden = false;
    emitEl.textContent = JSON.stringify(got.cues, null, 1);
  });

  /* ── the passage ────────────────────────────────────────────────── */
  function clipBody(extra) {
    const b = Object.assign({ song: ctx.song }, extra || {});
    if (state.where) Object.assign(b, state.where);
    return b;
  }

  /** The unit frame the palette animates against and the curve view sizes
   *  its cap from: the statement in force at the clip's own start. */
  function baseFrame() {
    if (!state.pack) return null;
    const i = state.pack.index ? state.pack.index(state.clip.t0) : 0;
    return state.pack.at ? state.pack.at("L", i) : null;
  }

  async function load(where) {
    state.where = where || state.where || {};
    if (!state.profile) {
      state.profile = await api.profile();
      lanes.setProfile(state.profile);
      beam.setProfile(state.profile);
      curves.profile = state.profile;
      gestures.profile = state.profile;
    }
    if (!state.shapes.length) {
      const p = await browser.load();
      state.shapes = p.shapes || [];
      state.shapes.forEach((r) => { state.shapeByName[r.name] = r; });
      beam.setShapes(state.shapes);
      await gestures.load();
    }
    state.clip = await api.clip(clipBody());
    lanes.setClip(state.clip);
    nameEl.textContent = state.clip.name || state.clip.section || "passage";
    whereEl.textContent = "bars " + state.clip.bar0 + "–" + state.clip.bar1
      + " · " + state.clip.section + " (" + state.clip.kind + ", rank "
      + state.clip.rank + ") · " + state.clip.cost.events + " events, "
      + state.clip.cost.per_bar + "/bar";
    await refreshFrames();
    await check();
    markUsed();
    return state.clip;
  }

  async function refreshFrames() {
    const pack = await api.frames(clipBody());
    state.pack = null;
    beam.setPack(pack);
    // keep a local FramePack-shaped accessor for baseFrame()/the palette
    state.pack = {
      index: (t) => Math.min(pack.n - 1, Math.max(0,
        Math.round((t - pack.t0) / pack.frame_s))),
      at: (u, i) => {
        const c = pack.units[u];
        const k = Math.min(pack.n - 1, Math.max(0, i));
        return {
          lit: Boolean(c.lit[k]), pattern: pack.names[c.pattern[k]],
          color: pack.names[c.color[k]], size: c.size[k],
          sizeRendered: c.size_rendered[k], y: c.y[k],
          yRendered: c.y_rendered[k], x: c.x[k], angle: c.angle[k],
          spin: c.spin[k], yflip: c.yflip[k], cap: c.cap[k],
          tall: Boolean(c.tall[k]), overCap: Boolean(c.over_cap[k]),
          bytes: c.bytes[k],
        };
      },
    };
    if (ctx.songTime) beam.follow(ctx.songTime);
    else beam.seek(state.clip.t0);
  }

  /** The browser's L7c / L15 facet: escalation is bought with VOCABULARY,
   *  so the family a new drop reaches for should be one no earlier drop
   *  wore. Both sets come from the document, never from a guess. */
  function markUsed() {
    const used = new Set(), earlier = new Set();
    (state.clip.statements || []).forEach((s) => {
      if (s.params.pattern) used.add(String(s.params.pattern));
    });
    (state.clip.lanes || []).forEach((p) => {
      (p.rows || []).forEach((r) => {
        if (r.lane !== "pattern") return;
        Object.keys(r.tokens || {}).forEach((k) => used.add(String(r.tokens[k])));
      });
    });
    if (ctx.usedEarlier) ctx.usedEarlier.forEach((n) => earlier.add(n));
    browser.setUsed(used, earlier);
  }

  /* ── checking: the engine's own sentences, at the point of the edit ── */
  async function check() {
    const got = await api.clipCheck(clipBody());
    state.findings = got.findings || [];
    lanes.setFindings(state.findings);
    verdictEl.className = "ld-clip-verdict ld-"
      + (got.refusals ? "bad" : (got.warnings ? "warn" : "ok"));
    verdictEl.textContent = got.refusals
      ? (got.refusals + " refusal" + (got.refusals === 1 ? "" : "s")
        + (got.warnings ? " · " + got.warnings + " warnings" : ""))
      : (got.warnings ? got.warnings + " warning"
        + (got.warnings === 1 ? "" : "s")
        : "no inline refusals · " + got.cost.events + " events");
    const r = await api.refusals();
    beam.setRefusals(r);
    if (ctx.onStatus) ctx.onStatus(verdictEl.textContent);
    return got;
  }

  /* ── the edits, all of them proposals ───────────────────────────── */
  function propose(op) {
    if (ctx.onOperation) ctx.onOperation(op);
    else if (ctx.onStatus) {
      ctx.onStatus("proposed: " + op.op + " — no document layer wired");
    }
    return op;
  }

  /** A lane edit is `lane.set_steps` (R14). The GRID and the STRING are one
   *  value, so both paths arrive here with the same string. */
  function onLaneEdit(patch) {
    propose({
      op: "lane.set_steps", track: "lasers", i: patch.i, lane: patch.lane,
      unit: patch.unit, steps: patch.steps,
      label: "steps " + patch.lane + " → " + patch.steps,
    });
    check();
  }

  /** Opening the browser FROM a pattern cell puts it in CHOP FILTER mode:
   *  it answers "chops legal from <carrier> — N targets", greys the
   *  cross-family ones with the one line that says what to do instead, and
   *  one toggle shows them anyway — which switches the drop target from a
   *  chop to a statement change behind a void. */
  async function onPickShape(row, cellIndex, laneEl) {
    state.chopCell = { row, cellIndex, laneEl };
    browserEl.hidden = false;
    const carrier = carrierAt(state.clip.t0);
    await browser.setChopFrom(carrier);
  }

  function carrierAt(t) {
    const f = state.pack && state.pack.at("L", state.pack.index(t));
    return f ? f.pattern : "";
  }

  async function onShapePicked(shapeRow, mode, verdict) {
    browserEl.hidden = true;
    const cell = state.chopCell;
    if (!cell) {                                   // a statement change
      propose({ op: "cue.set_param", track: "lasers", action: "state",
        param: "pattern", value: shapeRow.name,
        label: "statement → " + shapeRow.name });
      await check();
      return;
    }
    if (mode === "void") {
      // cross-family: the change has to hide in the dark. Offer the void
      // rather than the chop — the fallback the law names.
      propose({ op: "cue.add", track: "lasers", action: "step",
        params: { dim: "lit", value: 0 },
        note: "cross-family change: author the void, then re-state the "
          + "pattern inside it",
        label: "void before " + shapeRow.name });
      await check();
      return;
    }
    const tok = nextToken(cell.row);
    propose({ op: "lane.set_field", track: "lasers", i: Number(
      cell.laneEl.dataset.i), lane: "pattern", field: "tokens",
      value: Object.assign({}, cell.row.tokens, { [tok]: shapeRow.name }),
      label: "chop token " + tok + " → " + shapeRow.name });
    onLaneEdit({ i: Number(cell.laneEl.dataset.i), lane: "pattern",
      unit: cell.laneEl.dataset.unit,
      steps: setAt(cell.row.steps, cell.cellIndex, tok) });
    // a TALL target over a flat carrier still gets charged its height, so
    // the companion size stab is proposed as a ghost, never forced
    if (shapeRow.extent_class === "tall") {
      const f = state.pack.at("L", state.pack.index(state.clip.t0));
      const stab = await api.companion(f ? f.y : 0, cellFrames());
      propose({ op: "cue.add", track: "lasers", action: "step", ghost: true,
        params: { dim: "size", value: stab.value, env: stab.env },
        label: "companion size stab → " + stab.value + " (" + stab.why + ")" });
    }
    await check();
  }

  function cellFrames() {
    const p = state.profile || {};
    return Math.max(num(p.min_event_frames, 2),
      Math.round(num(p.chop_min_s, 0) / num(p.frame_s, 1)));
  }

  function nextToken(row) {
    const used = Object.keys(row.tokens || {});
    const pool = "abcdefghijklmnopqrstuvwxyz";
    for (const c of pool) if (used.indexOf(c) < 0) return c;
    return "z";
  }

  function setAt(s, i, ch) {
    return i >= 0 && i < s.length ? s.slice(0, i) + ch + s.slice(i + 1) : s;
  }

  /** Per-unit L/R. The trap is enforced AT THE SPLIT and the sentence that
   *  comes back is the server's. */
  async function onSplit(row, unit, laneEl) {
    propose({ op: "lane.set_field", track: "lasers",
      i: Number(laneEl.dataset.i), lane: row.lane, field: "unit",
      value: unit, label: "unit " + row.lane + " → " + unit });
    const got = await check();
    const bad = (got.findings || []).find(
      (f) => f.code === "per_unit_under_symmetry" && f.severity === "refuse");
    if (bad && ctx.onStatus) ctx.onStatus(bad.message);
  }

  /** The one action an OFFGRID onset offers: author it to `t_s`, with its
   *  own lane declared, so L7b prices it against that lane's histogram
   *  instead of the bar-grid residual. */
  function onAuthorToTs(t, lane) {
    propose({ op: "cue.add", track: "lasers", action: "step",
      at: { t_s: t }, params: { dim: "size", value: null, onsets: lane },
      label: "author to t_s " + t.toFixed(3) + " (" + lane + ")" });
  }

  function onGestureDrop(kind, params, cost) {
    if (cost && cost.needs_void) {
      propose({ op: "cue.add", track: "lasers", action: "step",
        params: { dim: "lit", value: 0 },
        label: "the void in front of " + kind
          + " — its lit 0 must end AT the impact" });
    }
    propose({ op: "cue.add", track: "lasers", action: "gesture",
      params: Object.assign({}, params, { kind }),
      label: kind + " · " + cost.n_events + " event(s)" });
    check();
  }

  function onCurveCommit(plan, points) {
    propose({ op: "cue.add", track: "lasers",
      action: plan.form === "gesture" ? "gesture" : "step",
      params: plan.form === "gesture"
        ? { kind: plan.gesture }
        : { dim: plan.lane, value: points[points.length - 1][1] },
      curve: points, plan,
      label: plan.lane + " curve → " + plan.form
        + (plan.gesture ? " " + plan.gesture : "") });
    check();
  }

  function onFix(fix) {
    if (fix.kind === "author_void") {
      propose({ op: "cue.add", track: "lasers", action: "step",
        params: { dim: "lit", value: 0 }, at: fix.suggest_t0 !== undefined
          ? { t_s: fix.suggest_t0 } : undefined,
        label: "author the void (its lit 0 ends AT the impact)" });
    } else if (fix.kind === "set_size") {
      propose({ op: "cue.set_param", track: "lasers", action: "state",
        param: "size", value: fix.value,
        label: "size → " + fix.value + " (what the fixture renders anyway)" });
    } else if (fix.kind === "companion_stab") {
      propose({ op: "cue.add", track: "lasers", action: "step",
        params: { dim: "size", value: fix.stab.value, env: fix.stab.env },
        label: "companion size stab" });
    } else if (ctx.onStatus) {
      ctx.onStatus("fix: " + fix.kind);
    }
    check();
  }

  return {
    load,
    check,
    clip: () => state.clip,
    findings: () => state.findings,
    beam, lanes, curves, gestures, browser,
    async emit() {
      const got = await api.clipEmit(clipBody());
      state.emit = got;
      return got;
    },
    destroy() { beam.destroy(); lanes.destroy(); gestures.stop(); },
  };
}
