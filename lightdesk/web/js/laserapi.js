/* ══════════════════════════════════════════════════════════════════════
   laserapi.js — the laser half's ROUTE MAP, with an injected transport.
   docs/design/LIGHTDESK.md §2.3 · RD-laser-designer.md Appendix A.

   `api.js` is the only place in the front end that talks to the server
   (§2.3). This file does NOT talk to the server: it names the routes and
   builds the calls, and the transport is handed in. The intended wiring is
   two lines at the bottom of `api.js`:

       import { makeLaserApi } from "./laserapi.js";
       export const laser = makeLaserApi({ get: GET, post: POST });

   …after which `api.laser.shapes()` is an ordinary api.js call and the
   boundary rule is intact. `fetchTransport()` exists for a bench page that
   mounts the laser panels alone; it is opt-in and never the default,
   precisely so nobody grows a second HTTP layer by accident.

   Every route answers with numbers the ENGINE computed. There is no laser
   constant in this file and none anywhere else in `web/js` (R9).
   ══════════════════════════════════════════════════════════════════════ */

export const ROUTES = {
  profile: "/laser/profile",
  shapes: "/laser/shapes",
  colors: "/laser/colors",
  capabilities: "/laser/capabilities",
  gestures: "/laser/gestures",
  recipes: "/laser/recipes",
  chops: "/laser/chops",
  chopCheck: "/laser/chop/check",
  companion: "/laser/companion",
  previewState: "/preview/state",
  previewExtent: "/preview/extent",
  cap: "/preview/cap",
  capCurve: "/preview/cap/curve",
  gestureExpand: "/gesture/expand",
  clip: "/laser/clip",
  clipCheck: "/laser/clip/check",
  clipEmit: "/laser/clip/emit",
  frames: "/laser/frames",
  curveCost: "/laser/curve/cost",
  curvePlan: "/laser/curve/plan",
  curveCap: "/laser/curve/cap",
  bounce: "/laser/bounce",
  refusals: "/laser/refusals",
};

function qs(o) {
  const parts = [];
  Object.keys(o || {}).forEach((k) => {
    if (o[k] === undefined || o[k] === null || o[k] === "") return;
    parts.push(encodeURIComponent(k) + "=" + encodeURIComponent(o[k]));
  });
  return parts.length ? "?" + parts.join("&") : "";
}

/**
 * @param {{get:function, post:function}} transport  api.js's own GET/POST
 * @returns the laser half's calls, each named for the route it hits
 */
export function makeLaserApi(transport) {
  const t = transport;
  if (!t || typeof t.get !== "function" || typeof t.post !== "function") {
    throw new Error("laserapi: pass api.js's transport — "
      + "makeLaserApi({ get: GET, post: POST })");
  }
  return {
    routes: ROUTES,
    profile: () => t.get(ROUTES.profile),
    shapes: (refresh) => t.get(ROUTES.shapes + qs({ refresh })),
    colors: () => t.get(ROUTES.colors),
    capabilities: () => t.get(ROUTES.capabilities),
    gestures: (refresh) => t.get(ROUTES.gestures + qs({ refresh })),
    recipes: () => t.get(ROUTES.recipes),

    /** the chop filter's own answer: legal targets, cross-family, refused */
    chops: (from, y) => t.get(ROUTES.chops + qs({ from, y })),
    chopCheck: (from, to) => t.post(ROUTES.chopCheck, { from, to }),
    companion: (y, frames) => t.post(ROUTES.companion, { y, frames }),

    /** with `t`: fidelity 1 at an instant. with `params`: the statement
     *  calculator, before anything is committed */
    previewState: (body) => t.post(ROUTES.previewState, body || {}),
    previewExtent: (body) => t.post(ROUTES.previewExtent, body || {}),
    cap: (y, dev) => t.get(ROUTES.cap + qs({ y, dev })),
    capCurve: (dev) => t.get(ROUTES.capCurve + qs({ dev })),

    /** the macro's OWN expansion, against the statement in force */
    gestureExpand: (body) => t.post(ROUTES.gestureExpand, body || {}),

    clip: (body) => t.post(ROUTES.clip, body || {}),
    clipCheck: (body) => t.post(ROUTES.clipCheck, body || {}),
    clipEmit: (body) => t.post(ROUTES.clipEmit, body || {}),
    frames: (body) => t.post(ROUTES.frames, body || {}),

    curveCost: (body) => t.post(ROUTES.curveCost, body || {}),
    curvePlan: (body) => t.post(ROUTES.curvePlan, body || {}),
    curveCap: (body) => t.post(ROUTES.curveCap, body || {}),
    bounce: (body) => t.post(ROUTES.bounce, body || {}),
    refusals: () => t.get(ROUTES.refusals),
  };
}

