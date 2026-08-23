# RD-architecture.md — the show designer: stack decision + preview renderer

**Audience:** the agent who builds the app, and the user who has to trust what
it shows. **Status:** design decision + measured budget. Not a contract —
`TIMECODE.md` is the contract, `docs/shows/AUTHORING.md` the grammar,
`docs/shows/CHOREO_PROCESS.md` the pipeline this app has to make *easy* rather
than *optional*.

**Every number in §4 and §7 was measured on this tree**, on the real
`INZO - Overthinker` show (268.0 s, 725 source cues → 1386 expanded events,
10 720 DMX frames), with the real Director and the real `DMXShow`. The probe
scripts live in **`docs/design/probes/`** (see its README) and are named where
each number appears, so the next agent can re-run every claim:

```
.venv\Scripts\python.exe docs\design\probes\rd_ckpt3.py    :: the identity claim
.venv\Scripts\python.exe docs\design\probes\rd_edit.py     :: the edit-loop claim
.venv\Scripts\python.exe docs\design\probes\rd_timing.py   :: render + CLI cost
.venv\Scripts\python.exe docs\design\probes\rd_wire.py     :: the frame-pack budget
.venv\Scripts\python.exe docs\design\probes\rd_mem.py      :: checkpoint size
```

---

## 0. WHAT THE APP IS, AND THE ONE THING IT MAY NOT DO

The product, in the user's words: import a WAV, see it on a timeline with
(optionally stem-split) waveforms, bring in fixtures like tracks in a DAW,
press play and watch the music and the lights together, pick from a library of
effects per fixture, and design laser patterns and animation intuitively.

The constraint that decides the architecture: **the output is
`docs/shows/<song>.timecode.json`, `authority: "exclusive"`, which the SHIPPED
engine runs unmodified** — validated by `python -m show.timecode
validate|expand|precompute|laws`, played by the Director's `TimecodePlayer`
through the real fixtures. This is an authoring front end for a shipped engine.

Three consequences, and they are not negotiable:

1. **The app never becomes a second renderer.** Every pixel it draws is
   derived from bytes produced by the real `Director` + real `DMXShow` +
   real `ZQ03251Laser.blit()`. `logs/gate/wire_harness/wire_drive.py` already
   proves this is possible offline; §4 reuses it verbatim. The moment the
   preview computes a laser position itself, it becomes the thing
   `eval_show.SurfaceRig` used to be before RL-diagnosis root cause #4 — a
   plausible copy that had drifted from the wire, which certified an
   `ambient_lines` line held **88 s across two drops** as healthy.
