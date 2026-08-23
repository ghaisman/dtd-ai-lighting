# LIGHTDESK — the show authoring desk (build contract v1, 2026-08-22)

**Status: build contract.** Normative for the app. Annexes, all four
normative for their own subject and reconciled here in §0:
`docs/design/RD-industry-ux.md` (the interaction vocabulary),
`RD-integration.md` (the engine interface, resolved to exact names),
`RD-laser-designer.md` (the laser half), `RD-architecture.md` (the stack and
the preview renderer).

**Precedence, highest first.** Where this file disagrees with one of these,
THEY win and this file is a bug: `show/timecode.py` · `TIMECODE.md` ·
`docs/shows/AUTHORING.md` · `docs/shows/CHOREO_PROCESS.md` ·
`docs/research/RL-BRIEF.md` · `docs/research/RL-fixture-envelope.md` ·
`dmx/laser_bench.json` + `config.LASER_PATTERN_TAGS` /
`config.LASER_BENCH_VERIFIED`. The four RD documents sit BELOW this file:
they are research, this is the contract.

**Every number in §3.1, §3.4, §4.5 and §9 was measured on this tree** at
commit `d9cfdb1` with `.venv\Scripts\python.exe`. Where a number here
disagrees with a fresh measurement, the measurement wins.

---

## 0. RECONCILIATION — the four documents, where they disagreed, and the ruling

Six real conflicts. Each ruling is binding on the builders.

### 0.1 The document model — RULED FOR THE SHOW FILE

`RD-architecture.md §3` and `RD-laser-designer.md §3.2/§5.1` both make the
app's document a **parametric project** (`<song>.design.json`) that
`compile()`s into the show JSON, on the argument that
`CHOREO_PROCESS.md §1.5` requires a re-runnable builder.
`RD-industry-ux.md §6.5` requires a byte-stable round trip of the show JSON
itself. The user's own constraint requires the show file to remain "the
AUTHORITY, hand-editable and builder-generated".

**RULING: the show file IS the editor's document. There is no compiler.**

Three reasons, in descending force:

1. **It is measured, not argued.** `json.load()` of every shipped show,
   re-serialised with `json.dump(obj, fh, indent=1, ensure_ascii=False)` and
   CRLF line endings, is **byte-identical to the file on disk** — verified on
   all six (§3.1). Python dicts preserve key order and `repr(float)` is
   shortest-round-trip, so the fidelity the compile model was invented to
   buy is already free. A compiler would have to *reproduce* 725 cues from
   generators; a parser only has to *not touch* them.
2. **A compiled show file is a derived artifact**, and a derived artifact
   cannot be "hand-editable". The first time a user fixes one `t_s` in the
   JSON by hand — which the six shipped shows' whole review culture depends
   on — the next compile silently reverts it.
3. **`RD-laser-designer.md §5.1` concedes the point in its own schema**: the
   `raw_cues` array exists precisely because most of a real show cannot be
   expressed as clips. A project file that is mostly a copy of the show file
   is the show file with a second source of truth bolted on.

**What is kept from the compile model**, because it is genuinely valuable:
*generator provenance* survives as **RECIPES** (§3.6) — optional, advisory
sidecar records that can *regenerate* a named span of cues on explicit
request with a diff. Never authoritative. A show with no sidecar opens fully
editable. `_build_<song>.py` emission survives as an **export** (M3, §8.3),
not as the model.

**What is kept from `RD-laser-designer.md §5` unchanged**: every interaction
— the statement band, the lane stack, the step grid ↔ step string duality,
onset mode, curves with drawn corridors, the cycle strip, the inline
refusals, the law rail. A CLIP becomes a **selection group** (§3.2), not a
storage unit; it edits the underlying `lasers.pattern` / `lasers.state` /
`lasers.gesture` cues in place.

### 0.2 Art-Net from the app — RULED OUT, PERMANENTLY

`RD-architecture.md §7.1` designs a guarded direct-output path (interlock,
type-to-confirm, Python-side loop, dead-man blanking).
`RD-industry-ux.md §7.4 #55` and `RD-laser-designer.md §3.1` say never.

**RULING: LIGHTDESK never opens an Art-Net socket. Not behind a flag, not
behind a confirmation, not in v3.** Its renderer's link is `FakeLink` by
construction, not by setting. Every rig audition proxies to the running
`soundserver.py`, the one owner of universe 0. `RD-architecture.md` itself
names that endpoint as the default and the direct path as a last resort;
the last resort is deleted. Two senders on an unacknowledged UDP universe is
a beam-safety failure with no arbitration layer to lose gracefully, and the
whole value of the app is available without it.

Consequence: `RD-laser-designer.md §4.5`'s **SHOW ON RIG** cannot be built in
LIGHTDESK. It needs a new soundserver endpoint that accepts a raw statement
(`POST /laser/preview/state`). That is an engine-side change with its own
gate and is **out of scope** (§10.2); the seam is named in §6.7.

### 0.3 The preview renderer — RULED: three fidelities, staged

`RD-industry-ux.md §5.3` and `RD-architecture.md §4` both say the preview
must be the real offline render and nothing else.
`RD-integration.md §4.1` adds a zero-cost statement picture from
`LaserSchedule.state_at()`. `RD-architecture.md §10` puts the render service
first in build order.

**RULING: build fidelity 1 in M1 and fidelity 2 in M2, and never build a
fidelity of our own.** Fidelity 1 (the schedule picture + `preview_state()`
+ `preview_extent()`) is exact for the laser pair at an instant, costs two
bisects, and is what makes the beam-space canvas feel live while scrubbing —
it is not an approximation of the render, it is a different question asked of
the same engine. Fidelity 2 (the full `wire_drive.render()` pass) answers
"what did the room actually get" and carries the movers, the ceiling, the
triangle and the WIRE rows. Deferring it one milestone does not compromise
honesty as long as the UI never draws a mover or a ceiling pixel it has not
rendered — which §4.2.9 makes a rule.

`RD-architecture.md §4.3`'s **checkpoint-and-resume** is M2 and carries the
per-session byte-identity self-test verbatim (§8.2, §9.4).

### 0.4 The shape preview recipes — RULED: `dmx/laser_preview.json`

`RD-architecture.md §5.4` puts them in `designer/shapes.json`;
`RD-laser-designer.md` Appendix B puts them in `dmx/laser_preview.json`.

**RULING: `dmx/laser_preview.json`**, beside the bench table. The doctrine
that decides it is already written down: *unlocking a byte after a bench
session is a DATA edit, never a code change*. A shape correction after a
bench night must not be an app change, and `laser_bench_wizard.py` already
owns that directory.

### 0.5 The 85 shape glyphs — RULED FOR `RD-laser-designer.md`

`RD-architecture.md §5.4` proposes ~15 procedural families with a
"drawn from the bench desc, not measured" badge.
`RD-laser-designer.md §4.2` specifies nine generators, all 85 mappings, two
frame styles for two doubt levels, and an `APPROX` corner badge.

**RULING: `RD-laser-designer.md §4.2` verbatim** — it is the same idea
worked out to the byte, and it carries the one distinction
`RD-architecture.md` misses: **the safety class (`extent_class`, 4 values)
and the chop family (`extent_family()`, 3 values, folding `tall → fanlike`)
are different taxonomies** (`RD-laser-designer.md §1.1.1`). Conflating them
would grey 62 of 85 shapes and delete the expressive half of the wheel.

### 0.6 The naming — RULED: `lightdesk`

`RD-architecture.md` says `python -m designer` on 8766;
`RD-laser-designer.md` says "the designer backend". The package is
**`lightdesk/`**, the entry point is **`python -m lightdesk`**, the port is
**`cfg.LIGHTDESK_PORT = 8766`**, and the word "designer" does not appear as
an identifier anywhere.

---

## 1. WHAT IT IS

### 1.1 In one paragraph

**LIGHTDESK is a local, single-song authoring desk for timecoded laser
shows: it opens a WAV and a `docs/shows/<song>.timecode.json`, draws the
music as a multicolour waveform with the transcribed onset lanes under it,
draws the show as tracks and lanes over the same ruler, lets a designer
place, drag, quantise and audition every authored cue against the sound,
shows the room the engine would actually produce, and writes the show file
back byte-stably so the shipped engine runs it unmodified.** It is the
visual equivalent of `docs/shows/_build_inzo_overthinker.py` — a 2536-line
Python builder — and it is *not* a lighting console, *not* a renderer, and
*not* a second source of truth about anything. Every cap, refusal, byte and
law row it displays is a call into `show/timecode.py`, `dmx/*` or
`logs/gate/wire_harness/wire_drive.py`. Its entire reason to exist is that
this engine can answer 60 questions about a show in 78 ms, and no product on
the market can answer any of them before the room does.

### 1.2 The five things it must do well

1. **Author to the SOUND, not to the grid.** Snap defaults to the
   transcribed onset. The annex publishes, per onset, its raw time,
   confidence, loudness and whether it is off every authorable subdivision;
   Overthinker alone carries 41 kick / 15 snare / 59 wub onsets that are.
   The app draws all of it and the answered/unanswered overlay against L5's
   ±1/32, so the 10 % you are missing is visible while you author.
2. **Refuse at the drag, with the number.** The 150 ms chop floor, the
   3-frame gate floor, the extent cap that shrinks a `tall` shape as it is
   lowered, the void before every impact, the per-unit x/angle symmetry
   trap, the strobe budget. Every one is a UI state at the point of the
   gesture naming its own measurement, not a red row after validate.
3. **Show what the room gets, never what we think it gets.** The preview is
   the real Director and the real `DMXShow._frame()` read off the universe
   buffers. Two prior gates certified shows that were wrong because a
   plausible copy had drifted from the wire; the app must be structurally
   incapable of repeating that.
4. **Keep the file reviewable.** Byte-stable round trip, a diff before every
   write, `_`-prefixed drafts that can never arm, and a publish button that
   runs `expand` → `precompute` → `laws` and refuses on any failure.
5. **Make the pipeline fast, not optional.** `CHOREO_PROCESS.md`'s ten
   stages are modelled as gated stages, not as a blank canvas. No annex, no
   timeline. No fingerprint index, no publish. No listened click WAV, no
   drop tools.

---

## 2. ARCHITECTURE

### 2.1 The stack decision

> **A local web app: a Python/FastAPI backend that imports the shipped
> engine in-process, plus a hand-written HTML + Canvas2D front end with no
> build step, launched with `.venv\Scripts\python.exe -m lightdesk` on
> `LIGHTDESK_PORT` 8766, in its own process, alongside — never inside —
> `soundserver.py`.**

Audio playback and the master clock are the browser's Web Audio API. The
waveform, the timeline, the beam-space canvas and the room view are canvas.
Everything that must be *true* is a direct Python call.

Two requirements decide it, and they are `RD-architecture.md §1.2`'s:

* **the app must call `show.timecode`, `show.director.Director`,
  `dmx.show.DMXShow`, `dmx.laser`, `dmx.laser_authored` and `eval_show`
  directly** — so the host process is Python, which rules out Tauri/Electron
  (a sidecar plus an IPC layer, i.e. this backend anyway, plus a shell);
* **the app must hold a sample-accurate clock a 40 Hz light preview can be
  slaved to** — `AudioContext.currentTime` advances off the audio device's
  own sample counter and `songT` is recomputed from it every rAF, never
  integrated, so drift is structurally impossible. The craft this app
  displays is a 4-frame white hit (100 ms) and a 150 ms chop floor; a media
  backend quantised to a 30–50 ms tick eats a third of a chop before the
  designer sees it. This is the specific reason PySide loses.

**No build step, ever.** `dashboard/index.html` is 4842 lines of
hand-written HTML/CSS/JS with no toolchain, and that is the repo's standing
doctrine: the whole app must be greppable text an agent can read and a probe
script can assert on. No npm, no bundler, no framework. ES modules served
straight off disk.

**House style is lifted, not re-invented.** Copy the `:root` block from
`dashboard/index.html` verbatim — `--bg #000`, `--phosphor #2dff7f`,
`--phosphor-dim #0d4f29`, `--phosphor-bright #b8ffd0`, `--amber #ffb84d`,
`--red #ff3344`, `--cyan #5ce0ff`, VT323 + JetBrains Mono, scan lines,
`cursor: crosshair`. **The colour law is normative**: lasers are cyan,
movers are amber, ceiling and triangle are dim phosphor, a failing law row
is red. A second theme would be a third truth.

### 2.2 Process model, and coexisting with soundserver

```
.venv\Scripts\python.exe -m lightdesk        # http://127.0.0.1:8766
.venv\Scripts\python.exe soundserver.py      # unchanged, 8765
```

| resource | soundserver | lightdesk | conflict |
|---|---|---|---|
| HTTP port | `DASHBOARD_PORT` 8765 | **`LIGHTDESK_PORT` 8766** (new config key) | no |
| audio input device | captures | never opens one | no |
| audio output | none | the browser's, via Web Audio | no |
| `docs/shows/*.timecode.json` | reads at boot and on relock | writes | **by design**, §2.2.1 |
| `logs/eval_cache/*.npz` | not used | reads / writes | no |
| `logs/cache/stems/*` | not used | reads (memmap) | no |
| **Art-Net UDP → `ARTNET_IP:6454`** | **owns it** | **never opens a socket** (§0.2) | **no, by construction** |

**Both run at once and normally should**: design on 8766, watch the room on
8765.

`soundserver.py` **is not modified by this build.** Not one line. The only
interaction is the show file and the two REST calls in §2.4.4.

#### 2.2.1 The draft rule, which is the whole publish safety story

`load_registry()` skips `docs/shows/_*.timecode.json`. Therefore:

