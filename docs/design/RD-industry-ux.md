# RD-industry-ux.md — industry-standard UX for the show authoring app

**Audience:** whoever builds the app the user described — *"a program to manually
design and script timecoded light shows that then get saved into the directory
for use with soundserver."* **Status:** research + recommendation. Not a
contract. `TIMECODE.md` is the contract, `docs/shows/AUTHORING.md` the grammar
the app emits, `docs/shows/CHOREO_PROCESS.md` the pipeline the app must make
easy, `docs/research/RL-BRIEF.md` the craft law. Where this file disagrees with
any of those, they win.

---

## 0. THE ONE-PARAGRAPH THESIS

Every tool surveyed below — BEYOND, MagicQ, Eos, Resolume, MadMapper, QLC+,
Lightkey, CuePoints — is an **authoring surface for a renderer it cannot
predict**. The designer places a cue, presses play, and finds out in the room
whether it produced light. This repo is the rare case where that is not true:
`show/timecode.py` can dry-render every authored name against a real
`ZQ03251Laser` before anything is saved, `logs/gate/wire_harness/wire_drive.py`
can render the entire show through the real Director and the real `DMXShow`
deterministically off a fake Art-Net link, and
`python -m show.timecode laws` prints **59–60 rows, each with the number that
decided it**. No product on the market has that. So the app should not copy the
industry's core loop (place → play → hope). It should copy the industry's
*vocabulary and hand-feel* — which are excellent, universally known, and free —
and replace the industry's *feedback loop* with the one this engine already
owns. **Steal the transport, the waveform, the palettes and the shortcuts.
Refuse the guesswork.**

The second thesis, which decides half the ADOPT/SKIP calls below: **this is not
a lighting console.** A console patches an unknown rig and drives it live. This
app has a fixed rig, a fixed 16-channel fixture with a bench-measured envelope,
and one output format — `docs/shows/<song>.timecode.json`. It is the visual
equivalent of `docs/shows/_build_inzo_overthinker.py`, a 2536-line Python
builder. Everything a console does that assumes an unknown rig or a live
operator is out of scope, and every one of those omissions buys screen space for
something that matters.

---

## 1. TIMELINE-BASED SOFTWARE — THE SURVEY

### 1.1 What each tool actually is

| tool | shape of the thing | timeline? | what it is good at | what transfers here |
|---|---|---|---|---|
| **Pangolin BEYOND** | laser show software + cue grid + multimedia timeline | yes — drag cues from the Workspace Cue Grid onto tracks; audio loads as the top track (WAV/MP3); add tracks with a `+` under the last one | the two-surface model: a **grid** of ready things and a **timeline** you drop them onto; an effects engine whose durations are *in beats or in seconds* | the grid↔timeline duality; effect duration in BEATS; phase/delay; ping-pong and discrete-step waveforms |
| **Pangolin QuickShow** | the same cue grid, no timeline; "QuickTools" + the Advanced Shape (abstract) editor | no | the **Advanced Shape editor**: pick a base shape, stack Oscillators / Modulators / Effects, and deliberately use "terms like Loops and Speed instead of Frequency and other arcane language" | the layered shape-building metaphor and the plain-language naming rule |
| **Resolume Arena** | live VJ canvas: layers (rows) × columns (scenes) × decks | **no native timeline** — columns fire whole looks at once; SMPTE timecode can trigger clips | non-linear performance; the column = "one look, all layers, GO" | the column idea → a **snapshot/scene** button in the palette pane |
| **MadMapper** | projection mapping + a real timeline with keyframe animation, audio sync, BeatTracking | yes | timeline cues + keyframes for *repeatable* installation shows — explicitly the thing Resolume is not | keyframes as first-class objects, not a hidden automation mode |
| **ChamSys MagicQ** | console; cue stacks, timecode per stack, a **Timeline Editor** showing the audio file against cue-stack steps; `SHIFT + RECORD TC` learns timing live by pressing GO | yes | live timing capture, then visual correction against the waveform; per-stack timecode offset | tap-to-place then correct visually (v2); per-object time offset |
| **ETC Eos** | console; palettes (intensity / focus / colour / beam), presets, groups, effects that reference palettes | timecode event lists, not a graphical timeline | the **referenced-data model**: palettes are references, and "changes to the palettes are propagated into all the places the palette is stored such as presets, cues and effects" | the single most valuable idea in the whole survey — see §4 |
| **grandMA3** | console; **Phasers** replace effects — a graphical multi-step editor for anything that moves, with a 2D visual editor | timecode pool + tracks | one editor for every dynamic attribute, with a picture of the motion | the "one editor for anything that moves" principle |
| **QLC+ Show Manager** | free; Shows contain Tracks, each bound to a Scene; Sequences and Audio items on tracks; per-track **mute/solo**; right-click → Preview waveform, Align to cursor, Lock/Unlock | yes | the honest minimum: tracks, items, mute/solo, snap-to-cursor, lock | mute/solo/lock semantics; "align to cursor" as an explicit verb |
| **Lightkey** | Mac DMX control; Live view splittable into up to three panes | live-first | approachability; pane splitting | the three-pane split as a layout default |
| **L8** | visualiser + built-in DMX sequencer in one app | yes | design and preview in one place — no round trip | the app should preview *in-app*, never "export and go look" |
| **Vectorworks Vision / Capture / Depence** | previsualisers | n/a | Capture converts to LIVE view in seconds where others take 10–30 min; Depence is the high-fidelity end (volumetric fog, lasers, pyro) | see §5 — the fidelity question |
| **CuePoints** | the closest analogue to what the user asked for: mark up a track, generate timecode, export cues to MA3 / MA2 / Eos with labels, fade times and timecode positions | yes | colour-coded marker *types*, labels, fade times, spreadsheet export, video reference track | the marker-type model and (verbatim) its keyboard map |
| **Ableton Live / Reaper** | DAWs bolted onto lighting rigs via LTC/MTC | yes | the hand-feel everyone already has; Reaper generates LTC/MTC cleanly, Live needs a Max device | the entire transport and editing vocabulary |

### 1.2 The standard timeline vocabulary, and what each word must mean here

The industry does not agree on these words. It half-agrees, which is worse. Pin
them once, in the engine's own terms, and never drift:

