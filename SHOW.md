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
            ├──────────────────────► SongLock  4 Hz  (songbrain/, section 5)
            |                        which song, where in it, how sure
      AudioAnalyzer  ~86 Hz  ── beats, bands, sections, drops
            |                                          │
        SharedState.snapshot()                         │ timeline + show plan
            |                                          │
   ┌────────┴──────────────────────────────────────────┴─┐
   │  Director  (show/director.py, 100 Hz)               │
   │  beat -> bar -> phrase clock                        │
   │  energy macro | ONE drop envelope                   │
   │  look + palette | mode, overrides, master,          │
   │  laser arm, panic latch                             │
   │  + genre profile | ceremony | night arc  (v3)       │
   └────────┬────────────────────────────────────────────┘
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
5. If you added music since the last gig, build the song brain first —
   `.venv\Scripts\python.exe -m songbrain.ingest`. New tracks that have not
   been ingested never lock, and play as plain v2 (section 5.8).
6. The **NOW PLAYING** strip above the conductor is the song brain's own
   readout. No strip there means no timeline layer, and everything below it
   still works exactly as it always did (section 5).

Shut down with Ctrl-C. DMXShow writes an all-zero universe on the way out —
three times, ~25 ms apart, because Art-Net is unacknowledged UDP and a single
lost datagram would leave the rig holding its last frame — so the fixtures go
dark rather than freezing. Read the DMX-loss warning in section 8 before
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
envelope, so movers, lasers and triangle hit with it), `S` the `show` ceiling
(the default), `A` the legacy `auto_pilot` ceiling, `1-9`/`0` the other LED
effects.

Above this strip sits **NOW PLAYING**, the song brain's readout — song, lock
state, confidence, the countdown to the next drop, the ceremony level and the
genre profile. It is documented in section 5, and it is absent on a server
without the timeline layer.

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

Each look now also casts the **ceiling** (section 5.7): `idle` → `breathe`,
`deep` → `embers`, `groove` → `depth_wave` / `row_tide` / `starfield` every 2
phrases, `peak` → `beat_bloom` / `depth_wave`, `lift` → `charge`, `impact` →
`shockwave`, `afterglow` → `afterglow_embers`. That ring only drives the `show`
effect; the numbered effects and `auto_pilot` ignore it.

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

## 5. NOW PLAYING — when the room knows the song

Everything above is v2: the room *reacts*. This section is v3, and it is the
only part of the show that *anticipates*. The rule that makes it safe to run
is one sentence:

> **Every anticipatory behaviour degrades to exactly-v2 reactive behaviour when
> the timeline is not trusted.** There is no separate v3 mode to fall out of —
> v2 is the floor, and the song brain is a layer on top of it.

So if any of this misbehaves mid-set, you do not need to fix it. Turn the
layer off (`SONGLOCK_ENABLED = False`, or just let the lock go LOST) and you
are running the show you already know.

### 5.1 What it does

`songbrain/` studies the library offline: a fingerprint index, a beat grid, the
section list, where the drops are, what genre the song is, and a per-song
**show plan** written in beat indices. Live, a SongLock thread listens to the
same audio the analyzer hears, fingerprints it every 0.25 s, and tells the
Director *which song this is and where we are in it*. The Director then knows a
drop is coming 16 bars out, and can build to it instead of noticing it late.

### 5.2 The NOW PLAYING strip

A new strip appears above the conductor **only when the server has the timeline
layer**. No strip means no song brain, and the show below it is unaffected.

| Field | What it tells you |
|---|---|
| **title** | the song SongLock thinks is playing |
| **lock lamp** | `LOCKED` · `COAST` · `SEARCHING` · `LOST` (below) |
| **conf** | `timeline_conf` 0–1. 0.60 arms ceremonies, 0.90 licenses level 3 and the gasp |
| **countdown** | bars until the scheduled slam once a ceremony is armed — amber inside 4 bars, red inside 1. With nothing armed it names the next planned event instead |
| **ceremony** | the published level (0–3) as pips, plus the stage its bar count implies |
| **profile** | the genre profile driving the room (section 5.5) |