> **R1.** LIGHTDESK saves to `docs/shows/_<song>.timecode.json` while
> drafting. **PUBLISH is a rename**, and the button runs `expand`,
> `precompute` and `laws` in that order and **refuses to rename if any of
> them fails or if `laws` is not READY**.

That turns the app's most dangerous failure mode — shipping a show whose
`.anchors.npz` is stale, which means the show never reaches `LOCKED_HARD`
and **not one cue fires, invisibly** — into a button that cannot be pressed
wrong.

> **R2.** Saving an already-published (unprefixed) show re-runs `expand` and
> `precompute` on save, always, without asking.

### 2.3 Module layout

Every path is repo-relative and normative. A builder that puts a file
somewhere else has changed the contract.

```
lightdesk/
  __init__.py
  __main__.py            python -m lightdesk → uvicorn on cfg.LIGHTDESK_PORT
  app.py                 FastAPI app factory; mounts api/ and web/
  paths.py               repo root, docs/shows, music/, logs/ — resolved in ONE place
  errors.py              TimecodeError → HTTP 422 carrying the engine's own message

  engine/                ── THE ONLY PACKAGE THAT IMPORTS THE ENGINE ──
    __init__.py
    session.py           process-wide setup: cfg.TIMECODE_EXPAND_WRITE = False,
                         quiet logs, the render-state reset contract
    catalog.py           shapes / colours / capabilities / gestures / mover
                         programs / scenes / poses / LED programs / looks /
                         palettes / carriers / moments — enumerated at runtime
    profile.py           THE FIXTURE PROFILE: every constant the UI draws
                         (§2.4.5). Nothing numeric may be typed in JS.
    showio.py            load_raw / save_raw (byte-stable, §3.1) / sha /
                         draft ↔ publish / the unified diff
    validate.py          load_show, check_laws, validate_file, write_expanded,
                         build_expectations, cue_sheet_md — in-process
    laserpreview.py      preview_state, preview_extent, worst_dev_size_cap,
                         expand_gesture, laser_schedule, the byte probe
    harness.py           THE ONE IMPORT SITE for logs/gate/wire_harness/
                         wire_drive.py (§2.4.3)
    render.py            full render → FramePack; checkpoints; the self-test
    annex.py             <song>_timeline.json: grid, landmarks, fingerprint
                         landmarks, lanes, detail columns, coverage
    audio.py             WAV decode, min/max peak pyramid, stem pyramids

  model/
    __init__.py
    project.py           the in-memory Project (§3.2)
    sidecar.py           <song>.lightdesk.json read / write / drift report
    edits.py             the typed edit operations — the ONLY mutators (§3.3)
    recipes.py           optional generator records (M3, §3.6)

  api/
    __init__.py
    routes_catalog.py    GET /catalog/* , GET /profile/fixture
    routes_project.py    open / save / publish / diff / sidecar / undo
    routes_laws.py       POST /laws, /validate, /expand, /precompute, /cuesheet
    routes_preview.py    POST /preview/state, /preview/extent, /gesture/expand
    routes_audio.py      GET /audio/peaks, /audio/stems, /annex/{song}
    routes_render.py     POST /render, GET /frames  (M2)
    routes_rig.py        the ONLY outbound HTTP: proxy to soundserver (§2.4.4)

  web/                   the front end — no build step, ES modules off disk
    index.html
    css/lightdesk.css    :root lifted verbatim from dashboard/index.html
    js/api.js            fetch wrappers — the ONLY place that talks to the server
    js/main.js           app shell, panel layout, state store
    js/transport.js      the Web Audio clock, per-surface lead, loop, frame step
    js/timeline.js       ruler, grid, sections, waveform, onset ribbons
    js/tracks.js         track headers, cue lanes, SOURCE / WIRE rows
    js/lanes.js          the lane stack: step grid ↔ step string, onset mode
    js/curves.js         curve view + the drawn corridors
    js/inspector.js      typed per (track, action)
    js/lawrail.js        the 60 rows; click a row to select its events
    js/beamspace.js      the laser canvas (§6.3)
    js/room.js           plan + elevation (M2)
    js/palette.js        shape browser, gesture palette, presets, favourites
    js/keys.js           the keyboard map (§4.4)

scripts/check_lightdesk.py     the structural front-end check (§9.2)
tests/test_lightdesk_io.py     round trip, sidecar, draft/publish (§9.1)
tests/test_lightdesk_catalog.py catalogs vs the live engine (§9.3)
tests/test_lightdesk_edits.py  every edit op emits legal grammar (§9.1)
tests/test_lightdesk_render.py render parity, lead, determinism (§9.4)
dmx/laser_preview.json         the 85 preview recipes — DATA (§0.4, §6.2)
docs/shows/_presets.lightdesk.json   user presets — DATA (§5.4)
docs/design/LIGHTDESK.md       this file
```

New config keys, appended to `config.py` by hand in one edit:
`LIGHTDESK_PORT = 8766`, `LIGHTDESK_HOST = "127.0.0.1"`.
**No other `config.py` change is permitted by this build.**

### 2.4 The boundary rules

#### 2.4.1 The app may import, and must import, exactly these

```python
import config as cfg
import show.timecode as tc
import show.director, show.palettes, show.profiles
import dmx.laser, dmx.laser_authored, dmx.fixtures, dmx.show
import dmx.mover_programs, dmx.scenes
import effects.led_show, effects.programs, effects.triangle
import eval_show
import songbrain.build_db                       # --check only
wire_drive  (from logs/gate/wire_harness/, §2.4.3)
```

#### 2.4.2 The app may never

> **R3.** Never re-implement, in Python or in JavaScript, any cap, byte
> formula, extent computation, law threshold, refusal reason, timing floor
> or vocabulary list that the engine already computes. Every number arrives
> from a Python call. `scripts/check_lightdesk.py` greps the front end for
> the numeric literals in §2.4.5 and fails on a hit (§9.2).

> **R4.** Never modify `show/`, `dmx/`, `effects/`, `tools/`,
> `soundserver.py`, `eval_show.py` or `config.py` beyond the two keys in
> §2.3. If a feature needs an engine change, it is out of scope and belongs
> in a separate change with its own gate.

> **R5.** Never write `allow_unverified: true`. The flag is not exposed, not
> settable, and `save_raw` **refuses** a show object carrying it true.

> **R6.** Never offer a raw-channel mode, a laser dimmer, a "compensate for
> the schedule lead" control, a tempo-detect button, a randomise / humanise
> control, a free-form Bézier automation mode, or the six moment names that
> render nothing anywhere (`beam_whip` `triple_pop` `scissor_arm`
> `sheet_drop` `laser_dark` `pillars`).

> **R7.** Never open an Art-Net socket (§0.2). The renderer's link argument
> is `FakeLink`.

> **R8.** Never let the app's own verdict be "READY". `laws` is the file,
> `wire_gate.py` is the render, the real booted server is the room, and a
> show is not done until all three agree. The app prints the two commands it
> does not run.

#### 2.4.3 The wire harness is the one fragile import — name it and fix it

`logs/gate/wire_harness/wire_drive.py` is the preview renderer every RD
document names, and **`logs/` is gitignored — the file is untracked**
(`git ls-files logs/ | wc -l` = 0). A fresh clone has no preview.

**RULING, two parts, both required in M1:**

1. `git add -f logs/gate/wire_harness/wire_drive.py wire_gate.py
   integration_probe.py` — three files the gate already depends on stop
   being one machine's private state. This is a *tracking* change, not a
   code change, and it forks nothing.
2. `lightdesk/engine/harness.py` is the **single** import site. It inserts
   `logs/gate/wire_harness` on `sys.path` once and re-exports `render`,
   `load_cached`, `reset_room_state`, `FakeLink`, `quiet_logs`,
   `dead_event_probe`. **If the import fails, the app starts anyway**,
   fidelity 2 is disabled, and the status bar names the missing file and the
   command that restores it. Degrading loudly beats not starting.

`reset_room_state()` is **mandatory before every render** —
`dmx/laser.py` keeps three deliberately module-level pieces of room state
(`DUTY`, `_FLY`, `_MOVER_WATCH`) and without the reset, render 2 of a show
is a different room from render 1 (measured: Overthinker's `fan_wipe`
flyover launches on run 1 and is refused on run 2).

#### 2.4.4 The only outbound HTTP

`lightdesk/api/routes_rig.py` may call exactly two soundserver endpoints,
both `127.0.0.1:8765`:

* `GET /status` — the interlock probe and the "is the rig there" chip;
* `POST /show/timecode/{song}/preview/{t}` — park the rig at an instant,
  through the real Director, under the real authority model, from the one
  process that owns the socket.

Both are **best-effort**: a connection refusal is a chip that says
"soundserver not running", never an error dialog and never a retry loop.

#### 2.4.5 The fixture profile — the anti-hardcoding rule

`lightdesk/engine/profile.py` serves `GET /profile/fixture`, a single JSON
object carrying **every** constant the UI draws, derived at runtime from
`config.py`, `dmx/laser_bench.json` and `dmx/fixtures.py`:

`dmx_fps` 40 · `director_fps` 100 · `frame_s` 0.025 · `min_event_frames` 2
(50 ms) · `gate_min_frames` 3 (75 ms) · `chop_min_ms` 150 ·
`laser_y_min` 8 / `laser_y_max` 32 / `laser_y_invert` false (**24-byte
band, 25 authorable values**) · `extent_rule`
`[(0.15,0.050),(0.65,1.833),(1.01,1.986)]` · `extent_min_size` 0.08 ·
`strobe_max_hz` 8.0 · `edge_max_hz` 10.0 · `ch1_edges_per_s` 16 ·
`gate_bursts_per_bar` 2 · `gate_burst_max_s` 0.5 · `x_travel_max_span_per_beat`
0.6 · `y_step_ladder` · `angle_sweep_ladder` · `spin_ladder` ·
`laser_max_speed_val` 220 · `bed_eps` 0.005 · `strobe_exempt_max_s` 0.60 ·
`impact_window_s` 0.030 / `impact_order_s` 0.025 · the four surface leads
(movers 0.052, lasers **0.075 on the wire** / 0.052 on dispatch, ceiling
0.030, triangle 0.040) · `mover` pan/tilt bands and the forbidden tilt band
from `dmx.fixtures.tilt_band()` · `leds_per_strip` 200 / `num_strips` 8 /
`triangle_leds` 1014 · the laser addresses 450 / 470 and `laser_r.mirror`.

> **R9.** No numeric constant from that list may appear as a literal in
> `lightdesk/web/js/**`. `scripts/check_lightdesk.py` enforces it.

---

## 3. THE DATA MODEL

### 3.1 The show file is the document, and the round trip is measured

```
open:   bytes → json.loads()                       → dict (key order preserved)
edit:   typed operations mutate the dict in place  (§3.3)
save:   dict → json.dump(fh, indent=1, ensure_ascii=False), text mode → CRLF
```

That is the whole model. Measured on this tree, load-and-save with no edit:

| show | bytes | round trip |
|---|---|---|
| `inzo_overthinker.timecode.json` | 269 690 | **byte-identical** |
| `inzo_angst.timecode.json` | 291 841 | **byte-identical** |
| `levity_pop_off.timecode.json` | 410 597 | **byte-identical** |
| `crankdat_type_shit.timecode.json` | 213 004 | **byte-identical** |
| `excision_bunker_buster.timecode.json` | 351 969 | **byte-identical** |
| `levity_postman.timecode.json` | 325 609 | **byte-identical** |

`indent=1, ensure_ascii=False` is not a preference — it is what
`_build_<song>.py` line 2533 writes, and matching it is the contract.
Text-mode writing on Windows produces the CRLF the files carry. `_README`
blocks, `_note` keys and every other underscore-prefixed comment key are
ordinary dict entries and survive untouched.

> **R10.** `showio.save_raw()` writes with exactly
> `json.dump(obj, fh, indent=1, ensure_ascii=False)` in text mode, and
> **asserts** on every save that re-reading the file and re-serialising is
> byte-identical to what it just wrote. A failure aborts the save and
> reports; it never leaves a half-written show.

> **R11.** LIGHTDESK never runs `sed`, never rewrites line endings and never
> normalises whitespace. `config.py` is CRLF, the docs are LF, and a one-line
> edit that produced a whole-file diff has already cost this repo a commit.

### 3.2 The in-memory Project, and what the show file cannot express

```python
class Project:
    path        : Path          # docs/shows/_<song>.timecode.json (or published)
    raw         : dict          # THE DOCUMENT — the parsed show file, order intact
    sha         : str           # sha256 of the bytes last read or written
    show        : TimecodeShow  # tc.load_show() of the last saved bytes (read-only)
    laws        : LawReport     # check_laws(show)
    warns       : list[str]     # validate_file()'s non-law warnings
    annex       : dict          # <song>_timeline.json, read-only
    sidecar     : Sidecar       # §3.2.1
    undo        : UndoStack     # in memory only, §3.5
    dirty       : bool
```

`show` and `laws` are **derived, never edited**. They are recomputed from
`raw` on a 250 ms debounce by writing `raw` to a temp path and calling
`tc.load_show()` — `load_show` takes a path, not a dict, and
`RD-integration.md §7.1` is explicit that adding `load_obj()` is a separate
change with its own tests. **The temp path is never the real show file**, so
an intermediate keystroke can never become the armed artifact.

#### 3.2.1 The sidecar — `docs/shows/<song>.lightdesk.json`

Everything the editor needs and the show file has no field for. It is
**advisory in full**: deleting it loses arrangement, never authorship, and a
show opened with no sidecar is completely editable.