| word | industry meaning | what it MUST mean in this app |
|---|---|---|
| **track** | a horizontal row owning one output | one of the engine's `TRACKS` — `lasers` `movers` `ceiling` `triangle` `accent` `room` `look`. Not a fixture. The rig is fixed and shipped. |
| **lane** | (DAW) an automation sub-row | exactly the grammar's lane names: lasers `size` `size_follow` `gate` `color` `x` `y` `angle` `yflip` `draw` `pattern` `lit` `canon` `freeze` `symmetry`; movers `dim` `pose` `flash`; ceiling `dim` `flash` `program`; triangle `dim` `flash`. Nothing else may appear as a lane. |
| **clip** | a bounded media object you move around | **does not exist here.** A show has cues, not clips. Refuse the metaphor — it implies trim/fade/ripple semantics the engine has no field for. |
| **cue** | a fired instruction | a `cues[]` entry: `{at, label, track, action, params}`. The hand-written list; `show.source_cues` keeps it as authored. |
| **event / step** | — | one row of `<song>.timecode.expanded.json`: instant, unit, dimension, value, source cue. **That file is what fires.** The cue↔event distinction is load-bearing and the UI must show both. |
| **keyframe** | a point on an automation curve | the nearest engine object is a `lasers.step` with an `env` `[attack, hold, release]` in FRAMES, or one step of a `ramp` / `ladder` / `ramp_return` op. Curves are not free-form: they expand onto whole DMX frames at 40 Hz. |
| **envelope / automation** | a drawn curve | a `pattern` lane's step string, a `size_follow`, or a long `lasers.step` ramp. RL-BRIEF §5.1 prices a sweep as **ONE event**, and the v2.5 builder leans on it — `watts_intro` carries a single **20.4-second** size envelope. The app must be able to draw that and count it as one. |
| **layer** | stacked rendering | the three craft layers — **STATEMENT** / **TICK** / **GESTURE**. Make them a visible axis, not a naming convention. |
| **marker** | a named instant | annex landmarks + `hard_lock.anchors` + the L16 keepers. Read-mostly: they come from `<song>_timeline.json` and `_evidence.md`, each with a ± and a confidence. |
| **region** | a named span | `sections[]` — `{name, kind, rank, from, to}`. **These are the metering buckets**: every density floor, anti-periodicity window, escalation score and L17 contrast row is per section. A region here is not decoration; a wrong `kind` "is worse than no section". |
| **snap / quantise** | nearest grid unit | nearest **onset** first, subdivision second. See §6.3 — the most important disagreement with the industry. |
| **loop / punch** | repeat a span / record into it | loop a section for audition and re-render only that window. Punch has no meaning without live capture (v2). |
| **nudge** | move by a small fixed amount | ± one **DMX frame** = 25 ms at `DMX_FPS = 40`. Not a video frame. |
| **ripple vs overwrite** | later material shifts vs stays | see §2 — ripple is REFUSED. |

---

## 2. DAW CONVENTIONS WORTH STEALING (AND THE ONE TO REFUSE)

Everything here is free: the user already knows it, and every hour not spent
inventing an interaction is an hour spent on the laser grammar.

**Steal outright.** Spacebar = play/pause. Click the overview to locate. Drag the
playhead to scrub. `Home`/`End`. Zoom to fit, zoom to selection, zoom at the
pointer on `Ctrl`+wheel. Mute / solo per track. Copy / paste / duplicate
preserving relative timing, plus paste-at-playhead. A linear, named undo history.
A properties inspector for the selection. A browser/palette pane on the left.
Multi-select with `Shift` and `Ctrl`. `Ctrl+S`, `Ctrl+Z`, `Ctrl+Shift+Z`. None of
this is a design decision; departing from it is.

**Steal with modification.**

* **Solo** in a DAW is monitoring. Here it should mean what `wire_gate.py --loo`
  already means: render with everything else standing down, so you can see what
  *this* track contributes to the wire. Mute/solo are **view state, never file
  state** — they must not survive a save. A muted track that silently ships is a
  whole class of bug this repo has already paid for.
* **Arm** in a DAW means record-enable. There is no live recording in v1, so
  reuse the word for the engine's own meaning: a file whose name starts with `_`
  is never armed (`load_registry` skips `docs/shows/_*.timecode.json`). Make the
  draft/armed distinction a big visible toggle that renames the file.
* **The subdivision selector** stays, but the list is `ONSET / 1/32 / 1/16 /
  1/12 / 1/8 / beat / bar / OFF` with **ONSET as the default**, and the current
  target drawn on the ruler.
* **Nudge** is ±1 DMX frame (25 ms), ±1 subdivision with `Shift`. Nudging past a
  bench floor (the 150 ms chop floor, the 3-frame / 75 ms gate floor) must refuse
  *with the number*, not clamp silently.

**Refuse.**

* **Ripple edit — SKIP, hard.** In a DAW ripple exists because the material *is*
  the timeline. Here the material is a fixed audio master and every cue's value
  is its relationship to a measured instant in that master. Rippling a deletion
  would desync every later cue from the sound by the deleted duration and
  silently invalidate the anchors sidecar, the landmark cross-checks and every
  L5 onset-answer measurement. Offer instead an explicit **"shift selection by
  ±Δ"**, typed in ms or subdivisions, with a warning row listing which onsets the
  selection stops answering.
* **Tempo mapping / BPM detection — SKIP.** `grid` is copied verbatim from the
  annex and `constant` must be `true`; CHOREO §1.3 requires two or more
  independent methods per number before a BPM is believed. An app that offers a
  "detect tempo" button will be used, and it will be wrong — the shipped example
  is three aggregators quoting 128 BPM against a measured, phase-locked
  90.000 ± 0.005 (1.1 ms of slip over 112 s). The grid is **read-only, displayed
  with its ± and its provenance**.
* **Free-form Bézier automation — SKIP.** The engine has no continuous
  automation object; everything lands on whole 40 Hz frames through
  `parse_steps` / `ramp` / `ladder`. Draw curves if you like, but quantise to
  frames *as the user draws* and show the resulting step count, or the picture
  lies.
* **Randomise / humanize — SKIP.** "There is no randomness anywhere. Two loads
  of one file expand byte-identically." Variety comes from `vary` — `cycle`,
  `swap_units_every_bars`, `cycle_beats` — which is enumerated and reviewable.
  BEYOND's effect-waveform list includes `Random`; take the other five and leave
  that one.

---

## 3. WAVEFORM DISPLAY

### 3.1 How the multicolour waveform actually works

Serato colours the waveform by the spectrum of the sound: **red = low (bass),
green = mid, blue = high (treble)**, with the crossovers measured by users at
roughly **200 Hz** (red↔green) and **1.5 kHz** (green↔blue). `Ctrl`+click
switches to an explicit three-band stacked view. Rekordbox ships the same idea
as its 3-band RGB waveform with section markers.

Why it reads at a glance: it is not a spectrogram, it is a *three-way colour mix
per column*, so the eye gets loudness from the envelope height and
instrumentation from hue in one saccade. A kick reads as a red spike; a hat
pattern reads as a blue haze; a filter sweep reads as a whole block travelling
from blue to red. That is exactly the information a lighting designer needs
before deciding which lane owns which laser dimension.

**Two waveforms, always.** Serato's layout is a full-track **overview** with a
position marker — you click it to jump, and it is "useful for finding
transitions" — plus a zoomed **main waveform** with the playhead. The pair solves
the fundamental timeline problem, whole-song shape and 25 ms of detail at the
same time, and every DAW, DJ tool and CuePoints ships some version of it.

**Beat grids.** Rekordbox's convention: the first beat of the grid is a **red**
line (the downbeat), subsequent beats white, and the grid is hand-editable
because auto-detection is wrong often enough to matter. Cue points appear as
small coloured markers on the overview.

