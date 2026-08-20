# RL — LASER CAPABILITY ENVELOPE (ZQ03251 × 2)

**Purpose.** Ground truth for the from-scratch, note-resolution laser choreography
rebuild. The lasers become the primary visual voice, pinned at 100 % emission.
Everything below is read off the code and the manufacturer channel chart, with
each claim traced to a file. **Author against this document, not against the
manual** — the manual describes the fixture, this describes the fixture *as the
show can actually drive it*.

Sources of truth used:
`dmx/laser.py` (2900 lines, read in full) · `SHOW_ARCHITECTURE.md` §0.1 (the
AUTHORITATIVE manufacturer channel chart) + the laser safety invariants ·
`config.py` laser blocks (l.588-603, l.1115-1189) · `CHOREOGRAPHY.md` §1, §4,
§8.5 · `dmx/show.py` (frame loop / gate / dims) · `dmx/artnet.py` ·
`show/director.py` (casting, dims, timecode dispatch) · `show/timecode.py`
(authored vocabulary) · `show/palettes.py` · `docs/research/RB-laser.md`,
`RB2-laser.md` · `laser_test.py`.

> **There is no `RE-*` ZQ03251 annex.** `docs/research/RE-apc-mk2.md` is the APC
> mini mk2 controller annex. The fixture's channel chart lives **only** in
> `SHOW_ARCHITECTURE.md` §0.1, and the laser research annexes are `RB-laser.md`
> (v4 moments) and `RB2-laser.md` (v4.4 vocabulary). The chart is reproduced
> verbatim in §1.1 below.

---

## 0. STATUS OF THE EVIDENCE — read this before authoring anything

The fixture is a **clone** (WZYBUTA ZQ03251, UKING OEM). **The bench session has
never been run.** Every `*_verified` flag in `config.LASER_PATTERN_TAGS` is
`False`, `LASER_Y_MIN/MAX` are still the conservative guess, and
`LASER_EXTENT_RULE` is still the conservative placeholder.

| Fact | Status | Where |
|---|---|---|
| The 16-channel chart | **Manufacturer manual — authoritative** | SHOW_ARCH §0.1 |
| CH5 select `geo 7` = horizontal line | **FIELD-VERIFIED** (rendered by v2 cues) | laser.py `_EXTENT_LINES` |
| CH5 `edge 51` = fan, `dots 51` = dot field, `geo 158` = wide fan, `geo 127` = unnamed pose shape (RETIRED) | **FIELD-VERIFIED as rendering**, never *identified* | laser.py `_EXTENT_FANLIKE`, RB2 |
| CH5 `geo 71` = circle/cone | **GUESS** (`circle_sel 0.28`, `circle_verified: False`) | config l.1128 |
| CH2 seg-band centres 186 / 232 | **GUESS** (`seg_verified: False`) | config l.1149-1152 |
| CH16 draw manual band = 2-63 | **manual's claim, unconfirmed** (`draw_verified: False`) | config l.1136 |
| CH12 yflip is a clean cut (no intermediate frames) | **ASSUMED** (`yflip_clean: True`, unverified) | config l.1139 |
| Which end of CH14 0-127 is UP | **UNKNOWN.** `LASER_Y_INVERT = False` is a guess | config l.599, SHOW_ARCH §0.1 |
| The safe Y band `[70,127]` | **CONSERVATIVE GUESS**, not measured | config l.597-598 |
| The extent table (`half_span` per rotation) | **CONSERVATIVE PLACEHOLDER** | config l.1171-1176 |
| DMX-signal-loss behaviour (does it free-run into sound-active?) | **NEVER TESTED** — treat the units as if they will free-run; keep them on a switched outlet | laser_test.py header, RB risks |
| CH13 stepping visibility at 40 fps | **UNKNOWN** (`whiptest` unrun) | RB bench list (f) |

**Consequence for the rebuild:** a note-resolution show authored against
*unverified* pattern bytes will be wrong in shape, not unsafe. But it will be
*wrong on every one of thousands of cues*. **Run the `laser_test.py` bench
session (`ycal`, `circle`, `drawtest`, `extent`, `yfliptest`, `whiptest`,
`segtest`, `loss`) before the choreographers author beyond the four
field-verified selects.** That session is the single highest-leverage action
available to this project right now.

---

## 1. THE CHANNEL MAP

### 1.1 The fixture (manufacturer chart, SHOW_ARCHITECTURE §0.1 — authoritative)

