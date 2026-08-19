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

## 5. JAM MAP v2 (user-ordered remap, 2026-08-19 — REPLACES the §1/RE frozen map)

The user unfroze the 8x8 by direct order. New semantic map (rows top r8 → bottom
r1; columns 1-6 = functions, columns 7-8 = COLOR SCHEMES spanning r3-r8 — 12
slots: 11 palettes + AUTO; rows r1-r2 span all 8 columns):

| Row | Function (cols 1-6) |
|---|---|
| r8 top | WLED STRIPS: led programs/gestures — depth_wave, beat_bloom, white-pop (tap), strobe_wall (HOLD), strips-dark (HOLD), AUTO |
| r7 | STROBE OPTIONS: chase A (tap-latch block), spatial front/floor (HOLD), all-12 unison (HOLD), ceiling wall (HOLD), laser gate (HOLD), full-room bar (HOLD) — all budget-metered |
| r6 | MIDDLE 4 MOVERS: per-fixture pads mid1-4 (TAP = quantized flash, HOLD = solo-hold) + floor-line flash + floor-solo toggle |
| r5 | BOOTH MOVERS 1-4 (per-fixture, same tap/hold grammar) |
| r4 | BOOTH MOVERS 5-8 (per-fixture) |
| r3 | LASERS: whip (tap), gradient-line (latch), fan-wipe (tap), dots-scan (latch), laser-dark (HOLD), AUTO |
| r2 | MOMENTS (full 8): BIG DROP, gasp-safe, room_wave, sheet_drop, crowd-dip (apron), scissor-arm, unison_hit, jam-clear |
| r1 bottom | **JAM ROW** (full 8): the semi-auto instrument — see 5.1 |

Per-fixture pad grammar: TAP = a beat-quantized flash pop on THAT head (current
palette, white on downbeats), HOLD = solo-hold it lit while the show dims 0.3
around it. Safety unchanged: strobe-class = hold-only + budget; PANIC/ARM rules
unchanged; the dashboard BUSK grid mirrors this map exactly (same source table).

### 5.1 JAM MODE — the semi-auto instrument

The jam row is played like a drum: each pad is an IMPACT ALTITUDE, 1 (subtle)
→ 8 (full room). The operator plays RHYTHM + DYNAMICS; the system orchestrates
WHAT fires:

- Every tap is quantized to the nearest 16th on the live grid and dispatched by
  a JamConductor in the Director: altitude → an orchestration drawn from the
  current look/energy/phrase context (alt 1-2: single-head/strip texture
  accents; 3-4: pod/row gestures; 5-6: line-wide accents + laser pop; 7: room
  unison hit; 8: mini-slam — one-bar drop-grade accent, budget-priced).
  Variety ring ensures consecutive same-altitude taps orchestrate differently.
- HOLD = the altitude's sustained form (wash/held pose/strobe-chase per
  altitude, dead-man rules apply).
- **JAM ECHO (the semi-auto):** if the tap pattern repeats for ≥2 bars
  (inter-tap intervals matching within ±80 ms after quantization), the
  conductor LOCKS the loop and keeps playing it — quantized, orchestration
  auto-varied per phrase — until a new pattern is taught, jam-clear (r2 col8)
  is hit, or a drop envelope takes the room (echo yields to drops, resumes
  after RESOLVE). Jam pads pulse on-beat while an echo runs (LED feedback).
- Jam taps NEVER violate budgets/safety (altitude 7-8 spend from the same
  meters as auto); a starved budget degrades the altitude, never silences it.

### 5.2 Regression
Map-parity tests regenerate from the ONE table (apc/mapping.py stays the
source; dashboard mirrors). Jam: quantization ±½ frame at 124+174 BPM, echo
lock/teach/clear/yield-to-drop, altitude orchestration table renders on every
look, budget respect at alt 7-8, per-fixture flash quantization, solo-hold dims
the rest, LED pulse-on-echo.
