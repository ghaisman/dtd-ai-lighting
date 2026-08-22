# AUTHORING.md — how to write a v2.0 timecode show

**Audience:** the choreographer. **Status:** practical guide, written by the
INTEGRATOR against the four landed engines (T1 laser, T2 timecode/director,
T3 lanes, T4 wire logger) and proved by
`docs/shows/_integration_probe.timecode.json`, which is the working example
every snippet below is copied from.

The normative documents are `docs/research/RL-BRIEF.md` (the laws),
`RL-fixture-envelope.md` (what the fixture can do) and `TIMECODE.md` (the
file schema). This file is the part you need at 2 a.m.

---

## 0. The five commands

```
:: does it load, does the annex agree, and what do the laws say?
.venv\Scripts\python.exe -m show.timecode validate  docs\shows\<song>.timecode.json

:: the L1-L16 gate on its own, PASS/FAIL per row WITH THE NUMBER
.venv\Scripts\python.exe -m show.timecode laws      docs\shows\<song>.timecode.json

:: expand every pattern and gesture -> <song>.timecode.expanded.json
.venv\Scripts\python.exe -m show.timecode expand    docs\shows\<song>.timecode.json

:: the show on paper (authority, bed, sections, law verdict, every cue)
.venv\Scripts\python.exe -m show.timecode cuesheet  docs\shows\<song>.timecode.json --write

:: measure the anchors off the WAV and write the .anchors.npz sidecar.
:: REQUIRED before the show can lock, and re-run after ANY edit - the
:: sidecar is keyed on the file's own content.
.venv\Scripts\python.exe -m show.timecode precompute docs\shows\<song>.timecode.json
```

Render it through the real Director and read the wire:

```
:: the integrator's five wire assertions, on the probe
.venv\Scripts\python.exe logs\gate\wire_harness\integration_probe.py

:: the full RL-BRIEF section 5 wire gate on the shipped shows
.venv\Scripts\python.exe logs\gate\wire_harness\wire_gate.py --loo lasers
```

A file whose name starts with `_` is **never armed**: `load_registry`
skips `docs/shows/_*.timecode.json`. Draft there, rename when it is ready.

---

## 1. File layout

```json
{
  "song": "INZO - Overthinker",
  "source_file": "music/INZO - Overthinker.wav",
  "duration_s": 268.0,

  "authority": "exclusive",
  "bed": {"regime": "A", "level": 0.25},
  "strobe_budget_s": 12.0,
  "laser_palettes": {"bloodmoon": {"c1": "red", "c2": "pink",
                                   "bed_hue_deg": 345}},
  "lanes_file": "inzo_overthinker_timeline.json",
  "lane_map": {"drop2": {"wub": "size", "snare": "gate", "kick": "x"}},

  "grid": {"bpm": 90.0, "downbeat0_s": 0.0013,
           "beats_per_bar": 4, "constant": true},
  "hard_lock": {"confirm_n": 1, "tol_ms": 60,
                "anchors": [{"t": 69.335, "feature_note": "first slam ..."}]},
  "sections": [
    {"name": "drop2", "kind": "drop", "rank": 1,
     "from": {"bar": 68}, "to": {"bar": 76}}
  ],
  "cues": [ ... ]
}
```

* **`authority: "exclusive"`** is the whole point: between `LOCKED_HARD`
  and show end nothing the show did not write may change the room. The
  hero scheduler, the three ring rotations, the drop envelope, the fallback
  moments, the palette rotator and the structural look engine all stand
  down. Measured on the probe: **0 unrequested state changes.**
* **`bed`** — `regime: "A"` is the hard 25 % ceiling on movers + ceiling +
  triangle. Author `movers.dim`, `ceiling.dim` and `triangle.dim` at bar 0;
  the validator refuses a show that leaves any of the three unpinned.
* **`grid`** is copied verbatim from the annex's `bpm` block. `constant`
  must be `true`.
* **`sections`** are the metering buckets. Every density floor, every
  anti-periodicity window and the escalation score is per section, so a
  section with the wrong `kind` is worse than no section. Kinds: `intro`
  `speech` `ambient` `groove` `verse` `breakdown` `build` `drop`
  `drop_body` `fill` `outro` `void`. `rank` is the drop rank (L15).
* **`lanes_file`** names T3's transcribed onset annex. Without it the
  onset-grid patterns have nothing to sit on.
* Any key beginning with `_` is a comment. `at` is `{"bar": n, "beat16": k}`
  (beat16 counts SIXTEENTHS from the bar line) or `{"t_s": 202.728}` for an
  instant the grid cannot say. `t_s` is never snapped.

### Sidecar files the loader writes beside yours

| file | what |
|---|---|
| `<song>.timecode.expanded.json` | every pattern and gesture step, with its instant, unit, dimension, value and source cue. **Read this.** It is what fires. |
| `<song>.timecode.anchors.npz` | the measured anchor expectations. Re-run `precompute` after every edit. |
| `<song>_show.md` | the cue sheet, from `cuesheet --write` |

---

## 2. The three layers