```json
{"schema": "lightdesk/1",
 "show_file": "inzo_overthinker.timecode.json",
 "show_sha": "9f2c…",
 "generated": "2026-08-22T18:04:11",
 "view": {
   "track_order": ["lasers","movers","ceiling","triangle","room","look","accent","moment"],
   "track_color": {"lasers":"--cyan","movers":"--amber","ceiling":"--phosphor-dim"},
   "folds": {"movers": true, "ceiling": true},
   "lane_visible": {"lasers": ["size","gate","pattern","x","y","yflip"]},
   "lane_height": {"lasers": 22, "movers": 16},
   "zoom": {"t0": 180.0, "t1": 232.0},
   "snap": "onset:kick",
   "snap_strength": "near",
   "layer_focus": "TICK",
   "stems_shown": ["drums","bass"],
   "wire_rows": false,
   "preview_offset_ms": 0
 },
 "uids": {"u0007": {"i": 340, "k": "3a91c0f2b7d4"}},
 "groups": [
   {"id": "g3", "name": "DROP 2B ride", "color": "#ff3344",
    "from": {"bar": 76}, "to": {"bar": 85},
    "uids": ["u0007","u0008","u0009"],
    "note": "THE CIRCLES carry this drop; the fan is the accent"}
 ],
 "notes": {"u0007": "the dragged slam answers the kick at 202.728"},
 "favourites": {"shapes": ["fan","saw_wheel","star"],
                "gestures": ["white_hit","fan_bounce"],
                "presets": ["p_drop_ride_fan"]},
 "recent": {"shapes": ["dashed_circle","ellipse"]},
 "recipes": []
}
```

Rules:

> **R12.** The sidecar is written **only on save**, never on a keystroke, and
> only when it differs. It is git-tracked and hand-editable.

> **R13.** `preview_offset_ms`, mute, solo, fold, zoom and selection are
> **view state and never file state**. A muted track that silently ships is a
> bug class this repo has already paid for. Mute/solo are not even in the
> sidecar — they die with the session.

### 3.3 Cue identity — how the sidecar names a cue that has no id

A show cue has no id in the file; `Cue.i` is the authored index and shifts
when a cue is inserted above it. So:

* the editor assigns a **uid** (`u%04d`, monotonic per project) to any cue
  the sidecar needs to name — one that is grouped, coloured or annotated;
* the sidecar stores `uid → {i, k}` where `i` is the authored index at the
  last save and `k` is a **content key**,
  `sha1(json.dumps({at, track, action, label}, sort_keys=True))[:12]`;
* on open: if `show_sha` matches the file's bytes, resolve by `i` (exact).
  Otherwise resolve by `k`. Anything that resolves to neither, or to more
  than one cue, is **dropped and reported** in a dismissible
  "sidecar drift: N entries dropped" banner. Never guessed.

> **R14.** All mutation goes through `model/edits.py`. Every operation is a
> named, invertible, JSON-serialisable record —
> `{"op":"cue.move","uid":"u0007","from":{…},"to":{…}}` — which is what
> makes undo linear and named (§3.5), the diff view honest, and the front end
> incapable of hand-crafting a params dict the grammar refuses. The
> operations are: `cue.add` `cue.remove` `cue.move` `cue.set_param`
> `cue.set_label` `cue.set_section` `lane.set_steps` `lane.set_field`
> `state.set_dim` `gesture.set_param` `section.edit` `header.set`
> `selection.shift` `group.*`.

> **R15.** Every operation validates its result against the grammar
> **before** committing: legal key sets come from `tc.TRACK_ACTIONS`, lane
> names from `tc.LANE_KINDS`, step strings through `tc.parse_steps()`. An
> operation whose result would not load is refused in place with the
> loader's own message, and the document is not touched.

### 3.4 The round-trip rule (acceptance)

> **R16.** Open `docs/shows/inzo_overthinker.timecode.json` (725 source
> cues), change exactly one thing — the `size` of one `lasers.state` cue —
> and save. The unified diff must be **exactly the lines that value occupies
> and nothing else**; every other byte in the 269 690-byte file is identical;
> `python -m show.timecode expand` on the result differs from the original
> expansion in exactly the corresponding events.

This is `tests/test_lightdesk_io.py` group 1 and it is the single test that
proves the model.

### 3.5 Undo, and the crash journal

* Undo is a **linear, named** stack of the R14 operation records, in memory,
  capped at 500. Each carries a human label the UI shows
  ("chop → saw_wheel at 72.85", "nudge 3 cues −25 ms").
* It is **not** persisted in the sidecar — it would churn the file on every
  keystroke and bloat a tracked artifact.
* Crash recovery is a journal at
  `logs/lightdesk/<song>.journal.jsonl`, one operation record per line,
  flushed on a 1 s debounce. `logs/` is gitignored, which is exactly right
  for a churny file. On open, a journal newer than the show file offers
  "recover N unsaved edits" — replay or discard, never automatic.

### 3.6 Recipes — the surviving half of the compile model (M3)

A **recipe** is an optional sidecar record describing how a contiguous set
of cues was generated:

```json
{"id": "r2", "uids": ["u0100"], "kind": "ride",
 "params": {"lane": "wub", "quantize": 32, "steps": "x96x9x.",
            "base": 0.45, "hit": 0.88, "env": [0,2,6],
            "carrier": "fan", "y": 0.70, "size": "cap_size(y)"},
 "generated_from_sha": "…", "generated_at": "…"}
```

Rules: a recipe **never runs by itself**. "Re-run recipe" is an explicit
action that produces a proposed cue set and shows the diff before applying.
A recipe whose cues have been hand-edited since generation is marked
**DIVERGED** and re-running it warns that hand edits will be lost. Deleting
every recipe changes nothing about the show. This is what makes
"re-transcribe the lanes and re-author onto the corrected onsets" and
"lower the mover bed and re-proportion every dip" available without making
the show file derived.

---

## 4. THE UI

### 4.1 The layout

Four regions, Lightkey's splittable panes, all resizable, all persisted in
the sidecar's `view`:

```
┌────────────────────────────────────────────────────────────────────────────┐
│ TRANSPORT  ▶ ‖ ■  02:41.375 / 04:28.0  bar 76.0  ⟲LOOP  SNAP[onset:kick]   │
│            SOUND|WIRE  LAYER[STMT|TICK|GEST]  DRAFT _inzo_overthinker       │
├──────────────┬─────────────────────────────────────────────┬───────────────┤
│              │  OVERVIEW  ▁▃▅█▅▃▁▃▅█▇▅▃▁ sections banded    │               │
│  BROWSER     ├─────────────────────────────────────────────┤  INSPECTOR    │
│              │  RULER  bar | beat | 1/16 ticks | landmarks  │               │
│  · shapes    │  WAVEFORM  3-band colour · stem lanes        │  typed per    │
│  · gestures  │  ONSET RIBBONS  kick snare wub vocal lead    │  (track,      │
│  · programs  │  ─────────────────────────────────────────── │   action)     │
│  · presets   │  TRACKS + LANES  (the editing surface)       │               │
│  · favourites│    lasers  ▸ statement band                  │  ───────────  │
│              │            ▸ pattern color size x y angle …  │  BEAM SPACE   │
│              │    movers  ▸ dim pose flash                  │  (§6.3)       │
│              │    ceiling triangle room look accent moment  │               │
├──────────────┴─────────────────────────────────────────────┴───────────────┤
│ LAW RAIL  60 rows · 0 failed · 1 warned    CONTRAST 3.71x ▓▓▓▓▓▓▓░ target   │
│ STROBE 4.2 / 12.0 s ▓▓▓░░░░░   BED 0.25 ▓▓░░   ANCHORS ok   KEY resolved    │
└────────────────────────────────────────────────────────────────────────────┘
```

Mamba Black's principle applies: **no pop-ups, no overlaying windows.**
Selecting a gesture swaps the inspector's contents; opening the shape
browser from a pattern-lane cell filters it in place. At 2 a.m. with a track
running, that is worth more than a feature.

### 4.2 Every panel's job

#### 4.2.1 TRANSPORT

Play/pause, position in `mm:ss.mmm` **and** in bar.beat16, loop toggle with
the loop span, the snap selector, the **SOUND / WIRE time toggle**
(§4.2.10), the three-layer focus, and the file chip showing DRAFT
(`_`-prefixed, amber) or ARMED (unprefixed, phosphor). The chip is a button:
PUBLISH.

#### 4.2.2 OVERVIEW

The whole song, one row, click to locate. Sections drawn as coloured bands
beneath, typed by `kind` — the show's own structure, never a guessed one.
Anchors as glyphs. A stale (unrendered) span is greyed (§4.2.9).

#### 4.2.3 RULER

Bar numbers, beat ticks, subdivision ticks at the current snap target,
landmark markers **drawn with their ±** as brackets, not hairlines. The grid
comes from the show header's `grid`, which comes verbatim from the annex.
Hovering shows its provenance (`90.000 ± 0.005 BPM, 4 methods, 1.1 ms slip
over 112 s`). **The grid is read-only in this app** — no tempo detection, no
grid editing (§4.3.7).

#### 4.2.4 WAVEFORM

Detail waveform, zoomed, playhead-centred, 3-band colour (§7.3), with
optional per-stem lanes (§7.4). Drawn from a server-built peak pyramid onto
a backing canvas when the view range changes — never per frame.

#### 4.2.5 ONSET RIBBONS

One ribbon per `cfg.TIMECODE_LANES` lane — kick snare wub wub_lfo vocal
lead. **Tick position = the raw `t`, never the snapped step. Tick height =
`lvl`. Tick opacity = `conf`.** `off16` ticks get a distinct colour because
those must be authored to `at.t_s`. Hovering an onset shows every annex
column without rounding: `t`, `conf`/`agree`, `sub`, `res_ms`, `offgrid`,
`db`, `step_db`, `lvl`.

**The answered/unanswered overlay** is drawn on top: an onset with no laser
event within ±1/32 is hollow. This makes L5's 90 % target visible while you
author instead of after. It is the single most valuable thing on the screen.

#### 4.2.6 TRACK HEADERS

One header per engine track — `lasers` `movers` `ceiling` `triangle` `room`
`look` `accent` `moment` `ceremony`. **Not per fixture**: the rig is fixed
and shipped, and a "clip" does not exist here (§4.3.1). Each header carries
name, fold triangle, colour swatch, lane visibility, event count in view,
and **M / Y** (mute / solo).

* **Mute** = hide from the timeline and from the preview. View state only.
* **Solo** = render with everything else standing down — the same question
  `wire_gate.py --loo` asks. View state only. Both die on save.
* `ceremony` is drawn but permanently disabled with the reason: L1 forbids
  `ceremony.drop` under `exclusive`.

#### 4.2.7 CUE LANES — the editing surface, with two rows per track

Every track draws **two rows**, toggled by `W`:

* the **SOURCE row** — what you authored, one block per `source_cues` entry,
  where a sweep is ONE event as `RL-BRIEF §5.1` prices it;
* the **WIRE row** — byte changes from the render, from
  `wire.dispatches` and the frame diff (M2).

They will not match, and the gap is information, not a bug: the shipped
tables read authored contrast 5.73× against wire contrast 3.63× on one show,
and reading those as a discrepancy rather than as two questions is a
documented way to fix the wrong thing. The tooltip says so.

Below the SOURCE row, each track expands into its **lane stack** (§6.4) — the
grammar's lane names verbatim and nothing else. A lane the grammar cannot
express is a lane that cannot be saved.

#### 4.2.8 INSPECTOR

Typed per `(track, action)`, generated from `tc.TRACK_ACTIONS` plus the four
optional-param sets, so it offers exactly the required and optional keys for
that pair and nothing else. For a `lasers.gesture` it offers exactly the
macro's own `reads` list with its `defaults` — a parameter the macro does not
read is a **load error**, so the type gate becomes physical. Ranges come from
the fixture profile. `Tab` / `Shift+Tab` move between fields.

The inspector also shows, read-only: the cue's authored index, its resolved
`t_s`, its `off_grid` flag with the offset from the nearest bar AND the
nearest 16th, its `delay_s` if impact ordering gave it one (a 25 ms hairline
the UI **shows and never lets a user "fix"**), and its section bucket.

#### 4.2.9 THE HONESTY RULE for anything not rendered

> **R17.** The app never draws a mover cone, a ceiling pixel, a triangle
> pixel or a WIRE row for a time span it has not actually rendered.
> Unrendered spans are **grey with a "stale — render running" badge**, on the
> overview, on the WIRE rows and in the room view. The full render is always
> the authority; an incremental region render (M2) marks everything after its
> tail STALE until the background full render lands.

The laser beam-space canvas is exempt because it is fidelity 1 — an exact
answer to a different question (§0.3), and it is labelled as such.

#### 4.2.10 SOUND time vs WIRE time

The engine emits early on purpose so the photons land on the beat. The light
**seen** at song time *t* comes from the wire frame emitted at *t − lead*:

| surface | wire lead | frames @ 40 Hz |
|---|---|---|
| lasers | `LASER_SCHEDULE_LEAD_S` **0.075** | 3 |
| movers | `MOVER_BEAT_LEAD_S` 0.052 | ~2 |
| triangle | `TRIANGLE_BEAT_LEAD_S` 0.040 | ~1.6 |
| ceiling | `LED_BEAT_LEAD_S` 0.030 | ~1.2 |

```js
i_surface = Math.round((songT - LEAD[surface]) * 40);
```

**Applied per surface, in the view, in exactly one line, and nowhere else.**
If it is skipped, everything runs 30–75 ms early, the designer perceives the
lasers as anticipating the kick and "fixes" a timing that was already
correct. `AUTHORING.md §8.6` forbids compensating in the file, and there is
no control to do so.

The SOUND / WIRE toggle switches the *ruler's* labelling only, so a designer
can read a wire log against the authored instants. One global **preview
offset** slider exists (±100 ms, default 0, seeded from
`ctx.outputLatency + ctx.baseLatency`) to null the user's own audio output
latency, labelled **"view only — never written to the show"**.