/**
 * OPT-IN transport for a bench page that mounts the laser panels on their
 * own. The app must pass api.js's GET/POST instead — one HTTP layer.
 */
export function fetchTransport() {
  const call = async (method, path, body) => {
    const init = { method, headers: {} };
    if (body !== undefined) {
      init.headers["Content-Type"] = "application/json";
      init.body = JSON.stringify(body);
    }
    const r = await fetch(path, init);
    if (!r.ok) {
      let detail = "HTTP " + r.status;
      try {
        const j = await r.json();
        detail = j.detail || j.error || detail;
        if (typeof detail === "object") detail = JSON.stringify(detail);
      } catch (e) { /* not JSON — keep the status line */ }
      const err = new Error(detail);
      err.status = r.status;
      throw err;
    }
    return r.json();
  };
  return {
    get: (p) => call("GET", p),
    post: (p, b) => call("POST", p, b === undefined ? {} : b),
  };
}

/**
 * The laser api for a module mounted by the shell.
 *
 * The intended wiring is `api.js` exporting `laser = makeLaserApi({get, post})`
 * — one HTTP layer, as §2.3 requires. Until that line exists this falls back
 * to its own transport and SAYS SO on the returned object, so a missing
 * wire is visible instead of silent.
 */
export function laserApiFrom(ctx) {
  const a = (ctx && ctx.api) || null;
  if (a && a.laser) return a.laser;
  if (a && typeof a.get === "function" && typeof a.post === "function") {
    return makeLaserApi(a);
  }
  const own = makeLaserApi(fetchTransport());
  own.standalone = true;
  return own;
}

/**
 * Make sure `css/laser.css` is loaded.
 *
 * The desk has NO BUILD STEP: a stylesheet is loaded because the markup
 * says so. `index.html` links `css/lightdesk.css`, and the intended wiring
 * is one line at the top of that file:
 *
 *     @import url("laser.css");
 *
 * Until it is there the laser panels would render unstyled, so this adds
 * the link once, itself. It is a bootstrap, not a second styling layer:
 * with the `@import` in place this finds the sheet already applied by its
 * own href and does nothing.
 */
export function ensureLaserCss(href) {
  const url = href || "css/laser.css";
  const seen = Array.prototype.some.call(
    document.styleSheets || [],
    (s) => String(s.href || "").indexOf("laser.css") >= 0);
  if (seen || document.querySelector('link[href$="laser.css"]')) return false;
  const link = document.createElement("link");
  link.rel = "stylesheet";
  link.href = url;
  document.head.appendChild(link);
  return true;
}


/* ══════════════════════════════════════════════════════════════════════
   THE DESK CHROME ADAPTER — UX2 §3.1, §5.2.

   UX2 replaces four permanently-resident panels with ONE contextual panel
   whose content is decided by the selection.  The SHELL owns that panel:
   `index.html` publishes `#context` with `#ctx-tabs .tab[data-tab]` and
   the three hosts, and `main.js` drives its open/close.  This file is the
   adapter the laser surfaces reach it through, and it is deliberately
   COOPERATIVE, never competing:

     * it never sets `#context.hidden` when the shell owns the panel — it
       raises a tab by CLICKING the shell's own button, so one handler
       decides what open means;
     * it only ADDS what no one else does: disabling the Beam tab when the
       selection is not a laser cue (§3.1's table), and naming the subject;
     * and when the shell is not there — an older markup, or a bench page
       mounting one panel alone — it builds the whole panel itself, so a
       surface is never homeless (2.4.3).

   Every lookup goes through `byId(variable)`, never
   `getElementById` with a literal, so a shell that renames a host is a
   fallback and not a crash.  The ids are still named in plain lists below,
   which is what keeps them accounted for.
   ══════════════════════════════════════════════════════════════════════ */

