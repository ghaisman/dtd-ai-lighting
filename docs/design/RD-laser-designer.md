# RD-laser-designer.md — laser pattern design + animation, for 2× ZQ03251

**Audience:** whoever builds the laser half of the show-authoring app.
**Status:** design. Not a contract. The contracts it must obey are
`TIMECODE.md` (the file), `docs/shows/AUTHORING.md` (the grammar),
`docs/research/RL-BRIEF.md` (the laws), `docs/research/RL-fixture-envelope.md`
(the hardware), `dmx/laser_bench.json` + `config.py` (the measurements), and
`docs/shows/CHOREO_PROCESS.md` (the pipeline this app must make *easy*, not
*optional*).
**Written** 2026-08-22 against commit `d9cfdb1`. Every number below was
measured on this tree with `.venv\Scripts\python.exe`; where a number here
disagrees with `config.py`, `dmx/laser_bench.json` or `logs/timecode_gate<N>.json`,
**those win** — they are measurements and this is a note about them.

---

## 0. THE ONE-PARAGRAPH BRIEF

The user asked for "some way to intuitively do laser pattern design and
animation". On this rig that phrase cannot mean what it means in Pangolin
BEYOND, and the design has to say so on its own front page. **The ZQ03251 is a
pattern-select fixture, not an ILDA projector: you cannot draw geometry.** The
authorable space is which of 85 bench-catalogued wheel shapes is showing (CH4
group + CH5 select), its colour band, size, X/Y placement, static angle or
free-running spin, Y-flip, per-unit addressing and one of seven symmetry modes
— all as automation over time, at 40 Hz, inside hard safety rules. So *pattern
design* here is three verbs, and the app is three tools:

| the verb | the tool | § |
|---|---|---|
| **CHOOSE** a shape you have never seen a picture of | the SHAPE BROWSER | §4 |
| **COMPOSE** shapes over time — chops, chases, statements, gestures | the LASER CLIP EDITOR | §5 |
| **SEE** it before the room does, with the safety drawn in | the BEAM-SPACE PREVIEW | §6 |

Everything else in this document is in service of those three, plus the
GESTURE PALETTE (§7) that supplies the ready-made moves, the five-minute drop
walkthrough that is the acceptance test (§8), and the seam that keeps an ILDA
purchase from being a rewrite (§9).

### 0.1 What this app must never do

The pipeline in `CHOREO_PROCESS.md` exists because every stage of it caught a
failure that a gate had already passed. The app makes it fast. It does not
skip it.

| the app MUST NOT | because |
|---|---|
| estimate BPM, downbeats or drop times itself | §1.3 of the process: the verified timeline annex is NORMATIVE, every number carries two independent methods and a ±. The batch songbrain artifact is explicitly UNTRUSTED. The app **requires** `docs/shows/<song>_timeline.json` and reads the grid verbatim |
| invent onsets, or let a lane be authored without the transcription | §1.4: onsets publish on a ≥ 2-of-3 vote across detectors that share no code. The app runs `tools/transcribe_lanes.py`, then **blocks the drop tools until the operator confirms they listened to `logs/gate/lanes_<tag>_click.wav`** — the one stage where a human ear is the gate |
| set `"allow_unverified": true` | that flag is an ERROR on a gate run. An unverified byte is refused with a named reason, and the reason belongs in the UI |
| write `docs/shows/<song>.timecode.json` without re-running `expand` and `precompute` | the anchors sidecar is keyed on the file's own content. A stale one means `LOCKED_HARD` is unreachable and **nothing fires at all** |
| arm a draft | files named `_*.timecode.json` are skipped by `load_registry`. The app drafts to `_<song>.timecode.json` and "Ship" is a rename |
| compensate for the 75 ms schedule lead | `LASER_SCHEDULE_LEAD_S = 0.075`: the wire moves 75 ms before the authored instant so the photons land on it. The preview *shows* the lead; the file never carries it |
| replace the adversarial critic or the wire gate | `laws` is the file, `wire_gate.py` is the render, `drive9.py` is the room. Two critics returned NOT READY on shows whose law table said READY. The app surfaces the last wire result **with its date and a staleness warning**, and prints the command |
| re-implement any law, byte formula, cap or refusal in JavaScript | §3. Every number the UI shows is a Python call into the shipped engine |

---

## 1. THE GROUND TRUTH THE UI HAS TO SHOW

Confirmed on this tree, not quoted from memory.

### 1.1 The wheel

`dmx/laser_bench.json` carries **85 pattern entries**. Live state after the
2026-08-21 bench session (`config.LASER_BENCH_VERIFIED` unlocks `cone`):
**84 authorable, 1 refused** (`pose127`, "retired carrier, not authorable").

| facet | count |
|---|---|
| CH4 group | `geo` 42 · `edge` 21 · `dots` 22 |
| `extent_class` | **`tall` 62** · `line` 11 · `fanlike` 11 · `dot` 1 |
| `desc_source` | **`user 2026-08-21` 8** · `(inferred)` **77** |

**That last row is the whole design problem.** Only eight of the eighty-five
descriptions come from somebody looking at light on a wall (`line`, `ellipse`,
`plus`, `two_wide_rectangles`, `segmented_circle`, `thin_plus`,
`fan_with_fill`, `dashed_line_fan`). The other seventy-seven descriptions were
inferred *from the shape's own name*. A preview drawn from those descriptions
is therefore a guess about a guess, and §4.1 makes both levels visible rather
than hiding them behind an icon.

**A second trap, live in the tree:** `config.LASER_PATTERN_TAGS` still carries
the wizard's session strings, which call almost everything `fan ... (fanlike)`.
`dmx/laser_bench.json`'s `extent_class` is the one the engine reads and the one
that was corrected to `tall` for 62 selects in `logs/gate/engine_tall_report.md`.
**The UI reads the bench table, never the tag strings.**

### 1.1.1 Two taxonomies, and they are NOT the same — get this right or the UI lies

This is the single easiest thing to get wrong in a shape browser, and it was
verified on this tree rather than assumed:

| taxonomy | source | values | what it decides |
|---|---|---|---|
| **SAFETY CLASS** | `extent_class` in the bench table | `tall` 62 · `line` 11 · `fanlike` 11 · `dot` 1 | **the size cap.** A `tall` shape hangs below its centre at every rotation *including 0*, so it is charged the dev-1.0 half-span and shrinks as it is lowered. A `fanlike` / `line` / `dot` shape has no height of its own at angle 0 and carries no cap |
| **CHOP FAMILY** | `laser_pattern_class()` → `extent_family()`, which folds **`tall` → `fanlike`** | `fanlike` **73** · `line` **11** · `dot` **1** | **whether a CH4/CH5 change may happen in the light.** L8 asks whether the chop stays inside one *kind of picture*; the `tall` split was a fact about *height*, and it did not change which family of looks a shape belongs to |

So `fan → star` is a **legal lit chop** (both fold to `fanlike`), while
`fan → line` and `fan → dots` are **cross-family** and must hide inside a ≥ 1 beat
dark window. The wire bears this out: the same render reads *175 literal
fan → saw-wheel switches in the light — one extent FAMILY to the engine, which
refused 0.* A browser that greys `star` because it is `tall` would be wrong, and
would cost the designer the entire tall half of the wheel.

The size cap is still charged on that chop — which is why a `tall` chop over a
carrier wider than the flat cap gets a **companion size stab** (§5.10), not a
refusal.

### 1.2 The channels the author owns

| CH | what | what the UI exposes |
|---|---|---|
| 1 | main switch, **binary 0/235** | `lit` and `gate` lanes. **There is no dimmer.** The preview must never draw a brightness ramp |
| 2 | colour, jumps never fades | `color` lane: white red blue pink cyan yellow green · seg2 seg8 seg16 seg32 |
| 3 | colour flow, forward band only | `flow`, a statement key — texture, not a hit |
| 4 | graphics group, **always < 192** | implicit in the shape name |
| 5 | pattern select — **the wheel** | `pattern` lane + the shape browser |
| 8 | size, `int(v·255)` then extent-capped | `size` lane. The one truly continuous channel and the workhorse |
| 10 | `0–127` static angle (**the only phase-lockable rotation**) · `128–220` spin (texture, never a hit) | `angle` **or** `spin` — a statement that sets `spin` owns CH10 and a later `angle` event has no byte to move |
| 12 | y-flip, `0` ↔ `127` | `yflip` lane — the cheapest "something changed" there is |
| 13 | x position, instant galvo, no slew | `x` lane, travel capped at **0.6 span/beat** |
| 14 | y position, clamped into the band | `y` lane |
| 15 | x wave gears | `wave`, a statement key |
| 16 | gradual draw | **REFUSED** — `draw_verified` is false, so `write_on` may not be authored |
| 6/7/9/11 | dynamics, auto-scale, x-flip | never written. `CH6 ≤ 1`, `CH9 == 0`, `CH11 == 0` |

Both units, Art-Net universe 0: `laser_l` @ 450, `laser_r` @ 470 (`mirror=True`).

### 1.3 The safety numbers the UI draws

```
LASER_Y_MIN = 8   LASER_Y_MAX = 32   LASER_Y_INVERT = False   (0 = down)
```

**25 authorable values out of 128, a 24-byte span, all of it in the bottom
quarter of CH14.** Y is placement, not gesture: at the gate-7 calibration eight
flyovers and two descents were deleted because a statement re-base moved CH14
by 1–5 bytes and was invisible.

The extent rule, measured (`LASER_EXTENT_RULE = [(0.15, 0.050), (0.65, 1.833),
(1.01, 1.986)]`), gives the size cap a `tall` shape gets at each height — the
numbers the browser and the preview print, computed live by
`dmx.laser.worst_dev_size_cap(y, 1.0)`:

| y | 1.00 | 0.85 | 0.70 | 0.60 | 0.50 | 0.25 |
|---|---|---|---|---|---|---|
| cap | **0.502** | 0.416 | 0.353 | 0.290 | 0.251 | 0.126 |

**A tall shape lowered shrinks.** A flat shape (fanlike / line / dot) has no
height of its own at angle 0 and carries no cap — which is why the flat family
is the one that hits the ceiling, and why the builder's placement constants are
`Y_TOP 1.0` (tall statements + slam bars), `Y_HERO 0.85`, `Y_RIDE 0.70`,
`Y_FLAT 0.60`.

Timing floors, all of them UI constraints and not error messages:

| floor | value | where it bites |
|---|---|---|
| DMX frame | 25 ms @ 40 Hz | nothing is authorable at 1 frame |
| minimum event | **2 frames / 50 ms** | every step's minimum width |
| gate floor | **3 frames / 75 ms** (`gate_min_frames`) | CH1 chops |
| **pattern chop** | **150 ms / 6 frames** (`chop_min_note` 1/16 at the bench's 90 BPM, rounded DOWN to whole frames) | *every* CH4/CH5 instant on one unit — a chop's start, its return, and a statement's pattern change |
| strobe | ≤ 8 Hz config under a hard 10 Hz house rule; ≤ 2 bursts/bar; ≤ 0.5 s each | gate lane |
| x travel | **0.6 span/beat** | x curves |
| y sweep | usable 0.5, **smooth 1.0–2.0 bytes/frame** | y curves (L18) |
| angle sweep | usable 0.5, **smooth 1.0–4.0 half-turns/bar @ 90** | angle curves |
| spin | smooth from 0.15 | the spin field |

### 1.4 The three layers, which are the app's data model

From `docs/shows/AUTHORING.md` §2, and from the show the user praised:

* **STATEMENT** — `lasers.state`, the persistent per-unit base. Eleven optional
  dimensions; a statement re-bases only what it names. Changes every 4–8 bars
  in a drop, ≤ 16 outside one.
* **TICK** — `lasers.pattern`, a bar-length deterministic step sequencer,
  expanded at load into ordinary per-step events. One event per transcribed
  note.
* **GESTURE** — `lasers.gesture`, one of the 19 macros in
  `docs/shows/_gestures.json`.
* plus **`lasers.step`**, one hand-written expanded step, for genuinely
  off-grid notes and for authored darkness.

The clip editor (§5) is exactly a visual editor for those four things over one
passage of time.

---

## 2. WHAT THE RESEARCH SAYS, AND WHAT TRANSFERS

### 2.1 Pangolin BEYOND / QuickShow — the reference implementation

**QuickShow's cue grid** is 60 cues per tab, up to 32 tabs (~1,920 cues), each
triggerable by a keyboard letter printed in the cell's corner, and **each cue
previews on hover**. A cue can hold a frame, an animation, text, an abstract, a
timeline show, a beam sequence, a DMX sequence, or a *capture* of many other
cues fired together.

**BEYOND's timeline** is the part that matters here. Tracks are Image, A/V or
**Bus** (effects applied to a group of tracks). *Each track holds one or more
LINES — the main line carries content, additional lines carry effects, and
BEYOND executes effect lines top to bottom.* Events are containers for cues and
effects with a start and an end; cues inside them are either **local** (owned by
the event) or **referenced** (a pointer into the cue list). Snapping has three
strengths (strong magnet / medium magnet / off), and up to 500 colour-coded
**time markers** double as snap targets — moving a marker moves every event
snapped to it.

**BEYOND's effects** are the automation model: *oscillating* effects run
between a Start and a Finish, *key* effects interpolate a sequence of key states
on their own small timeline, *static* effects substitute a value. Every effect's
duration is set **either in seconds (clock icon) or in beats (metronome icon)**;
`Delay` is phase in percent; `Damping` decays amplitude as the effect runs; and
the waveform menu offers linear, accelerate, decelerate, **ping-pong, discrete
steps, random and a hand-drawn custom wave**.

**What transfers, verbatim:**

1. **The effect stack per track, executed in order.** Our lane stack is exactly
   this, and our expansion order is already deterministic and documented.
2. **Duration in beats, not seconds, as the default.** Our whole grammar is
   already bar/beat16 based, with `t_s` as the escape hatch.
3. **Ping-pong and discrete steps as first-class waveforms.** We have both, and
   they are already named: `ramp_return` is ping-pong, `ladder` is discrete
   steps. The UI should use BEYOND's vocabulary, because the user may already
   know it.
4. **Hover-preview on every cue tile.** The shape browser and the gesture
   palette both need it (§4, §7).
5. **Markers that own the events snapped to them.** Ours are better and already
   exist: the transcribed onsets and the annex landmarks. Snapping to a *sound*
   rather than to a *time* is the entire thesis of this pipeline.
6. **Referenced vs local cues.** Our equivalent: a clip's lanes are local; the
   gesture macros and the shape names are references into shipped data files.

**What does NOT transfer:** BEYOND's frame editors, its 2,000-cue graphics
library, its 3D tools and its abstract generators are all *point-space* tools.
We have no point space. Building an approximation of them would be the single
biggest way to waste this project's time.

### 2.2 LSX, Mamba, LaserOS

LSX is a timeline-first tool built on Laser Design Studio, known for procedural
frame generation and layered animation effects. Mamba Black's design principle
is the one worth stealing: *while working on the timeline the screen shows
timeline tools, and when an effect is selected the same screen switches to
effect tools — no pop-ups, no overlaying windows.* For a tool used at 2 a.m.
with a track running, that is worth more than a feature.

### 2.3 ILDA, and what a "frame" is

The ILDA Image Data Transfer Format stores **points**, not vectors: each point
carries X/Y (and Z in format 0), a colour index or RGB, a **blanking bit**
(bit 14; 0 = laser on) and a last-point bit. Frames have variable point counts
and therefore variable frame rates unless padded with blanking points. This
matters in §9 — it is the shape of the data our `pattern` token lane would
point at if an ILDA projector ever arrives, and it is why "arbitrary geometry"
is a renderer and not a feature.

### 2.4 The lighting industry's answer to "a wheel with no pictures"

This is the closest analogue to our actual problem, and it has a standard.
GDTF's **Annex E, Wheel Slot Image Definition** specifies that gobo / animation
/ colour wheel slots each carry a **PNG with an alpha channel**, transparent
background, opaque image, stored in a `wheels/` subfolder of the fixture file.
Consoles show the slot *name* when the image is missing, and MA forum threads
titled "GDTF import, where is the gobo visualization" are exactly our situation:
the labels arrive, the bitmaps do not, and the operator programs blind.

**The transfer is direct.** Our 85 CH5 selects *are* a gobo wheel with no media.
So: (a) draw a stylised approximation now, marked as one; and (b) build the slot
for a real image from the start, so that one bench evening with a phone camera
upgrades the whole browser from guesses to ground truth, one shape at a time
(§4.5).

### 2.5 DAWs, samplers and modular

* **Ableton clip envelopes** distinguish **automation** (defines the absolute
  value, drawn red) from **modulation** (influences a defined value, drawn blue),
  and lets both address one parameter. Our statement/lane split is the same
  distinction — a statement is the absolute base, a lane's `base`/`hit`
  excursion modulates it — and the UI should colour them the way Ableton does,
  because the semantics are identical.
* **Elektron parameter locks** are the model for our step grid. A p-lock assigns
  a parameter value *to an individual step*; **machine locks** even change the
  sound engine per step. Our `pattern` lane is literally a machine lock: the step
  string changes *which shape the fixture draws* on that step. Elektron's **trig
  conditions** are the feature we consciously do *not* copy — they are
  conditional and probabilistic, and this file format forbids randomness outright
  ("two loads of one file expand byte-identically"). Our answer to the same need
  is `vary.cycle` and `cycle_beats`.
* **Serato's multicolour waveform** colours each time slice by its spectral
  energy (red = lows, green = mids, blue = highs) via STFT, and greys the muted
  parts in Stems view. The user asked for this by name. For the laser half it
  matters because our onset lanes *are* band roles — `kick` is a 30–110 Hz
  transient, `snare` is 180–450 Hz + 2–8 kHz — so the lane colours and the
  waveform colours must be the same colours. A designer should see the red band
  spike and the kick lane tick in one glance.

### 2.6 The craft that decides whether it looks professional

From `RL-lasershow.md`, and it is what the meters in §5.11 measure: three
simultaneous layers at three rates; **hierarchy, not equality** ("every note is
ASSIGNED, not every note is LOUD"); *"Hit the beat, the off beat. But wait for
the last possible moment. Then save something for the next drop"* (Ed Warren);
**two colours maximum**; **space is a note**; and the anti-pattern checklist
whose first four entries — constant motion with no rest, a tick lane at a fixed
subdivision while the bass changes LFO rate, the same gesture three turnarounds
running, and symmetry that never changes — are all things the app can *see* and
should say out loud.

---

## 3. ARCHITECTURE: WHERE THE NUMBERS COME FROM

One rule, and it decides most of the rest:

> **The front end computes nothing. Every cap, every refusal, every rendered
> byte, every law row is a call into the shipped Python.**

That is affordable. Measured on this tree, on the full Overthinker show
(725 source cues → **1386 expanded events**):

```
load_show()      0.29 s   (cold; the parse + the annex + the gesture registry)
check_laws()     0.07 s   60 rows, including the L11 dry-render against a real ZQ03251Laser
```

**Seventy milliseconds for the entire law table.** So the app runs the *real*
validator on every idle after an edit, and the meters in the UI are not
approximations of the laws — they *are* the laws.

### 3.1 The processes

```
browser  ──HTTP/WS──►  designer backend (FastAPI, house style of soundserver.py)
                          │
                          ├─ show.timecode        load / expand / laws / validate / cuesheet / precompute
                          ├─ dmx.laser            preview_extent, worst_dev_size_cap, GROUP_BANDS, the bands
                          ├─ dmx.laser_authored   preview_state, resolve_pattern/color/capability, expand_gesture
                          ├─ dmx/laser_bench.json the 85 shapes + colours + capabilities
                          ├─ docs/shows/_gestures.json     the 19 macros
                          └─ <song>_timeline.json          the annex: grid, landmarks, onset lanes
                          
                       ──HTTP──►  soundserver.py (the ONE Art-Net owner)
                                     POST /show/timecode/{song}/preview/{t}
```

**One Art-Net owner, always.** The app never opens a second sender on universe 0.
Live audition (§4.5, §6.7) routes through the running `soundserver.py`; when it
is not running the app says so and offers the `laser_test.py` REPL path with the
same warning the room test script already carries ("close QLC+ and anything else
sending Art-Net").

### 3.2 The two files

| file | owner | read by the engine? |
|---|---|---|
| `docs/shows/<song>.timecode.json` | **the compiler's output — the authority** | **yes** |
| `docs/shows/<song>.design.json` | the app's working document | **never** |

The design file holds what the show file has no place for: clips, lane UI state,
curve breakpoints, intent notes, the per-bar WHY column. It compiles to the show
file by a pure, deterministic function — the same contract `_build_<song>.py`
already lives under ("re-running it produces a byte-identical file"). The
compiler also writes the sidecars the process expects: `<song>_show.md` (via
`cuesheet --write`) and the per-bar plan sheet that `_build_*_plan.json` already
carries.

### 3.3 Round-trip: the app must open the six shows that already exist

Six shipped shows were authored by Python builders. The app is useless if it
cannot open them.

* **Import** reads `<song>.timecode.json` + `<song>.timecode.expanded.json` and
  places every cue on the timeline. Cues the importer recognises as a clip (a
  `lasers.pattern` cue, its surrounding `state`, the gestures inside its window)
  are folded into a clip; **everything else stays a RAW CUE** and is emitted
  verbatim in its original position.
* **Acceptance test (§10):** import `inzo_overthinker.timecode.json`, change
  nothing, export — **the diff must be empty**, and `expand` must produce a
  byte-identical expansion. A lossy importer is worse than no importer, because
  it silently rewrites a show that passed a gate.

### 3.4 What the app displays about cost, everywhere

Every density law is priced in EVENTS as `RL-BRIEF` §5.1 defines them: **a sweep
counts as ONE event**, **a follow lane counts one event per extremum**, and
darkness is counted physically. A designer who does not know that pricing will
fight the meters all night. So every clip, lane, curve and gesture shows its
**event cost** next to its content, and the timeline offers two counts side by
side — **authored events** (what `laws` prices) and **wire byte-changes** (what
`wire_gate.py` counts). They legitimately differ; the gap is the dynamic-range
direction working, and the UI should say that in a tooltip rather than let
someone "fix" it.

---

## 4. THE SHAPE BROWSER

### 4.1 The honesty architecture: three chips, three kinds of truth

Every shape tile carries three chips, visually distinct because they have
completely different epistemic status:

| chip | example | what it is |
|---|---|---|
| **IDENTITY** — solid, monospace | `geo 96` | a **fact**. The CH4 group and the CH5 byte that go on the wire. Never uncertain |
| **LOOK** — outlined | `desc: inferred` / `desc: user 08-21` / `photo` | a **claim about the light**. 8 of 85 came from someone looking at a wall; 77 were inferred from the shape's own name |
| **SAFETY** — filled, warning-coloured for `tall` | `tall · cap 0.35 @ y 0.70` | a **measured constraint**, from the bench table and `worst_dev_size_cap()`. Binding even when the look chip is wrong |

The preview glyph sits inside a **hatched frame** and is *never* rendered
photographically. Two frame styles carry the two doubt levels:

* **solid frame** — the desc was written by the user after looking at the rig
  (8 shapes: `line`, `ellipse`, `plus`, `two_wide_rectangles`,
  `segmented_circle`, `thin_plus`, `fan_with_fill`, `dashed_line_fan`).
* **dashed frame** — the desc was inferred from the name (77 shapes). Hovering
  shows the exact desc string and the words *"inferred from the shape's name;
  nobody has confirmed this is what the fixture draws."*

The word **APPROX** sits in the corner of every glyph that is not a photo. It
does not fade out once the user is used to it. It is the difference between a
tool that is honest and a tool that puts a `star` where the designer expected a
`four_point_star` in front of a room.

### 4.2 The preview drawing rules

A preview is a **stylised vector approximation generated from a checked-in
recipe**, not from a runtime interpretation of the desc string. The recipes live
in `dmx/laser_preview.json`, beside the bench table, with the same precedence
idea: a bench night that corrects a shape is a one-line **data** edit, never a
code change, and the correction is diffable in git.

**The drawing space.** A unit box, x ∈ [−1, +1], y ∈ [−1, +1], centre (0,0).
Flat shapes are drawn on the baseline y = 0 with *zero drawn height* — that is
not a stylistic choice, it is the physical claim the `fanlike` / `line` / `dot`
classes make. Tall shapes are drawn with real height about the centre.

**The primitive vocabulary** — nine generators; each of the 85 shapes is one
call:

```
fan(n, spread, dash)        n rays from a virtual apex at (0, +1.6) down to a
                            baseline of n points spaced across [-spread, +spread]
                            at y = 0. dash = k breaks each ray into k segments.
bar(len, style, rows)       horizontal segment(s) on y = 0 (or two rows offset
                            ±0.25 when rows = 2). style: solid | dashed(n) |
                            endpoints | squares(n) | rect(h) | frame
dotrow(n, spread)           n points evenly across [-spread, +spread] at y = 0
ring(rx, ry, mod, style)    ellipse; mod: none | wave(k,a) | saw(k,a) |
                            spike(k,a); style: solid | dashed(n) | dotted(n) |
                            segmented(k, gap) | points(n)
arc(rx, ry, a0, a1, style, legs)   arc; legs = true drops vertical legs (the arch)
poly(n, r, phase, style)    regular n-gon; style: solid | vertices(dot) |
                            dots_only | dotted(n)
radial(n, kind, r)          kind: petal | blade | arm | hand | ring_of(shape)
spiral(turns, r)            archimedean, centre outward
special(name)               heart | picture_frame | four_squares | hourglass
```

**The nine visual families — all 85 shapes.** The *visual* family and the
*safety* class are different taxonomies and are allowed to disagree; that
disagreement is data, and §4.3 shows both.

**FAN — 10 shapes, all `fanlike`.** `fan(n, spread, dash)`, drawn flat. The
user's own words for `dashed_line_fan`: *"a spread of beams that reads as a row
of dashes from the side."*

| shape | byte | n | spread | dash | note |
|---|---|---|---|---|---|
| `fan` | edge 51 | 10 | 0.85 | 1 | the field-verified drop/groove carrier |
| `wide_fan` | geo 158 | 12 | 1.00 | 1 | the RB2 wide carrier |
| `fan_with_fill` | edge 20 | 10 | 0.85 | 3 | user: *"practically the same look as `dashed_line_fan`"* |
| `dashed_line_fan` | edge 40 | 8 | 0.85 | 3 | user-observed |
| `finer_dashed_line_fan` | edge 52 | 12 | 0.85 | 3 | |
| `even_finer_dashed_line_fan` | edge 60 | 16 | 0.85 | 3 | |
| `finest_dashed_line_fan` | edge 72 | 24 | 0.85 | 3 | |
| `two_dashed_line_fans` | edge 120 | 2 × 6 | ±0.85 | 3 | two clusters |
| `two_dashes_on_the_same_level` | edge 32 | 2 | 0.45 | 1 | |
| `pose127` | geo 127 | — | — | — | **REFUSED**: greyed, not hidden |

**BAR — 11 shapes (5 `line`, 6 `tall`).** `bar(...)`, drawn flat *except* where
the class says otherwise; the six `tall` bars are drawn with their real stacked
height, which is exactly why they are classed tall.

| shape | byte | class | recipe |
|---|---|---|---|
| `line` | geo 12 | line | `bar(1.0, solid)` — **user-verified** |
| `line_legacy` | geo 7 | line | `bar(1.0, solid)` — identity on the wheel unconfirmed |
| `short_line` | geo 116 | line | `bar(0.5, solid)` |
| `dashed_line` | geo 216 | line | `bar(1.0, dashed(9))` |
| `line_with_endpoints` | edge 0 | line | `bar(1.0, endpoints)` |
| `wide_rectangle` | geo 200 | tall | `bar(1.0, rect(0.14))` |
| `two_wide_rectangles` | geo 208 | tall | `bar(1.0, rect(0.12), rows = 2)` — **user: stacked vertically** |
| `two_lines` | geo 220 | tall | `bar(1.0, solid, rows = 2)` — the "plane" the dynamic-range direction names |
| `line_of_squares` | geo 196 | tall | `bar(1.0, squares(7))` |
| `four_squares` | geo 192 | tall | `special(four_squares)` — a 2 × 2 grid |
| `picture_frame` | geo 88 | tall | `special(picture_frame)` — nested rectangles |

**DOTROW — 9 shapes (1 `dot`, 6 `line`, 1 `fanlike`, 1 `tall`).**
`dotrow(n, spread)`, flat. The class disagreements here are real and are shown:
`dots` (dots 51, class `dot`, n ≈ 16) · `two_dots` (dots 16, **`fanlike`**, n 2)
· `four_dots` (dots 20, **`tall`**, n 4) · `8_dots` (32) · `12_dots` (40) ·
`16_dots` (52) · `20_dots` (60) · `24_dots` (72) · `28_dots` (80) — the last six
all class `line`, n from the name, spread 0.9.

**RING — 13 shapes, all `tall`.** `ring(rx, ry, mod, style)` with rx = 1.0,
ry = 0.55 (the user calls `ellipse` a *horizontal* ellipse and marks it
**rotation-invariant**).

| shape | byte | mod | style |
|---|---|---|---|
| `ellipse` | geo 0 | none | solid — **user-verified**, the `circle_sel` target |
| `cone` | geo 71 | none | solid — resolves to `circle_sel`; unlocked in config |
| `dashed_elipse` | geo 8 | none | dashed(16) — *(the typo is the real key; keep it)* |
| `squiggly_circle` | geo 16 | wave(8, 0.10) | solid |
| `saw_wheel` | geo 28 | saw(16, 0.16) | solid |
| `spiky_circle` | geo 36 | spike(12, 0.20) | solid |
| `segmented_circle` | geo 212 | none | segmented(4, 0.18) — **user: 4 arcs with gaps** |
| `circle_with_points` | edge 180 | none | points(8) |
| `dashed_circle` | edge 192 | none | dashed(16) |
| `coarse_dashed_circle` | edge 200 | none | dashed(8) |
| `dotted_circle` | dots 212 | none | dotted(16) |
| `finer_dotted_circle` | dots 220 | none | dotted(32) |
| `two_dotted_circles` | dots 160 | none | dotted(16) × 2 concentric, r 1.0 / 0.55 |

**ARC — 9 shapes, all `tall`.** `arc(1.0, 0.7, a0, a1, style, legs)`:
`arch` (geo 100, 0°→180°, legs) · `double_arch` (geo 108, two at 0.5 scale,
±0.5) · `half_arch` (geo 168, 90°→180°, legs) · `dashed_semicircle` (edge 220,
dashed(9)) · `dashed_quarter_circle` (edge 232, 90° span, dashed(5)) ·
`semicircle_with_endpoints` (edge 240, endpoints) ·
`quarter_circle_with_endpoints` (edge 252, endpoints) · `dotted_semicircle`
(dots 200, dotted(9)) · `dotted_quarter_circle` (dots 172, dotted(5)).

**POLY — 18 shapes, all `tall`.** `poly(n, 0.85, phase, style)`. Three styles,
and the style is what the CH4 group tells you: `geo` = outline, `edge` = outline
**plus a filled dot at every vertex**, `dots` = the vertices **only** (for
`*_vertices`) or the outline **sampled into dots** (for `dotted_*`).

`triangle` (geo 56, n 3) · `square` (geo 60, n 4) · `diamond` (geo 68, n 4,
phase 45°) · `pentagon` (geo 72, n 5) · `octagon` (geo 76, n 8) ·
`triangle_with_vertices` (edge 132) · `square_with_vertices` (edge 140) ·
`pentagon_with_vertices` (edge 152) · `hexagon_with_vertices` (edge 160, n 6) ·
`octagon_with_vertices` (edge 172) · `triangle_vertices` (dots 100, dots_only) ·
`square_vertices` (dots 132, dots_only) · `pentagon_vertices` (dots 232) ·
`hexagon_vertices` (dots 240) · `octagon_vertices` (dots 252) ·
`dotted_triangle` (dots 112, dotted(12)) · `finer_dotted_triangle` (dots 120,
dotted(24)) · `dotted_square` (dots 140, dotted(16)).

**RADIAL — 9 shapes, all `tall`, all `geo`.** `radial(n, kind, r)`:
`flower` (geo 48, 6 petals) · `pinwheel` (geo 80, 6 curved blades) ·
`tri_blade_propeller` (geo 160, 3 straight blades) · `snowflake` (geo 132,
6 arms with side-branches) · `clock` (geo 140, ring + 2 hands) ·
`ring_of_triangles` (geo 152, `ring_of(triangle)` × 8) · `star` (geo 96,
5-point outline) · `four_point_star` (geo 92, compass star) · `spiral` (geo 20,
`spiral(2.5, 1.0)`).

**CROSS — 5 shapes, all `tall`, all `geo`.**
`plus` (geo 172, **user: an OUTLINE plus, a drawn + with width**) · `thin_plus`
(geo 236, **user: two intersecting thin lines**) · `x_cross` (geo 232, two
diagonals) · `v_shape` (geo 228, two lines meeting at the bottom) · `hourglass`
(geo 176, two triangles tip to tip).

**SPECIAL — 1 shape.** `heart` (geo 52, `special(heart)`).

### 4.2.1 The ten rules the renderer obeys

1. **Draw the desc, not the light.** The glyph is generated from the recipe
   table. Never from an image search, never from a runtime language model.
2. **The recipe table is data.** `dmx/laser_preview.json`, checked in, diffable,
   correctable in one line after a bench night.
3. **Two doubt levels, two frames** (§4.1). Solid = user-observed desc, dashed =
   name-inferred, and `APPROX` on both.
4. **The transform chain is real even when the glyph is not.** `size` scales
   about the centre, `angle` rotates about the centre, `yflip` mirrors in the
   horizontal axis, `x`/`y` translate in room space, and the rendered size and y
   come from `dmx.laser.preview_extent()`. A designer who does not trust the
   glyph can still trust the geometry and the safety.
5. **Near-duplicates are named as such.** The four dashed-fan spacings and the
   six dot rows differ only in `n`; `fan_with_fill`'s own user desc says it is
   *"practically the same look as `dashed_line_fan`"*. The browser groups them
   under one family header with that sentence attached, so nobody spends a bar
   of a drop chopping between two shapes the room cannot tell apart.
6. **Colour is drawn as the fixture does it.** A fixed colour paints the whole
   glyph. A segment bank (`seg2` / `seg8` / `seg16` / `seg32`) paints the path
   split into N coloured arcs *along the path*, because that is what the channel
   does. Colour never fades in a preview — CH2 jumps.
7. **Brightness is not a variable.** CH1 is binary. Apparent brightness comes
   only from white, from small size (thinner lines per unit of power) and from
   fixed colour over segment banks. The renderer encodes that by drawing stroke
   width ∝ 1/size and white brightest — and by never offering an opacity slider.
8. **The glyph's drawn height is never used for safety, and there are three
   taxonomies, not one.** The **visual family** (§4.2) is for browsing; the
   **safety class** (`extent_class`) decides the size cap; the **chop family**
   (`extent_family()`, which folds `tall → fanlike`) decides whether a change may
   happen in the light. The tile shows all three. Where the glyph and the class
   disagree — `four_dots` is drawn as a flat row and classed `tall`; `two_dots`
   is drawn as a flat pair and classed `fanlike`; six dot rows are classed `line`
   — the tile marks the disagreement. That is a bench to-do surfaced, not a bug
   papered over.
9. **A refused shape is greyed, not hidden.** `pose127` stays visible with its
   reason. The catalogue is the truth about the fixture, including what it will
   not do.
10. **Rotation-invariance is annotated where it is known.** `ellipse` carries the
    user's own note; the browser prints it, and the angle lane greys out when an
    `ellipse` statement is in force.

### 4.3 Browsing: facets, search, sort

**Faceted, not foldered**, because the CH4 group is a byte fact and the visual
family is a look, and a designer needs both:

* **visual family** — FAN · BAR · DOTROW · RING · ARC · POLY · RADIAL · CROSS ·
  SPECIAL (the §4.2 taxonomy: 10 / 11 / 9 / 13 / 9 / 18 / 9 / 5 / 1).
* **group** — `geo` 42 · `edge` 21 · `dots` 22.
* **safety class** — `tall` 62 · `line` 11 · `fanlike` 11 · `dot` 1 (the size cap).
* **chop family** — `fanlike` 73 · `line` 11 · `dot` 1 (what may change in the
  light). §1.1.1: these are two different questions and the browser must not
  conflate them.
* **verification** — verified 84 · refused 1.
* **desc source** — user 8 · inferred 77.
* **in this show** — used / unused; and **used in an earlier drop**, which is the
  L7c / L15 filter: escalation is by *vocabulary*, so the family a new drop
  reaches for should be one no earlier drop wore.

Search matches the **name and the desc text** (so "dash" finds the fans, the
line, the circles and the ellipse). Sort defaults to **wheel order** (group, then
`sel_byte`), because that is the order the fixture's own panel walks and the
order a bench session will re-verify them in.

Every tile prints, live against the clip's current statement:

```
   ┌ ─ ─ ─ ─ ─ ┐        star                        ┌ ─ ─ ─ ─ ─ ┐   8_dots
   │  ╱╲ ╱╲    │        geo 96                      │ · · · · · │   dots 32
   │  ╲   ╱    │        [tall] [desc: inferred]      └ ─ ─ ─ ─ ─ ┘   [line] [inferred]
   └ ─ ─ ─ ─ ─ ┘        cap 0.35 at this clip's           APPROX     no cap (flat)
        APPROX          y 0.70 · chop family fanlike                 chop family LINE
                        ✓ legal chop from `fan`                      ✗ CROSS-FAMILY
```

### 4.4 The chop filter — the browser's most useful state

L8 and the engine both refuse a **cross-family** CH4/CH5 change in the light; a
same-family change is the bench-verified chop and is legal lit. The family is the
folded one from §1.1.1 — `fanlike` 73 (fanlike + tall), `line` 11, `dot` 1 — not
the four safety classes. So when the browser is opened *from a pattern lane's
step*, it defaults to

> **"chops legal from `fan` — 71 targets"** (73 in the `fanlike` family, less
> `fan` itself, which would be a no-op the builder refuses, and less the refused
> `pose127`) — and the 12 shapes outside the family (the 11 `line`s and the 1
> `dot` field) are greyed with one line: *"cross-family: hide this change inside
> a ≥ 1 beat dark window, or stay in the fanlike family."*

That distinction is the reason the filter is worth building: naïvely greying
every `tall` shape would hide 62 of the 85 — the entire expressive half of the
wheel, and every family the shipped shows are built on.

One toggle shows the greyed ones anyway, which switches the drop target from "a
chop" to "a statement change behind a void" and offers to author the void.

The same panel prints the other three things `pchop()` enforces before a chop can
be committed (§5.10): the 150 ms hold, the 150 ms clearance from every other
pattern instant on that unit, and — orthogonally to the family question — the
**companion size stab** a `tall` chop needs when the carrier is wider than the
flat cap, because the size rule still charges the shape's height even though the
chop is legal in the light.

### 4.5 The escape hatch, and SHOW ON RIG

**The photo slot.** Every shape has room for a real image at
`logs/bench/shapes/<group>_<sel>.jpg`. When one exists it replaces the glyph and
the LOOK chip becomes `photo 2026-08-23`. Capturing one is a two-minute loop the
app drives: point both heads at the wall, haze off, `SHOW ON RIG`, capture from a
phone or a webcam, crop, attach. Eighty-five of those is one evening, and it
converts this entire browser from inference to evidence. This is the GDTF
wheel-slot-image pattern (§2.4) applied to a fixture whose manufacturer never
shipped the media.

**SHOW ON RIG.** The single button that makes the browser trustworthy. It sends
the shape to the real lasers *now*, at the clip's current size / colour / x / y /
angle, through the one Art-Net owner. Guardrails, all of them existing behaviour:

* refuses unless `soundserver.py` is up and reports it owns the universe;
* refuses unless the lasers are armed, and prints the arm state;
* clamps through the same `blit()` the show does — the Y band, the extent rule,
  the speed cap and the 10 Hz ceiling are structural and are not bypassed by a
  preview;
* prints the arm/haze checklist from `OVERTHINKER_TEST_NOTES.md` the first time
  it is used in a session.

---

## 5. THE LASER CLIP EDITOR

### 5.1 What a clip is

> **A LASER CLIP is a bar-aligned container owning one laser passage: a
> STATEMENT band, a LANE STACK, a CURVE set and a GESTURE track.**

It compiles to exactly the four authored forms and nothing else:

| clip element | compiles to |
|---|---|
| statement segment | `lasers.state` |
| lane, grid mode | `lasers.pattern` with that lane in `lanes` |
| lane, onset mode | `lasers.pattern` with `grid: {"onsets": "<lane>", "quantize": 32}` |
| curve | one `lasers.step` with `dur_ms` + `env` (an envelope — **one counted event**), or a `ladder` / `ramp` gesture, or a position lane's `0`–`f` string, whichever the dimension supports; the editor says which |
| gesture block | `lasers.gesture` |
| hand step / off-grid hit | `lasers.step` at `t_s`, with `"onsets": "<lane>"` declared when it answers a transcribed onset |

`docs/shows/<song>.design.json`:

```json
{"schema": "laserdesigner/1",
 "show_file": "inzo_overthinker.timecode.json",
 "timeline_file": "inzo_overthinker_timeline.json",
 "grid": { "...verbatim from the annex..." },
 "clips": [
   {"id": "drop2_ride", "from": {"bar": 68}, "to": {"bar": 76},
    "section": "drop2",
    "statement": [{"at": {"t_s": 181.168},
                   "params": {"unit": "both", "lit": true, "pattern": "fan",
                              "color": "c1", "size": 0.35, "x": 0.30,
                              "y": 0.70, "angle": 0.0, "symmetry": "mirror"},
                   "label": "DROP 2 scene, built BEHIND the dark window"}],
    "lanes": {
      "size":    {"grid": {"onsets": "wub", "quantize": 32}, "unit": "both",
                  "base": 0.45, "hit": 0.88, "env": [0, 2, 6], "steps": "x96x9x."},
      "pattern": {"grid": {"onsets": "kick"}, "unit": "both",
                  "tokens": {"x": "star"}, "steps": "x."},
      "gate":    {"grid": 16, "unit": "alt", "ms": 60,
                  "steps": ["................", "....x...x......."]}},
    "curves":   {"angle": {"mode": "sweep", "points": [[0.0, 0.0], [4.0, 0.5]]}},
    "gestures": [{"at": {"bar": 71, "beat16": 0}, "kind": "wipe_through",
                  "params": {"beats": 1.0, "span": 0.6}}],
    "vary":     {"cycle": ["A", "A", "B", "A"], "cycle_beats": 3},
    "note":     "STARS & BLADES carry this drop; the fan is the accent"}],
 "raw_cues": ["...imported cues no clip owns, emitted verbatim..."]}
```

Two invariants: **compile is pure and deterministic** (recompiling produces a
byte-identical show file), and **`raw_cues` guarantees a lossless round trip**
for the six shows that already exist.

### 5.2 The statement band

Not a lane — a **band of segments** across the top of the clip. Each segment is
one `lasers.state`; a boundary is a statement change; dragging a boundary moves
the cue. The segment shows its **length in bars** and the eleven dimensions it
names, and dims the dimensions it does *not* name, because a statement is
**cumulative** — the trap that cost the integration probe an off-grid angle hit,
and one the UI can simply show.

Two inline warnings live here:

* **L6 hold** — the segment turns amber past 8 bars inside a drop / 16 outside,
  with the number. The diagnosis behind the law is printed on hover: *one
  horizontal line pinned at bar 10 and released at bar 43 — 88 s across two
  drops, because nobody wrote the release.*
* **`spin` owns CH10** — setting `spin` greys the `angle` lane for the rest of
  the clip until a later statement replaces it, with the reason.

### 5.3 The lane stack

One row per dimension, in a fixed order matching how the fixture and the laws
think:

```
GESTURES   ▸ ▸           blocks, snapped
─────────────────────────────────────────
STATEMENT  ████│███████  segments
─────────────────────────────────────────
pattern    . x . . x . . . x . . . x . . .    tokens → shape names   (CH4/5)
color      . . . . x . . . . . . . . . . .    tokens → colour names  (CH2)
size       3.4.5.5.6.6.7.7.                   base / hit / env       (CH8)
x          0...4...8...c...                   range, 16 places       (CH13)
y          ................                   range                  (CH14)
angle      ................                   range                  (CH10)
yflip      ....1.......0...                   0 / 1                  (CH12)
lit        1...............                   0 / 1                  (CH1)
gate       ....x...s.......                   chop / burst           (CH1)
─────────────────────────────────────────
symmetry / canon / freeze                     control lanes
```

Each row carries: unit (`both` / `L` / `R` / `alt`), the lane keys its kind needs
(`base` + `hit` + `env` for level lanes, `range` for position lanes, `tokens` for
token lanes, `ms` / `hz` for gate lanes), the grid selector, and the event cost of
what is currently written in it.

`size_follow` is a special row: not steps but `{"follow": {"lane": "wub_lfo",
"amp": 0.25}}`, drawn as the annex's own LFO **rate segments** with their labels
(`1/4T`, `1/8`, …) so *"the fan must switch when the producer switches LFO rate"*
stops being advice and becomes visible. Where the annex publishes no LFO segment
for a bar the row shows a gap and offers the documented fallback
(`grid: {"onsets": "wub"}`) — **never an invented rate**.

### 5.4 The step grid and the step string are one value

Every lane is simultaneously a **cell grid** and a **text field showing the exact
step string**, edited from either side, always in sync. This is not a power-user
nicety; it is the principle the whole repo runs on (*"the expanded file is what
fires — read it"*). A designer who learns `"3.4.5.5.6.6.7.7."` in the UI can
paste it into a builder, a bug report or `AUTHORING.md`, and the app never
becomes a layer of mystery over the grammar.

| gesture | character |
|---|---|
| click | `.` ↔ `x` |
| drag up/down in a cell | `1`–`9` (level lanes) or `0`–`9`, `a`–`f` (position lanes: 16 places across `range`) |
| drag right from a cell | `-` — **extends** the previous event, drawn as a bar, no new event |
| shift-click | `_` — **forced return to base**, drawn as a hook |
| `s` on a gate lane | a burst at `hz` for `ms` |
| `0` / `1` on yflip / lit | the value |

The character is always drawn *in* the cell, so the mapping is learnable rather
than memorised.

Two structural behaviours:

* **The window is `grid × len_bars` and cannot be the wrong length.** A step
  string that does not fill its window is a load error — *"a miscount is a rhythm
  you did not write"* — so resizing a clip re-fills with `.` and the editor never
  emits a short string.
* **The `x_` linter.** On bed lanes (`movers` / `ceiling` / `triangle` `dim`) a
  hit with no `_` return in the same bar is flagged, because a bed `dim` step is
  a LEVEL, not an excursion: the surface HOLDS it until the next step. That is
  the exact defect behind *"49 of 57 ceiling steps are no-ops"*.

### 5.5 The onset grid — the reason this app exists

A lane's grid selector is `16 | 12 | onsets:<lane>` over
`kick · snare · wub · wub_lfo · vocal · lead`.

In **onset mode the cells stop being evenly spaced.** Each cell is one
transcribed onset in the window, drawn **at its real time**, directly under the
waveform, in the lane's colour. The step string cycles over successive onsets —
`"x96x9x."` answers six of every seven and skips the seventh — and because *the
skip is positional, not by distance*, and this is *"the one place the grammar is
weaker than a hand"*, the editor draws the cycle index under every onset so the
designer can see **which** hit is being skipped and drag the phase until it is
the right one.

Every onset cell carries the annex's own data on hover, and the UI must not round
any of it away:

| field | what the designer does with it |
|---|---|
| `t` | the raw onset — the authored instant |
| `conf` / `agree` | 3/3 high, 2/3 med, 1 strong method low. A low-confidence onset is drawn hollow: *this hit is one detector's word* |
| `sub` | the finest authorable subdivision it sits on: `1/16` `1/12` `1/24` `1/32` `off` |
| `res_ms` / `off16` | how far off the 1/16 grid; > 25 ms is flagged |
| `offgrid` | **1 = more than 25 ms off EVERY authorable subdivision.** Drawn as a red tick. Overthinker publishes 41 kick / 15 snare / 59 wub of these |
| `db` / `step_db` / `lvl` | how big the hit is, how far the music *rose into* it, and the 0..1 the step characters `1`–`9` quantise |

An `offgrid` cell offers one action: **"author to `t_s`"**, converting that one
hit into a hand `lasers.step` at its raw time with `"onsets": "<lane>"` declared
— the declaration L7b needs to price it against its own lane's histogram instead
of lumping it into the bar-grid residual.

`lvl` also drives a one-click **"quantise levels from the music"**: fill the
lane's `1`–`9` characters from each onset's own loudness, so the aperture answers
a soft ghost note softly. That is `emit_ride`'s pricing made direct.

### 5.6 Curves, and the measured corridors

For `size`, `x`, `y` and `angle`, each lane toggles between the STEP view and a
CURVE view (a DAW automation lane against the same ruler). A curve is
breakpoints; the compiler turns it into the cheapest legal authored form, prints
which, and prints the event cost.

**The corridors are drawn, not validated after the fact.** Each curve lane paints
its measured smooth band as a shaded region behind the curve, so an illegal slope
is something you can *see* you are drawing:

| lane | corridor drawn | source |
|---|---|---|
| `y` | 0.5 (usable) … **1.0–2.0 smooth** bytes/frame, over a 24-byte band | `y_step_ladder`, L18 |
| `angle` | 0.5 (usable) … **1.0–4.0 smooth** half-turns/bar @ 90 | `angle_sweep_ladder` |
| `x` | **≤ 0.6 span/beat** | `x_travel_max_span_per_beat`, whiptest |
| `spin` | ≥ 0.15 | `spin_ladder` |
| `size` | no rate limit — *the one truly continuous channel*, and the workhorse | CH8, envelope P2 |

Two more things the curve view must do:

* **Print the event cost.** A sweep is ONE event (RL-BRIEF §5.1). This is what
  makes the dynamic-range direction authorable at all: a single 20.4-second size
  envelope satisfies a `speech` section capped at 0.50 laser events per bar while
  moving a byte every ten frames. The curve view is where a designer *discovers*
  that, so it prints `1 event · 817 byte changes` on the curve.
* **Show the extent cap under the curve.** On a `size` curve for a `tall`
  statement, the cap line `worst_dev_size_cap(y, dev)` is drawn across the lane
  and the region above it is hatched. On an `angle` curve the cap line **moves
  with the curve** — precisely the L14 pump the law exists to catch, animated at
  authoring time instead of measured at gate time.

### 5.7 Per-unit L/R, and the symmetry trap

Any lane splits into an `L` row and an `R` row. The editor enforces the one trap
that cost a gate:

> The renderer passes an excursion's **x** and **angle** through the statement's
> symmetry (mirror → R = 1 − x; crossed → L = max, R = min), and only a
> unit-addressed **state** opts a dimension out. So a per-unit `x`/`angle` op is
> room space **only under `unison`** — and the loader refuses it under any other
> symmetry.

So splitting `x` or `angle` while the statement's symmetry is not `unison` is
**refused in place**, with the measurement that caused the rule (*all 8
wipe-throughs rendered as a unison pan to house right with the R unit pinned
against CH13 127 for 75–425 ms*) and the fix (use the `split` macro, or one
`both` op and let the symmetry derive the pair).

**Y is explicitly different, and the editor says so**: there is no `sym_pair_y`,
so a per-unit `y` op is room space under *every* symmetry, and `fan_bounce` is
expandable per unit everywhere. What Y has instead is a 24-byte band and a ladder
that is choppy at the slow end — priced by L18, drawn as the corridor.

The symmetry control lane offers the seven modes with their craft notes attached:
`mirror` (reads as one object twice the width — the default), `unison`,
`opposed`, **`crossed`** (*reads as VOLUME — the only depth cue two heads have;
impacts and hero bars only*), `canon` + offset, `solo_L`, `solo_R`. An L10 meter
counts changes per drop against the 2–4 band.

**The R-head open item is surfaced, not hidden.** Under `mirror` the engine hands
R the complement angle, which is invisible on a fan / line / ellipse and turns a
triangle, arch, V or star upside-down on R. Until `r_unit_upright_at` is answered
on the rig, the editor flags any asymmetric shape authored under mirror and
offers the standing workaround (one explicit `{"unit": "R", "angle": 0.0}` inside
a dark beat, and never `angle` in a later `both` statement).

### 5.8 `vary` — variety without randomness

A cycle strip above the lane stack: `[A][A][B][A]`, with `swap_units_every_bars`
and `cycle_beats` beside it. Selecting `B` shows the variant's overrides
highlighted **field by field** against `A`, which is how the merge actually works
— a variant that changes one step string keeps every other lane verbatim.

`cycle_beats: 3` gets a live readout: **"composite repeats every 12 beats"**,
which is L7d made visible, together with the reminder that it needs `repeat > 1`
to have anything to re-phase and that it is inert in onset mode.

**There is no randomness control anywhere in this app**, and the UI says why: two
loads of one file expand byte-identically, which is the only way a rehearsal
means anything.

### 5.9 Snapping

The ruler offers, in order of usefulness on this pipeline:

1. **onset lanes** — `kick` `snare` `wub` `vocal` `lead`. The default, and the
   builder's `on(lane, bar, slot)` helper turned into a magnet: it authors to the
   **sound**, not to the grid.
2. **subdivisions** — bar · beat · 1/8 · 1/16 · 1/12 (8th triplet) · 1/24 · 1/32.
   1/64 is not offered at either tempo; it is not authorable.
3. **annex landmarks** — every verified instant from `<song>_timeline.json`,
   drawn as labelled markers with their ± and confidence, BEYOND-style, so moving
   a marker offers to move what snapped to it.
4. **free** — a modifier key. Placement then writes `t_s` verbatim, the cue is
   marked off-grid, and **`t_s` is never snapped afterwards.**

Snap strength is BEYOND's three-way (strong / near / off).

**Keeper instants are locked.** L16 keepers are pinned with a lock badge and
cannot be moved beyond ±10 ms; the editor shows the byte diff at each keeper
against the last compiled version, which is the critic's own keeper check made
available while authoring.

### 5.10 Refusals, inline

Every `SystemExit` in the reference builder becomes a UI state at the point of
the gesture. None of them is a modal dialog; all of them name the number.

| the designer does | the editor says, in place |
|---|---|
| drops a `line`-family or `dot`-family shape on a pattern lane over a `fanlike` statement | **cross-family chop** `fan (fanlike) → 8_dots (line)`. Hide it in a ≥ 1 beat dark window, or stay inside the 73-shape fanlike family. *(one click: "author the void")*. Note the fold: `fan → star` is **not** this error — see §1.1.1 |
| writes a chop shorter than 150 ms | the cell shows a **minimum-width bar** at 6 frames, and offers the three documented fallbacks: aperture stab, gate chop, x punch |
| places a chop within 150 ms of another pattern instant on that unit | the conflicting instant highlights on the pattern lane **with the measured gap in ms**; a chop's start, its return and a statement's pattern change all count, and coincident instants are one switch |
| chops to a `tall` shape while the carrier is wider than the flat cap | proposes the **companion size stab** as a ghost event on the size lane (`cap_size(y)` with `env [0, 1, frames−1]`, for exactly the chop's frames) — accept or reject. Same note, other dimension: it is free |
| puts a gate chop inside a `solo`, a `lit: 0` void or a `room.hold blackout` | greyed: **"this chop lands on a dark unit and moves nothing."** The gate lane is exempt from the same-dimension overlap law, so the validator cannot see this — the editor must |
| authors a second excursion on a live dimension | refused, with the first excursion highlighted (L5) |
| authors a `tall` statement below the top of the band | warns with the shrink: **"a tall shape lowered shrinks — cap 0.29 at y 0.60 against 0.50 at the top"** |
| exceeds the strobe budget | the budget meter goes red with the seconds. This is the same number the room's meter bills, so *"gate_s ≤ budget"* and *"0 refusals in the room"* are one statement |
| authors an impact with no void in front | refused; offers the void whose `lit 0` ends **AT** the impact instant (`dur = t_slam − t0`), because a void ending 10 ms early produced a 25 ms coloured pre-flash on the biggest slam of the show |
| authors a `both` excursion inside `canon_offset` of a canon entry | warns: its R half is replayed an eighth late (`canon_entry_delayed_half`) |
| reaches for `write_on` / the draw lane | disabled with the bench reason and the unlock path: `laser_recal_wizard.py` step 2, ~2 minutes, and it becomes a **data** edit |

### 5.11 The law meters

A right-hand rail, always visible, fed by `check_laws()` on every idle after an
edit (70 ms for a whole show). Two rules make it a tool rather than a scoreboard:

1. **A failing row is a SELECTION.** Clicking `L13 pattern switches no faster
   than the bench's chop note` selects the offending pairs on the timeline and
   scrolls to the first. Clicking `L5 transcribed onsets answered` selects the
   unanswered onsets.
2. **Every row prints the number that decided it**, in the law's own words. The
   engine already writes those sentences; the UI must not paraphrase them.

Rows grouped for the laser author, scoped to the clip *and* to the show:

| group | rows | what it protects |
|---|---|---|
| **density** | L4 per-section floor/cap, the impact bar (≥ 10 laser / ≥ 16 all-surface / ≥ 4 surfaces), L17 calm caps, **the contrast ratio** | *"boring"* and its opposite, shimmer |
| **the music** | L5 onsets answered ± 1/32 (floor 90 %), L5 one lane per dimension, L7b per-lane gap against **the lane's own histogram** | *"every single beat, every note"* |
| **variety** | L7a slot entropy / top slot / distinct slots, L7b2 lane echo, L7c repeat runs, L7d odd cycle, L15 escalation | *"periodic sameness"* |
| **space** | L8 dark share, rests, **the void before every impact**, cross-family changes hidden | *"space is a note"* |
| **the pair** | L9 hues and white frames, L10 symmetry changes | *"two colours maximum"* |
| **the fixture** | L13's six timing rows plus the strobe budget, L14 extent, L18's six y-bounce rows, L11 bench-verified bytes and the dry render | the room, and the person in it |

Three of these get a visual instead of a number, because a number is not
actionable:

* **The three-rates strip** — three thin lanes above every clip showing statement
  changes, gesture instants and tick density per bar. The user's complaint *"one
  thing pumping"* is what this strip looks like when two of the three lanes are
  empty.
* **The escalation ladder** — one row per ranked drop with `S(r)`, bar-1 event
  count, distinct primitives and the bar-1 hash, with the 1.15× rungs drawn.
  Escalation is by **vocabulary**, so the panel ranks the cheapest fixes as
  "primitives not yet used in an earlier drop".
* **The contrast bar** — drop ev/bar against non-drop ev/bar, with the 1.5× error
  line and the 2.5× target line, *and* the wire byte-change contrast beside it,
  labelled so nobody tries to make the two agree.

### 5.12 What the clip editor deliberately does not have

No randomness, no probability, no "humanise", no generative fill, no
auto-choreograph button. Every one of those would produce a file that expands
differently on two loads, and the format's determinism is what makes a rehearsal
mean anything. The app's answer to "give me variety" is `vary.cycle`,
`swap_units_every_bars`, `cycle_beats`, and the escalation panel telling you
which vocabulary you have not spent yet.

---

## 6. THE LIVE PREVIEW

**A 2D beam-space view, not a 3D room.** The fixture's output is a plane; a 3D
render would be the same lie as a photographic shape glyph, and would hide the
one thing that matters — where the light is relative to the floor the user
marked.

### 6.1 The canvas

```
   ┌───────────────────────────────────────────────────────────┐
   │  not authorable  (CH14 33..127)                           │  grey
   ├───────────────────────────────────────────────────────────┤
   │                                                           │
   │        L ╱│╲                        ╱│╲ R                 │  THE BAND
   │       ╱  │  ╲                      ╱  │  ╲                │  CH14 8..32
   │      ╱   ·   ╲   ← authored (dashed) / rendered (solid)   │  25 values
   │                                                           │
   ├───────────────────────────────────────────────────────────┤
   │▨▨▨▨ THE MARKED FLOOR — no light below this line ▨▨▨▨▨▨▨▨▨▨│  red hatch
   └───────────────────────────────────────────────────────────┘
    house left                    centre                 house right
```

* **The Y band is a shaded region.** The authorable strip is the only clear area;
  below `LASER_Y_MIN` is red hatch labelled *the marked floor*; above
  `LASER_Y_MAX` is grey. Seeing that the band is **25 values out of 128, all in
  the bottom quarter**, is what stops a designer authoring a flyover that will be
  invisible.
* **Both units in one space**, L and R in distinct hues over the room-space axis
  (0 = house left), with a centre line. Under `crossed` they visibly cross past
  centre; under `canon` the R unit is drawn at its **delayed** state with an
  `R −1/8` tag, because the 333 ms lag is *"measured, correct, and surprising"*.
* **The extent cap is drawn as the shrink.** Two outlines per unit: the
  **authored** size (thin, dashed) and the **rendered** size from
  `preview_extent()` (solid). Over 0.05 apart they turn amber with the delta —
  that is L14, live. During an angle sweep the authored outline holds still and
  the rendered one pumps, which is exactly the failure the law exists for.
* **Ghost trails.** The last N frames of any moving dimension, faded, so 0.6
  span/beat reads as travel and 1.0 reads as steps.
* **Brightness is honest.** No opacity ramps. Stroke width ∝ 1/size, white
  brightest, segment banks drawn as N coloured arcs along the path.

### 6.2 It renders the EXPANDED list, at 40 Hz

The preview steps `expand_show()`'s event list, not the source cues, because
*that file is what fires*. It plays with the audio and scrubs with the playhead.

### 6.3 The byte strip

Under the canvas, two rows of 16 cells — CH1…CH16 per unit — showing the actual
bytes at the playhead, with the pinned and banned channels marked (`CH6 ≤ 1`,
`CH9 = 0`, `CH11 = 0`, `CH16 = 0`, `CH4 < 192`, `CH1 ∈ {0, 235}`). This is the
wire-reading discipline that found every real defect in this project, moved from
gate time to authoring time.

### 6.4 The refusal banner

A corner panel listing, live: `preview_state()`'s refusals (unverified pattern or
colour, with the named reason) and the engine counters that would increment —
`gate_refused`, `degraded`, `edge_refused`, `unverified_refused`,
`travel_clamped`. **Zero on all of them is the shipping bar**, so the banner is
green and empty on a finished passage and is the fastest way to see that it is
not.

### 6.5 The 75 ms lead, shown and never compensated

A transport toggle: **SOUND time** (authored instants — the default) and **WIRE
time** (schedule lead applied, 75 ms early). The indicator is always visible. The
file never carries the lead, and the UI's job is to make that obvious rather than
tempting.

### 6.6 The bed, at a glance

A thin strip under the beam canvas showing mover dimmer / ceiling / triangle
levels at the playhead against `bed.level`, so the L12 ceiling and the L17 drop
rule (movers `0.0` or `≤ 0.05` inside a drop, recorded per drop as OFF /
silhouette / bed) are visible while authoring the lasers rather than after.

### 6.7 Audition on the rig

Two modes, both through the one Art-Net owner:

* **Scene at the playhead** — `POST /show/timecode/{song}/preview/{t}`, the
  existing endpoint: every state cue up to `t` plus the one-shots within
  `TIMECODE_PREVIEW_TOL_S`. What the file says will fire.
* **Loop the clip** — play the clip's bars with the music through the real
  fixtures, looping, while editing. This is the feature that makes the whole
  approximate-glyph problem tolerable: the previews are guesses, the room is not.

---

## 7. THE GESTURE PALETTE

The 19 macros from `docs/shows/_gestures.json`, as draggable objects. **The
palette is generated from that file**, so a twentieth macro appears with no app
change — the same promise the engine already makes.

### 7.1 Organised by what they move

| dimension | macros |
|---|---|
| **X** | `wipe_through` · `split` · `stairs` · `stairs_rt` · `cross` · `uncross` |
| **Y** | `flyover` · `fan_bounce` · `fan_bounce_x4` |
| **SIZE** | `rehit` |
| **COLOUR** | `color_snap` · `white_hit` |
| **GATE** | `strobe_burst` · `black_stab` · `solo` |
| **ANGLE** | `angle_sweep` |
| **DRAW** | `write_on` — present, **disabled**, with the bench reason |
| **CONTROL** | `canon` · `freeze` |

### 7.2 What a tile shows

Name · the first sentence of the macro's own `doc` · the `reads` parameters with
their defaults · an **IMPACT** badge on the three impact gestures (`white_hit`,
`cross`, `rehit` — a state cue at the same instant is deliberately deferred one
DMX frame behind them) · and a **mini animation generated by the engine**:
`expand_gesture()` is run against the clip's current statement and the resulting
steps are animated in beam space. The palette preview is therefore never an
artist's impression of what a macro does — it *is* the macro.

### 7.3 The inspector offers only what the macro reads

A parameter a macro does not `read` is a **load error**, and so is an op reading a
parameter `reads` never declares (`tests/test_timecode.py` group 20 asserts
`reads == defaults ==` the `$params` the ops consume, for every macro). So the
inspector is generated from `reads` / `defaults` and **cannot** offer anything
else. The type gate becomes physical.

### 7.4 Legality and cost, at the drop point

| macro | what the palette computes as you drop it |
|---|---|
| `white_hit` / `cross` / `rehit` | **requires a void in front** (L8). Auto-proposes it, ending AT the instant. Refuses without one |
| `strobe_burst` | prices `ms` against the remaining `strobe_budget_s` live; caps at 8 Hz; ≤ 2 bursts/bar, ≤ 0.5 s each |
| `wipe_through` / `uncross` / `cross` | one `both` op — the symmetry derives the pair. `span / beats ≤ 0.6`. An `uncross` must start under MIRROR at x 0.75: the editor emits or checks that state at the gesture instant and restates `x = 0.75 − span` at its end |
| `split` | **unison only**; greyed under any other symmetry, with `wipe_through` suggested |
| `stairs_rt` | prints the apex arithmetic (`f = (n−2)/(n−1)`, so scale `to` by `(n−1)/(n−2)` to reach it) and checks the 16-steps-over-2.02-beats two-frame rung |
| `fan_bounce` / `fan_bounce_x4` | the **sizing calculator** from `AUTHORING.md` §5, live: `amp_bytes = ǀy_statement − toǀ × 24`, `D_frames = ((steps−1)/steps) × beats × (60/bpm) × 40`, PASS/FAIL on `0.5 ≤ amp_bytes/D_frames ≤ 2.0`, on `steps − 1 ≤ amp_bytes`, and on `≥ 1` DMX frame per step. Plus the statement check: author it on a **FLAT** statement or CH8 pumps while CH14 travels. `x4` warns when `beats > 1.0` (consecutive bounces overlap) and when the bar is 3/4 |
| `angle_sweep` | draws the moving extent cap under it (§5.6) and sizes for the **worst** dev in the move |
| `solo` | checks the chop lane is silent on the darkened head |
| `canon` | prints the measured lag at this tempo (325 ms for `1/8` at 90 BPM) and marks the R unit delayed in the preview |
| `freeze` | marks the window; the L8 and gap meters treat it as licensed darkness *for this clip* and say so, because the wire harness has no licensed-freeze list and will flag it |
| `write_on` | **disabled.** `draw_verified` is false and CH16 reads 0 on every frame of the wire. The tile carries the unlock: `laser_recal_wizard.py` step 2, ~2 min, a data edit |

### 7.5 The anti-wallpaper check

Dropping a gesture kind onto a third consecutive turnaround is refused by L7c
(*"≤ 2 identical gesture kinds on consecutive turnarounds"*), inline, with the
finding that produced the law: **three of four v1 drops placed the same three
gestures on the same three sub-beats of the same three bars, each with the same
sentence in the WHY column.**

---

## 8. HOW A DESIGNER BUILDS A DROP IN UNDER FIVE MINUTES

The acceptance test for this whole design. Preconditions, all of them satisfied
by the pipeline before the app is opened: the WAV is verified and indexed,
`<song>_timeline.json` exists with a verified grid and landmarks, the lanes are
transcribed and the click WAV has been listened to, and the show header carries
its sections. The target is **`drop2b` of Overthinker — the rank-4 drop that
begins on the dragged re-entry at 202.728 s and runs to 227.950 s, about nine
and a half bars at 90.000 BPM (bar = 2.6666 s)** — and the drop template from
RL-BRIEF §3 is what the app stamps.

**0:00 — Select the drop. `D`.**
The timeline already shows the sections from the header, the multicolour waveform
and the five onset lanes under it. The designer drags from bar 76 to bar 85 and
presses `D` (*new drop from template*). The app creates a DROP CLIP pre-filled
with the RL-BRIEF template scaled to this tempo, and pre-selects a shape family
**no earlier drop has worn** (L7c / L15) — drops 1, 1b and 2 have already spent
THE TEETH, THE ANGLES and STARS & BLADES.

**0:20 — Choose the family.**
The browser opens filtered to *unused in earlier drops*. The designer picks THE
CIRCLES — `ellipse`, `dashed_circle`, `saw_wheel`. All three are `tall`, so the
app sets the ride carrier to a **flat** shape (`fan`, `edge 51`) at `Y_RIDE 0.70`
with aperture `cap_size(0.70) = 0.35`, and prints the reason in one line: *every
chop to a tall shape inherits a size under the cap with no companion stab, so the
event counts do not move.*

**0:50 — The impact.**
The designer drags `white_hit` onto the slam. It snaps to the transcribed kick
onset, **not** to the bar line — 202.728 s, which drags 65 ms behind bar 76 — and
the app authors `t_s` verbatim. Automatically, in one action:

* the **void** is created, `lit 0`, ending **AT** 202.728 (`dur = t_slam − t0`);
* the drop's `lasers.state` is authored a sixteenth **before** the impact, inside
  the void, so the CH4/CH5 change hides in the dark and the impact *reveals* the
  scene;
* `color_snap` is placed at **+100 ms**;
* the L4 impact-bar meter turns red and stays red until the bar carries ≥ 10
  laser and ≥ 16 all-surface events on ≥ 4 surfaces.

**1:30 — The ride, on the sound.**
The designer arms the `wub` onset lane on the `size` row and types `x96x9x.`
(seven cells, or seven clicks). Base 0.45, hit 0.88, env `[0, 2, 6]`. The onset
cells light under the waveform at their real times; the **L5 meter jumps to the
percentage of kick + snare + wub onsets answered within ± 83 ms**; the L7b meter
compares the lane's gaps against the **wub lane's own** histogram, rather than
against a flat 35 % that music at 18.6 onsets/bar can never satisfy.

Then `snare → gate` and `kick → pattern`, dragging `dashed_circle` from the
browser into the pattern lane's hit token. The pattern lane refuses any cell
within 150 ms of another and offers the aperture-stab fallback **in the cell**;
because `dashed_circle` is `tall` and the carrier is a flat fan, the editor also
proposes the companion size stab down to `cap_size(0.70)` for exactly the chop's
frames.

**2:30 — The turnarounds.**
Four gestures dragged onto the gesture track: `wipe_through` at bar 4,
`stairs_rt` at bar 8, `solo` at bar 12, `strobe_burst` at bar 16. The palette
refuses a third identical kind in a row (L7c) and the strobe budget meter ticks
down live. The symmetry lane goes `mirror → crossed` at the impact `→ mirror →
canon 1/8` at bar 13; the L10 meter goes green at three changes.

**3:15 — The quiet that makes it land.**
The contrast bar shows drop ev/bar over non-drop ev/bar against the 1.5× error
line and the 2.5× target. If the build before this drop is nearly as busy, it is
amber, and the app offers the fix the direction names by name: collapse the build
body's tick lanes into **one long size envelope** (one counted event) plus a real
rest of ≥ 1 bar, keeping the last two bars — the licensed approach — exactly as
they are.

**4:00 — Escalation.**
The escalation ladder shows `S(r)` for every ranked drop with the 1.15× rungs,
the strictly-increasing bar-1 counts and distinct primitives, and the bar-1
hashes. The shipped show reads `r1 S=128.5 bar1=15 prim=25 → r2 S=156.0 bar1=17
prim=36 → r3 S=183.5 bar1=18 prim=41 → r4 S=224.0 bar1=19 prim=45`. The drop
being authored here is r4, so it has to clear **1.15 × 183.5 = 211.0**, carry
more than 18 events in bar 1, spend more than 41 distinct primitives and hash
differently from all three — which is where a designer sees that escalation is
bought with *vocabulary*, not with volume. A missed rung is red, with the
cheapest fixes ranked by primitives not yet spent.

**4:30 — Compile.**
`Ctrl-S` writes `_<song>.timecode.json`, runs `expand`, `validate` and `laws`
(70 ms) and shows all sixty rows, then runs `precompute` — automatically, every
save, because a stale sidecar means nothing fires at all. The cue sheet and the
per-bar plan sheet are written beside it. **Ship** renames the draft, and the app
prints the two commands it does *not* run for you:

```
.venv\Scripts\python.exe logs\gate\wire_harness\wire_gate.py --show Overthinker --loo none
sh logs/gate/gate9_harness/run_real9.sh
```

because `laws` is the file, `wire_gate.py` is the render and `drive9.py` is the
room — **and a show is not done until all three agree.**

---

## 9. THE ILDA SEAM

If `docs/research/RL-buy-lasers.md`'s Tier 2a is ever bought — an ILDA projector
plus a Helios or Ether Dream DAC — the fixture layer is a **new renderer, not a
patch**: a DMX frame is 16 bytes at 40 fps, an ILDA frame is 200–600 points at
20–30 kpps on a real-time thread, and *nothing in `dmx/laser.py` transfers*. The
question for this design is which half of the **app** survives.

### 9.1 What generalises unchanged

| survives | why |
|---|---|
| the whole TIME model — sections, bars/beats/16ths, onset lanes, snapping to sound, annex landmarks, keeper locks | none of it is DMX. It is the transcription pipeline, and it gets *better* with more temporal resolution |
| the CLIP container and the three layers (statement / tick / gesture) | a statement is a base state, a tick answers a note, a gesture is a parameterised move. All renderer-agnostic |
| the **step-string grammar** and the step grid ↔ string duality | `.` `x` `1`–`9` `0`–`f` `-` `_` `s` describe *rhythm applied to a lane*, not bytes |
| the gesture registry as DATA — `reads` / `defaults` / `ops` with `$param`, `$state.<dim>` and relative values, and the ops `set` `ramp` `ramp_return` `ladder` `pulse` `burst` `dark` `dark_other` `mark` | every op is dimension-agnostic. They apply to `intensity` or `beam_count` verbatim |
| the **expanded event list** as the thing that fires, that the preview renders, and that the laws are computed on | the contract between authoring and rendering |
| the safety-overlay **architecture**: authored value, rendered value from the engine's own function, delta drawn | only the function changes |
| the law-meter rail, generic over `LawRow{name, value, spec, pass}` | an ILDA engine ships its own table; the panel does not care |
| `vary`, determinism, no randomness | a property of the file format's contract, not of the fixture |
| the room-space unit model and the symmetry vocabulary | still useful over N projectors; it stops being a *constraint* and becomes a *convenience* |

### 9.2 What would have to be added

| new | what it is |
|---|---|
| a **geometry editor** | the shape browser becomes a shape *library* plus a point-space editor. The 85 approximations become real ILDA frames (points with X/Y, colour and a **blanking bit**), and the `pattern` token lane points at frame names instead of wheel selects — **the lane grammar does not change** |
| new **dimensions** | `intensity` (a real level lane with real fades — and note that L3, "the pin is a gate, not a level", is a *ZQ03251 fact* that must then be retired, not generalised), `beam_count` as a literal parameter, per-beam colour, per-point blanking |
| new **safety**, the highest-risk part | the CH14 byte clamp becomes a **geometric clip in point space** (blank every point below the marked plane, before the DAC); the extent rule *disappears* — it is a byte-cap artefact; and the "hot beam" ban becomes a **dwell limiter / minimum angular velocity**, which has **no analogue in the current codebase**, because in DMX you cannot easily park a zero-scan dot and in ILDA it is one line of code. The preview must gain a **dwell heat map**, not just geometry |
| a **fixture profile** the editor reads | see §9.3 |

### 9.3 The eight things that must not be hard-coded

These are the corners this design refuses to paint itself into. Each is cheap now
and expensive later.

1. **No constant in the UI.** 40 Hz, 16 channels, the 25-value Y band, the 50 ms
   event floor, the 150 ms chop floor, the 8 Hz strobe cap, the 0.6 span/beat
   travel cap and the extent table all come from a **fixture profile object**
   served by the backend (today: derived from `config.py` plus the bench table).
   One profile per fixture kind, and the clip editor's grid, corridors and
   minimum widths are drawn from it.
2. **The `pattern` lane stays a TOKEN lane** whose values are opaque names
   resolved by the backend. It already is. An ILDA frame name drops in with no
   grammar change and no UI change.
3. **Glyph source and transform chain stay separate.** *How do I draw this shape*
   (a recipe table today, a frame file tomorrow) is a different module from *what
   does the engine do to it* (a backend call). §4.2 already splits them.
4. **The safety overlay is a QUERY, never a rule.** The UI must never compute a
   cap. It asks `preview_state()` / `preview_extent()`. Swap the engine and the
   overlay is still correct — or correctly says it does not know.
5. **The law meters are served, never mirrored.** 60 rows in 70 ms. There is no
   reason ever to re-implement one in the front end, and every reason not to.
6. **A clip owns 0..1 dimensions and names, never bytes.** Already true of the
   schema; the app must not "helpfully" store a resolved CH5 value.
7. **`unit` must be able to become a SET.** Today it is `both` / `L` / `R` /
   `alt` over exactly two heads. The day there are four projectors, `unit` needs
   to address any subset. The design file should carry `"unit": ["L"]` internally
   and let the compiler emit the current two-head vocabulary — a small change
   now, a schema migration later. **This is the one place today's grammar would
   actually bite.**
8. **One transport owner per fixture, enforced in the app.** Today that is
   `soundserver.py` on Art-Net universe 0. Tomorrow an ILDA DAC is a second
   transport under the same rule, and the AUDITION button routes to whichever
   owns the fixture being previewed. Never two senders.

### 9.4 The honest summary

Roughly **the timeline, the clip, the lanes, the gestures, the laws, the
transcription and the preview architecture survive an ILDA purchase**; the shape
browser becomes a real frame library, three new dimensions appear, and the safety
layer is rewritten from byte clamps to point-space clipping plus a dwell limiter.
That is the same split `RL-buy-lasers.md` §7.3 already prices for the engine:
~2 weeks of renderer work in which the Director contract, the moment vocabulary
and the schedule shape are all reusable unchanged.

---

## 10. ACCEPTANCE TESTS

The design is only claimed to work if these pass.

| # | test | bar |
|---|---|---|
| 1 | **Lossless round trip.** Import `inzo_overthinker.timecode.json`, change nothing, export | byte-identical file; byte-identical `expand` |
| 2 | **The five-minute drop.** A designer who has read §8 once builds `drop2` from scratch | under 5 minutes, and `laws` READY with 0 failed |
| 3 | **No second implementation.** grep the front end for a cap, a byte formula or a law threshold | zero hits. Every number arrives over the wire from Python |
| 4 | **The refusals fire in place.** Attempt each of the eleven rows in §5.10 | each refused at the point of the gesture, naming its number, offering its documented fallback |
| 5 | **The preview matches the wire.** Render a clip in the preview and through `wire_gate.py` | the same CH1–CH16 bytes at the same instants, allowing for the 75 ms lead |
| 6 | **Determinism.** Compile the same design file twice | byte-identical, both times |
| 7 | **Honesty.** Every shape glyph that is not a photo | carries `APPROX`, and the frame style matches its `desc_source` |
| 8 | **The pipeline is not bypassed.** Open a song with no annex, or with un-listened lanes | the app opens the ANNEX stage, not the timeline; the drop tools stay locked |
| 9 | **Safety.** Author a `tall` statement at size 1.0 at y 0.60 | the preview shows the rendered size (0.29) beside the authored one, in amber, before the file is ever saved |
| 10 | **Nothing is armed by accident.** Every save while drafting | writes `_<song>.timecode.json`, which `load_registry` skips |
| 11 | **The two taxonomies stay separate** (§1.1.1). Open the chop filter from a `fan` statement | **71** targets offered, not 9: `star`, `saw_wheel` and every other `tall` shape is a legal lit chop; only the 11 `line`s, the 1 `dot` field, `fan` itself and the refused `pose127` are excluded. And every one of the 62 tall shapes still shows its own size cap |

---

## APPENDIX A — the API the front end calls

Everything the UI needs, served by the designer backend. No other source of
numbers exists.

```
GET  /catalog/shapes                 85 entries: name, group, sel_byte,
                                     extent_class (the SAFETY class, 4 values),
                                     chop_family (extent_family(), 3 values — §1.1.1),
                                     verified, reason, desc, desc_source, preview recipe,
                                     photo url when one exists
GET  /catalog/colors                 CH2 names, bytes, bands, verified + reason
GET  /catalog/capabilities           gate, size, colour_stab, x_step, y_move, angle_band,
                                     spin, flow, wave, yflip_cut, pattern_chop, x_travel,
                                     draw_band1/2 — each with verified + reason
GET  /catalog/gestures               the 19 macros verbatim from _gestures.json
GET  /profile/fixture                THE FIXTURE PROFILE (§9.3.1): fps, channels, y band,
                                     extent rule, every ladder, every floor and cap
POST /preview/state                  -> dmx.laser_authored.preview_state(params)
                                        size/y authored vs rendered, extent_ok, refusals
POST /preview/extent                 -> dmx.laser.preview_extent(size, y, angle, group, sel, spin)
GET  /preview/cap?y=&dev=            -> dmx.laser.worst_dev_size_cap(y, dev)
POST /gesture/expand                 -> expand_gesture(t, kind, params, unit, state)
POST /compile                        design.json -> timecode.json (pure, deterministic)
POST /expand                         -> show.timecode.expand_show + write_expanded
POST /laws                           -> check_laws  (60 rows, ~70 ms)
POST /validate                       -> validate_file
POST /precompute                     -> build_expectations (the .anchors.npz sidecar)
POST /cuesheet                       -> cue_sheet_md
GET  /annex/{song}                   the timeline annex: grid, landmarks, lanes (with
                                     detail: t, conf, agree, sub, res_ms, off16, offgrid,
                                     db, step_db, lvl), coverage, landmark_checks
GET  /wire/last                      the last wire_metrics.json + its mtime (staleness)
POST /rig/preview/{song}/{t}         proxied to soundserver: the scene at t, on the rig
POST /rig/shape                      SHOW ON RIG, through the one Art-Net owner
```

## APPENDIX B — `dmx/laser_preview.json`

The preview recipes, beside the bench table, with the same precedence promise: **a
correction after a bench night is a data edit, never a code change.**

```json
{"schema": "laserpreview/1",
 "_doc": ["A STYLISED APPROXIMATION of each CH5 select, drawn from the bench",
          "table's `desc`. It is NOT a picture of the fixture's output. 77 of",
          "the 85 descs were themselves inferred from the shape's name; only",
          "8 were written by someone looking at the wall. Every consumer must",
          "render the APPROX badge and the desc_source. Replace an entry with",
          "a photograph (logs/bench/shapes/<group>_<sel>.jpg) the moment one",
          "exists — that is the whole point of this file being data."],
 "shapes": {
   "star":       {"family": "RADIAL", "recipe": ["radial", 5, "arm", 0.85],
                  "flat": false},
   "fan":        {"family": "FAN",    "recipe": ["fan", 10, 0.85, 1],
                  "flat": true},
   "dashed_line_fan": {"family": "FAN", "recipe": ["fan", 8, 0.85, 3],
                  "flat": true, "confidence": "user 2026-08-21"},
   "ellipse":    {"family": "RING",   "recipe": ["ring", 1.0, 0.55, "none", "solid"],
                  "flat": false, "confidence": "user 2026-08-21",
                  "note": "rotation-invariant"}
 }}
```

`flat` is a *drawing* hint (draw on the baseline with no height) and is
deliberately **not** the safety class: the safety class is read from
`dmx/laser_bench.json`, and the two are shown separately wherever they disagree
(§4.2.1 rule 8).

---

*Sources for §2, in order of use:*
[QuickShow cue grid](https://wiki.pangolin.com/doku.php?id=quickshow%3Acue_grid) ·
[BEYOND TimeLine](https://wiki.pangolin.com/doku.php?id=beyond:timeline) ·
[BEYOND effects](https://wiki.pangolin.com/doku.php?id=beyond%3Aeffects) ·
[BEYOND product page](https://pangolin.com/pages/beyond) ·
[LSX](https://innolasers.com/shop/index.php?id_product=18&controller=product) ·
[Mamba Black](https://www.cybermarket.co.uk/medialas-mamba-black-pack-laser-1002508.html) ·
[ILDA Image Data Transfer Format](https://www.ilda.com/resources/StandardsDocs/ILDA_IDTF14_rev011.pdf) ·
[ILDA parsing notes](http://www.ece.ualberta.ca/~elliott/ece492/appnotes/2010w/ILDA_Parsing_Tips/ILDA%20parser%20tips.txt) ·
[GDTF Annex E — wheel slot images](https://gdtf.eu/gdtf/annex/annex-e/) ·
[GDTF wheels how-to](https://gdtf-share.com/help/users/gdtf_howto/handle_wheels/index.html) ·
[MA forum: GDTF gobo visualization](https://forum.malighting.com/forum/thread/3702-gdtf-import-where-the-gobo-visualization/) ·
[Ableton clip envelopes](https://www.ableton.com/en/manual/clip-envelopes/) ·
[Ableton automation vs modulation](https://help.ableton.com/hc/en-us/articles/209070629-Working-with-Automation-and-Modulation) ·
[Elektron conditional / parameter locks](https://www.manualslib.com/manual/3436437/Elektron-Digitakt-Ii.html?page=48) ·
[Serato main waveform](https://support.serato.com/hc/en-us/articles/224969307-Main-Waveform-Display) ·
[Serato stems](https://support.serato.com/hc/en-us/articles/6214861307663-Misc-Stems) ·
[libdjwaveform — STFT to colour](https://github.com/turbo/libdjwaveform)