**Stems.** Serato Stems, VirtualDJ and djay's Neural Mix all separate a track
into 4–5 parts in real time. Serato recolours the *one* main waveform as stem
levels change; **djay Pro draws a separate colour-coded waveform per stem —
drums, bass, harmonics, vocals** — which is the layout the user asked for and the
one worth copying. VirtualDJ's own forum states why nobody else does it: five
stems × four decks would be twenty waveforms. **This app has one deck**, so the
objection evaporates.

### 3.2 What this app should draw — and where it comes from

This is where the repo is ahead of the industry and should act like it. Three of
the four data sources already exist on disk.

| row | source | call | note |
|---|---|---|---|
| **Overview waveform**, whole song, click to locate | the WAV | ADOPT | with `sections[]` drawn as coloured bands beneath — the show's own structure, not a guessed one |
| **Detail waveform**, zoomed, playhead-centred | the WAV | ADOPT | |
| **Band colouring** | the mix | ADAPT | **do not use Serato's crossovers.** Colour by the bands the *law* measures: kick 30–110 Hz, snare 180–450 Hz + 2–8 kHz, wub — the band roles `tools/transcribe_lanes.py` publishes. The colour on screen must be the band the metric counts, or the picture teaches the wrong lesson. |
| **Stem lanes** — drums / bass / vocals / other | `logs/cache/stems/<tag>/*.npy`, already cached for all six shipped songs | **ADOPT** | free. Four toggleable lanes, one colour each. **No new separation engine** — `transcribe_lanes.py` owns htdemucs and its cache is the single source. |
| **Beat grid + downbeat** | `grid` from the annex | ADAPT | read-only, with provenance on hover (`90.000 ± 0.005 BPM, 4 methods, 1.1 ms slip over 112 s`). Bar numbers on the ruler, `beat16` ticks at the current snap subdivision. |
| **Landmark markers** | `landmarks` + `fingerprint_landmarks` | ADAPT | each carries a ± and a confidence — draw the ± as a bracket, not a hairline. Anchors get their own glyph and show `precompute`'s measured skew (Overthinker's 5.335 anchor reads +52 ms against a 40 ms cap and is kept anyway, with the reason). |
| **ONSET LANE RIBBONS** — kick / snare / wub / wub_lfo / vocal / lead | `lanes.detail` in `<song>_timeline.json` | **ADAPT — the app's actual superpower** | see below |

**The onset ribbons are the feature no shipping tool has.** The annex publishes,
per onset: raw time `t`, grid `step`, residual `res_ms`, finest authorable
subdivision `sub`, method agreement `agree`, confidence `conf`, measured loudness
`lvl`, and the flags `offgrid` / `off16`. Draw one ribbon per lane where

* tick **position** = the raw `t` (never the snapped step),
* tick **height** = `lvl`, so the hierarchy law — *"every note is ASSIGNED, not
  every note is LOUD"* — is visible while authoring,
* tick **opacity** = `conf` (3-of-3 high / 2-of-3 med / single strong detector
  low), so you can see which hits are one detector's word,
* ticks with `off16` set get a distinct colour, because those **must** be
  authored to `at.t_s` rather than to a step — Overthinker has 41 kick / 15 snare
  / 59 wub onsets off *every* authorable subdivision,
* and an **answered / unanswered overlay**: an onset with no laser event within
  ±1/32 is drawn hollow. L5 wants ≥ 90 % of kick+snare+wub inside drops answered
  within ±83 ms at 90 BPM. Make the 10 % you are missing visible *while you
  author*, instead of a percentage printed after the fact.

That last overlay is, on its own, worth more than any visualiser in §5.

**Skip:** DJ-style hot cues and loop rolls (no performance surface here), key
detection, waveform "themes", and any auto beat-grid editor — the grid is the
annex's and the annex wins.

---

## 4. CUE AND EFFECT LIBRARIES

### 4.1 What the industry does, and which part is good

**Eos has the right model and it is worth stating plainly.** Palettes are typed
by parameter family — **intensity, focus, colour, beam** — and they are
**referenced data**: an edit propagates into every preset, cue and effect that
stores them. Beam palettes remember "zoom, edge, gobos, and animations"; colour
palettes remember hue and saturation. Three consequences follow, all correct:

1. one edit fixes every use;
2. the cue list stays readable because it names a palette, not 400 numbers;
3. the palette *type* tells you which dimension you are about to move — which is
   precisely what L5 needs ("no two excursions live on one dimension").

**grandMA3** unifies everything dynamic into **Phasers**, with a graphical
multi-step editor for 2D movement, colour and more. One editor for anything that
moves is the right instinct.

**Resolume** organises by **layer × column × deck** and fires a whole column as
one look — a "snapshot" idea worth keeping.

**BEYOND** ships 2000+ pre-programmed cues in a grid, plus an effects engine
whose *properties* are the useful part: duration in **seconds or in beats**
(a clock icon vs a metronome icon), waveform (linear / accelerate / decelerate /
ping-pong / discrete steps / random / custom), **Delay as phase, in percent**,
and **Damping** as an exponential decay of amplitude.

**QuickShow's Advanced Shape editor** is the best-designed thing in the survey,
and the reason is a naming decision: it uses "terms like **Loops** and **Speed**
instead of Frequency and other arcane language," and it builds by stacking — base
shape → colour banks → effects → final effects. Approachability came from
vocabulary, not from hiding features.

### 4.2 What makes a palette pleasant vs awful

Pleasant: typed by what it moves; previewable before you commit; searchable;
favouritable; shows the last few things you used; tells you what it will cost.
Awful: a flat alphabetical list of names with no preview, no type and no cost.

Awful is also how this repo got its worst bug. **15 of 18 authored laser gestures
produced no light for a year** because the v1 validator checked only that the
name was in a dictionary. `beam_whip`, `triple_pop`, `scissor_arm`, `sheet_drop`
and `laser_dark` were "vocabulary" that nothing rendered.

### 4.3 The four palettes this app should ship

Mirror the three craft layers, because that is how the designer already thinks
and how the laws already meter.

**(1) STATEMENTS** — `lasers.state` presets: pattern + colour + size + x + y +
angle-or-spin + yflip + symmetry, per unit. Named, referenced Eos-style, and
re-editable. Show for each: a thumbnail, the extent class, and the **live size
cap at the current y** from `dmx.laser.worst_dev_size_cap(y, dev)`
(0.50 at the top of the band, 0.376 at y 0.75, 0.251 at y 0.50).

**(2) THE SHAPE WHEEL** — the 85 CH5 selects from `dmx/laser_bench.json`, each
with `group` (geo 42 / dots 22 / edge 21), `sel_byte`, `extent_class`
(tall 62 / line 11 / fanlike 11 / dot 1), `verified` + `reason`, and a human
`desc` ("circle with sawtooth teeth", "two wide rectangles STACKED vertically",
"three straight blades from the centre, propeller-like"). Browse as a **grid of
thumbnails filterable by group and by extent class** — because a chop is legal
only *inside one extent class*, and the filter is the rule made visible.