2. **The app never writes past the gate.** No `allow_unverified: true`, no
   unverified bench byte, no CH16 draw lane while `draw_verified` is false. The
   library is generated FROM `dmx/laser_bench.json` + `config.LASER_PATTERN_TAGS`
   at startup, so a bench session that unlocks a byte unlocks it in the UI with
   no code change — which is the existing doctrine ("unlocking a byte after a
   bench session is a DATA edit, never a code change").
3. **The app does not replace the builder discipline, it *is* the builder.**
   §3 explains how.

---

## 1. THE STACK DECISION

### 1.1 Recommendation

> **A local web app: a Python/FastAPI backend that imports the engine
> in-process, plus a hand-written HTML + Canvas2D/WebGL front end, launched
> with `.venv\Scripts\python.exe -m designer` on its own port (8766), in its
> own process, alongside — never inside — `soundserver.py`.**

Audio playback and the master clock are the browser's Web Audio API. The
waveform, the timeline and the room view are canvas. Everything that must be
*true* — expansion, validation, the law table, the render, the extent maths —
is a direct Python call into the shipped modules.

### 1.2 The honest comparison

The deciding question is not "which UI toolkit is nicer". It is: **the app must
call `show.timecode`, `show.director.Director`, `dmx.show.DMXShow`,
`dmx.laser`, `dmx.fixtures` and `eval_show` directly**, and it must hold a
sample-accurate audio clock that a 40 Hz light preview can be slaved to. Those
two requirements do most of the work.

| | local web app (**recommended**) | PyQt/PySide desktop | Tauri / Electron | extend `dashboard/index.html` |
|---|---|---|---|---|
| **Calls the engine directly** | yes — the server *is* Python, `import show.timecode` | yes — the app *is* Python | **no** — needs a Python sidecar *and* an IPC layer, so you write the FastAPI server anyway and then pay for a desktop shell on top | yes |
| **Sample-accurate audio clock** | **yes** — `AudioContext.currentTime` is driven by the audio hardware; the frame index is recomputed from it every rAF, so drift is structurally impossible (§6) | weakest point. `QMediaPlayer.position()` updates on a coarse timer (tens of ms) and is backend-dependent; you end up bolting `sounddevice` + a callback clock on anyway, i.e. re-implementing what Web Audio gives free | same as web app (it is a browser) | same as web app |
| **Waveform / timeline rendering** | canvas + a precomputed peak pyramid; enormous prior art (every web DAW); Serato-style multicolour stems is a blend of 4 pyramids | QPainter works but you write the peak pyramid, the zoom LOD, the scroll and the hit-testing from scratch | same as web app | same as web app |
| **Room view** | Canvas2D for the plan/elevation, WebGL for the 2.5D beams-in-haze pass (§5) | QOpenGLWidget — capable, but a much smaller pool of examples and a much worse iteration loop | same as web app | same as web app |
| **File dialogs / local disk** | the browser cannot browse disk — **and does not need to**: this is a repo tool. The server enumerates `music/*.wav`, `docs/shows/*.timecode.json`, `logs/cache/stems/*`. Drag-drop a WAV and it POSTs into `music/`. The pipeline requires the WAV to land in `music/` and be indexed by `songbrain.build_db` regardless, so a native "open anywhere" dialog would invite the exact mistake CHOREO_PROCESS §1.2 warns about | native dialogs, which lets a user open a WAV from anywhere — a *liability* here, not a feature | native dialogs via the shell | same as web app |
| **Packaging / startup** | none. One command, opens a tab. Same venv as everything else the user runs | none if run from source (same venv); real packaging is a project | a Rust/Node toolchain the repo does not have and no agent here maintains | none |
| **Coexists with soundserver** | separate process, separate port, zero shared state (§2) | same | same | **no — this is the disqualifier** (§1.3) |
| **Maintainable by agents** | the whole app is greppable text; the frame stream is a plain HTTP endpoint, so a headless probe script can assert on preview truth exactly like `logs/gate/wire_harness/*.py` already do | UI only testable by driving Qt; the repo's entire measurement culture is "write a probe script and print the number", which a Qt UI resists | worst — two languages, two build systems | n/a |
| **Hardware controller (APC mini mk2)** | `apc/` is a Python package with a clean six-method MIDI seam — the designer imports it directly, same as soundserver does | same | sidecar again | same |

### 1.3 Why not extend the existing dashboard

`dashboard/index.html` is 4 842 lines of hand-written HTML/CSS/JS served by
`soundserver.py` at `DASHBOARD_PORT = 8765`. Extending it would mean the
designer only runs when soundserver runs — and soundserver is the thing that
**owns the Art-Net socket and the audio input device**. You would be forced to
either (a) design only while the live show engine is up and outputting, or
(b) build a mode where soundserver is up but inert, which is a new state in a
shipped, gated system whose whole safety story is that authority is
unambiguous. Neither is acceptable. The designer must be usable on a laptop
with no rig attached, and soundserver must not have to change at all.

What the dashboard *should* contribute is its **house style** — the CRT
phosphor palette (`--phosphor #2dff7f`, `--amber #ffb84d`, `--cyan #5ce0ff`
reserved for the laser layer, `--red #ff3344`), VT323 + JetBrains Mono, scan
lines. Lift the `:root` block verbatim. The designer should look like it
belongs to the same rig, and the colour convention (cyan = lasers, amber =
movers) is already meaningful to the user.

### 1.4 Why not PyQt/PySide — the honest version

PySide is the only real competitor, because it is also Python-hosted and
therefore also gets direct engine calls. It loses on three specific things,
in descending order of importance:

1. **The clock.** The app's core promise is "press play and see the lights
   land on the notes". The craft it must display is a **4-frame white hit
   (100 ms)**, a **150 ms chop floor** and a ±83 ms onset-answer law. A media
   backend whose reported position is quantised to a 30–50 ms tick eats a
   third of a chop before the designer sees anything. Web Audio's clock is the
   audio device's own sample counter.
2. **Iteration cost for the two hardest views.** The stem waveform and the
   beams-in-haze room view are both "well-trodden in the browser, bespoke in
   Qt".
3. **Testability by agents.** This repo's method is a probe script that prints
   a number. `GET /frames?t0=180&t1=196` returning a binary pack is trivially
   assertable from Python; a QOpenGLWidget is not.

PySide wins on exactly one thing that matters, and it is worth naming: **a
browser tab is a bad host for live DMX output**, because tab throttling,
suspension and the user closing it are all normal browser events. §7 answers
this by keeping the live-output loop entirely in the Python process, with the
browser as a transport-control surface only. If that answer ever fails, the
argument for PySide gets a lot stronger.

### 1.5 What would change my mind

- **Sample-accurate 4-stem playback becomes a requirement** (independent
  mute/solo of bass/drums/other/vocals, in sync). Four decoded stems of a
  268 s track is ~380 MB of Float32 in the tab. If the user wants that, move
  playback to a Python `sounddevice` engine and keep the browser as a pure
  view, with the clock pushed over WebSocket plus a drift-corrected offset.
  (Stem *waveforms* do not need this — they are drawn from precomputed peak
  pyramids, §7.4.)
- **The designer becomes the live console at the gig** — i.e. the user wants
  to run the show from this app with the rig attached, not just preview it.
  Then the output loop is safety-critical and must not live behind a browser
  tab's lifecycle. Build it as a Python service with the browser as a client
  that can die without consequence (which §7 already does), or move to PySide.
- **The checkpoint mechanism (§4.3) stops being byte-identical** after an
  engine change and cannot be repaired. Then incremental render dies, the edit
  loop goes from 0.9 s to 9 s, and the app needs a different interaction model
  (batch preview rather than live scrub) — which changes the front-end
  requirements enough to re-open the question.
- **The user wants this to run on a tablet at the booth.** A local web app
  already wins harder there; nothing changes except that it stops being close.

---

## 2. PROCESS TOPOLOGY, AND COEXISTING WITH SOUNDSERVER

```
.venv\Scripts\python.exe -m designer            # opens http://127.0.0.1:8766
.venv\Scripts\python.exe soundserver.py         # unchanged, 8765
```

| resource | soundserver | designer | conflict? |
|---|---|---|---|
| HTTP port | `DASHBOARD_PORT` 8765 | **`DESIGNER_PORT` 8766** (new config key) | no |
| audio input device | captures (WASAPI loopback / mic) | never opens an input | no |
| audio output | none | the browser's, via Web Audio | no |
| `docs/shows/*.timecode.json` | reads at boot, `load_registry` | writes | **yes, by design** — see below |
| `logs/eval_cache/*.npz` | not used | reads/writes | no |
| **Art-Net UDP → `ARTNET_IP:6454`** | **owns it** | **`FakeLink`, sends nothing, by default** | **yes, if live output is armed — §7** |

**Both can run at once, and normally should**: design on 8766, watch the room
on 8765. The one interaction is the show file itself. `load_registry` runs at
boot and on relock, so a file the designer just wrote is picked up the next
time soundserver loads the registry — and a file whose name starts with `_`
is **never armed**. So the designer's rule is:

> Draft to `docs/shows/_wip_<song>.timecode.json`. Publish (rename, drop the
> underscore) only after `laws` says READY, and re-run `precompute` on the
> published file — **the anchors sidecar is keyed on the file's own content,
> and a stale one means the show never reaches `LOCKED_HARD` and nothing fires
> at all.** The publish button runs `expand`, `precompute` and `laws` in that
> order and refuses to rename if any of them fails.

That single rule turns the app's most dangerous failure mode (shipping a show
whose sidecar is stale) into a button that cannot be pressed wrong.

---

## 3. THE DOCUMENT MODEL — how the app stays inside the builder discipline

`CHOREO_PROCESS.md` §1.5 is explicit: the show is authored as **a Python
builder that emits the JSON**, because ~950 events is 7–9 k lines of JSON,
"unreviewable by eye and unfixable in bulk when the bench corrects a byte or
the transcription corrects a lane". A GUI that hand-edits the show JSON throws
that away.

So the app's document is **not** the show JSON. It is:

```
docs/shows/<song>.design.json      the PROJECT — parametric, the app's own file
        │
        │  compile()  — deterministic, pure, re-runnable
        ▼
docs/shows/<song>.timecode.json    the SHOW — what the engine reads
        │
        ├─ expand    → <song>.timecode.expanded.json    (what actually fires)
        ├─ precompute→ <song>.timecode.anchors.npz
        ├─ laws      → the problems pane
        └─ cuesheet  → <song>_show.md
```

The project file stores **generators, not just literals**: a drop's ride is
"lane `wub`, quantize 32, step string `x96x9x.`, family THE TEETH, carrier
`fan` at `cap_size(y)`", not 74 expanded steps. It stores the scaling
constants the builders keep in one place (`MOVER_BED`, `Y_RIDE`, `Y_FLAT`,
`Y_HERO`, `CHOP_MIN_S`) as project variables, so lowering the mover bed
re-proportions every dip exactly as `_scale_mover_dims` does today. It stores
the lane bindings so a re-run of `tools/transcribe_lanes.py` re-compiles the
show onto the corrected onsets instead of stranding it on stale times.

