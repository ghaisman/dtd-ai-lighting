# SHOW.md — running the coordinated light show

The operator manual for the **Conductor**: one director that drives the ceiling
LEDs, the booth triangle, the twelve moving heads — two lines: 8 beams over the
booth, 4 middle heads over the dancefloor — and the two lasers from the same
musical clock, so the whole room hits together. The design contract is
[SHOW_ARCHITECTURE.md](SHOW_ARCHITECTURE.md); the DMX patch and the moving-head
cue list are in [DMX.md](DMX.md). This file is the one you read before a gig.

---

## 1. What it is

```
   audio in (WASAPI loopback or mic)
            |
      AudioAnalyzer  ~86 Hz  ── beats, bands, sections, drops
            |
        SharedState.snapshot()
            |
   ┌────────┴────────────────────────────────────────┐
   │  Director  (show/director.py, 100 Hz)           │
   │  beat -> bar -> phrase clock                    │
   │  energy macro | ONE drop envelope               │
   │  look + palette | mode, overrides, master,      │
   │  laser arm, panic latch                         │
   └────────┬────────────────────────────────────────┘
            │  ShowFrame  (immutable, published every tick)
   ┌────────┼─────────────┬───────────────┬──────────────┐
   │        │             │               │              │
 EffectRunner   TriangleRenderer      DMXShow 40 Hz   Dashboard
 8x200 ceiling   1014-LED triangle    12 movers +     WS 30 Hz
 LEDs, 50/72 Hz  (palette + drop)     2 lasers        + REST
```

The twelve movers are TWO different fixtures in two lines: the **front line**
(8× 120 W beam, 12-ch, over the booth) and the **floor line** (4× 11-ch middle
heads over the dancefloor, `mid1` leftmost from the DJ's view). Every auto
program speaks in two voices — front leads, floor answers (CHOREOGRAPHY.md
section 6) — and the same program runs fine with the floor line unpatched.

Everything downstream reads the **same** ShowFrame, so a drop is one moment in
the room rather than four renderers each guessing. Consumers detect events from
monotonic counters (`beat_count`, `phrase_count`, `drop_count`), never from
one-frame booleans — a 40 Hz thread would miss most of those.

Two independent chains of command:

* **AUTO** — the Director picks the look, and the look picks the mover program
  and the laser cue. Changes are quantized to phrase boundaries (except
  build / drop / breakdown, which are immediate).
* **MANUAL / overrides** — you pin a mover look or a laser cue and the Director
  stops choosing that layer. Everything else keeps running. `SHIFT+M` takes
  BOTH layers at once: it pins whatever auto was already running (so the room
  holds its look at the switch rather than changing under you) and from there
  nothing moves unless you move it. Clearing the laser chip to **AUTO** while
  in MANUAL means the lasers are dark — in manual, "nothing pinned" is nothing,
  not the Director's cue. Going back to AUTO releases only what the mode switch
  pinned; a chip you clicked yourself stays pinned until you clear it.

The grand master, the laser arm switch and PANIC sit above both.

---

## 2. Turn it on

```
.venv\Scripts\python.exe soundserver.py
```

Then open **http://localhost:8765** (or the box's LAN IP — the dashboard binds
`0.0.0.0`, so a phone on the same WiFi works as a remote).

Preflight, in this order:

1. **Close QLC+** (or turn its Art-Net output off). Only ONE Art-Net source may
   drive the adapter at 192.168.0.101 — see section 9.
2. Lasers powered but **DISARMED** — they always start disarmed
   (`LASER_ARM_ON_START = False`) and the arm switch is a two-step click.
3. Check the dashboard footer says the audio device you expect; `M` toggles
   system loopback vs microphone.
4. The **SHOW** strip appears only when the Director is running. No strip means
   no director — the movers fall back to the old manual cue list and the lasers
   stay dark.

Shut down with Ctrl-C. DMXShow writes an all-zero universe on the way out —
three times, ~25 ms apart, because Art-Net is unacknowledged UDP and a single
lost datagram would leave the rig holding its last frame — so the fixtures go
dark rather than freezing. Read the DMX-loss warning in section 7 before
trusting that with the lasers armed.

---

## 3. The dashboard SHOW strip

Top row, left to right:

