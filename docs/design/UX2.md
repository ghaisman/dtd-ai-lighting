# UX2 — the LIGHTDESK redesign

**Status.** Specification, ready to build. Written after driving the shipped
M1 desk in headless Chrome over CDP against the real 725-cue
`docs/shows/inzo_overthinker.timecode.json` and its WAV, screenshotting it at
two window sizes, and measuring the result. Every number below was taken off
the running app, not read out of the source.

**The complaint, verbatim.** *"the interface is extremely confusing and
cluttered. Make it more intuitive, less crowded. You can give up on the
original aesthetic if necessary."*

**Scope.** `lightdesk/web` (markup, CSS, JS). No backend route needs to
change; no engine file is touched. `scripts/check_lightdesk.py` and the six
`tests/test_lightdesk_*.py` suites stay green — the baseline was re-run
before this spec was written and is green today (structural check: 22 files,
231 passed, 0 failed, ALL GREEN; six suites exit 0).

**Nothing is cut.** Every capability on the M1 surface survives. §5 is the
table that proves it: control → new home → how to reach it. If a row is
missing from that table, the redesign is not done.

---

## 0. THE EVIDENCE

All screenshots are in `docs/design/ux/`, captured 2026-08-23 against the
running desk on port 8766 with `inzo_overthinker` open (725 source cues,
1386 expanded events; laws green: 60 rows, 0 failed, 1 warned).

| file | what it shows |
|---|---|
| `before-1920x1080-default.png` | the default screen at 1920×1080, show open |
| `before-1440x900-default.png` | the same at 1440×900 — panes overlap, half the timeline is gone |
| `before-closeup-topbar.png` | the whole top bar |
| `before-closeup-topbar-left.png` | transport, clocks, file row at 3× |
| `before-closeup-topbar-right.png` | snap through offset, and the empty right half of row 2 |
| `before-closeup-centre.png` | the six-canvas centre stack, full height |
| `before-closeup-centre-top.png` | overview + ruler + waveform + ribbons; the duplicated section labels |
| `before-closeup-browser.png` | the browser pane: truncated prose, colliding modules, clipped chips |
| `before-closeup-right.png` | the right pane with nothing selected — 92.5% black |
| `before-closeup-right-selected.png` | the right pane with `lasers.step #133` selected — the inspector's red failure |
| `before-closeup-lanestack.png` | the lane stack — overlapping labels, a truncated sentence, a clipped row |
| `before-closeup-lawrail.png` | the law rail — 68 rows in a 137 px window |
| `before-1920x1080-laser-selected.png` | the whole screen with a laser cue selected |
| `before-firstrun-1920x1080.png` | what a person sees before opening anything |
| `before-1920x1080-overflow-fixed-probe.png` | the same screen with one CSS declaration changed — see §1.6 |

Raw measurements: `measure-1920.json`, `measure-1440.json`,
`measure-1920-laser-selected.json`, `measure-firstrun-1920x1080.json`,
`measure-titles.json`.

---

## 1. WHAT IS ACTUALLY ON THE SCREEN — MEASURED

### 1.1 Counts at rest

Show open, nothing selected, 1920×1080, nothing hovered:

| thing | count |
|---|---|
| interactive controls visible (`button`, `select`, `input`, focusable) | **94** |
| — of them in the top bar | **19** (plus 2 status chips, 2 clocks, a wordmark, 2 readouts and 5 static labels = **31 elements in the header**) |
| — of them in the track-header column | **27** (a ▾, an M and a Y on each of 9 tracks) |
| distinct panels / regions | **7** (top bar, browser, centre, lane-stack pane, right pane, law rail, status bar) |
| `canvas` elements visible | **13** (6 of them stacked in the centre column) |
| visible words on screen | **1338** |
| law rows mounted | **68** |
| elements carrying a `title` tooltip | **745** |
| distinct `font-size` values in the whole stylesheet | **7**, of which **80 of 91 declarations (88%) are 9 px or 10 px** |

At 1440×900: 92 controls, 1190 words, and the right pane draws *on top of*
the lane stack (`before-1440x900-default.png`).

### 1.2 Where the pixels go

Measured by intersecting each region's bounding box with the visible column
and counting pixels in the PNG. "near-black" = luminance at or below 14/255.

**1920×1080** (2,073,600 px):

| region | share of window | near-black |
|---|---|---|
| **timeline + waveform** (overview, ruler, waveform, onset ribbon, cue lanes) | **34.4%** | — |
| — overview | 2.9% | 0.0% |
| — ruler (visible part) | 1.8% | 13.0% |
| — waveform (visible part) | 5.8% | 8.4% |
| — onset ribbon (visible part) | 4.2% | 79.4% |
| — cue lane canvas (visible part) | 19.7% | 11.9% |
| top bar | 6.1% | 87.0% |
| browser pane | 9.2% | 88.9% |
| track-header gutter above the lanes (pure black, 208 × 266) | 2.7% | 100% |
| lane-stack pane | 10.6% | 82.9% |
| right pane (inspector + beam space) | **13.5%** | **92.5%** |
| — inspector alone | 8.6% | **94.6%** |
| law rail | **15.8%** | **91.0%** |
| status bar | 1.9% | 92.9% |
| **whole window** | 100% | 64.9% |

**1440×900** (1,296,000 px):

| region | share of window |
|---|---|
| **timeline + waveform** | **22.8%** |
| chrome (top bar, browser, lane-stack pane, right pane, law rail, status) | **67.5%** |

On a 1440×900 laptop the thing the user is working on gets under a quarter of
the screen and the furniture gets two thirds.

### 1.3 The law rail shows 6.8% of itself

`#law-rows` has `scrollHeight` **2020 px** inside a `clientHeight` of
**137 px**. It occupies 15.8% of the window (19.0% at 1440×900) to display
**four** of its 68 rows. The rest is behind a scrollbar nobody sees, in a
region that is 91% black.

### 1.4 There is no type hierarchy

91 `font-size` declarations across `lightdesk.css` + `laser.css`:

```
41 × 10px    38 × 9px    7 × 11px    2 × 12px    1 × 8px    1 × 19px    1 × 25px
```

Two sizes above 12 px in the entire product: the clock and the wordmark.
Everything else — panel titles, cue labels, law rows, the engine's own
sentences, the 85-shape catalogue, the section names — is 9 or 10 px.

### 1.5 The secondary text fails contrast

Every secondary label (`.lbl`, `.ro`, `.hint`, `.kv .k`, `.pane-title`,
`.host-empty`) and every panel border is `--phosphor-dim` `#0d4f29` on
`--panel-bg` `#050a07`: **2.06 : 1**. AA for body text is 4.5 : 1; a 1 px
border needs about 3 : 1 to read as a boundary at all. At 9 px, under a CRT
scan-line overlay, at 2.06 : 1, panel titles and panel edges are invisible —
which is why the screen has no visible grouping and reads as one
undifferentiated field of green.

### 1.6 22% of the timeline is drawn off the edge of the screen

A bug, and the single biggest reason the desk feels cramped. Probed live in
the running app:

```
as shipped                                    #timeline-body 1627   #wave-wrap 1627   #lane-canvas 1417   #center 1312
lane-stack pane display:none                  #timeline-body 1312   #wave-wrap 1312   #lane-canvas 1102   #center 1312
#center { grid-template-columns: minmax(0,1fr) }
                                              #timeline-body 1312   #wave-wrap 1312   #lane-canvas 1102   #center 1312
```

`#center` is a grid with `grid-template-rows` but no
`grid-template-columns`, so its single implicit column is sized `auto` — to
**max-content**. One un-wrapping diagnostic string in the lane-stack pane
(`mirror @ 5.334 → unison @ 26.668 → mirror @ 47.668 → …`) blows that column
out to **1627 px inside a 1312 px container** and drags the ruler, the
waveform, the onset ribbon and the cue lanes 315 px past the right edge with
it.