#### 4.2.11 THE LAW RAIL

See §4.5.

#### 4.2.12 THE ROOM VIEW (M2)

`RD-architecture.md §5.2` levels 1 and 2 — build 1, then 2, never 3.

* **Level 1, Canvas2D (M2):** linked plan + front elevation. Movers as a cone
  from the fixture along pan/tilt to the surface it hits, alpha ∝
  `dimmer_byte/255`, hue from the colour byte through `cfg.MH_COLORS`.
  Ceiling as 8 rows × 20 bins, triangle as 78 bins. **The forbidden tilt
  band is drawn as a hatched region** and any frame whose *output* tilt
  lands in it is flagged — the fixture forces those dark, and a designer
  should see why their beam vanished. `CEILING_DEPTH.booth_at_strip0` and
  `row_flip` are **unverified on the rig**: the view says which end it
  believes is the booth and makes it a one-click flip, labelled unverified.
* **Level 2, WebGL (M3):** one fixed perspective camera from the back, beams
  as additively-blended billboard quads with radial falloff, lasers as
  additively-blended polylines with a 2–3 px glow, one global bloom pass.
  Haze is a constant — the room is assumed hazed.
* **Level 3, volumetric raymarching: never.** The design question is "does
  the composition read", and level 2 answers it.

### 4.3 The interaction model

#### 4.3.1 The vocabulary, pinned once

| word | what it means here |
|---|---|
| **track** | one of `tc.TRACKS`. Not a fixture |
| **lane** | exactly a `tc.LANE_KINDS` name for that track. Nothing else may appear |
| **clip** | **does not exist.** A show has cues. The metaphor implies trim/fade/ripple semantics the engine has no field for |
| **group** | a named, coloured, bar-aligned selection stored in the sidecar (§3.2.1). The visual affordance `RD-laser-designer.md` calls a clip, without the storage model |
| **cue** | one `cues[]` entry; `show.source_cues` keeps it as authored |
| **event** | one row of `<song>.timecode.expanded.json`. **That file is what fires** |
| **region** | a `sections[]` entry. These are the metering buckets; a wrong `kind` is worse than no section |
| **marker** | an annex landmark, a `hard_lock` anchor or an L16 keeper. Read-mostly |
| **nudge** | ±1 DMX frame = 25 ms. Not a video frame |

#### 4.3.2 Select

Click selects. `Shift`+click extends, `Ctrl`+click toggles. Rubber-band over
the timeline selects every cue whose instant falls inside, filtered to the
visible tracks and lanes. `Ctrl+A` selects all in the focused lane. `Esc`
clears. A law row is a selection (§4.5.2).

#### 4.3.3 Drag, resize, snap

Dragging a cue moves its `at`. The snap target is the ruler's current mode,
and the resolved instant is written the way the grammar demands: a bar/beat16
snap writes `{"bar": n, "beat16": k}`; an onset or free placement writes
`{"t_s": s}` verbatim and marks the cue off-grid. **`t_s` is never snapped
afterwards.**

**Snap targets, in order, ONSET first:**

```
ONSET:<lane> | 1/32 | 1/24 | 1/16 | 1/12 | 1/8 | beat | bar | OFF
```

Default `ONSET:kick`. Snap strength is BEYOND's three-way (strong / near /
off). Why ONSET is the default and not a subdivision: the shipped shows land
**100 % of their 90 shape chops within 25 ms of a transcribed onset, median
0 ms**, and the biggest instant in Overthinker — the DROP 2B slam at
202.728 s — **drags 65 ms behind its bar**. A grid-snapping tool cannot
author that show.

Resizing applies only where the grammar has a duration: `dur` on
`room.hold`, `dur_ms` / `frames` / `beats` / `bars` / `ms` on a step or
gesture, `len_bars` × `repeat` on a pattern. Resizing a cue with no duration
field is not offered.

#### 4.3.4 Quantise and nudge

* `Q` cycles the snap target; the current one is drawn on the ruler.
* **Nudge** = ±1 DMX frame (25 ms) with `Shift+←/→`; ±1 subdivision with
  `Alt+←/→`.
* **Nudging past a bench floor refuses with the number**, never clamps
  silently: the 150 ms chop floor, the 3-frame / 75 ms gate floor, the 50 ms
  minimum event.
* **Quantise levels from the music** — one click fills a level lane's `1`–`9`
  characters from each onset's own `lvl`, so the aperture answers a soft
  ghost note softly.

#### 4.3.5 Copy, paste, duplicate, shift

`Ctrl+C` / `Ctrl+X` / `Ctrl+V` paste at the playhead preserving relative
timing. `Ctrl+D` duplicates at +1 bar. **Shift-selection-by-Δ** is typed, in
ms or in subdivisions, and shows a warning row listing which onsets the
selection stops answering.

#### 4.3.6 Undo

Linear, named, in memory, 500 deep (§3.5). `Ctrl+Z` / `Ctrl+Shift+Z`. The
history is a visible list, and clicking an entry rewinds to it.

#### 4.3.7 What the interaction model REFUSES

| refused | why |
|---|---|
| **ripple edit** | the audio master is fixed and every cue's value is its relationship to a measured instant in it. Rippling a deletion desyncs every later cue from the sound and silently invalidates the anchors sidecar, the landmark cross-checks and every L5 measurement. §4.3.5's typed shift is the safe replacement |
| **tempo detection / grid editing** | `grid` is copied verbatim from the annex and `constant` must be `true`. CHOREO §1.3 requires ≥ 2 independent methods per number; the shipped counter-example is three aggregators quoting 128 BPM against a measured, phase-locked 90.000 ± 0.005 |
| **free-form Bézier automation** | no continuous automation object exists. Curves quantise to 40 Hz frames *as the user draws* and print the resulting step count (§6.5) |
| **randomise / humanise / probability / trig conditions** | two loads of one file must expand byte-identically. Variety is `vary.cycle`, `swap_units_every_bars`, `cycle_beats` — enumerated and reviewable |
| **a second stem separator** | `transcribe_lanes.py` owns htdemucs and its cache is the single source |
| **DJ hot cues, loop rolls, key detection, waveform themes** | no performance surface here |

### 4.4 The keyboard map

Merged from DAW consensus and CuePoints; where they disagree CuePoints wins,
because it is the one tool designed for marking up a music track.

| key | action |
|---|---|
| `Space` | play / pause |
| `Home` / `End` | go to start / end |
| `,` | skip to start |
| `←` / `→` | nudge the playhead by the skip amount |
| `Alt`+`←`/`→` | nudge the SELECTED cues by ±1 subdivision |
| `Shift`+`←`/`→` | nudge selection by ±1 DMX frame (25 ms) |
| `↑` / `↓` | previous / next cue |
| `[` / `]` | previous / next **onset** in the focused lane |
| `Ctrl`+`[` / `]` | previous / next section boundary |
| `S` | snap selection to playhead |
| `L` | label the selected cue |
| `R` | toggle loop over the current section |
| `1`–`0` | drop the palette entry in that slot at the playhead |
| `Q` | cycle the snap target |
| `M` / `Alt`+`M` | mute focused track / unmute all |
| `Y` / `Alt`+`Y` | solo focused track / clear solos |
| `D` | new drop from the RL-BRIEF template over the selection |
| `Ctrl`+`D` | duplicate selection at +1 bar |
| `Ctrl`+`C`/`V`/`X` | copy / paste at playhead / cut |
| `Ctrl`+`Z` / `Ctrl`+`Shift`+`Z` | undo / redo |
| `Ctrl`+`S` / `Ctrl`+`Shift`+`S` | save / save as |
| `Ctrl`+`A` | select all in the focused lane |
| `F` | zoom to fit whole song |
| `Z` | zoom to selection |
| `Ctrl`+wheel | zoom at pointer |
| `Shift`+wheel | scroll horizontally |
| `Alt`+`1`/`2`/`3` | focus STATEMENT / TICK / GESTURE layer |
| `W` | toggle the WIRE row against the SOURCE row |
| `G` | run `laws` and focus the rail |
| `Ctrl`+`Enter` | re-render the preview for the current section |
| `Ctrl`+`Shift`+`P` | run `precompute` (clears the stale-sidecar warning) |
| `Tab` / `Shift`+`Tab` | next / previous inspector field |
| `Esc` | cancel drag / clear selection |
| **`Ctrl`+`.`** | **PANIC — stop transport, clear any rig park, blank the preview** |

### 4.5 How the craft laws and safety surface WHILE EDITING

#### 4.5.1 The law rail is permanent

`check_laws()` runs on every idle after an edit, on a 250 ms debounce.
**Measured on this tree, warm: `load_show` 0.081 s, `check_laws` 0.078 s for
all 60 rows including the L11 dry render against two real `ZQ03251Laser`
objects** (Overthinker, 725 source cues → 1386 expanded events, READY,
0 failed, 1 warned). That is comfortably inside "on every edit".

Every row shows PASS/FAIL/WARN, the law id, the row name and **the number
that decided it, in the engine's own words**. `detail` is free text and the
UI **must not paraphrase or parse it**; the row identity the UI keys on is
`(law, name)`, which is stable.

Rows are grouped for the author, not by law number:

| group | rows | what it protects |
|---|---|---|
| **density** | L4 floors/caps, the impact bar, L17 calm caps, the contrast ratio | boring, and its opposite |
| **the music** | L5 onsets answered ±1/32, L5 one lane per dimension, L7b per-lane gap | "every single beat, every note" |
| **variety** | L7a entropy, L7b2 lane echo, L7c repeat runs, L7d odd cycle, L15 escalation | periodic sameness |
| **space** | L8 dark share, rests, the void before every impact, cross-family changes hidden | "space is a note" |
| **the pair** | L9 hues and white frames, L10 symmetry changes | two colours maximum |
| **the fixture** | L13's six timing rows + the strobe budget, L14 extent, L18's six y rows, L11 bench-verified bytes | the room, and the person in it |

#### 4.5.2 A failing row is a SELECTION

Clicking `L13 pattern switches no faster than the bench's chop note` selects
the offending instant pairs on the timeline and scrolls to the first.
Clicking `L5 transcribed onsets answered` selects the unanswered onsets. A
row that cannot be resolved to events says so rather than selecting nothing.

#### 4.5.3 The known-explained failures are shipped as data

`CHOREO_PROCESS.md §6.2` names failure rows that are harness artefacts, not
design faults, and L5 vs L7b are arithmetically unsatisfiable together on
~18.6 onsets/bar music. Those rows are marked **"known, not yours"** with the
reason, so a designer does not spend a night chasing them. The list lives in
`lightdesk/engine/validate.py` as a data table with its source cited, and it
never suppresses a row — it annotates it.

#### 4.5.4 The three meters that are pictures, not numbers

* **The contrast HUD** — drop ev/bar ÷ non-drop ev/bar, with the 1.5× error
  line and the 2.5× target drawn, *and* the wire byte-change contrast beside
  it, labelled so nobody tries to make the two agree. Permanently on screen;
  it is the one law you can fail while passing all the others.
* **The three-rates strip** — three thin lanes above every drop showing
  statement changes, gesture instants and tick density per bar. "One thing
  pumping" is what this looks like when two of the three are empty.
* **The escalation ladder** — one row per ranked drop with `S(r)`, bar-1
  count, distinct primitives and the bar-1 hash, with the 1.15× rungs drawn,
  and the cheapest fixes ranked as "primitives not yet used in an earlier
  drop". Escalation is bought with vocabulary, and this is where a designer
  sees that.

Plus two budget bars: **strobe budget** (every gate step and strobe-class
`room.hold` debits it live against `strobe_budget_s`, and it is the same
number the room's meter bills) and **the bed** (mover / ceiling / triangle
levels at the playhead against `bed.level`, with the L17 drop rule —
movers `0.0` or ≤ 0.05 inside a drop — shown as OFF / silhouette / bed).

#### 4.5.5 The header panel

Above the law rail, always visible, five chips that are not law rows and
each of which has cost a gate:

1. **COVERAGE** — "with `confirm_n` N the hard lock cannot arm before T, so
   X of Y cues (Z %) never fire on a fresh play". Emitted above 10 %. **The
   single most important number in the app.**
2. **CONTENT KEY** — resolved / authored / **unresolved**. A WAV not in
   `songbrain/db.npz` is not poorly recognised, it is *absent*, and not one
   authored cue can fire. Red, blocks publish, offers to run
   `python -m songbrain.build_db`.
3. **ANCHORS** — fresh / **stale**. A stale `.anchors.npz` means the show
   never reaches `LOCKED_HARD` and **nothing fires at all**. Runs on save.
4. **ANNEX** — found / missing, with the cross-check result (grid ±0.05,
   downbeat ±0.010, every anchor against `fingerprint_landmarks` ±50 ms,
   every off-grid cue against `landmarks` ±250 ms), plus the AMBIGUOUS and
   UNCALIBRATED anchor warnings from `precompute`.
5. **WIRE** — the last `logs/gate/wire_metrics.json` **with its date and a
   staleness warning**, and the command to refresh it. The app's own preview
   never certifies a show.

#### 4.5.6 Inline refusals — the eleven, verbatim

Every `SystemExit` in the reference builder becomes a UI state **at the point
of the gesture**. None is a modal dialog; all name their number and offer the
documented fallback.