| Control | What it does |
|---|---|
| **LOOK** chip | the mood the Director is holding right now |
| **PALETTE** chip + swatch | the colour every layer is resolving against |
| **ENERGY** meter | macro energy, rolling-peak normalized (drives groove vs peak) |
| **PHRASE** pips | one pip per bar, the row flares on the phrase boundary |
| **BEAT** dot | lit while the beat grid is trusted (grid confidence >= 0.4). Dark = cues fall back to the pulse follower |
| **AUTO / MANUAL** | who drives movers + lasers (key: `SHIFT+M`) |
| **MASTER** | grand master 0-100%. Scales LEDs, triangle and mover dimmers; below 5% the lasers also stop emitting |
| **LASERS DISARMED / ARMED** | two-step safety switch: click, then click again within 3 s. **Disarming is always one click** |
| **PANIC** | blackout latch — the biggest button on the page (key: `ESC ESC`, double-press within 600 ms) |

Below that, two chip grids:

* **MOVERS** — the auto programs (`drift`, `line_wave`, `crossover`,
  `phrase_fan`, `center_bloom`, `build_rise`, `drop_slam`, `breakdown_drift`)
  plus an **AUTO** chip that clears the override.
* **LASERS** — the cue list (`off`, `ambient_lines`, `sky_fan`, `beat_step`,
  `build_spin`, `drop_burst`, `breakdown_dots`) plus **AUTO**.

Clicking a chip in AUTO mode sets an *override*: that layer holds your choice
and the Director keeps conducting everything else. The old **MOVERS** panel
(`SHIFT+1`..`SHIFT+8`) is still there and still fires the manual scenes; a
mover override may name either a manual scene or an auto program.

After a panic, a red **BLACKOUT** banner appears with a **RESUME** button.
Resume lifts the blackout but deliberately leaves the lasers **disarmed** —
re-arming is always a conscious act, and the arm switch is *refused* while the
blackout is latched (arming behind it would look like nothing happened and then
fire the instant you resumed). Resume first, then arm.

Keys: `ESC ESC` panic, `SHIFT+M` mode, `SHIFT+1..8` manual mover scenes,
`D` manual drop (fires the LED berserk overlay *and* the Director's drop
envelope, so movers, lasers and triangle hit with it), `1-9`/`0` LED effects.

### Same controls over HTTP (for a foot pedal, a StreamDeck, or curl)

```
POST /show/panic                 POST /show/resume
POST /show/mode/{auto|manual}    POST /show/arm/{0|1}
POST /show/master/{0.0-1.0}
POST /show/look/{name|auto}      POST /show/palette/{name|auto}
POST /show/mover/{scene|auto}    POST /show/laser/{cue|auto}
```

`auto` clears an override / unpins a look or palette. Every reply is
`{"ok": true|false, "show": {...}}`, and an unknown name comes back
`{"ok": false, "error": "unknown ..."}` rather than silently doing nothing.
`GET /status` carries the same `show` object plus the registry lists.

There is no look/palette picker in the dashboard — pinning those is a REST
call (or a WS `force_look` / `force_palette` command). In normal operation the
Director should own them.

---

## 4. The vocabulary

### Looks (room-wide moods)

| Look | Entered when | Movers | Lasers | Palette |
|---|---|---|---|---|
| `idle` | silent for `AUTOPILOT_SILENCE_S` | `drift` | `off` | rotates for the next song |
| `groove` | steady, energy < 0.65 | `line_wave` -> `crossover` -> `phrase_fan`, every 2 phrases | `ambient_lines` / `sky_fan`, every 4 phrases | rotates every 4 phrases |
| `peak` | steady, energy >= 0.65 | `center_bloom` <-> `line_wave`, every 2 phrases | `beat_step` | rotates every 4 phrases |
| `lift` | section == build | `build_rise` | `build_spin` | holds |
| `impact` | drop_phase hit / burst | `drop_slam` | `drop_burst` | holds |
| `afterglow` | drop tail | `center_bloom` | `beat_step` | holds |
| `deep` | section == breakdown | `breakdown_drift` | `breakdown_dots` | holds |

A look holds for at least `LOOK_MIN_S` (8 s) and changes on a phrase boundary —
except `lift`, `impact` and `deep`, which are ENTERED immediately, because
arriving a phrase late to a drop is the most obvious way for lights to look
deaf. The structural looks (`deep`, `lift`, `impact`, `afterglow`) are also
LEFT as soon as the thing that caused them is over, after a 1.5 s debounce:
`LOOK_MIN_S` is there to stop `groove` and `peak` flickering at each other, not
to hold breakdown lighting over a chorus. `impact` hands over to `afterglow` on
the next beat rather than mid-bar, so the come-down decays out of the burst
instead of cutting.

