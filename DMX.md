# DMX / Art-Net moving-head show

Coordinates the moving heads and the two lasers as an EDM light show, running
inside `soundserver.py` alongside the LED effects and reading the same analyzed
audio. There are two ways to drive them:

* **the cue list** (this file) — scenes you trigger by hand, which modulate
  themselves from the **robust** audio signals (build_intensity, section, band
  energy, the pulse follower, BeatClock only when confident) — not `is_beat`,
  which is still unreliable;
* **the show director** (`show/director.py`) — one brain that picks the look,
  the palette, the mover program and the laser cue from musical structure.
  That is the normal way to run a gig: see **[SHOW.md](SHOW.md)** for the
  operator manual and **[SHOW_ARCHITECTURE.md](SHOW_ARCHITECTURE.md)** for the
  design contract.

Since v3 the heads and lasers also consume a **timeline**: when SongBrain
recognises the track, the Director publishes a countdown to the next drop and a
ceremony level, and the programs and cues here strip layers, converge and go
dark on that clock instead of only reacting. Nothing in this file changes when
that layer is absent — `bars_to_drop < 0` leaves every ceremony branch cold and
the rig renders exactly as documented below. Where to read what:

| Question | Document |
|---|---|
| what the room *does* before a drop, per surface | [CHOREOGRAPHY.md §7](CHOREOGRAPHY.md) — the v3 anticipation grammar |
| what the operator sees and how to cap it | [SHOW.md §5](SHOW.md) — NOW PLAYING, lock states, ceremony levels, genre profiles |
| the contract and the gates | [SONGBRAIN.md](SONGBRAIN.md) §3, and SHOW_ARCHITECTURE.md §11.1 for what shipped differently |
| does it still hold together | `tests/test_show_sim.py` (groups 10–11), `tests/test_timeline.py`, `eval_show.py` |

Two things to know before reading the cue list with v3 in mind: the ceremony's
room-wide dim arrives through the **grand master** (so every fixture that
already obeys the master obeys the ceremony), and the genre profile scales
motion rates and strobe budgets per song — a head that looks half-speed on a
melodic house track is `motion_scale`, not a slew problem.

```
dmx/
  artnet.py         ArtDMX packet + UDP link (port 6454)
  fixtures.py       MovingHead (12-ch booth beam) + MidMovingHead (11-ch floor
                      line, hazard channels pinned/clamped at blit) +
                      patch/zone loading + finalize() (per-frame slew limit,
                      grand master, blackout)
  scenes.py         the cue list (audio-reactive looks) + registry
  mover_programs.py the AUTO looks the director selects (read the ShowFrame);
                      every program runs a front voice (booth) + a floor voice
                      (middle), per CHOREOGRAPHY.md section 6
  laser.py          ZQ03251Laser fixture + the laser cue list + safety gates
  show.py           DMXShow thread: resolves both layers, sends Art-Net at 40 fps
```

## 1. Turn it on

In `config.py`:
```python
DMX_ENABLED = True
ARTNET_IP   = "192.168.0.101"   # the ESP Art-Net->DMX adapter
```
`.101` is the adapter wired to the fixtures. It is **not** `.107` (the Pi
running QLC+, which just forwards to this adapter) and not `.100` / `.104`
(the WLED ESPs). Then run `python soundserver.py`. The dashboard grows a
**MOVERS** bar — fire scenes by clicking or with **Shift+1 ... Shift+8** — and,
when the director is running, a **SHOW** strip above it.

## 2. The rig as patched

| Zone | Count | Model | Profile | Channels | Address |
|---|---|---|---|---|---|
| `booth` | **8** | 120 W white beam | `beam12` | 12-ch | 300, 312, ... 384 (left -> right) |
| `middle` | **4** | white beam, DIFFERENT model | `mid11` | 11-ch | 400, 411, 422, 433 (mid1 leftmost from the DJ) |
| lasers | 2 | WZYBUTA ZQ03251 (UKING OEM) | — | 16-ch | 450 (left), 470 (right, mirrored) |

**All 12 heads are live.** The middle 4 hang as a second line over the
dancefloor, parallel to and deeper than the booth line — the room's depth
axis. Their chart arrived 2026-08-11 (SHOW_ARCHITECTURE.md section 0.2) and
they are driven by their own fixture class, `MidMovingHead`: same public API
as `MovingHead`, so every scene and program speaks to both lines without
knowing which is which. Panels: `CHnd = 11CH`, `Addr d400/d411/d422/d433`
(SHOW.md section 6.2).

