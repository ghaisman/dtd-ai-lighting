/* ══════════════════════════════════════════════════════════════════════
   palette.js — THE SHAPE BROWSER and THE GESTURE PALETTE.
   docs/design/LIGHTDESK.md §5.2, §6.2, §6.6 · RD-laser-designer.md §4, §7.

   ── THE SHAPE BROWSER ────────────────────────────────────────────────
   All 85 bench-catalogued CH5 selects, in WHEEL ORDER, faceted and
   searchable, each with a stylised vector preview (shapes.js) that is
   permanently marked APPROX because only EIGHT of the eighty-five
   descriptions were written by somebody looking at light on a wall.

   THREE CHIPS PER TILE, THREE KINDS OF TRUTH, and they look different
   because their epistemic status is different:

     IDENTITY  solid, monospace — `geo 96`. The CH4 group and CH5 byte that
               go on the wire. A FACT. Never uncertain.
     LOOK      outlined — `desc: inferred` / `desc: user 08-21` / `photo`.
               A CLAIM about the light.
     SAFETY    filled, warning-coloured for `tall` — `tall · cap 0.35 @
               y 0.70`. A MEASUREMENT, from the bench table and
               `worst_dev_size_cap()`. BINDING EVEN WHEN THE LOOK CHIP IS
               WRONG.

   TWO TAXONOMIES, NEVER CONFLATED (§6.1). The SAFETY class (`extent_class`
   — tall 62 · line 11 · fanlike 11 · dot 1) decides the size cap. The CHOP
   FAMILY (`extent_family()`, which folds tall → fanlike — fanlike 73 ·
   line 11 · dot 1) decides whether a CH4/CH5 change may happen in the
   light. `fan → star` is a legal lit chop; `fan → 8_dots` is not. A
   browser that greyed every `tall` shape would hide 62 of 85 — the whole
   expressive half of the wheel.

   REFUSED SHAPES ARE GREYED, NEVER HIDDEN. The catalogue is the truth
   about the fixture, including what it will not do.

   ── THE GESTURE PALETTE ──────────────────────────────────────────────
   The macros of `docs/shows/_gestures.json`, GENERATED FROM THAT FILE so a
   twentieth appears with no app change. A tile shows the macro's own first
   sentence, its `reads` parameters with their defaults as editable fields
   (a parameter the macro does not read is a LOAD ERROR, so the type gate
   is physical), an IMPACT badge, its cost, and a mini animation that is
   the ENGINE'S OWN `expand_gesture()` played in beam space — never an
   artist's impression.

   Nothing in this file computes a cap, a family, a floor or a byte (R9).
   ══════════════════════════════════════════════════════════════════════ */

import { laserApiFrom, ensureLaserCss } from "./laserapi.js";
import { drawTile } from "./shapes.js";
import { MiniBeam } from "./beamspace.js";