| the designer does | the editor says, in place |
|---|---|
| drops a `line`- or `dot`-family shape on a pattern lane over a `fanlike` statement | **cross-family chop** `fan (fanlike) → 8_dots (line)` — hide it in a ≥ 1 beat dark window or stay in the 73-shape fanlike family. One click: "author the void". **`fan → star` is NOT this error** (§6.1) |
| writes a chop shorter than 150 ms | the cell shows a minimum-width bar at 6 frames and offers the three documented fallbacks: aperture stab, gate chop, x punch |
| places a chop within 150 ms of another pattern instant on that unit | the conflicting instant highlights **with the measured gap in ms**; a chop's start, its return and a statement's pattern change all count, and coincident instants (< 1.5 ms) are one switch |
| chops to a `tall` shape while the carrier is wider than the flat cap | proposes the **companion size stab** as a ghost event (`cap_size(y)`, `env [0,1,frames−1]`, exactly the chop's frames) — accept or reject |
| puts a gate chop inside a `solo`, a `lit: 0` void or a `room.hold blackout` | greyed: "this chop lands on a dark unit and moves nothing". The gate lane is exempt from L5's overlap law, so the validator cannot see it — the editor must |
| authors a second excursion on a live dimension | refused, with the first excursion highlighted (L5) |
| authors a `tall` statement below the top of the band | warns with the shrink: "a tall shape lowered shrinks — cap 0.29 at y 0.60 against 0.50 at the top" |
| exceeds the strobe budget | the meter goes red with the seconds. Same number the room bills |
| authors an impact with no void in front | refused; offers the void whose `lit 0` ends **AT** the impact (`dur = t_slam − t0`), because a void ending 10 ms early produced a 25 ms coloured pre-flash on the biggest slam of the show |
| authors a `both` excursion inside `canon_offset` of a canon entry | warns: its R half is replayed an eighth late |
| reaches for `write_on` / the `draw` lane / an unverified colour | disabled with the bench reason and the unlock path, read live from the bench table |

---

## 5. THE EFFECT LIBRARY

### 5.1 Generated from the repo at startup — never hand-listed

> **R18.** Every list below is enumerated by
> `lightdesk/engine/catalog.py` at startup from the live modules and data
> files. A bench session that unlocks a byte, or a twentieth gesture added to
> `_gestures.json`, appears in the UI **with no code change**. A "reload
> catalogs" action re-reads them (and clears `tc._GESTURE_CACHE`, which is
> cached per directory).

| surface | library | source |
|---|---|---|
| lasers — shapes | **85** wheel selects with `group`, `sel_byte`, `extent_class`, `chop_family`, `verified`, `reason`, `desc`, `desc_source` | `dmx/laser_bench.json` → `config.LASER_PATTERN_TAGS` → `config.LASER_BENCH_VERIFIED` (precedence lowest to highest); **only the resolved LIVE state decides** — 84 authorable, `pose127` refused |
| lasers — colours | 18 CH2 names with byte and band; 5 refused (`flow_whole` `pattern_default` `rainbow7` `seg3` `seg4`) | same file, `colors` |
| lasers — capabilities | 14, with verified + reason; **`draw_band1`/`draw_band2` still REFUSED** | same file, `capabilities` |
| lasers — gestures | **19** macros with `doc`, `reads`, `defaults`, `ops` | `docs/shows/_gestures.json` via `tc.gesture_registry()` |
| lasers — symmetry | the 7 | `tc.SYMMETRIES` |
| lasers — lanes | the 14 | `tc.LANE_KINDS["lasers"]` |
| movers | **18** programs + **8** manual scenes + **8** poses | `dmx.mover_programs.MOVER_PROGRAMS`, `dmx.scenes.SCENES`, `tc.known_names()` |
| ceiling | **10** LED programs | `effects.programs.LED_PROGRAMS` |
| triangle | `dim`, `moment` (7 consumed names), `flash` | `tc.known_names()` |
| room | 15 carriers, 5 strobe-class | `MOMENTARY_NAMES`, `STROBE_CLASS_MOMENTS` |
| look | 7 looks, 11 palettes | `tc.known_names()`, `show.palettes.PALETTES` |
| accents | the 8 strobe-class names; `LASER_MOMENT_NAMES` for the laser half | `cfg.TIMECODE_STROBE_CLASS`, `tc.LASER_MOMENT_NAMES` |

`known_names()` returns `{}` for a registry it cannot import. **Treat empty
as "unknown, do not warn", never as "nothing available".**

### 5.2 How each entry is presented

Faceted, per fixture group, never a flat alphabetical list. Every entry
carries, as chips:

* **IDENTITY** (solid, monospace) — the fact. `geo 96`, the class name, the
  CH2 byte. Never uncertain.
* **STATE** — verified / **REFUSED with its named reason and the exact
  command that unlocks it**. `draw_band1`: *"CH16 manual band 1 is the
  manual's claim, unconfirmed; run `laser_test drawtest`"*. Refused entries
  are **greyed, never hidden** — the catalogue is the truth about the
  fixture, including what it will not do. This makes "a name in the palette
  that nothing renders" structurally impossible, which is the mechanism of
  this repo's two most expensive bugs.
* **COST** — what dropping this does to the law table, *before* the drop. A
  gate burst spends its own `dur_s` of `strobe_budget_s`. A pattern chop
  consumes a 150 ms CH4/CH5 hold on that unit. A `white_hit` demands a void
  in front (L8) and ≤ 4 white frames (L9). A `tall` shape at this y caps at
  `worst_dev_size_cap(y, 1.0)`.
* **PREVIEW ON HOVER** — the shape glyph (§6.2), or for a gesture the
  **engine-generated mini animation**: `expand_gesture()` run against the
  current statement and the resulting steps animated in beam space. The
  palette preview is never an artist's impression of a macro — it *is* the
  macro.

**The 16 legacy laser cues** (`ambient_lines`, `fan_wipe`, `drop_burst`, …)
appear **greyed, as reference only**, with the reason on the tooltip: under
`authority: "exclusive"` the only legal `lasers.cue` values are `off` and
`authored` (L1). Showing them and explaining why beats hiding them, because
the user's own history is full of them.

### 5.3 Favourites, recent, search

Search matches **name and desc text** (so "dash" finds the fans, the line,
the circles and the ellipse). Sort defaults to **wheel order** (group, then
`sel_byte`) because that is the order the fixture's own panel walks and the
order a bench session re-verifies them in. Favourites and recents live in the
sidecar (§3.2.1) and are per-show; a global favourites file is not built.

The **"unused in earlier drops"** facet is the L7c / L15 filter and is the
single most useful sort in the browser — escalation is by vocabulary, so the
family a new drop reaches for should be one no earlier drop wore.

### 5.4 Presets — Eos's referenced data, and where a user-made one is stored

A **preset** is a named parameter bundle for one `(track, action)`, typed by
what it moves — the Eos model, which maps exactly onto L5's
one-lane-per-dimension rule. Four kinds:

1. **STATEMENTS** — a `lasers.state` params bundle: pattern + colour + size
   + x + y + angle-or-spin + yflip + symmetry, per unit.
2. **TICK TEMPLATES** — a `lasers.pattern` `lanes` bundle: step strings, the
   grid selector, `base`/`hit`/`env`/`tokens`, and the `vary` block.
3. **GESTURE SETTINGS** — a macro kind plus a params dict inside its `reads`.
4. **BED / SURFACE** — a mover program + pose + dim, a ceiling program + dim,
   a triangle dim; and the look/palette pair.

> **R19.** A user-made preset is stored in
> **`docs/shows/_presets.lightdesk.json`**, schema `lightdesk.presets/1`, a
> git-tracked, hand-editable JSON in the same directory and with the same
> `_` convention as `docs/shows/_gestures.json`, which is the precedent. It
> is **not** stored in the show file (which has no field for it) and **not**
> in the per-song sidecar (presets are cross-song). The sidecar stores only
> which presets are favourited.

```json
{"schema": "lightdesk.presets/1",
 "presets": [
  {"id": "p_drop_ride_fan", "kind": "statement", "name": "DROP ride · fan @ 0.70",
   "note": "the flat carrier at Y_RIDE with the aperture at its cap",
   "created": "2026-08-22", "tags": ["drop","carrier"],
   "params": {"unit": "both", "lit": true, "pattern": "fan", "color": "c1",
              "size": 0.35, "x": 0.30, "y": 0.70, "angle": 0.0,
              "symmetry": "mirror"}}]}
```

**Referenced, not copied.** Applying a preset writes its params into the cue
*and* records `preset: "p_drop_ride_fan"` in the sidecar against that cue's
uid. Editing the preset then offers **"12 cues use this preset — update
them?"** with the diff. That is Eos's propagation without inventing a field
the show file does not have: the show file keeps literal params (so it stays
hand-editable and builder-comparable), and the sidecar carries the reference.

> **R20.** A preset is validated against the grammar when it is saved and
> again when it is applied. A preset naming a shape or colour the bench table
> has since refused is greyed with the reason, exactly like the catalogue
> entry. Presets never carry bytes — only names and 0..1 dimensions (§6.9).

---

## 6. THE LASER DESIGNER

`RD-laser-designer.md` is the specification; this section is it reconciled
with §3's data model and §0's rulings. Where a detail is not restated here,
`RD-laser-designer.md` governs.

### 6.1 The one paragraph the UI must put on its own front page

**The ZQ03251 is a pattern-select fixture, not an ILDA projector: you cannot
draw geometry.** The authorable space is which of 85 bench-catalogued wheel
shapes is showing (CH4 group + CH5 select), its colour band, size, X/Y
placement, static angle or free-running spin, y-flip, per-unit addressing and
one of seven symmetry modes — all as automation over time, at 40 Hz, inside
hard safety rules. So "intuitive laser pattern design" is three verbs and
three tools: **CHOOSE** (the shape browser, §6.2), **COMPOSE** (the lane
stack and curves, §6.4–6.5), **SEE** (the beam-space canvas, §6.3).

**The two taxonomies must never be conflated.** This is the easiest thing in
the app to get wrong:

| taxonomy | source | values | decides |
|---|---|---|---|
| **SAFETY CLASS** | `extent_class` in the bench table | `tall` 62 · `line` 11 · `fanlike` 11 · `dot` 1 | **the size cap** — a `tall` shape hangs below its centre at every rotation including 0 and shrinks as it is lowered |
| **CHOP FAMILY** | `laser_pattern_class()` → `extent_family()`, folding **`tall` → `fanlike`** | `fanlike` **73** · `line` 11 · `dot` 1 | **whether a CH4/CH5 change may happen in the light** |

So `fan → star` is a **legal lit chop** and `fan → 8_dots` is not. A browser
that greyed every `tall` shape would hide 62 of 85 — the entire expressive
half of the wheel, and every family the shipped shows are built on.

### 6.2 The shape browser

**Three chips per tile, three kinds of truth**, visually distinct because
their epistemic status differs completely: IDENTITY (solid — the CH4/CH5
bytes, a fact), LOOK (outlined — `desc: inferred` / `desc: user 08-21` /
`photo`, a claim), SAFETY (filled, warning-coloured for `tall` —
`tall · cap 0.35 @ y 0.70`, a measurement, binding even when the look chip is
wrong).

**Only 8 of 85 descs come from somebody looking at light on a wall.** The
other 77 were inferred from the shape's own name. So: a **solid frame** for
the 8, a **dashed frame** for the 77, and the word **APPROX** in the corner
of every glyph that is not a photo. It does not fade out once the user is
used to it.

The glyphs come from **`dmx/laser_preview.json`** (§0.4), schema
`laserpreview/1`, nine generators (`fan` `bar` `dotrow` `ring` `arc` `poly`
`radial` `spiral` `special`), all 85 mapped, per
`RD-laser-designer.md §4.2` and Appendix B. **An unmapped select renders as a
dashed placeholder box at the correct extent with its name and desc — never
as a guessed shape.** `flat` in that file is a *drawing* hint and is
deliberately not the safety class; where the two disagree (`four_dots` drawn
flat and classed `tall`; `two_dots` drawn flat and classed `fanlike`; six dot
rows classed `line`) **the tile marks the disagreement** — a bench to-do
surfaced, not a bug papered over.

**The transform chain is real even when the glyph is not.** `size` scales
about the centre, `angle` rotates about the centre, `yflip` mirrors, `x`/`y`
translate in room space, and the rendered size and y come from
`dmx.laser.preview_extent()`. A designer who does not trust the glyph can
still trust the geometry and the safety.

**Facets:** visual family (FAN 10 · BAR 11 · DOTROW 9 · RING 13 · ARC 9 ·
POLY 18 · RADIAL 9 · CROSS 5 · SPECIAL 1) · group (`geo` 42 / `edge` 21 /
`dots` 22) · safety class · chop family · verification · desc source · used
in this show / **unused in earlier drops**.

**The chop filter is the browser's most useful state.** Opened from a
pattern-lane step it defaults to *"chops legal from `fan` — 71 targets"* (73
in the fanlike family, less `fan` itself and the refused `pose127`), greying
the 11 `line`s and the 1 `dot` field with one line: *"cross-family: hide this
change inside a ≥ 1 beat dark window, or stay in the fanlike family."* One
toggle shows them anyway, which switches the drop target from "a chop" to
"a statement change behind a void" and offers to author the void.

**The photo slot.** Every shape has room for a real image at
`logs/bench/shapes/<group>_<sel>.jpg`. When one exists it replaces the glyph
and the LOOK chip becomes `photo <date>`. Eighty-five is one bench evening,
and it converts the browser from inference to evidence. Capture is manual in
v1 (§10.2 — SHOW ON RIG needs an engine change).

### 6.3 The beam-space canvas

A **2D beam-space view, not a 3D room.** The fixture's output is a plane; a
3D render would be the same lie as a photographic glyph and would hide the
one thing that matters — where the light is relative to the floor the user
marked.

* **The Y band is a shaded region.** The authorable strip is the only clear
  area; below `LASER_Y_MIN` is red hatch labelled *the marked floor*; above
  `LASER_Y_MAX` is grey. Seeing that the band is **25 values out of 128, all
  in the bottom quarter of CH14**, is what stops a designer authoring an
  invisible flyover.