**CH10/CH11 hazard.** On the 11-ch model, CH10 ≥ 60 hands the head to its
internal auto/sound shows (it stops taking pan/tilt at all) and CH11 ≥ 250
held ~5 s factory-resets it mid-set. Both are PINNED to 0 in
`MidMovingHead.blit()` — a raw `ch[]` poke of 255 never reaches the wire —
and colour is clamped ≤ 139 / gobo ≤ 127 the same way (140+/129+ are the
fixture's own colour/pattern auto-cycles). The two deliberate exceptions,
both bench tools: `dmx_calibrate`'s type-YES `fixreset`, and `dmx_test.py
--raw`, which builds a bare buffer and bypasses the fixture classes entirely
— so never `--raw` a value onto DMX channels 409/410, 420/421, 431/432 or
442/443 (the mid heads' CH10/CH11 at their 400/411/422/433 base addresses).

Edit `DMX_MOVING_HEADS` to re-patch — one row per head:
```python
("booth1", 0, 300, "booth", "beam12"),  # (name, universe, start_channel[1-based],
("mid1",   0, 400, "middle", "mid11"),  #  zone, profile)
```
`profile` picks the fixture class (`beam12` = `MovingHead`, `mid11` =
`MidMovingHead`); a 4-field row still loads as `beam12`, and an unknown
profile is SKIPPED with a warning rather than guessed onto a live universe.
The universe field is the **Art-Net** universe (0-based): QLC+'s "Universe 1"
is Art-Net universe 0. Patch order within a zone = physical order, so fans and
sweeps read left-to-right.

## 3. Lasers

```python
DMX_LASERS = [            # (name, universe, addr, mirror)
    ("laser_l", 0, 450, False),
    ("laser_r", 0, 470, True),
]
LASER_CHANNELS = 16
```
Both units must be set on their own panel to **`CHND = CH 16`** and
**`ADDR = 450` (left) / `470` (right)**. The right unit is patched
`mirror=True`: X position and rotation direction invert inside the fixture, so
a cue writes one set of values and the room reads symmetric.

These have **no dimmer and no shutter** — channel 1 is a hard on/off switch —
so all safety is structural, inside `ZQ03251Laser`, not in the cues: CH1 is
gated on armed + not-blacked-out + master, CH14 is clamped into the calibrated
safe band with the auto-move range never written, CH11 is position-mode only,
every speed write is capped at 220, and the CH1 gate-strobe is capped at 10 Hz.
The full channel map is in SHOW_ARCHITECTURE.md section 0.1; the bench
procedure for the safe band and the DMX-loss test is in SHOW.md section 7.2.

Lasers start **disarmed** every run (`LASER_ARM_ON_START = False`) and are armed
from the dashboard's two-step switch.

## 4. Calibrate (do this once with the rig)

The head is a **single white LED with an 8-slot colour wheel** (no RGB), so
"colour" is discrete wheel positions. Run `dmx_calibrate.py` (soundserver and
QLC+ stopped) and paste its output into `config.py`:
- `MH_COLORS` — colour name -> wheel DMX value (0-127). `"white": 0` is the
  wheel's OPEN slot; the `mono` palette and every drop hit use it, so verify it
  really is clean open white on your wheel.
- `MH_GOBOS` — gobo slots.
- `MH_PAN_MIN/MAX`, `MH_TILT_MIN/MAX` — the usable arc a scene's 0..1 maps into.
- `MH_STROBE_MIN` — where ch7 strobe starts (0 = open).
- `MH_PAN_INVERT` / `MH_TILT_INVERT` — flip a head that mirrors.
- `MH_SPEED` — ch5. 0 = fastest tracking (our software LFOs do the smoothing);
  raise it only if you want the fixture to slew slowly instead.

The **middle heads need their own session** with the same tool (`f mid1`
switches it to the 11-ch profile): everything `MID_*` in config —
`MID_COLORS`, `MID_GOBOS`, the `MID_PAN/TILT_MIN/MAX` arc, `MID_STROBE_MIN`,
`MID_FOCUS_DEFAULT` — shipped as **uncalibrated guesses**, unlike the
calibrated `MH_COLORS`. Flow and paste block: SHOW.md section 7.3.

Lasers get their own session — `laser_test.py`, see SHOW.md section 7.2.

## 5. The manual scenes (Shift+1 ... Shift+8)

| # | Scene | What it does | Main signal |
|---|---|---|---|
| 1 | Ambient | slow drift, warm, dimmer follows volume | level |
| 2 | Beam Fan | booth fans to crowd, middle counter-sweeps | mid energy + section |
| 3 | Sweep | searchlight LFO, faster/wider with energy | build + energy |
| 4 | **Pulse Hits** | every amplitude pulse flashes heads, booth/middle call-and-response | pulse follower (**beat-free**) |
| 5 | Build/Riser | tilt lifts + intensifies with the build, snaps down + strobes on the drop | build_intensity |
| 6 | Drop Strobe | full strobe, fast wide movement, prism spin | manual moment |
| 7 | Colour Cycle | steps the wheel (on beat when confident, else timer) | level + beat? |
| 8 | Blackout | heads dark | - |

**Weak-beat friendly:** scenes 4 (Pulse Hits) and 5 (Build/Riser) rely on the
most reliable signals (the pulse follower and the build ramp), so they look
tight even when beat tracking doesn't. Lean on those.

**Drop overlay — manual scenes only.** Pressing the LED **D** button (manual
drop) makes the movers slam into the coordinated Drop-Strobe look for the same
window as the LED berserk burst (`DROP_BURST_S == BERSERK_DROP_S`), so LEDs and
movers hit together — but **only while a manual SCENE is driving the heads**.
Under an auto program the overlay is suppressed: `drop_slam` reads the same
drop envelope itself, and forcing both would just fight. Blackout is nobody's
to override.

## 6. Layer resolution (what DMXShow decides each frame)

* **movers** — blackout wins outright; then the operator (manual mode, or an
  override naming *either* a manual scene or an auto program); then the
  director's `mover_program`. Then `finalize()` (slew + grand master +
  blackout), then blit.
* **lasers** — dark unless armed, un-blacked-out, above the master threshold
  AND a cue asked to emit. The per-frame order `reset_defaults -> set_gate ->
  render_cue -> blit` is not optional: `set_gate` is what derives armed/emit_ok
  for that frame, `render_cue` turns a raising cue into a dark frame, and
  `blit` re-asserts every clamp on the way out.

With no director attached everything degrades to the pre-director behaviour:
the manual cue list drives the movers and the lasers stay gated off.

* **the ceremony** (v3) sits *above* both, and only as a scalar: the Director
  folds its `room_dim` into the published `grand_master`, which `finalize()`
  already applies to every head and `set_gate()` to every laser. Nothing in
  this resolution order changed to make the trench or the gasp work — that is
  why the gasp is byte-dark on all four surfaces without any surface having
  been told about it. Timeline fields (`bars_to_drop`, `drop_ceremony`,
  `moment`) reach the programs and cues as ordinary ShowFrame reads, defaulted
  so a v2 frame leaves them inert.

## Adding looks

* A manual scene: subclass `Scene` in `dmx/scenes.py`, implement `render(ctx)`
  (set dimmer/pan/tilt/colour/strobe from `ctx.state` + `ctx.pulse` /
  `ctx.beat` / `ctx.drop_age`), add it to `SCENES` + `SCENE_ORDER`.
* An auto program: subclass `_MoverProgram` in `dmx/mover_programs.py` and read
  `ctx.show` (the ShowFrame) instead of raw audio — counters, never one-frame
  flags. Add it to `MOVER_PROGRAMS` + `PROGRAM_ORDER`, then reference it from a
  look in `show/director.py`. Beat accents go through the shared `accent_due()`
  scheduler (fire at `next_beat_t - LEAD_movers`), not off a flag edge, or the
  head lands late by a transport hop.
* If it should take part in a ceremony, route its dimmer through the program
  base's `_fx()` overlay rather than writing your own `bars_to_drop` branch:
  that one place is where "degrades to v2" is enforced instead of hoped for,
  and it is what the sim's group 10 audits.
* A laser cue: subclass `LaserCue` in `dmx/laser.py`, add it to `LASER_CUES` +
  `CUE_ORDER`. Use the fixture's normalized API (`pos`, `rotate_angle`, ... all
  take 0..1) and never write `ch[]` directly.

Then run `tests\test_show_sim.py` — it renders every look x program x cue
combination and audits the safety invariants on the resulting DMX bytes, on
BOTH patches (the live 12-head one and a booth-only 8-head one, so a new look
is proven to no-op cleanly on the floor line when the middle heads are
unpatched), including group 9's mid-head hazard gate (CH10/CH11 pins, colour
139 / gobo 127 clamps, the inverted prism band, the floor line's slew).