**STATEMENT** (`lasers.state`) — the per-unit base the beams hold until the
next one. Eleven dimensions, all optional; a statement re-bases only what it
names, which is what makes "same fan, new colour" one line.

```json
{"at": {"t_s": 181.168},
 "label": "DROP 2 scene, built BEHIND the dark window",
 "track": "lasers", "action": "state",
 "params": {"unit": "both", "lit": true, "pattern": "fan", "color": "c1",
            "size": 0.60, "x": 0.30, "y": 0.55, "angle": 0.0,
            "symmetry": "mirror"}}
```

Fields: `unit` (both/L/R) · `lit` · `pattern` · `color` · `flow` · `size` ·
`x` · `y` (ROOM space, 0 = house left) · `angle` **or** `spin {v, ccw}` ·
`yflip` · `wave` · `draw` · `symmetry` · `canon_offset` · `palette`.

Symmetries: `mirror` `unison` `opposed` `crossed` `canon` `solo_L` `solo_R`.

**TICK** (`lasers.pattern`) — a bar-length deterministic step sequencer,
expanded at LOAD into ordinary per-step events.

**GESTURE** (`lasers.gesture`) — one of the 15 macros in
`docs/shows/_gestures.json`, expanded the same way.

A **fourth** form exists for the one hit the grammar cannot say:
`lasers.step`, one expanded step written by hand. Use it for genuinely
off-grid notes and for authored darkness.

```json
{"at": {"t_s": 180.5013},
 "label": "the void before DROP 2 - lasers out for the lowpass gate",
 "track": "lasers", "action": "step",
 "params": {"dim": "lit", "value": 0, "dur_ms": 833.3}}
```