`compile()` must be **byte-deterministic** — two compiles of one project
produce an identical file — because that is already the gate's standard
("builders byte-deterministic"). And the app should additionally be able to
**emit the equivalent `docs/shows/_build_<song>.py`**, so the repo keeps its
convention, an agent can diff a show's logic in review, and the project is not
a format only this app can read.

**The compiler is where the craft laws become interactive.** Every library
entry (§8) carries its constraints as data, so the editor answers at the
moment of authoring instead of at the gate:

- a chop shorter than `chop_min_note` in whole DMX frames (150 ms at 90 BPM)
  is refused at the drag, with the fallback offered (aperture stab / gate chop
  / x punch) — L13;
- a chop that crosses an `extent_class` boundary is refused unless it sits in
  a ≥ 1 beat dark window — L8;
- a `tall` statement is size-capped live at `worst_dev_size_cap(y, 1.0)` via
  `dmx.laser.preview_extent()`, showing authored vs rendered side by side — so
  **L14's silent shrink is visible while you type**, which is the single most
  valuable thing this app can do (v2.1 shipped 8 states the fixture quietly
  shrank, 0.55→0.36, 0.56→0.32, 0.66→0.29);
- `white_hit` / `cross` / `rehit` refuse to place without a void in front of
  them, and the void's `lit 0` snaps to END AT the impact instant, never
  before it (trap 8: a 25 ms coloured pre-flash on the biggest slam of the
  show);
- `fan_bounce` prices `amp_bytes / D_frames` against the recal ladder's
  0.5–2.0 band at the project's own tempo and shows the number — L18.

**The problems pane is the `laws` output**, refreshed on every save. Measured
below: `expand` 0.39 s, `laws` 0.49 s, `validate` 0.54 s as cold subprocesses
including interpreter start (`rd_timing.py`). In-process it is faster still.
That is well inside "on every save".

---

## 4. THE PREVIEW RENDERER — (1) OFFLINE RENDER

### 4.1 The recipe (unchanged from the gate)

`logs/gate/wire_harness/wire_drive.render()` is already exactly what the
designer needs, and the designer should call it rather than copy it:

- an injected **200 Hz master clock** (LCM of `DIRECTOR_FPS` 100 and
  `DMX_FPS` 40) so the two rates keep their real 2.5 : 1 relationship;
- the **cached analyzer sweep** of the song's own WAV
  (`eval_show.CachedAudio` over `logs/eval_cache/gate_<stem>.npz`) — the real
  `AudioAnalyzer`, replayed frame for frame, so beat grid, wub, kick/snare and
  the published FFT bands are the room's own;
- a perfect `SongLock` carrying the show's **content key**, which puts the
  timecode layer into REFINING; `LOCKED_HARD` is then reached the only way it
  can be, by the anchor tracker confirming the show's own anchors;
- the real `Director`, stepped at 100 Hz; the real `DMXShow._frame()` at
  40 Hz off a `FakeLink`, with the bytes read back out of the **universe
  buffers** — the last thing before the socket;
- `reset_room_state()` before every render, because `dmx/laser.py` keeps three
  deliberately module-level pieces of room state (`DUTY`, `_FLY`,
  `_MOVER_WATCH`) that make run 2 a different room from run 1.

To that the designer adds the two surfaces the wire log does not carry — the
LED ceiling and the triangle — stepped off the **same Director frames**, the
way `eval_show.SurfaceRig` does it:

```python
led_show_mod.time = clock; triangle_mod.time = clock
led = LedShow(FakeWLED(), cfg); led.on_enter()
tri = TriangleRenderer(FakeWLED(), cfg)
...
led.set_show_frame(frame); led.update(state); tri.update(state, frame)
ceiling = led.wled.last     # (8, 200, 3) uint8
triangle = tri.wled.last    # (1, 1014, 3) uint8
```

This matters because the wire logger sees the LED **program and gain, not
pixels** — which is why `led_any_change_gap_s_max_drop` has always been a
known-explained FAIL row. The designer needs the pixels, and this is the
shipped path that produces them.

### 4.2 Measured cost (probe: `rd_timing.py`, `rd_wire.py`)

Real `INZO - Overthinker`, 268.0 s, 725 source cues → 1386 expanded events,
10 720 DMX frames, on the user's own machine:

| step | measured |
|---|---|
| `load_show` (parse + validate + expand 725 → 1386) | **0.97 s** |
| `CachedAudio` load | 0.03 s |
| **full render, DMX only** (movers + lasers + gains) | **13.62 s** — 1.27 ms/frame, **19.7× realtime**, ~50.8 ms per second of song |
| **full render + LED ceiling + triangle pixels** | **15.8 s** (+16–28 % over DMX-only across runs) |
| full render + 34 checkpoints @ 8 s | **17.2 s** (checkpointing itself 3.1 s) |
| prefix render to 16 s / 30 s / 60 s | 0.66 s / 1.32 s / 2.72 s |
| `python -m show.timecode expand` (cold subprocess) | 0.39 s |
| `... laws` | 0.49 s |
| `... validate` | 0.54 s |

**For the user's "4-minute show" (240 s):** ~12.2 s DMX-only, ~14 s with LED
pixels, ~16 s with checkpoints. Call it **a quarter of a minute for a cold
full render**, once, on load.

That is fine for a load, and far too slow for an edit. Hence:

### 4.3 Incremental render — CHECKPOINT AND RESUME (measured, byte-identical)