The palette rotation counter runs on the phrase clock and is NOT reset by a
look change — a drop or a breakdown in the middle of a track no longer restarts
the 4-phrase window, which is what used to leave a whole set on one palette.

**How the programs and cues actually move** is the v2 motion language in
[CHOREOGRAPHY.md](CHOREOGRAPHY.md): position moves slow and big (≤ 0.5 arc/s
lit) or it moves dark (a 0.35–0.5 s dark snap, then a reveal); intensity,
colour and strobe do the fast dancing. The lasers hold one clean statement per
phrase, geometry only, with a 1-beat dark gap at every statement change. If a
mover looks "still", that is the design, not a fault — v1's beat-rate wiggle
is gone.

**What the floor line adds** (CHOREOGRAPHY.md section 6 — front leads, floor
answers): in `drift` it echoes the front wall's breathing at 0.6, half a bar
late; in `line_wave` the per-bar dimmer wave keeps travelling past head 8 and
crosses the floor line — one wavefront through the whole room; in `crossover`
the floor holds its X opposite the front's and snaps to the new opposite one
bar after the front flips; in `phrase_fan` it closes as the front opens
(breathing room), dim echoed at 0.7; in `center_bloom` the per-beat bloom
radiates front-centre → front-edges → floor line; in `build_rise` both lines
converge on a point above the dancefloor and rise together, floor 10 % behind,
with the final-bar blinks in unison on ALL twelve; `drop_slam`'s hit is the
**crossing canopy** — the floor tilts back toward the booth so the beams cross
overhead in an X, all white, perfectly still — the burst strobe-chases the
whole front line against the whole floor line, and the tail runs per-beat
depth chases; `breakdown_drift` is the floor's solo, front dark. With no
middle heads patched every floor layer is a clean no-op and the front voice
renders exactly as before.

### The drop envelope

One envelope for the whole room, from `DROP_HIT_S` / `DROP_BURST_S` /
`DROP_TAIL_S`:

```
hit    0.00 - 0.50 s   env 1.00          snap to a frozen white fan, full dimmer
burst  0.50 - 2.60 s   env 1.00 -> 0.65  strobe chase (position frozen) +
                                         laser 8 Hz gate for the first bar
tail   2.60 - 8.00 s   env 0.65 -> 0.00  unison per-beat pulses decaying out
```

`DROP_BURST_S` **must** stay equal to `BERSERK_DROP_S` (both 2.6) or the LED
berserk window and the DMX/laser burst stop ending together.

### Palettes

`dusk` (amber/coral/violet), `ocean` (teal/cyan/deep blue), `bloodmoon`
(red/crimson/amber), `ultra` (violet/magenta/blue), `mono` (white/steel/ice),
`jungle` (green/lime/teal). Each one carries LED gradient anchors, an accent
colour, a mover colour-**wheel** slot and a matched laser CH2/CH3 pair, so one
palette name turns the entire room. Defined in `show/palettes.py`.

---

## 5. One-time panel setup: lasers + middle heads

### 5.1 Lasers

Two WZYBUTA ZQ03251 (UKING OEM) units, left and right of the booth.

**On each unit's panel:**

| Unit | Mode | Address |
|---|---|---|
| left  (`laser_l`) | `CHND = CH 16` | `ADDR = 450` |
| right (`laser_r`) | `CHND = CH 16` | `ADDR = 470` |

16-channel mode is not optional — every other personality has a different
channel map and the safety clamps would land on the wrong channels. The
addresses sit clear of the movers (300-395) and the middle heads (400-443).
They are already in `config.py` as `DMX_LASERS`; the right unit is patched
`mirror=True`, which inverts X position and rotation direction inside the
fixture so a cue writes one set of values and the room reads symmetric.

### 5.2 Middle heads (the floor line)

Four 11-channel heads hung as a second line over the dancefloor, parallel to
and deeper than the booth line. **On each unit's panel:**

| Head | Mode | Address | Position |
|---|---|---|---|
| `mid1` | `CHnd = 11CH` | `Addr d400` | leftmost, from the DJ's view |
| `mid2` | `CHnd = 11CH` | `Addr d411` | |
| `mid3` | `CHnd = 11CH` | `Addr d422` | |
| `mid4` | `CHnd = 11CH` | `Addr d433` | rightmost |

