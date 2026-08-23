/* ══════════════════════════════════════════════════════════════════════
   curves.js — AUTOMATION CURVES, WITH THE MEASURED CORRIDORS DRAWN.
   docs/design/LIGHTDESK.md §6.5 · RD-laser-designer.md §5.6.

   For `size`, `x`, `y` and `angle`, a lane toggles between STEP and CURVE
   view. A curve is BREAKPOINTS, and three things make this view worth
   building:

   1. THE CORRIDORS ARE DRAWN, NOT VALIDATED AFTER THE FACT. Each lane
      paints its measured smooth band as a shaded region behind the curve,
      so an illegal slope is something you can SEE you are drawing:
        y      0.5 usable … 1.0–2.0 smooth bytes/frame over the band
        angle  0.5 usable … 1.0–4.0 smooth half-turns/bar at 90
        x      ≤ the whiptest's span/beat
        spin   from the ladder's floor
        size   NO rate limit — the one truly continuous channel, and the
               workhorse
      Every one of those numbers arrives in the fixture profile, out of the
      bench tags. This file contains none of them (R9).

   2. THE EVENT COST IS PRINTED. A sweep is ONE event (RL-BRIEF §5.1) and
      its interpolation frames still move bytes. That is what makes the
      dynamic-range direction authorable at all: a single 20-second size
      envelope satisfies a `speech` section capped at half a laser event
      per bar while moving a byte every ten frames. The curve prints
      `1 event · N byte changes`, and the N is MEASURED on the server by
      stepping the real fixture object — never modelled here.

   3. THE EXTENT CAP IS DRAWN UNDER THE CURVE. On a `size` curve for a tall
      statement the cap line is drawn across the lane and the region above
      it is hatched. On an `angle` curve THE CAP LINE MOVES WITH THE CURVE
      — precisely the L14 pump, animated at authoring time instead of
      measured at gate time.

   The editor also NAMES which authored form the curve becomes before it
   commits: a `lasers.step` with `dur_ms` + `env`, a ramp / ladder /
   ramp_return macro, or a position lane's `0`–`f` string. `/laser/curve/
   plan` decides that, because the decision is the grammar's.
   ══════════════════════════════════════════════════════════════════════ */