Consequence, measured immediately after pressing **F** (fit the whole song):

```
AFTER fitAll:  canvasW 1417   visW 1103   frac 0.779   t0 0   t1 268   dur 268
```

**After "fit the whole song", 22.1% of the song — 59 seconds of a 4:28 track
— is drawn outside the visible column and can be neither seen nor clicked.**
At 1440×900 the loss is roughly 44%. Compare
`before-1920x1080-default.png` (the ruler stops at bar 66) with
`before-1920x1080-overflow-fixed-probe.png` (bar 84): the same app, with
`grid-template-columns: minmax(0, 1fr)` set on `#center` and nothing else
changed.

### 1.7 The inspector has never worked

`before-closeup-right-selected.png`. Select any cue and the inspector — the
primary parameter-editing surface, 8.6% of the window — renders one red
sentence and 700 px of black:

> `no action table from the backend — the inspector cannot type itself. GET /catalog/actions is missing.`

The route is not missing. `GET /api/catalog` returns `track_actions`, and
`store.js:166` assigns it to `state.actions`. But the payload is shaped

```
track_actions.lasers = { actions: {cue, dim, arm, state, pattern, gesture, step}, lanes, enabled, reason }
```

and `inspector.js:123` reads

```js
const spec = ((store.state.actions || {})[c.track] || {})[c.action];
```

which looks for `track_actions.lasers.step`, finds `undefined`, and bails. It
needs `...[c.track].actions[c.action]`. **One missing level of indexing means
no cue on any show has ever shown a single editable parameter.** UX2 fixes
it; that is not a new feature, it is the panel doing its declared job.

### 1.8 Every label a newcomer cannot decode

Taken off the screen, not off the source:

`SOUND` / `WIRE` · `TIME` · `LAYER` · `STMT` · `TICK` · `GEST` · `SNAP` ·
`ONSET:kick` · `strong / near / off` · `OFFSET 11 ms` · `DIFF` · `HIST` ·
`ARMED` · `DRAFT = _-prefixed and can never arm` · `BACKEND OK` · `RIG OFF` ·
`COVERAGE 2.3 %` · `KEY OK` · `ANCHORS FRESH` · `ANNEX OK` · `WIRE FRESH` ·
`LANE STACK` · `BEAM SPACE` · `fidelity 1 · exact at the playhead` ·
`schedule + preview_extent` · `symmetry mirror` ·
`SOUND 0.011 s · WIRE −0.064 s (lead 75 ms, shown — never written)` ·
`not authorable — CH14 33..127` · `THE BAND — CH14 8..32 · 25 values of 128` ·
`safety class tall 62 / line 11 / fanlike 11 / dot 1` ·
`chop family fanlike 73 / line 11 / dot 1` · `authorable / refused` ·
`user-observed / inferred` · `759 wire rows · 128 dark · 14.9233 s gate` ·
`unit both` · `canon_offset` · `write-on substitute (CH16 draw is still refused)` ·
`L2 / L4 / L13 / L17 / L18` used as row identity · `RUN LAWS` · `CUE SHEET`.

Forty-plus terms, none explained on screen, all the same size and colour as
everything else.

---

## 2. DIAGNOSIS — the named failures

Not "it is cluttered". Eleven specific failures, each with the evidence.

**D1 — Nothing has rank, so everything competes.**
88% of the stylesheet's type is 9–10 px; secondary text and every panel
border sit at 2.06 : 1. The clock (25 px) and the wordmark (19 px) are the
only two things with visual weight, and neither is a thing you act on. The
result is 1338 words at one size in one colour: the eye has no entry point
and scans linearly, which is what "confusing" feels like from the inside.
*Evidence: §1.4, §1.5, `before-1920x1080-default.png`.*

**D2 — The most important number in the app is the least visible thing on
the screen.** The contract calls COVERAGE "the single most important number
in the app" (§4.5.5). On screen it is `COVERAGE 2.3 %` — a 9 px chip in the
bottom-left corner of a 91%-black rail, rendered identically to `ANNEX OK`.
*Evidence: `before-closeup-lawrail.png`.*

**D3 — Permanent panels that are almost always empty.**
The right pane is 13.5% of the window and 92.5% near-black; the inspector
alone is 8.6% and 94.6% black. The law rail is 15.8% and 91% black while
hiding 93% of its own content. Two of nine tracks (`MOMENT 0/0`,
`CEREMONY 0/0`) have zero cues on this show and still hold full-height rows
with three buttons each. Emptiness at this scale does not read as calm — it
reads as a screen full of things that failed to load.
*Evidence: §1.2, §1.3, `before-closeup-right.png`, `before-closeup-centre.png`.*

**D4 — Occasional controls are permanently resident.**
`OFFSET` nulls the operator's own audio-output latency: set once per machine,
never during a session — it is a slider and a readout in the top bar.
`STEMS` is four toggles for a display option. `SNAP` is two adjacent selects.
`TIME` (SOUND/WIRE) labels the ruler and nothing else, and lives 900 px away
from the ruler. `LAYER` filters laser cues only, and lives nowhere near the
laser track. `DIFF` and `HIST` are inspection actions, not editing actions.
That is 11 of the top bar's 19 controls that a person touches less than once
per session.
*Evidence: `before-closeup-topbar-left.png`, `before-closeup-topbar-right.png`.*

**D5 — The eye lands in the wrong place.**
The brightest, largest, highest-contrast object on the screen is the
transport clock in the top-left. The second is the overview strip, which is
85.5% ink — a solid band of saturated green with the section names in caps.
The waveform, which is what the person is reading, is third. The cue lanes —
where the work happens — are fourth, and are painted *behind* translucent
red/green section tints that compete with the cue blocks themselves. The eye
should land on the playhead in the waveform and travel down into the lanes.
It lands on a clock.
*Evidence: `before-closeup-centre-top.png`.*