The engine is **causal**: state at time *t* depends only on cues at or before
*t* (plus each surface's lead). So frames before an edit are provably
unchanged — but the render cannot simply *start* at *t*, because the Director,
the DMXShow, the fixtures, the mover slew memory and three module-level laser
globals all carry state.

Naive `copy.deepcopy` of the render state fails: `Director` and `DMXShow` are
`threading.Thread` subclasses and carry locks, and further down there are file
handles and sockets. **This is fixable entirely on the harness side, with no
engine change**, by registering the offending types as atomic in the copier:

```python
for T in (_thread.LockType, _thread.RLock, type(threading.RLock()),
          type(threading.Event()._cond), threading.Event, socket.socket,
          io.TextIOWrapper, io.BufferedWriter, io.BufferedReader,
          io.BufferedRandom, io.FileIO, logging.Logger, logging.Handler,
          logging.StreamHandler, logging.FileHandler, queue.Queue):
    copy._deepcopy_dispatch[T] = copy._deepcopy_atomic
```

A checkpoint is then `deepcopy({shared, director, dmxshow, DUTY, _FLY,
_MOVER_WATCH, cached_prev_idx})`.

**Measured (probe: `rd_ckpt3.py`), checkpoints every 8 s across the whole
show:**

| | measured |
|---|---|
| checkpoint capture | **74–86 ms**, ~**4.0 MB** each (`rd_mem.py`) |
| 34 checkpoints for a 268 s show | 3.1 s, ~137 MB if all retained |
| restore one checkpoint | **74–86 ms** |
| **restore + render a 16 s region** | **0.83–0.89 s** |
| byte-identity of the resumed region vs the straight-through render, at t = 16 / 64 / 120 / 184 / 240 s | **identical on all of: laser bytes, mover dimmer, mover pan, mover tilt, ceiling gain** |

**And the claim that actually matters (probe: `rd_edit.py`).** Edit 9 laser
`size` steps inside DROP 2 at t = 200 s, then:

- render the **edited** show straight through to the region: **9.45 s**;
- restore an **un-edited** checkpoint at t = 200 s, swap the edited show into
  the Director the way the engine itself does on a late hard lock —
  ```python
  d._tc_show = edited
  d._tc_player = tc.TimecodePlayer(edited, d, tick_s=...)
  d._tc_player.seek(t_ck, wall_now, reassert=True, why="editor region")
  ```
  — and render the 16 s region: **0.93 s**;
- result: **byte-identical** — 0 differing laser frames, mover dim / pan /
  tilt / ceiling gain all identical.

`seek(reassert=True)` re-dispatches every state cue at or before the
checkpoint, which is what rebuilds the laser statement in force. It is the
same call `Director` makes at `_tc_state = "LOCKED_HARD"`, so this is a
supported engine path, not a hack.

**So the edit loop is ~0.9 s for a 16 s region**, ten times faster than the
9.5 s a naive prefix replay costs at that point in the show, and the answer
is exactly the bytes the room would get.

### 4.4 The incremental policy, and its honesty rule

```
on edit at time T:
  1. compile() the project           (must stay well under 100 ms; it is
                                      pure Python over ~1400 cues)
  2. ck = latest checkpoint <= T - max_surface_lead - 1 frame
  3. restore(ck); swap in the compiled show; seek(reassert=True)
  4. render forward to min(end_of_section(T), T + 16 s)
  5. splice the new frames into the frame store
  6. mark everything after the rendered tail STALE  (greyed on the timeline)
  7. queue a full background re-render (coalesced, cancellable); when it
     lands, replace everything and clear STALE
```

Step 6 is the honesty rule and it is not optional. **Frames after the
re-rendered tail have not been recomputed and the app must not pretend they
have.** How far an edit's influence actually reaches is unbounded in
principle: a statement is cumulative, a `spin` owns CH10 until a later
statement replaces it, `MOMENT_BARS` occupancy shifts what the next moment
gets, and the duty ledger is a night-long accumulator. The app shows grey and
says "stale — full render running", and the full render is always the
authority.

Guard rails on the mechanism itself:

- **Self-test every session.** After each cold full render, re-render one
  16 s region from a checkpoint and assert byte-identity against the
  straight-through frames. Cost: ~0.9 s. If it ever diverges — an engine
  change adds a new un-copyable object, or a new memoised global — the app
  **falls back to prefix replay and says so in the status bar**. The
  optimisation is verified, never assumed.
- **Checkpoint budget.** 4 MB each is too much to keep 34 of. Keep a sliding
  window: every section boundary (always), plus every 8 s within ±60 s of the
  playhead, capped at ~16 live checkpoints (~64 MB). Evict by distance from
  the playhead.
- **Never checkpoint mid-edit.** Checkpoints are taken only during a clean
  full render of a compiled show, and are tagged with that show's sha. A
  checkpoint whose sha does not match the *prefix* of the current project is
  discarded — an edit at t = 40 invalidates every checkpoint after 40.

### 4.5 What the render produces

One `FramePack` per region (§7.2), plus the side channels the timeline needs
and the wire already carries: `wire.dispatches` (one row per authored cue
dispatch — instant, cue index, track, action, label, reasserted, ok, detail),
`wire.accents`, `render_faults`, and the interned name columns (`cue`,
`mover_program`, `led`, `look`, `palette`, `moment`, `pose`). The dispatch log
is what lets the timeline draw **the cue you authored next to the byte it
actually moved** — which is L11's whole question, answerable in the UI.

---

## 5. THE PREVIEW RENDERER — (2) THE ROOM VIEW

### 5.1 The rig, from config (not from memory)

| element | source of truth | geometry |
|---|---|---|
| 8 booth movers | `DMX_MOVING_HEADS`, universe 0, addr 300/312/…/384, profile `beam12` (12 ch, 16-bit pan/tilt) | one line over the booth, `booth1` leftmost → `booth8` rightmost |
| 4 mid movers | addr 400/411/422/433, profile `mid11` (11 ch, 8-bit pan/tilt, focus, **inverted prism band**, `COLOR_MAX 139`, `GOBO_MAX 127`) | the floor line, `mid1` leftmost (DJ's view) |
| 8 ceiling LED rows | `LEDS_PER_STRIP 200`, `NUM_STRIPS 8`, `CEILING_DEPTH.booth_at_strip0 = True` | booth → back wall. **`booth_at_strip0` and `row_flip` are UNVERIFIED on the rig** (R6 risk 1) — the room view must show which end it believes is the booth, and make it a one-click flip |
| triangle | `TRIANGLE_LEDS 1014` | the booth triangle perimeter |
| 2 lasers | `DMX_LASERS`: `laser_l` @450 `mirror=False`, `laser_r` @470 `mirror=True`, both universe 0 | left and right |
| **the forbidden region** | `dmx/fixtures.py` `RECORDED_SHOW_TILT (0.0, 0.07)`, `RECORDED_APRON_TILT (0.4, 0.7)`, `RECORDED_APRON_PAN (0.5, 0.815)` | tilt strictly between the show band and the apron **is the crowd's faces** |

### 5.2 Fidelity — what is worth building

Three levels. **Build 1 and 2; do not build 3.**

**Level 1 — the plan + elevation (Canvas2D). Build first.**
Two linked orthographic panels: a top-down plan of the room and a front
elevation looking at the booth. Movers are drawn as a cone from the fixture
along its pan/tilt to the surface it hits; alpha ∝ `dimmer_byte/255`, hue from
the colour-wheel byte through `cfg.MH_COLORS` reversed, gobo/prism shown as a
glyph on the cone. Ceiling = 8 strips × 20 bins. Triangle = an outline of 78
bins. This is exact, debuggable, and it is the view you actually *design*
against, because it answers "where is everything pointing" without lying.
**It must draw the forbidden tilt region as a hatched band**, and flag any
frame whose output tilt lands in it — the fixture forces those dark, and a
designer should see why their beam vanished.

**Level 2 — the 2.5D room (WebGL). Build second; this is the payoff.**
One fixed perspective camera from the back of the room. Each mover beam is a
screen-space billboard quad with a radial-falloff gradient, additively
blended; length from the throw to the first surface; a bright core plus a
wide, dim halo is what reads as haze. The lasers draw their actual figure
(§5.3) as an additively-blended polyline with a 2–3 px glow. One global bloom
pass over the whole frame. Haze is a constant — the room is assumed hazed
("the geometry does not read without it"), and a haze slider exists only to
show the user what happens without it. This is a few hundred lines and it is
what makes "does this drop READ?" answerable at 3 a.m. instead of at the rig.

**Level 3 — volumetric raymarching through a fog volume. Do not build.**
The design question is "does the composition read", not "is the scattering
physically correct". Level 2 answers the first. Level 3 costs weeks, needs a
GPU budget the app does not control, and would still be checked against the
real room before the show goes out.

### 5.3 The lasers must be drawn in BEAM SPACE, not as cones

This is the part that carries the product. A ZQ03251 is a **projector**: it
draws a 2-D figure. Drawing it as a cone teaches the designer nothing. So each
unit gets a beam-space rectangle — the patch of air/wall it paints — and the
figure is drawn inside it, straight off the 16 bytes:

| byte | drives |
|---|---|
| **CH1** | drawn or not. **Binary, 0 or 235.** The preview must NEVER fake opacity from it — there is no laser dimmer, and faking one would lie about exactly what L3 exists to teach |
| CH2 | colour. Fixed white/red/blue/pink/cyan/yellow/green from `laser_bench.json["colors"]`; `seg2/8/16/32` (102/153/186/232) colour the figure's points by a repeating N-segment ramp |
| CH3 | colour flow — animate the ramp offset, forward band only |
| CH4 + CH5 | the figure, via `(group, sel_byte)` → the 85-entry shape table (§5.4) |
| CH8 | figure scale |
| CH10 | 0–127 static angle → rotate; 128–220 spin → animate rotation |
| CH12 | 0 ↔ 127 → mirror the figure vertically (the yflip CUT) |
| CH13 | x position, manual band 0–127 |
| CH14 | y position, clamped into `LASER_Y_MIN..LASER_Y_MAX` = **8..32, 0 = down** |
| CH15 | x wave — a horizontal warp of the figure |
| CH11 / CH16 / CH6 / CH7 / CH9 | pinned / refused; draw nothing, and show a badge if non-zero (that would be a bug) |

`laser_r` carries `mirror=True`, so its byte → room mapping is the fixture's
own (`x_room = 1 − x/127`). The view draws **room space** and applies the
mirror flag per unit exactly as `ZQ03251Laser.pos()` does. Get this wrong and
the app will reproduce the exact class of bug that cost gate 7 — all 8
wipe-throughs rendering as a unison pan with R pinned against CH13 127.

**Draw the extent floor.** The single highest-value overlay in the whole app:
a horizontal line at the marked floor, the shape's own bottom edge, and the
authored-vs-rendered size from `dmx.laser.preview_extent(size, y, angle,
group, sel, spin)`. That function runs the real `extent_apply()` on the real
byte formulas with no fixture attached. A designer dragging a size slider sees
the cap bite *as they drag*, instead of finding out at the gate that the fan
they drew was not the fan the room got.

### 5.4 The shape table — the one place the app must draw something the repo does not have

`dmx/laser_bench.json` gives 85 CH5 selects with `group`, `sel_byte`,
`extent_class` (62 `tall`, 11 `line`, 11 `fanlike`, 1 `dot`), `verified` and a
human `desc`. It does **not** give geometry — nothing in the repo knows what a
"saw wheel" looks like as points.

Do not hand-draw 85 shapes. The descs collapse into ~15 **procedural
families**, each parameterised: fan(n rays, spread), line, dot grid, dot
scatter, ellipse, polygon(n), star(n, inner/outer), saw wheel(n teeth),
squiggle(n, amp), spiral(turns), arch, cross, V, frame, bars(n). Map each of
the 85 selects to a family + parameters; ship the mapping as a **data file**
(`designer/shapes.json`) beside the bench table, keyed by `(group, sel_byte)`,
so a correction is a data edit — the same doctrine as the bench table itself.

Two rules:

1. **Every entry is labelled `source: "drawn from the bench desc, not
   measured"`.** The shape drawing is the app's one unverified layer. Say so
   in the UI (a small badge on the beam-space panel), so the user never
   mistakes it for a measurement.
2. **An unmapped select renders as a dashed placeholder box at the correct
   extent, with its name and desc**, never as a guessed shape. Silence about
   what you do not know is the whole reason the `tall` reclassification
   existed.

The size, position, rotation and extent cap around the placeholder are still
exact, because those come from the bytes and from `preview_extent`.

---

## 6. THE PREVIEW RENDERER — (3) SYNC

### 6.1 The audio clock is the master. Everything else is derived.

```js
// start
src = ctx.createBufferSource(); src.buffer = mixBuffer;
src.start(ctx.currentTime + 0.02, offsetSeconds);
t0 = ctx.currentTime + 0.02; base = offsetSeconds;

// every requestAnimationFrame
const songT = base + (ctx.currentTime - t0);      // never accumulated
```

`AudioContext.currentTime` advances off the audio device's own sample counter.
`songT` is **recomputed from it every frame, never integrated**, so drift is
structurally impossible — including across a hidden tab, where rAF stops but
audio does not. This is the single strongest reason the front end is a browser.

### 6.2 The frame index, and the per-surface lead (the thing that will be got wrong)

The wire log stores frames by the time they were **emitted**. The engine emits
early on purpose so the photons land on the beat:

| surface | lead | frames @40 Hz |
|---|---|---|
| lasers (`authored` schedule) | `LASER_SCHEDULE_LEAD_S` **0.075** | 3 |
| movers | `MOVER_BEAT_LEAD_S` 0.052 | ~2 |
| triangle | `TRIANGLE_BEAT_LEAD_S` 0.040 | ~1.6 |
| ceiling | `LED_BEAT_LEAD_S` 0.030 | ~1.2 |

So the light **seen** at song time *t* comes from the wire frame emitted at
*t − lead*:

```js
i_surface = Math.round((songT - LEAD[surface]) * 40);
```

Apply the shift **per surface**. If you skip it, everything in the preview
runs 30–75 ms early, the designer perceives the lasers as anticipating the
kick, and "fixes" a timing that was already correct — and
`AUTHORING.md` §8.6 is explicit: **never compensate for the lead in the file.**
The compensation belongs in the *view*, in exactly one line, and nowhere else.

Ship one global **preview offset** slider (default 0, ±100 ms) to null the
residual of the user's own audio output and display latency
(`ctx.outputLatency + ctx.baseLatency` is a good initial guess), and label it
"view only — never written to the show".

### 6.3 Transport behaviour

| action | behaviour |
|---|---|
| **play / pause** | new `AudioBufferSourceNode` per play (they are single-use); pause records `songT` and stops the node |
| **seek (click the ruler)** | stop, restart at the new offset, recompute `t0`. Redraw the room view immediately at the new frame even while paused — a paused playhead must still show the room, because half of designing is scrubbing to an instant and staring at it |
| **scrub (drag)** | v1: **silent scrub** — audio stops, the room view follows the pointer at rAF rate. It is honest, cheap, and the frame array makes it instant. v2: DAW-style grain scrub (short overlapping windows at the pointer). Do not block v1 on it |
| **loop region** | use the source node's native `loop` / `loopStart` / `loopEnd` — the loop happens in the audio thread, sample-accurately. Derive `songT = loopStart + ((ctx.currentTime - t0) % (loopEnd - loopStart))`. A bar-snapped loop over one drop is the core working rhythm of this app |
| **frame step** | ← / → nudge one DMX frame (25 ms); shift+← / → one sixteenth. The room view must be steppable frame by frame — that is how the four impacts get checked ("white LIT frames must be 4, not 2") |
| **tab hidden** | rAF stops, audio continues, `songT` stays correct on return. If **live output** is armed, hiding the tab must not be trusted — see §7 |

### 6.4 Stale regions during playback

If playback enters a region marked STALE (§4.4), the room view **dims and
shows a "stale" badge** rather than drawing last-render's bytes as if they
were current. The background full render fills it in; frames appear as they
land. A progressive first load works the same way — the first 30 s of a show
is renderable in 1.3 s, so playback can start almost immediately while the
rest streams in behind it.

---

## 7. THE PREVIEW RENDERER — (4) LIVE OUTPUT, AND (5) PERFORMANCE

### 7.1 Live output — off by default, and guarded like the bench tool

The repo's rule is already written down, in `laser_test.py`'s own header:

> "stop soundserver.py and close QLC+ first — **only ONE Art-Net source may
> drive the adapter at a time**, or the two senders fight and the fixture sees
> interleaved frames (worst case: our CH1=0 frames lose to somebody else's)."

Art-Net is unacknowledged UDP to a single adapter IP. There is no arbitration,
no ownership, no error. Two senders at 40 Hz each means the adapter latches
whichever datagram arrived last — the rig visibly fights itself, and a laser
blanking frame can lose to a stale emitting frame. **This is a beam-safety
issue, not a cosmetic one.**

So:

**Default: the designer sends nothing.** The renderer's link is `FakeLink`.
This is not a setting; it is the constructor argument, and the live path is a
separate, explicitly-armed object.

**The safe live preview is the one that already exists.** For "show me this
instant on the rig", the designer should POST to the *running soundserver*:

```
POST http://127.0.0.1:8765/show/timecode/{song}/preview/{t}
```

which dispatches every state cue up to `t` plus the one-shots within
`TIMECODE_PREVIEW_TOL_S` — **through the real Director, under the real
authority model, from the one process that owns the socket.** No second
sender, no new safety surface. This should be the default "park the rig here"
button, and for most of the design loop it is enough.

**Direct output (continuous play to the rig) — the guarded path.** Only when
soundserver is *not* running, and only behind all of these:

1. **Interlock.** Before arming, `GET http://127.0.0.1:8765/status`. If
   anything answers, **refuse** and say why. Re-check on every arm, and every
   30 s while armed.
2. **Type-to-confirm.** The user types `ARM`, exactly as `laser_test.py`
   demands. No toggle switch, no keyboard shortcut, no "remember this choice".
3. **The output loop lives in Python, not in the browser.** It clocks itself
   at 40 Hz off the pre-rendered frame array; the browser only sends
   play/pause/seek. A stalled tab, a hidden tab, a closed tab or a dropped
   WebSocket cannot stretch a pulse, freeze a frame or strand the rig.
4. **Dead-man blanking.** Loss of the browser connection, pause, stop, seek,
   an exception, or process exit → **send all-zero frames first** (CH1 = 0
   on both units, dimmers 0) for at least 0.5 s, *then* stop streaming. Never
   simply stop: `laser_test.py`'s `loss` test exists because some of these
   clones fall back to SOUND-ACTIVE and start scanning on their own when the
   DMX stops. Zero the universe on **every** exit path including Ctrl-C, which
   is what the bench tool already does.
5. **Never write raw bytes.** The output loop must play frames that came out
   of the real fixture objects' `blit()`, so every closure binds: CH1
   normalised to 0/235 and rate-limited under the 10 Hz house rule, CH14
   clamped into the calibrated band, `extent_apply` re-derived at blit, CH11
   pinned, CH4 held under 192 (no animation clipart groups), CH6/CH9 pinned,
   mid heads' CH10/CH11 pinned and colour/gobo re-clamped, and
   `MovingHead.finalize`'s two-band tilt guard forcing dark any frame whose
   **output** tilt lands in the forbidden region. **The designer must not
   expose a raw-channel mode at all.** No audience scanning is a property of
   the Y band and the extent rule; the app inherits it by construction and
   must never be in a position to override it.
6. **A hardware kill the software cannot argue with.** The app should tell
   the user, in the arm dialog, what `laser_test.py` already tells them: power
   the lasers from a switched outlet you can kill.
7. **Panic.** One key, always live, drawn permanently on screen: blank
   everything now. Same semantics as the room's PANIC (dark in 1 DMX frame).

### 7.2 The frame pack — the wire format to the browser

Binary, struct-of-arrays, one pack per **8 s region** (320 frames), served
`application/octet-stream` with `Content-Encoding: deflate` and decoded into
typed-array views over the response `ArrayBuffer` with zero copies.

**Measured on the real 268 s / 10 720-frame Overthinker render
(`rd_wire.py`):**

| array | shape | B/frame | raw | deflate | ratio |
|---|---|---|---|---|---|
| lasers | `[n,2,16]` u8 | 32 | 343 KB | **11.2 KB** | 30.5× |
| mover dimmer | `[n,12]` u8 | 12 | 129 KB | 3.9 KB | 32.8× |
| mover strobe | `[n,12]` u8 | 12 | 129 KB | 0.15 KB | 869× |
| mover pan | `[n,12]` u16 | 24 | 257 KB | **85 KB** | 3.0× |
| mover tilt | `[n,12]` u16 | 24 | 257 KB | 35 KB | 7.4× |
| mover colour/gobo/prism | `[n,12,3]` u8 | 36 | 386 KB | 1.7 KB | 226× |
| ceiling, **downsampled 8×20** | `[n,8,20,3]` u8 | 480 | 5.15 MB | **464 KB** | 11.1× |
| triangle, **downsampled 78 bins** | `[n,78,3]` u8 | 234 | 2.51 MB | 148 KB | 16.9× |
| scalars (master, dim_lasers, ceiling gain, triangle gain) | `[n,4]` u8 | 4 | 43 KB | 0.7 KB | 60× |
| ids (cue, led, mover_program, moment) | `[n,4]` u16 | 8 | 86 KB | 0.25 KB | 349× |
| **PACK TOTAL** | | **866** | **9.28 MB** | **0.75 MB** | **12×** |

**0.75 MB compressed for a whole 4½-minute show — 2.8 KB per second of
audio.** Over localhost this is not a budget, it is a rounding error. Ship the
DMX layers (lasers + movers + scalars + ids, ~140 KB compressed for the whole
show) **eagerly on load**; stream the LED layers **by region**, playhead-first.

Downsampling decisions, with the numbers behind them:

- **Ceiling at full 8×200 resolution is 51.5 MB raw** (1.59 MB deflated) and
  the triangle at full 1014 px is **32.6 MB raw** (1.25 MB deflated) — 85.7 MB
  raw for the pair. Compressed they would still fit the wire, but 86 MB of
  typed arrays in a tab, per show, is not worth it for a room view whose
  ceiling occupies a few hundred pixels.
- **8 rows × 20 bins (max over each 10-pixel group) and 78 triangle bins** cost
  9.28 MB raw / 0.75 MB deflated total and are visually indistinguishable at
  room-view scale. `max` (not mean) is the right reducer — a one-pixel white
  strobe pop must not be averaged away, because the strobe-class accents are
  exactly what the designer is checking.
- Offer **full-resolution LED for one region on demand** (a "pixel truth"
  button) for anyone auditing a shockwave's direction.

Pack header: magic, version, **the sha of the show file that produced it**,
`t0`, `n_frames`, `hz`, layout id, and a `stale` flag. The sha is what lets
the client throw away a pack that a newer compile has invalidated, instead of
drawing a mix of two shows.

### 7.3 Browser-side budget

Per rAF the view does: one index computation, then draw. Level 1 is ~400
Canvas2D ops (12 mover cones + 2 laser figures + 160 ceiling bins + 78
triangle bins). Level 2 is 12 billboard quads + 2 polylines (~200 vertices) +
one bloom pass. Both are far inside a 60 Hz budget; the frame array is already
in memory and there is no per-frame allocation if the draw code reuses typed
array subviews.

The timeline is the part that needs care, and the answer is standard: **the
waveform is a bitmap per zoom level, not a per-frame redraw.** Draw the
waveform and the cue lanes onto backing canvases when the view range changes;
the playhead is a single line on a separate overlay canvas redrawn per frame.
Cue lanes draw only what is visible (binary search into the time-sorted cue
array). 1 400 cues and 1 386 expanded events is nothing.

### 7.4 Waveforms, and the Serato-style stem view

The stems already exist: `logs/cache/stems/<tag>/{bass,drums,other,vocals}.npy`
(demucs `htdemucs`, produced by `tools/transcribe_lanes.py`; 181 MB for
Overthinker). Do **not** decode those in the browser.

Server-side, once per song, build an **8-level min/max peak pyramid** for the
mix and each stem (finest bin 64 samples ≈ 1.45 ms, coarsest 8192) and cache
it as an `.npz` beside the stems. Whole pyramid for mix + 4 stems is a few MB
as `Int8` pairs; the client fetches the level matching its zoom. The
multicolour waveform is then the four stem pyramids drawn with the house
palette and additive blending — bass, drums, other, vocals — which is exactly
Serato's read and costs one extra draw pass.

Only the **mix** is decoded into an `AudioBuffer` for playback (a 268 s
44.1 kHz stereo WAV is ~47 MB on disk, ~95 MB as Float32 in the tab —
acceptable for one song). Per-stem *playback* is out of scope for v1; see
§1.5 for what it would cost.

Draw on the same timeline, because this is where the app earns its keep:

- the **bar/beat grid** from the show header's `grid` (verbatim from the
  annex, never re-estimated);
- the **six onset lanes** from `<song>_timeline.json["lanes"]` — kick, snare,
  wub, wub_lfo, vocal, lead — each onset coloured by confidence
  (high/med/low), with the ones **> 25 ms off every authorable subdivision**
  marked, because those must be authored to `at.t_s`, not to a step;
- the **sections** with their `kind` and `rank`, since every density floor,
  anti-periodicity window and escalation score is bucketed by them;
- the **anchors**, with their rival scores, so an anchor desert is visible as
  a gap rather than discovered as a 110 s stalled lock.

**Snap-to-onset is the single most important editing affordance in the app.**
L5 asks for ≥ 90 % of kick+snare+wub onsets inside drops answered within
±83 ms; the existing builders get there with an `on(lane, bar, slot)` helper.
The GUI equivalent is a snap mode that prefers the transcribed onset over the
grid slot — authoring to the SOUND, not the grid.

---

## 8. THE EFFECT LIBRARY (generated from the repo, never hand-listed)

Everything below is read at startup from the live data, so a bench session or
a new gesture appears in the UI with no code change:

| surface | library | source |
|---|---|---|
| lasers — patterns | **85 wheel shapes** with `desc`, `group`, `sel_byte`, `extent_class` (62 tall / 11 line / 11 fanlike / 1 dot), 83 verified / 2 refused | `dmx/laser_bench.json` → `config.LASER_PATTERN_TAGS` → `config.LASER_BENCH_VERIFIED` (precedence, lowest to highest) |
| lasers — colours | white/red/blue/pink/cyan/yellow/green + `seg2`/`seg8`/`seg16`/`seg32`; refused: `seg3`/`seg4`/`rainbow7`/`flow_whole`/`pattern_default` | same file, `colors` |
| lasers — capabilities | `gate`, `size`, `colour_stab`, `x_step`, `y_move`, `angle_band`, `spin`, `flow`, `wave`, `yflip_cut`, `pattern_chop` (`chop_min_note 1/16`), `x_travel` (0.6 span/beat), `gate_min_frames 3`; **`draw_band1`/`draw_band2` still REFUSED** | same file, `capabilities` |
| lasers — gestures | **19 macros** — `wipe_through` `split` `flyover` `stairs` `stairs_rt` `strobe_burst` `black_stab` `color_snap` `white_hit` `cross` `uncross` `write_on`(blocked) `angle_sweep` `solo` `canon` `freeze` `rehit` `fan_bounce` `fan_bounce_x4` | `docs/shows/_gestures.json` — **data**, so a twentieth needs no engine code |
| lasers — symmetry | `mirror` `unison` `opposed` `crossed` `canon`(+offset) `solo_L` `solo_R` | `AUTHORING.md` §2 / `dmx/laser_authored.py` |
| lasers — layers | STATEMENT (`lasers.state`), TICK (`lasers.pattern` / `lasers.step`), GESTURE (`lasers.gesture`) | the three layers the user praised in v2.2r |
| movers | **18 programs** — `ballyhoo` `beam_ladder` `breakdown_drift` `build_rise` `center_bloom` `crossover` `down_matrix` `drift` `drop_ride` `drop_slam` `gobo_scatter` `lazy_ballyhoo` `line_wave` `phrase_fan` `ping_pong` `pod_work` `prism_rake` `scatter_chase` | `dmx.mover_programs.MOVER_PROGRAMS` |
| movers | colour / gobo / prism wheels, with the mid head's `GOBO_MAX 127` and inverted prism band enforced in the picker | `config.MH_COLORS` / `MH_GOBOS`, `dmx/fixtures.py` |
| ceiling | **10 LED programs** — `breathe` `embers` `depth_wave` `row_tide` `beat_bloom` `starfield` `charge` `shockwave` `afterglow_embers` `strobe_wall` | `effects.led_show.LED_PROGRAMS` |
| accents | the 8 strobe-class names that may exceed the bed for ≤ 0.60 s: `strobe_wall` `white_pop` `strobe` `blinder` `strobe_burst` `led_strobe` `white_hit` `pre_hit_flash` | `config.TIMECODE_STROBE_CLASS` |

**The 16 legacy laser cues** (`ambient_lines`, `fan_wipe`, `drop_burst`, …)
appear in the library **greyed, as reference only**, with the reason on the
tooltip: under `authority: "exclusive"` the only legal `lasers.cue` values are
`off` and `authored` (L1/L16). Showing them and explaining why they are
unavailable is better than hiding them, because the user's own history is full
of them.

Every entry carries its **constraints as data** — extent class, minimum hold,
whether it needs a void in front, whether it is unison-only, whether it is an
impact — which is what lets §3's compiler answer at the drag instead of at the
gate.

---

## 9. RISKS

| risk | severity | mitigation |
|---|---|---|
| **The checkpoint mechanism breaks on an engine change** — a new lock, socket, file handle or memoised global inside `Director`/`DMXShow` makes the deepcopy fail or, worse, succeed while diverging | **high** — it is the whole interactive edit loop | The per-session self-test in §4.4: re-render one 16 s region from a checkpoint and assert byte-identity, every cold load, ~0.9 s. On divergence, fall back to prefix replay and say so. Never assume |
| **The shape table is the app's one unverified layer** — nothing in the repo knows what a "saw wheel" looks like | medium | Procedural families + a data file + a visible "drawn from the bench desc, not measured" badge + a dashed placeholder for anything unmapped. The size/position/extent around it stay exact |
| **The preview looks right and the room does not** — the historical failure mode of this project, twice (`SurfaceRig` reading `frame.laser_cue` instead of the override; the gate that certified an 88 s held line) | **high** | The app draws only bytes produced by the real Director + real `DMXShow._frame` + real `blit()`, off the universe buffers. Never a re-implementation. And the app's own verdict is never "READY" — `laws`, `wire_gate.py` and the real booted server are, and a show is not done until all three agree |
| **Per-surface lead applied wrongly** → the designer "fixes" timing that was already correct, and compensates in the file | **high** — `AUTHORING.md` forbids exactly this | One line, §6.2, per surface, in the view only. A test that asserts a laser event authored at *t* appears in the room view at *t* (not *t*−0.075) |
| **Two Art-Net senders** | **high — beam safety** | Live output off by default with `FakeLink`; the soundserver interlock; type-to-confirm; the Python-side output loop; dead-man blanking; no raw-channel mode. The default live preview is soundserver's own `/show/timecode/{song}/preview/{t}` |
| **A published show with a stale `.anchors.npz`** → the show never reaches `LOCKED_HARD` and not one cue fires, invisibly | **high** | Publish is a button that runs `expand` → `precompute` → `laws` and refuses to rename on any failure. Draft files keep the `_` prefix and can never arm |
| **A GUI makes it easy to bypass the pipeline** — skip the verified timeline annex, skip lane transcription, trust the songbrain artifact | **high** — CHOREO_PROCESS exists because each of those cost a gate | The app models the pipeline as stages with gates, not as a blank canvas. It refuses to compile a show whose WAV is not in `songbrain/db.npz` (a song absent from the index is not poorly recognised, it is **absent**), and it surfaces the songbrain artifact marked UNTRUSTED with an override table, exactly as the annex rule requires |
| **The project→JSON compiler drifts from the builders**, so a show authored in the GUI is not reproducible the way `_build_<song>.py` shows are | medium | `compile()` is byte-deterministic and the app also emits the equivalent `_build_<song>.py`. Round-trip test: compile → expand → compare against a reference show's expanded md5 |
| **RAM** — 34 checkpoints (137 MB) + a decoded 268 s mix (~95 MB) + frame packs (9 MB) in one tab plus one Python process | medium | Sliding checkpoint window capped at ~16 (~64 MB); downsampled LED by default; one song open at a time |
| `CEILING_DEPTH.booth_at_strip0` and `row_flip` are **unverified on the rig** (R6 risk 1), so the room view may draw the ceiling backwards | low, but it will mislead | Show which end the view believes is the booth; make it a one-click flip; label it unverified. The fix is one config flag after someone watches which wall lights first |
| L5 vs L7b pull against each other on dense music (a 66 % modal gap is a proven lower bound on DROP 2's onsets) | low | Not the app's to solve. The problems pane must distinguish **the six known-explained FAIL rows** (CHOREO_PROCESS §6.2) from new ones, or the designer will chase harness artefacts. Ship that list as data and mark those rows "known, not yours" |

---

## 10. BUILD ORDER

1. **The render service** — `wire_drive.render` + LED/triangle surfaces +
   checkpoints + the frame pack + the self-test. Headless, with a probe script
   that asserts byte-identity. *Nothing else is worth building until this is
   provably true.*
2. **The timeline** — waveform pyramid, grid, sections, onset lanes, anchors,
   transport, the audio clock, the per-surface lead.
3. **The room view, Level 1** — plan + elevation, exact, including the
   forbidden tilt band and the laser extent floor.
4. **The project model + compiler + problems pane** — with the law table live.
5. **The laser designer** — beam-space panel, shape families, `preview_extent`
   readout, the three layers, snap-to-onset.
6. **The room view, Level 2** — WebGL beams in haze.
7. **Live output**, guarded, last, and only after 1–6 are trusted.

---

*Written 2026-08-22 against commit `d9cfdb1`. Every timing, size and identity
claim in §4 and §7 was measured on this tree with the probes named beside it;
if a number here disagrees with a fresh measurement, the measurement wins.*
