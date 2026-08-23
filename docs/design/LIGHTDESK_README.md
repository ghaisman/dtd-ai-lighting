# LIGHTDESK — read this in two minutes

**What it is.** A local authoring desk for timecoded laser shows. It opens a
WAV and a `docs/shows/<song>.timecode.json`, draws the music and the show over
one ruler, plays them together, and writes the show file back **byte-stably**
so the shipped engine runs it unmodified. It is a front end for an engine that
already exists — every cap, byte, law row and refusal on screen is a call into
`show/timecode.py`, `dmx/*` and `logs/gate/wire_harness/wire_drive.py`.

The build contract is `docs/design/LIGHTDESK.md`. This file is the operating
manual for what shipped, verified by running it. The interface is the UX2
redesign specified in `docs/design/UX2.md` and verified on screen in
`logs/gate/lightdesk_ux2.json`.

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

**Then**: the first screen lists the shows by artist and title — click
*INZO - Overthinker*. The WAV named in the show header is fetched and decoded
by the browser; a 4½-minute mix takes a few seconds. Press **Space**, click a
cue to edit it, press **?** for every key.

---

## 2. The screen

**Three regions at rest** — a command bar, the stage, a status line. Every
other surface appears when it has something to say and leaves when it does
not. `docs/design/UX2.md` is the specification; this is what shipped.

```
+- COMMAND BAR  48 px -------------------------------------------------------+
| >  00:00.011 / 4:28  bar 0.0.06     INZO - Overthinker  ARMED  saved       |
|                                     LOOP off   snap kick hits          ... |
+- STAGE  90.4 % of the window ----------------------------------------------+
| overview - the whole song, the section bands, drag the view window         |
| MUSIC TIME | ruler - bars, 1/16 ticks at close zoom, anchors               |
| stems      | waveform - 3-band colour, 150 px                              |
| kick..lead | onset lanes - six, labelled in the gutter                     |
| LOOK    10 |                                                               |
| MOVERS  93 | cue lanes - 628 px, the whole song on screen                  |
| LASERS 493 |                                                               |
| lasers: all|                                                               |
| CEILING 75 |                                                               |
| ...        |                                                               |
| 2 empty tracks - moment, ceremony                              show v      |
+- STATUS LINE  56 px -------------------------------------------------------+
| 60 checks . 1 warning   contrast ...   2.3 % of cues cannot fire  checks v |
| opened INZO - Overthinker - 725 cues, 1386 events    undo     ? for keys   |
+---------------------------------------------------------------------------+
```

**Select something and the context panel arrives** on the right (380 px):
`CUE` types itself from the backend’s `track_actions`, `SHAPES` is the
85-shape browser and the 19 moves, `BEAM` is both laser units in room space at
the playhead. Select a **laser** cue that has lanes and the **LASER DETAIL**
drawer arrives along the bottom of the stage (200 px) with the step grid, the
step string and the symmetry lanes.

The stage never drops below **57 %** of the window, even with the panel *and*
the drawer open; at rest it is **90.4 %** (1920×1080) and **89.8 %**
(1440×900). Nothing floats: the show switcher, the checks sheet, the
keyboard sheet and `Ctrl+K` **take over the stage** and hand it back on `Esc`.

**The first screen** is the welcome stage — the wordmark, one sentence
about what the desk is, the six ARMED shows by artist and title (drafts behind
one disclosure that says why), and the three things you need next: *Space
plays · click a cue to edit it · ? shows every key*.

---

## 3. Where everything lives

Nothing was cut in the UX2 redesign: about 25 top-bar controls and five
permanent panels became 19 controls and three regions. This is the map. Every
row is one or two clicks from the resting screen, and most have a key as well.

