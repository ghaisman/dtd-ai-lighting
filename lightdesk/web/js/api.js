/* ══════════════════════════════════════════════════════════════════════
   api.js — the ONLY place in the front end that talks to the server.
   docs/design/LIGHTDESK.md 2.3.  Every function names the route it calls,
   so a backend rename is a one-line fix here and nowhere else.

   Every path below was read off the running backend's own OpenAPI
   document, not guessed: the core API is mounted under /api, while the
   preview and laser-designer routers (another builder's halves) mount at
   the root.

   Boundary rules this file exists to keep:
     R3  every cap, byte, threshold and refusal reason is a Python call;
         nothing here computes one.
     R8  the app's own verdict is never READY — `laws` is the file.
     0.2 the ONLY outbound HTTP is the backend's own soundserver proxy.
   ══════════════════════════════════════════════════════════════════════ */

import { makeLaserApi } from "./laserapi.js";

const A = "/api";

export class ApiError extends Error {
  constructor(status, detail, route) {
    super(detail || ("HTTP " + status));
    this.status = status;
    this.detail = detail;
    this.route = route;
  }
}

/** Routes that answered 404/501 — the shell degrades per panel, loudly. */
export const missing = new Set();
let _online = false;
export function online() { return _online; }

async function req(method, path, body, opts) {
  const init = { method, headers: {} };
  if (body !== undefined) {
    init.headers["Content-Type"] = "application/json";
    init.body = JSON.stringify(body);
  }
  let r;
  try {
    r = await fetch(path, init);
  } catch (e) {
    _online = false;
    throw new ApiError(0, "backend unreachable (" + e.message + ")", path);
  }
  _online = true;
  if (!r.ok) {
    let detail = "HTTP " + r.status;
    let kind = "";
    try {
      const j = await r.json();
      kind = j.error || "";
      detail = j.detail || j.message || j.why || detail;
      if (typeof detail === "object") detail = JSON.stringify(detail);
    } catch (e) { /* the body was not JSON — keep the status line */ }
    /* A 404 from `errors.py` is a SEMANTIC not-found — "no project is
       open" — and the desk's own normal state. Only a 404 with no
       `error` envelope (nothing is routed there) or a 501 means the
       backend does not implement the route, and only that belongs in
       `missing`: otherwise opening the app with no show counts a router
       as absent and the BACKEND chip lies about a healthy engine. */
    if ((r.status === 404 && !kind) || r.status === 501) {
      missing.add(method + " " + path.split("?")[0]);
      throw new ApiError(r.status, "route not implemented by the backend", path);
    }
    const err = new ApiError(r.status, detail, path);
    err.kind = kind;
    throw err;
  }
  if (opts && opts.blob) return await r.arrayBuffer();
  if (opts && opts.text) return await r.text();
  const ct = r.headers.get("content-type") || "";
  if (ct.indexOf("application/json") < 0) return await r.text();
  return await r.json();
}

const GET = (p, o) => req("GET", p, undefined, o);
const POST = (p, b, o) => req("POST", p, b === undefined ? {} : b, o);

/* ── the laser half's route map, on THIS transport (2.3) ──────────────
   `laserapi.js` names the routes and builds the calls; it does not talk to
   the server. Handing it GET/POST here is what keeps ONE HTTP layer in the
   front end: `api.laser.shapes()` is an ordinary api.js call, and
   `laserApiFrom(ctx)` in the laser modules finds this instead of growing a
   second `fetch` of its own. */
export const laser = makeLaserApi({ get: GET, post: POST });

const qs = (o) => {
  const p = [];
  for (const k in o) {
    if (o[k] === undefined || o[k] === null || o[k] === "") continue;
    p.push(encodeURIComponent(k) + "=" + encodeURIComponent(o[k]));
  }
  return p.length ? "?" + p.join("&") : "";
};

/* ── profile + catalogs (2.4.5, 5.1) ──────────────────────────────── */
export const profile = () => GET(A + "/profile/fixture");
export const forbiddenLiterals = () => GET(A + "/profile/forbidden_literals");
export const catalogAll = () => GET(A + "/catalog");
export const catalog = (name) => GET(A + "/catalog/" + encodeURIComponent(name));
export const catalogCounts = () => GET(A + "/catalog/counts");
export const catalogReload = () => POST(A + "/catalog/reload");
export const status = () => GET(A + "/status");