* **Both units in one room space**, x = 0 house left, with a centre line.
  `laser_r` carries `mirror=True`, so its byte → room mapping is the
  fixture's own and the view applies the mirror flag per unit **exactly as
  `ZQ03251Laser.pos()` does**. Getting this wrong reproduces the class of bug
  that cost gate 7 — all 8 wipe-throughs rendering as a unison pan with R
  pinned against CH13 127 for 75–425 ms.
* **The extent cap is drawn as the shrink.** Two outlines per unit: the
  **authored** size (thin, dashed) and the **rendered** size from
  `preview_extent()` (solid). More than 0.05 apart they turn amber with the
  delta — that is L14, live. During an angle sweep the authored outline holds
  still and the rendered one pumps, which is exactly the failure the law
  exists for. v2.1 shipped 8 states the fixture quietly shrank
  (0.55→0.36, 0.56→0.32, 0.66→0.29); this is the single most valuable
  overlay in the app.
* **Under `crossed`** the units visibly cross past centre; **under `canon`**
  the R unit is drawn at its *delayed* state with an `R −1/8` tag, because
  the 333 ms lag is measured, correct and surprising.
* **Ghost trails** — the last N frames of any moving dimension, faded, so
  0.6 span/beat reads as travel and 1.0 reads as steps.
* **Brightness is honest.** CH1 is binary 0/235. **No opacity ramps, no
  dimmer, ever** — faking one would lie about exactly what L3 exists to
  teach. Apparent brightness is stroke width ∝ 1/size, white brightest, and
  segment banks drawn as N coloured arcs along the path. CH2 jumps, never
  fades.
* **The byte strip** under the canvas: two rows of 16 cells, CH1…CH16 per
  unit, the actual bytes at the playhead, changed bytes highlighted since the
  previous frame, with the pinned and banned channels marked (`CH6 ≤ 1`,
  `CH9 = 0`, `CH11 = 0`, `CH16 = 0`, `CH4 < 192`, `CH1 ∈ {0,235}`). This is
  the wire-reading discipline that found every real defect in this project,
  moved from gate time to authoring time.
* **The refusal banner** — a corner panel listing live: `preview_state()`'s
  refusals with their named reasons, and the engine counters that would
  increment (`gate_refused`, `degraded`, `edge_refused`,
  `unverified_refused`, `travel_clamped`). **Zero on all of them is the
  shipping bar**, so the banner is green and empty on a finished passage.

The canvas renders the **expanded** event list, not the source cues, because
that file is what fires. Fidelity 1 at the playhead is
`LaserSchedule.state_at(t)` composed with `active(t)` — two bisects — plus
`preview_state()` / `preview_extent()` for the authored-vs-rendered pair. In
M2 it plays the rendered `wire.las` bytes directly, which is the same picture
arriving from the other direction and is the parity test in §9.4.

### 6.4 The lane stack

One row per dimension, in a fixed order matching how the fixture and the
laws think, exactly `RD-laser-designer.md §5.3`:

```
GESTURES   ▸ ▸                                        blocks, snapped
STATEMENT  ████│███████                               segments (lasers.state)
pattern    . x . . x . . . x . . . x . . .            tokens → shape names (CH4/5)
color      . . . . x . . . . . . . . . . .            tokens → colour names (CH2)
size       3.4.5.5.6.6.7.7.                           base / hit / env    (CH8)
x          0...4...8...c...                           range, 16 places    (CH13)
y          ................                           range               (CH14)
angle      ................                           range               (CH10)
yflip      ....1.......0...                           0 / 1               (CH12)
lit        1...............                           0 / 1               (CH1)
gate       ....x...s.......                           chop / burst        (CH1)
symmetry / canon / freeze                             control lanes
size_follow                                           the wub_lfo follower
```

**The statement band** is a band of segments, not a lane. Each segment is one
`lasers.state`; a boundary is a statement change; dragging a boundary moves
the cue. It shows its **length in bars** and the eleven dimensions it names,
**dimming the ones it does not**, because a statement is cumulative — the
trap that cost the integration probe an off-grid angle hit. Two inline
warnings live here: **L6 hold** (amber past 8 bars in a drop / 16 outside,
with the number and the diagnosis on hover: *one horizontal line pinned at
bar 10 and released at bar 43 — 88 s across two drops, because nobody wrote
the release*), and **`spin` owns CH10** (setting `spin` greys the `angle`
lane for the rest of the passage, with the reason).

**Every lane is simultaneously a cell grid and a text field showing the exact
step string, edited from either side, always in sync.** This is not a
power-user nicety; it is the principle the repo runs on. A designer who
learns `"3.4.5.5.6.6.7.7."` in the UI can paste it into a builder, a bug
report or `AUTHORING.md`, and the app never becomes a layer of mystery over
the grammar.

| gesture | character |
|---|---|
| click | `.` ↔ `x` |
| drag up/down in a cell | `1`–`9` (level lanes) or `0`–`f` (position lanes) |
| drag right from a cell | `-` — extends the previous event, drawn as a bar, no new event |
| shift-click | `_` — forced return to `base`, drawn as a hook |
| `s` on a gate lane | a burst at `hz` for `ms` |

**The window is `grid × len_bars` and cannot be the wrong length** — a step
string that does not fill its window is a load error, so resizing re-fills
with `.` and the editor never emits a short string.

**The `x_` linter.** On bed lanes (`movers` / `ceiling` / `triangle` `dim`) a
hit with no `_` return in the same bar is flagged, because a bed `dim` step
is a LEVEL that the surface **HOLDS** until the next step. That is the exact
defect behind *"49 of 57 ceiling steps are no-ops"*. The bed lane draws the
level as a **step function that holds**, never as a series of impulses.

**Onset mode is the reason this app exists.** A lane's grid selector is
`16 | 12 | onsets:<lane>`. In onset mode **the cells stop being evenly
spaced**: each cell is one transcribed onset in the window, drawn at its real
time, directly under the waveform, in the lane's colour. The step string
cycles over successive onsets — `"x96x9x."` answers six of every seven and
skips the seventh — and because the skip is *positional, not by distance*,
the editor draws the **cycle index under every onset** so the designer can
see which hit is being skipped and drag the phase until it is the right one.
An `offgrid` cell offers one action: **"author to `t_s`"**, converting that
hit into a hand `lasers.step` at its raw time with `"onsets": "<lane>"`
declared — the declaration L7b needs to price it against its own lane's
histogram.

`size_follow` is a special row: not steps but
`{"follow": {"lane": "wub_lfo", "amp": 0.25}}`, drawn as the annex's own LFO
**rate segments** with their labels (`1/4T`, `1/8`, …) so *"the fan must
switch when the producer switches LFO rate"* becomes visible. Where the annex
publishes no LFO segment the row shows a gap and offers the documented
fallback (`grid: {"onsets": "wub"}`) — **never an invented rate**.

**Per-unit L/R** splits any lane into an `L` row and an `R` row, and the
editor enforces the trap at the split: a per-unit `x`/`angle` op is room
space **only under `unison`**, and the loader refuses it under any other
symmetry. Splitting `x` or `angle` under `mirror` is refused in place with
the measurement that caused the rule and the fix (use `split`, or one `both`
op and let the symmetry derive the pair). **Y is explicitly different** —
there is no `sym_pair_y`, so a per-unit `y` op is room space under every
symmetry, which is why `fan_bounce` is per-unit-expandable everywhere.

**`vary`** is a cycle strip above the stack: `[A][A][B][A]` with
`swap_units_every_bars` and `cycle_beats` beside it. Selecting `B` shows the
variant's overrides highlighted **field by field** against `A`, which is how
`_merge_lanes` actually works. `cycle_beats: 3` gets a live readout —
**"composite repeats every 12 beats"** — plus the reminder that it needs
`repeat > 1` to re-phase anything and is inert in onset mode.

### 6.5 Curves, and the drawn corridors

For `size`, `x`, `y` and `angle`, each lane toggles between STEP and CURVE
view. A curve is breakpoints; **the editor turns the curve into the cheapest
legal authored form, names which, and prints the event cost** before
committing: a `lasers.step` with `dur_ms` + `env`, a `ramp` / `ladder` /
`ramp_return` gesture, or a position lane's `0`–`f` string.

**The measured corridors are drawn, not validated after the fact** — each
curve lane paints its smooth band as a shaded region behind the curve, so an
illegal slope is something you can *see* you are drawing:

| lane | corridor | source |
|---|---|---|
| `y` | 0.5 usable … **1.0–2.0 smooth** bytes/frame over a 24-byte band | `y_step_ladder`, L18 |
| `angle` | 0.5 usable … **1.0–4.0 smooth** half-turns/bar @ 90 | `angle_sweep_ladder` |
| `x` | **≤ 0.6 span/beat** | `x_travel_max_span_per_beat` |
| `spin` | ≥ 0.15 | `spin_ladder` |
| `size` | no rate limit — the one truly continuous channel, and the workhorse | CH8 |

Two more obligations:

* **Print the event cost.** A sweep is ONE event (`RL-BRIEF §5.1`). That is
  what makes the dynamic-range direction authorable at all: a single
  **20.4-second** size envelope satisfies a `speech` section capped at 0.50
  laser events per bar while moving a byte every ten frames. The curve view
  prints `1 event · 817 byte changes`.
* **Show the extent cap under the curve.** On a `size` curve for a `tall`
  statement the cap line `worst_dev_size_cap(y, dev)` is drawn across the
  lane and the region above it is hatched. On an `angle` curve **the cap line
  moves with the curve** — precisely the L14 pump, animated at authoring time
  instead of measured at gate time.

The y control is a **24-step control, not a continuous slider**, with the
CH14 byte beside it. When a bounce is drawn, the app computes and displays
live: `amp_bytes = |y_statement − to| × 24`,
`D_frames = ((steps−1)/steps) × beats × (60/bpm) × 40`,
`rate = amp_bytes / D_frames` — PASS/FAIL against 0.5 … 2.0.

### 6.6 The gesture palette

The 19 macros from `docs/shows/_gestures.json`, as draggable objects,
**generated from that file** so a twentieth appears with no app change.
Organised by what they move: X (`wipe_through` `split` `stairs` `stairs_rt`
`cross` `uncross`) · Y (`flyover` `fan_bounce` `fan_bounce_x4`) · SIZE
(`rehit`) · COLOUR (`color_snap` `white_hit`) · GATE (`strobe_burst`
`black_stab` `solo`) · ANGLE (`angle_sweep`) · DRAW (`write_on`, disabled) ·
CONTROL (`canon` `freeze`).

A tile shows: name · the first sentence of the macro's own `doc` · its
`reads` with defaults · an **IMPACT** badge on `white_hit` / `cross` /
`rehit` · and the engine-generated mini animation (§5.2).

**Legality and cost are computed at the drop point**, per
`RD-laser-designer.md §7.4`: `white_hit`/`cross`/`rehit` auto-propose the
void and refuse without one; `strobe_burst` prices `ms` against the remaining
budget and caps at 8 Hz / ≤ 2 per bar / ≤ 0.5 s; `split` is greyed under any
symmetry but `unison` with `wipe_through` suggested; `stairs_rt` prints the
apex arithmetic `f = (n−2)/(n−1)`; `fan_bounce` runs the sizing calculator
live; `angle_sweep` draws the moving cap; `canon` prints the measured lag at
this tempo (325 ms for `1/8` at 90 BPM); `freeze` marks its window as
licensed darkness *for this passage* and says the wire harness will still
flag it; `write_on` is **disabled** with the unlock path.

**The anti-wallpaper check**: dropping a gesture kind onto a third
consecutive turnaround is refused by L7c inline, with the finding that
produced the law — *three of four v1 drops placed the same three gestures on
the same three sub-beats of the same three bars, each with the same sentence
in the WHY column.*

### 6.7 Audition on the rig

One mode in v1: **scene at the playhead** —
`POST /show/timecode/{song}/preview/{t}` through the running soundserver,
which dispatches every state cue up to `t` plus the one-shots within
`cfg.TIMECODE_PREVIEW_TOL_S`. It is the file's own truth, on the real rig,
from the one process that owns the socket. Refuses with a clear chip when
soundserver is not running.

**"Loop the clip on the rig" and "SHOW ON RIG" are not built** (§10.2). Both
need a new soundserver endpoint; that is an engine change with its own gate.
The seam is named so it stays cheap: `routes_rig.py` is the only place that
would grow, and it would grow one function.

### 6.8 The five-minute drop is the design's acceptance test

`RD-laser-designer.md §8` walks it end to end — select the drop with `D`,
pick a family no earlier drop wore, drag `white_hit` onto the transcribed
kick at 202.728 s (which drags 65 ms behind bar 76 and is authored to `t_s`
verbatim, with the void and the pre-impact statement authored automatically),
arm the `wub` lane on `size` and type `x96x9x.`, four gestures on the
turnarounds, symmetry `mirror → crossed → mirror → canon 1/8`, watch the
contrast bar and the escalation ladder, `Ctrl-S`. **Under five minutes, and
`laws` READY with 0 failed.** That is test 1 in §9.5.

### 6.9 The ILDA seam — eight things that must not be hard-coded

Cheap now, expensive later. Binding on the builders:

1. **No constant in the UI** — everything from the fixture profile (§2.4.5).
2. **The `pattern` lane stays a TOKEN lane** whose values are opaque names
   resolved by the backend.
3. **Glyph source and transform chain stay separate modules.**
4. **The safety overlay is a QUERY, never a rule** — the UI asks
   `preview_state()` / `preview_extent()` and never computes a cap.