**(3) GESTURES** — the 19 macros, read live from `docs/shows/_gestures.json`
including each macro's `reads` and `defaults`. Never hard-code the list: a
twentieth macro is a data edit and the palette must pick it up for free. A
parameter the macro does not `read` is a load error, so the inspector should
offer exactly `reads` and nothing else.

**(4) TICK TEMPLATES** — pattern step-strings and onset-lane recipes
(`grid: {"onsets": "wub", "quantize": 32}` with a `steps` cycle), plus `vary`
blocks. This is the "how does the rhythm sit" library, and it is where L7d's
`cycle_beats: 3` lives.

### 4.4 The two palette features the industry does not have, and must be here

* **A REFUSED state, with the reason and the unlock.** `laser_bench.json` already
  carries `verified: false` plus a named `reason` per entry — `draw_band1`:
  *"CH16 manual band 1 is the manual's claim, unconfirmed; run laser_test
  'drawtest'"*. Draw those greyed, reason on hover, with the exact command that
  unlocks them. Unlocking is a **data** edit — it is what `laser_bench_wizard.py`
  writes — so the palette must reload from the file, never from a build constant.
  This single pattern makes trap 1 structurally impossible.
* **A COST badge per entry.** What does dropping this on the timeline do to the
  law table? A gate burst spends its own `dur_s` of `strobe_budget_s`. A pattern
  chop consumes a 150 ms CH4/CH5 hold on that unit. A `white_hit` demands a void
  in front of it (L8) and ≤ 4 white frames (L9). A tall shape at this y caps at
  `worst_dev_size_cap`. Show the number **before** the drop, not after the gate.

**SKIP:** importing BEYOND/ILDA content libraries, a 2000-cue starter pack, and
anything that lets a name exist in the palette without a bench-verified byte
behind it.

---

## 5. PREVIEW AND PREVISUALISATION

### 5.1 What the industry builds

Depence is the high end — one real-time engine for lighting, lasers, pyro and
multimedia, with volumetric fog reacting to beams; the 2025 baseline is that
real-time DMX rendering is table stakes. Capture trades fidelity for speed and
"converts to LIVE view in seconds where other software can take 10–30 minutes".
Vectorworks Vision wins where CAD paperwork matters. L8 puts visualiser and
sequencer in one app so there is no round trip. BEYOND previews laser output in
its own window.

### 5.2 What fidelity is actually worth here

**Not much, and that is a feature.** The design questions this app must answer
are:

1. Does the geometry read as one object or as two fans? (symmetry, x spread)
2. Is anything below the marked floor? — **a safety question**, and the only one
   where being wrong is expensive.
3. Does the drop bar look busier than the build bar? (contrast, L17)
4. Did that gesture move a byte at all? (L11)

A photoreal volumetric renderer answers none of those better than a clean 2D
diagram, and would take longer to build than the rest of the app. Meanwhile
questions 2 and 4 are answered *exactly* — not approximately — by a render the
repo already has.

### 5.3 The recommendation: the preview IS the real render

**Do not write a second renderer. Ever.**
`logs/gate/wire_harness/wire_drive.py` already steps the real
`show.director.Director` at `DIRECTOR_FPS` (100) and the real `dmx.show.DMXShow`
through `_frame()` at `DMX_FPS` (40) on one injected 200 Hz master clock, off a
fake Art-Net link, and reads the bytes back out of the universe buffers — "the
last thing before the socket" — with `reset_room_state()` making two renders
byte-identical. That is the preview engine. The app renders the working file to a
byte timeline, caches it, and plays the cache against the audio.

Consequences, all good:

* the picture cannot drift from the room, because it is produced by the same code
  path the room runs;
* the 75 ms `LASER_SCHEDULE_LEAD_S` is already inside it, so the app must
  **never** offer a "compensate for laser lead" control — compensating twice is
  the classic error and CHOREO §4.8 names it;
* "did this gesture move a byte" becomes a diff, not an opinion;
* re-render is per-window, so editing a bar costs a bar.

### 5.4 What to draw, v1

* **Beam view (2D, front elevation, room space).** Both laser units: shape from
  CH4/CH5, size from CH8, x from CH13, y from CH14, colour from CH2, rotation
  from CH10, lit from CH1. Draw the **extent floor as a hard line** with the
  shape's computed bottom edge against it — the safety row, permanently on
  screen.
* **Plan view (2D, top-down).** 8 booth movers + 4 mid movers as pan/tilt vectors
  with dimmer as opacity; the 8×200 WLED ceiling rows as a grid; the 1014-LED
  triangle as an outline. Enough to see "the bed is a rhythm echo" or "the bed is
  fighting the beams".
* **Channel inspector.** CH1–CH16 per unit at the playhead, changed bytes
  highlighted since the previous frame. This is a console's output view and it is
  the fastest debugging surface that exists.
* **Haze is assumed, not simulated.** The room note is "the geometry does not
  read without it"; the app's job is geometry, not glow.

**SKIP for v1:** 3D, volumetric scattering, gobo imagery, shadows, textured
surfaces, camera moves, video export. **SKIP permanently:** letting the app send
Art-Net. `soundserver.py` already exposes
`POST /show/timecode/{song}/preview/{t}` for a bench spot-check on the real rig —
use that endpoint, never a second sender. Two Art-Net sources on universe 0 is
exactly the failure the user's own test script warns about ("close QLC+ and
anything else sending Art-Net").

---

## 6. THE FIVE THINGS THESE TOOLS GET WRONG

Opinionated, specific, and each with a measured example in this repo.

### 6.1 They validate at export, not while you author

Every console in §1 finds out in the room. The loop is place → play → squint →
adjust, and it is why timecode programming has the reputation it does:
practitioners describe it as "really time consuming", time spent "looking at a
clock or scrutinizing frames" instead of designing, and one working LD calls
timecode "the auto tune of lighting designers — a lazy choice". The tedium is not
intrinsic to timecode. It is the cost of a tool that can tell you nothing until
you press play.

This engine can tell you 59–60 things, each with the number that decided it, in
the time it takes to run `python -m show.timecode laws`. **Put the law table in a
permanent gutter.** Every row PASS/FAIL/WARN with its number; click a failing row
to select the events responsible; re-run incrementally on edit. This is the app's
reason to exist and it should be visible in the first screenshot.

### 6.2 They show you the cue list and call it the show

The timeline shows what you asked for. The fixture shows what happened. These
diverge constantly, and no surveyed tool draws the difference:

* 15 of 18 authored gestures produced no light — the names were real, the bytes
  were not;
* gate 3 certified a show READY while reporting `fan_wipe 15.1 %` for a show
  whose lasers were never on `fan_wipe`, because the metric read
  `frame.laser_cue` while the room resolves `laser_override` first;