The master fader also grows a **CEREMONY** badge and starts sliding down on its
own during a trench. Nothing is broken: the fader is showing the *effective*
master (your level × the ceremony's `room_dim`), and it snaps back at the slam.
Your own master setting is untouched underneath.

### 5.3 LOCKED / COAST / SEARCHING / LOST

| Lamp | Confidence | What the room does |
|---|---|---|
| **LOCKED** | ≥ 0.60 | the timeline drives the show: ceremonies arm, drops are scheduled |
| **COAST** | ≥ 0.50 | the match sagged (a filter sweep, a long build). A ceremony already running survives; **no new one arms**. Position keeps extrapolating — the room never blanks because the fingerprint got shy |
| **SEARCHING** | < 0.50 | a weak or absent match; the layer is inert |
| **LOST** | — | no lock at all. The show is **exactly v2 reactive**, field for field |

A lock that dies mid-ceremony does not snap. The room eases back to cruise over
about one bar (monotonic, rate-bounded) and no slam fires. That abort is one of
the flight test's six timeline groups, because a snap back to full brightness
in the middle of a trench is the most visible failure this layer can have.

### 5.4 Ceremony levels, and how to cap them

A "ceremony" is the run-up to a drop the plan knows about. The level is chosen
per drop by the plan, then **degraded** — never promoted — by confidence, by the
genre's cap and by the novelty budget.

| Level | What the room does before the slam |
|---|---|
| **0** | nothing. The drop is the plain v2 hit |
| **1** | room-wide unison blinks through the last bar |
| **2** | + convergence: from −4 bars all twelve heads glide to a point over the dancefloor, and the ceiling fills booth → back. **THE GASP** is licensed from here up |
| **3** | + the trench: from −16 bars the room slides down toward the profile's `trench_depth`, and a second layer strips away at −8 |

The stages are `trench` −16 bars · `strip` −8 · `converge` −4 · `blinks` −1 bar ·
`gasp` −1 beat · slam 0, and the countdown on the strip is showing you exactly
that clock. The gasp is one beat of total dark on top of whichever level is
running; it needs level ≥ 2 **and** confidence ≥ 0.90 **and** a fingerprint
re-confirmed at −4 bars **and** a trusted beat grid **and** budget left. Miss
any one of those and the blinks simply carry straight into the slam — a missing
gesture, never a wrong one.

Confidence caps the level on its own, before anything else: ≥ 0.90 licenses 3,
≥ 0.75 licenses 2, ≥ 0.60 licenses 1, below that nothing arms.

**Capping it.** Six independent brakes, in the order they bite:

1. **`SONGLOCK_ENABLED = False`** — no song ID at all. The show is v2. This is
   the big red switch.
2. **The genre cap** — `show/profiles.py::ceremony_cap`. `tech_house` is capped
   at 1, `party_pop` / `house_melodic` / `default` at 2; only `dnb`,
   `dubstep_bass` and `big_room` are allowed to wear a level 3. A plan asking
   for 3 on a house track gets 2.
3. **Confidence** — `CEREMONY_MIN_CONF` 0.60 (nothing arms below it),
   `CEREMONY_ABORT_CONF` 0.50 (a running ceremony aborts below it), and the
   level cap above. The gasp adds `GASP_MIN_CONF` 0.90, a fingerprint
   re-confirm at −4 bars (`GASP_CONFIRM_MAX_AGE_S` 3 s) and a trusted beat
   grid. Raise `GASP_MIN_CONF` above 1.0 and the gasp can never fire again.
   Confidence may only ever *degrade* a ceremony in flight, never promote it.
4. **Novelty budgets** — `CEREMONY3_PER_HOUR` 4 and `GASP_PER_SONG` 1. A plan
   may lower these, never raise them. Spent budget degrades a ceremony one
   level rather than cancelling the drop.
5. **The night arc** — budgets scale with it, so an early-evening room gets
   fewer level 3s than the peak window (section 5.6).
6. **`wled_builtin`** — while WLED renders its own effect the Director refuses
   to schedule any ceremony *or* a scheduled slam, because it cannot black the
   ceiling for the gasp (the known gap in section 8) and a gasp with a lit
   ceiling is just a glitch.

Levels can also be lowered wholesale by dropping `CEREMONY_TRENCH_BARS` and
friends, but prefer the caps above: the bar numbers are the choreography.

### 5.5 Genre profiles

The locked song's vibe picks a parameter sheet. The point is that the same rig
plays a melodic-house set and a dubstep set differently *on purpose*.

| Profile | Cruise | Trench | Motion | Strobe budget | Drop envelope | Cap |
|---|---|---|---|---|---|---|
| `default` | 0.65 | 0.30 | 1.00 | 8.0 s @ 10 Hz | v2 exactly | 2 |
| `party_pop` | 0.65 | 0.35 | 1.00 | 3.0 s @ 8 Hz | short, no sustain | 2 |
| `house_melodic` | 0.50 | 0.30 | 0.50 | 1.0 s @ 8 Hz | **soft drop**: bloom + glide, no white slam, 0.50 sustain | 2 |
| `dnb` | 0.55 | 0.25 | 0.90 | 6.0 s @ 10 Hz | 0.75 sustain, **halftime** clocks | 3 |
| `dubstep_bass` | 0.55 | 0.12 | 1.00 | 10.0 s @ 10 Hz | 0.80 sustain, halftime, **wub follower** | 3 |
| `big_room` | 0.62 | 0.30 | 1.00 | 8.0 s @ 10 Hz | v2 shape | 3 |
| `tech_house` | 0.55 | 0.45 | 0.70 | **0 s** (no strobe) | short, tight | 1 |

Two of those change the *shape* of a drop and are worth recognising in the room:

* **Sustain.** A dnb or dubstep drop is a 16–32 bar SECTION, not a 3-second
  event, so the envelope holds a plateau (0.75 / 0.80) from the end of the
  burst until the known section end instead of decaying. If a drop "stays up"
  much longer than you expect, that is the profile, not a stuck envelope.
* **Soft drop** (house). The hit is a one-bar bloom to the palette accent and a
  canopy glide — deliberately **no white slam and no strobe**. A melodic house
  drop that strobes is the bug; this is the fix.

An unknown song stays on `default`, which is v2 exactly.

### 5.6 The night arc

One slow scalar, 0–1, that scales cruise brightness, strobe appetite and how
often rare gestures are allowed. It runs off the wall clock
(`NIGHT_ARC_SCHEDULE`: 0.35 at doors 21:00 → 0.75 at 23:00 → 1.00 across the
00:30–02:30 peak → 0.40 at 04:00), and you can take it by hand:

```
curl -X POST http://localhost:8765/show/arc/0.9      # pin the peak
curl -X POST http://localhost:8765/show/arc/auto     # back to the clock
```

Pin it up if the room peaks early, down if you have opened the doors at a
wedding. It is the one knob that changes the whole night's temperament without
touching a cue.

### 5.7 The ceiling: the `show` effect

The LED ceiling is no longer a texture loop running beside the show — it is a
surface the Director casts, like the movers and the lasers. Effect **`show`**
(key **`s`**, 72 fps, the default) hosts ten programs — `breathe`, `embers`,
`depth_wave`, `row_tide`, `beat_bloom`, `starfield`, `charge`, `shockwave`,
`afterglow_embers`, `strobe_wall` — and the Director picks which one per look,
crossfading over 200 ms (hard-cutting into `shockwave` and `charge`, because a
drop should not fade in). The ceiling obeys the palette, the room's depth axis
(waves roll booth → back) and the ceremony.

**The old auto ceiling is still there: `A` runs the legacy `auto_pilot`
effect**, and every numbered effect (`1`–`9`, `0`) is untouched. Nothing was
removed — `show` simply became what the room starts on
(`DEFAULT_EFFECT = "show"`). If the ceiling ever looks wrong, `A` puts you back
on the v2 ceiling in one keystroke without touching anything else.

`strobe_wall` is deliberately in **no** automatic rotation. Strobe is scarce on
purpose; it stays a manual choice.

### 5.8 Preflight, for the song brain

Adding music is now a two-step job — copying files in is not enough, because
the fingerprint index and the plans are built, not discovered:

```
.venv\Scripts\python.exe -m songbrain.ingest
```

That is the one command: fetch → autolabel → grid/regrid → analyze → vibe →
plan → fingerprint index, idempotent and restartable, logging per-file failures
to `logs/`. Run it after **every** batch of new songs. Until you do, the new
tracks simply never lock and they play as v2 — which is safe, and silent, which
is why it is easy to forget.

Check it landed before the gig:

* `songbrain/db.npz` exists (the index). Without it SongLock warns once at
  startup and the whole layer stays inert.
* the songs you care about have `songbrain.json` + `showplan.json` beside them
  in their `training_data/<session>/` folder.
* `.venv\Scripts\python.exe eval_show.py --list` names them.

---

## 6. One-time panel setup: lasers + middle heads

### 6.1 Lasers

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

### 6.2 Middle heads (the floor line)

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
nothing reflective downrange. The safe band (section 8) constrains the beam
*within* however you aimed the unit — it cannot rescue a laser bolted pointing
at the dance floor.

---

## 7. Calibration — three bench sessions

Both tools stream Art-Net themselves, so **stop `soundserver.py` and close
QLC+ first**.

### 7.1 Movers — `dmx_calibrate.py`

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

### 7.2 Lasers — `laser_test.py`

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

### 7.3 Middle heads — `dmx_calibrate.py` again, on the floor line

Same tool as 7.1; select a middle head and it follows that fixture's profile:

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

## 8. The safety model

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
them, section 7.2), `LASER_XFLIP_MIN/MAX`, `LASER_STROBE_MAX_HZ` (may only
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
an unpatched floor line is proven to no-op cleanly.

Two more groups run once, because they have no DMX patch to vary:

* **group 10 — timeline.** The whole ceremony state machine: trench → strip →
  convergence → blinks → gasp → the scheduled slam → sustain → tail, the gasp's
  gates, the one-bar abort ease, budget depletion, and the one that matters
  most — at `timeline_conf` 0 every published frame is **field-for-field**
  identical to a server with no song brain at all.
* **group 11 — ceiling realism.** Palette hull compliance (no program may
  invent a colour outside its palette), the depth axis under both
  `booth_at_strip0` wirings, frame-rate invariance at 20 vs 72 fps, the 10 Hz
  strobe rule measured on the wire, and no black frame while the music is loud
  (the gasp being the one licensed exception).

Nineteen PASS lines and exit 0, or it tells you which invariant broke. Run it
after touching anything in `show/`, `dmx/`, `effects/` or the config block — it
takes ~40 seconds and no hardware.

### Does it feel pro? — `eval_show.py`

The flight test proves nothing is broken. It cannot tell you whether the show
is any *good*, because it runs on a synthetic timeline. `eval_show.py` scores
the real thing:

```
.venv\Scripts\python.exe eval_show.py            # 10 songs, timeline on
.venv\Scripts\python.exe eval_show.py --unknown  # + the same songs with it off
```

It takes real songs from the library (stratified across genres), streams each
one's real audio through the real analyzer, hands the Director a *perfect*
fingerprint lock replaying that song's own artifacts, renders the real movers,
lasers, ceiling and triangle, and scores: how far the drop hit landed from the
actual slam (target ≤ 30 ms), whether the gasp happened and lasted a beat, what
fraction of look changes landed on a section boundary, whether the colour stayed
inside the plan's family, how much variety the programs had, whether the strobe
stayed inside its budget, and whether sustain-profile songs sustained. It writes
`logs/eval_show.json` and exits non-zero if a hard target fails.

`--unknown` re-runs the identical songs with `timeline_conf` forced to 0 — the
v2 reactive show — and prints the difference. That difference is the entire
argument for the song brain, as a number rather than a claim. The first sweep
per song is slow (it runs the real analyzer); the result is cached in
`logs/eval_cache/`, so every run after that is fast.

---

## 9. Troubleshooting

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