16-channel mode (`CHND = CH 16` on the unit's own panel). `laser_l` @ DMX 450
(slots 450-465), `laser_r` @ DMX 470 (slots 470-485), Art-Net universe 0.

| CH | Idx | Function | Manufacturer value map |
|---|---|---|---|
| 1 | 0 | Main switch | `0-9` laser OFF · `10-255` laser ON. **No dimmer, no shutter exists.** |
| 2 | 1 | Colour | `0-69` fixed colours (White Red Blue Pink Cyan Yellow Green) · `70-79` whole-colour flow · `80-89` pattern default colour · `90-94` rainbow-7 · `95-109` 2-seg · `110-129` 3-seg · `130-145` 4-seg · `146-161` 8-seg · `162-209` 16-seg · `210-255` 32-seg (flow speed = CH3) |
| 3 | 2 | Colour flow speed | `0-9` static · `10-127` forward slow→fast · `128-255` **reverse** slow→fast |
| 4 | 3 | Graphics group | `0-63` grp1 geometric · `64-127` grp2 edge-highlight · `128-191` grp3 dots · `192-249` grp4 animation · `250-255` grp5 animation (manual prints a 0-69/64-127 overlap; treat the boundary as 63/64) |
| 5 | 4 | Pattern select | `0-255` within the group CH4 chose |
| 6 | 5 | Built-in dynamics | `0-1` none · `2-235` effect select (speed=CH7, colour=CH2) · `236-245` random geometric · `246-249` random animation · `250-255` random both |
| 7 | 6 | Dynamics speed | `0-1` default · `2-255` slow→fast |
| 8 | 7 | Pattern size | `0-255` manual size |
| 9 | 8 | Auto scaling | `0-15` size sel · `16-55` grow · `56-95` shrink · `96-135` zoom cycle · `136-175` ½ irregular · `176-255` ⅓ irregular |
| 10 | 9 | Rotation (centre) | `0-127` **static angle** · `128-191` CW speed · `192-255` CCW speed |
| 11 | 10 | X-axis flip (vertical) | `0-127` flip position · `128-255` flip speed |
| 12 | 11 | Y-axis flip (horizontal) | `0-127` flip position · `128-255` flip speed |
| 13 | 12 | Horizontal position | `0-127` position · `128-255` auto-move speed |
| 14 | 13 | Vertical position | `0-127` position · `128-255` auto-move speed |
| 15 | 14 | X wave | `0-9` none · `10-255` amplitude+speed, 8 gears of 32 |
| 16 | 15 | Gradual drawing | `0-1` none · `2-63` manual 1 · `64-127` manual 2 · `128-153` auto grow · `154-179` auto shrink · `180-205` auto grow-then-shrink reverse · `206-255` same direction |

Manufacturer warning, reproduced: **do not drive scan-speed fields at max
(scanner damage). Cap all speed-range writes at 220.**

### 1.2 What `dmx/laser.py` actually puts on the wire

Every byte the 15-cue registry can produce. "Exploited" = a byte a shipped cue
writes; everything else is unreachable from a cue today.

| CH | Setter in `ZQ03251Laser` | Byte values ever written | Fraction used | Verdict |
|---|---|---|---|---|
| 1 | `on()` / `strobe()` | **0 or 235** (`ON_VALUE = 235`) | 2 of 256 | Binary by design — there is no analog level. |
| 2 | `color(ch2, flow)` | `5,15,25,35,65` (white/red/blue/pink/green) · `98,104` (2-seg palette) · `102` SEG2 · `153` SEG8 · `186` SEG16 · `232` SEG32 | 11 bytes · **5 of 10 bands** | **UNDER-USED.** See §4.2. |
| 3 | `color(..,flow)` / `_flow_forward()` | `0, 12, 16, 17, 22, 26, 39, 45, 115` | max 115 of 255 · **forward half only** | Reverse band (128-255) **never written** by design (laser.py l.184-197). |
| 4 | `pattern(group, sel)` | `31` (geo) · `95` (edge) · `159` (dots) | 3 of 5 groups | anim1/anim2 (192-255) **contract-banned**, regression-gated `CH4 < 192`. |
| 5 | `pattern(group, sel)` | `7` geo line · `71` geo circle (GUESS) · `158` geo wide fan · `51` edge fan · `51` dots field | **4 distinct bytes** | **MASSIVELY UNDER-USED** — the wheel is unmapped. `geo 127` retired (RB2). |
| 6 | `dynamics()` | **never called by any cue** → always `0` | 0 of 256 | **UNUSED.** Contract-banned. Regression `CH6 ≤ 1`. |
| 7 | `dynamics()` | **never called** → always `0` | 0 | **UNUSED** (banned with CH6). |
| 8 | `size(v)` | `int(v*255)`, extent-capped; observed ≈ `38`…`255` | most of the range | Well used. The one truly continuous channel. |
| 9 | **no setter exists** | always `0` (zeroed by `reset_defaults()`) | 0 of 256 | **UNUSED.** RB: "cue-level CH9 = 0 always". Regression pins `CH9 == 0`. |
| 10 | `rotate_angle()` / `rotate_speed()` | angles `0,7,12,17,31,63` (+ mirror `127-v`) · CW `134,135,139,146,165` · CCW `198,199,203,210,220` | angle band lightly sampled; CCW hard-capped at 220 | Angle band **under-used** — see §5 P8. |
| 11 | `xflip(v)` | **never called by any cue**; band pinned `[0,0]` → always `0` | 0 of 256 | **UNUSED + structurally pinned.** This channel tilts output out of plane (i.e. can aim it down). Leave it at 0. |
| 12 | `yflip(v)` | **`0` or `127` only** (3 call sites) | 2 of 128 | **UNDER-USED.** Intermediate flip positions never explored. |
| 13 | `pos(x, y)` | `int(x*127)` (+ mirror `127-x`); observed ≈ `19`…`114` | most of 0-127 | Well used. Auto-move band never written **by the setter** (see gap G2, §2.4). |
| 14 | `pos(x,y)` / `set_y_raw()` | `70 + round(y*57)` → observed ≈ `96`…`121`; extent floor `102` | **58 of 128 manual values** — and that band is a *guess* | Structurally clamped. Real range unknown until `ycal`. |
| 15 | `wave(v)` | `0`, else `10 + int(v*245)` capped 220 → `24,29,34,39,41,46,220` | ~5 of 8 gears; **top gear (234-255) unreachable** under the 220 cap | Under-used; top gear permanently out of reach. |
| 16 | `draw(v)` | `0`, else `2`…`63` (M6 write-on, 3 call sites) | **manual band 1 only** | **UNDER-USED.** Manual band 2 (64-127) and all four auto bands never written. |

### 1.3 Expressive capability the current 15 cues never touch

Ranked by what a note-resolution show would want most.

1. **CH5 pattern wheel — 4 bytes of a 768-value space (3 legal groups × 256).**
   The single largest untapped resource. Per-note *pattern chopping* is the
   defining primitive of a note-resolution laser show, and we currently own
   **one fan, one line, one dot field, one wide fan**. Unlocking this is a bench
   session, not a code change.
2. **CH2 bands 110-129 (3-seg) and 130-145 (4-seg)** — never written. Between the
   2-seg statement colour and the 8-seg chase lies an entire palette of
   "few large colour blocks" that no cue uses. Also **90-94 rainbow-7** is
   contract-legal at the drop hit but *v2 chooses white*, so it has never
   actually been on the wire; and `FIXED_COLORS` defines **cyan 45** and
   **yellow 55**, which no palette ever selects.
3. **CH2 70-79 whole-colour flow / 80-89 pattern-default colour** — two whole
   colour behaviours, never explored.
4. **CH16 gradual drawing** — only band 2-63, only as a 2-beat write-on, only in
   3 cues. Manual band 2 (64-127) is a second draw law; the auto bands are
   grow / shrink / grow-then-shrink / same-direction reveals. A "draw-on /
   erase-off" grammar is sitting unused.
5. **CH10's static-angle band driven per frame.** Used today only for a handful
   of parked angles. Written per frame it becomes a **phase-lockable rotation** —
   the fixture's own spin bands are *not* (§3.4). This is a free primitive.
6. **CH12 intermediate flip positions** — only the two endpoints are used.
7. **CH15 gears 6-8** — the wave is only ever a shallow texture.
8. **CH11 X-axis flip** — pinned `[0,0]` deliberately. It tilts the fan out of
   plane; that is a *safety* pin, not an oversight. **Leave it.**
9. **CH6/CH7 built-in dynamics, CH9 auto-scaling, CH4 anim groups** — reachable
   in hardware, **contract-banned** and regression-gated. Do not author.

---

## 2. BRIGHTNESS

### 2.1 There is no brightness channel

**CH1 is the only emission control, and it is binary.** `0-9` = off, `10-255` =
on. There is no dimmer channel, no shutter channel, and no intensity band
anywhere in the 16-channel personality. `dmx/laser.py` writes exactly one "on"
value:

```
ON_VALUE = 235                # CH1: 10-255 = on; sit clear of both edges
def on(self, emitting=True):
    self.ch[self.SWITCH] = self.ON_VALUE if (emitting and self.emit_ok) else 0
```

235 is chosen to sit clear of both band edges (a clone whose boundary drifts
still reads "on"). **Raising it to 255 changes nothing** — every value in
10-255 is the same "laser on".

### 2.2 What "pin brightness to 100 %" means at the byte level

Concretely, and completely:

| Condition | Required value | Enforced where |
|---|---|---|
| `CH1` on emitting frames | `235` | `ZQ03251Laser.on()` — already the only on-value |
| `frame.laser_armed` | `True` | Director `arm_lasers(True)`; show file: `{"track":"lasers","action":"arm","params":{"on":true}}` |
| `frame.blackout` | `False` | panic latch clear |
| `frame.dim_lasers` | `1.0` | Director `set_dim("lasers", 1.0)` — the default |
| `frame.grand_master × room_dim` | `≥ 0.05` (use 1.0) | `_MASTER_MIN = 0.05` in laser.py |
| `frame.mode` | `auto`, or a `laser_override` pinned | `DMXShow._resolve_cue` returns `off` in manual with no override |

That is the entire brightness envelope. **The show is already at 100 % whenever
it emits.** "Pinning brightness" is therefore not a level change — it is
(a) guaranteeing the gate stays open, and (b) removing every *apparent*-brightness
modulation the cues currently apply. The apparent-brightness levers, since there
is no real one, are:

| Apparent-brightness lever | Channel | How it changes perceived brightness |
|---|---|---|
| **Gate duty** (`strobe()`) | CH1 | 50 % duty at the gate rate. This is the only real brightness modulation the fixture has. |
| **Pattern size** | CH8 | Same optical power spread over more area → **per-beam** brightness falls as size rises. A small pattern is *brighter per line*. |
| **Colour selection** | CH2 | White fires every diode set; a single fixed colour fires one. **White is the brightest state the fixture has** — which is why `drop_burst`'s hit is white. Segment banks sit between. |
| **Beam count in the pattern** | CH5 | More lines = same power divided further. |
| `dim_lasers` | — | **NOT a dimmer.** See §2.3. |

### 2.3 `dim_lasers` is a threshold, not a fader — important

`dmx/show.py` l.702-709:

```
las.set_gate(armed, blackout, master * dim_lasers)
```

and in the fixture, `set_gate` only compares against `_MASTER_MIN = 0.05`:

```
self.emit_ok = live and m >= _MASTER_MIN
```

So the LASERS fader / `set_dim("lasers", v)` is effectively a **binary switch
with a threshold at 0.05**: any value ≥ 0.05 is full emission, anything below is
full darkness. `0.5` and `1.0` are byte-identical on the wire. The code says so
explicitly ("a laser has no dimmer, so below the emission threshold the beams
gate OFF"). **Choreographers must never author a laser dim expecting a level.**

### 2.4 The safety ceilings are INDEPENDENT of brightness — confirmed

This is the critical confirmation requested. Each ceiling was traced through
both the setter path and `blit()`.

| Safety ceiling | Value | Enforced in setter | Re-asserted at `blit()` | Depends on CH1 / brightness? |
|---|---|---|---|---|
| **Beam gate** — CH1 = 0 unless armed AND not blackout AND master ≥ 0.05 | binary | `on()` / `strobe()` | **YES** — `if not (self.armed and self.emit_ok): out[SWITCH] = 0` | It *is* the brightness path; it can only ever force **darker**. |
| **Y / vertical band** — CH14 ∈ `[LASER_Y_MIN, LASER_Y_MAX]` = `[70,127]`, never the 128-255 auto-move band | 70…127 | `_y_raw()` / `set_y_raw()` | **YES** — `out[POS_Y] = _clampi(out[POS_Y], ylo, yhi)` | **NO.** Pure geometry clamp. Byte-identical at CH1=0 and CH1=235. |
| **X-flip band** — CH11 ∈ `[LASER_XFLIP_MIN, LASER_XFLIP_MAX]` = `[0,0]`, speed mode forbidden | 0…0 | `xflip()` | **YES** — `out[XFLIP] = _clampi(out[XFLIP], xlo, xhi)` | **NO.** |
| **Scan-speed cap** — every speed-range write ≤ `LASER_MAX_SPEED_VAL` | **220, hard** | every speed setter via `_speed_cap()` | **YES** — loop over `SPEED_CHANNELS = (CH3, CH7, CH9, CH10, CH13, CH15)` | **NO.** |
| **CH10 band-aware cap** — the cap bites on the *offset inside the direction band*, never the finished byte | CW 128-191 full; **CCW 192-220 only** | `_cap_rotate()` | **YES** | **NO.** |
| **Strobe ceiling** — CH1 gate rate | `LASER_STROBE_MAX_HZ = 8.0` (config) under a **hard-coded 10 Hz** house rule | `strobe()`: `rate = max(0, min(rate, cap, 10.0))` | n/a (rate, not a byte) | Independent of the on-value; only limits *edges per second*. |
| **EXTENT RULE** — rotated patterns may not reach below the Y floor | table + interim `size ≤ 0.35`, `y ≥ 0.55` | every geometry setter via `_apply_extent()` | **YES** — re-derived from the output bytes | **NO.** |

`_speed_cap()` is written so config can only *lower* it:
`return _clampi(_cfg("LASER_MAX_SPEED_VAL", 220), 0, 220)` — a config typo cannot
raise it past 220. Likewise `strobe()` hard-clamps at 10.0 Hz regardless of
`LASER_STROBE_MAX_HZ`.

**Verdict: pinning emission to 100 % cannot weaken any safety ceiling.** All of
them operate on channels other than CH1, are applied twice (setter + wire), and
are numerically independent of whether the beam is on. `blit()` is the final
gate and re-derives every one of them from the *output* bytes, so even a raw
`las.ch[...] = x` poke cannot escape.

### 2.5 Two real gaps to know about before authoring at note resolution

These are the only places where the structural envelope is thinner than the
prose suggests. Flag them to whoever owns `dmx/laser.py`.

- **G1 — `on()` is not rate-limited. The 10 Hz photosensitivity ceiling lives
  only inside `strobe()`.** A cue that toggles `las.on(True/False)` on a frame
  schedule can produce **20 Hz** (one on-frame, one off-frame at 40 fps) with
  nothing in the fixture, in `blit()`, or in the Director stopping it, and it
  spends **zero** strobe budget. A note-resolution rebuild that hand-rolls
  per-note gating will hit this immediately.
  **Rule for choreographers: every CH1 modulation goes through `strobe()` (or a
  new rate-limited helper), never through per-frame `on()` toggling.**
  Recommended fix: an edge-rate limiter inside `on()` / `blit()` so the ceiling
  is structural on every path, matching how the Y band and the speed cap work.
- **G2 — CH13's auto-move band is prevented by the setter only, not by `blit()`.**
  `blit()` re-clamps CH14 and CH11 into their bands, but CH13 is only in
  `SPEED_CHANNELS`, so a raw poke of `ch[POS_X] = 200` survives as `200` = a
  legal *auto-move speed* value. (This matches SHOW_ARCH invariant 4 as written —
  "CH13(128-255) speed writes clamped ≤ 220" — but it is materially weaker than
  CH14's treatment.) Similarly **CH12 and CH6 are not re-clamped at `blit()`**
  at all. No shipped cue can reach these; a new hand-written primitive could.

---

## 3. TEMPORAL RESOLUTION

### 3.1 The chain, end to end

```
AudioAnalyzer 86 Hz ─► SharedState
                          │
Director thread 100 Hz ───┤ publishes an immutable ShowFrame (snapshot)
  TimecodePlayer.advance() ┘  tick_s = 1/DIRECTOR_FPS = 10 ms
                          │
DMXShow thread  40 Hz ────► reset_defaults → cue.render → blit → ArtNetLink.send
  period = 1/DMX_FPS = 25.0 ms          (one 512-byte ArtDMX packet per universe,
                                         EVERY frame, changed or not)
                          │
UDP unicast ► 192.168.0.101:6454 (Art-Net node)
                          │
DMX512 @ 250 kbaud ───────► 512 slots × 44 µs + break ≈ 22.7 ms per frame
                            slot 450 lands ≈ 19.8 ms into the frame
                          │
Galvo scanner ────────────► pattern redrawn at the fixture's internal scan rate
```

### 3.2 The numbers

| Quantity | Value | Source |
|---|---|---|
| Analyzer rate | ~86 Hz | SHOW_ARCH §0 |
| Director / TimecodePlayer tick | **100 Hz = 10 ms** | `config.DIRECTOR_FPS = 100`; `TimecodePlayer(tick_s = 1/fps)` |
| **DMX frame rate to the lasers** | **`DMX_FPS = 40` → 25.0 ms** | `config.py` l.412; `DMXShow.run()` |
| DMX512 theoretical ceiling (512 slots) | **~44 Hz (22.7 ms)** | 512 × 44 µs + break; config comment |
| Headroom to raise `DMX_FPS` | **~10 %.** 40 → 44 Hz max, and only if the node keeps up | — |
| Art-Net transport | unicast UDP, **unacknowledged**, one 512-byte ArtDMX packet per frame | `dmx/artnet.py` |
| Laser slots' position in the DMX frame | ch450 ≈ **19.8 ms**, ch470 ≈ 20.7 ms, ch485 ≈ 21.4 ms into each frame | 44 µs/slot |
| Lasers vs movers within one frame | movers start at ch300 ≈ 13.2 ms → **lasers are ~6.6 ms later on the wire**, same frame | — |
| `laser_l` vs `laser_r` skew | **~0.9 ms** (20 slots) — effectively simultaneous | — |
| Configured transport lead | `LASER_BEAT_LEAD_S = 0.052` (52 ms) | config l.667 |
| Measured end-to-end laser path | **+72…78 ms** (R1) | config l.660-667, laser.py l.1021-1025 |
| Cue-to-photon quantization | **0–25 ms, mean 12.5 ms** (Director publishes; DMX thread samples asynchronously) | — |

### 3.3 Does the fixture interpolate or ramp?

**No fade engine exists.** There is no pan/tilt-speed channel, no dimmer curve,
no fade time. Every directly-commanded channel (CH1, CH2, CH4, CH5, CH8, CH10's
angle band, CH11/CH12 position bands, CH13, CH14, CH16 manual bands) takes the
new value on the next DMX frame. RB's headline finding stands: **the galvos have
no slew limit** — the lasers can re-aim in one frame, which the movers
(1.4 arc/s hardware, 0.5 arc/s authored) physically cannot.

**Pattern switching (CH4/CH5) is the one unmeasured case.** The scanner is
mid-draw when the new byte arrives; the plausible behaviours are (a) finish the
current scan frame, then draw the new pattern (one internal scan period of
latency, est. 20-50 ms), or (b) tear mid-frame. **This has never been measured on
these clones.** The house rule that statement changes hide behind a 1-beat dark
gap (`CHOREOGRAPHY` §4) exists *precisely* because of this unknown. For a
note-resolution show that wants sub-beat pattern chops, **this is a bench item,
not an assumption** — it belongs in the same session as `yfliptest`.

### 3.4 Fixture-internal generators cannot be phase-locked — a hard limit

Six channels do not command a *state*; they command the *rate of a free-running
internal generator*. Nothing in the DMX personality can reset their phase:

| Channel | Generator | Phase-lockable to a note? |
|---|---|---|
| CH3 colour flow | colour travels along the pattern | **NO** |
| CH6/CH7 built-in dynamics | fixture's own show | **NO** (also banned) |
| CH9 auto scaling | grow / shrink / zoom cycle | **NO** (also banned) |
| CH10 **128-255** CW/CCW spin | continuous rotation | **NO** |
| CH11/CH12 **128-255** flip speed | continuous flip | **NO** (also forbidden) |
| CH13/CH14 **128-255** auto-move | fixture pans the pattern | **NO** (also forbidden) |
| CH15 X wave | amplitude+speed gears | **NO** |
| CH16 **128-255** auto draw | grow/shrink reveals | **NO** |

**Rule: anything that must land on a note must be driven by the show, per DMX
frame, using only the directly-commanded bands.** In practice that means
CH1, CH2, CH4, CH5, CH8, CH10's **0-127 angle band**, CH12's 0-127 position band,
CH13, CH14, and CH16's 2-127 manual bands. Everything else is texture.

### 3.5 The smallest musically-meaningful event

The floor is **one DMX frame = 25.0 ms**, with ±12.5 ms of quantization jitter
around any authored instant (mitigated for scheduled accents by the 52 ms lead).
But 25 ms is not *reliable*: Art-Net is unacknowledged UDP over Wi-Fi, and a
single dropped datagram erases a one-frame event completely.

**Authoring floors:**

| Event length | Frames @40 fps | Verdict |
|---|---|---|
| ≥ 100 ms | ≥ 4 | **Fully reliable.** Survives one lost packet with margin. Author freely. |
| 75 ms | 3 | **Reliable.** |
| 50 ms | 2 | **The floor.** Lands, but one lost packet halves it. Use for stabs, not sustained chops. |
| 25 ms | 1 | **DO NOT AUTHOR.** Jitter is 50 % of the event; one lost packet erases it entirely. |

### 3.6 Note-value table

**90 BPM** — beat 666.7 ms · bar 2666.7 ms · 8-bar phrase 21.33 s
**150 BPM** — beat 400.0 ms · bar 1600.0 ms · 8-bar phrase 12.80 s

| Note | 90 BPM (ms) | frames | verdict | 150 BPM (ms) | frames | verdict |
|---|---|---|---|---|---|---|
| 1/1 (bar) | 2666.7 | 106.7 | ✔ | 1600.0 | 64.0 | ✔ |
| 1/2 | 1333.3 | 53.3 | ✔ | 800.0 | 32.0 | ✔ |
| 1/4 | 666.7 | 26.7 | ✔ | 400.0 | 16.0 | ✔ |
| 1/4 T | 444.4 | 17.8 | ✔ | 266.7 | 10.7 | ✔ |
| 1/8 | 333.3 | 13.3 | ✔ | 200.0 | 8.0 | ✔ |
| 1/8 T | 222.2 | 8.9 | ✔ | 133.3 | 5.3 | ✔ |
| **1/16** | **166.7** | **6.7** | **✔ safe grid** | **100.0** | **4.0** | **✔ safe grid** |
| 1/16 T | 111.1 | 4.4 | ✔ | 66.7 | 2.7 | ⚠ marginal |
| **1/32** | **83.3** | **3.3** | **✔ chop limit** | **50.0** | **2.0** | **⚠ chop limit** |
| 1/32 T | 55.6 | 2.2 | ⚠ marginal | 33.3 | 1.3 | ✖ |
| 1/64 | 41.7 | 1.7 | ✖ | 25.0 | 1.0 | ✖ |

**Headline answers.**
- **The reliable authoring grid is the 1/16 at both tempos** (6.7 frames @90, 4.0 @150).
- **The absolute chop limit is the 1/32** — comfortable at 90 BPM (3.3 frames),
  marginal at 150 BPM (exactly 2 frames).
- **The 1/64 is not authorable at either tempo.** Do not write it.
- **Triplet 1/16s are fine at 90 BPM and marginal at 150 BPM.**

### 3.7 The gate-strobe ceiling in note terms

`strobe()` runs at 50 % duty and is capped at `LASER_STROBE_MAX_HZ = 8.0` under a
hard-coded 10 Hz house rule.

| Rate | Period | On-time | 90 BPM equivalent | 150 BPM equivalent |
|---|---|---|---|---|
| 8 Hz (config cap) | 125 ms | 62.5 ms | between 1/16 and 1/16T | between 1/16 and 1/8T |
| 10 Hz (hard ceiling) | 100 ms | 50 ms | ≈ 1/16 T | **exactly 1/16** |

**A sustained 16th-note CH1 chop at 150 BPM is exactly 10 Hz — the hard
photosensitivity ceiling — and is therefore refused by the current config cap of
8 Hz.** Sustained 16th chopping at 150 BPM is *not available* through the
sanctioned path. Author 1/8 chops, or size/pattern chops (§5 P1/P2) which have no
rate ceiling at all. **Do not route around this with per-frame `on()` calls
(gap G1).**

---

## 4. PATTERN / COLOUR / MOTION INVENTORY — raw vs exploited

### 4.1 Patterns (CH4 group + CH5 select)

| Group | CH4 band | CH4 byte written | Raw capability | Exploited today | Unused |
|---|---|---|---|---|---|
| grp1 geometric | 0-63 | `31` | 256 selects | **3**: `7` line (verified) · `158` wide fan (verified) · `71` circle (**GUESS**) | 253 selects. `127` verified-rendered but RETIRED as a carrier. |
| grp2 edge-highlight | 64-127 | `95` | 256 selects | **1**: `51` fan (verified) | 255 selects |
| grp3 dots | 128-191 | `159` | 256 selects | **1**: `51` field (verified) | 255 selects. `dot_grid_sel` and `dot_scatter_sel` both ship on 51 — dot_scan and matrix_pop currently wear the **same** field. |
| grp4 animation | 192-249 | — | 256 selects | **0 — BANNED** | all |
| grp5 animation | 250-255 | — | 256 selects | **0 — BANNED** | all |

**Total: 4 distinct pattern bytes exploited out of a 768-value legal space.**

### 4.2 Colours (CH2)

| CH2 band | Meaning | Exploited | Bytes written |
|---|---|---|---|
| 0-69 | 7 fixed colours | **partly** (5 of 7) | white `5`, red `15`, blue `25`, pink `35`, green `65`. **cyan `45` and yellow `55` are defined in `FIXED_COLORS` but no palette selects them.** |
| 70-79 | whole-colour flow | **NO** | — |
| 80-89 | pattern default colour | **NO** | — |
| 90-94 | rainbow-7 | **NO** (contract: drop-hit only; v2 chooses white, so never actually on the wire) | — |
| 95-109 | 2-segment | **yes** | `98` warm, `102` SEG2, `104` cool |
| 110-129 | 3-segment | **NO** | — |
| 130-145 | 4-segment | **NO** | — |
| 146-161 | 8-segment | **yes** | `153` (mirror_cross phrase-B, drop burst) |
| 162-209 | 16-segment | **yes** | `186` (**GUESS**) — gradient_line A, gradient burst |
| 210-255 | 32-segment | **yes** | `232` (**GUESS**) — gradient_line B, size ≥ 0.7 only |

### 4.3 Colour flow (CH3)

| Band | Exploited | Bytes |
|---|---|---|
| 0-9 static | yes | `0` |
| 10-127 forward | yes, **lower half only** | `12,16,17,22,26,39,45,115` (max 115 of 127) |
| 128-255 reverse | **NO — structurally avoided.** `_flow_forward()` exists so a ramp cannot cross into the reverse half by accident. `color()` would still permit a raw 128-220 write. | — |

Flow tiering by section (RB2, normative): 0.06-0.14 groove/deep (bytes 17-26),
0.25-0.30 peak (39-45), 0.90 burst only (115).

### 4.4 Rotation (CH10)

| Band | Raw | Exploited | Notes |
|---|---|---|---|
| 0-127 static angle (0-180°) | 128 angles | **6**: `0, 7, 12, 17, 31, 63` (+ mirror complements) | Under-used. Per-frame writes here are the **phase-lockable** rotation primitive. |
| 128-191 CW spin | 64 rates | `134,135,139,146,165` | Cap `220` ⇒ **full 0-63 offset available**. |
| 192-255 CCW spin | 64 rates | `198,199,203,210,220` | Cap `220` ⇒ **offset 0-28 only** (`_cap_rotate`: `span = clamp(220-192,0,63) = 28`). |

**Hard asymmetry (RB finding a):** a mirrored counter-rotating pair is
speed-symmetric **only up to `rotate_speed ≈ 0.44`**. Above that the left unit
keeps accelerating and the right one clamps. `drop_burst`'s 0.6 is already
asymmetric (invisible inside a strobe burst); `scissor` uses 0.12 for exactly
this reason.

Contract ceilings: continuous rotation **≤ 0.30** everywhere, **≤ 0.6** in
`drop_burst`'s burst only, **≤ 0.15** for the scissor hero phrase.

### 4.5 Zoom / scaling

| Channel | Raw | Exploited |
|---|---|---|
| CH8 manual size | 0-255, continuous | **YES** — the primary continuous parameter. Extent-capped. |
| CH9 auto scaling (grow / shrink / zoom cycle / irregular) | 6 modes | **NEVER.** No setter exists; regression pins `CH9 == 0`. RB: perpetual size pumping reads as toy. |

### 4.6 Scan-speed fields

Every channel whose upper range is a speed is capped at 220 in `SPEED_CHANNELS =
(CH3, CH7, CH9, CH10, CH13, CH15)`, in the setter **and** at `blit()`.

| Channel | Cap effect |
|---|---|
| CH3 | forward band tops at 127 anyway; cap never binds |
| CH7 | unused |
| CH9 | pinned 0 |
| CH10 | band-aware: CW unaffected, **CCW loses offsets 29-63** |
| CH13 | 220 is *inside* the auto-move band, so the cap does not enforce manual mode (gap G2) |
| CH15 | `wave(1.0)` would be 255 → **clamped to 220**, so the top gear (234-255) is unreachable |

### 4.7 Strobe

| Aspect | Value |
|---|---|
| Mechanism | CH1 on/off gating — the fixture has no strobe channel |
| Duty | 50 % (`emit = self._sphase < 0.5`) |
| Config cap | `LASER_STROBE_MAX_HZ = 8.0` |
| Hard ceiling | **10 Hz**, hard-coded, config can only lower |
| Phase | **integrated** from timestamps, not `(now × hz) % 1` — a BPM wobble bends the gate instead of teleporting its phase; a gap > 1 s re-anchors ON |
| Budget | every wanted gate walks `_strobe_grant()` → operator STROBE-RATE × profile cap × Director `strobe_budget_left` × local per-song meter. Soft stop: a grant already made this bar finishes its bar. |
| Where used | `beat_step` last-bar quarter gate · `matrix_pop` last-bar gate · `drop_burst` burst bar 1 (8 Hz) · `build_spin` M4 triple pop (6 Hz) · busk `strobe_gate` (9 Hz → capped to 8) |
| **Not covered** | per-frame `on()` toggling — **gap G1** |

### 4.8 Position, flip, wave, draw

| Channel | Raw | Exploited |
|---|---|---|
| CH13 X | 0-127 position (auto-move 128-255 forbidden) | full manual band used, ≈ 19-114 |
| CH14 Y | 0-127 position (auto-move forbidden) | **only 70-127** (58 values) and that band is unmeasured; extent floor raises to ≥ 102 for rotated unmeasured patterns |
| CH11 X-flip | 0-127 position + 128-255 speed | **pinned to 0.** Safety. |
| CH12 Y-flip | 0-127 position + 128-255 speed | **2 values** (`0`, `127`) |
| CH15 wave | 8 gears | ~5 gears, `24-46` texture + `220` at the drop hit |
| CH16 draw | 2-63 man1, 64-127 man2, 4 auto bands | **manual band 1 only**, `2-63`, 3 call sites |

---

## 5. NEW PRIMITIVES — what a note-resolution show can be built from

Each primitive names its channels, its cost, and its constraints. **P** = works
today on verified bytes. **B** = needs the bench session first. **N** = needs new
code in `dmx/laser.py`.

| # | Primitive | Channels | Status | Min event | Constraints / hazards |
|---|---|---|---|---|---|
| **P1** | **Pattern chop** — swap the drawn shape on a note | CH4 + CH5 | **B** | 2 frames (50 ms) | Only 4 verified selects today (§4.1) — a per-note chop needs the wheel mapped. **Mid-scan glitch is UNMEASURED** (§3.3). **Chopping between extent classes jumps size and height**: a chop from `edge 51` (fanlike) to `geo 7` (LINE) while rotated past dev 0.12 snaps CH8 to ≤ 0.35 and raises CH14 to ≥ 102 in the same frame. **Rule: chop only inside one extent class, or park the rotation flat first.** |
| **P2** | **Size stab / aperture pop** | CH8 | **P** | 2 frames | The cheapest per-note event in the whole envelope: 255 steps, no glitch risk, no budget, no rate ceiling. Extent-capped (the cap can *lower* an authored stab). Already proven in `beat_step` (+18 %, 0.30 s decay). **This should be the workhorse of a note-resolution show.** |
| **P3** | **Blackout stab / gate chop** | CH1 | **P** | 2 frames dark | Sustained rate **≤ 8 Hz** (config) / **10 Hz** hard. Must go through `strobe()` — **never per-frame `on()`** (gap G1). All other channels keep their state through a blackout, so the pattern returns *identically* — a blackout stab is free and instant. |
| **P4** | **Colour stab** | CH2 | **P** | 2 frames | Instant, no motion, no extent interaction, no budget. **White (`5`) is the brightest state the fixture has** — a white stab is a genuine intensity accent. CH2 jumps are *jumps*, never fades (§5 impossible list). Crossing from a fixed colour into a segment band changes the colour *count*, not just the hue. Rainbow-7 (90-94) is contract-restricted to the drop hit. |
| **P5** | **X jump-cut / step ladder** | CH13 | **P** | 2 frames | Instant galvo reposition, no slew, no cost. Mirror makes L/R converge for free. Proven in M9 stairs and `dot_scan`'s peak tier. Per-note *steps* (not sweeps) are safe at 1/16 at both tempos. |
| **P6** | **X sweep / whip** | CH13 per frame | **P** | ≥ 1 beat | Full 0→1 travel over one beat = **8 bytes/frame @150 BPM**, ~5 @90 BPM. RB flagged possible visible stair-stepping; `whiptest` is **unrun**. Until measured: cap travel at ≤ 0.4 span per beat, or take ≥ 1 bar for full travel. Currently gated by ONE-FAST-VOICE + the DUTY ledger. |
| **P7** | **Y flyover / sheet lift** | CH14 per frame | **P** (range **B**) | ≥ 1 beat | Only **58 bytes** of travel inside the current safe band, and that band is a guess. Full-band sweep over one beat = 3.6 bytes/frame @150 BPM — smooth. The *felt* range of any sheet/flyover gesture is entirely determined by `ycal`. |
| **P8** | **Software rotation sweep** (phase-lockable) | CH10 **0-127 angle band**, per frame | **P** | ≥ 1 bar for smooth | **The unlock.** The fixture's spin bands cannot be phase-locked (§3.4); the angle band written per frame can. 127 steps over 180°. Smooth at ≥ 1 bar per half-turn; a one-beat rotate will stair-step (~11°/frame @150 BPM). **The extent rule recomputes `dev` every frame, so the size cap MOVES during the sweep** — author size for the *worst* dev in the sweep or the pattern will visibly pump. Mirror makes L/R counter-sweep. |
| **P9** | **Continuous spin** (texture only) | CH10 128-220 | **P** | n/a | **Not phase-lockable — cannot land on a note.** L/R speed-symmetric only ≤ 0.44. Contract: ≤ 0.30, ≤ 0.6 in drop burst, ≤ 0.15 scissor hero. Counts as worst-case `dev = 1.0` in the extent rule, so it forces the *smallest* size cap of any rotation state. |
| **P10** | **Y-flip jump cut** | CH12 (`0` ↔ `127`) | **B** | 2 frames | Zero motion, zero budget, instant L/R mirror of the held pattern. The cheapest "something changed" event available. **Cleanliness unverified** (`yflip_clean` is an assumption). |
| **P11** | **Write-on / erase reveal** | CH16 manual bands | **B** | ≥ 2 beats | Only band 1 (`2-63`) is used; band 2 (`64-127`) is a second, unexplored draw law. The **auto** bands are internal generators — not note-lockable. Interaction with rotation is unmeasured. |
| **P12** | **Mirrored / opposed pairing** | mirror flag (CH13, CH10) | **P** | free | The right unit's `mirror=True` inverts X position, rotation angle *and* rotation direction inside the setters. Every symmetric two-unit look costs one set of writes. See §6 for genuine independence. |
| **P13** | **Call-and-response / independent L-R** | all, per unit | **N** | 2 frames | **No cue does this today** — every cue writes identical values to both units. Needs an indexed loop; see §6. |
| **P14** | **Beam-count change** | — | **IMPOSSIBLE as a parameter** | — | See below. |
| **P15** | **Speed ramp** (flow / wave / spin) | CH3, CH15, CH10 spin | **P** | ≥ 1 bar | All three are internal generators: the *rate* ramps, the *phase* does not follow. Use as a build texture, never as a hit. CH3 ramps must go through `_flow_forward()` or a naive `20+190x` ramp flips into reverse at x = 0.57. |

### 5.1 Recommended primitive stack for a note-resolution show

Given the envelope, the events that actually land on notes, ranked by
reliability per unit of authoring effort:

1. **P2 size stabs** — unlimited rate, 255 steps, no glitch, no budget.
2. **P4 colour stabs** — instant, and white is a real brightness accent.
3. **P5 X jump-cuts** — instant galvo, mirrored for free.
4. **P10 yflip cuts** — free variety, once verified.
5. **P3 blackout stabs** — punctuation; rate-limited, budget-metered.
6. **P1 pattern chops** — the biggest expressive win, **blocked on the bench session**.
7. **P8 software angle sweeps** — the only phase-lockable rotation.

### 5.2 WHAT THE HARDWARE CANNOT DO — do not author these

| Impossible | Why |
|---|---|
| **Brightness / intensity ramps, fades, dips** | No dimmer, no shutter, no intensity band. CH1 is binary. The only brightness modulations are gate duty, size, colour choice and beam count. |
| **Beam-count as a parameter** ("3 beams → 8 beams") | No channel controls beam count. The only approximation is switching CH5 to a pattern that happens to have a different line count — which requires a bench-mapped wheel and is a *pattern change*, not a count change. CH2's segment banks change the number of **colour segments**, not beams. |
| **Per-beam control inside one fan** (a chase running along the beams) | No per-beam addressing exists. RB's honest approximation is the whole-fan 8-step X ladder (M9), read as "beam stairs", ≤ 1 bar. |
| **Colour fades / crossfades** | CH2 is a set of discrete bands. Any colour change is a jump. |
| **Phase-locked rotation, wave, colour flow, auto-draw, auto-scale** | All are free-running internal generators with no phase reset (§3.4). |
| **Events shorter than 25 ms; anything at 1/64** | One DMX frame; jitter is 50 % of the event; one lost UDP packet erases it. |
| **Sustained CH1 gating above 10 Hz** | Photosensitivity house rule, hard-coded. (Currently only enforced on the `strobe()` path — gap G1.) |
| **Sustained 16th-note gate chops at 150 BPM** | That is exactly 10 Hz — at the hard ceiling and above the 8 Hz config cap. Use size/pattern chops instead. |
| **Traveling ripple deformation of a line** | CH15 is 8 fixed gears, not addressable. |
| **Multi-plane sheet stacks** | One plane per unit; we own exactly two. |
| **ILDA graphics, text, logos, vector content** | No vector input path exists on a DMX pattern laser. |
| **Audience scanning / any output below the Y band** | User policy; structurally clamped at CH14 in the setter **and** at `blit()`. |
| **CH13/CH14 auto-move, CH11/CH12 flip-speed bands** | Safety-forbidden. |
| **anim1/anim2 clipart groups, CH6/CH7 dynamics, CH9 auto-scaling** | Contract-banned, regression-gated. "The fixture's own show is the definition of toy." |
| **A large pattern rotated toward vertical at low Y** | The EXTENT RULE will silently shrink it and/or raise it. See §5.3. |
| **Independent per-unit arm or dim** | `laser_armed` and `dim_lasers` are single scalars covering both units. |
| **Different patterns on L and R** | Possible in principle (§6) but **no code path exists today**. |

### 5.3 The EXTENT RULE — the constraint choreographers will hit most

The CH14 clamp holds the pattern **centre** in band. A large pattern rotated
toward vertical reaches *below* its centre. `extent_apply()` closes that gap in
every setter **and** at `blit()`. Two regimes:

- **Parked-flat exemption.** If rotation deviation-from-horizontal `dev ≤ 0.12`
  **and** the byte is in the angle band (< 128), the pattern passes untouched.
  Note `rotate_angle(0.06)` → `dev ≈ 0.110` (just inside);
  **`rotate_angle(0.10)` → `dev ≈ 0.189` — already outside the exemption.**
- **Verified / bench-tagged patterns** (`geo 127`, `geo 158`, `edge 51`,
  `dots 51`, plus anything tagged in `LASER_PATTERN_TAGS`) ride the proportional
  table: `size_cap = y_norm / half_span(dev)`.
- **Everything else — including the LINE `geo 7`, and every unmapped select —**
  takes the interim caps: **`size ≤ 0.35` AND CH14 raised to `y ≥ 0.55`
  (byte ≥ 102)**. Raising is the safe direction, so the fixture *raises* rather
  than refusing the frame.

`half_span(dev)` from `config.LASER_EXTENT_RULE` (placeholder):

| dev ≤ | half_span | meaning |
|---|---|---|
| 0.15 | 0.05 | near-horizontal |
| 0.35 | 0.25 | shallow diagonal |
| 0.65 | 0.40 | steep diagonal (~45°) |
| 1.01 | 0.50 | vertical, **or any continuous spin (worst case dev = 1.0)** |

Worked consequences the choreographers must internalise:

| Authored | Result |
|---|---|
| spinning `edge 51` fan at y 0.65, size 0.90 | `cap = 0.65/0.50 = 1.30` → no cap. Fine. |
| spinning `edge 51` fan at y 0.40, size 0.90 | `cap = 0.80` → **size silently reduced to 0.80** |
| spinning `edge 51` fan at y 0.25, size 0.90 | `cap = 0.50` → **size reduced to 0.50** |
| any **line** at `rotate_angle 0.25` (45°), size 0.60, y 0.40 | **size → 0.35 AND y → 0.55**. This is exactly what `pillars` documents. |
| an **unmapped** CH5 select rotated at all | interim caps apply — so newly bench-mapped patterns must be **tagged** or they will render small and high |
| a **software angle sweep** through vertical (P8) | the cap tightens as `dev` rises → the pattern **pumps in size** unless authored for worst-case dev |

The cap never crushes below `LASER_EXTENT_MIN_SIZE = 0.08` — a zero-scan dot
concentrates power (the "hot beam" RB bans outright).

---

## 6. THE TWO-FIXTURE QUESTION

### 6.1 How they are addressed

```python
DMX_LASERS = [            # (name, universe, addr, mirror)
    ("laser_l", 0, 450, False),
    ("laser_r", 0, 470, True),
]
LASER_CHANNELS = 16
```

- Both on **Art-Net universe 0**, the same universe as the movers (300-395) and
  the middle heads (400-443). One 512-byte ArtDMX packet carries all of it.
- `laser_l` owns slots **450-465**, `laser_r` owns **470-485**. Slots **466-469
  are an unused gap** (4 channels of spare address space).
- Each unit is a separate `ZQ03251Laser` instance with its **own 16-byte `ch[]`
  array**, blitted into disjoint slot ranges:
  `buf[addr-1 : addr-1+16] = bytes(out)`, with `end = min(start+16, len(buf))`
  so a bad patch address can never grow the universe or change packet length.

### 6.2 Can they be driven fully independently?

**At the hardware and fixture-class level: YES, completely.** Disjoint slots,
independent state, independent `blit()`, independent extent evaluation, ~0.9 ms
apart on the DMX wire (effectively simultaneous).

**At the cue level: NO — no cue does it.** Every one of the 15 cues writes
identical values to both units:

```python
for las in _lasers(ctx):
    las.color(...); las.pattern(...); las.size(...); las.pos(...)
```

Symmetry comes *entirely* from `mirror=True` on the right unit, applied **inside
the setters**:

| Setter | Mirror behaviour |
|---|---|
| `pos(x, y)` | `xr = 127 - xr` — X inverted; **Y is NOT mirrored** |
| `rotate_angle(v)` | `raw = 127 - raw` — angle mirrored |
| `rotate_speed(v, ccw)` | `ccw = not ccw` — **direction flipped**, so a pair counter-rotates by construction |
| everything else (CH2, CH4, CH5, CH8, CH12, CH14, CH15, CH16, CH1) | **identical on both units** |

### 6.3 What tight left/right interplay requires

| Interaction | Available today? | What it needs |
|---|---|---|
| **Mirroring** (converge/diverge, crossings, opposed angles, counter-rotation) | **YES, free** — one set of writes | nothing |
| **Offsets** (R lags L by a beat; R holds while L moves) | **NO** | An indexed loop and per-unit state |
| **Call-and-response** (L stabs on 1&3, R on 2&4) | **NO** | Same |
| **Different pattern / colour L vs R** | **NO** | Same |
| **One dark, one lit** | **NO** (only the whole pair) | Same |
| **Independent dim or arm** | **IMPOSSIBLE without new plumbing** | `dim_lasers` and `laser_armed` are single scalars in `ShowFrame`; `DIM_SURFACES = ("movers","lasers","ceiling")` has one laser entry |

**The minimal enabling change** (a few lines, zero safety impact) is a per-unit
accessor in `dmx/laser.py`:

```python
def _lr(ctx):
    """(left, right) or (None, None) — per-unit authoring for L/R interplay."""
    ls = _lasers(ctx)
    return (ls[0] if ls else None, ls[1] if len(ls) > 1 else None)
```

**The trap authors must be warned about: `mirror` is applied inside the setters,
so per-unit authoring still happens in MIRROR SPACE.** Calling
`right.pos(0.20, y)` puts CH13 at `127 - 25 = 102`, i.e. visually **x ≈ 0.80**.
Two clean options, pick one and document it in the choreography grammar:

- **(a) Keep `mirror=True`** and author the right unit in mirror space —
  symmetric looks stay free, asymmetric ones need a mental flip. Cheapest.
- **(b) Set `mirror=False` on both** in `DMX_LASERS` and author every look
  explicitly, adding a helper for symmetric cases. Costs a rewrite of all 15
  cues' symmetry assumptions; buys unambiguous per-unit authoring. **For a
  from-scratch note-resolution rebuild this is the honest choice**, since almost
  every cue will be written new anyway.

Whichever is chosen, note that `mirror` does **not** invert Y — a flyover or
sheet lift is already in unison on both units, which is correct.

### 6.4 How the Director drives the pair (context for the rebuild)

- **Casting.** `ShowFrame.laser_cue` = `self._hero_cue or _ring(cast_ring(spec.lasers), spec.laser_phrases, phrase_count, "off")`. Ring contents are Director *policy* (`Look` specs in `director.py` l.530-600), not safety.
- **Resolution.** `DMXShow._resolve_cue(frame)`: `off` if no frame / blackout / not armed; else `frame.laser_override` if pinned; else `off` in manual mode; else `frame.laser_cue`. An unknown name resolves to `off` with a once-only warning.
- **Instancing.** One long-lived instance per cue name, `enter()` called on switch. `render_cue()` wraps `cue.render()` so a raising cue renders **dark**, warms the one-fast-voice watcher, and commits the DUTY ledger.
- **Frame order.** movers render → laser cue renders → busk overlay → `finalize()` (movers) → `blit()` (all) → one Art-Net packet per universe. This ordering is what makes mover `snap` flags visible to the laser cue in the same frame (the ONE-FAST-VOICE mechanism).
- **From a timecode show file**, the laser track offers exactly three actions:
  `cue` (→ `set_laser_override`), `dim` (→ `set_dim("lasers")`), `arm`
  (→ `arm_lasers`). **There is no per-note laser action.** Note-level control
  today reaches the lasers only via the moment vocabulary (§6.5) or by the
  active cue's own internal accent scheduling.

### 6.5 Moment names the laser layer actually consumes

`MOMENT_BARS` publishes many names; `dmx/laser.py` reads only these:

| Moment | Consumed by | Effect |
|---|---|---|
| `laser_statement` | `LaserCue._overlay` | 1 beat dark, then +15 % size for 2 beats |
| `room_wave` | `_overlay` | +15 % size in bar 2 of the moment |
| `unison_hit` | `_overlay` | +12 % size for 1 beat |
| `re_hit` | `_overlay` | +15 % size for 1 beat |
| `scissor_hero` | `ScissorPhrase` | activates the hero blades |
| `fan_wipe` | `_busk_flyover` (module-level) | one 1-beat flyover over **any** active cue |
| `gasp` | `_overlay` | **DEAD CODE** — the Director never publishes it (deviation #27); the gasp is delivered by `grand_master == 0` |

**Published but NOT consumed by the lasers:** `beam_whip`, `triple_pop`,
`scissor_arm`, `sheet_drop`, `pillars`, `laser_dark`, `white_pop`,
`strobe_chase`, `crowd_dip`, `heartbeat`, `spotlight`, `call_response`.
Authoring `moment.fire beam_whip` in a show file **does nothing to the lasers
today**. If the rebuild wants an authorable per-note laser vocabulary, this is
the cheapest place to add it — the transport, the lead, the quantization and the
budget metering already exist.

---

## 7. THE DIM REQUEST

### 7.1 How per-surface dims work today

Three surfaces have a Director dim: `DIM_SURFACES = ("movers", "lasers", "ceiling")`.
**The triangle does not** (see §7.4).

**Path.** `POST /show/dim/{surface}/{v}` → `dispatch_command{"set_dim"}` →
`Director.set_dim(surface, v)` → `self._dims[key] = clamp(v, BUSK_DIM_MIN,
BUSK_DIM_MAX)` → published every tick as `ShowFrame.dim_movers /
dim_lasers / dim_ceiling`. APC faders `0x30/0x31/0x32` and the timecode `dim`
action land in the same place.

**Gate:** `set_dim()` returns `False` immediately unless `BUSK_ENABLED` (config:
`True`). With busk off, an authored dim is **refused** and logged as a miss with
a hint.

**Folding, per surface:**

| Surface | Where the dim folds in | Effect |
|---|---|---|
| **Movers** | `dmx/show.py`: `h.finalize(dt, master = grand_master × dim_movers, blackout)` → `fixtures.py`: `ch[DIMMER] = int(ch[DIMMER] * clip01(master))` | **True multiplicative attenuation of the dimmer byte.** Applied to the finished frame, after the slew clamp, before `blit()`. |
| **Ceiling** | `soundserver.py _apply_output_gain`: `wled.set_output_gain(master × ceil_dim, blackout)` → `set_pixels`: `flat = (flat * master).astype(uint8)` | **True multiplicative attenuation of every pixel**, applied at the wire. |
| **Lasers** | `dmx/show.py`: `las.set_gate(armed, blackout, master × dim_lasers)` | **NOT a level.** A threshold at 0.05 — full on or full off (§2.3). |

`grand_master` itself already carries `room_dim` (`grand_master = operator_master
× room_dim`), so ceremonies/trenches/gasps multiply on top. Panic (`blackout`)
zeroes everything outright and beats all of it.

### 7.2 The correct mechanism for a show file to hold surfaces at 25 %

`dim` is a **STATE** action (`_A(("level",), (), True)`) on the `movers`,
`lasers` and `ceiling` tracks. State cues are re-asserted after a late lock or
any seek (`state_cues_at(pos)` → the latest cue ≤ position per `key`), and are
handed back to `1.0` by `timecode_release_pins()` when the show ends. That is
exactly the "hold for the whole duration" semantic. Two cues at bar 0:

```json
{"at": {"bar": 0, "beat16": 0}, "label": "movers held at 25%",
 "track": "movers", "action": "dim", "params": {"level": 0.25}},
{"at": {"bar": 0, "beat16": 0}, "label": "ceiling held at 25%",
 "track": "ceiling", "action": "dim", "params": {"level": 0.25}}
```

This pattern is already in production use — `docs/shows/inzo_angst.timecode.json`
authors `movers`/`ceiling` dims at 0.0, 0.35, 0.4 and 1.0 across the show.

Requirements: `BUSK_ENABLED = True` (it is), and the show must not also be
holding `strips_dark` (which zeroes `dim_ceiling`) or running a jam solo (which
multiplies `dim_ceiling`/`dim_lasers` by `JAM_SOLO_DIM = 0.3`). **Movers have
neither a dark carrier nor solo scaling, so `dim_movers` is purely the authored
value.**

### 7.3 Does an authored dim survive drops and slams? — YES

`self._dims[key]` has exactly **one writer**: `Director.set_dim()`. Nothing in
the drop path, the slam path, `_fire_slam`, the ceremony machinery, look changes,
palette changes or song changes touches it. Verified by exhaustive grep of
`_dims[` in `show/director.py`.

| Event | Effect on an authored 0.25 |
|---|---|
| drop / slam / burst / sustain / tail | **survives unchanged** — the drop renders at 25 % of its full brightness |
| ceremony trench, gasp, `room_dim` | multiplies **on top** (dim × room_dim × master) |
| look / palette / program / cue changes | no effect |
| late lock / seek / re-seed | **re-asserted** to the authored value (state cue) |
| panic / blackout | overridden to 0 — panic always wins |
| busk `strips_dark` / `lasers_dark` held | that surface forced to 0 while held (movers have no such carrier) |
| jam solo active | lasers and ceiling ×0.3; movers untouched |
| show end | `timecode_release_pins` → back to 1.0 |

So an authored dim is a **hard ceiling on the whole show, drops included**.

### 7.4 The triangle gap — the triangle has NO authorable dim

| | movers | ceiling | lasers | **triangle** |
|---|---|---|---|---|
| Director `set_dim` surface | ✔ | ✔ | ✔ (threshold) | **✖** |
| `ShowFrame` field | `dim_movers` | `dim_ceiling` | `dim_lasers` | **none** |
| Timecode track action | `movers.dim` | `ceiling.dim` | `lasers.dim` | **none — the `triangle` track offers only `moment`** |
| REST route | `/show/dim/movers/{v}` | `/show/dim/ceiling/{v}` | `/show/dim/lasers/{v}` | `/show/triangle_dim/{v}` — **EffectRunner, not the Director** |
| Config default | — | — | — | `TRIANGLE_DIM_DEFAULT = 1.0` |

The triangle dim is a **runtime-only operator level** owned by
`EffectRunner._triangle_dim`, applied as
`triangle.wled.set_output_gain(master * self._triangle_dim, blackout)` — the same
multiplicative gate the ceiling uses, but reached by a different route and
**deliberately not persisted**.

Three ways to hold the triangle at 25 % today, none of them per-show:

1. `config.TRIANGLE_DIM_DEFAULT = 0.25` — applies to **every** show, all night.
2. `POST /show/triangle_dim/0.25` before the show — manual, and nothing restores it.
3. The dashboard TRI slider.

**To make it authorable (recommended, ~15 lines):** add `"dim"` to
`TRACK_ACTIONS["triangle"]`, add `"triangle"` to `DIM_SURFACES` and a
`dim_triangle` field to `ShowFrame`, and have `_apply_output_gain` use
`master * dim_triangle * self._triangle_dim` (keeping the operator slider as a
second multiplier so nothing regresses). It then inherits state re-assertion,
release-on-end and the busk gate for free.

### 7.5 THE TWO MECHANISMS — the user's decision

#### Mechanism A — HARD CEILING (multiplicative). Exists today, zero new code.

`output = authored × dim`. `dim = 0.25` means nothing on that surface can ever
exceed 25 % of full for the show's duration.

- **How:** two `dim` state cues at bar 0 (§7.2), plus one of the triangle
  workarounds in §7.4.
- **Pros:** ships today; identical to how the grand master behaves, so the
  mental model is already in the room; survives drops/slams by construction;
  automatically released at show end; already regression-tested
  (`test_show_sim.py` group 4760-4780, `test_busk.py` 595-607).
- **Cons:** the drop *slam* also renders at 25 %. The lasers get nothing from it
  (threshold, not a fader). Relative dynamics are preserved but absolute impact
  is uniformly reduced.
- **Best when:** the intent is "the lasers are the voice; everything else is
  background wash, all night, including the drops."

#### Mechanism B — FLOOR / HEADROOM. Does not exist. Needs new code on all three surfaces.

`output = floor + (1 - floor) × authored`. `floor = 0.25` means nothing renders
*below* 25 %, and the choreography can still push all the way to 100 % — so a
drop slam still slams.

What it would take, per surface:

| Surface | Change | Hazard |
|---|---|---|
| **Movers** | New `floor` arg on `MovingHead.finalize()` / `MidMovingHead.finalize()`: `d = ch[DIMMER]/255; out = 0 if d <= dark_eps else (floor + (1-floor)*d) * master` | **A naive floor breaks the DARK-MOVE RULE.** `CHOREOGRAPHY` §1 requires dimmer ≤ 0.05 for any fast/snap move; a 0.25 floor would light every dark-snap and every trench. The `d <= dark_eps` exemption is mandatory. Must also stay **under** `MH_APRON_DIM_MAX = 0.4` and the two-band `_band_enforce` forced-dark region — those are eye-safety caps and a floor must never lift them. |
| **Ceiling** | Cannot be a pixel-level floor: `max(pixel, 64)` turns every black pixel grey and destroys every gradient, every dark-punctuation effect and the whole depth axis. Needs a per-program brightness scalar — **which does not exist**; LED programs write pixels directly. | Substantial new surface area in `effects/`. |
| **Triangle** | Same as ceiling, plus the missing dim plumbing from §7.4. | Same. |
| **Lasers** | **Meaningless** — no dimmer. Only a gate. | — |

- **Pros:** the drop still lands at full; the surfaces sit back during grooves and
  step forward on hits — musically the more expressive answer.
- **Cons:** new code on three surfaces; a genuine safety interaction on the movers
  (dark-move rule + apron cap); a genuine aesthetic problem on the LEDs (black
  pixels); needs new regression coverage; nothing exists to build on.
- **Best when:** the intent is "keep the room quiet **between** the moments, but
  do not soften the moments themselves."

**Recommendation if the answer is not obvious:** ship **A** now (it is two JSON
lines per show) and treat **B** as a scoped follow-up limited to the **movers
only** — the movers are where the drop-impact loss actually hurts, the fix is one
argument on `finalize()`, and the LED floor problem does not have a clean answer
anyway.

---

## 8. AUTHORING QUICK REFERENCE

### 8.1 The byte formulas (what your 0..1 becomes on the wire)

| API call | CH | Byte |
|---|---|---|
| `on(True)` | 1 | `235` (gated) |
| `on(False)` / gated off | 1 | `0` |
| `color(c, f)` | 2, 3 | `c` raw (0-255); `f` clamped 0-220 |
| `_flow_forward(v)` | 3 | `round(10 + 117·v)` → 10…127 |
| `pattern("geo"\|"edge"\|"dots", s)` | 4, 5 | `31`\|`95`\|`159`; `int(s·255)` |
| `size(v)` | 8 | `int(v·255)`, then extent-capped |
| `rotate_angle(v)` | 10 | `int(v·127)`; mirror → `127 - that` |
| `rotate_speed(v, ccw)` | 10 | `128 + int(v·63)` CW / `192 + min(int(v·63), 28)` CCW; mirror flips `ccw` |
| `yflip(v)` | 12 | `int(v·127)` |
| `pos(x, y)` | 13, 14 | `int(x·127)` (mirror → `127-`); `70 + round(y·57)` |
| `wave(v)` | 15 | `0` if v ≤ 0, else `min(10 + int(v·245), 220)` |
| `draw(v)` | 16 | `v` raw, 0-255 (cues use 2-63 only) |
| `strobe(hz, now)` | 1 | gate at `min(hz, LASER_STROBE_MAX_HZ, 10.0)`, 50 % duty, integrated phase |

### 8.2 Hard limits, one screen

```
CH1        binary: 0 or 235. No dimmer. No shutter. No intensity.
Gate       CH1 = 0 unless armed AND not blackout AND master×dim >= 0.05.
           Re-asserted at blit(). reset_defaults() parks at 0.
CH14       clamped to [70, 127] (config, UNCALIBRATED GUESS).
           Auto-move 128-255 never written. Re-clamped at blit().
CH11       clamped to [0, 0]. Speed mode forbidden. Re-clamped at blit().
Speed      every speed-range write <= 220 (HARD; config may only lower).
           CH10 caps the OFFSET inside its direction band, never the byte.
           => CW spin full range; CCW spin only offsets 0-28 (v <= 0.44).
Strobe     CH1 gating <= LASER_STROBE_MAX_HZ (8.0) under a hard 10 Hz.
           50% duty. Only enforced inside strobe() -- see gap G1.
Extent     rotated patterns: verified/tagged -> size <= y_norm/half_span(dev);
           everything else (incl. the LINE) -> size <= 0.35 AND y >= 0.55.
           Never crushed below 0.08. Enforced in setters AND at blit().
Groups     CH4 < 192 always (anim clipart banned). CH6 <= 1. CH9 == 0.
Frame      25.0 ms. Min authorable event 50 ms (2 frames). 1/64 never.
Rotation   contract: continuous <= 0.30; <= 0.6 drop burst only; <= 0.15 scissor.
Colour     rainbow-7 (90-94) drop-hit only. Segment banks 8/16/32 licensed in
           gradient_line / mirror_cross phrase-B / drop_burst burst only,
           <= 2 gradient cues per ring, ONE-MOVING-DIMENSION.
```

### 8.3 Bench session — the blocking prerequisite

Run `python laser_test.py` (soundserver stopped, QLC+ closed) and execute, in
order: `ycal` · `loss` · `circle` · `segtest` · `drawtest` · `extent` ·
`yfliptest` · `whiptest` · `carrier` · `tags`. Paste the `tags` output into
`config.LASER_PATTERN_TAGS` / `LASER_EXTENT_RULE` / `LASER_Y_*`.

Add to that session, for the note-resolution rebuild specifically:

1. **Full CH5 sweep per group** — walk 0-255 in `geo`, `edge`, `dots`, name and
   tag every distinct shape. This is what unlocks P1 pattern chopping.
2. **Pattern-switch glitch test** — alternate two CH5 bytes at 1/16, 1/8 and 1/4
   and observe whether the switch tears mid-scan. This is the one unknown that
   decides whether per-note pattern chopping is a primitive or a mistake.
3. **CH1 gate legibility at 2, 3 and 4 frames** — confirm the 50 ms floor.
4. **CH13 / CH14 / CH10-angle stepping visibility** at 40 fps — decides the
   travel budgets for P6, P7 and P8.