**D6 — Duplication.** Section names are drawn twice, 60 px apart, in the
overview band (`WATTS_INTRO SUB_GROOVE BUILD1 DROP1`) and again in the ruler
(`watts_intro sub_groove build1 drop1`). The BEAM SPACE title is printed
twice — once by the shell's pane chrome, once by the module's own header
(a known M1 rough edge, #4). The current bar/beat is in the top bar and again
in the ruler. `M`/`Y` mute/solo buttons are repeated 18 times down the track
column when at most one track is muted at a time.
*Evidence: `before-closeup-centre-top.png`, `before-closeup-right.png`.*

**D7 — Text is printed where it cannot be read.** In the cue lanes every cue
carries its label inside its block, so at song-fit zoom the labels overlap
into a smear (`patte`, `pattern bed: movers`, `step Step MOTION (`). In the
lane stack the STATEMENT row prints dozens of `N.N bars pattern color size…`
strings on top of one another; the SYMMETRY row is a wall of
`mirror @ 5.334 → unison @ 26.668 → …` truncated mid-word; the bottom row is
clipped by the pane. In the browser the opening paragraph is cut mid-word at
`per-`, the `wheel` select is cut in half, and the gesture palette's header
overlaps the shape browser's safety-class chips.
*Evidence: `before-closeup-centre.png`, `before-closeup-lanestack.png`, `before-closeup-browser.png`.*

**D8 — The layout does not survive a laptop.** At 1440×900 the right pane
draws on top of the lane stack, the law rail eats 19% of the window, and the
timeline is down to 22.8%. Nothing reflows; the panes are fixed pixel
columns (`--browser-w: 236px`, `--right-w: 348px`, `--law-h: 172px`,
`--head-w: 208px`, `--lanestack-h: 168px`) with a single `1fr` in the middle
that has already lost the argument.
*Evidence: `before-1440x900-default.png`, §1.2.*

**D9 — Dead space in the most valuable column.** A 208 × 266 px block of pure
black sits to the left of the ruler, waveform and onset ribbon — 2.7% of the
window, 100% empty, directly above the editing surface, present only because
those three wraps are indented by `--head-w` to align with the lanes.
*Evidence: `before-closeup-centre-top.png`.*

**D10 — Jargon is the default register.** Forty-plus undecodable terms
(§1.8). Three of them are actively misleading rather than merely opaque:
`SOUND` / `WIRE` (a time *base*, not an audio source); `LAYER` (a laser cue
*filter*, not a stacking order); `fidelity 1` (a preview *detail level*, not
a quality score). And the one sentence that explains the app's central
constraint — the ZQ03251 paragraph — is 9 px, 2.06 : 1, and truncated
mid-word.

**D11 — Two panels are broken and the layout hides it.** The inspector shows
a red failure for every cue on every show (§1.7); one CSS declaration pushes
22% of the timeline off-screen (§1.6). Both survived M1 acceptance because on
a screen this dense nobody can tell a broken panel from a busy one. A
redesign that only rearranged would preserve them.

---

## 3. THE ORGANISING IDEA

### 3.1 The choice: one adaptive layout, not task modes

**Rejected: ARRANGE / DESIGN / REVIEW modes.**

`docs/shows/CHOREO_PROCESS.md` describes the pipeline around this desk —
fetch and verify audio (§1.1–1.2), the verified timeline annex (§1.3), onset
lanes (§1.4), the builder (§1.5), expand → precompute → laws (§1.6), the wire
harness (§1.7), the adversarial critic (§1.8), revise (§1.9), gate on the
real server (§1.10). Those *are* phases, and they look like modes. But only
one of them happens inside LIGHTDESK: **§1.9 Revise.** The desk is where a
punch-list item is answered "item by item with APPLIED / DECLINED and a
measurement after".

Answering one item is not a phase. It is a loop that runs in seconds:

> read the finding → find the instant in the waveform → select the cue →
> change one parameter → look at the beam → look at whether the law flipped →
> play four bars → nudge → move to the next item.

Three of those eight steps live in what a mode scheme would call three
different modes. At second-scale interleaving, a mode switch is not a
navigation aid, it is an interruption: it throws away your framing, your
selection, and your place in the loop, several times a minute. Modes are
right when activities are separated by minutes and share little state.
Here they are separated by seconds and share *all* their state — the
playhead, the selection, and the show.

**Chosen: one layout that adapts to the selection.**

One work surface, permanently. One contextual panel whose *content is
determined by what is selected* and which is not there when nothing is. One
status line that answers "is the show OK" in one sentence and opens into the
full check list on demand.

The adaptation is mechanical and predictable, never clever:

| what is selected | what the context panel shows | what else appears |
|---|---|---|
| nothing | nothing — the panel is closed, the stage is full width | — |
| a section | the section's name, kind, rank, span | — |
| a cue on any track | that cue's parameters, typed from `track_actions` | — |
| a **laser** cue that has lanes | the same, plus the **Beam** tab live at the playhead | the **Laser detail** drawer along the bottom of the stage |
| a failing check (clicked in the checks sheet) | the offending cues, selected on the timeline | — |

The three activities the brief names map onto that without a switch:
*placing and nudging* is the stage with the panel closed; *laser detail* is
the panel plus the drawer, and it arrives because you selected a laser cue,
not because you told the app what you were about to do; *checking the laws*
is one line at the bottom that you press **G** to open.

This also honours the contract's own layout rule (§4.1, "Mamba Black's
principle: **no pop-ups, no overlaying windows**") better than M1 does. M1
already breaks it — the OPEN dialog is a floating modal over a dimmed desk
(`before-firstrun-1920x1080.png`). UX2 has no floating windows at all: the
show switcher and the checks sheet *take over the stage* (they are a state of
the work surface, not a window on top of it), and popovers are anchored,
dismissed by `Esc` or an outside click, and used only for controls you set
and forget. Nothing ever overlays the timeline while the transport is
running or while a drag is in flight.

### 3.2 The three rules underneath it

1. **The stage is never smaller than two thirds of the window.** Every other
   region is a guest and pays rent in pixels.
2. **A region appears when it has something to say.** An empty inspector, a
   zero-cue track, an all-passing law list and an unselected beam view are
   states with a one-line representation, not permanent furniture.
3. **Colour is a signal, not a texture.** Four accents, each with exactly one
   meaning. Everything else is neutral.

---

## 4. THE DEFAULT SCREEN

### 4.1 Wireframe — 1920 × 1080, show open, nothing selected

```
┌────────────────────────────────────────────────────────────────────────────────────────────────┐
│ ▶  0:00.011 / 4:28  ·  bar 1.1     inzo_overthinker ▾  ARMED  saved      LOOP off   kick ▾  ⋯  │ 48
├────────────────────────────────────────────────────────────────────────────────────────────────┤
│ ░░▒▒▓▓██▓▓▒▒░░▒▓█▓▒░▒▓██▓▒░░▒▓█▓▒▒░░▓██▓▒░▒▓█▓▒░░▒▒▓▓██▓▓▒▒░░▒▓█▓▒░▒▓██▓▒░░▒▓█▓▒▒░░▓██▓▒░▒▓█▓▒░│ 40   whole song
│  intro     sub groove    build 1     drop 1      drop 1b    breakdown    return    build 2     │      + sections
├──────────┬─────────────────────────────────────────────────────────────────────────────────────┤
│ MUSIC ⇄  │ 1      5      9     13     17     21     25    ▲29    33     37     41     45   ... │ 26   ruler
├──────────┼─────────────────────────────────────────────────────────────────────────────────────┤
│ waveform │ ▁▂▃▅▇█▇▅▃▂▁▂▄▆█▇▅▃▂▁▄▆█▇▅▃▂▁▂▄▆█▇▅▃▂▁▄▆█▇▅▃▂▁▂▄▆█▇▅▃▂▁▄▆█▇▅▃▂▁▂▄▆█▇▅▃▂▁▄▆█▇▅▃▂▁▂▄▆ │150   waveform
│ stems ▾  │                                    │ playhead                                       │
├──────────┼─────────────────────────────────────────────────────────────────────────────────────┤
│ kick     │ ·   ·   ·   ·    ·· ·   ·   ·   ·  │ ·· ·   ·   ·   ·    ·· ·   ·   ·   ·   ·· ·    │ 56   onsets
│ snare    │   ·   ·   ·   ·    ·· ·   ·   ·   ·│  ·· ·   ·   ·   ·    ·· ·   ·   ·   ·   ·· ·   │      (6 lanes)
├──────────┼─────────────────────────────────────────────────────────────────────────────────────┤
│ LOOK  10 │ ▊     ▊        ▊       ▊           │▊      ▊         ▊        ▊       ▊             │
│ MOVERS93 │ ▊▊▊  ▊▊▊▊  ▊▊▊  ▊▊▊▊▊  ▊▊▊  ▊▊▊▊  ▊│▊▊  ▊▊▊▊▊  ▊▊▊  ▊▊▊▊  ▊▊▊  ▊▊▊▊▊  ▊▊▊  ▊▊▊▊    │
│ LASERS493│ ████▊███▊████▊███▊████▊███▊████▊███│▊████▊███▊████▊███▊████▊███▊████▊███▊████▊███▊  │ 684  cue lanes
│ CEILING75│  ▊▊   ▊▊▊   ▊▊   ▊▊▊   ▊▊   ▊▊▊   ▊│▊   ▊▊▊   ▊▊   ▊▊▊   ▊▊   ▊▊▊   ▊▊   ▊▊▊   ▊▊   │
│ TRIANGL46│ ▊▊  ▊▊  ▊▊  ▊▊  ▊▊  ▊▊  ▊▊  ▊▊  ▊▊ │ ▊▊  ▊▊  ▊▊  ▊▊  ▊▊  ▊▊  ▊▊  ▊▊  ▊▊  ▊▊  ▊▊     │
│ ROOM   3 │       ▎                            │      ▎                    ▎                    │
│ ACCENT 5 │     ▎        ▎                     │            ▎         ▎              ▎          │
│ 2 empty tracks — moment, ceremony                                                        show ▾ │ 22
├────────────────────────────────────────────────────────────────────────────────────────────────┤
│ ✓ 60 checks · 1 warning        contrast 5.73×        2.3% of cues can't fire at the start   ⌄  │ 30
│ opened inzo_overthinker — 725 cues, 1386 events                            ? for keys      ⌄  │ 26
└────────────────────────────────────────────────────────────────────────────────────────────────┘
```

Column widths: track-name column **132 px** (was 208); stage **1920 px**
(was 1312 with 315 px of it off-screen).

### 4.2 Wireframe — a laser cue is selected

```
┌───────────────────────────────────────────────────────────────────┬────────────────────────────┐
│ command bar                                                       │  CUE   SHAPES   BEAM       │ 48
├───────────────────────────────────────────────────────────────────┤  ────                      │
│ overview                                                          │  lasers · step  #133       │
│ ruler                                                             │  bar 33.1  ·  1:08.402     │
│ waveform                                     ← 1540 px →          │                            │
│ onsets                                                            │  label   drop 1 ride       │
│ cue lanes  (the selected cue outlined, its row raised)            │  pattern fan_04         ▾  │ 976
│                                                                   │  colour  cyan           ▾  │
│                                                                   │  size    0.42  ──●───      │
│                                                                   │  x       0.50  ───●──      │
├───────────────────────────────────────────────────────────────────┤  y       0.31  ──●───      │
│ LASER DETAIL   bars 33–41 · 1/16     grid 16 ▾   unit both ▾   ✕  │  angle   0     ●─────      │
│ pattern  ▓░▓░▓░▓░▓░▓░▓░▓░▓░▓░▓░▓░▓░▓░▓░▓░  200 px                 │                            │
│ colour   ░░▓▓░░▓▓░░▓▓░░▓▓░░▓▓░░▓▓░░▓▓░░▓▓                         │  ▸ symmetry                │
│ size     ▁▂▃▄▅▆▇█▇▆▅▄▃▂▁▂▃▄▅▆▇█▇▆▅▄▃▂▁▂▃▄                         │  ▸ advanced                │
├───────────────────────────────────────────────────────────────────┴────────────────────────────┤
│ status line                                                                                    │ 56
└────────────────────────────────────────────────────────────────────────────────────────────────┘
```

### 4.3 The proportions, as numbers

**1920 × 1080** = 2,073,600 px².

| region | state | px | share |
|---|---|---|---|
| command bar | always | 1920 × 48 | **4.4%** |
| **stage (timeline + waveform)** | context panel closed | 1920 × 976 | **90.4%** |
| status line | always | 1920 × 56 | **5.2%** |
| **stage** | context panel open (380 px) | 1540 × 976 | **72.5%** |
| context panel | when something is selected | 380 × 976 | 17.9% |
| **stage timeline** | panel open **and** laser drawer open (200 px) | 1540 × 776 | **57.6%** |
| laser detail drawer | only for a laser cue with lanes | 1540 × 200 | 14.9% |

Inside the stage, the vertical budget of 976 px:

| band | px | note |
|---|---|---|
| overview + section bands | 40 | full width, no head indent |
| ruler | 26 | |
| waveform | 150 | was 108 |
| onset lanes | 56 | was 78; collapsible to 0 with `O` |
| cue lanes | 684 | was 372 — **+84%** |
| gaps (4 × 5) | 20 | |

**Every worst case beats today's best case.** Today: 34.4% at 1920×1080,
22.8% at 1440×900. UX2's most crowded state — panel open, drawer open — is
57.6%, and the resting state is 90.4%.

**1440 × 900** = 1,296,000 px². Command bar 44 px (4.9%), status line 48 px
(5.3%), stage 808 px tall → **89.8%** closed, **68.6%** with a 340 px panel
open, **52.9%** with the drawer as well. Vertical budget: overview 32, ruler
24, waveform 120, onsets 48, cue lanes 568.

### 4.4 What is visible at rest, exactly

Show open, nothing selected. **Sixteen interactive controls:**

play/pause · the clock (a button: cycles the second field between
`bar.beat`, `0:00.000` and output time) · the show title (opens the show
menu) · the state chip `ARMED`/`DRAFT` (opens publish) · the save state
`saved`/`3 unsaved` (a button: saves) · `LOOP` · the snap button `kick` ·
the overflow `⋯` (the desk menu) · the ruler's `MUSIC ⇄` pill · the
waveform gutter's `stems ▾` · 7 track rows, each one control (the row itself
is the control; ▾, M and Y appear on hover and on focus) · the collapsed
empty-track row · the `show ▾` track menu · the checks line (expands) ·
the status line's `⌄` · `? for keys`.

