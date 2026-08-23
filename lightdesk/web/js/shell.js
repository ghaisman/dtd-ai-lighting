/* ══════════════════════════════════════════════════════════════════════
   shell.js — the UX2 chrome: anchored popovers, the desk menu, the stage
   sheet, and the command palette.  docs/design/UX2.md §3.1, §5.

   THE ONE RULE THIS FILE EXISTS TO KEEP: there are no floating windows.

     * a POPOVER is anchored to the control that opened it, is dismissed by
       Esc or an outside click, and is only ever used for a control you set
       and forget (snap, stems, audio delay, the track menu).
     * a SHEET takes over the STAGE.  The command bar and the status line
       stay live above and below it, the transport keeps running, and Esc
       puts the timeline back exactly where it was.  It is a state of the
       work surface, not a window on top of it (§9.5 E5: zero floating
       windows in the product).

   The sheet is `#modal`, which util.modal() already drives — so every
   modal any other builder's module already opens becomes a stage sheet
   with no change on their side.

   Nothing here fetches (2.3) and nothing here knows a fixture number (R9).
   ══════════════════════════════════════════════════════════════════════ */

import { $, el, clear, modal, closeModal, modalOpen } from "./util.js";

const POP_GAP = 6;
const POP_EDGE = 8;

let openPop = null;

/* ── popovers ─────────────────────────────────────────────────────── */

/** Show the popover with `id`, anchored under `anchor`.  Returns it. */
export function showPop(id, anchor) {
  const p = $(id);
  if (!p) return null;
  if (openPop === p) { closePops(); return null; }
  closePops();
  p.hidden = false;
  place(p, anchor);
  openPop = p;
  if (anchor) anchor.setAttribute("aria-expanded", "true");
  p.dataset.anchor = anchor && anchor.id ? anchor.id : "";
  setTimeout(() => {
    window.addEventListener("pointerdown", outside, true);
    window.addEventListener("keydown", escKey, true);
  }, 0);
  return p;
}

export function closePops() {
  if (!openPop) return;
  openPop.hidden = true;
  const a = openPop.dataset.anchor ? $(openPop.dataset.anchor) : null;
  if (a) a.setAttribute("aria-expanded", "false");
  openPop = null;
  window.removeEventListener("pointerdown", outside, true);
  window.removeEventListener("keydown", escKey, true);
}

export function popOpen() { return !!openPop; }

function outside(e) {
  if (!openPop) return;
  if (openPop.contains(e.target)) return;
  const a = openPop.dataset.anchor ? $(openPop.dataset.anchor) : null;
  if (a && a.contains(e.target)) return;
  closePops();
}

function escKey(e) {
  if (e.key === "Escape") { e.stopPropagation(); closePops(); }
}

function place(p, anchor) {
  p.style.left = "0px";
  p.style.top = "0px";
  const r = anchor ? anchor.getBoundingClientRect()
                   : { left: POP_EDGE, bottom: POP_EDGE, right: POP_EDGE, top: POP_EDGE };
  const b = p.getBoundingClientRect();
  let x = r.left;
  if (x + b.width > window.innerWidth - POP_EDGE) x = window.innerWidth - b.width - POP_EDGE;
  let y = r.bottom + POP_GAP;
  if (y + b.height > window.innerHeight - POP_EDGE) y = r.top - b.height - POP_GAP;
  p.style.left = Math.max(POP_EDGE, x) + "px";
  p.style.top = Math.max(POP_EDGE, y) + "px";
}

/**
 * The desk menu (and the track menu's action list).  `items` is a list of
 *   {label, kbd, fn, kind}  or  {head: "GROUP"}  or  {sep: true}
 * A menu is a popover: anchored, dismissed by Esc, never a window.
 */
export function menu(anchor, items, id) {
  const host = $(id || "pop-menu");
  if (!host) return;
  clear(host);
  for (const it of items) {
    if (!it) continue;
    if (it.sep) { host.appendChild(el("div", { class: "pop-sep" })); continue; }
    if (it.head) { host.appendChild(el("div", { class: "pop-head", text: it.head })); continue; }
    host.appendChild(el("button", {
      class: "menu-item" + (it.kind ? " " + it.kind : ""),
      onclick: () => { closePops(); if (it.fn) it.fn(); },
    }, [
      el("span", { text: it.label }),
      it.kbd ? el("kbd", { text: it.kbd }) : null,
    ]));
  }
  showPop(id || "pop-menu", anchor);
}

/* ── the stage sheet ──────────────────────────────────────────────── */

/** Open a sheet over the stage.  `body` is a node; `actions` as util.modal. */
export function sheet(title, body, actions) {
  closePops();
  modal(title, body, actions || [{ label: "Close" }]);
}

export function closeSheet() { closeModal(); }
export function sheetOpen() { return modalOpen(); }

/* ── the command palette (§5.3) ───────────────────────────────────── */

let registry = [];

/**
 * Register the searchable surface.  Every desk-menu item, every show and
 * every check row is registered here, which is what makes Ctrl+K the
 * universal <= 2-keystroke route to anything in the UX2 §5 table.
 * `provider` is called at open time so shows and check rows are current.
 */
export function registerCommands(provider) { registry.push(provider); }

export function openPalette() {
  const all = [];
  for (const p of registry) {
    try { for (const c of (p() || [])) if (c && c.label) all.push(c); }
    catch (e) { /* a provider never stops the palette */ }
  }
  const input = el("input", {
    class: "cmdk-input", type: "text", placeholder: "Type to find anything…",
  });
  const list = el("div", { class: "cmdk-list" });
  let shown = [];
  let cursor = 0;

  const paint = () => {
    const q = input.value.trim().toLowerCase();
    shown = all.filter((c) => !q
      || (c.label + " " + (c.group || "") + " " + (c.hint || "")).toLowerCase().indexOf(q) >= 0)
      .slice(0, PALETTE_MAX);
    if (cursor >= shown.length) cursor = Math.max(0, shown.length - 1);
    clear(list);
    if (!shown.length) {
      list.appendChild(el("div", { class: "cmdk-empty", text: "nothing matches “" + input.value + "”" }));
      return;
    }
    shown.forEach((c, i) => {
      list.appendChild(el("button", {
        class: "cmdk-row" + (i === cursor ? " on" : ""),
        onclick: () => { closeSheet(); if (c.run) c.run(); },
      }, [
        el("span", { text: c.label }),
        el("span", { class: "g", text: c.group || "" }),
        c.kbd ? el("span", { class: "k", text: c.kbd }) : null,
      ]));
    });
  };

  input.addEventListener("input", paint);
  input.addEventListener("keydown", (e) => {
    if (e.key === "ArrowDown") { e.preventDefault(); cursor = Math.min(cursor + 1, shown.length - 1); paint(); }
    else if (e.key === "ArrowUp") { e.preventDefault(); cursor = Math.max(cursor - 1, 0); paint(); }
    else if (e.key === "Enter") {
      e.preventDefault();
      const c = shown[cursor];
      if (c) { closeSheet(); if (c.run) c.run(); }
    }
  });

  paint();
  sheet("Go to anything", el("div", {}, [input, list]), [{ label: "Close" }]);
  setTimeout(() => input.focus(), 0);
}
const PALETTE_MAX = 200;