5. **The law meters are served, never mirrored.**
6. **A cue owns 0..1 dimensions and names, never bytes.**
7. **`unit` must be able to become a SET** — the sidecar and the edit
   operations carry `"unit": ["L"]` internally and the writer emits today's
   `both`/`L`/`R`/`alt` vocabulary. This is the one place today's grammar
   would actually bite.
8. **One transport owner per fixture, enforced in the app** — today
   soundserver on universe 0.

---

## 7. AUDIO

### 7.1 Import, and the pipeline gates

Drag a WAV onto the window and it POSTs into `music/`. The browser cannot
browse disk, **and must not** — the pipeline requires the WAV to be in
`music/` and indexed by `songbrain.build_db`, so a native "open anywhere"
dialog would invite the exact mistake `CHOREO_PROCESS §1.2` warns about.

On import, in order, each a visible gate:

1. show the **published title, the published duration and the WAV's own
   length side by side** and make the human confirm the master (§1.1);
2. run `python -m songbrain.build_db --check`; if the file is absent, a red
   banner and a one-click `build_db` — **a song absent from the index is not
   poorly recognised, it is absent, and not one authored cue can fire**;
3. require `docs/shows/<song>_timeline.json`. **No annex, no timeline.** The
   app opens the ANNEX stage instead, read-only in v1 (§10.2), pointing at
   `CHOREO_PROCESS §1.3`;
4. offer to run `tools/transcribe_lanes.py`; the drop tools stay locked until
   the operator ticks **"I listened to `logs/gate/lanes_<tag>_click.wav`"** —
   the one stage where a human ear is the gate.

`transcribe_lanes.py` is per-song hardcoded (`SONGS` dict, `--song
choices=`). **RULING:** LIGHTDESK generates the proposed `SONGS` entry and
writes it to `docs/design/patches/transcribe_<key>.py.txt` with the command
to apply it; a human reviews and edits `tools/transcribe_lanes.py`. The app
never edits that file. Growing `--config <json>` is the better permanent fix
and belongs in a separate change (§10.2).

### 7.2 Decode

Only the **mix** is decoded into an `AudioBuffer` for playback. A 268 s
44.1 kHz stereo WAV is ~47 MB on disk and ~95 MB as Float32 in the tab —
acceptable for one song, one at a time. Per-stem *playback* is out of scope
for v1 (four decoded stems would be ~380 MB); if it is ever wanted, playback
moves to a Python `sounddevice` engine with the browser as a pure view.

### 7.3 The waveform — overview + detail, and the band colouring

**Two waveforms, always**: a whole-track overview with a position marker (you
click it to jump; it is what finds transitions) and a zoomed detail waveform
with the playhead. That pair is the only known solution to "whole song and
25 ms at once", and every DAW, DJ tool and CuePoints ships a version of it.

Server-side, once per song, `lightdesk/engine/audio.py` builds an **8-level
min/max peak pyramid** (finest bin 64 samples ≈ 1.45 ms, coarsest 8192) for
the mix and each stem, cached as an `.npz` beside the stems in
`logs/cache/stems/<tag>/peaks.npz`. The client fetches the level matching its
zoom. The waveform is drawn onto a **backing canvas when the view range
changes, never per frame**; the playhead is a single line on a separate
overlay canvas.

**Band colouring: do NOT use Serato's crossovers.** Colour by the bands the
*law* measures — kick 30–110 Hz, snare 180–450 Hz + 2–8 kHz, and the wub
band roles `tools/transcribe_lanes.py` publishes. The colour on screen must
be the band the metric counts, or the picture teaches the wrong lesson. Lane
colours and waveform colours are the same colours, so a designer sees the low
band spike and the kick lane tick in one glance:
`kick` amber `#ffb84d` · `snare` phosphor `#2dff7f` · `wub` red `#ff3344` ·
`vocal` cyan `#5ce0ff` · `lead` bright `#b8ffd0`.

### 7.4 Stem lanes — OPTIONAL, from the existing cache

Four toggleable lanes — drums / bass / vocals / other — one colour each,
drawn from their own peak pyramids. This is djay's per-stem layout; the
objection every DJ tool raises (five stems × four decks = twenty waveforms)
evaporates because **this app has one deck**.

The stems already exist:
`logs/cache/stems/<tag>/{bass,drums,other,vocals}.npy`, mono float32 at
44.1 kHz, produced by `transcribe_lanes.py` (htdemucs, 2–4 minutes of CPU per
song, cached for all six shipped songs). **Memmap them; never decode them in
the browser. No second separator, ever** — a second separator is a second
truth.

**Known separation failures must not be papered over.** Each annex records
them in `analysis.*_caveat`: htdemucs cannot separate INZO's dry spoken-word
intro (the mix is used there), it routes riddim bass to the wrong stem on
some tracks, and its `bass` stem is empty inside some drops. The lane header
shows the caveat.

### 7.5 The grid — read-only, with its provenance