* all 8 wipe-throughs rendered as a unison pan with the right unit **pinned
  against CH13 127 for 75–425 ms**, because a per-unit x op is re-mapped by the
  statement's symmetry;
* **8516 of 16819 lit unit-frames** carried an uncapped tall shape, one bloom
  reaching **1.40 bands below the floor the user had marked** — and L14 passed,
  because it asked the same wrong function.

So: **every track gets two rows.** A SOURCE row (what you authored, where a sweep
is ONE event per RL-BRIEF §5.1) and a WIRE row (byte changes from the render).
They will not match, and the gap is information, not a bug: CHOREO §2.1's own
tables read authored contrast 5.73× against wire contrast 3.63× on the same show,
and reading those as a discrepancy rather than as two questions is a documented
way to fix the wrong thing.

### 6.3 They snap to a grid and call it synchronisation

This is the one that would do the most damage. Every tool's quantise targets are
subdivisions of a metronome. Music is not on the metronome:

* Overthinker publishes **41 kick / 15 snare / 59 wub onsets off *every*
  authorable subdivision**;
* the biggest instant in the show — the DROP 2B slam at **202.728 s — drags 65 ms
  behind its bar**, and is authored to `at.t_s` for exactly that reason;
* the shipped shows land **100 % of their 90 shape chops within 25 ms of a
  transcribed onset, median 0 ms** — unreachable if your snap target is a grid
  line.

**Snap must default to ONSET.** Click near a hit and the cue lands on the
measured onset, not the sixteenth nearest it. The grid is the fallback and `OFF`
is a first-class choice. Correspondingly, draw the onset ribbons *above* the beat
grid, not below it — visual hierarchy is an argument.

Second half of the same mistake: **regularity is not groove.** L7b prices a lane
against its own source lane's gap histogram precisely because a size lane that
mirrors the wub rhythm is fine, and *"what it may not be is more regular than the
bass."* A quantise-everything tool produces exactly the thing this repo diagnosed
as "a generator wearing a transcription's clothes".

### 6.4 The effect palette is a flat list of names with no preview and no price

Covered in §4.2 and §4.4. The industry's version of this failure is mild — you
pick a wrong-looking effect and change it. This rig's version is that a name can
be *authorable, spelled correctly, present in the dictionary, and physically
incapable of producing light* — or worse, capable of producing light **below the
floor the user marked**. A palette that shows a name without its bench state, its
extent class and its cost is not a convenience; it is the mechanism of this
repo's two most expensive bugs.

### 6.5 The show file is a binary blob nobody can review

Console show files and BEYOND workspaces are opaque. You cannot diff them, code-
review them, or bulk-fix them when the bench corrects a byte or the transcription
corrects a lane. This repo went the other way for a stated reason: ~950 events is
7–9 k lines of JSON, "unreviewable by eye and unfixable in bulk", so the show is
authored as **a deterministic Python builder that emits the JSON**, and re-running
it must be byte-identical.

An app that opens that JSON, lets you drag things, and writes it back with keys
reordered and floats reformatted **destroys the entire review pipeline** — the
critic stage, the revise reports, the determinism check, the git history. Three
hard requirements follow, and they are not negotiable:

1. **Byte-stable round-trip.** Open + save with no edits ⇒ zero-byte diff. Stable
   key order, stable float formatting, preserved `_`-prefixed comment keys and
   `_README` blocks.
2. **The diff is a first-class view.** Show the JSON diff before writing, the way
   `laser_bench_wizard.py` step 15 shows a unified diff before it touches
   `config.py`.
3. **Never `sed -i`, never rewrite line endings.** `config.py` is CRLF, the docs
   are LF, and a one-line edit that produced a whole-file diff has already cost
   this repo a commit.

*(An honourable-mention sixth: they let you compensate for latency by hand. The
engine's `LASER_SCHEDULE_LEAD_S = 0.075` already moves the wire 75 ms early so
the photons land on the authored instant. Any "offset" control the app exposes
will eventually be used to fix a problem that is not there, and the result is a
show 75 ms late everywhere. Do not ship one.)*

---

## 7. RECOMMENDED FEATURE SET

Legend: **ADOPT** = take the industry convention as-is. **ADAPT** = take it, but
change it for this engine/rig. **SKIP** = deliberately refuse.

### 7.1 v1 — transport, timeline, editing

| # | feature | call | one-line reason |
|---|---|---|---|
| 1 | Spacebar transport, playhead scrub, `Home`/`End`, click-overview-to-locate | ADOPT | universal; departing from it is the design decision, not keeping it |
| 2 | Two-waveform layout: overview + zoomed detail | ADOPT | the only known solution to "whole song and 25 ms at once" |
| 3 | Zoom to fit / to selection / at pointer | ADOPT | the timeline spans four minutes at 25 ms resolution |
| 4 | Tracks = engine tracks; lanes = grammar lane names, verbatim | ADAPT | a lane the grammar cannot express is a lane that cannot be saved |
| 5 | Per-unit L / R sub-lanes on every laser lane | ADAPT | the rig is a pair; symmetry and canon are meaningless without seeing both |
| 6 | STATEMENT / TICK / GESTURE as a visible layer axis | ADAPT | it is how the craft laws meter and how the user's own keep-list is worded |
| 7 | Snap targets `ONSET / 1/32 / 1/16 / 1/12 / 1/8 / beat / bar / OFF`, ONSET default | ADAPT | 115 of Overthinker's onsets are off every authorable subdivision |
| 8 | Nudge ±1 DMX frame (25 ms) / ±1 subdivision, refusing below bench floors with the number | ADAPT | the 150 ms chop floor and the 3-frame gate floor are physics, not preferences |
| 9 | Sections as first-class regions, typed by `kind`, with a live law diff on edit | ADAPT | sections are the metering buckets; a wrong `kind` is worse than no section |
| 10 | Markers: annex landmarks, anchors and L16 keepers, drawn with their ± | ADAPT | the tolerance is part of the datum |
| 11 | Mute / solo per track, view-state only; solo = `--loo` semantics | ADAPT | a muted track that ships is a bug class; solo should mean "what does this contribute to the wire" |
| 12 | Copy / paste / duplicate preserving timing; paste-at-playhead; duplicate +1 bar | ADOPT | the bread and butter of building a ride |
| 13 | Shift-selection-by-Δ (typed) with an "onsets no longer answered" warning | ADAPT | the safe replacement for ripple |
| 14 | **Ripple edit** | **SKIP** | the audio master is fixed; rippling desyncs every later cue from the sound |
| 15 | Linear named undo history | ADOPT | expected, and edits here are cheap to describe ("chop → saw_wheel at 72.85") |
| 16 | Properties inspector, typed per (track, action) | ADOPT | `_check_params` already knows the required/optional keys for every pair |
| 17 | Four-pane layout: palette (left), timeline (centre), inspector (right), preview + law gutter (top/bottom) | ADOPT | Lightkey's splittable panes; these are the four things needed at once |
| 18 | Loop a section for audition; re-render only that window | ADAPT | a full render is expensive; a bar edit should cost a bar |
| 19 | **Tempo detection / grid editing** | **SKIP** | the grid is the annex's, verified by ≥ 2 independent methods, `constant: true` |
| 20 | **Free-form Bézier automation** | **SKIP** | no continuous automation object exists; everything lands on 40 Hz frames |
| 21 | **Randomise / humanize** | **SKIP** | two loads of one file must expand byte-identically |