/** The context panel itself, best first: the UX2 shell's, then M1's. */
export const CTX_MOUNTS = ["context", "context-panel", "right-pane"];
/** Where a self-built panel goes when there is no shell panel at all. */
export const CTX_FALLBACK_MOUNTS = ["stage", "workspace", "app"];
/** The tab strip and the three panes the shell publishes. */
export const CTX_TABS = ["ctx-tabs", "ctx-body"];

export function byId(id) { return document.getElementById(id); }

/** First of `ids` that exists, or null. */
export function firstOf(ids) {
  for (const id of [].concat(ids || [])) {
    const n = byId(id);
    if (n) return n;
  }
  return null;
}

function mk(tag, cls, text) {
  const n = document.createElement(tag);
  if (cls) n.className = cls;
  if (text !== undefined && text !== null) n.textContent = text;
  return n;
}

const TABS = [
  ["cue", "CUE", "what is selected, and its settings"],
  ["shapes", "SHAPES", "the wheel shapes and the moves"],
  ["beam", "BEAM", "what the two units are drawing at the playhead"],
];

let _panel = null;

/**
 * The single contextual panel (§3.1).  `body(name)` is where a module
 * mounts; everything else is a request the shell may already be handling.
 */
export function contextPanel() {
  if (_panel) return _panel;
  ensureLaserCss();
  const shell = firstOf(CTX_MOUNTS);
  const tabsEl = firstOf([CTX_TABS[0]]);
  _panel = (shell && tabsEl) ? adoptShellPanel(shell, tabsEl) : buildPanel();
  return _panel;
}

/** The shell published a panel: use it, do not rebuild it. */
function adoptShellPanel(root, tabsEl) {
  const btn = {}, body = {};
  Array.prototype.forEach.call(tabsEl.querySelectorAll("[data-tab]"), (b) => {
    btn[b.dataset.tab] = b;
  });
  const bodyWrap = firstOf([CTX_TABS[1]]) || root;
  Array.prototype.forEach.call(bodyWrap.querySelectorAll("[data-pane]"), (p) => {
    body[p.dataset.pane] = p;
  });
  const watchers = [];
  const current = () => {
    for (const k in btn) if (btn[k].classList.contains("on")) return k;
    return "cue";
  };
  const fire = () => {
    for (const fn of watchers) {
      try { fn(current(), !root.hidden); } catch (e) { /* never break the panel */ }
    }
  };
  for (const k in btn) btn[k].addEventListener("click", fire);
  return {
    shell: true, root: root,
    body: (name) => body[name] || root,
    tab: (name) => btn[name] || null,
    /** raise a tab by pressing the shell's own button */
    show(name) { if (btn[name] && !btn[name].disabled) btn[name].click(); },
    current: current,
    isOpen: () => !root.hidden,
    open(name) { if (name) this.show(name); },
    close() { /* the shell owns open/close — see the header */ },
    toggle() { /* likewise */ },
    setSubject() { /* the shell's own title element carries this */ },
    enable(name, on, why) {
      const b = btn[name];
      if (!b) return;
      b.disabled = !on;
      b.classList.toggle("ld-off", !on);
      if (why) b.title = why;
      /* never press a tab while the panel is shut: the shell reads a
         tab press as "the author opened this by hand" and would pin a
         panel nobody asked for */
      if (!on && !root.hidden && current() === name && btn.cue) btn.cue.click();
    },
    onShow(fn) { if (typeof fn === "function") watchers.push(fn); },
  };
}