/* ── the document (3) ─────────────────────────────────────────────── */
export const listShows = () => GET(A + "/shows");
export const open = (what) => POST(A + "/project/open", what);
export const close = () => POST(A + "/project/close");
export const project = (laws) => GET(A + "/project" + qs({ laws }));
export const cues = () => GET(A + "/project/cues");
export const header = () => GET(A + "/project/header");
export const onsetOverlay = () => GET(A + "/project/onsets");
export const raw = () => GET(A + "/project/raw");
export const diff = (context) => GET(A + "/project/diff" + qs({ context }));
export const save = (opts) => POST(A + "/project/save", opts || {});
export const publish = (dry) => POST(A + "/project/publish", { dry_run: !!dry });
export const sidecarGet = () => GET(A + "/project/sidecar");
export const sidecarPut = (patch) => POST(A + "/project/sidecar", patch);
export const uidFor = (i) => POST(A + "/project/uid", { i });
export const history = () => GET(A + "/project/history");
export const undo = () => POST(A + "/project/undo");
export const redo = () => POST(A + "/project/redo");
export const journalReplay = () => POST(A + "/project/journal/replay");
export const journalDiscard = () => POST(A + "/project/journal/discard");

/**
 * R14: every mutation is a named, invertible, JSON-serialisable record.
 * The envelope is `{ops: [{op, args}], label}` — a LIST, so a compound
 * gesture (paste, multi-delete) is one undo step and one verification.
 */
export const edit = (ops, label) =>
  POST(A + "/project/edit", { ops: [].concat(ops), label: label || "" });

/* ── the laws (4.5) ───────────────────────────────────────────────── */
export const laws = (body) => POST(A + "/laws", body || {});
export const lawsKnown = () => GET(A + "/laws/known");
/** R8: the two commands the app does NOT run, in the engine's own words. */
export const notOurVerdict = () => GET(A + "/laws/not_our_verdict");
export const validate = () => POST(A + "/validate");
export const expand = () => POST(A + "/expand");
export const precompute = () => POST(A + "/precompute");
export const cuesheet = (write) => POST(A + "/cuesheet" + qs({ write }));

/* ── jobs (peaks, stems, render) ──────────────────────────────────── */
export const jobs = (tail) => GET(A + "/jobs" + qs({ tail }));
export const job = (id, tail) => GET(A + "/jobs/" + encodeURIComponent(id) + qs({ tail }));
export const jobCancel = (id) => POST(A + "/jobs/" + encodeURIComponent(id) + "/cancel");

/* ── the laser preview (6.3) — fidelity 1, a QUERY, never a rule ────
   These routers mount at the ROOT, not under /api. */
export const previewState = (body) => POST("/preview/state", body);
export const previewExtent = (body) => POST("/preview/extent", body);
export const previewCap = (o) => GET("/preview/cap" + qs(o));
export const gestureExpand = (body) => POST("/gesture/expand", body);

/* ── audio (7) ────────────────────────────────────────────────────── */
export const audioCache = (o) => GET(A + "/audio/cache" + qs(o || {}));
export const audioInfo = (o) => GET(A + "/audio/info" + qs(o || {}));
export const audioBuild = (o) => POST(A + "/audio/build", o || {});
export const audioSeparate = (o) => POST(A + "/audio/separate", o || {});
export const stems = (o) => GET(A + "/audio/stems" + qs(o || {}));
export const audioUrl = (o) => A + "/audio/wav" + qs(o || {});
export const audioBytes = (o) => GET(audioUrl(o), { blob: true });
export const annex = (key) => GET(A + "/annex/" + encodeURIComponent(key));
export const annexLane = (key, lane) =>
  GET(A + "/annex/" + encodeURIComponent(key) + "/lane/" + encodeURIComponent(lane));

/* ── the wire formats, decoded here because api.js owns the wire ──── */

/**
 * `LDPK` | u16 version | u16 level | u32 bin_samples | u32 sr | u32 i0 |
 * u32 n | then n pairs of little-endian int16 (min, max).
 * The 24-byte header carries everything needed to place a bin on the
 * ruler without a second request.
 */
export function decodePeaks(buf) {
  const dv = new DataView(buf);
  if (magic(dv) !== "LDPK") throw new ApiError(0, "not an LDPK blob", "/audio/peaks");
  const level = dv.getUint16(6, true);
  const bin = dv.getUint32(8, true);
  const sr = dv.getUint32(12, true);
  const i0 = dv.getUint32(16, true);
  const n = dv.getUint32(20, true);
  const pairs = new Int16Array(buf, HDR_PEAKS, n * 2);
  return { level, bin, sr, i0, n, pairs, bin_s: sr ? bin / sr : 0 };
}
const HDR_PEAKS = 24;