`grid` comes from the show header, which comes verbatim from the annex's
`bpm` block. Bar numbers on the ruler, `beat16` ticks at the current snap
subdivision, **red downbeat** and white beats (rekordbox's convention).
Hovering prints the provenance. **There is no grid editor and no tempo
detection** (§4.3.7). If the grid is wrong, the annex is wrong, and the annex
is fixed by the process in `CHOREO_PROCESS §1.3` — with two independent
methods and a written `grid_evidence` entry — not by dragging a line.

### 7.6 Markers and sections

* **Sections** come from the show header's `sections[]`, drawn as typed,
  coloured regions on the overview and as boundaries on the ruler. They are
  editable (kind, rank, from, to, name) because they are show-file data. A
  section edit re-runs the laws immediately, because **sections are the
  metering buckets** — every density floor, anti-periodicity window,
  escalation score and L17 contrast row is per section, and a wrong `kind` is
  worse than no section. The annex's `lanes.coverage` rows are shown beside
  the editor as the proposal source. (Note: not every shipped annex carries a
  top-level `sections` key — Overthinker's does not — so `coverage` is the
  reliable proposal source and its absence must not be an error.)
* **Landmarks** come from the annex, read-only, each drawn **with its ± as a
  bracket** and its confidence as opacity. The tolerance is part of the datum.
* **Anchors** (`hard_lock.anchors`) get their own glyph and show
  `precompute`'s measured skew, plus the AMBIGUOUS and UNCALIBRATED flags. An
  anchor desert is then *visible as a gap* rather than discovered as a 110 s
  stalled lock.
* **L16 keepers are locked** — pinned with a lock badge, movable only within
  ±10 ms, showing the byte diff at each keeper against the last saved
  version.

### 7.7 The hook to `tools/transcribe_lanes.py`

The app **runs it as a subprocess** with `--song <key>` and streams its
output into a log panel; it never imports the detector and never forks it. On
completion it re-reads `<song>_timeline.json`, rebuilds the onset ribbons and
offers to play `logs/gate/lanes_<tag>_click.wav`. The annex's
`landmark_checks` rows are surfaced as a PASS/FAIL panel — **the annex always
wins** over the transcription.

---

## 8. MILESTONES

### 8.1 M1 — the walking skeleton (THIS build)

Realistic scope: the desk opens a real show, edits it safely, plays it
against the music, shows the laws live and the laser pair exactly, and writes
a file the engine runs. No wire render, no room view, no curve view.

**Deliverables**

1. `lightdesk/` package per §2.3 with `python -m lightdesk` serving 8766;
   `cfg.LIGHTDESK_PORT` / `LIGHTDESK_HOST` added to `config.py`.
2. `engine/catalog.py` + `engine/profile.py` + the `GET /catalog/*` and
   `GET /profile/fixture` routes, enumerated at runtime (§5.1, §2.4.5).
3. `engine/showio.py`: byte-stable open/save, sha, draft ↔ publish with the
   `expand` → `precompute` → `laws` gate, and the unified diff view.
4. `model/project.py` + `model/sidecar.py` + `model/edits.py` with the
   operation set in R14, undo, and the crash journal.
5. Timeline: overview, ruler with grid/sections/landmarks/anchors, detail
   waveform from the server-built peak pyramid with band colouring, the five
   onset ribbons with `lvl` height and `conf` opacity and the
   answered/unanswered overlay, track headers, SOURCE cue lanes for all nine
   tracks.
6. Transport: Web Audio clock, play/pause/seek/silent-scrub/loop-region/
   frame-step, per-surface lead applied in the view, the SOUND/WIRE toggle,
   the preview-offset slider.
7. Inspector typed per `(track, action)` from `tc.TRACK_ACTIONS`.
8. The **law rail**: all 60 rows live on a 250 ms debounce, click-to-select,
   the known-explained annotations, the contrast HUD, the strobe budget bar,
   the bed bar, and the five header chips (§4.5.5).
9. The **beam-space canvas** at fidelity 1: Y band, marked-floor hatch, both
   units in room space with the mirror flag, authored-vs-rendered outlines
   from `preview_extent()`, the CH1–CH16 byte strip, the refusal banner.
10. The **shape browser** with `dmx/laser_preview.json` (all 85 recipes) and
    the chop filter; the **gesture palette** with `reads`-generated
    inspectors. Both read live from the bench table and `_gestures.json`.
11. The pipeline gates on import (§7.1) and the rig-audition proxy (§6.7).
12. `git add -f` the three wire-harness files (§2.4.3).
13. The four test scripts and `scripts/check_lightdesk.py` (§9).

**Acceptance criteria — every one testable**

| # | criterion | how it is tested |
|---|---|---|
| A1 | Open `inzo_overthinker.timecode.json`, save with no edit → **zero-byte diff** | `test_lightdesk_io` group 1 |
| A2 | Open it, change one `lasers.state` `size`, save → the diff is **exactly that value's lines**, and `expand` differs in exactly the corresponding events | `test_lightdesk_io` group 1 |
| A3 | All six shipped shows open, and their law reports match `python -m show.timecode laws` row for row on `(law, name, ok)` | `test_lightdesk_io` group 2 |
| A4 | Every catalog endpoint's contents equal the live engine's enumeration, including the 84/1 verified split and the 19 gestures | `test_lightdesk_catalog` |
| A5 | Every edit operation, applied to every shipped show, produces a document that `tc.load_show()` accepts | `test_lightdesk_edits` |
| A6 | An operation that would produce an illegal document leaves the document **unchanged** and returns the loader's own message | `test_lightdesk_edits` |
| A7 | `check_lightdesk.py` exits 0: no orphan ids, no unstyled classes, no duplicate declarations, and **no forbidden numeric literal in `web/js/`** | `scripts/check_lightdesk.py` |
| A8 | Saving while drafting always writes `_<song>.timecode.json`; PUBLISH refuses on any of expand/precompute/laws failing | `test_lightdesk_io` group 3 |
| A9 | `save_raw` refuses a document with `allow_unverified: true` | `test_lightdesk_io` group 3 |
| A10 | A laser statement at `size 1.0, y 0.60` on a `tall` shape reports rendered 0.29 beside authored 1.00, flagged amber, before any save | `test_lightdesk_render` group 5 |
| A11 | The app starts, and stays usable, with soundserver down and with `wire_drive.py` absent | `test_lightdesk_io` group 4 |

### 8.2 M2 — the render, the room, and the clip editor

1. **The render service.** `engine/render.py`: `wire_drive.render()` +
   `eval_show.SurfaceRig`'s LED/triangle pixels stepped off the same Director
   frames, `reset_room_state()` before every render, cached by show sha, one
   `FramePack` per 8 s region (struct-of-arrays, deflate, ~0.75 MB
   compressed for a whole 4½-minute show; ceiling downsampled 8×20, triangle
   78 bins, **`max` not `mean` as the reducer** so a one-frame strobe pop is
   not averaged away). DMX layers shipped eagerly on load; LED layers
   streamed by region, playhead-first. A "pixel truth" button serves one
   region at full resolution.
2. **Checkpoint-and-resume** per `RD-architecture.md §4.3–4.4`, with the
   per-session **byte-identity self-test** and the fallback to prefix replay
   on divergence, and the STALE honesty rule (§4.2.9).
3. **The WIRE rows** on every track, from `wire.dispatches` and the frame
   diff, toggled by `W`.
4. **Room view level 1** — plan + elevation, exact, with the forbidden tilt
   band hatched and the ceiling-orientation flip.
5. **The full lane stack and curve view** (§6.4, §6.5) with the drawn
   corridors, the cost readout, the moving extent cap, onset mode with the
   cycle index, `size_follow` rate segments, `vary` with field-by-field
   diffing, and all eleven inline refusals (§4.5.6).
6. **Stem lanes** (§7.4), presets (§5.4), favourites, the escalation ladder
   and the three-rates strip.

**Acceptance criteria**

| # | criterion |
|---|---|
| B1 | Two renders of one show are byte-identical (`wire.wire_sha()`), asserted on every cold load |
| B2 | Restore a checkpoint at *t* and render a 16 s region → **byte-identical** to the straight-through render on laser bytes, mover dimmer/pan/tilt and ceiling gain, at *t* = 16 / 64 / 120 / 184 / 240 s |
| B3 | On self-test divergence the app falls back to prefix replay **and says so in the status bar** |
| B4 | A laser event authored at *t* appears in the room view at *t*, not at *t* − 0.075 |
| B5 | Every one of the eleven refusals in §4.5.6 fires at the point of the gesture, names its number, and offers its documented fallback |
| B6 | A step string edited in the grid and in the text field produce the identical `params.lanes.<lane>.steps` value |
| B7 | Editing a preset offers to update the N cues that reference it, with a diff, and touches nothing else |

### 8.3 M3 — the payoff and the exports

1. **Room view level 2** — WebGL beams in haze.
2. **`_build_<song>.py` emission** beside the JSON, so the repo keeps its
   convention and an agent can diff a show's logic in review.
3. **Recipes** (§3.6): record, re-run with a diff, DIVERGED marking.
4. **The annex editor** — sections, landmarks with `precision_ms` and
   `confidence`, `fingerprint_landmarks` proved by `precompute`'s measured
   rival (dropping any above 0.84), and the `<song>_evidence.md` scaffold
   with the songbrain override table.
5. **Shape photos** — the `logs/bench/shapes/` slot wired into the browser.
6. **Critic bundle export** in one click (file + expanded + lanes + bench +
   calibration).
7. **Tap-to-place** against playback, quantised to the nearest onset; the
   APC mini mk2 as a tapping and lane-focus surface via the existing `apc/`
   package.
8. **Set list / multi-song library view.**

**Acceptance criteria**

| # | criterion |
|---|---|
| C1 | The emitted `_build_<song>.py`, run with `.venv\Scripts\python.exe`, produces a **byte-identical** show file |
| C2 | Re-running a recipe against unchanged inputs produces a **zero-line diff** |
| C3 | The level-2 room view and the level-1 view agree on every mover's pan/tilt/dimmer and both lasers' lit state at 20 sampled instants |
| C4 | The critic bundle contains every input `CHOREO_PROCESS §1.8` names |

---

## 9. VERIFICATION

House doctrine: **plain stdlib scripts with `main() -> int`, groups, and
"ALL GREEN"** — the same shape as `tests/test_timecode.py`,
`tests/test_timeline.py` and `tests/test_wire_log.py`. No pytest, no sockets,
no realtime sleeps. A GUI does not exempt anything from this; it moves the
assertions to the seams.

### 9.1 `tests/test_lightdesk_io.py` — the document

| group | asserts |
|---|---|
| 1 **round trip** | all six shipped shows: open → save → **byte-identical**. Then the one-value edit (R16): the unified diff is exactly the expected lines and the expansion differs in exactly the corresponding events |
| 2 **parity with the CLI** | for each shipped show, the app's law report equals `check_laws()` row for row on `(law, name, ok)`, and its warning list equals `validate_file()`'s |
| 3 **the gates** | draft naming; PUBLISH refuses when any of expand/precompute/laws fails; `allow_unverified: true` is refused on save; a show with no content key cannot publish |
| 4 **degradation** | the app object constructs with soundserver down, with `wire_drive` absent, with no sidecar, with no annex, and with a sidecar whose `show_sha` does not match (drift report, entries dropped, nothing guessed) |
| 5 **the sidecar** | uid resolution by index and by content key; a round trip of the sidecar itself; view state never leaks into the show file |

`tests/test_lightdesk_edits.py` is the same doctrine over `model/edits.py`:
every operation applied to every shipped show still loads; an illegal
operation leaves the document byte-identical and returns the loader's own
message; undo of every operation restores the document byte-identically;
`lane.set_steps` round-trips through `tc.parse_steps()`.

### 9.2 `scripts/check_lightdesk.py` — the structural front-end check

The direct sibling of `scripts/check_dashboard.py`, same doctrine and same
justification: the front end is hand-written HTML/CSS/JS with no build step
and no test that opens it, so the class of bug it is exposed to is not a
logic bug, it is a **wiring** bug — a script reaching for an element the
markup no longer has, a class the script writes that the stylesheet never
styles, a property declared twice because two states were copy-pasted. Every
one is silent in the browser.

Checks, exit 0 clean / 1 findings:

1. `index.html` parses, the tag tree balances, ids are unique.
2. Every `getElementById` / `querySelector('#…')` in `web/js/` resolves to an
   id in the markup, and every id in the markup is referenced or is in a
   declared allowlist.
3. Every class written by JS (`classList.add/toggle`, `className =`) is
   styled somewhere in `css/lightdesk.css`.
4. No duplicate property declarations inside one CSS rule.
5. Every `import` in `web/js/` resolves to a file that exists.
6. **The `:root` block matches `dashboard/index.html`'s** on the seven shared
   custom properties — the colour law is an assertion, not a habit.
7. **R9: no forbidden numeric literal in `web/js/`** — the profile constants
   in §2.4.5 (40, 100, 0.025, 150, 8, 32, 235, 192, 220, 0.6, 1.986, 0.502,
   …) may not appear as literals. This is the mechanised version of
   `RD-laser-designer.md §10` test 3.
8. Every key the front end reads out of an API response is a key the backend
   route actually emits (a static scan of `api.js` against the route
   modules' response models).

### 9.3 `tests/test_lightdesk_catalog.py` — the library cannot drift

Asserts each catalog endpoint's payload against a fresh in-process
enumeration: 85 shapes with 84 live-verified and `pose127` refused; the
`tall` 62 / `line` 11 / `fanlike` 11 / `dot` 1 safety split **and** the
`fanlike` 73 / `line` 11 / `dot` 1 chop-family split, separately (this is the
§0.5 ruling made a test); 18 colours with 5 refused; 14 capabilities with
`draw_band1`/`draw_band2` refused; 19 gestures whose `reads` equals
`defaults.keys()`; 18 mover programs + 8 scenes + 8 poses; 10 LED programs;
7 looks; 11 palettes; the 7 `LASER_MOMENT_NAMES`; and that the six dead
moment names are **absent** from every offered list.

It also asserts `dmx/laser_preview.json` covers all 85 selects, that every
recipe names one of the nine generators, and that no recipe's `flat` hint is
used as a safety class.

### 9.4 `tests/test_lightdesk_render.py` — render parity

The test that makes the preview trustworthy, and the one that would have
caught both historical failures.

| group | asserts |
|---|---|
| 1 **fidelity 1 is exact** | for 200 sampled instants across a shipped show, the bytes the beam-space canvas would draw — built from `LaserSchedule.state_at()` + `preview_state()` through the same `ZQ03251Laser` sequence `show.timecode._RenderProbe._apply` uses — equal `wire.las` at the corresponding wire frame, **allowing the 75 ms schedule lead and ±1 frame**. This is `RD-laser-designer.md §10` test 5, mechanised |
| 2 **the lead is applied once, in the view** | an event authored at *t* is found in `wire.las` at *t* − 0.075 ± 1 frame, and the view's own index function maps it back to *t*. A regression here is the "designer fixes a timing that was already correct" failure |
| 3 **determinism** | two `render()` passes of one show have equal `wire_sha()`; `reset_room_state()` is called between them, and omitting it is asserted to *change* the result, so the test proves the reset matters |
| 4 **checkpoint identity** (M2) | restore + region render is byte-identical to straight-through on lasers, mover dimmer/pan/tilt and ceiling gain, at five instants |
| 5 **the extent overlay is the law** | for 50 enumerated `(size, y, angle, group, sel, spin)` tuples, the app's authored-vs-rendered pair equals `dmx.laser.preview_extent()` exactly, and its amber threshold equals `cfg.TIMECODE_LAW_EXTENT_TOL` |

Groups 1–3 skip with a printed SKIP line when `wire_drive` is unavailable
(§2.4.3); groups 4–5 always run.

### 9.5 The manual acceptance tests

Not everything a GUI must do is machine-assertable. These are run by hand and
recorded in the build's own notes:

1. **The five-minute drop** (§6.8) — under five minutes, `laws` READY.
2. **The pipeline is not bypassed** — open a song with no annex, or with
   un-listened lanes: the app opens the ANNEX stage, not the timeline, and
   the drop tools stay locked.
3. **Honesty** — every shape glyph that is not a photo carries `APPROX`, and
   its frame style matches its `desc_source`.
4. **Nothing is armed by accident** — every save while drafting writes
   `_<song>.timecode.json`.
5. **The chop filter offers 71 targets from `fan`**, not 9 (§0.5).

### 9.6 What the app's verification does NOT do

It does not certify a show. `python -m show.timecode laws` is the file,
`logs/gate/wire_harness/wire_gate.py` is the render, and
`logs/gate/gate9_harness/run_real9.sh` is the room. The app prints those
commands (R8) and shows the last wire result **with its date and a staleness
warning**. Two adversarial critics have returned NOT READY on shows whose law
table said READY.

---

## 10. RISKS, AND WHAT IS OUT OF SCOPE

### 10.1 Risks

| risk | severity | mitigation |
|---|---|---|
| **`wire_drive.py` is untracked** and `logs/` is gitignored, so the preview renderer exists on exactly one machine | **high** | §2.4.3: `git add -f` the three harness files in M1; one import site; loud degradation to fidelity 1 if absent |
| **The preview looks right and the room does not** — this project's historical failure mode, twice (`SurfaceRig` reading `frame.laser_cue` instead of the override; a gate that certified an 88 s held line as healthy) | **high** | The app draws only bytes produced by the real Director + real `DMXShow._frame` + real `blit()`, off the universe buffers. §9.4 group 1 asserts fidelity 1 against the wire. R8: the app's verdict is never READY |
| **Per-surface lead applied wrongly** → the designer "fixes" a timing that was already correct and compensates in the file | **high** — `AUTHORING.md` forbids exactly this | One line, per surface, in the view only (§4.2.10). No compensation control exists. §9.4 group 2 |
| **A published show with a stale `.anchors.npz`** → the show never locks and nothing fires, invisibly | **high** | PUBLISH is a button that runs expand → precompute → laws and refuses to rename on any failure (R1). Drafts keep the `_` and can never arm |
| **A GUI makes it easy to bypass the pipeline** — skip the annex, skip transcription, trust the untrusted songbrain artifact | **high** | §7.1's gates. No annex, no timeline. No index, no publish. No listened click WAV, no drop tools |
| **The step-string grammar gets hidden behind widgets** and the app becomes a layer of mystery over the file | medium | §6.4: the grid and the string are one value, edited from either side, always visible |
| **The checkpoint mechanism breaks on an engine change** (a new lock, socket or memoised global makes deepcopy fail, or worse, succeed while diverging) | **high in M2** | The per-session byte-identity self-test on every cold load (~0.9 s); fall back to prefix replay and say so. Never assume |
| **The shape glyphs are the app's one unverified layer** — 77 of 85 descs were inferred from the shape's own name | medium | Two frame styles, the `APPROX` badge, the dashed placeholder for anything unmapped, and a data file a bench night corrects in one line. The size/position/extent around the glyph stay exact |
| **The sidecar drifts** from a show file edited by hand or by a builder between sessions | medium | §3.3: resolve by index when the sha matches, by content key otherwise, **drop and report** anything else. The sidecar is advisory in full |
| **RAM** — a decoded 268 s mix (~95 MB) + frame packs (~9 MB) + up to 16 checkpoints (~64 MB) | medium | One song open at a time; downsampled LED by default; sliding checkpoint window evicted by distance from the playhead |
| **L5 vs L7b are arithmetically unsatisfiable together** on dense music (a 66 % modal gap is a proven lower bound on one drop's onsets) | low | Not the app's to solve. §4.5.3 marks the known-explained rows "known, not yours" so nobody chases a harness artefact |
| `CEILING_DEPTH.booth_at_strip0` and `row_flip` are **unverified on the rig** | low, but it will mislead | The room view says which end it believes is the booth and makes it a one-click flip, labelled unverified |
| **`transcribe_lanes.py` is per-song hardcoded** | low | §7.1: the app writes a reviewable patch and never edits the tool |

### 10.2 Explicitly OUT of scope for v1

| out | why, and what it would take |
|---|---|
| **Art-Net output from LIGHTDESK, in any form** | §0.2. Permanently out, not deferred. One sender per universe |
| **SHOW ON RIG (a raw shape/statement to the fixtures)** and **loop-the-clip on the rig** | needs a new soundserver endpoint (`POST /laser/preview/state`) — an engine change with its own gate. §6.7 keeps the seam to one function |
| **Editing the annex** (`<song>_timeline.json`) | read-only in v1. The annex is normative and every number in it needs two independent methods and a `grid_evidence` entry; an editor that makes it easy to write one lightly is worse than no editor. M3 |
| **`_build_<song>.py` emission** | M3. The show file is the document (§0.1); the builder is an export |
| **Recipes / parametric regeneration** | M3 (§3.6) |
| **3D, volumetric scattering, gobo imagery, shadows, textured surfaces, camera moves, video export** | answers none of the four questions the app has to answer. Level 2 (M3) is the ceiling |
| **A patch editor / GDTF import / fixture library** | the rig is fixed and `dmx/fixtures.py` is its truth |
| **Per-stem playback** (independent mute/solo of four stems in sync) | ~380 MB of Float32 in the tab. Would require moving playback to a Python `sounddevice` engine. Stem *waveforms* are in scope and need none of it |
| **A second stem separator, a second onset detector, a tempo detector, a beat-grid editor** | each is a second truth |
| **Vector / ILDA frame editor, text, logos, animation clipart, imported content libraries** | CH4 ≥ 192 is contract-banned; this fixture draws from a wheel, not a buffer |
| **`allow_unverified` in the UI** | it is an ERROR on a gate run, and a button for it would be pressed |
| **Multi-song set lists, cloud / collaborative editing, a room camera track** | git is the collaboration layer and the show file is text. M3 at the earliest |
| **Live tap-to-place / MIDI surface** | M3. `apc/` already exists and the seam is clean |
| **Any change to `soundserver.py`, `show/`, `dmx/`, `effects/`, `tools/` or `eval_show.py`** | R4. If a feature needs one, it is a separate change with its own gate |

---

*Written 2026-08-22 against commit `d9cfdb1`. The round-trip identity in
§3.1 was measured on all six shipped shows; the 0.081 s / 0.078 s / 60-row
figures in §4.5.1 were measured on `inzo_overthinker.timecode.json` with
`.venv\Scripts\python.exe`. Every other number is cited to the file that owns
it. Where one of them disagrees with a fresh measurement, the measurement
wins.*
