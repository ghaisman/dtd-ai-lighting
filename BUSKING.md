# BUSKING — the manual-performance contract (v4)

**Status: build contract.** Annexes: docs/research/RE-apc-mk2.md (protocol,
verified — its tables are normative) and RF-buskui.md (layout + grammar —
normative). Same authority model as SONGBRAIN.md; deviations recorded in
SHOW_ARCHITECTURE.md §11.

Doctrine: busking is an OVERRIDE LAYER over the Director through the SAME
authority path the dashboard uses — one dispatch function, one published state,
two mirrored surfaces (browser BUSK mode + APC mini mk2). No pad can violate a
structural safety gate; PANIC never binds to the APC; ARM keeps its two-step
everywhere.

## 1. Server work (RF's ranked list — build order is dependency order)

1. **WS multi-drain**: replace the one-message-per-frame WS read with a
   drain-all-pending loop per tick (prereq for browser busking; the in-process
   APC bridge bypasses it by construction).
2. **dispatch_command extraction**: the WS if/elif chain becomes
   `dispatch_command(data) -> reply|None`; WS, REST adapters and the APC bridge
   all call it.
3. **Momentaries**: WS `momentary {name, on}` + REST /show/flash/{name}/{0|1}
   with a server-side dead-man (auto-release 500 ms after last keepalive;
   clients ping at 5 Hz while held). Carries: STROBE, BLACKOUT-hold, BLINDER
   (all-white), GASP-safe (1-beat dark, beat-quantized), SWEEP-L, SWEEP-R,
   CANOPY-hold, APRON-hold (only when calibrated+enabled). All strobe-class
   momentaries meter through _strobe_grant; hold-only, never latchable.
4. **Drop sequences**: /show/drop/{1..8} + `manual_drop {seq}`: seq 1 = the
   default arc path; 2–5 = the CHOREOGRAPHY §8.3 arcs (A/B/C/D/E order); 6 =
   BIG DROP alias; 7–8 reserved (dark pads until authored). Fired outside a
   drop = full drop path with that arc; during sustain = SWITCH to that arc.
5. **/show/led/{program|auto}** + `set_led_override` + led_program/led_active
   already published — verify parity with mover/laser override grammar.
6. **/show/moment/{name}**: phrase-quantized one-shots (existing vocabulary +
   RB laser moments: beam_whip, triple_pop, scissor_arm, sheet_drop, pillars,
   laser_dark).
7. **/show/pose/{name|auto}**: held pose layered under the running program's
   intensity (WALL/FAN/FAN_TIGHT/CROSS/CROWN/FOCUS/SKY/APRON-when-available).
8. **/show/dim/{movers|lasers|ceiling}/{v}**: per-surface dims folded into
   finalize()/gain paths exactly like grand master (multiplicative, panic wins).
9. **/show/strobe_rate/{v}** (≤ structural caps, scales gesture rates not caps)
   and **/show/speed/{v}** (motion_scale multiplier 0.25–2.0; lit-motion
   ceilings untouched).
10. **busk block** in show_state(): {active per row, latched[], held[], bank,
    midi_connected} — the single LED/pad truth for BOTH surfaces. Build BEFORE
    wiring APC rows r1/r2/r7/r8 (split-brain risk, RE risk 5).
11. **APC bridge** per RE (thread, port matching with MIDIIN2 exclusion,
    shadow-diffed LEDs, fader idle-flush, ARM two-step in-bridge, momentary
    release synthesis on unplug, phase-1 endpoint gating).

## 2. Dashboard (RF wireframes are normative)

Two modes, one page: [SHOW|BUSK] tab (TAB key, ?mode=busk, localStorage).
Persistent SAFETY RAIL in both modes (AUTO/MANUAL · MASTER · ARM 2-step ·
PANIC biggest-fixed-corner · blackout banner). SHOW mode = hero NOW PLAYING +
conductor/tempo/health panels + collapsed drawers (ceiling FX grid, legacy
scenes, debug). BUSK mode = the 8×8 grid EXACTLY mirroring the APC rows/colors
(RE R1) + right rail (giant BIG DROP, hold-momentaries, tall faders per RE R3).
Flash-vs-latch grammar: TAP = latch/pin (existing grammar), HOLD ≥150 ms =
momentary (pointerdown/up + dead-man keepalive), r1 + right-rail momentaries
are HOLD-ONLY; pending = blink (existing 900 ms reconcile); AUTO-chosen = solid
no pin. CRT aesthetic preserved.

## 3. Safety invariants (additions)

- Momentary dead-man server-side; disconnect (WS close or MIDI unplug) releases
  all held momentaries immediately.
- ARM: two-step on every surface (bridge implements its own window; dashboard
  keeps its own; Director may gain an optional arm_confirm handshake later —
  record decision in §11).
- PANIC: dashboard/keyboard/REST only. RESUME never re-arms (unchanged).
- Strobe-class momentaries and drop sequences spend the same budgets as auto.
- APRON momentary refuses when the zone is uncalibrated/disabled.

## 4. Verification

tests/test_apc_bridge.py (lift the 27-assertion prototype; house style, no
pytest) + sim additions: momentary dead-man expiry, held-release-on-disconnect,
budget-metered flash strobes, drop-seq endpoints fire the right arcs, busk
block reflects every override source (WS, REST, MIDI) identically. Dashboard
structural checks per house pattern. Hardware bench = RE's checklist (user +
APC tomorrow); orientation flip is one line (pad_note()).