const num = (v, d) => (typeof v === "number" && isFinite(v) ? v : d);
const clamp01 = (v) => Math.min(1, Math.max(0, num(v, 0)));
const esc = (s) => String(s === undefined || s === null ? "" : s)
  .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
  .replace(/"/g, "&quot;");

const INK = {
  curve: "#5ce0ff", corridor: "rgba(45,255,127,0.13)",
  usable: "rgba(255,184,77,0.10)", cap: "#ffb84d", grid: "rgba(45,255,127,0.14)",
  over: "rgba(255,51,68,0.18)", text: "#b8ffd0",
};

/**
 * @param {HTMLElement} el
 * @param {object} ctx
 *   api      makeLaserApi(...)
 *   profile  the fixture profile (the corridors live in it)
 *   clip()   the clip payload (t0, t1, bpm, beats_per_bar)
 *   state()  the statement in force, for the cap line and the cost probe
 *   onCommit(plan, points) => void
 */
export function mountCurves(el, ctx) {
  const state = {
    lane: "size", points: [[0, 0.45], [4, 0.88]], cost: null, plan: null,
    capPoints: null, drag: -1, dev: 1,
  };
  const api = ctx.api;

  el.classList.add("ld-curves");
  el.innerHTML = ""
    + '<div class="ld-curve-head">'
    + '  <select class="ld-curve-lane">'
    + '    <option value="size">size · CH8</option>'
    + '    <option value="y">y · CH14</option>'
    + '    <option value="x">x · CH13</option>'
    + '    <option value="angle">angle · CH10</option>'
    + "  </select>"
    + '  <span class="ld-curve-corridor"></span>'
    + '  <span class="ld-curve-cost"></span>'
    + "</div>"
    + '<canvas class="ld-curve-canvas"></canvas>'
    + '<div class="ld-curve-plan"></div>';

  const laneEl = el.querySelector(".ld-curve-lane");
  const corrEl = el.querySelector(".ld-curve-corridor");
  const costEl = el.querySelector(".ld-curve-cost");
  const planEl = el.querySelector(".ld-curve-plan");
  const canvas = el.querySelector(".ld-curve-canvas");
  const g = canvas.getContext("2d");

  laneEl.addEventListener("change", () => {
    state.lane = laneEl.value;
    refreshPlan();
    draw();
  });

  canvas.addEventListener("mousedown", (e) => {
    const p = pick(e);
    state.drag = p.hit;
    if (p.hit < 0) {
      state.points.push([p.beat, p.value]);
      state.points.sort((a, b) => a[0] - b[0]);
      state.drag = state.points.findIndex((q) => q[0] === p.beat);
    }
    draw();
  });
  canvas.addEventListener("mousemove", (e) => {
    if (state.drag < 0) return;
    const p = pick(e);
    state.points[state.drag] = [p.beat, p.value];
    state.points.sort((a, b) => a[0] - b[0]);
    draw();
  });
  window.addEventListener("mouseup", () => {
    if (state.drag >= 0) { state.drag = -1; refreshPlan(); }
  });
  canvas.addEventListener("dblclick", (e) => {
    const p = pick(e);
    if (p.hit >= 0 && state.points.length > 2) {
      state.points.splice(p.hit, 1);
      refreshPlan();
      draw();
    }
  });

  function beatsSpan() {
    const c = ctx.clip ? ctx.clip() : null;
    if (!c) return 4;
    const bar = num(c.bar_s, 0);
    const beat = num(c.beat_s, 0);
    if (!beat) return 4;
    return Math.max(1, (c.t1 - c.t0) / beat);
  }

  function pick(e) {
    const r = canvas.getBoundingClientRect();
    const x = (e.clientX - r.left) / r.width;
    const y = 1 - (e.clientY - r.top) / r.height;
    const beat = x * beatsSpan();
    let hit = -1, best = 1e9;
    state.points.forEach((p, i) => {
      const d = Math.abs(p[0] / beatsSpan() - x) + Math.abs(p[1] - y);
      if (d < best && d < 0.06) { best = d; hit = i; }
    });
    return { beat, value: clamp01(y), hit };
  }

  /* ── the corridor, the cap and the curve ────────────────────────── */
  function draw() {
    const r = canvas.getBoundingClientRect();
    const dpr = window.devicePixelRatio || 1;
    /* HEIGHT COUNTS TOO.  The backing store was resized only when the
       WIDTH changed, so a canvas that grew from zero height to its real
       height inside a panel that had just been opened kept a zero-row
       backing store and drew nothing at all — which is what an editor
       that lives in the LASER DETAIL drawer does every single time it is
       opened. */
    if (canvas.width !== Math.round(r.width * dpr)
        || canvas.height !== Math.round(r.height * dpr)) {
      canvas.width = Math.round(r.width * dpr);
      canvas.height = Math.round(r.height * dpr);
      g.setTransform(dpr, 0, 0, dpr, 0, 0);
    }
    if (!r.width || !r.height) return;
    const W = r.width, H = r.height;
    g.clearRect(0, 0, W, H);
    g.fillStyle = "#000";
    g.fillRect(0, 0, W, H);

    /* beat grid */
    const beats = beatsSpan();
    g.strokeStyle = INK.grid;
    g.lineWidth = 1;
    for (let b = 0; b <= beats; b++) {
      const x = (b / beats) * W;
      g.globalAlpha = (b % num((ctx.clip && ctx.clip() || {}).beats_per_bar,
        4)) === 0 ? 1 : 0.4;
      g.beginPath();
      g.moveTo(x + 0.5, 0);
      g.lineTo(x + 0.5, H);
      g.stroke();
    }
    g.globalAlpha = 1;

    /* THE SMOOTH CORRIDOR, drawn as a band behind the curve. For the rate
       lanes the corridor is a SLOPE, so it is drawn as the fan of legal
       slopes from the first breakpoint. */
    drawCorridor(g, W, H, beats);

    /* THE CAP LINE. For `size` it is a horizontal line at the cap for the
       statement's y; for `angle` it MOVES WITH THE CURVE, which is the
       L14 pump made visible. Both come from the server. */
    if (state.capPoints && state.capPoints.length) {
      g.strokeStyle = INK.cap;
      g.setLineDash([4, 3]);
      g.beginPath();
      state.capPoints.forEach((p, i) => {
        const x = (p[0] / beats) * W, y = H * (1 - clamp01(p[1]));
        if (i === 0) g.moveTo(x, y); else g.lineTo(x, y);
      });
      g.stroke();
      g.setLineDash([]);
      g.fillStyle = INK.over;
      g.beginPath();
      g.moveTo(0, 0);
      state.capPoints.forEach((p) => {
        g.lineTo((p[0] / beats) * W, H * (1 - clamp01(p[1])));
      });
      g.lineTo(W, 0);
      g.closePath();
      g.fill();
    }

    /* the curve itself */
    g.strokeStyle = INK.curve;
    g.lineWidth = 1.6;
    g.beginPath();
    state.points.forEach((p, i) => {
      const x = (p[0] / beats) * W, y = H * (1 - clamp01(p[1]));
      if (i === 0) g.moveTo(x, y); else g.lineTo(x, y);
    });
    g.stroke();
    state.points.forEach((p, i) => {
      const x = (p[0] / beats) * W, y = H * (1 - clamp01(p[1]));
      g.fillStyle = i === state.drag ? "#b8ffd0" : INK.curve;
      g.beginPath();
      g.arc(x, y, 3, 0, Math.PI * 2);
      g.fill();
    });
  }

  function drawCorridor(g2, W, H, beats) {
    // THE SLOPES ARE SERVED, in value-per-beat, by `/laser/curve/plan`.
    // The bench measured `y` in bytes per frame over the band and `angle`
    // in half-turns per bar at its own tempo; converting either needs the
    // frame time, the band width and the bench's BPM — three numbers the
    // front end may not hold (R9), so it does not hold them.
    const sl = (state.plan && state.plan.slopes) || null;
    if (!sl) return;
    const lo = sl.smooth_lo, hi = sl.smooth_hi;
    const cap = sl.max_span_per_beat;
    const p0 = state.points[0] || [0, 0];
    const x0 = (p0[0] / beats) * W, y0 = H * (1 - clamp01(p0[1]));
    const fan = (slope, fill) => {
      if (slope === undefined || slope === null) return;
      const dv = slope * (beats - p0[0]);
      const yEnd = H * (1 - clamp01(p0[1] + dv));
      g2.fillStyle = fill;
      g2.beginPath();
      g2.moveTo(x0, y0);
      g2.lineTo(W, yEnd);
      g2.lineTo(W, y0);
      g2.closePath();
      g2.fill();
    };
    if (cap !== undefined && cap !== null) {
      fan(cap, INK.corridor);
    } else {
      fan(hi, INK.usable);
      fan(lo, INK.corridor);
    }
  }

  /* ── the plan, the corridor verdict and the measured cost ───────── */
  async function refreshPlan() {
    const c = ctx.clip ? ctx.clip() : null;
    if (!c) return;
    const beats = state.points.length
      ? state.points[state.points.length - 1][0] - state.points[0][0] : 1;
    let plan = null, cost = null;
    try {
      plan = await api.curvePlan({
        lane: state.lane, points: state.points, beats, bpm: c.bpm,
        monotone: monotone(),
      });
    } catch (e) { plan = { why: e.message }; }
    try {
      cost = await api.curveCost({
        lane: state.lane, points: state.points, unit: "L", bpm: c.bpm,
        t: c.t0, state: ctx.state ? ctx.state() : undefined,
      });
    } catch (e) { cost = null; }
    state.plan = plan;
    state.cost = cost;
    const rate = plan && plan.rate;
    corrEl.textContent = rate && rate.rate !== null && rate.rate !== undefined
      ? (rate.rate.toFixed(3) + " " + rate.units + " — " + rate.verdict)
      : (rate ? rate.why || "" : "");
    corrEl.className = "ld-curve-corridor ld-"
      + (rate && rate.verdict === "smooth" ? "ok"
        : (rate && rate.verdict === "over" ? "bad" : "warn"));
    costEl.textContent = cost
      ? (cost.events + " event · " + cost.byte_changes + " byte changes over "
        + cost.frames + " frames"
        + (cost.over_cap_frames ? " · " + cost.over_cap_frames
          + " frames the extent cap flattened" : ""))
      : "";
    planEl.innerHTML = plan
      ? ("<b>" + esc(plan.form) + (plan.gesture ? " · " + esc(plan.gesture)
        : "") + "</b> — " + esc(plan.why)
        + ' <button class="ld-commit">author it</button>')
      : "";
    const b = planEl.querySelector(".ld-commit");
    if (b && ctx.onCommit) {
      b.addEventListener("click", () => ctx.onCommit(plan, state.points));
    }
    await refreshCap();
    draw();
  }

  function monotone() {
    let up = 0, down = 0;
    for (let i = 1; i < state.points.length; i++) {
      const d = state.points[i][1] - state.points[i - 1][1];
      if (d > 0) up++; else if (d < 0) down++;
    }
    return up === 0 || down === 0;
  }

  /** The cap under the curve, SERVED. For `size` the statement's y decides
   *  it and the line is flat; for `angle` the line MOVES WITH THE CURVE,
   *  because the cap is charged at the deviation the move reaches. The
   *  deviation is the engine's own `_dev_of`, so this asks rather than
   *  computes (§6.9 rule 4). */
  async function refreshCap() {
    const st = ctx.state ? ctx.state() : null;
    if (!st || (state.lane !== "size" && state.lane !== "angle")) {
      state.capPoints = null;
      return;
    }
    try {
      const r = await api.curveCap({
        lane: state.lane, points: state.points, y: num(st.y, 0),
        pattern: st.pattern || "", angle: num(st.angle, 0), dev: 1,
      });
      state.capPoints = r.points || null;
    } catch (e) {
      state.capPoints = null;
    }
  }

  /* Draw the moment there is anything to draw on: the grid, the corridor
     and the two default breakpoints are the invitation to edit, and M1
     drew none of them because nothing called draw() at mount. */
  draw();
  refreshPlan();
  if (typeof ResizeObserver === "function") {
    new ResizeObserver(() => draw()).observe(canvas);
  }

  return {
    setLane(l) { state.lane = l; laneEl.value = l; refreshPlan(); },
    setPoints(p) { state.points = p.slice(); refreshPlan(); },
    points: () => state.points.slice(),
    plan: () => state.plan,
    cost: () => state.cost,
    refresh: refreshPlan,
    draw,
  };
}