/** No shell panel: build one, so a surface is never homeless (2.4.3). */
function buildPanel() {
  const mount = firstOf(CTX_FALLBACK_MOUNTS) || document.body;
  const root = mk("aside", "ld-ctx");
  const head = mk("div", "ld-ctx-head");
  const sTitle = mk("div", "ld-ctx-sub-title", "nothing selected");
  const sMeta = mk("div", "ld-ctx-sub-meta", "");
  const close = mk("button", "ld-ctx-close", "✕");
  close.title = "close the panel, keep the selection";
  head.appendChild(sTitle);
  head.appendChild(sMeta);
  head.appendChild(close);
  const tabsEl = mk("div", "ld-ctx-tabs");
  const bodies = mk("div", "ld-ctx-bodies");
  const btn = {}, body = {};
  for (const row of TABS) {
    const name = row[0];
    const b = mk("button", "ld-ctx-tab", row[1]);
    b.title = row[2];
    b.addEventListener("click", () => show(name));
    tabsEl.appendChild(b);
    btn[name] = b;
    const pane = mk("div", "ld-ctx-body");
    bodies.appendChild(pane);
    body[name] = pane;
  }
  root.appendChild(head);
  root.appendChild(tabsEl);
  root.appendChild(bodies);
  mount.appendChild(root);

  let cur = "cue", open = false;
  const watchers = [];
  function paint() {
    for (const row of TABS) {
      btn[row[0]].classList.toggle("ld-on", row[0] === cur);
      body[row[0]].classList.toggle("ld-on", row[0] === cur);
    }
    root.hidden = !open;
    document.body.classList.toggle("ld-ctx-open", open);
    for (const fn of watchers) {
      try { fn(cur, open); } catch (e) { /* never break the panel */ }
    }
  }
  function show(name) { if (body[name]) cur = name; open = true; paint(); }

  const self = {
    shell: false, root: root,
    body: (name) => body[name] || body.cue,
    tab: (name) => btn[name] || null,
    show: show,
    current: () => cur,
    isOpen: () => open,
    open(name) { show(name || cur); },
    close() { open = false; paint(); },
    toggle() { open = !open; paint(); },
    setSubject(title, meta) {
      sTitle.textContent = title || "";
      sMeta.textContent = meta || "";
    },
    enable(name, on, why) {
      const b = btn[name];
      if (!b) return;
      b.disabled = !on;
      b.classList.toggle("ld-off", !on);
      if (why) b.title = why;
      if (!on && cur === name) show("cue");
    },
    onShow(fn) { if (typeof fn === "function") watchers.push(fn); },
  };
  close.addEventListener("click", () => self.close());
  paint();
  return self;
}

/* ── anchored popovers (§3.1: no floating windows; a popover is anchored,
      closed by Esc or an outside click, and used only for a control you
      set and forget) ─────────────────────────────────────────────────── */
let _pop = null;

export function popover(anchor, node, title) {
  closePopover();
  const box = mk("div", "ld-pop");
  if (title) box.appendChild(mk("div", "ld-pop-title", title));
  box.appendChild(node);
  document.body.appendChild(box);
  const r = anchor.getBoundingClientRect();
  const w = box.offsetWidth || 0;
  box.style.top = Math.round(r.bottom + 4) + "px";
  box.style.left = Math.round(Math.max(4,
    Math.min(window.innerWidth - w - 4, r.left))) + "px";
  const away = (e) => {
    if (box.contains(e.target) || anchor.contains(e.target)) return;
    closePopover();
  };
  const esc = (e) => { if (e.key === "Escape") { e.stopPropagation(); closePopover(); } };
  setTimeout(() => {
    window.addEventListener("mousedown", away);
    window.addEventListener("keydown", esc, true);
  }, 0);
  _pop = { box: box, away: away, esc: esc };
  return box;
}

export function closePopover() {
  if (!_pop) return;
  window.removeEventListener("mousedown", _pop.away);
  window.removeEventListener("keydown", _pop.esc, true);
  if (_pop.box.parentNode) _pop.box.parentNode.removeChild(_pop.box);
  _pop = null;
}

/** Fire `fn` on a bare key, never while a field has the focus.  The desk's
 *  own map (keys.js) is untouched; this only reaches the keys UX2 binds
 *  that were free. */
export function onDeskKey(key, fn) {
  window.addEventListener("keydown", (e) => {
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    const t = e.target;
    const tag = t && t.tagName ? t.tagName.toLowerCase() : "";
    if (tag === "input" || tag === "select" || tag === "textarea"
        || (t && t.isContentEditable)) return;
    if (String(e.key).toLowerCase() !== key) return;
    fn(e);
  });
}