/**
 * `LDBD` | u16 version | u16 level | u32 hop_samples | u32 sr | u32 i0 |
 * u32 n | u16 n_lanes | then n * n_lanes uint8, lane-major per frame.
 * The lane ORDER is in the cache meta (`sources.<src>.lanes`).
 */
export function decodeBands(buf) {
  const dv = new DataView(buf);
  if (magic(dv) !== "LDBD") throw new ApiError(0, "not an LDBD blob", "/audio/bands");
  const level = dv.getUint16(6, true);
  const hop = dv.getUint32(8, true);
  const sr = dv.getUint32(12, true);
  const i0 = dv.getUint32(16, true);
  const n = dv.getUint32(20, true);
  const lanes = dv.getUint16(24, true);
  const u8 = new Uint8Array(buf, HDR_BANDS, n * lanes);
  return { level, hop, sr, i0, n, lanes, u8, bin_s: sr ? hop / sr : 0 };
}
const HDR_BANDS = 26;

function magic(dv) {
  return String.fromCharCode(dv.getUint8(0), dv.getUint8(1), dv.getUint8(2), dv.getUint8(3));
}

export async function peaks(o) {
  return decodePeaks(await GET(A + "/audio/peaks" + qs(o), { blob: true }));
}
export async function bands(o) {
  return decodeBands(await GET(A + "/audio/bands" + qs(o), { blob: true }));
}

/* ── the rig (2.4.4) — best effort, never an error dialog ─────────── */
export async function rigStatus() {
  try { return await GET(A + "/rig/status"); }
  catch (e) { return { ok: false, why: e.detail }; }
}
/** Park the rig at an instant, through the one process that owns the socket. */
export async function rigPreview(t) {
  try { return await POST(A + "/rig/preview", { t }); }
  catch (e) { return { ok: false, why: e.detail }; }
}
export const rigNotBuilt = () => GET(A + "/rig/not_built");

/* ── liveness ─────────────────────────────────────────────────────── */
export async function ping() {
  try { await GET(A + "/health", { text: true }); return true; }
  catch (e) { return false; }
}

/* ══════════════════════════════════════════════════════════════════════
   THE RENDER SERVICE + THE FRAME PACKS  (routes_render.py, M2)

   The room view (room.js) is the only consumer. Everything below is
   best-effort in the same sense as the rig proxy: with the wire harness
   absent the backend answers 503 and the desk keeps working with fidelity 2
   off — the status bar names the missing file and the command that restores
   it (2.4.3), and nothing here retries in a loop.

     GET  /render/status                 service + harness + self-test state
     POST /render/{song}                 start a full render -> {job, sha}
     POST /render/{song}/region          incremental re-render of one span
     GET  /render/job/{id}               progress
     POST /render/job/{id}/cancel        supersede a running render
     GET  /render/rig                    the room view's geometry + tables
     GET  /render/sync/vectors           the golden vectors framesync proves
     GET  /render/sync/budget            the documented latency budget
     GET  /frames/{sha}                  a binary FramePack (deflate)
   ══════════════════════════════════════════════════════════════════════ */
export const renderStatus = () => GET("/render/status");
export const renderRig = () => GET("/render/rig");
export const syncVectors = () => GET("/render/sync/vectors");
export const syncBudget = () => GET("/render/sync/budget");
export const renderJob = (id) => GET("/render/job/" + encodeURIComponent(id));
export const renderCancel = (id) =>
  POST("/render/job/" + encodeURIComponent(id) + "/cancel", {});

export const renderShow = (song, o) =>
  POST("/render/" + encodeURIComponent(song) + qs(o || {}), {});

export const renderRegion = (song, o) =>
  POST("/render/" + encodeURIComponent(song) + "/region" + qs(o || {}), {});

/**
 * One FramePack, as an ArrayBuffer ready for `framepack.decodePack()`.
 *
 * `fetch` un-deflates the body before we see it, so the decoder only has to
 * read the header and point typed arrays at the bytes — no copy, and no
 * per-frame allocation in the draw loop.
 *
 * `o` is {i0, n} or {t0, t1}, plus an optional `layers` (comma-separated).
 * Ship the DMX layers eagerly on load and stream the LED layers by region,
 * playhead-first (RD-architecture 7.2).
 */
export async function frames(showSha, o) {
  const url = "/frames/" + encodeURIComponent(showSha) + qs(o || {});
  const r = await fetch(url);
  if (!r.ok) throw new ApiError(r.status, await r.text(), url);
  return await r.arrayBuffer();
}