A hand-written step that was authored ON a transcribed onset may **declare
the lane it answers** with `"onsets": "wub"` (kick / snare / wub / vocal /
lead). It changes nothing the renderer sees; it tells L7b to price the step
with the other events of that lane against the lane's OWN onset histogram,
exactly as an onset-grid pattern is priced, instead of lumping it into the
bar-grid residual. A generator that derives its ticks from the
transcription (Overthinker's drop rides) must declare them, or a tick layer
that answers 18.6 onsets per bar reads to the law as a metronome.

```json
{"at": {"t_s": 72.8468},
 "label": "tick drop1 bar 27 slot 5: wub -> aperture stab 0.86 (bass lvl 0.70)",
 "track": "lasers", "action": "step",
 "params": {"dim": "size", "value": 0.86, "dur_ms": 150, "env": [0, 1, 5],
            "onsets": "wub"}}
```

---

## 3. Lane names

| track | lanes |
|---|---|
| `lasers` | `size` `size_follow` `gate` `color` `x` `y` `angle` `yflip` `draw` `pattern` `lit` `canon` `freeze` `symmetry` |
| `movers` | `dim` `pose` `flash` |
| `ceiling` | `dim` `flash` `program` |
| `triangle` | `dim` `flash` |

The bed answers notes only as the rhythm echo — a dimmer chase while the
lasers hold. Never geometry, and never a lane the lasers are playing in the
same bar (L2).

---

## 4. Pattern grammar

```json
{"at": {"bar": 66}, "label": "build: size ladder into the gate",
 "track": "lasers", "action": "pattern",
 "params": {
   "len_bars": 2, "repeat": 1, "grid": 16,
   "lanes": {
     "size": {"unit": "both", "base": 0.30, "hit": 0.80, "env": [0, 2, 6],
              "steps": ["3.4.5.5.6.6.7.7.", "8.8.9.9.x.x.x.x."]},
     "gate": {"unit": "alt", "ms": 60,
              "steps": ["................", "....x...x......."]}
   }}}
```

`len_bars` × `repeat` is the window. `grid` is steps per bar — **16** in
4/4, **12** in a 3-beat bar. One character per step; a list of strings is
one string per bar (and `|` also separates bars). **A step string that does
not fill its window is a load error** — a miscount is a rhythm you did not
write.

### Step characters

| char | meaning |
|---|---|
| `.` | rest |
| `x` | hit at the lane's `hit` |
| `1`–`9` | hit at `base + (hit − base)·n/9` |
| `0`–`9`,`a`–`f` | on `x` / `y` / `angle` lanes: 16 positions across `range` |
| `-` | **extends the previous event** (no new event) |
| `_` | forced return to `base` |
| `s` | on a `gate` lane: a burst at `hz` for `ms` |
| `0` / `1` | on `yflip` / `lit`: the value |

Lane keys: `unit` · `base` · `hit` · `range` (position lanes) ·
`env` = `[attack, hold, release]` in FRAMES (size lanes) · `ms` / `hz`
(gate lanes) · `tokens` (colour / pattern / pose / program / flash lanes,
which spell their values out so the cue sheet reads).

`unit` ∈ `both` / `L` / `R` / `alt` (alternate per hit).

### The onset grid — the reason this rebuild exists

Replace `grid: 16` with `grid: {"onsets": "<lane>", "quantize": 32}` and the
step string is applied to **T3's transcribed onsets** in the window instead
of to grid slots. The response lands on the SOUND.

```json
{"at": {"bar": 68}, "label": "tick: the bass owns the aperture",
 "track": "lasers", "action": "pattern",
 "params": {"len_bars": 8, "repeat": 1,
   "grid": {"onsets": "wub", "quantize": 32},
   "lanes": {"size": {"unit": "both", "base": 0.45, "hit": 0.88,
                      "env": [0, 2, 6], "steps": "x96x9x."}}}}
```

Onset lanes available (from the annex): `kick` `snare` `wub` `wub_lfo`
`vocal` `lead`. `kick`/`snare` are **band roles** (30–110 Hz transient,
180–450 Hz + 2–8 kHz crack), not a drum-kit taxonomy — a layered kick+clap
is in both.

The step string cycles over successive onsets, so `"x96x9x."` answers six of
every seven and skips the seventh. **The skip is positional, not by
distance**: this is the one place the grammar is weaker than a hand, and it
is why L5 and L7b pull against each other (see §8).

### `size_follow` — the aperture tracks the bass LFO

```json
"size_follow": {"unit": "both",
                "follow": {"lane": "wub_lfo", "amp": 0.25}}
```

One event per extremum, and it **switches rate when the bass does**. Where
the annex publishes no LFO segment for a bar, fall back to
`grid: {"onsets": "wub"}` — do not invent a rate T3 refused to measure.

### `vary` — variety without randomness

```json
"vary": {"cycle": ["A", "A", "B", "A"],
         "B": {"lanes": {"dim": {"steps": ["x...4...x...9...", "..."]}}},
         "swap_units_every_bars": 4,
         "cycle_beats": 3}
```

* `cycle` picks a named sub-pattern per repetition; a variant overrides
  lanes field by field, so a variant that only changes one step string keeps
  every other lane verbatim.
* `swap_units_every_bars` rotates the L/R roles.
* `cycle_beats` re-phases the lane on an odd cycle — **3 against a 4-beat
  bar** is what L7d asks for, and it needs `repeat` > 1 to have anything to
  re-phase. It only applies to a GRID pattern; in onset mode it is inert.

There is **no randomness anywhere**. Two loads of one file expand
byte-identically.

---

## 5. The gestures

All 19 live in `docs/shows/_gestures.json` as DATA — add a twentieth there,
no engine code (`fan_bounce` and `fan_bounce_x4`, the Y pulse, were the
eighteenth and nineteenth: the user's "bouncing fans" note, 2026-08-22).
A parameter the macro does not `read` is a load error — and so is the mirror
image, an op reading a parameter `reads` never declares. `tests/test_timecode.py`
group 20 asserts `reads` == `defaults` == the set of `$params` the ops actually
consume, for **every** macro in the table.

**Symmetry and per-unit ops (revise_ot_v22 P0-1).** The renderer passes an
excursion's x / angle through the statement's symmetry — mirror → R = 1−x,
crossed → L = max(x, 1−x) / R = min — and only a unit-addressed *state* opts
a dimension out of that. So a `unit: "L"` / `"R"` x op is room space ONLY
under `unison`; anywhere else it is re-mapped (v2.2's two-op wipe rendered
as a unison pan with R pinned at CH13 127). The loader now refuses a
per-unit x/angle op under any other symmetry. `wipe_through`, `white_hit`,
`cross` and `uncross` are one `both` op each and let the symmetry derive the
pair; `split` is the unison-only per-unit macro. An `uncross` must start
under MIRROR at x 0.75 (the same bytes as the held X): emit that state at
or before the gesture instant, and restate x = 0.75 − span at its end.

**Y does NOT have that trap.** `_render_unit` passes x through `sym_pair_x`
and angle through `sym_pair_angle`, and writes y straight into
`pos_room(las, x_room, y_now)` — there is no `sym_pair_y`. So a `unit: "L"`
**y** op is room space under *every* symmetry mode, the loader refuses
nothing (its check is keyed on `dim in (x, angle)`), and `fan_bounce` is
expandable per unit everywhere. What Y has instead is a 24-byte band and a
ladder that is choppy at the SLOW end — priced by **L18**, not by the loader.

| kind | reads (defaults) | what it is |
|---|---|---|
| `wipe_through` | beats 1.0, span 0.4 | ONE `both` ramp +span from the statement's x: under mirror L → house right, R → house left, through each other (under canon R an 8th late) |
| `split` | beats 1.0, span 0.4 | UNISON ONLY: L +span, R −span (per-unit, room space) |
| `flyover` | beats 2.0, to 0.35 | the sheet dives over the room and returns (unison by construction) |
| `stairs` | beats 4.0, steps 8, from 0.2, to 0.8 | eight X steps across a bar |
| `stairs_rt` | beats 2.02, steps 16, from 0.3, to 0.68 | (revise_angst) ONE round-trip ladder: `from` → `to` → `from` in `steps` discrete steps — start it AT the statement's x and it lands back on it (no start jump, no snap back); 16 steps over 2.02 beats at 150 BPM is the 50.5 ms / two-frame step the whiptest measured smooth; ramp_return's apex is f = (n−2)/(n−1), so scale `to` by (n−1)/(n−2) to reach it. One gesture = one event (§5.1) and one excursion |
| `strobe_burst` | hz 6.0, ms 250 | CH1 gate burst over the held shape; grant-metered |
| `black_stab` | frames 3 | the beam out for 2–3 frames |
| `color_snap` | color "c1" | colour jump |
| `white_hit` | frames 4, crossed true, size 1.0 | **impact**: lit + white + full size + crossed |
| `cross` | frames 4 | **impact**: one `both` x 0.75 — the `crossed` symmetry derives L 0.75 / R 0.25 |
| `uncross` | beats 1.0, span 0.4 | ONE `both` ramp 0.75 → 0.75 − span under MIRROR (L 0.75 → 0.35, R 0.25 → 0.65); span/beats ≤ 0.6 |
| `write_on` | beats 2.0, to 63 | CH16 draw ramp — **bench-blocked, do not author** |
| `angle_sweep` | bars 1.0, to 0.5 | CH10 static-angle sweep, extent-protected |
| `solo` | unit "L", beats 1.0 | the OTHER head goes dark |
| `canon` | offset "1/8", bars 4.0 | control marker: R replays L late |
| `freeze` | beats 4.0 | control marker: excursions suppressed |
| `rehit` | size 0.7, color "c1", frames 4 | **impact**: the re-hit stab |
| `fan_bounce` | to 0.20, beats 0.5, steps 5, unit "both" | **G13 THE PULSE** (user, 2026-08-22) — the beat as VERTICAL motion instead of a size stab: CH14 SNAPS to `to` on the instant and climbs back to the statement's own y over `beats` in `steps` holds. The snap is the attack (one frame, a jump), the climb is the recovery, so the accent lands ON the note. ONE counted event. Room space per unit under every symmetry; under `canon` the delayed head replays it at the offset. Author it on a FLAT statement (`fanlike`/`line`/`dot` at angle 0, no spin) — `extent_apply` returns a parked flat shape untouched, so CH8 holds still while CH14 travels; on a `tall` or rotated statement the cap is y/half_span and the shape pumps |
| `fan_bounce_x4` | same as `fan_bounce` | G13b — four bounces on four CONSECUTIVE BEATS from one cue (four counted events). At 4/4 that is the bar; at 3/4 it runs a bar and a beat, so author three `fan_bounce` cues there. `beats` ≤ 1.0 or consecutive bounces overlap on CH14 |

```json
{"at": {"t_s": 202.728}, "label": "KEEPER: DROP 2B - the dragged slam",
 "track": "lasers", "action": "gesture",
 "params": {"kind": "white_hit", "frames": 4, "crossed": true, "size": 1.0}}
```

**Sizing a bounce.** The CH14 band is `LASER_Y_MIN..LASER_Y_MAX` = 8..32 —
**24 bytes** — so amplitude is measured in bytes, not in "y":

```
amp_bytes = |y_statement − to| × 24
D_frames  = ((steps − 1) / steps) × beats × (60 / bpm) × 40
```

Keep **0.5 ≤ amp_bytes / D_frames ≤ 2.0** (the recal ladder: usable from 0.5,
smooth from 1.0, measured to 2.0 and no further), **steps − 1 ≤ amp_bytes**
(or a step renders no byte at all) and **beats × (60/bpm) × 40 / steps ≥ 1**
DMX frame. From a statement at y 0.60 the defaults are 9 bytes over an
eighth: 0.84 bytes/frame at 90 BPM, 1.41 at 150. Two worked settings:

| want | 90 BPM 4/4 | 150 BPM 3/4 |
|---|---|---|
| a **pulse** of a few bytes | `to` 0.45, beats 0.125, steps 3 → 3 bytes, 1.35 b/f | `to` 0.45, beats 0.25, steps 3 → 3 bytes, 1.12 b/f |
| the default 8th | `to` 0.20, beats 0.5, steps 5 → 9 bytes, 0.84 b/f | `to` 0.20, beats 0.5, steps 5 → 9 bytes, 1.41 b/f |
| a hero bounce from y 0.85 | `to` 0.15, beats 0.375, steps 6 → 16 bytes, 1.92 b/f | `to` 0.15, beats 0.75, steps 6 → 16 bytes, 1.60 b/f |
| a **full-band bounce** | `to` 0.0 from y 0.85, beats 0.5, steps 12 → 20 bytes, 1.64 b/f | `to` 0.0 from y 0.85, beats 1.0, steps 12 → 20 bytes, 1.36 b/f |

L18 prices whatever you actually wrote, at the show's own tempo, and names
the number.

`white_hit`, `cross` and `rehit` are **impact** gestures: a state cue at the
same instant is deliberately deferred one DMX frame behind them, and each
one needs a void in front of it (§6).

---

## 6. The laws the validator enforces

`python -m show.timecode laws <file>` prints **59-60 rows** with the number
that decided each (48 before the dynamic-range direction; measured at gate 9
on all six shipped shows and on the integration probe). Under `authority: exclusive` a failed row is an ERROR.

| law | the row, and the number it uses |
|---|---|
| **L1** | no `ceremony.drop`; the only legal `lasers.cue` names are `off` and `authored` |
| **L2** | lasers are ≥ 60 % of the events in every build/drop section |
| **L3** | no `lasers.dim` below 1.0 anywhere; `arm on` + `dim 1.0` authored. CH1 is BINARY — a dim authored as a level is a level nobody will see |
| **L4** | events/bar per section against the table (drop: 6–12 laser, ≥ 8 all-surface, ≥ 90 % of beats touched); **the impact bar** needs ≥ 10 laser and ≥ 16 all-surface events on ≥ 4 surfaces |
| **L5** | one transcribed lane per laser dimension per section; **≥ 90 % of the kick+snare+wub onsets inside drops answered within ±1/32**; no two excursions live on one dimension |
| **L6** | longest statement hold ≤ 8 bars inside a drop / 16 outside; ≥ 4 statement changes per drop; ≥ 3 gesture instants per 8-bar drop window |
| **L7a** | subdivision entropy ≥ 0.75, no slot over 25 %, ≥ 8 distinct slots per 8-bar window |
| **L7b** | modal inter-event gap ≤ 35 %, ≥ 4 distinct gap values |
| **L7c** | never more than 2 identical consecutive bars |
| **L7d** | every drop runs one lane on a cycle coprime with the bar (`cycle_beats: 3`, `repeat` > 1) |
| **L8** | laser-dark ≤ 15 % of a drop; ≥ 1 rest of ≥ 1/8 per 2 bars; **a void of 1/8–2 beats ending on every impact**; every CROSS-class CH4/CH5 change (fan → line) hidden inside a ≥ 1 beat dark window — once the bench has verified `pattern_chop` (it has, 2026-08-21), a change inside ONE extent class (fanlike ↔ fanlike, line ↔ line) is the verified chop and may happen in the light |
| **L9** | white ≤ 4 frames; ≤ 2 distinct hues at any instant |
| **L10** | 2–4 symmetry changes per drop |
| **L11** | every authored name DRY-RENDERS ≥ 1 byte on a real `ZQ03251Laser`; only bench-verified bytes; every laser accent names a moment the laser layer actually consumes |
| **L12** | movers/ceiling/triangle never above `bed.level`; all three have an authored dim |
| **L13** | nothing shorter than 2 frames / 50 ms; ≤ 2 gate bursts per bar, ≤ 0.5 s each; the authored gate seconds fit `strobe_budget_s`; no burst above 8 Hz; **(gate 7) no two CH4/CH5 pattern instants on one unit closer than the bench's `chop_min_note`** — a chop's start, its return and a statement's pattern change are each an instant; `1/16` at 90 BPM is 166.7 ms, rounded DOWN to whole DMX frames = 150 ms (6 frames), so a shape is HELD at least a 16th between switches. Coincident instants (a chop that ends exactly where the next begins) are one switch. The note is an ABSOLUTE time — a 16th of the BENCH session's 90 BPM (tag `chop_note_bpm`, default 90), not of the loaded song's tempo (revise_angst P2-8: at 150 BPM a 16th is 100 ms, under the floor) |
| **L14** | `|authored − rendered|` size ≤ 0.05 after the extent rule |
| **L15** | each ranked drop escalates: score ≥ 1.15 × the previous, strictly more bar-1 events, strictly more distinct primitives, a different bar-1 hash |
| **L16** | the song's keeper instants are authored within ±10 ms |
| **L17** | **DYNAMIC RANGE** (the user's contrast direction, 2026-08-22). Non-drop laser ev/bar against the calm cap — ≤ 1.0 in intro/speech/ambient/outro, ≤ 1.5 in a breakdown, ≤ 3.0 in a groove/verse and in a build BODY, with the **last 2 bars of every build exempt as the approach** (a build shorter than 3 bars is all approach); the **CONTRAST RATIO** drop ev/bar ÷ non-drop ev/bar, an ERROR below 1.5× and a warning below the 2.5× target; the share of non-drop time with any beam in the air (cap 95 %); the longest authored laser rest outside the drops (≥ 1 bar) with every calm section of ≥ 4 bars that carries none named; and the **movers inside every drop**, which must be `0.0` or ≤ 0.05 and are RECORDED per drop as OFF / silhouette / bed |
| **L18** | **THE Y BOUNCE.** Every authored y excursion, split into RUNS (so `fan_bounce_x4` is priced one bounce at a time): it stays inside 0..1 of the 24-byte CH14 band (**error** — out of band is a flat spot at the rail, not a bigger bounce); it moves ≥ 1 byte end to end (**error** — an excursion that does not is `beam_whip` on a new dimension); every step moves a byte; no two steps of one run share a DMX frame; the sweep rate is inside the measured ladder (0.5–2.0 bytes/frame); and the extent cap does not pump CH8 while CH14 travels, dry-rendered on a real `ZQ03251Laser` against L14's 0.05 |

Five more rows are measured on the WIRE, not here (CH1 = 235 on every lit
frame, every event matched to a byte delta, CH1 edges/s, mover dimmer byte,
unrequested state changes) — that is `logs/gate/wire_harness/`.

---

## 7. Do not author these (bench-unverified)

**2026-08-21: the bench session HAS run** (`dmx/laser_bench.json` + config
`LASER_BENCH_VERIFIED` / `LASER_PATTERN_TAGS`). Of the table below only
the **draw lane / `write_on` (CH16)** is still refused. The pattern lane
(chops, one extent class, every hold ≥ 1/16 — the validator's L13 chop row
counts a chop's return and a statement's pattern change as switches too,
so a 125 ms "polygon snap" or a chop that ends 6 ms before the next one is
refused; Overthinker's builder holds every chop a 16th and falls back to an
aperture stab / gate chop / x punch where a 16th does not fit),
`cone`/`ellipse`, `seg16`/`seg32`,
`yflip` and 0.6 x travel are verified and free — and 85 named wheel
shapes with a `desc` each are the palette (read every desc). The Y band
was re-calibrated on 2026-08-21 to **CH14 8–32, 0 = down** (25 steps; it
was 12 steps, 115–127 inverted, when v2.2 was written — `config.py`
`LASER_Y_MIN/MAX/INVERT`): Y steps are smooth at 1 byte/frame but 25
steps is texture, not gesture — author motion in X, size, shape,
symmetry and yflip, and use Y for PLACEMENT (the rule below). Any rotated/spinning statement must be
sized to `dmx.laser.worst_dev_size_cap(y, dev)` (L14).

**Round shapes at angle 0 (revise_ot_v22 P0-2).** The extent table was
measured on the LINE at 45° / 90° (1.833 / 1.986 bands half-length at
size 1.0) and `extent_apply` prices it only when CH10 is rotated — a flat
beam fan or line has no height. Every ROUND or polygonal wheel shape
(ellipse, saw wheel, star, polygons, arches, x_cross, v_shape, the clock…)
hangs below its centre at angle 0 exactly as the rotated line does, and the
engine cannot see it yet (its flat half-span per shape is unmeasured; L14
passes). Until the bench measures the ellipse's flat half-span and the
engine prices it per class, **author every non-fan, non-line shape as if
it were spinning: `size ≤ worst_dev_size_cap(y, 1.0)` (0.50 at the top of
the band), and put it at the top of the band** — Overthinker's builder
refuses any statement, stab, lane or chop over that cap (`check_tall`).
The cheap pattern: the white hit lands on the flat fan at 1.0, the round
shape follows at the cap; a ride carrier sits at 0.50 and the bass pumps a
flat carrier UP (to 0.97) and a round one DOWN (to 0.26), so every chop
inherits a safe size. On the 25-step band height is a placement decision,
not one height for everything — see **Y placement** below.

**Y placement (ot_ylower, 2026-08-21 — the user's room note on v2.2r:
"move the effects a bit lower down in the y range so it doesn't hit the
ceiling as much").** Two kinds of shape, two rules:

* **FLAT shapes** (the beam-fan family, the `line` class, dot rows —
  `extent_class` fanlike / line / dot: no height of their own, no cap)
  are the ones that reach the ceiling at the top of the band. Author
  them **lower by default: y 0.55–0.70** of the band. Overthinker uses
  `Y_RIDE` 0.70 (CH14 25) for the drop ride carriers, `Y_FLAT` 0.60
  (CH14 22) for builds / grooves / tails / the exit, and `Y_HERO` 0.85
  (CH14 28) for a flat HERO bar (the crossed X on the wide fan, a
  gradient hero). The top 15 % of the band (y ≥ 0.85) is for hero
  moments only — a slam bar is one.
* **TALL shapes** (`extent_class: tall` — every closed or 2-D wheel
  shape: ellipse, polygons, stars, saw wheels, circles, arches, frames,
  x_cross, v_shape, two_lines, the scissor's propeller, the clock…) are
  priced by the engine at **size ≤ y / 1.986** (the conservative flat
  half-span, the dev-1.0 row, until the bench's extent step measures
  each shape): 0.50 at y 1.0, 0.41 at 0.85, 0.35 at 0.70, 0.27 at 0.55.
  **A tall shape lowered shrinks.** Keep every tall STATEMENT at the top
  (`Y_TOP` 1.0) where its cap is largest — the blooms at the slams, the
  family carriers, the polygon ladder, the ring / spiral / clock. Write
  `y` explicitly on every statement that changes to a tall pattern; a
  cumulative statement inherits the flat carrier's lower y otherwise and
  the builder's `check_tall` refuses it.
* **A flat carrier that hosts TALL chops** (a fan pair the family chops
  over) sits at **`cap_size(its y)`** — 0.35 at 0.70, 0.41 at 0.85 — for
  the same reason it sat at 0.50 at the top: every chop inherits a size
  under the cap with NO companion size stab, so the tick layer and the
  event counts do not move (Overthinker's drop2b sits AT L4's 12/bar
  cap; a companion per chop would fail it). The bass still pumps the flat
  carrier UP to 0.97. Chops to tall shapes on such a carrier keep the
  carrier's y (a 167 ms flash at 0.35 on a y-0.70 fan is fine; a tall
  STATEMENT at 0.35 is not — that is the shrink the rule forbids).
* A flat ↔ tall carrier swap in the light therefore moves CH14 by 7–10
  bytes at the same instant as the CH4/CH5 switch: it is a cut, not a
  motion, and it rides the shape change. Do not author the y move on its
  own (a 7-byte y step with nothing else changing is a visible lurch).
* Measure it: `logs/gate/wire_harness/ot_ylower_probe.py [before.json]`
  renders both files and reports the lit CH14 histogram per class and
  section, tall frames below the top / over the cap, and the byte diff
  (which must be CH14 + the lowered carriers' CH8 only).

**R and asymmetric shapes (revise_ot_v22 P1-1).** Under `mirror` the
engine hands R the complement angle — CH10 127 = 180° at angle 0 — which
is invisible on a fan, a line or an ellipse and turns a triangle, an arch,
a V or a star upside-down on the right unit; under `unison` R gets 0. Until
the rig check (`arch` on both heads under mirror, then unison) says which
way R is hung, give R an explicit room angle (`{"unit": "R", "angle": 0.0}`
once, and never write `angle` in a later `both` statement) so both heads
draw every shape at CH10 0 — consistent with each other and with the
unison shapes. The table is kept for the history of the gate:

The bench session had never run when this was written. Everything below
was refused by the validator with a named reason; `laser_test.py bench`
prints tonight's list.

| refused | why |
|---|---|
| pattern `cone` | CH5 geo 71 is a GUESS — run `laser_test circle` |
| pattern `pose127` | renders, but retired as a carrier |
| the `pattern` LANE (chops) | the clone's mid-scan CH4/CH5 switch glitch is UNMEASURED — run `laser_test chop` |
| colours `seg16` `seg32` | band centres are guesses — run `laser_test segtest` |
| colours `seg3` `seg4` `rainbow7` `flow_whole` `pattern_default` | never written on this clone |
| the `yflip` lane and `yflip` > 0 | CH12 cleanliness is an assumption — run `laser_test yfliptest` |
| the `draw` lane, `write_on` | CH16 manual bands unconfirmed — run `laser_test drawtest` |
| x travel > 0.4 span per beat | CH13 stepping visibility at 40 fps unknown — run `laser_test whiptest` (measured 2026-08-21: 0.6; config `LASER_X_TRAVEL_MAX_SPAN_PER_BEAT` and `laser_bench.json` carry 0.6 since revise_ot_v22) |

**Verified and free:** patterns `fan` `wide_fan` `line` `dots`; colours
`white` `red` `blue` `pink` `cyan` `yellow` `green` `seg2` `seg8`;
capabilities `gate` `size` `x_step` `y_move` `angle_band` `spin` `flow`
`wave` `colour_stab`.

---

## 8. Traps this probe walked into (read before you author)

1. **The pin is not a statement.** `lasers.arm on`, `lasers.dim 1.0` and
   `lasers.cue authored` go at bar 0 and never change. Everything after
   that is `lasers.state`.
2. **A statement is CUMULATIVE, and `spin` owns CH10.** Once any statement
   sets `spin`, an `angle` event has no byte to move until a later statement
   replaces it. The probe lost an off-grid `angle` hit to exactly this and
   had to author it on `x`. The validator's dry-render dedupes by dimension
   and only probes the FIRST event of each, so it will not catch the second.
3. **A gate chop on a beam that is already out moves nothing.** `gate` is
   deliberately exempt from the same-dimension overlap law, so the validator
   cannot see a chop that lands inside a `solo`, a `lit: 0` void or a
   `room.hold blackout`. Place solos where the chop lane is silent on the
   darkened head.
4. **Build the scene behind the void.** A CH4/CH5 change must sit inside a
   ≥ 1 beat dark window (L8), so author the DROP's `lasers.state` a 16th
   BEFORE the impact, inside the void, and let the impact gesture reveal it.
   Make the void END on the impact instant, not after it.
5. **`unit: "alt"` and `symmetry: "canon"` are the same idea twice.** Under
   canon the right unit evaluates the schedule `canon_offset` beats late, so
   an R-addressed tick lands late as well. Measured, correct, and
   surprising: the probe's R chops arrive 333 ms behind their step.
6. **The schedule LEAD.** The `authored` cue evaluates at
   `song_pos_s + LASER_SCHEDULE_LEAD_S` (0.075 s), so the wire moves 75 ms
   BEFORE the authored instant and the photons land on it. Never
   compensate for it in the file.
7. **L5 and L7b pull against each other.** Overthinker's drops carry ~18.6
   lane onsets per bar. Answering 90 % of them needs ~11 laser events per
   bar, and events that dense sit one sixteenth apart, which puts the modal
   gap at 65–75 % against L7b's 35 % cap. Even the theoretically optimal
   placement (100 % coverage at 9.1 events/bar) measures a 66 % modal gap.
   Author for L5 — answering the music is the point of the rebuild — and
   expect the L7b row to fail on this song until the law is re-priced.
8. **`precompute` after every edit.** The anchors sidecar is keyed on the
   file's content; without a fresh one the show cannot reach `LOCKED_HARD`,
   and nothing fires at all.
9. **Do not seed the lock from an uncalibrated anchor.** `precompute` warns
   when an anchor's evidence peaks more than 40 ms off its authored instant;
   that anchor will pull the position by that much on every play. Drop it,
   or make sure it is not the one `confirm_n` reaches first.
10. **The strobe budget is not yours yet.** The header's
    `strobe_budget_s` is priced by the validator but does not reach the
    room's meter, which keeps billing generative windows while an exclusive
    show conducts. On the probe, 57 of 61 authored gate steps were refused
    and degraded to size stabs. Author gates knowing the CH1 chop may not
    arrive until that is wired (see `logs/gate/engine_integration.json`).

---

## 9. The bed

```json
{"at": {"bar": 66}, "track": "movers", "action": "pattern",
 "params": {"len_bars": 2, "repeat": 8, "grid": 16,
   "lanes": {"dim": {"base": 0.04, "hit": 0.25,
                     "steps": ["x...6...x...4...", "x...9...x...6..."]}},
   "vary": {"cycle": ["A", "A", "B", "A"],
            "B": {"lanes": {"dim": {"steps": ["x...4...x...9...",
                                              "x...6...x...4..."]}}}}}}
```

`hit` never exceeds `bed.level`. The bed is a rhythm echo under the beams,
and the wire proves it: mover dimmer byte max **63** against the cap of 64.

**A bed `dim` step is a LEVEL, not an excursion.** `Director._tc_step`
lands it as `set_dim(surface, value)` and the surface HOLDS that value until
the next step or `dim` cue; the lane's `base` is never re-applied on its
own and `dur_ms` is not a return. So a chase written as `"..6.......x....."`
parks the movers on 0.18 / 0.25 for the rest of the bar, and a ceiling
"hit" of `0.25` on a surface resting at 0.25 moves nothing (the critic's
"49 of 57 ceiling steps are no-ops"). Write every hit or dip as the PAIR
`x_` — the excursion and its forced return to `base` — and rest the surface
where you want it with a `dim` cue:

```json
{"track": "ceiling", "action": "dim", "params": {"level": 0.10}}
{"track": "ceiling", "action": "pattern",
 "params": {"len_bars": 2, "repeat": 3, "grid": 16,
   "lanes": {"dim": {"base": 0.10, "hit": 0.25,
                     "steps": ["x-------_.......", "....x---_......."]}}}}
```

(`-` sustains the hit, `_` is the return.) Movers at 0.25 that DIP
(`base: 0.25, hit: 0.06, steps "..x_............"`) read; movers that sit
at 0.06 because the dip never returned do not, and they are not "at 25 %".

**The one exemption** is a strobe-class accent on the ceiling. You do not
author a dim excursion for it — the engine lifts the surface for exactly the
accent's own duration and drops it straight back:

```json
{"at": {"t_s": 202.501},
 "label": "the pickup 16th - the ceiling answers while the beams are out",
 "track": "accent", "action": "hit",
 "params": {"moment": "white_pop", "surfaces": ["ceiling"],
            "white": true, "dur_ms": 400}}
```

Strobe-class names: `strobe_wall` `white_pop` `strobe` `blinder`
`strobe_burst` `led_strobe` `white_hit` `pre_hit_flash`. One window may not
exceed 0.60 s. Name **one** surface unless you mean both — the exemption is
per surface, and the probe's first draft lifted the triangle by accident.

---

## 10. What "done" looks like

A SHIPPED show, at gate 9 — this is the bar, and all six clear it:

```
READY: 0 failed, 1 warned  (the warn is L11 no-op restatements)
builder re-run byte-identical; expand byte-identical
wire: 0 DMX faults, 0 dead events, two renders IDENTICAL
      0 gate_refused / 0 edge_refused / 0 unverified_refused / 0 travel_clamped
CH14 inside the 8-32 band on every lit frame, 0 below the floor
CH1 in {0, 235} · CH16 = 0 · every lit (CH4, CH5) pair bench-verified
mover dimmer byte max 25 (the 0.10 bed) outside the drops, <= 10 inside them
ceiling above the bed only in strobe-class windows · triangle 0.25 flat
CONTRAST >= 2.5x (drop laser ev/bar over the non-drop rate)
real server: exclusive, lock_state HARD, 0 gate refusals,
             0 unrequested state changes (Angst: 1, the known drop_arc flip)
```

**`_integration_probe.timecode.json` is NOT that bar and no longer reads as one.**
It is a 16-bar Overthinker excerpt frozen before the 0.10 mover bed and before
L17/L18 existed, and on today's tree it reads **NOT READY: 3 failed, 6 warned**
— L14 extent (14 states), L17 contrast (1.10x: a 16-bar excerpt is nearly all
drop, so the ratio is meaningless on it) and L17's mover row (it still rides the
0.25 bed), plus L18 on one y step that moves no byte. It never arms (`_` prefix)
and no suite asserts on it; it is a wire-mesh fixture for
`logs/gate/wire_harness/integration_probe.py`, not a worked example of "done".
Re-cut it from the current Overthinker before quoting it again.