const num = (v, d) => (typeof v === "number" && isFinite(v) ? v : d);
const esc = (s) => String(s === undefined || s === null ? "" : s)
  .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
  .replace(/"/g, "&quot;");

const FACETS = [
  { key: "family", label: "family" },
  { key: "group", label: "group" },
  { key: "extent_class", label: "safety class" },
  { key: "chop_family", label: "chop family" },
];

/* ══════════════════════════════════════════════════════════════════════
   1. THE SHAPE BROWSER
   ══════════════════════════════════════════════════════════════════════ */
/**
 * @param {HTMLElement} el
 * @param {object} ctx
 *   api      makeLaserApi(...)      — the ONLY source of numbers
 *   profile  the fixture profile
 *   onPick   (row, mode) => void    mode: "chop" | "statement" | "void"
 *   usedInShow  Set of names used anywhere in the open show
 *   usedEarlier Set of names spent by an EARLIER drop (the L7c/L15 facet)
 */
export function mountShapeBrowser(el, ctx) {
  const state = {
    rows: [], counts: {}, q: "", facets: {}, sort: "wheel",
    chopFrom: "", chopY: num(ctx && ctx.y, 0.7), showCross: false,
    hover: null, caps: {},
  };
  const api = ctx.api;

  el.classList.add("ld-shapes");
  el.innerHTML = ""
    + '<div class="ld-shapes-head">'
    + '  <input class="ld-shapes-q" type="search" placeholder="search name '
    + 'and desc — \'dash\' finds the fans, the line, the circles and the '
    + 'ellipse">'
    + '  <select class="ld-shapes-sort">'
    + '    <option value="wheel">wheel order (group, sel byte)</option>'
    + '    <option value="name">name</option>'
    + '    <option value="family">visual family</option>'
    + '    <option value="unused">unused in earlier drops</option>'
    + "  </select>"
    + '  <span class="ld-shapes-counts"></span>'
    + "</div>"
    + '<div class="ld-shapes-facets"></div>'
    + '<div class="ld-chopbar" hidden></div>'
    + '<div class="ld-shapes-grid"></div>'
    + '<div class="ld-shapes-detail"></div>';

  const qEl = el.querySelector(".ld-shapes-q");
  const sortEl = el.querySelector(".ld-shapes-sort");
  const countsEl = el.querySelector(".ld-shapes-counts");
  const facetEl = el.querySelector(".ld-shapes-facets");
  const chopEl = el.querySelector(".ld-chopbar");
  const gridEl = el.querySelector(".ld-shapes-grid");
  const detailEl = el.querySelector(".ld-shapes-detail");

  qEl.addEventListener("input", () => { state.q = qEl.value.trim().toLowerCase(); render(); });
  sortEl.addEventListener("change", () => { state.sort = sortEl.value; render(); });

  function facetValues(key) {
    const seen = new Map();
    state.rows.forEach((r) => {
      const v = String(r[key] || "");
      if (!v) return;
      seen.set(v, (seen.get(v) || 0) + 1);
    });
    return Array.from(seen.entries()).sort((a, b) => a[0] < b[0] ? -1 : 1);
  }

  function renderFacets() {
    let html = "";
    FACETS.forEach((f) => {
      html += '<span class="ld-facet-group"><b>' + f.label + "</b>";
      facetValues(f.key).forEach(([v, n]) => {
        const on = state.facets[f.key] === v;
        html += '<button class="ld-chip ld-facet' + (on ? " ld-on" : "")
          + '" data-k="' + f.key + '" data-v="' + esc(v) + '">'
          + esc(v) + " " + n + "</button>";
      });
      html += "</span>";
    });
    const vOn = state.facets.verified;
    html += '<span class="ld-facet-group"><b>verification</b>'
      + '<button class="ld-chip ld-facet' + (vOn === "yes" ? " ld-on" : "")
      + '" data-k="verified" data-v="yes">authorable</button>'
      + '<button class="ld-chip ld-facet' + (vOn === "no" ? " ld-on" : "")
      + '" data-k="verified" data-v="no">refused</button></span>';
    const dOn = state.facets.desc_user;
    html += '<span class="ld-facet-group"><b>desc source</b>'
      + '<button class="ld-chip ld-facet' + (dOn === "yes" ? " ld-on" : "")
      + '" data-k="desc_user" data-v="yes">user-observed</button>'
      + '<button class="ld-chip ld-facet' + (dOn === "no" ? " ld-on" : "")
      + '" data-k="desc_user" data-v="no">inferred</button></span>';
    html += '<span class="ld-facet-group"><b>this show</b>'
      + '<button class="ld-chip ld-facet'
      + (state.facets.used === "yes" ? " ld-on" : "")
      + '" data-k="used" data-v="yes">used</button>'
      + '<button class="ld-chip ld-facet'
      + (state.facets.used === "unused" ? " ld-on" : "")
      + '" data-k="used" data-v="unused">unused in earlier drops</button>'
      + "</span>";
    facetEl.innerHTML = html;
    facetEl.querySelectorAll(".ld-facet").forEach((b) => {
      b.addEventListener("click", () => {
        const k = b.dataset.k, v = b.dataset.v;
        state.facets[k] = state.facets[k] === v ? undefined : v;
        render();
      });
    });
  }

  function pass(r) {
    if (state.q) {
      const hay = (r.name + " " + r.desc + " " + r.family + " "
        + r.group).toLowerCase();
      if (hay.indexOf(state.q) < 0) return false;
    }
    for (const f of FACETS) {
      const want = state.facets[f.key];
      if (want && String(r[f.key]) !== want) return false;
    }
    if (state.facets.verified === "yes" && !r.verified) return false;
    if (state.facets.verified === "no" && r.verified) return false;
    if (state.facets.desc_user === "yes" && !r.desc_user) return false;
    if (state.facets.desc_user === "no" && r.desc_user) return false;
    const used = (ctx.usedInShow && ctx.usedInShow.has(r.name));
    const earlier = (ctx.usedEarlier && ctx.usedEarlier.has(r.name));
    if (state.facets.used === "yes" && !used) return false;
    if (state.facets.used === "unused" && earlier) return false;
    return true;
  }

  function sorted(rows) {
    const a = rows.slice();
    if (state.sort === "name") a.sort((x, y) => x.name < y.name ? -1 : 1);
    else if (state.sort === "family") {
      a.sort((x, y) => (x.family + x.name) < (y.family + y.name) ? -1 : 1);
    } else if (state.sort === "unused") {
      const w = (r) => (ctx.usedEarlier && ctx.usedEarlier.has(r.name)) ? 1 : 0;
      a.sort((x, y) => (w(x) - w(y)) || (x.group < y.group ? -1 : 1)
        || (x.sel_byte - y.sel_byte));
    }
    return a;                                 // wheel order is the payload's
  }

  /** Is a lit chop from the current carrier to this shape legal? The
   *  answer came from `tc.laser_pattern_class()` via `/laser/chops`. */
  function chopVerdict(r) {
    if (!state.chopFrom) return null;
    if (r.name === state.chopFrom) return "self";
    if (!r.verified) return "refused";
    return state.chopLegal && state.chopLegal.has(r.name) ? "legal" : "cross";
  }

  function render() {
    renderFacets();
    const rows = sorted(state.rows.filter(pass));
    const c = state.counts || {};
    countsEl.textContent = (c.shapes || 0) + " shapes · " + (c.verified || 0)
      + " authorable · " + (c.refused || 0) + " refused   |   safety "
      + fmtCounts(c.safety_class) + "   chop " + fmtCounts(c.chop_family)
      + "   ·   showing " + rows.length;
    gridEl.innerHTML = rows.map(tileHtml).join("");
    gridEl.querySelectorAll(".ld-tile").forEach((tEl) => {
      const row = state.rows.find((r) => r.name === tEl.dataset.name);
      const cv = tEl.querySelector("canvas");
      paint(cv, row);
      tEl.addEventListener("mouseenter", () => showDetail(row));
      tEl.addEventListener("click", () => pick(row));
      tEl.setAttribute("draggable", "true");
      tEl.addEventListener("dragstart", (e) => {
        e.dataTransfer.setData("text/plain", row.name);
        e.dataTransfer.setData("application/x-lightdesk-shape",
          JSON.stringify({ name: row.name }));
      });
    });
  }

  function fmtCounts(o) {
    return Object.keys(o || {}).sort()
      .map((k) => k + " " + o[k]).join(" · ");
  }

  function tileHtml(r) {
    const verdict = chopVerdict(r);
    const cls = ["ld-tile"];
    if (!r.verified) cls.push("ld-refused");
    if (verdict === "cross" && !state.showCross) cls.push("ld-greyed");
    if (verdict === "legal") cls.push("ld-legal");
    const cap = state.caps[r.name];
    const safety = r.extent_class === "tall"
      ? ("tall · cap " + (cap === undefined ? "…" : cap.toFixed(2))
        + " @ y " + state.chopY.toFixed(2))
      : (r.extent_class + " · no cap (flat)");
    let verdictHtml = "";
    if (verdict === "legal") {
      verdictHtml = '<span class="ld-verdict ld-ok">✓ legal chop from '
        + esc(state.chopFrom) + "</span>";
    } else if (verdict === "cross") {
      verdictHtml = '<span class="ld-verdict ld-bad">✗ CROSS-FAMILY</span>';
    } else if (verdict === "self") {
      verdictHtml = '<span class="ld-verdict">— the carrier itself</span>';
    }
    return '<div class="' + cls.join(" ") + '" data-name="' + esc(r.name)
      + '" title="' + esc(r.desc) + '">'
      + '<canvas class="ld-tile-glyph" width="96" height="72"></canvas>'
      + '<div class="ld-tile-name">' + esc(r.name) + "</div>"
      + '<div class="ld-chips">'
      + '<span class="ld-chip ld-identity">' + esc(r.group) + " "
      + r.sel_byte + "</span>"
      + '<span class="ld-chip ld-look">' + (r.photo ? "photo"
        : ("desc: " + (r.desc_user ? esc(r.desc_source) : "inferred")))
      + "</span>"
      + '<span class="ld-chip ld-safety'
      + (r.extent_class === "tall" ? " ld-warn" : "") + '">'
      + esc(safety) + "</span>"
      + "</div>"
      + verdictHtml
      + (r.disagree && r.disagree.length
        ? '<div class="ld-disagree" title="' + esc(r.disagree.join(" · "))
          + '">glyph vs bench: ' + esc(r.disagree[0]) + "</div>" : "")
      + (r.verified ? ""
        : '<div class="ld-refused-why">REFUSED — ' + esc(r.reason)
          + " · unauthorable</div>")
      + "</div>";
  }

  function paint(cv, row) {
    const g = cv.getContext("2d");
    const dpr = window.devicePixelRatio || 1;
    const w = cv.width, h = cv.height;
    cv.width = Math.round(w * dpr);
    cv.height = Math.round(h * dpr);
    cv.style.width = w + "px";
    cv.style.height = h + "px";
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
    g.clearRect(0, 0, w, h);
    drawTile(g, row, { x: 0, y: 0, w, h }, {
      color: row.verified ? "#5ce0ff" : "#555",
      lineWidth: 1.4, dotRadius: 1.6, pad: 11,
      frameStroke: row.verified ? "#0d4f29" : "#333",
      badgeColor: "#0d4f29",
    });
  }

  function showDetail(r) {
    state.hover = r;
    const cap = state.caps[r.name];
    detailEl.innerHTML = ""
      + '<div class="ld-detail-name">' + esc(r.name) + "  <span>"
      + esc(r.group) + " " + r.sel_byte + " · CH4 " + r.ch4_band[0] + "–"
      + r.ch4_band[1] + "</span></div>"
      + '<div class="ld-detail-desc">' + esc(r.desc) + "</div>"
      + '<div class="ld-detail-src">'
      + (r.desc_user
        ? "desc written after looking at the rig (" + esc(r.desc_source)
          + ") — SOLID frame"
        : "desc INFERRED from the shape's name; nobody has confirmed this "
          + "is what the fixture draws — DASHED frame")
      + "</div>"
      + '<div class="ld-detail-row">safety class <b>' + esc(r.extent_class)
      + "</b>"
      + (r.extent_class === "tall" && cap !== undefined
        ? " · cap " + cap.toFixed(3) + " at y " + state.chopY.toFixed(2)
          + " (a tall shape lowered SHRINKS)" : " · no cap (flat at angle 0)")
      + "</div>"
      + '<div class="ld-detail-row">chop family <b>' + esc(r.chop_family)
      + "</b> — what may change in the light</div>"
      + (r.extent_class_reason
        ? '<div class="ld-detail-why">' + esc(r.extent_class_reason)
          + "</div>" : "")
      + (r.disagree && r.disagree.length
        ? '<div class="ld-detail-why ld-warn">' + esc(r.disagree.join(" · "))
          + "</div>" : "")
      + '<div class="ld-detail-row">' + (r.mapped
        ? "recipe " + esc(JSON.stringify(r.recipe))
        : "NO RECIPE — drawn as a dashed placeholder, never as a guess")
      + "</div>"
      + '<div class="ld-detail-row">' + (r.photo
        ? "photo " + esc(r.photo)
        : "photo slot empty: logs/bench/shapes/" + esc(r.group) + "_"
          + r.sel_byte + ".jpg — one bench evening converts this browser "
          + "from inference to evidence")
      + "</div>";
  }

  function pick(row) {
    if (!row.verified) return;                 // refused: visible, not usable
    const verdict = chopVerdict(row);
    let mode = "statement";
    if (state.chopFrom) mode = verdict === "legal" ? "chop" : "void";
    if (ctx.onPick) ctx.onPick(row, mode, verdict);
  }

  function renderChopBar() {
    if (!state.chopFrom) { chopEl.hidden = true; return; }
    chopEl.hidden = false;
    const legal = state.chopLegal ? state.chopLegal.size : 0;
    chopEl.innerHTML = ""
      + "<b>chops legal from <code>" + esc(state.chopFrom) + "</code> — "
      + legal + " targets</b> "
      + '<span class="ld-chop-note">cross-family: hide the change inside a '
      + "≥ 1 beat dark window, or stay in the <code>"
      + esc(state.chopFamily || "") + "</code> family. "
      + "<code>fan → star</code> is NOT that error — tall folds to fanlike."
      + "</span>"
      + '<button class="ld-chop-toggle">'
      + (state.showCross ? "hide" : "show") + " cross-family ("
      + (state.chopCross || 0) + ")</button>";
    chopEl.querySelector(".ld-chop-toggle").addEventListener("click", () => {
      state.showCross = !state.showCross;
      renderChopBar();
      render();
    });
  }

  const self = {
    async load() {
      const p = await api.shapes();
      state.rows = p.shapes || [];
      state.counts = p.counts || {};
      await self.setY(state.chopY);
      render();
      return p;
    },
    /** the caps are per-tile and per-y, and every one of them is a call:
     *  `worst_dev_size_cap(y, 1.0)` (§6.9 rule 4 — a QUERY, never a rule) */
    async setY(y) {
      state.chopY = num(y, state.chopY);
      const r = await api.cap(state.chopY, 1);
      state.rows.forEach((row) => {
        state.caps[row.name] = row.extent_class === "tall" ? r.cap : undefined;
      });
      render();
    },
    /** Open the browser FROM a pattern step: it defaults to the chop filter
     *  and answers "chops legal from `fan` — 71 targets". */
    async setChopFrom(name) {
      state.chopFrom = String(name || "");
      if (!state.chopFrom) { state.chopLegal = null; renderChopBar(); render(); return; }
      const r = await api.chops(state.chopFrom, state.chopY);
      state.chopLegal = new Set(r.legal || []);
      state.chopFamily = r.from_family;
      state.chopCross = (r.cross_family || []).length;
      renderChopBar();
      render();
    },
    /** The L7c / L15 facet: escalation is bought with VOCABULARY, so the
     *  family a new drop reaches for should be one no earlier drop wore.
     *  Both sets come from the document — never from a guess. */
    setUsed(used, earlier) {
      ctx.usedInShow = used || new Set();
      ctx.usedEarlier = earlier || new Set();
      render();
    },
    rows: () => state.rows,
    row: (name) => state.rows.find((r) => r.name === name),
    refresh: render,
  };
  return self;
}

/* ══════════════════════════════════════════════════════════════════════
   2. THE GESTURE PALETTE
   ══════════════════════════════════════════════════════════════════════ */
/**
 * @param {HTMLElement} el
 * @param {object} ctx
 *   api, profile
 *   baseFrame()  () => the unit frame in force (for the mini animation)
 *   at()         () => the instant a drop would land on
 *   shapes       name -> shape row (for the mini animation's glyph)
 *   onDrop       (kind, params, cost) => void
 */
export function mountGesturePalette(el, ctx) {
  const api = ctx.api;
  const state = { rows: [], params: {}, cost: {}, open: "" };

  el.classList.add("ld-gestures");
  el.innerHTML = '<div class="ld-gestures-head">GESTURES — generated from '
    + "docs/shows/_gestures.json; a twentieth macro appears with no app "
    + 'change</div><div class="ld-gestures-body"></div>';
  const body = el.querySelector(".ld-gestures-body");
  const minis = new Map();

  function paramsFor(row) {
    if (!state.params[row.kind]) {
      state.params[row.kind] = Object.assign({}, row.defaults || {});
    }
    return state.params[row.kind];
  }

  function tile(row) {
    const p = paramsFor(row);
    const fields = (row.reads || []).map((k) => {
      const v = p[k];
      const isNum = typeof v === "number";
      return '<label class="ld-gparam"><span>' + esc(k) + "</span>"
        + '<input data-kind="' + esc(row.kind) + '" data-k="' + esc(k)
        + '" type="' + (isNum ? "number" : "text") + '" step="any" value="'
        + esc(v === undefined ? "" : v) + '"></label>';
    }).join("");
    const cost = state.cost[row.kind];
    return '<div class="ld-gtile' + (row.disabled ? " ld-refused" : "")
      + '" data-kind="' + esc(row.kind) + '" draggable="'
      + (row.disabled ? "false" : "true") + '">'
      + '<div class="ld-gtop"><b>' + esc(row.kind) + "</b>"
      + '<span class="ld-chip ld-identity">' + esc(row.group) + "</span>"
      + (row.impact ? '<span class="ld-chip ld-warn">IMPACT — needs a void'
        + " in front</span>" : "")
      + "</div>"
      + '<canvas class="ld-gmini" width="152" height="64"></canvas>'
      + '<div class="ld-gdoc">' + esc(row.doc_first) + "</div>"
      + '<div class="ld-gparams">' + fields + "</div>"
      + (cost ? '<div class="ld-gcost">' + cost.n_events + " event"
        + (cost.n_events === 1 ? "" : "s") + " · " + cost.n_rows
        + " wire rows · " + (cost.span_s || 0).toFixed(2) + " s"
        + (cost.strobe_cost_s ? " · " + cost.strobe_cost_s.toFixed(2)
          + " s of the strobe budget" : "")
        + (cost.needs_void ? " · REQUIRES A VOID" : "") + "</div>" : "")
      + (row.disabled ? '<div class="ld-refused-why">DISABLED — '
        + esc(row.disabled_reason) + "</div>" : "")
      + "</div>";
  }

  function render() {
    const groups = [];
    state.rows.forEach((r) => {
      let g = groups.find((x) => x.name === r.group);
      if (!g) { g = { name: r.group, rows: [] }; groups.push(g); }
      g.rows.push(r);
    });
    body.innerHTML = groups.map((g) => '<div class="ld-ggroup"><h4>'
      + esc(g.name) + "</h4>" + g.rows.map(tile).join("") + "</div>").join("");

    body.querySelectorAll("input[data-kind]").forEach((i) => {
      i.addEventListener("change", async () => {
        const p = state.params[i.dataset.kind];
        p[i.dataset.k] = i.type === "number" ? Number(i.value) : i.value;
        await preview(i.dataset.kind);
      });
    });
    body.querySelectorAll(".ld-gtile").forEach((t) => {
      const kind = t.dataset.kind;
      const row = state.rows.find((r) => r.kind === kind);
      t.addEventListener("dragstart", (e) => {
        e.dataTransfer.setData("application/x-lightdesk-gesture",
          JSON.stringify({ kind, params: state.params[kind] }));
        e.dataTransfer.setData("text/plain", kind);
      });
      t.addEventListener("click", () => preview(kind, true));
      t.addEventListener("mouseenter", () => preview(kind));
      const cv = t.querySelector("canvas");
      if (cv && !row.disabled) {
        const m = new MiniBeam(cv, ctx.profile, ctx.shapes || {});
        minis.set(kind, m);
      }
    });
  }

  /** The mini animation IS the macro: `expand_gesture()` run against the
   *  statement in force, and the resulting steps animated. */
  async function preview(kind, andDrop) {
    const row = state.rows.find((r) => r.kind === kind);
    if (!row || row.disabled) return;
    let got;
    try {
      got = await api.gestureExpand({
        t: ctx.at ? ctx.at() : 0, kind, params: state.params[kind],
        unit: "both",
      });
    } catch (e) {
      state.cost[kind] = null;
      const t = body.querySelector('.ld-gtile[data-kind="' + kind + '"]');
      if (t) {
        let w = t.querySelector(".ld-gerr");
        if (!w) {
          w = document.createElement("div");
          w.className = "ld-gerr ld-refused-why";
          t.appendChild(w);
        }
        w.textContent = e.message || String(e);     // the loader's own words
      }
      return;
    }
    state.cost[kind] = got;
    const t = body.querySelector('.ld-gtile[data-kind="' + kind + '"]');
    if (t) {
      let c = t.querySelector(".ld-gcost");
      if (!c) {
        c = document.createElement("div");
        c.className = "ld-gcost";
        t.appendChild(c);
      }
      c.textContent = got.n_events + " event" + (got.n_events === 1 ? "" : "s")
        + " · " + got.n_rows + " wire rows · " + (got.span_s || 0).toFixed(2)
        + " s" + (got.strobe_cost_s ? " · " + got.strobe_cost_s.toFixed(2)
          + " s of the strobe budget" : "")
        + (got.needs_void ? " · REQUIRES A VOID IN FRONT (L8)" : "");
    }
    const m = minis.get(kind);
    if (m && ctx.baseFrame) m.play(got.events, ctx.baseFrame());
    if (andDrop && ctx.onDrop) ctx.onDrop(kind, state.params[kind], got);
  }

  return {
    async load() {
      const p = await api.gestures();
      state.rows = p.gestures || [];
      render();
      return p;
    },
    params: (kind) => state.params[kind],
    rows: () => state.rows,
    stop() { minis.forEach((m) => m.stop()); },
    refresh: render,
  };
}

/* ══════════════════════════════════════════════════════════════════════
   THE SHELL ADAPTER — main.js mounts a module with `init(hostEl, ctx)`
   and hands it the SHELL's ctx {store, api, transport, profile, songT,
   on, emit, …}. This adapts that to the two panels above and is the only
   place either of them knows the shell exists.
   ══════════════════════════════════════════════════════════════════════ */
export function init(host, ctx) {
  ensureLaserCss();
  const api = laserApiFrom(ctx);
  host.innerHTML = '<div class="ld-host-shapes"></div>'
    + '<div class="ld-host-gestures"></div>';
  if (api.standalone) {
    const w = document.createElement("div");
    w.className = "ld-fallback";
    w.textContent = "laserapi is using its own transport — add "
      + "`export const laser = makeLaserApi({get: GET, post: POST});` to "
      + "api.js so the desk keeps ONE HTTP layer (§2.3).";
    host.insertBefore(w, host.firstChild);
  }

  /* BOTH PANELS READ THEIR OPTIONS OBJECT LIVE — `setUsed` mutates
     `ctx.usedInShow`, the mini beams read `ctx.profile` and `ctx.shapes` on
     every animation frame. So the adapter holds those objects and fills
     them in; assigning to the RETURNED handle sets a property nothing
     reads, which is how the gesture minis ended up with neither a profile
     nor a glyph. */
  const browserOpts = {
    api,
    profile: {},
    onPick: (row, mode, verdict) => {
      if (ctx && ctx.emit) ctx.emit("laser.shape", { row, mode, verdict });
    },
  };
  const gestureOpts = {
    api,
    profile: {},
    shapes: {},
    at: () => (ctx && ctx.songT) || 0,
    baseFrame: () => (window.LIGHTDESK && window.LIGHTDESK.laserFrame) || null,
    onDrop: (kind, params, cost) => {
      if (ctx && ctx.emit) ctx.emit("laser.gesture", { kind, params, cost });
    },
  };

  const browser = mountShapeBrowser(host.querySelector(".ld-host-shapes"),
                                    browserOpts);
  const gestures = mountGesturePalette(
    host.querySelector(".ld-host-gestures"), gestureOpts);

  /* THE LASER PROFILE, not the shell's fixture profile (§2.4.5 serves two
     and they are different objects that share a word): `laser_y_min/max`,
     `ch14_range`, `extent_tol`, `step_chars`, `lane_kinds` and
     `symmetries` are on `GET /laser/profile` and on nothing else. It is
     published on `window.LIGHTDESK.laserProfile` so the lazily mounted
     curve view finds the same one rather than fetching a second. */
  api.profile().then((pf) => {
    browserOpts.profile = pf || {};
    gestureOpts.profile = pf || {};
    window.LIGHTDESK = Object.assign(window.LIGHTDESK || {},
      { laserProfile: pf || {} });
    browser.refresh();
    gestures.refresh();
  }).catch(() => { /* the panels degrade to "no profile", loudly */ });

  browser.load().then((p) => {
    (p.shapes || []).forEach((r) => { gestureOpts.shapes[r.name] = r; });
    return gestures.load();
  }).catch((e) => {
    host.querySelector(".ld-host-shapes").textContent =
      "the shape browser could not load: " + (e.message || e);
  });

  // Opening the browser FROM a pattern step is what puts it in CHOP FILTER
  // mode — the state that answers "chops legal from `fan` — 71 targets".
  if (ctx && ctx.on) {
    ctx.on("laser.chopfrom", (name) => browser.setChopFrom(name));
    ctx.on("laser.y", (y) => browser.setY(y));
  }
  return { browser, gestures };
}