| what you want | where it is | key |
|---|---|---|
| play / pause | the play button, first in the command bar | `Space` |
| stop, back to the start | the desk menu | `,` |
| the clock, bars, output time | the clock is a button: it cycles what the small line says | — |
| open a show | click the show title | `Ctrl+O` |
| save | click the save chip (`saved` / `3 unsaved`) | `Ctrl+S` |
| publish (drop the `_`, arm it) | click the `ARMED` / `DRAFT` chip | — |
| undo / redo | the status line writes the last action and is the button | `Ctrl+Z` / `Ctrl+Shift+Z` |
| loop the section | `LOOP` in the command bar | `R` |
| snap target and strength | click `snap` — the popover holds both | `Q`, `Shift+Q` |
| MUSIC TIME / OUTPUT TIME | the pill in the ruler’s own gutter | `T` |
| stem lanes | `stems` in the waveform’s gutter | — |
| laser layer filter (looks / beat hits / moves) | the `lasers: ...` chip on the LASERS track header; click cycles | `Alt+1/2/3` |
| mute / solo a track | hover a track header, or the `show` menu at the foot of the stage | `M` / `Y`, `Alt+M` / `Alt+Y` |
| the tracks with no cues | the `2 empty tracks - ...` row at the foot of the stage | — |
| the 85 shapes and the 19 moves | context panel, `SHAPES` tab | `B` |
| what the fixture can and cannot do (ZQ03251) | `?` in the panel’s tab row, and the desk menu | — |
| the beam view | context panel, `BEAM` tab | `V` |
| preview detail (was *fidelity 1*) | desk menu, *Preview detail...* | — |
| the step grid, the step string, the curves | the LASER DETAIL drawer | `E` |
| all 60 checks, grouped, failures already open | the checks sheet | `G` |
| the check meters and the header chips | checks sheet, `METERS` / `HEADER` | `G` then the tab |
| run the checks now | checks sheet, *Check now* | `G` |
| the cue sheet | checks sheet, or the desk menu | — |
| how to certify this show (the commands) | the checks sheet footer, with copy buttons | `G` |
| audio delay for your own speakers | desk menu, *Audio delay...* | — |
| compare with the saved file | desk menu, *Compare with saved file* | — |
| history | desk menu, *History...* | — |
| connections (backend, rig) | desk menu, *Connections*; a broken one also shouts in the status line | — |
| anything at all, by name | the command palette — menu items, shows and check rows | `Ctrl+K` |
| the keyboard map | `? for keys` in the status line | `?` |
| hide the panel and the drawer, keep the selection | — | `\` |

---

## 4. Keyboard map (verified in the browser)

| key | action |
|---|---|
| `Space` | play / pause |
| `,` | stop and go back to the start |
| `Home` / `End` | jump to the start / the end |
| `R` | loop the section under the playhead |
| `<-` / `->` | step by the snap subdivision |
| `up` / `down` | previous / next cue on the focused track |
| `[` / `]` | previous / next transcribed hit |
| `Ctrl`+`[` / `]` | previous / next section boundary |
| `F` | fit the whole song |
| `Z` | zoom to the selection |
| `Ctrl`+wheel / `Shift`+wheel | zoom at the pointer / scroll through time |
| click | select a cue |
| `Ctrl`+`A` | select everything on the focused track |
| `Esc` | close what is open, then clear the selection |
| `Ctrl`+`Z` / `Ctrl`+`Shift`+`Z` | undo / redo |
| `Ctrl`+`C` / `Ctrl`+`X` / `Ctrl`+`V` | copy / cut / paste at the playhead |
| `Ctrl`+`D` | duplicate the selection |
| `Delete` | delete the selection |
| `Shift`+`<-`/`->` | nudge the selection by one output frame |
| `Alt`+`<-`/`->` | nudge the selection by one subdivision |
| `S` | snap the selection to the playhead |
| `L` | label the selected cue |
| `Enter` (in a field) | commit the value you just typed |
| `Tab` / `Shift`+`Tab` | next / previous inspector field |
| `1`-`0` | drop the palette entry in that slot at the playhead |
| `Q` / `Shift`+`Q` | cycle the snap target / the snap strength |
| `T` | MUSIC TIME / OUTPUT TIME |
| `O` | onset lanes on / off |
| `B` | the shapes panel |
| `V` | the beam view |
| `E` | the LASER DETAIL drawer |
| `\` | hide the panel and the drawer, keep the selection |
| `W` | the output (WIRE) rows |
| `M` / `Alt`+`M` | mute the focused track / unmute everything (session only) |
| `Y` / `Alt`+`Y` | solo the focused track / clear solos (session only) |
| `Alt`+`1`/`2`/`3` | lasers: looks / beat hits / moves |
| `G` | the checks sheet, and run them now |
| `Ctrl`+`K` | go to anything — menus, shows, check rows |
| `Ctrl`+`O` / `Ctrl`+`S` / `Ctrl`+`Shift`+`S` | open / save / save as |
| `Ctrl`+`Shift`+`P` | run precompute |
| `?` | the keyboard sheet |
| **`Ctrl`+`.`** | **PANIC — stop transport, clear any rig park, blank the preview** |

Every M1 binding is unchanged. UX2 added only keys that were unbound.

---

## 5. What M1 does

Measured on this tree, in a real browser, on
`docs/shows/inzo_overthinker.timecode.json` (725 source cues → 1386 expanded
events → 1400 dispatched):

* **Opens the six shipped shows** and draws them: overview with the section
  bands, ruler, 3-band waveform, six onset lanes, seven track headers with
  their cue counts (`lasers 493 · movers 93 · ceiling 75 · triangle 46 ·
  look 10 · accent 5 · room 3`; the two tracks with no cues fold into one
  row), and the cue lanes.
* **Shows the whole song.** After `F`, 100 % of the fitted song is inside the
  visible column at both 1920×1080 and 1440×900 — M1 drew 22 % of it past
  the right edge, where it could be neither seen nor clicked.
* **Types the inspector.** Selecting a cue renders its parameters from
  `track_actions[track].actions[action]`: every (track, action) pair present in
  `inzo_overthinker` renders 2–13 typed fields and no error. M1 rendered one
  red sentence for every cue on every show.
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

## 6. What M1 does NOT do yet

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

## 7. Known rough edges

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
4. *(fixed in UX2)* the beam pane's duplicated title is gone — the tab is the
   title.
5. *(fixed in UX2)* the show list leads with artist and title; the path is a
   tooltip, and drafts sort behind one disclosure that says why they can never
   arm.
6. **Saving writes `docs/shows/<song>.lightdesk.json`** — the editor's sidecar
   (view state, uids, notes). It is advisory in full and is dropped and
   reported if the show's sha moves under it.
7. **`M`/`Y` mute and solo are session-only.** They die with the tab and are
   refused if anything tries to persist them; a muted track that silently
   shipped is a bug class this repo has already paid for.
8. **The context panel can end in blank space.** A cue with few parameters
   (`lasers.gesture`, `lasers.arm`) leaves the lower part of the 380 px panel
   empty — up to about 360×500 px. The panel's foot still names the three
   ways out (`B` shapes, `V` beam, `E` laser detail, `\` hide), so it is quiet
   rather than broken, but it is the one UX2 pixel-budget rule the build
   misses.
9. **`contrast not measured`** in the status line is honest, not broken: this
   show's `check_laws()` run publishes no `meters` block, and the desk will not
   read a number out of a sentence to fill the slot. Click it and it names the
   lines contrast would be measured against.
10. **Law-rail latency grows with edit rate** — 0.3 s on a clean open, 1.2–2.1 s
   while editing, on a 725-cue show. It is debounced, not incremental.

---

## 8. Verification

```
.venv\Scripts\python.exe tests\test_lightdesk_io.py         # the document
.venv\Scripts\python.exe tests\test_lightdesk_edits.py      # the operations
.venv\Scripts\python.exe tests\test_lightdesk_catalog.py    # the library
.venv\Scripts\python.exe tests\test_lightdesk_laser.py      # the laser half
.venv\Scripts\python.exe tests\test_lightdesk_backend.py    # audio, annex, routes
.venv\Scripts\python.exe tests\test_lightdesk_render.py     # render parity
.venv\Scripts\python.exe scripts\check_lightdesk.py         # the front end
```

All seven are green after the UX2 rebuild — `check_lightdesk.py` reports
**23 files, 248 passed, 0 failed** — as are `scripts\check_dashboard.py`
(51 passed) and the pre-existing suites. `python -m show.timecode validate`
exits 0 and `laws` reports `READY: 0 failed, 1 warned` on
`inzo_overthinker`, and open → save with no edit is byte-identical on all
six shipped shows.

The UX2 evidence — before/after screenshots at both window sizes, the
close-ups, and the raw measurement JSON — is in `docs/design/ux/`, and the
acceptance record is `logs/gate/lightdesk_ux2.json`.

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
