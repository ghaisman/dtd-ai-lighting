/* ══════════════════════════════════════════════════════════════════════
   util.js — leaf helpers.  No state, no fetch, no engine knowledge.
   Nothing in here may know a fixture constant (R9): everything numeric
   about the rig arrives from GET /profile/fixture and travels as data.
   ══════════════════════════════════════════════════════════════════════ */

export const $ = (id) => document.getElementById(id);
export const $$ = (sel, root) => Array.from((root || document).querySelectorAll(sel));

export function el(tag, attrs, kids) {
  const n = document.createElement(tag);
  if (attrs) {
    for (const k in attrs) {
      const v = attrs[k];
      if (v === null || v === undefined || v === false) continue;
      if (k === "class") n.className = v;
      else if (k === "text") n.textContent = v;
      else if (k === "html") n.innerHTML = v;
      else if (k.startsWith("on") && typeof v === "function") n.addEventListener(k.slice(2), v);
      else n.setAttribute(k, v === true ? "" : String(v));
    }
  }
  if (kids) for (const c of [].concat(kids)) {
    if (c === null || c === undefined) continue;
    n.appendChild(typeof c === "string" ? document.createTextNode(c) : c);
  }
  return n;
}

export function clear(node) { while (node && node.firstChild) node.removeChild(node.firstChild); }

export function clamp(v, lo, hi) { return v < lo ? lo : (v > hi ? hi : v); }

/* ── time formatting ──────────────────────────────────────────────── */
const SEC_PER_MIN = 60;
const MS_PER_SEC = 1000;

export function mmss(t) {
  const neg = t < 0;
  t = Math.abs(t || 0);
  const m = Math.floor(t / SEC_PER_MIN);
  const s = t - m * SEC_PER_MIN;
  return (neg ? "-" : "") + String(m).padStart(2, "0") + ":" +
         s.toFixed(3).padStart(6, "0");
}

export function mmssShort(t) {
  t = Math.max(0, t || 0);
  const m = Math.floor(t / SEC_PER_MIN);
  const s = Math.floor(t - m * SEC_PER_MIN);
  return String(m) + ":" + String(s).padStart(2, "0");
}

export function ms(t) { return (t * MS_PER_SEC).toFixed(1) + " ms"; }

export function num(v, places) {
  if (v === null || v === undefined || v === "") return "—";
  const n = Number(v);
  if (!isFinite(n)) return String(v);
  return n.toFixed(places === undefined ? 3 : places);
}

/* ── searching sorted arrays (the whole reason this stays fast) ────── */
export function lowerBound(arr, x) {
  let lo = 0, hi = arr.length;
  while (lo < hi) { const mid = (lo + hi) >> 1; if (arr[mid] < x) lo = mid + 1; else hi = mid; }
  return lo;
}
export function upperBound(arr, x) {
  let lo = 0, hi = arr.length;
  while (lo < hi) { const mid = (lo + hi) >> 1; if (arr[mid] <= x) lo = mid + 1; else hi = mid; }
  return lo;
}
/** Index of the array entry nearest to x, or -1 for an empty array. */
export function nearestIndex(arr, x) {
  if (!arr.length) return -1;
  const i = lowerBound(arr, x);
  if (i <= 0) return 0;
  if (i >= arr.length) return arr.length - 1;
  return (x - arr[i - 1] <= arr[i] - x) ? i - 1 : i;
}

/* ── canvas: size to the device pixel ratio, once per resize ──────── */
export function fitCanvas(cv) {
  const r = cv.getBoundingClientRect();
  const dpr = window.devicePixelRatio || 1;
  const w = Math.max(1, Math.round(r.width * dpr));
  const h = Math.max(1, Math.round(r.height * dpr));
  if (cv.width !== w || cv.height !== h) { cv.width = w; cv.height = h; }
  const ctx = cv.getContext("2d");
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  return { ctx, w: r.width, h: r.height, dpr };
}

export function crisp(v) { return Math.round(v) + 0.5; }

/* ── css custom properties, so JS never restates a colour ─────────── */
const _varCache = new Map();
export function cssVar(name) {
  if (!_varCache.has(name)) {
    _varCache.set(name, getComputedStyle(document.documentElement)
      .getPropertyValue(name).trim() || "#fff");
  }
  return _varCache.get(name);
}
export function rgba(hex, a) {
  const h = hex.replace("#", "");
  const full = h.length === 3 ? h.split("").map((c) => c + c).join("") : h;
  const v = parseInt(full, 16);
  return "rgba(" + ((v >> 16) & 255) + "," + ((v >> 8) & 255) + "," + (v & 255) + "," + a + ")";
}

/* ── scheduling ───────────────────────────────────────────────────── */
export function debounce(fn, wait) {
  let t = null;
  const out = function (...a) {
    if (t) clearTimeout(t);
    t = setTimeout(() => { t = null; fn.apply(null, a); }, wait);
  };
  out.cancel = () => { if (t) clearTimeout(t); t = null; };
  out.flush = (...a) => { if (t) { clearTimeout(t); t = null; } fn.apply(null, a); };
  return out;
}

/** Coalesce many calls into one animation frame. */
export function rafOnce(fn) {
  let pending = false;
  return function () {
    if (pending) return;
    pending = true;
    requestAnimationFrame(() => { pending = false; fn(); });
  };
}

export function escapeHtml(s) {
  return String(s === null || s === undefined ? "" : s)
    .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

/* ── tooltip (one node, moved; never a pop-up window — 4.1) ───────── */
let _tipEl = null;
const TIP_DX = 14, TIP_DY = 18, TIP_PAD = 8;
export function tip(html, ev) {
  if (!_tipEl) _tipEl = $("tooltip");
  if (!_tipEl) return;
  if (!html) { _tipEl.classList.remove("show"); return; }
  _tipEl.innerHTML = html;
  _tipEl.classList.add("show");
  const r = _tipEl.getBoundingClientRect();
  let x = ev.clientX + TIP_DX, y = ev.clientY + TIP_DY;
  if (x + r.width > window.innerWidth - TIP_PAD) x = ev.clientX - r.width - TIP_DX;
  if (y + r.height > window.innerHeight - TIP_PAD) y = ev.clientY - r.height - TIP_DY;
  _tipEl.style.left = Math.max(TIP_PAD, x) + "px";
  _tipEl.style.top = Math.max(TIP_PAD, y) + "px";
}
export function untip() { if (_tipEl) _tipEl.classList.remove("show"); }

/* ── modal (in-place, no window management) ───────────────────────── */
export function modal(title, bodyNodeOrHtml, actions) {
  const box = $("modal"), t = $("modal-title"), b = $("modal-body"), a = $("modal-actions");
  if (!box) return;
  t.textContent = title;
  clear(b);
  if (typeof bodyNodeOrHtml === "string") b.innerHTML = bodyNodeOrHtml;
  else if (bodyNodeOrHtml) b.appendChild(bodyNodeOrHtml);
  clear(a);
  for (const act of (actions || [{ label: "CLOSE" }])) {
    a.appendChild(el("button", {
      text: act.label,
      class: act.kind || "",
      onclick: () => { if (!act.fn || act.fn() !== false) closeModal(); },
    }));
  }
  box.classList.add("show");
}
export function closeModal() { const m = $("modal"); if (m) m.classList.remove("show"); }
export function modalOpen() { const m = $("modal"); return !!(m && m.classList.contains("show")); }
