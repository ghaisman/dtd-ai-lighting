# LIGHTDESK — read this in two minutes

**What it is.** A local authoring desk for timecoded laser shows. It opens a
WAV and a `docs/shows/<song>.timecode.json`, draws the music and the show over
one ruler, plays them together, and writes the show file back **byte-stably**
so the shipped engine runs it unmodified. It is a front end for an engine that
already exists — every cap, byte, law row and refusal on screen is a call into
`show/timecode.py`, `dmx/*` and `logs/gate/wire_harness/wire_drive.py`.

The build contract is `docs/design/LIGHTDESK.md`. This file is the operating
manual for what M1 actually shipped, verified by running it.

---

## 1. Launch

```
.venv\Scripts\python.exe -m lightdesk
```

It prints its own boot report and opens `http://127.0.0.1:8766` in a browser:

```
LIGHTDESK 1.0.0-m1  —  the show authoring desk
  http://127.0.0.1:8766
  repo   C:\Users\gmhai\Downloads\files
  shows  docs/shows
  soundserver is expected on 127.0.0.1:8765 — both run at once and normally should
  Art-Net: NOT opened by this process. soundserver.py owns universe 0.
  the desk never says READY. `python -m show.timecode laws` is the file;
  wire_gate.py is the render; the booted server is the room.
```

Useful flags: `--no-browser`, `--port 8767`, `--open inzo_overthinker`
(open a show on boot), `--reload` (development only).

**Run it alongside `soundserver.py`.** That is the designed state, not a
compromise: different port, no audio input device, and **LIGHTDESK never opens
an Art-Net socket** — not behind a flag, not behind a confirmation. Design on
8766, watch the room on 8765.

**Then**: click **OPEN**, pick `docs/shows/inzo_overthinker.timecode.json`. The
WAV named in the show header is fetched and decoded by the browser; a 4½-minute
mix takes a few seconds. Press **Space**.

---

## 2. The screen

```
TRANSPORT   ▶ ‖ ■   clock · bar.beat16 · LOOP · SNAP · SOUND|WIRE · LAYER
            OPEN SAVE DIFF ↶ ↷ HIST   [ARMED/DRAFT chip] [BACKEND] [RIG]
─────────────┬──────────────────────────────────────────┬──────────────
 BROWSER     │ OVERVIEW    whole song, click to locate  │ INSPECTOR
  85 shapes  │ RULER       bars, beats, 1/16, landmarks │  typed per
  19 gestures│ WAVEFORM    3-band colour                │  (track, action)
             │ ONSET RIBBONS  kick snare wub vocal lead │ ──────────────
             │ TRACKS + LANES  9 tracks, the cue lanes  │ BEAM SPACE
             │ LANE STACK  step grid ↔ step string      │  fidelity 1
─────────────┴──────────────────────────────────────────┴──────────────
 LAW RAIL   60 rows live on a 250 ms debounce · chips · click a row
 STATUS
```

* **BROWSER** — all 85 bench-catalogued wheel shapes with their glyphs, both
  taxonomies (safety `tall 62 / line 11 / fanlike 11 / dot 1`; chop family
  `fanlike 73 / line 11 / dot 1`), and the 19 gesture macros. Open it from a
  pattern cell and it becomes the **chop filter** — from `fan` it offers
  **71 legal targets**, 12 cross-family, 1 refused.
* **LANE STACK** — the step sequencer. The grid and the step string are one
  value, editable from either side. Findings from the server are drawn on the
  lane they belong to.
* **BEAM SPACE** — both laser units in room space at the playhead, exact: the
  Y band, the hatched marked floor, the authored-vs-rendered outline when a
  `tall` shape is being shrunk, and the live CH1–CH16 byte strip. It reads
  `SOUND t · WIRE t−0.075` — the schedule lead, applied **in the view only**,
  never written to the file.
* **LAW RAIL** — all 60 law rows, re-run ~250 ms after every edit. This is the
  engine's own `check_laws()`, not a copy.

---

## 3. Keyboard map (verified in the browser)