That is 16, against 94 today.

**Zero panels** other than the stage and the status line. **Six canvases**
(overview, ruler, waveform + its overlay, onsets, lanes + its overlay) —
four distinct time surfaces, against 13 canvases today.

**About 190 visible words**, against 1338.

### 4.5 What each stage band does that it did not do before

* **Overview** — the whole song *and* the section bands, one strip, one set
  of section names (D6). Loses the head indent, gains the full width. The
  view window is a bright rectangle you can drag.
* **Ruler** — bars, the 1/16 ticks at close zoom, anchors as small triangles,
  and **nothing else**. The section names moved up to the overview. Its left
  gutter (previously 208 px of black, D9) carries the `MUSIC ⇄ OUTPUT` pill,
  which is the one control that changes what the ruler says.
* **Waveform** — 150 px instead of 108, still 3-band coloured, with the
  section tint moved *out* of the lane area and rendered here as a 4 px strip
  under the ruler instead. Its gutter carries `stems ▾`.
* **Onset lanes** — six labelled lanes, labels in the gutter rather than
  painted into the canvas at x=0.
* **Cue lanes** — 684 px instead of 372. Tracks with zero cues collapse into
  one 22 px summary row (`2 empty tracks — moment, ceremony`) that expands on
  click. Cue labels are drawn **only when a cue is wider than the label plus
  16 px**; otherwise the block is drawn plain and the label is in the context
  panel, the tooltip and the status line (D7). The section tint behind the
  lanes drops from a colour wash to a 1 px vertical boundary line per section
  boundary plus a name at the top of the band on hover.

---

## 5. PROGRESSIVE DISCLOSURE — where every control went

**Reading the table.** "Clicks" counts from the resting screen. A keyboard
route is given wherever one exists; every row has either a ≤ 2-click route or
a single key, and most have both. Nothing is removed.

### 5.1 The top bar — all 31 elements