### 7.2 v1 — waveform and music

| # | feature | call | one-line reason |
|---|---|---|---|
| 22 | 3-band colour waveform | ADAPT | colour by the law's own bands (kick 30–110, snare 180–450 + 2–8 k, wub), not Serato's 200 Hz / 1.5 kHz |
| 23 | Stem lanes: drums / bass / vocals / other, toggleable | ADOPT | djay's per-stem layout; the data is already cached under `logs/cache/stems/<tag>/` |
| 24 | A second stem separator inside the app | SKIP | `transcribe_lanes.py` owns htdemucs; a second separator is a second truth |
| 25 | Beat grid, red downbeat, bar numbers, subdivision ticks | ADAPT | rekordbox's convention, read-only, with provenance on hover |
| 26 | **Onset ribbons** per lane: position = raw `t`, height = `lvl`, opacity = `conf`, off-grid flagged | ADAPT | no shipping tool has this; it is the difference between authoring to the grid and authoring to the sound |
| 27 | **Answered / unanswered overlay** against ±1/32 | ADAPT | makes L5's 90 % target visible while authoring instead of after |
| 28 | Audition click track (the lanes' own `_click.wav`) | ADOPT | CHOREO §1.4: "the one stage where a human ear is the gate" |
| 29 | DJ hot cues, loop rolls, key detection | SKIP | no performance surface here |

### 7.3 v1 — palettes and the laser designer

| # | feature | call | one-line reason |
|---|---|---|---|
| 30 | Referenced palettes (edit once, propagates), typed by parameter family | ADOPT | Eos's model, and it maps exactly onto L5's one-lane-per-dimension rule |
| 31 | Favourites + recently-used + search | ADOPT | an 85-shape wheel is unusable without search |
| 32 | Shape-wheel browser: thumbnail, `desc`, group, `extent_class`, `sel_byte`, live size cap at current y | ADAPT | filter by extent class, because a chop is legal only inside one |
| 33 | Refused entries greyed, with `reason` and the unlock command, reloaded from `laser_bench.json` | ADAPT | makes "a name nothing renders" structurally impossible |
| 34 | Cost badge per entry (strobe seconds, chop-floor consumption, event count, void requirement) | ADAPT | the price before the drop, not after the gate |
| 35 | Gestures pane read live from `_gestures.json`, offering exactly each macro's `reads` | ADAPT | a twentieth macro is a data edit and must appear for free; an unread parameter is a load error |
| 36 | **Statement designer**: drag x / y / size / angle in room space for both units, symmetry applied live, extent floor drawn, cap enforced as you drag | ADAPT | this is the honest version of "intuitive laser pattern design" on a fixture with no frame buffer |
| 37 | **Tick sequencer**: step-string editor laid over the onset ribbons, in both grid mode and `{"onsets": …}` mode | ADAPT | the grammar's tick layer, edited where the notes are |
| 38 | Oscillator vocabulary: duration in **beats or seconds**, delay-as-phase %, damping, waveforms linear / accel / decel / ping-pong / discrete | ADAPT | BEYOND's excellent parameter set, expanded into deterministic steps |
| 39 | BEYOND's `Random` waveform | SKIP | no randomness anywhere |
| 40 | Vector/ILDA frame editor, text, logos, animation clipart | SKIP | CH4 ≥ 192 is contract-banned; this fixture draws from a wheel, not a buffer |
| 41 | Imported content libraries (2000-cue packs, ILDA files) | SKIP | nothing is authorable that the bench has not verified |
| 42 | Plain-language parameter names ("Loops", "Speed", "Bounce") over "Frequency", "Phase offset" | ADOPT | QuickShow's approachability came from vocabulary, and it is free |

### 7.4 v1 — preview and validation

| # | feature | call | one-line reason |
|---|---|---|---|
| 43 | Preview driven by the **real** offline render (the `wire_drive.py` path), cached, played against the audio | ADAPT | the only preview that cannot drift from the room |
| 44 | Writing a second, faster renderer | SKIP | it will disagree with the room, and then you will trust the wrong one |
| 45 | 2D beam view with the extent floor drawn and the shape's bottom edge against it | ADAPT | the safety question, permanently on screen |
| 46 | 2D plan view: 12 movers, 8 ceiling rows, the triangle | ADAPT | enough to see the bed fighting the beams |
| 47 | CH1–CH16 channel inspector at the playhead, changed bytes highlighted | ADOPT | a console's output view; the fastest debugging surface there is |
| 48 | 3D / volumetric / gobo imagery / shadows | SKIP for v1 | answers none of the four questions this app has to answer |
| 49 | **Live law gutter**: all 59–60 rows PASS/FAIL/WARN with the number, click-to-select the offending events | ADAPT | the app's reason to exist; nothing on the market has it |
| 50 | Persistent L17 contrast HUD (drop ev/bar ÷ non-drop ev/bar, target ≥ 2.5×) | ADAPT | the user's own 2026-08-22 direction, and the one law you can fail while passing all the others |
| 51 | SOURCE row + WIRE row per track (authored events vs byte changes) | ADAPT | they legitimately differ; conflating them makes people fix the wrong thing |
| 52 | Stale-sidecar indicator: `.anchors.npz` out of date ⇒ the show can never lock | ADAPT | trap 8, whose failure mode is "nothing fires at all" |
| 53 | Byte-stable JSON round-trip + a diff view before every write | ADAPT | the critic/revise/gate pipeline is a review pipeline; a reformatting save destroys it |
| 54 | Draft/armed toggle that renames `_<song>` ↔ `<song>` | ADAPT | `load_registry` skips `_*`; make the safety rail visible instead of tribal |
| 55 | Art-Net output from the app | SKIP | one sender per universe; use `POST /show/timecode/{song}/preview/{t}` for bench checks |
| 56 | `allow_unverified` exposed in the UI | SKIP | it is an ERROR on a gate run, and a button for it would be pressed |

### 7.5 Later (v2+)

| # | feature | call | one-line reason |
|---|---|---|---|
| 57 | Tap-to-place against playback, then quantise to nearest onset | ADAPT later | MagicQ's `SHIFT + RECORD TC` is the fastest way to rough a pass in; the onset quantise keeps it honest |
| 58 | APC / MIDI surface for tapping and lane focus | ADAPT later | `apc/` already exists; a controller beats a mouse for rhythm |
| 59 | Marker/cue **types** with colours and labels, CuePoints-style | ADOPT later | good for annotating "user wants a gobo here" notes that are not yet cues |
| 60 | Video reference track | ADOPT later | CuePoints ships it; useful once there is a room camera |
| 61 | Set list / multi-song library view | ADOPT later | six shipped shows already; the library is the natural next screen |
| 62 | Builder round-trip: emit `_build_<song>.py` beside the JSON | ADAPT later | the pipeline's normative form is a deterministic builder; the app should eventually write one |
| 63 | Section scaffolds ("fill this drop from the RL-BRIEF drop template") | ADAPT later | the frame-by-frame template exists in prose; one-click scaffolding is high leverage — but only once the law gutter can prove the result |
| 64 | Critic bundle export (file + expanded + lanes + bench + calibration) in one click | ADAPT later | stage 1.8 is a separate agent with a separate context; assembling its inputs by hand is pure friction |
| 65 | 3D preview | SKIP → maybe | revisit only when a real design question needs it; none does today |
| 66 | Patch editor / GDTF import | SKIP | the rig is fixed and `dmx/fixtures.py` is its truth |
| 67 | Cloud / collaborative editing | SKIP | git is the collaboration layer and the show file is text |

---

## 8. KEYBOARD SHORTCUTS

Merged from DAW consensus (Reaper / Live / Pro Tools) and CuePoints, which is the
closest existing tool to this one. Where they disagree, CuePoints wins — it is the
one designed for marking up a music track.

| key | action | provenance |
|---|---|---|
| `Space` | play / pause | universal |
| `Home` / `End` | go to start / end | universal |
| `,` | skip to start | CuePoints |
| `←` / `→` | nudge playhead by the skip amount | CuePoints |
| `Alt`+`←` / `→` | nudge the **selected cues** by the same amount | CuePoints (Option) |
| `Shift`+`←` / `→` | nudge selection by ±1 DMX frame (25 ms) | DAW nudge, retimed to 40 Hz |
| `↑` / `↓` | previous / next cue | CuePoints |
| `[` / `]` | previous / next **onset** in the focused lane | new — the onset-first rule |
| `Ctrl`+`[` / `]` | previous / next section boundary | DAW marker navigation |
| `S` | snap selection to playhead | CuePoints |
| `L` | label the selected cue | CuePoints |
| `R` | toggle repeat / loop the current section | CuePoints |
| `1`–`0` | drop the palette entry in that slot at the playhead | CuePoints cue types |
| `Q` | cycle the snap target (ONSET → 1/32 → 1/16 → … → OFF) | DAW grid selector |
| `M` / `Alt`+`M` | mute focused track / unmute all | DAW |
| `Y` / `Alt`+`Y` | solo focused track / clear solos | DAW (`S` is taken) |
| `Ctrl`+`D` | duplicate selection at +1 bar | DAW |
| `Ctrl`+`C` / `V` / `X` | copy / paste at playhead / cut | universal |
| `Ctrl`+`Z` / `Ctrl`+`Shift`+`Z` | undo / redo | universal |
| `Ctrl`+`S` / `Ctrl`+`Shift`+`S` | save / save as | universal |
| `Ctrl`+`A` | select all in focused lane | universal |
| `F` | zoom to fit whole song | DAW |
| `Z` | zoom to selection | DAW |
| `Ctrl`+wheel | zoom at pointer | DAW |
| `Shift`+wheel | scroll horizontally | DAW |
| `Alt`+`1` / `2` / `3` | focus STATEMENT / TICK / GESTURE layer | new — the three-layer axis |
| `W` | toggle the WIRE row against the SOURCE row | new — §6.2 |
| `G` | run `laws` on the working file and focus the gutter | new |
| `Ctrl`+`Enter` | re-render the preview for the current section | new |
| `Ctrl`+`Shift`+`P` | run `precompute` (clears the stale-sidecar warning) | new |
| `Tab` / `Shift`+`Tab` | next / previous field in the inspector | CuePoints |
| `Esc` | cancel drag / clear selection | universal |

**House style.** The existing dashboard (`dashboard/index.html`) is a CRT
phosphor-green terminal — `--phosphor: #2dff7f`, VT323 + JetBrains Mono, scan
lines, `cursor: crosshair`, and a deliberate `--cyan: #5ce0ff` reserved for "the
laser layer — never the movers' amber". Keep it, and keep that colour law: in the
timeline, lasers are cyan, movers are amber, ceiling and triangle are dim
phosphor, red means a failing law row. The colour vocabulary is already
consistent across the project; a second theme would be a third truth.

---

## 9. HOW THIS MAPS ONTO THE PIPELINE (the hard constraint)

The app must make `CHOREO_PROCESS.md` easy, not bypass it. Stage by stage:

| stage | who does it | what the app does |
|---|---|---|
| 1.1 fetch + verify audio | CLI + human | shows the published title, the published duration and the WAV's own length side by side |
| 1.2 `songbrain.build_db` | CLI | a red banner when `source_file` is not in `db.npz` — **a song absent from the index can never arm** |
| 1.3 the verified annex | human + analysis | read-only panel: grid with its ±, landmarks, anchors, the songbrain override table. The app never edits the annex. |
| 1.4 `transcribe_lanes.py` | CLI | the app *consumes* `["lanes"]` — ribbons, `steps` strings, `density_for_L4`, `landmark_checks` |
| **1.5 the builder** | **the app** | **the stage the app replaces.** It emits `docs/shows/<song>.timecode.json` |
| 1.6 expand / precompute / laws / validate / cuesheet | the app calls them | law gutter, expanded-event WIRE rows, stale-sidecar indicator, cue-sheet preview |
| 1.7 the wire harness | the app calls it | the preview cache *is* this render; its summary rows land in the gutter |
| 1.8 the adversarial critic | a separate agent | the app exports the critic bundle in one click (v2) |
| 1.9 revise | human | the diff view and the undo history are the revise log's raw material |
| 1.10 gate on the real server | CLI | out of scope; the app links to the commands |

**Non-negotiables, restated as acceptance criteria:**

1. Output is `docs/shows/<song>.timecode.json`, `authority: "exclusive"`, and it
   loads through `show.timecode.load_show` unmodified.
2. `python -m show.timecode validate | expand | precompute | laws` all run clean
   on anything the app saves as armed.
3. Open + save with no edits produces a **zero-byte diff**.
4. No engine change is required to ship the app. A new gesture is a
   `_gestures.json` edit; a new shape is a `dmx/laser_bench.json` edit; a new
   byte is a **bench session** — never a code change.
5. The app never sends Art-Net, and never writes `config.py` outside the wizards'
   AST value-only path.
6. `allow_unverified` is not exposed. It exists, it is an ERROR on a gate run,
   and a button for it would be pressed.

---

## 10. REFERENCES

**Timeline / show software**
- Pangolin BEYOND Timeline — <http://wiki.pangolin.com/doku.php?id=beyond:timeline_overview>
- Pangolin BEYOND effects engine (beats vs time, phase, damping, waveforms) — <https://wiki.pangolin.com/beyond:effects>
- Pangolin QuickShow Advanced Shape / abstract editor — <https://wiki.pangolin.com/doku.php?id=quickshow%3Aadvanced_shape_abstract_editor>
- Pangolin QuickShow overview — <https://pangolin.com/pages/quickshow>
- BEYOND & QuickShow 5.5 release — <https://pangolin.com/blogs/news/beyond-and-quickshow-5-5-release>
- Resolume 4 Avenue & Arena manual (layers, columns, decks, timecode) — <https://resolume.com/download/Resolume-4-Manual-English.pdf>
- Resolume vs MadMapper (timeline + keyframe animation) — <https://vjacademy.info/learn/resolume-vs-madmapper>
- ChamSys MagicQ timecode support — <https://secure.chamsys.co.uk/docs/magicq/manual/timecode.html>
- ChamSys MagicQ cue stacks — <https://secure.chamsys.co.uk/docs/magicq/manual/cue_stacks.html>
- ETC Eos: patch, colour palettes, beam palettes — <https://blog.etcconnect.com/2018/09/a-designers-eos-toolkit-part-2-patch-color-palettes-beam-palettes>
- ETC Eos: effects, submasters, presets, groups, macros — <https://blog.etcconnect.com/2018/10/a-designers-eos-toolkit-part-3-effects-submasters-presets-groups-macros>
- ETC Eos template show files — palettes as referenced data — <https://blog.etcconnect.com/eos-template-show-files-palettes>
- grandMA3 Phasers — <https://help.malighting.com/grandMA3/2.0/HTML/phaser.html>
- QLC+ Show Manager (tracks, mute/solo, waveform preview, align to cursor) — <https://docs.qlcplus.org/v4/show-manager>
- QLC+ Show Editor — <https://www.qlcplus.org/old/docs/html_en_EN/showeditor.html>
- Lightkey release notes / Live view panes — <https://lightkeyapp.com/en/releasenotes>
- L8 (visualiser + built-in sequencer) — <https://l8.ltd/m/>
- CuePoints — <https://cuepoints.com/> · docs <https://docs.cuepoints.com/> · shortcuts <https://docs.cuepoints.com/keyboard-shortcuts>
- CuePoints for timecode programming — <https://www.limelightwired.com/post/cuepoints-timecode-programming>

**Timecode workflow and its discontents**
- Programming timecoded lighting shows (manual / live-record / marker-import) — <https://www.limelightwired.com/post/programming-timecoded-lighting-shows>
- grandMA3 timecode guide (hour-per-song offsets, mirror DAW markers, live pass then nudge) — <https://www.starshinelights.com/blogs/news/grandma3-timecode-guide>
- To Timecode, or Not To Timecode? (PLSN) — <https://plsn.com/articles/focus-on-fundamentals/to-timecode-or-not-to-timecode/>
- Timecode 101 (Duck Lights) — <https://www.ducklights.com/blog/timecode-101-how-to-use-timecode-for-live-shows-a-free-timecode-download>
- Theatrecrafts: controlling lighting, sound and pyrotechnics with timecode — <https://theatrecrafts.com/pages/home/topics/concerts/controlling-lighting-and-sound-with-timecode>
- Time code playback via Ableton Live — <https://anthonymillerdesign.net/blog/time-code-playback-via-ableton-live>

**Waveforms, stems, beat grids**
- Serato main waveform display (RGB = low / mid / high) — <https://support.serato.com/hc/en-us/articles/224969307-Main-Waveform-Display>
- Serato track overview display — <https://support.serato.com/hc/en-us/articles/224969227-Track-Overview-Display>
- Serato waveform colour crossover frequencies (~200 Hz, ~1.5 kHz) — <https://serato.com/forum/discussion/202498>
- Serato Stems overview — <https://support.serato.com/hc/en-us/articles/5700968326927-Stems-Overview>
- VirtualDJ forum: why per-stem waveforms are hard at four decks — <https://virtualdj.com/forums/265719/Wishes_and_new_features/Stems_waveform.html>
- DJ stems compared 2026 (djay's per-stem colour-coded waveforms) — <https://thedjmixtape.com/virtualdj-stems-vs-serato-stems-vs-rekordbox-stems/>
- rekordbox beatgrid tutorial (red downbeat, white beats) — <https://www.deejayplaza.com/en/articles/rekordbox-beatgrid-tutorial>
- rekordbox beat grid tips — <https://www.londonsoundacademy.com/blog/rekordbox-beat-grid-tips>

**DAW editing conventions**
- Ripple editing explained (Craig Anderton) — <https://craiganderton.org/ripple-editing-explained/>
- Ripple edit in Studio One (Sound on Sound) — <https://www.soundonsound.com/techniques/ripple-edit-studio-one-4>
- Reaper basic editing — <https://www.reaperaccessibility.com/wiki/Special:MyLanguage/Basic_editing>
- How to quantize without killing the groove — <https://violetrecording.com/how-to-quantize-in-a-daw/>
- Ableton Session View — <https://www.ableton.com/en/manual/session-view/>
- Ableton Session & Arrangement views (Sound on Sound) — <https://www.soundonsound.com/techniques/ableton-live-session-arrangement-views>

**Previsualisation**
- Best lighting design visualizers 2025 (real-time DMX as baseline) — <https://www.lqelighting.com/blog/best-lighting-design-visualizers-2025.html>
- How we use Capture & Depence for previsualisation on touring shows — <https://www.visualspectrum.studio/blog-posts/how-we-use-capture-depence-for-previsualisation-in-touring-shows>
- Vectorworks Vision — <https://www.vectorworks.net/en-US/vision>
- Capture Solo — <https://www.adj.com/products/capture-solo>
- ILDA: haze and fog for laser shows — <https://www.ilda.com/hazefoglasers.htm>
- ILDA awards judging criteria (variety, visuals following music) — <https://www.ilda.com/awards_judging.htm>
- Laser Show Studio (browser-based; parameters preserved on save) — <https://lasershowstudio.com/>
- Modulaser — <https://modulaser.app/>

**In-repo normative sources (these win over everything above)**
- `TIMECODE.md` — the contract
- `docs/shows/AUTHORING.md` — the grammar the app emits
- `docs/shows/CHOREO_PROCESS.md` — the pipeline and the thirteen traps
- `docs/research/RL-BRIEF.md`, `RL-lasershow.md`, `RL-fixture-envelope.md`, `RL-diagnosis.md`
- `show/timecode.py` — the schema, the expander, the 59–60 law rows
- `dmx/laser_bench.json`, `dmx/laser.py`, `dmx/laser_authored.py`, `dmx/fixtures.py`, `dmx/mover_programs.py`
- `logs/gate/wire_harness/wire_drive.py` — **the preview engine**
- `tools/transcribe_lanes.py` and `docs/shows/<song>_timeline.json` — the onset ribbons' data
- `docs/shows/_build_inzo_overthinker.py` — what the app is the visual equivalent of

---

*Written 2026-08-22. Every in-repo number quoted here was read from the file
named beside it; where one disagrees with `config.py`, `dmx/laser_bench.json` or
`logs/timecode_gate<N>.json`, those win — they are measurements and this is a
note about them.*