| key | action |
|---|---|
| `Space` | play / pause |
| `Home` / `End` | go to start / end |
| `,` | skip to start |
| `←` / `→` | nudge the playhead |
| `Alt`+`←`/`→` | nudge SELECTED cues ±1 subdivision |
| `Shift`+`←`/`→` | nudge selection ±1 DMX frame (25 ms) |
| `↑` / `↓` | previous / next cue (selects it) |
| `[` / `]` | previous / next onset in the focused lane |
| `Ctrl`+`[` / `]` | previous / next section boundary |
| `Q` | cycle the snap target (defaults to `ONSET:kick`) |
| `S` | snap selection to the playhead |
| `L` | label the selected cue |
| `R` | loop the current section |
| `1`–`0` | drop the palette entry in that slot at the playhead |
| `M` / `Alt`+`M` | mute focused track / unmute all (session only, never saved) |
| `Y` / `Alt`+`Y` | solo focused track / clear solos |
| `Ctrl`+`D` | duplicate selection at +1 bar |
| `Ctrl`+`C` / `V` / `X` | copy / paste at playhead / cut |
| `Ctrl`+`Z` / `Ctrl`+`Shift`+`Z` | undo / redo |
| `Ctrl`+`S` / `Ctrl`+`Shift`+`S` | save / save as |
| `Ctrl`+`A` | select all in the focused track |
| `F` | fit the whole song |
| `Z` | zoom to selection |
| `Ctrl`+wheel / `Shift`+wheel | zoom at pointer / scroll |
| `Alt`+`1`/`2`/`3` | focus STATEMENT / TICK / GESTURE layer |
| `W` | toggle the WIRE rows |
| `G` | run the laws now and focus the rail |
| `Tab` / `Shift`+`Tab` | next / previous inspector field |
| `Esc` | cancel drag / clear selection |
| **`Ctrl`+`.`** | **PANIC — stop transport, clear any rig park, blank the preview** |

---

## 4. What M1 does

Measured on this tree, in a real browser, on
`docs/shows/inzo_overthinker.timecode.json` (725 source cues → 1386 expanded
events → 1400 dispatched):

* **Opens the six shipped shows** and draws them: overview, ruler, 3-band
  waveform, five onset ribbons, nine track headers with their cue counts
  (`lasers 493 · movers 93 · ceiling 75 · triangle 46 · look 10 · accent 5 ·
  room 3`), and the cue lanes.
* **Plays** the WAV on the Web Audio device clock at **0.999× realtime**, with
  the beam space repainting from the engine's own schedule at the playhead.
* **Edits** through one typed, invertible, journalled operation set
  (`cue.add/remove/move/set_param/set_label/set_dur`, `state.set_dim`,
  `gesture.set_param`, `lane.set_steps/set_field`, `section.*`). Every
  mutation is verified by the real loader before it is kept; a refusal leaves
  the document byte-identical and shows the engine's own sentence.
* **The law rail is live.** Author an unrenderable shape name and it goes from
  `0 failed` to `2 failed` (L8 *pattern changes hide in the dark*, L11 *every
  authored name renders ≥ 1 byte*) in about 1.7 s; undo and it goes back.
* **Round-trips byte-stably.** Open → save with no edit is byte-identical on
  all six shipped shows. A one-value edit produces a two-line diff.
* **Saves a file the engine runs.** After an edit and a save,
  `python -m show.timecode validate` exits 0 with no ERROR and `laws` reports
  `READY: 0 failed, 1 warned`. Saving a published show re-runs `expand` and
  `precompute` automatically (R2); saving a draft keeps the `_` prefix and can
  never arm.
* **Degrades loudly.** It boots with soundserver down, with no sidecar, with no
  annex and with `wire_drive.py` absent; each is a named chip, not a crash.
* **Never says READY.** It prints the commands that do
  (`show.timecode laws`, `wire_gate.py`, the booted server).

---

## 5. What M1 does NOT do yet

* **No room view and no full render.** Movers, the ceiling rows and the
  triangle are drawn as *cues on a timeline*, never as light. `W` turns the
  WIRE rows on and says "nothing has been rendered yet, so they are stale by
  construction" — that honesty rule (R17) is deliberate: the desk does not draw
  a beam it has not rendered. The render service (`lightdesk/engine/render.py`)
  is built and tested but the M2 UI that consumes it is not.