| control (M1) | new home | how to reach it | clicks |
|---|---|---|---|
| `LIGHTDESK` wordmark | **removed from the bar** — the first-run screen, the browser tab title, and the desk menu's About row | `⋯ → About` | 2 |
| `▶` play/pause | **kept**, first item in the command bar | click, or `Space` | 1 |
| `■` stop | **merged into play** — the button is play/pause; stop-and-return is `,` and `⋯ → Go to start` | `,` | 1 key |
| clock `00:00.011 / 4:28` | **kept**, and is now a button | click cycles the secondary field | 1 |
| clock `bar 0.0.06` | **merged** into the same clock as its secondary field | click the clock | 1 |
| `SOUND` sub-label on the clock | **merged** into the ruler pill (below) | — | — |
| `↻ LOOP` + span readout | **kept** as one button; shows the span in its own label when on (`LOOP · build1 68→90`) | click, or `R` | 1 |
| `SNAP` label | **removed** (the button's own value carries it) | — | — |
| snap target select | **one snap button** showing the current target (`kick ▾`); the popover holds target and strength together | click, or `Q` cycles target | 1 |
| snap strength select | **into that same popover** | click snap → click strength, or `Shift+Q` | 2 |
| `TIME` label + `SOUND`/`WIRE` toggle | **moved to the ruler's left gutter** as a two-state pill, because it labels the ruler and nothing else | click the pill, or `T` | 1 |
| `LAYER` label + focus select | **moved onto the LASERS track header** as a filter chip, because it filters laser cues and nothing else | click the chip, or `Alt+1/2/3` | 1 |
| `STEMS` label + 4 stem toggles | **into the waveform gutter's `stems ▾` popover** | click `stems ▾` → click a stem | 2 |
| `OFFSET` label + slider + value | **desk menu → Audio delay…** — a machine setting, not an editing control | `⋯ → Audio delay…` | 2 |
| `OPEN` | **the show title is the button**; also `⋯ → Open…` | click the title, or `Ctrl+O` | 1 |
| `SAVE` | **the save-state chip is the button** (`saved` / `3 unsaved`); also `⋯ → Save` | click the chip, or `Ctrl+S` | 1 |
| `DIFF` | **desk menu → Compare with saved file** | `⋯ → Compare…` | 2 |
| `↶` undo | **status line** — the last action is written there and is a button (`moved lasers.step #133 +25 ms · undo`); also `⋯ → Undo` | click, or `Ctrl+Z` | 1 |
| `↷` redo | same place, appears after an undo | click, or `Ctrl+Shift+Z` | 1 |
| `HIST` | **desk menu → History…** — opens the journal as a stage sheet | `⋯ → History…` | 2 |
| file chip `ARMED …timecode.json` (button: PUBLISH) | **split**: the show *name* is the title button; the *state* is a chip beside it reading `ARMED` or `DRAFT`, and clicking it opens publish with the plain-language explanation | click the chip | 1 |
| `BACKEND OK` chip | **status line, only when not OK.** When the desk is connected it says nothing | visible when broken; else `⋯ → Connections` | 0 / 2 |
| `RIG OFF` chip | **status line, only when it changes state**, plus `⋯ → Connections` | 0 / 2 |

### 5.2 The always-on panels

| panel (M1) | new home | how to reach it | clicks |
|---|---|---|---|
| **BROWSER** — 85 shapes, 2 taxonomies, 15 filter chips, search | **context panel, `SHAPES` tab.** Opens *automatically filtered* when you click a pattern cell in the laser drawer — the "chop filter" behaviour the manual describes, now the primary way in | `B`, or click a pattern cell | 1 |
| the ZQ03251 paragraph in the browser | **first-run card**, and a `?` in the SHAPES tab header | `?` in the tab header | 1 |
| **GESTURE PALETTE** (19 macros) | **context panel, `SHAPES` tab, second section** (`shapes` / `gestures` segmented control) | `B` then `gestures` | 2 |
| **INSPECTOR** | **context panel, `CUE` tab — the default tab**, shown whenever something is selected. Fixed (§1.7) so it types itself from `track_actions[track].actions[action]` | select anything | 0 |
| **BEAM SPACE** | **context panel, `BEAM` tab.** Auto-raised when a laser cue is selected while the transport is running | `V`, or select a laser cue and play | 1 |
| the beam space's duplicated title | **removed** — the tab is the title (D6) | — | — |
| `fidelity 1` / `schedule + preview_extent` | **BEAM tab's `⋯` → Preview detail** | 2 |
| **LANE STACK** (step grid + step string + curves) | **the LASER DETAIL drawer** along the bottom of the stage, shown only when the selected cue has lanes | select a laser cue, or `E` | 0–1 |
| the lane stack's `bars … BPM … events … wire rows … gate` header | **into the drawer header**, wrapped, with plain labels | visible with the drawer | 0 |
| the symmetry change-list wall of text | **BEAM tab → symmetry section**, wrapped, scrollable, `min-width: 0` (this string is what pushes 22% of the timeline off-screen today, §1.6) | 1 |
| **LAW RAIL** — 68 rows | **status line summary + the CHECKS sheet.** The line always says the verdict; the sheet holds all 60 rows grouped as the contract groups them, failures auto-expanded | click the line, or `G` | 1 |
| law rail's 5 chips (COVERAGE, KEY, ANCHORS, ANNEX, WIRE) | **status line, but only when they are not OK**, in plain sentences (§6). COVERAGE gets a permanent slot whenever it is above zero (it is "the single most important number in the app") | visible when it matters; else `G` → header | 0–1 |
| law rail's 5 meters (contrast HUD, three-rates strip, escalation ladder, strobe budget, bed) | **CHECKS sheet, `METERS` tab.** The contrast *number* stays permanently in the status line, coloured pass/fail, because the contract requires the contrast HUD to be permanently on screen; clicking it opens the picture | `G` → `METERS`, or click the number | 1–2 |
| law rail's `RUN LAWS` button | **`G`**, and the CHECKS sheet header | `G` | 1 key |
| law rail's `CUE SHEET` button | **CHECKS sheet header → `Cue sheet`**, and `⋯ → Cue sheet` | 2 |
| law rail's grey command line (`the render … the room …`) | **CHECKS sheet footer**, as a labelled "how to certify this show" block with copy buttons | `G` | 1 |
| **STATUS BAR** | **merged into the status line's second row** | always | 0 |
| track ▾ / `M` / `Y` (27 buttons) | **on hover and on keyboard focus only**; `M`/`Y` and `Alt+M`/`Alt+Y` unchanged; a muted or soloed track shows a persistent 3 px marker so state is never hidden | hover, or `M`/`Y` | 0–1 |
| the 9 track rows | **7 rows** — tracks with zero cues collapse into one summary row | click the summary row | 1 |
| `OPEN A SHOW` floating modal | **a stage sheet**, not a window; artist and title first, path second, ARMED shows first | click the title | 1 |

### 5.3 New, and free

| control | why | how |
|---|---|---|
| `?` keyboard sheet | 745 tooltips are not a keyboard map; the map exists in the README and nowhere on screen | `?` |
| `⌘K`-style command bar | every menu item, every check row and every show, searchable by name — the universal ≤ 2-keystroke route to anything in this table | `Ctrl+K` |
| focus toggle | collapse the context panel and the drawer, full-width stage, without losing the selection | `\` |

Every existing shortcut in `keys.js` is preserved unchanged. The keys UX2
newly binds — `T`, `O`, `B`, `V`, `E`, `\`, `?`, `Ctrl+K` — are all currently
unbound.

---

## 6. LANGUAGE

**The rule.** Plain words for anything the desk itself says. **The engine's
own sentences stay verbatim** — every refusal string from the loader, every
law row's `detail` field (the contract forbids the UI paraphrasing or parsing
`detail`, §4.2.11), and the boot report. We rewrite our labels, never the
engine's speech.

**The register.** A lighting person's vocabulary, not a laser physicist's and
not a programmer's. "Beat hits", not "ticks". "Won't play on the rig", not
"can never arm". Where a domain word is genuinely the right one — *cue*,
*arm*, *snap*, *loop*, *strobe*, *panic* — keep it and decode it once.

| old (on screen today) | new | note |
|---|---|---|
| `SOUND` / `WIRE` (TIME) | **`MUSIC TIME`** / **`OUTPUT TIME`** | pill in the ruler gutter; its tooltip: "the desk sends light 75 ms early so the beam lands on the beat. OUTPUT TIME labels the ruler with what the wire sees." |
| `LAYER` `ALL / STMT / TICK / GEST` | **`Lasers: all / looks / beat hits / moves`** | chip on the LASERS track |
| `statement` (lane, cue kind) | **`look`** | the sustained picture |
| `tick` | **`beat hit`** | one laser event per transcribed onset |
| `gesture` | **`move`** | a named macro; the palette is "Moves" |
| `SNAP` + `ONSET:kick` | **`Snap to: kick hits`** | button label is just `kick` |
| snap `strong / near / off` | **`exact / close / off`** | |
| `OFFSET  11 ms` + "view only — never written to the show" | **`Audio delay — my speakers`** `11 ms` + "Corrects your own playback lag. Display only; never written to the show." | |
| `DIFF` | **`Compare with saved file`** | |
| `HIST` | **`History`** | |
| `ARMED` | **`ARMED`** + subtitle "the rig will play this show" | keep the domain word, decode it |
| `DRAFT = _-prefixed and can never arm` | **`DRAFT`** + subtitle "filename starts with `_`, so the rig will never play it. Publish to arm." | |
| `PUBLISH` | **`Publish — drop the _ and arm it`** | |
| `BACKEND OK` | **(nothing when fine)** / **`Desk lost the server`** | |
| `RIG OFF` | **(nothing when fine)** / **`Rig not listening — soundserver is down on 8765`** | |
| `COVERAGE 2.3 %` | **`2.3% of cues can't fire at the start`** + "the show can't lock onto the music instantly, so the cues before it never fire on a fresh play" | the most important number gets a sentence; the percentage is the chip's own `pct`, the sentence is ours, and any counts come from the chip payload — never invented |
| `KEY OK` / unresolved | **`Song recognised`** / **`Song not in the fingerprint database — nothing will fire`** | |
| `ANCHORS FRESH` / stale | **`Sync points fresh`** / **`Sync points stale — the show will never lock, nothing fires`** | |
| `ANNEX OK` / missing | **`Timeline notes found`** / **`No timeline notes for this song`** | |
| `WIRE FRESH` | **`Last full render: 22 Aug`** | with staleness in the same sentence |
| `RUN LAWS` | **`Check now`** | |
| `60 rows · 0 failed · 1 warned` | **`✓ 60 checks · 1 warning`** | |
| `LAW RAIL` | **`CHECKS`** | |
| `CUE SHEET` | **`Cue sheet (what a human diffs)`** | |
| `L2 / L4 / L13 / L17 / L18` | kept as a small grey tag **after** the plain row name | identity the UI keys on is `(law, name)` — unchanged |
| `LANE STACK` | **`LASER DETAIL`** | |
| `BEAM SPACE` | **`BEAM`** (tab) / **`Beam view`** | |
| `fidelity 1 · exact at the playhead` | **`Exact at the playhead`**; the level moves to `⋯ → Preview detail: exact (1 of 3)` | |
| `schedule + preview_extent` | **`built from the engine's own schedule, with the extent rule applied`** | |
| `SOUND 0.011 s · WIRE −0.064 s (lead 75 ms, shown — never written)` | **`music 0:00.011 · light leaves 75 ms earlier · shown here only`** | |
| `symmetry mirror` | **`pair: mirrored`** | |
| `unit both` | **`both units`** | |
| `canon_offset` | **`canon delay`** | |
| `not authorable — CH14 33..127` | **`you can't author here — CH14 33–127 is the marked floor`** | |
| `THE MARKED FLOOR — no light below CH14 8` | **kept** | already plain |
| `THE BAND — CH14 8..32 · 25 values of 128` | **`the usable Y band — CH14 8–32, 25 of 128 steps`** | |
| `safety class  tall 62 / line 11 / fanlike 11 / dot 1` | **`Shape height: tall 62 · line 11 · fan-like 11 · dot 1`** + "how far the shape reaches down the Y band" | |
| `chop family  fanlike 73 / line 11 / dot 1` | **`Safe to chop between: fan-like 73 · line 11 · dot 1`** + "swapping inside a family never flashes" | |
| `authorable` / `refused` | **`usable`** / **`blocked on this rig`** | |
| `user-observed` / `inferred` | **`seen on the bench`** / **`inferred`** | |
| `used` / `unused in earlier drops` | **`in this show`** / **`not used in an earlier drop`** | |
| `wheel order (group, sel byte)` | **`Wheel order — CH4 group, then CH5 byte`** | |
| `759 wire rows · 128 dark · 14.9233 s gate` | **`759 output rows · 128 dark · 14.92 s of gate`** | |
| `write-on substitute (CH16 draw is still refused)` | **kept verbatim** | this is the engine's own sentence |
| `bars -1–100 · 100.50 bars · 4/4 at 90.000 BPM` | **`bars −1 to 100 · 4/4 · 90 BPM`** | the redundant total goes |
| `no action table from the backend — the inspector cannot type itself.` | **deleted** — the panel works (§1.7) | |
| `LIGHTDESK ready. OPEN a show.` | **`Open a show to begin.`** | |

---

## 7. VISUAL DESIGN

The user gave explicit permission to abandon the look. UX2 takes it: the CRT
scan-line overlay, the vignette, every `text-shadow` glow, the VT323 face and
the global crosshair cursor are removed. What remains is a dark, quiet,
high-contrast tool. The colour law of the contract survives intact — lasers
are cyan, movers are amber, a failing row is red — but those become *the only
colours on the screen*, which is what makes them legible.

### 7.1 Palette

`scripts/check_lightdesk.py` asserts that seven `:root` custom properties
match `dashboard/index.html` verbatim (rule 2.1). They stay, byte for byte.
Their *role* changes: they stop being the body colour and become the accent
set, used only where they carry meaning.

```css
:root {
  /* ── the seven, lifted verbatim from dashboard/index.html (2.1) ── */
  --bg: #000;
  --phosphor: #2dff7f;
  --phosphor-dim: #0d4f29;
  --phosphor-bright: #b8ffd0;
  --amber: #ffb84d;
  --red: #ff3344;
  --cyan: #5ce0ff;

  /* ── UX2 surfaces: neutral, four steps, no hue ── */
  --s0: #0b0d0c;   /* app ground                              */
  --s1: #121514;   /* the stage                               */
  --s2: #191d1b;   /* panels, the command bar, the status line */
  --s3: #232825;   /* raised: menus, popovers, a selected row  */
  --line:        #2b312e;   /* hairline, 1.4:1 on s1 — structure, not text */
  --line-strong: #3d453f;   /* 2.2:1 — a boundary you are meant to see     */

  /* ── UX2 ink: neutral, three steps, all AA on s1/s2 ── */
  --ink:   #e6ebe8;   /* 15.2:1 on --s1 — values, names, the clock */
  --ink-2: #9fa9a4;   /* 7.1:1  — labels, units, secondary         */
  --ink-3: #6d7671;   /* 3.6:1  — disabled, and only ever ≥ 12 px  */

  /* ── accents: one meaning each, nothing decorative ── */
  --sel:  var(--phosphor);   /* the playhead, and "playing"          */
  --a-laser: var(--cyan);    /* laser cues, laser lanes, the beam    */
  --a-mover: var(--amber);   /* mover cues; and "draft", "degraded"  */
  --a-fail:  var(--red);     /* a failing check, a refusal. Nothing else. */
}
```

Rules:

* **The stage ground is `--s1`, not black.** Black plus a saturated green is
  what makes M1 read as a terminal dump; a near-black neutral lets the cyan
  and amber cue blocks be the brightest things in the lane area, which is
  correct — they are the objects.
* `--phosphor-dim` is **never** a text colour again. It survives as a
  low-emphasis *fill* (an inactive lane's tint) where 2.06 : 1 is fine
  because nothing has to be read out of it.
* **Four accents, no fifth.** Ceiling, triangle, look, room, accent and
  moment tracks are drawn in `--ink-2` at three fill weights, not six new
  hues. Their identity comes from position and the name in the gutter.
* **Section tint leaves the lane area.** Sections become a 4 px strip under
  the ruler plus a 1 px boundary line through the lanes. Nothing washes over
  a cue block.

### 7.2 Type

Two families. `JetBrains Mono` (already loaded) for everything numeric,
tabular or identifying — times, bar counts, byte values, law ids, filenames,
step strings. A UI sans (`Inter`, then the system stack) for labels, prose
and menus. `VT323` is dropped.

| token | px / line-height | weight | used for |
|---|---|---|---|
| `--t-display` | 28 / 1.2 | 600 sans | the first-run title, and nothing else |
| `--t-clock` | 20 / 1.1 | 400 mono, tabular | the transport clock |
| `--t-head` | 15 / 1.3 | 600 sans | panel/tab/sheet titles, section names |
| `--t-body` | 13 / 1.45 | 400 sans | menus, prose, law row names, buttons |
| `--t-data` | 12 / 1.3 | 400 mono | values, times, ids, dense rows |
| `--t-meta` | 11 / 1.4 | 500 sans, `0.04em` tracking | units, unit labels, tags |

Six sizes, against today's effective one. **No text below 11 px anywhere**,
and 11 px only for a unit or a tag beside a larger number — never for a
sentence. The engine's `detail` strings, which today are 9 px at 2.06 : 1,
render at `--t-data` in `--ink-2` (7.1 : 1).

### 7.3 Spacing

A 4 px rhythm. The permitted set is `4 8 12 16 24 32 48` and nothing else.

| thing | value |
|---|---|
| panel padding | 16 |
| gap between related controls | 8 |
| gap between groups in the command bar | 24 |
| list row height | 28 |
| control height | 32 (28 in the command bar) |
| law row height | 24 collapsed, auto expanded |
| stage band gap | 5 (a 1 px `--line` inside 2+2) |
| context panel field row | 32, label column 88 px right-aligned |

The command bar is a **single row of 48 px** and it stays one row at
1280 px — that is the point of §5.1. Today it wraps to two rows at 1920 and
the right half of the second row is empty
(`before-closeup-topbar-right.png`).

### 7.4 State without shouting

1. **State is a word, not a colour.** `LOOP off` → `LOOP · build1 68→90`.
   `kick ▾` is the snap target. `saved` → `3 unsaved`. A person reads the
   state instead of decoding a highlight.
2. **Selection is a shape.** A selected cue gets a 1.5 px `--ink` outline and
   its lane row lifts to `--s2`. No glow, no fill change, no colour change —
   the cue keeps its track colour, because the track colour is what
   identifies it.
3. **The playhead is the only thing that glows**, and it is 1 px of
   `--phosphor` with a 2 px `--phosphor` at 20% alpha halo. It is the one
   moving object; motion earns the attention that glow used to buy.
4. **Failure is red and red is only failure.** A failing check row, a refused
   edit, and the marked-floor hatch. Nothing else on the screen is ever red.
5. **Amber is "not live":** DRAFT, a degraded connection, a stale render, an
   unrendered span (the R17 honesty rule). One meaning: *this will not do
   what you think on the rig.*
6. **Nothing blinks, nothing pulses.** The one animation is the playhead, and
   a 120 ms fade when a panel appears.
7. **Empty is a sentence, not a void.** No panel ever shows blank space. If
   the beam has nothing to draw, it says `nothing lit at 0:00.011 — a
   cappella dark`.

### 7.5 The law rail becomes one line

The rail (172 px, 15.8% of the window, 91% black, four of 68 rows readable)
becomes **row 1 of the status line, 30 px:**

```
✓ 60 checks · 1 warning          contrast 5.73×          2.3% of cues can't fire at the start        ⌄
```

* **Left** — the verdict, and only the verdict. `✓ 60 checks` in `--ink`
  when clean. `⚠ 1 warning` in `--a-mover`. `✕ 2 failing — L8, L11` in
  `--a-fail`, and when it is failing the left slot also names the first two.
* **Middle** — the contrast figure, permanently, coloured by its own
  threshold. The contract requires the contrast HUD to be permanently on
  screen; the *number* satisfies that, and clicking it opens the picture.
* **Right** — at most one chip, and only when it is not OK, in the plain
  sentence from §6. When everything is fine this slot is empty and the line
  is quiet, which is the point.
* **`⌄`, or `G`** — expands the **CHECKS sheet** over the stage: all 60 rows
  in the contract's six groups (density · the music · variety · space · the
  pair · the fixture), collapsed by default, **every failing or warning group
  auto-expanded**, each row `name · engine's verbatim detail · PASS/WARN/FAIL`,
  each row still a selection (clicking `L13 pattern switches no faster than
  the bench's chop note` still selects the offending instant pairs and scrolls
  to the first). Tabs: `ROWS` · `METERS` · `HEADER`. `Esc` closes it and the
  timeline is exactly where it was.

Row 2 of the status line, 26 px, is the message line: the last action (a
button — undo), the current refusal if there is one, and `? for keys`.

Total status line: **56 px, 5.2%** — down from 172 + 20 = 192 px, 17.7%.

---

## 8. FIRST RUN

`before-firstrun-1920x1080.png` today: a floating modal over a dimmed, fully
drawn but inert desk; 13 files listed by full path with the song title in
9 px grey underneath; seven `_`-prefixed internal drafts sorted *above* the
six real shows; 75 controls still counted visible behind the dimming; no
explanation of what the app is and no hint of what to do after opening.

UX2: **no desk behind it.** The stage *is* the welcome screen.

```
┌────────────────────────────────────────────────────────────────────────────────────┐
│ ▶  --:--.---                       no show open                                 ⋯  │ 48
├────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                    │
│                             LIGHTDESK                                              │ 28px
│                                                                                    │
│         Open a timecoded show and its music, and edit them on one ruler.           │ 13px
│         The desk writes the same file the engine plays. It never talks             │
│         to the rig — soundserver does that.                                        │
│                                                                                    │
│   ┌──────────────────────────────────────────────────────────────────────────┐     │
│   │  INZO — Overthinker                          inzo_overthinker    ARMED   │     │  28px rows
│   │  INZO — Angst                                inzo_angst          ARMED   │     │
│   │  GRiZ × Levity — Pop Off                     levity_pop_off      ARMED   │     │
│   │  Levity — Postman                            levity_postman      ARMED   │     │
│   │  Crankdat & NGHTMRE — TYPE SH*T              crankdat_type_shit  ARMED   │     │
│   │  Excision, Subtronics — Bunker Buster VIP    excision_bunker...  ARMED   │     │
│   │  ─────────────────────────────────────────────────────────────────────── │     │
│   │  ▸ 7 drafts   filenames start with _, so the rig will never play them    │     │
│   └──────────────────────────────────────────────────────────────────────────┘     │
│                                                                                    │
│         Then:   Space plays  ·  click a cue to edit it  ·  ? shows every key        │
│                                                                                    │
├────────────────────────────────────────────────────────────────────────────────────┤
│ Open a show to begin.                                                     ? for keys│ 56
└────────────────────────────────────────────────────────────────────────────────────┘
```

* **Artist and title first.** The show *key* is secondary, the full path is a
  tooltip. Today the path is the primary label (a known M1 rough edge, #5).
* **ARMED shows first; drafts behind one disclosure**, with the reason
  written out. Today the seven `_` internals are listed first because the
  sort is alphabetical over paths.
* **The three things a person needs are one line**, in the order they will
  need them: open, play, select. Nothing else is taught here.
* **`?` is on screen from the first second**, and stays in the status line
  for the whole session. It opens the keyboard sheet — the full map from the
  README, grouped (transport · move · select · edit · view · check · safety),
  with `Ctrl+.` PANIC at the top of the safety group in `--a-fail`.
* **The ZQ03251 paragraph** — the one thing about this rig a designer must
  understand — moves here, as the SHAPES tab's `?` and as a line on this
  screen once a show is open for the first time: *"This fixture picks from 85
  wheel shapes. You choose which one is showing, its colour, size, position
  and spin — you cannot draw geometry."* Full text behind the `?`.
* Degraded boots still say so: if the engine imports fail, or `wire_drive.py`
  is absent, that is one amber sentence under the show list. It is never a
  chip a newcomer has to decode.

---

## 9. ACCEPTANCE CRITERIA

Numbers the verifier can measure the same way §1 was measured: headless
Chrome over CDP, `docs/shows/inzo_overthinker.timecode.json` open with its
WAV, at 1920×1080 and 1440×900. `before → after` targets.

### 9.1 Density

| # | criterion | before | must be |
|---|---|---|---|
| A1 | interactive controls visible at rest (show open, nothing selected, nothing hovered), 1920×1080 | 94 | **≤ 18** |
| A2 | the same at 1440×900 | 92 | **≤ 18** |
| A3 | interactive controls visible with a laser cue selected and the detail drawer open | 91 | **≤ 40** |
| A4 | distinct panels/regions at rest | 7 | **≤ 3** (command bar, stage, status line) |
| A5 | distinct panels with a selection | 7 | **≤ 5** (+ context panel, + drawer) |
| A6 | `canvas` elements visible at rest | 13 | **≤ 7** |
| A7 | distinct time surfaces stacked in the stage | 6 | **≤ 5** |
| A8 | visible words at rest | 1338 | **≤ 220** |
| A9 | visible words with a laser cue selected and the drawer open | 1315 | **≤ 450** |
| A10 | law rows in the DOM at rest | 68 | **0** (the sheet mounts on open) |
| A11 | elements with a `title` attribute visible at rest | 745 | **≤ 40** |

### 9.2 Pixel share

| # | criterion | before | must be |
|---|---|---|---|
| B1 | timeline + waveform share of the window at rest, 1920×1080 | 34.4% | **≥ 85%** |
| B2 | the same with the context panel open | 34.4% | **≥ 70%** |
| B3 | the same with the panel **and** the laser drawer open | 34.4% | **≥ 55%** |
| B4 | timeline + waveform share at rest, 1440×900 | 22.8% | **≥ 84%** |
| B5 | the same with the context panel open, 1440×900 | 22.8% | **≥ 66%** |
| B6 | command bar height | 66 px (2 rows) | **≤ 48 px, one row, down to a 1280 px window** |
| B7 | status line height (law rail + status bar) | 192 px (17.7%) | **≤ 56 px (≤ 5.5%)** |
| B8 | near-black share of any always-visible region | 92.5% (right pane), 91.0% (law rail) | **≤ 70%** for every region that is visible at rest |
| B9 | contiguous empty block anywhere on screen | 208 × 266 px | **none larger than 120 × 120 px** |
| B10 | cue-lane height at 1920×1080 | 372 px | **≥ 620 px** |

### 9.3 Correctness the redesign must not fake

| # | criterion | before | must be |
|---|---|---|---|
| C1 | fraction of the fitted song on screen after `F`, 1920×1080 | **0.779** | **≥ 0.99** |
| C2 | the same at 1440×900 | ≈ 0.44 | **≥ 0.99** |
| C3 | every element with text satisfies `scrollWidth ≤ clientWidth + 1` at 1440×900 (no clipped word anywhere) | fails in ≥ 6 places | **0 failures** |
| C4 | no two visible panel rectangles overlap at 1440×900 | right pane overlaps the lane stack | **0 overlaps** |
| C5 | selecting any cue on any track renders its typed parameter fields | 0 fields, 1 red error | **≥ 1 field for every `(track, action)` in `track_actions`** |
| C6 | every visible text token's contrast against its own background | 2.06 : 1 for all secondary text | **≥ 4.5 : 1 for text < 15 px; ≥ 3 : 1 for ≥ 15 px; ≥ 3 : 1 for a border that means a boundary** |
| C7 | smallest `font-size` in the stylesheet | 8 px | **≥ 11 px**, and 11 px only for units/tags |
| C8 | distinct `font-size` values | 7, 88% of declarations at 9–10 px | **6 tokens, 0 raw px sizes outside `:root`** |

### 9.4 Reachability — nothing vanished

| # | criterion | must be |
|---|---|---|
| D1 | every row of the §5 table is reachable from the resting screen | **≤ 2 clicks**, no exceptions |
| D2 | every row of the §5 table that had a shortcut in M1 still has the same one | **100%** |
| D3 | the 24 controls named in §5.1–5.2 are each reachable by keyboard alone | **100%** |
| D4 | `Ctrl+K` finds any menu item, any show and any check row by typing part of its name | **yes** |
| D5 | capabilities present in M1 and absent in UX2 | **0** |

### 9.5 First run

| # | criterion | before | must be |
|---|---|---|---|
| E1 | interactive controls before a show is open, counting the show rows (M1 draws the whole inert desk behind the modal: 19 top-bar controls + 39 browser controls + the 14 modal rows) | 75 | **≤ 8 + one row per show** |
| E2 | shows listed by artist + title as the primary label | no (full path) | **yes** |
| E3 | ARMED shows sorted above drafts | no | **yes** |
| E4 | the three actions (open, play, select) named on the first screen | no | **yes** |
| E5 | floating windows anywhere in the product | 1 (the OPEN modal) | **0** |

### 9.6 Unchanged guarantees

| # | criterion |
|---|---|
| F1 | `.venv\Scripts\python.exe scripts\check_lightdesk.py` → **ALL GREEN, 0 failed** |
| F2 | the six `tests/test_lightdesk_*.py` suites → **exit 0** (io, edits, catalog, laser, backend, render) |
| F3 | the seven shared `:root` custom properties still match `dashboard/index.html` byte for byte |
| F4 | open → save with no edit is **byte-identical** on all six shipped shows |
| F5 | every mutation is still one of the typed operations in `lightdesk/model/edits.py` (R14) |
| F6 | no fixture constant appears as a numeric literal in `web/js` (R9) |
| F7 | `js/api.js` is still the only module that talks to the server (2.3) |
| F8 | no file outside `lightdesk/web` is modified |
| F9 | the engine's own sentences — every refusal, every law-row `detail` — appear **verbatim**, unparsed and unparaphrased |
| F10 | LIGHTDESK still never opens an Art-Net socket, and still never says READY |

---

## 10. BUILD ORDER

Four passes, each shippable and each independently verifiable.

1. **Stop the bleeding.** `#center { grid-template-columns: minmax(0,1fr) }`
   plus `min-width: 0` on every text surface (C1, C2, C3, C4); the inspector's
   `.actions` indexing (C5); delete the duplicate BEAM SPACE title (D6). Four
   small changes that recover 22% of the timeline and turn the right pane
   from a permanent error into a working panel. *Verify: C1–C5, F1, F2.*
2. **The shell.** New `:root` tokens, the type scale, the spacing scale, the
   CRT layer removed; the command bar rebuilt to §5.1; the law rail collapsed
   to the status line with the CHECKS sheet behind `G`. *Verify: A1, A2, A4,
   A8, B1, B4, B6, B7, C6, C7, C8, F1, F3.*
3. **The context panel and the drawer.** The browser, inspector and beam
   space become three tabs that appear on selection; the lane stack becomes
   the laser drawer. *Verify: A3, A5, A9, B2, B3, B5, D1–D3.*
4. **Language and first run.** The §6 table applied everywhere; the welcome
   screen; the `?` sheet; `Ctrl+K`. *Verify: E1–E5, D4, F9.*
