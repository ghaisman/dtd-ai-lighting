# RE — APC mini mk2 (verified protocol + bridge architecture)

Verified against Akai's canonical Communication Protocol PDF v1.0, cross-checked
vs tstriker/akai-apc-mini-mk2 (JS) and Mugen protocol docs; MIDI stack proven in
the venv; 27-assertion FakeMidiPort bridge prototype passing (scratchpad
bridge_proto.py — lift it). Full sources in the original report (git log).

## Proven environment facts
- mido 1.3.3 + python-rtmidi 1.5.8 INSTALLED in .venv, import + enumeration
  proven headless. Only `winmm` API compiled: **virtual ports IMPOSSIBLE**
  (NotImplementedError proven) → FakeMidiPort seam is the test path.
- Hot-plug: WinMM has NO callbacks; `get_ports()` re-queries fresh every call →
  poll every 2 s; unplug detected via send OSError AND port vanishing (both).
- RtMidi appends the port index to names (`"... 0"`) → **substring match only**.
- The APC exposes a second USB port named `MIDIIN2/MIDIOUT2 (...)` — EXCLUDE it.
- WinMM opens are exclusive per process — log failure + publish midi_connected.

## Pad grid (bottom-left origin — vendor diagram + JS lib agree; Mugen wrong)
`note = row_from_bottom * 8 + col_from_left`; bench test #2 tomorrow settles it —
keep mapping behind one `pad_note(row, col)` function.

| RF row | Function | Notes | Row color (velocity) |
|---|---|---|---|
| r8 top | DROP SEQ 1–8 | 0x38–0x3F | red 5 |
| r7 | MOMENTS | 0x30–0x37 | white 3 |
| r6 | MOVER PROGRAM | 0x28–0x2F | amber 96 |
| r5 | LASER CUE | 0x20–0x27 | cyan 37 |
| r4 | LED PROGRAM | 0x18–0x1F | phosphor 28 (#4CFF88 ≈ CRT #2dff7f) |
| r3 | PALETTE | 0x10–0x17 | per-palette swatch |
| r2 | POSE/ZONE | 0x08–0x0F | violet 48 |
| r1 bottom | FLASH (hold-only) | 0x00–0x07 | red 5 |

Buttons: track row 0x64–0x6B = MODE·ARM·TAP·SRC·TRI·RESUME·RESEARCH·PAGE;
scene column 0x70–0x77 = banks A–H; SHIFT 0x7A (modifier only, NO LED).
**PANIC gets NO APC binding at all** (RF safety rail only).
Faders CC 0x30–0x38 (48–56), ch 0, 0–127 absolute: MOVERS·LASERS·CEILING·
TRIANGLE·STROBE-RATE·SPEED·NIGHT-ARC·spare·**GRAND MASTER (56)**.

## LED protocol
RGB pads: MIDI CHANNEL selects behavior — ch0-6 = solid 10/25/50/65/75/90/100%
(**0x96 = 100%**, the classic "channel 7" gotcha), ch7-10 = pulse 1/16..1/2,
ch11-15 = blink 1/24..1/2. Track/scene buttons: always 0x90, velocity 0=off
1=on 2=blink. RGB SysEx `F0 47 7F 4F 24 len2 spans... F7` (8 B/span, MSB=v>>7,
LSB=v&0x7F; whole grid = one 16-byte span) — optional nice-to-have.
State grammar → wire: available = ch0 (10%) row color; AUTO-running = 0x96
solid; latched override = 0x9D blink 1/8; pending(≤900 ms echo) = 0x9B blink
1/24; held momentary = 0x99 pulse 1/4; unavailable = dark.
**Shadow-diff LED writes** (undiffed 30 Hz repaint = 2400 msg/s; diffed ≈ 12 B/s).
Optional: send 24 ppqn MIDI clock from the beat grid so blinks land on-beat.

## Bridge architecture (non-negotiables)
1. Extract the WS if/elif chain (soundserver make_app) into
   `dispatch_command(data: dict)`; WS loop AND bridge both call it. The bridge
   NEVER touches director.* directly — same authority path as the browser.
2. ApcBridgeThread = SongLockThread's structural twin (daemon, Event stop,
   fails soft: no device/no rtmidi/no director ⇒ show unchanged). Constructed
   in make_app's lifespan (dispatch_command/show_state/director in scope).
3. Loop: 60 Hz tick — reconnect probe 2 s when down; drain ALL input; fader
   throttle 100 ms (MASTER_MIN_MS) with idle-flush of final value (MIDI has no
   release event); LED render diffed at 20 Hz from show_state()/busk block ONLY
   (never local state — split-brain risk); OSError ⇒ disconnect, invalidate
   shadow, re-probe.
4. **ARM TWO-STEP IN THE BRIDGE (safety-critical):** Director.arm_lasers(True)
   arms INSTANTLY — the 3 s confirm window is dashboard-side only. The bridge
   re-implements it: press → blink + 3000 ms window → second press arms; expiry
   → dark. Disarm always one press. Never bind arm to a single press.
5. Momentaries: on disconnect, synthesize release for every held pad — in
   ADDITION to the server-side dead-man (Director-side, non-negotiable).
6. Phase-1 lights ONLY endpoints that exist; the 8×8 semantic map is FROZEN
   now — pads may light up later, never move.
Config: APC_ENABLED, APC_PORT_NAME="APC mini mk2", APC_TICK_HZ=60,
APC_LED_HZ=20, APC_FADER_MIN_MS=100, APC_RESCAN_S=2.0, APC_ARM_CONFIRM_MS=3000.

## Bench checklist (tomorrow, 5 min)
get_ports names → bottom-left pad note (orientation!) → `96 00 05` solid red →
`90 64 02` track blink → fader CC sweep → device inquiry → LEDs without intro
message → unplug/reconnect clean.

## Addendum — RGB SysEx cross-verification (5 independent sources, unanimous)

- 0x24 frame layout confirmed verbatim; padStart != padEnd lights an INCLUSIVE
  RUN of pads from one 8-byte group; max 32 pad-groups per SysEx message
  (practical device buffer limit, both major libs enforce it).
- Split is 7-bit MSB/LSB on a 0-255 value (v>>7 / v&0x7F); hardware honors only
  bit 0 of the MSB. Never use an 8-bit >>8/&0xFF split (a known-buggy module
  only survives it by clamping to 0-127 = half brightness).
- **Release events: the device sends REAL Note Off (0x80)** — handle 0x80 AND
  vel-0 note-on both as release (mido may normalize either way).
- **Blink-state gotcha:** a pad currently on a blink/pulse channel (>6) IGNORES
  RGB SysEx until reset via Note-On vel 0 on that pad first. The LED shadow
  must track behavior-channel state and emit the reset before any SysEx recolor.
- **Force Session mode on connect:** send F0 47 7F 4F 62 00 01 00 F7 — in Note
  (0x01)/Drum (0x02) modes the pad note mapping changes entirely.
- 0x60 intro NOT required for LEDs; use it only to elicit the 0x61 reply with
  the 9 current fader positions; the reply's declared length field is WRONG in
  the spec (says 4, carries 9) — parse bytes[7..15] positionally.