* **No curve view in practice.** `curves.js` mounts lazily on hover over the
  lane stack; the drawn corridors and the cost readout are M2.
* **No composite laser-clip panel.** `web/js/laserclip.js` is written and
  correct against its neighbours' signatures but is **not mounted** — it is the
  M2 clip editor. In M1 the same three surfaces are reachable as three panes
  (browser, lane stack, beam space).
* **No stem lanes, no presets, no favourites, no tap-to-place, no drop
  template** (`D` says so).
* **No annex editing** — `<song>_timeline.json` is read-only by design.
* **No `_build_<song>.py` emission, no recipes, no set lists** (M3).
* **No Art-Net, ever.** SHOW ON RIG needs a new soundserver endpoint and is out
  of scope.

---

## 6. Known rough edges

1. **The gesture palette and the shape browser can be pushed but not driven.**
   Picking a shape or dropping a gesture emits an event the shell logs; it does
   not yet insert a cue. Use the inspector and the lane stack to author.
2. **Two lane-stack affordances emit a cue the loader will refuse**: *author to
   t_s* on an off-grid onset cell, and the curve view's commit. They build a
   `lasers.step` cue with `params` the grammar does not accept, so you get an
   honest refusal and an unchanged document — but no cue. Fix belongs with the
   lane-stack builder.
3. **A cold boot with no show open logs one `404` in the browser console.**
   That is `/api/project` answering "no project is open". Harmless; the BACKEND
   chip no longer miscounts it as a missing route.
4. **The BEAM SPACE pane shows its title twice** — once from the shell's pane
   chrome and once from the module's own header.
5. **The OPEN dialog labels each show by its full path**, not by its key.
6. **Saving writes `docs/shows/<song>.lightdesk.json`** — the editor's sidecar
   (view state, uids, notes). It is advisory in full and is dropped and
   reported if the show's sha moves under it.
7. **`M`/`Y` mute and solo are session-only.** They die with the tab and are
   refused if anything tries to persist them; a muted track that silently
   shipped is a bug class this repo has already paid for.
8. **Law-rail latency grows with edit rate** — 0.3 s on a clean open, 1.2–2.1 s
   while editing, on a 725-cue show. It is debounced, not incremental.

---

## 7. Verification

```
.venv\Scripts\python.exe tests\test_lightdesk_io.py         # the document
.venv\Scripts\python.exe tests\test_lightdesk_edits.py      # the operations
.venv\Scripts\python.exe tests\test_lightdesk_catalog.py    # the library
.venv\Scripts\python.exe tests\test_lightdesk_laser.py      # the laser half
.venv\Scripts\python.exe tests\test_lightdesk_backend.py    # audio, annex, routes
.venv\Scripts\python.exe tests\test_lightdesk_render.py     # render parity
.venv\Scripts\python.exe scripts\check_lightdesk.py         # the front end
```

All seven are green, as are the 13 pre-existing suites and
`scripts\check_dashboard.py`.

**One caveat on render parity, and it is an engine-side one, not the desk's.**
`lightdesk/engine/render.py` is byte-identical to a plain
`wire_drive.render()` — same frame count, same `wire_sha`, same per-surface
shas, on the whole of `levity_postman` and `crankdat_type_shit`. But **a whole-
show render is not reproducible across renders inside one process**: run 1 and
run 2 of the *same* show give different wire, in the plain harness as much as
in the desk, and `wire_drive.reset_room_state()` does not close the gap. The
recorded `logs/gate/wire_metrics*.json` hashes are run-2 (warm) values, so
`test_lightdesk_render.py` group 1(b) passes only because group 1(a) warms the
process first. Reproduce with:

```
.venv\Scripts\python.exe -c "import sys;sys.path[:0]=['.','logs/gate/wire_harness'];
import show.timecode as tc, wire_drive as wd
s=tc.load_show('docs/shows/levity_postman.timecode.json'); c=wd.load_cached(s)
for i in range(3):
    wd.reset_room_state(); print(i+1, wd.render(s,c)[0].wire_sha()[:16])"
```

Until that is closed, treat the recorded gate hashes as warm-run artifacts and
`wire_gate.py` as the authority on the room — which is what the desk already
tells you.
