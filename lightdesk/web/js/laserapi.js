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