11-channel mode is not optional either — a 13CH personality exists (pan/tilt
fine) and would shift every channel the software writes. Hang order matters:
`mid1` must be the LEFTMOST head seen from the booth, or every fan, wave and
ripple on the floor line reads backwards against the front line's. If a head
is mounted mirror-image, set `MID_PAN_INVERT` / `MID_TILT_INVERT` in config
instead of re-hanging it.

Two channels on this model are booby traps and are **pinned in software** —
CH10 at ≥ 60 hands the head to its internal auto/sound shows, CH11 at ≥ 250
held ~5 s factory-resets it. `MidMovingHead` pins both to 0 at blit time, so
no cue, scene or raw poke can reach them; the one deliberate exception is
`dmx_calibrate`'s type-YES `fixreset` bench command.

Physical aim: both units above head height, pointed at a wall or the ceiling,
nothing reflective downrange. The safe band (section 7) constrains the beam
*within* however you aimed the unit — it cannot rescue a laser bolted pointing
at the dance floor.

---

## 6. Calibration — three bench sessions

Both tools stream Art-Net themselves, so **stop `soundserver.py` and close
QLC+ first**.

### 6.1 Movers — `dmx_calibrate.py`

```
.venv\Scripts\python.exe dmx_calibrate.py
```

One job — **the usable arc**. (`MH_COLORS` is already calibrated on the real
fixtures — colours render correctly; do NOT re-tag them. `"white"` = 0 = the
wheel's open slot, confirmed by how the rig has always rendered it.)

* Move with `p <0-1>` / `t <0-1>` (or `p+ p- t+ t-` to
  nudge, `pdeg` / `tdeg` for degrees), then record the edges with
  `pmin` `pmax` `tmin` `tmax`. This is what makes a scene's `0..1` land on the
  crowd instead of the ceiling — the mover programs assume tilt 0.30-0.88 is
  "over the crowd, not in their eyes", and that is only true once the arc is
  real. `f booth1` drives a single head if one is hung differently.
* Optionally `g` / `gtag` to record real gobo slots (still evenly-spaced
  guesses in config).

`q` prints a paste-ready block. **Paste into `config.py`:** `MH_PAN_MIN` /
`MH_PAN_MAX` / `MH_TILT_MIN` / `MH_TILT_MAX` (and `MH_GOBOS` if you tagged
gobos) — leave `MH_COLORS` as it is. If a head sweeps mirror-image, set
`MH_PAN_INVERT` / `MH_TILT_INVERT` instead of re-patching.

### 6.2 Lasers — `laser_test.py`

```
.venv\Scripts\python.exe laser_test.py
```

Starts **dark and disarmed**, streams all-zero frames (so the units are held,
not free-running), and will not emit until you literally type `ARM`. Before
that: aim above head height, clear the room downrange, remove mirrors and
glass, wear the glasses.

Three things to get out of this session:

1. **Which end of CH14 is up.** Run `ycal`. It temporarily opens the safe band
   (this tool only), walks CH14 with `+n` / `-n` / `=v`, and you mark the two
   ends of the range you are willing to let the show use with `lo` and `hi`.
   It prints:
   ```
   LASER_Y_MIN = ...
   LASER_Y_MAX = ...
   LASER_Y_INVERT = ...
   ```
   **Paste those three into `config.py`**, in the Lasers block, replacing the
   conservative guesses (70 / 127 / False). Mark `lo` at the LOWEST point you
   would accept with a full room standing in front of the unit — that number is
   the floor every cue is clamped to for the rest of the system's life.
2. **The safe band itself.** Same session: with the band re-locked, `pos 0.5 1`
   and `pos 0.5 0` should both stay above the crowd. If `pos 0.5 0` puts light
   on people, your `LASER_Y_MIN` is too low — redo `ycal`.
3. **DMX-loss behaviour.** Run `loss`. It emits a small pattern, stops sending,
   and asks what the unit did: went dark, held the last frame, or started
   animating on its own (sound-active / auto fallback). It then prints the
   operational rule that answer implies. Until you have run this, assume the
   worst case: **power the lasers from a switched outlet you can reach**, and
   never kill the sender while they are emitting.

Other useful commands: `sel l|r|both`, `on` / `off`, `color`, `group`, `size`,
`pos`, `angle`, `rot`, `wave`, `strobe <hz>`, `ch <1-16> <0-255>` for a raw
poke (the blit gate still clamps CH1 / CH11 / CH14), `show` to compare set vs
actually-sent values, `q` to park dark and exit.

### 6.3 Middle heads — `dmx_calibrate.py` again, on the floor line

Same tool as 6.1; select a middle head and it follows that fixture's profile:

```
f mid1
```

From there the prompts change with the model — 8-bit pan/tilt (`p+`/`t+`
default to exactly one DMX step, and every pan/tilt print shows the raw byte
so you record arc limits ON a step, not between two), colour range 0-139,
gobo 0-127, and two commands the booth heads don't have: `focus <0-255>`
(hunt the sharp beam — the value you stop on prints as `MID_FOCUS_DEFAULT`)
and the type-YES `fixreset` (CH11 = 255 held 6 s — the ONLY path past the
fixture's CH10/CH11 pins, for a locked-up head on the bench).

**Everything MID_\* in config is a GUESS until this session happens.** Unlike
`MH_COLORS` — which is calibrated on the real booth wheels and must NOT be
re-tagged — `MID_COLORS` and `MID_GOBOS` shipped as evenly-spaced placeholders
with white *assumed* to be the open slot at 0: "green" may well be pink on the
real wheel. The session:

1. `f mid1`, then `csweep` (it runs 0→139 on a mid head) and `c <v>` +
   `tag <name>` each colour you can see; `g` / `gtag` for gobos.
2. Move with `p` / `t` / the one-step nudges and record `pmin` `pmax` `tmin`
   `tmax` — the floor line has its own arc (`MID_PAN_MIN..MID_TILT_MAX`),
   currently 0..1 = the full uncalibrated sweep.
3. `s <v>` to find where ch5's strobe actually starts (the chart documents no
   bands) — the value you leave it on prints as `MID_STROBE_MIN`.
4. `focus` until sharp; `q`.

Quitting prints a paste-ready `MID_*` block (`MID_COLORS`, `MID_GOBOS`, the
arc, `MID_STROBE_MIN`, `MID_FOCUS_DEFAULT`) alongside the usual `MH_*` block —
paste it over the guesses in `config.py`. A session that touched both lines
prints both blocks; tags always land in the block of the line you had
selected.

---

## 7. The safety model

The rule is simple: **anything that could hurt someone is enforced in the
fixture class, not in a cue.** A buggy cue may make the show ugly; it must not
be able to point a laser at a person.

### Structural (in code — a cue, a bench tool or a future bug cannot escape it)

* `CH1 = 0` unless armed **and** not blacked out **and** grand master >= 0.05
  **and** the cue asked to emit. Checked in `on()` *and* again in `blit()`, so
  a cue that writes the raw byte still cannot emit.
* A laser cue that raises renders **dark** for that frame instead of leaving
  half-written state (`dmx.laser.render_cue`).
* `CH14` (vertical position) is **manual range only** — the 128-255 auto-move
  band is never written — and is re-clamped into `[LASER_Y_MIN, LASER_Y_MAX]`
  at blit time.
* `CH11` (the flip that tilts the fan out of plane) is position mode only and
  clamped into `[LASER_XFLIP_MIN, LASER_XFLIP_MAX]` (0/0 = flat by default).
* Every speed-range write is capped at 220 — the manufacturer's scanner-damage
  ceiling. Config may only lower it; setting `LASER_MAX_SPEED_VAL = 255` still
  clamps to 220.
* CH1 gate-strobing is capped at 10 Hz regardless of config, and phased off the
  wall clock so a dropped frame cannot stretch a pulse.
* Movers: `finalize()` slew-limits pan/tilt against what was actually sent last
  frame (`MH_MAX_SLEW_PER_S`), applies the grand master to the dimmer, and
  zeroes dimmer + strobe under blackout. Programs may set `head.snap` for one
  frame to bypass the slew clamp (drop hits are supposed to slam).
* Middle heads (`MidMovingHead`): CH10 (auto mode) and CH11 (reset) are pinned
  to 0 at blit time — a raw poke of 255 never reaches the wire — and the
  colour byte is clamped ≤ 139 / gobo ≤ 127 both in the setters and again on
  the way out, so the fixture's own colour-cycle and pattern-cycle bands are
  unreachable. The only path past the pins is `dmx_calibrate`'s confirmed
  `fixreset`, which writes the universe buffer after blit, on the bench.
* PANIC disarms the lasers as well as latching the blackout, and RESUME does
  not re-arm them.

### Config (a number you are trusted to set correctly)

`LASER_Y_MIN` / `LASER_Y_MAX` / `LASER_Y_INVERT` (the safe band — bench-measure
them, section 6.2), `LASER_XFLIP_MIN/MAX`, `LASER_STROBE_MAX_HZ` (may only
slow the gate down), `MH_MAX_SLEW_PER_S` (one budget for both mover lines),
`MH_PAN_MIN/MAX`, `MH_TILT_MIN/MAX` and their `MID_*` equivalents for the
floor line, `GRAND_MASTER_DEFAULT`, `LASER_ARM_ON_START` (leave it `False`).
The mid heads' colour/gobo/CH10/CH11 ceilings are NOT config — they live in
the fixture class, like the laser speed cap, so a typo cannot raise them.

### Known gap

**PANIC and the grand master do not black the ceiling LEDs while the selected
effect is `wled_builtin`.** In that mode WLED renders its own audio-reactive
effect from the V2 packets and nothing on our side pushes pixels, so the gain
path never runs. Movers, lasers and the triangle *do* go dark. If you are
running `wled_builtin`, panic then press `A` (auto_pilot) or any numbered
effect to take the ceiling back.

### Verify it, don't trust it

```
.venv\Scripts\python.exe tests\test_show_sim.py
```

Synthesises a 124 BPM timeline (steady -> build -> drop -> breakdown ->
silence), drives the Director and the full DMXShow render path with a fake
Art-Net link, and audits the bytes that would have gone on the wire: every
laser band and speed ceiling, the emission gate under every cue and every gate
condition, mover byte range / slew / blackout / panic, the drop envelope, all
56 look x program and 49 look x cue combinations, the phrase clock, the
CHOREOGRAPHY.md motion-realism gate (lit motion never clipped, fast moves dark
or snapping, travel floors, no laser anim groups or built-in dynamics), and
the second line's own gate (group 9: CH10/CH11 pins vs hostile pokes, the
colour/gobo clamps, the inverted prism band, focus, arc mapping and the floor
line's slew discipline, across every program x drop phase). Groups 1-8 run
TWICE — once on the live 12-head patch, once on a booth-only 8-head patch, so
an unpatched floor line is proven to no-op cleanly. Seventeen PASS lines and
exit 0, or it tells you which invariant broke. Run it after touching anything
in `show/`, `dmx/` or the config block — it takes ~12 seconds and no
hardware.

---

## 8. Troubleshooting

**Movers twitch, jump, or ignore half the commands.**
Two Art-Net sources are fighting. Only ONE may drive the adapter at
192.168.0.101: close QLC+ (or disable its Art-Net output) before running
`soundserver.py`, `dmx_calibrate.py` or `laser_test.py`. The two bench tools
also fight `soundserver.py` — stop it first.

**Nothing moves at all.**
`DMX_ENABLED = True`? Right `ARTNET_IP`? The adapter is `.101`; `.107` is the
Pi running QLC+ and `.100` / `.104` are the WLED ESPs. As a diagnostic only,
`192.168.0.255` (subnet broadcast) is proven to reach the adapter — but it also
sprays the WLED ESPs, so put the exact IP back afterwards.

**The SHOW strip never appears.**
No Director. Check the log for a Director startup line; without one the movers
run the legacy cue list and the lasers stay gated off every frame.

**Lasers stay dark even when armed.**
Grand master below 5% kills emission (that is invariant 6). Also check the
blackout latch is released, and that the laser override is not sitting on
`off`. The log prints `LASERS ARMED` in caps when the arm actually lands.

**The lasers are on and the software crashed.**
Fixtures hold their last frame when Art-Net stops — some of these units even
fall back to sound-active and start scanning on their own, ignoring our safe
band entirely (that is what `laser_test.py loss` tells you). Therefore:
**power the lasers through a switched outlet within reach of the booth**, and
kill that switch, not the laptop. Blackout first (PANIC, one second), then stop
the software.

**A drop fires the LEDs but not the movers.**
Check `DROP_BURST_S == BERSERK_DROP_S` in config, and that the `D` button is
going through `/manual_drop` (which mirrors into the Director) rather than an
old LED-only path.

**Movers look sluggish / smeared during fast programs.**
`MH_MAX_SLEW_PER_S` is the software clamp; `MH_SPEED` (ch5) is the fixture's
own motor smoothing. Keep `MH_SPEED = 0` (fastest tracking) and shape motion in
software — raising both fights itself.

**Everything is dim.**
The grand master is a slider you can leave at 40% and forget. It is the second
thing to check after "is the effect running".
