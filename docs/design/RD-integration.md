# RD-integration.md — the contract between the DESIGN APP and the shipped engine

**Audience:** the four builders implementing the timecode design app.
**Status:** normative for the app's *interface with this repo*. It is not a
new contract — it is an index of the ones that already exist, resolved to
exact names, exact ranges and exact call signatures, measured against the
tree at `master` on 2026-08-22.

**Normative upstream, in precedence order.** Where this file and one of
these disagree, THEY win and this file is a bug:

| doc | what it owns |
|---|---|
| `show/timecode.py` | the schema, the expander, the validator, the 66 law rows. THE authority. |
| `TIMECODE.md` | the file contract in prose |
| `docs/shows/AUTHORING.md` | the cue/pattern grammar as a choreographer uses it |
| `docs/shows/CHOREO_PROCESS.md` | the ten-stage pipeline the app must make easy |
| `docs/research/RL-BRIEF.md` | the laws L1–L18 and why each exists |
| `docs/research/RL-fixture-envelope.md` | what the ZQ03251 clone can physically do |
| `dmx/laser_bench.json` + `config.LASER_PATTERN_TAGS` / `LASER_BENCH_VERIFIED` | which bytes are licensed tonight |

---

## 0. THE ONE-PAGE CONTRACT

### 0.1 What the app produces

Exactly one primary artifact per song:

```
docs/shows/<song>.timecode.json
```

and, as a consequence of loading it, three sidecars the engine writes itself:

| sidecar | written by | when |
|---|---|---|
| `docs/shows/<song>.timecode.expanded.json` | `show.timecode.write_expanded()`, called from `load_show()` | every load, when the file has any `pattern`/`gesture` cue and `cfg.TIMECODE_EXPAND_WRITE` is true |
| `docs/shows/<song>.timecode.anchors.npz` | `show.timecode.build_expectations()` | `python -m show.timecode precompute <file>` |
| `docs/shows/<song>_show.md` | `show.timecode.cue_sheet_md()` | `python -m show.timecode cuesheet <file> --write` |

The app may also write the two *inputs* it helps author:

| input | owner | note |
|---|---|---|
| `docs/shows/<song>_timeline.json` | the choreographer + `tools/transcribe_lanes.py` | the **normative** grid, sections, landmarks, `fingerprint_landmarks` and `lanes` |
| `docs/shows/<song>_evidence.md` | the choreographer | why every number in the annex is believed |

### 0.2 The five hard rules

1. **The engine is not modified.** Everything the app emits must be
   accepted by today's `show/timecode.py` unchanged and rendered by today's
   `show/director.py` + `dmx/*` unchanged. If a design idea needs an engine
   change, it is out of scope for the app and belongs in a separate change
   with its own gate.
2. **`authority: "exclusive"`.** The app's shows own the clock. That makes
   every law row with `severity: "error"` a *blocker*, not advice
   (`validate_file` marks them FAIL when `show.authority == "exclusive"` and
   `cfg.TIMECODE_LAWS_ENFORCE`).
3. **`_`-prefixed files never arm.** `load_registry()` skips
   `docs/shows/_*.timecode.json`. The app must draft into `_draft_<song>.timecode.json`
   and rename on publish — that is the only safe "save without going live".
4. **The JSON is the authority, but a re-runnable builder is the practice.**
   `docs/shows/_build_<song>.py` emits the JSON deterministically today
   (`CHOREO_PROCESS §1.5`). The app is the *visual equivalent* of that
   script. It should keep a machine-readable project file beside the show
   (suggested: `docs/shows/_build_<song>_plan.json`, which is the shape the
   existing builders already emit) so a design is re-openable and diffable.
   Six such plan files already exist; match their spirit, not necessarily
   their schema.
5. **Nothing random, ever.** `expand_show()` is deterministic and the whole
   gate depends on two loads of one file expanding byte-identically. Any
   "randomise" or "humanise" button in the UI must resolve to *enumerated,
   written-down* values before it reaches the JSON.

### 0.3 The pipeline the app must make easy (not bypass)

`CHOREO_PROCESS §1`, ten stages. The app's job per stage:

| stage | today | the app's role |
|---|---|---|
| 1.1 fetch + verify the WAV | `fetch_songs.py`, then a human checks title + duration | import a WAV; show duration; make the human confirm the master |
| 1.2 **fingerprint ingest** | `python -m songbrain.build_db` | run it, and REFUSE to publish a show whose `source_file` is not in `songbrain/db.npz` (see §5.5 — without it `LOCKED_HARD` is structurally unreachable) |
| 1.3 the verified timeline annex | hand-authored `<song>_timeline.json` + `_evidence.md` | the grid/section/landmark/anchor editor. §5.2 |
| 1.4 onset lanes | `tools/transcribe_lanes.py` | run it, render its lanes as the multicoloured waveform, audition the click WAV |
| 1.5 the builder | `_build_<song>.py` | **this is the app** |
| 1.6 expand → precompute → laws | 5 CLI verbs | call them in-process (§2) and show the verdict live |
| 1.7 the wire harness | `logs/gate/wire_harness/wire_gate.py` | the PLAY button (§4) |
| 1.8 adversarial critic | a separate agent | out of scope; the app should export what a critic needs |
| 1.9 revise | a report | out of scope |
| 1.10 real-server gate | `logs/gate/gate9_harness/` | out of scope; link to it |

---

## 1. THE SHOW FILE, FIELD BY FIELD

Everything in this section is `show/timecode.py::load_show()` and
`_parse_cue()` / `_check_params()` / `_check_pattern()` / `_check_gesture()`,
read out exactly. Every violation raises `TimecodeError` (a `ValueError`
subclass) whose message always names the file path and the offending index.

**Trap for the app:** `load_show` reads named keys and **ignores every
unknown top-level key**. `"_note"` is a comment by convention, but so is a
typo — `"authorty": "exclusive"` loads silently as `shared`. The app must
validate its own header key spelling; the loader will not.

### 1.1 Header

| field | type | required | range / values | default | notes |
|---|---|---|---|---|---|
| `song` | str | **yes** | any | — | display name; part of the identity ladder |
| `source_file` | str | **yes** | any | — | resolved absolute, else relative to repo root, else relative to the show file. Convention: `music/<Artist> - <Title>.wav` |
| `duration_s` | float | no | `>= 0` | `0` | `0` = unknown. When `> 0` the loader REFUSES any cue at `t_s > duration_s + 1.0` and any anchor past `duration_s` |
| `song_key` | str | no | 16-hex content key | `""` | authored override of the fingerprint DB's key; wins over the resolved one |
| `profile` | str | no | a `show.profiles.PROFILES` key | `""` | `""` = keep the live guess. An unknown name is a **warning**, not an error |
| `notes` | str | no | any | `""` | free text |
| `authority` | str | no | `"shared"` or `"exclusive"` | `cfg.TIMECODE_AUTHORITY_DEFAULT` = `"shared"` | **the app always writes `"exclusive"`** |
| `bed` | obj | no | `{regime, level}` | `{}` | |
| `bed.regime` | str | no | `"A"` or `"B"` | `"A"` | A = hard ceiling; B = resting level with authored impact excursions |
| `bed.level` | float | no | `0.0 .. 1.0` | `cfg.TIMECODE_BED_LEVEL_DEFAULT` = `0.25` | L12 measures movers/ceiling/triangle against this |
| `grid` | obj | **yes** | — | — | |
| `grid.bpm` | number | **yes** | `20.0 .. 400.0` | — | copied verbatim from the annex |
| `grid.downbeat0_s` | number | no | `-1.0 .. 600.0` | `0.0` | |
| `grid.beats_per_bar` | int | no | `1 .. 16` | `4` | INZO - Angst is `3` |
| `grid.constant` | bool | **yes** | must be exactly `true` | — | a tempo map is a different contract |
| `hard_lock` | obj | **yes** | — | — | |
| `hard_lock.anchors` | list | **yes** | non-empty, strictly increasing `t` | — | §1.2 |
| `hard_lock.confirm_n` | int | no | `1 .. 16`, and `<= len(anchors)` | `3` | default to `1` in the app and surface the COVERAGE warning |
| `hard_lock.tol_ms` | number | no | `1.0 .. 500.0` | `60.0` | |
| `laser_palettes` | obj | no | `{name: {c1, c2, bed_hue_deg}}` | `{}` | `c1`/`c2` must be CH2 colour names (§3.5.4). Other keys pass through untouched |
| `lanes_file` | str | no | a filename beside the show | `""` | the transcribed onset annex. Without it the loader globs `*_timeline.json` in the same directory and matches on `song` / `source_file` stem |
| `lane_map` | obj | no | `{section: {transcribed_lane: laser_dimension}}` | `{}` | documentation + L5's "one lane per dimension per section" row |
| `sections` | list | no | §1.3 | `()` | **always write it** — with no sections L4 and L17 degrade to `warn` rows that measure nothing |
| `strobe_budget_s` | number | no | `-1.0 .. cfg.TIMECODE_STROBE_BUDGET_MAX` (45.0) | `-1` | `-1` = `cfg.TIMECODE_STROBE_BUDGET_DEFAULT` (12.0) |
| `allow_unverified` | bool | no | — | `false` | the bench-tag escape hatch. **An ERROR on a gate run. The app must never set it true** |
| `cues` | list | **yes** | §1.4 | — | may be empty |

### 1.2 `hard_lock.anchors[]`

```json
{"t": 69.335, "feature_note": "first slam; +71.8 dB low-band step"}
```

| field | type | required | rules |
|---|---|---|---|
| `t` | number | **yes** | `>= 0`, strictly increasing across the list, `<= duration_s` |
| `feature_note` (or `note`) | str | no | free text; shown in the cue sheet and the `anchors` CLI |

Anchors are the hard lock's evidence. `validate` cross-checks each against
the annex's `fingerprint_landmarks` (±50 ms) and warns otherwise.
`precompute` measures each off the WAV and adds two warnings the app must
surface at edit time:

* **AMBIGUOUS** — the anchor's best rival alignment in a ±3.5 s search scores
  above `cfg.TIMECODE_ANCHOR_WEAK_RIVAL` (0.84). It can CONFIRM a position
  but will never re-seed one.
* **UNCALIBRATED** — its evidence peaks more than `cfg.TIMECODE_CAL_MAX_S`
  (0.040 s) off its authored instant. It will pull a fresh position by that
  much on every play.

### 1.3 `sections[]`

```json
{"name": "drop2", "kind": "drop", "rank": 1,
 "from": {"bar": 68}, "to": {"bar": 76}, "note": ""}
```

| field | type | required | rules |
|---|---|---|---|
| `name` | str | **yes** | free; appears in every law message |
| `kind` | str | **yes** | one of the 12 `SECTION_KINDS` |
| `from` / `to` | obj | **yes** | `{"bar": n, "beat16": k}` or `{"t_s": s}`; `t1 > t0` |
| `rank` | int | no | `0 .. 8`; `0` = not a drop. L15 orders ranked drops by it |
| `note` | str | no | |

`SECTION_KINDS` = `intro` `speech` `ambient` `groove` `verse` `breakdown`
`build` `drop` `drop_body` `fill` `outro` `void`.
`DROP_KINDS` (metered with the tight L4/L6/L7/L8/L17 columns) = `drop`
`drop_body` `fill`.

Sections are a **partition**: a section may not start before the previous one
ended (1e-6 tolerance). Gaps are legal; overlaps are a load error.

### 1.4 One cue

```json
{"at": {"bar": 76, "beat16": 0}, "label": "DROP 2B - the dragged slam",
 "track": "lasers", "action": "gesture", "dur": 0,
 "section": "drop2b", "rank": 2, "regime": "", "impact": true,
 "params": {"kind": "white_hit", "frames": 4, "crossed": true, "size": 1.0}}
```

| field | type | required | rules |
|---|---|---|---|
| `at` | obj | **yes** | **exactly one** of `{bar, beat16}` or `{t_s}`. Both = load error. Neither = load error |
| `at.bar` | number | — | any finite float (fractional bars are legal) |
| `at.beat16` | number | — | `0 .. beats_per_bar * 4`. Counts **sixteenths** from the bar line: `4` = beat 2, `6` = the "e-and" of beat 2 |
| `at.t_s` | number | — | `>= 0`. **Never snapped to the grid.** The resolved instant must be `>= 0` |
| `label` | str | **yes** | non-empty. The cue sheet is read by humans |
| `track` | str | **yes** | one of the 9 `TRACKS` |
| `action` | str | **yes** | one of that track's actions (§1.5) |
| `params` | obj | no | must contain every `req` key and no key outside `req ∪ opt` |
| `dur` | number | no | seconds, `>= 0`, default `0` (= the action's own length). **`room.hold` requires `dur > 0`** |
| `section` | str | no | which bucket this cue is metered in; falls back to `section_at(t_s)` |
| `rank` | int | no | `0 .. 8` |
| `regime` | str | no | `""`, `"A"` or `"B"`. A cue tagged for the *other* regime is DROPPED at load (not an error) — that is how one file serves both beds |
| `impact` | bool | no | derived when absent: true for `ceremony.drop`, and for `lasers.gesture` of kind `white_hit` / `rehit` / `cross` |

**Derived at load**, on the `Cue` dataclass, not authorable: `i` (authored
index — the stable id the log, the preview and the wire harness key on),
`t_s`, `off_grid`, `bar`, `beat16`, `delay_s`, `expanded`.

Cues are sorted by `(t_s, i)` after the regime filter, so authored order only
breaks ties at identical instants.

### 1.5 Every legal TRACK x ACTION

`TRACKS` = `look` `movers` `lasers` `ceiling` `triangle` `moment` `ceremony`
`room` `accent`.

**STATE** = the action describes a scene that PERSISTS and is re-asserted
after a seek or a late lock. One-shots are events and are never fired
retroactively.

| track | action | required params | optional params | STATE? | Director sink |
|---|---|---|---|---|---|
| `look` | `look` | `name` | — | **state** | `force_look(name)`; `"auto"`/`""` releases the pin |
| `look` | `palette` | `name` | — | **state** | `force_palette(name)`; `"auto"`/`""` releases |
| `movers` | `program` | `name` | — | **state** | `set_mover_override(name)`; `"auto"` releases |
| `movers` | `pose` | `name` | — | **state** | `set_pose(name)`; `"auto"` releases |
| `movers` | `dim` | `level` | — | **state** | `set_dim("movers", level)` |
| `movers` | `pattern` | `lanes` | `_PATTERN_OPT` | one-shot **container** | expands at load |
| `movers` | `step` | `dim`, `value` | `_STEP_OPT` | one-shot | `Director._tc_step` |
| `lasers` | `cue` | `name` | — | **state** | `set_laser_override(name)`. **L1 whitelists only `off` and `authored`** |
| `lasers` | `dim` | `level` | — | **state** | `set_dim("lasers", level)`. **L3: must be `1.0`** |
| `lasers` | `arm` | `on` | — | **state** | `arm_lasers(on)` |
| `lasers` | `state` | — | the 17 `_STATE_OPT` keys | **state** | `_tc_laser_statement`; the bytes come from the published `LaserSchedule` |
| `lasers` | `pattern` | `lanes` | `_PATTERN_OPT` | one-shot **container** | expands at load |
| `lasers` | `gesture` | `kind` | `_GESTURE_OPT`, gated per macro | one-shot **container** | expands at load |
| `lasers` | `step` | `dim`, `value` | `_STEP_OPT` | one-shot | rendered by `dmx.laser`'s `authored` cue off the schedule |
| `ceiling` | `program` | `name` | — | **state** | `set_led_override(name)` |
| `ceiling` | `dim` | `level` | — | **state** | `set_dim("ceiling", level)` |
| `ceiling` | `pattern` | `lanes` | `_PATTERN_OPT` | one-shot **container** | expands at load |
| `ceiling` | `step` | `dim`, `value` | `_STEP_OPT` | one-shot | `_tc_step` |
| `triangle` | `moment` | `name` | `bars` | one-shot | `_tc_moment` at the triangle's own lead |
| `triangle` | `dim` | `level` | — | **state** | `set_dim("triangle", level)` |
| `triangle` | `pattern` | `lanes` | `_PATTERN_OPT` | one-shot **container** | expands at load |
| `triangle` | `step` | `dim`, `value` | `_STEP_OPT` | one-shot | `_tc_step` |
| `moment` | `fire` | `name` | `bars` | one-shot | `_fire_busk_moment` on all four accent surfaces |
| `ceremony` | `drop` | — | `arc` `escalation` `hit` `reveal` `gasp` `finale` `ceremony` | one-shot | `_fire_slam`. **L1 forbids it under `exclusive`** |
| `ceremony` | `abort` | — | `why` | one-shot | `_abort_ceremony` |
| `room` | `hold` | `carrier` | — | one-shot + keepalive to `dur` | `timecode_hold(carrier, True)`. **`dur > 0` required** |
| `room` | `release` | `carrier` | — | one-shot | `timecode_hold(carrier, False)` |
| `room` | `strobe_rate` | `level` | — | **state** | `set_strobe_rate(level)` |
| `room` | `speed` | `level` | — | **state** | `set_speed(level)` |
| `accent` | `hit` | — | `moment` `bars` `keys` `white` `surfaces` `dur_ms` | one-shot | `_tc_accent` — per-surface lanes, each at its own transport lead |

The four optional-param sets, verbatim:

* `_STATE_OPT` = `unit` `lit` `pattern` `color` `flow` `size` `x` `y` `angle`
  `spin` `yflip` `wave` `draw` `symmetry` `canon_offset` `palette` `hero`
  — all optional; a statement re-bases only what it names.
* `_PATTERN_OPT` = `len_bars` `repeat` `grid` `vary` `unit` `onsets`
  `quantize`.
* `_GESTURE_OPT` = `beats` `bars` `span` `frames` `hz` `ms` `color` `crossed`
  `unit` `to` `from` `offset` `size` `steps` `x` `y` `level` `pattern`.
  This is a **type gate, not a vocabulary**: each macro's own `reads` list is
  what actually admits a key, and a parameter the macro does not read is a
  LOAD ERROR.
* `_STEP_OPT` = `unit` `dur_ms` `env` `hz` `ms` `base` `of` `src_label`
  `onsets`.

### 1.6 Every param's type and range (`_check_params`)

Applied to **every** track/action that carries the key:

| param | type | range | notes |
|---|---|---|---|
| `level` | number | `0.0 .. 1.0` | |
| `bars` | number | `1.0 .. 64.0` on `moment.fire` / `triangle.moment`; `0.0625 .. 64.0` on `gesture` / `pattern` / `step` | |
| `escalation` | number | `0.0 .. 3.0` | `ceremony.drop` only |
| `ceremony` | number | `0.0 .. 3.0` | `ceremony.drop` only |
| `on` `white` `gasp` `finale` `lit` `crossed` | bool | — | strict `true`/`false` |
| `name` `carrier` `arc` `hit` `reveal` `why` | str | — | |
| `keys` `surfaces` | list[str] | for `accent.hit`, `surfaces` ⊂ `("movers","lasers","ceiling","triangle")` | |
| `dur_ms` | number | `0 .. 60000` | |
| `unit` | str | `both` / `L` / `R` / `alt` | `alt` alternates per HIT |
| `symmetry` | str | `mirror` / `unison` / `opposed` / `crossed` / `canon` / `solo_L` / `solo_R` | |
| `size` `x` `y` `angle` `flow` `yflip` `wave` | number | `0.0 .. 1.0` | ROOM space; `x = 0` is house left |
| `draw` | number | `0.0 .. 255.0` | **bench-refused today** (§3.5.5) |
| `hz` | number | `0.0 .. 64.0` | L13 caps bursts at `cfg.LASER_STROBE_MAX_HZ` = 8.0 |
| `ms` | number | `0 .. 60000` | |
| `frames` | number | `1.0 .. 400.0` | 1 frame = `cfg.TIMECODE_FRAME_S` = 25 ms |
| `beats` | number | `0.0 .. 64.0` | |
| `len_bars` | number | `0.0625 .. 64.0` | |
| `repeat` | int | `1 .. 256` | |
| `spin` | obj | `{"v": 0.0 .. 0.30, "ccw": bool}` | `v > 0` takes CH10 away from `angle` for the rest of the show |
| `onsets` (on a `step`) | str | must be in `cfg.TIMECODE_LANES` = `kick snare wub wub_lfo vocal lead` | a DECLARATION for L7b, not a renderer input |

### 1.7 STATE semantics the app's timeline must model

* `Cue.is_state` = `TRACK_ACTIONS[track][action]["state"]`.
* `Cue.key` is the **dial identity**: `("look", action)` on the look track,
  `("lasers", "state", unit)` for laser statements (so an L statement and an
  R statement are two dials and both survive a seek), `(track, action)`
  otherwise. On a seek, only the LATEST state cue `<= pos` per key is
  re-asserted.
* `Cue.lead_s()` — how early the cue dispatches so the photons land on the
  authored instant:
  * state cues: **0** (a scene change is not a hit),
  * `step` / `gesture` / `pattern` on the **lasers** track: **0** — the
    schedule lead is applied exactly once, by `dmx.laser`, inside the DMX
    thread,
  * `step` / `gesture` / `pattern` on any other track: `surface_lead_s(track)`,
  * `accent`: the max lead over its `surfaces`,
  * `moment` / `ceremony` / `room` / `triangle`: the max lead over
    `_TRACK_SURFACES[track]`.

  Config leads: movers `0.052`, lasers `0.052`, ceiling `0.030`, triangle
  `0.040` s.
* `Cue.due_s = t_s - lead_s() + delay_s`.
* **Impact ordering** (`_apply_impact_ordering`): every STATE cue within
  `cfg.TIMECODE_IMPACT_WINDOW_S` (30 ms) of an impact instant is given
  `delay_s = cfg.TIMECODE_IMPACT_ORDER_S` (25 ms = one DMX frame) so the
  impact's own frame publishes alone. Show this in the UI as a hairline
  offset; do not hide it and do not let a user "fix" it.
* **Missed-cue policy** (`TimecodePlayer`): nothing fires retroactively; the
  cursor resumes at the next cue `>= pos`; state cues re-assert from the
  latest one `<= pos`. A re-asserted cue is NOT marked fired, so a seek
  backwards over it still fires it on time.

### 1.8 The PATTERN cue — the step sequencer

A `*.pattern` cue is a **bar-length deterministic step sequencer**. It is a
CONTAINER: the loader expands it into per-step events and removes it from the
dispatch list. Reaching the Director with a `pattern` action is an error
("expands at load and never dispatches").

```json
{"at": {"bar": 66}, "label": "build: size ladder into the gate",
 "track": "lasers", "action": "pattern",
 "params": {
   "len_bars": 2, "repeat": 1, "grid": 16,
   "lanes": {
     "size": {"unit": "both", "base": 0.30, "hit": 0.80, "env": [0, 2, 6],
              "steps": ["3.4.5.5.6.6.7.7.", "8.8.9.9.x.x.x.x."]},
     "gate": {"unit": "alt", "ms": 60,
              "steps": ["................", "....x...x......."]}}}}
```

**Params**

| key | type | default | rules |
|---|---|---|---|
| `lanes` | obj | **required**, non-empty | `{lane_name: lane_object}` |
| `len_bars` | number | `1.0` | `0.0625 .. 64.0`; the window one repetition covers |
| `repeat` | int | `1` | `1 .. 256`; repetition `r` starts at `t_s + r * len_bars * bar_s` |
| `grid` | int **or** obj | `show.steps_per_bar` (`beats_per_bar * 4`) | int = steps per bar; obj = `{"onsets": "<lane>", "quantize": 32}` |
| `vary` | obj | `{}` | see below |
| `unit` `onsets` `quantize` | — | — | accepted at the top level by the type gate; the lane's own `unit` is what the expander reads |

**Lanes per track** (`LANE_KINDS`) — a lane name outside its track's list is
a load error:

| track | lanes |
|---|---|
| `lasers` | `size` `size_follow` `gate` `color` `x` `y` `angle` `yflip` `draw` `pattern` `lit` `canon` `freeze` `symmetry` |
| `movers` | `dim` `pose` `flash` |
| `ceiling` | `dim` `flash` `program` |
| `triangle` | `dim` `flash` |

**Lane object**

| key | applies to | meaning |
|---|---|---|
| `steps` | every lane except `size_follow` (where it is forbidden and `follow` is required) | the step string, or a list of per-bar strings. `|` also separates bars; whitespace ignored. **Length must be exactly `grid * len_bars`** or it is a load error |
| `unit` | all | `both` / `L` / `R` / `alt` |
| `base` | all | the lane's rest value. Default: `show.bed_level` for a `dim` lane; the statement in force for a named laser dimension; else `size 0.5, x 0.5, y 0.6, angle 0, draw 0, yflip 0, lit 1`, `0.0` otherwise |
| `hit` | level lanes (`size` `dim` `draw`) | the value `x` produces. Default `1.0` |
| `range` | position lanes (`x` `y` `angle`) | `[lo, hi]`, default `[0.0, 1.0]` — the 16 hex places span it |
| `env` | level lanes | `[attack, hold, release]` in FRAMES; default `(0, 2, 6)`. The event's `dur_s = max(min_event_s, sum(env) * frame_s)` |
| `ms` | gate lanes | chop/burst length; default 75 ms for a chop, 250 ms for a burst |
| `hz` | gate lanes | burst rate; default 6.0 |
| `tokens` | token lanes (`color` `pattern` `pose` `program` `flash` `symmetry`) | `{char: value}` — a token lane spells its values out so the cue sheet reads. A `pattern` token must be a bench-table name; a `color` token must be `c1`/`c2` or a CH2 colour |
| `follow` | `size_follow` only | `{"lane": "wub_lfo", "amp": 0.25}` |

**Step characters** (`_step_value`)

| char | on a level lane (`size` `dim` `draw`) | on a position lane (`x` `y` `angle`) | on a token lane | on a bool lane (`yflip` `lit`) | on the `gate` lane |
|---|---|---|---|---|---|
| `.` | rest (no event) | rest | rest | rest | rest |
| `-` | **sustains the previous event** of that lane by one step; emits nothing new | same | same | same | same |
| `_` | forced return to `base` (an event) | same | same | same | same |
| `x` | `hit` | `range[1]` | *illegal* | `1.0` | a **chop** (dark for `ms`) |
| `1`–`9` | `base + (hit - base) * n/9`; `0` = `base` | — | *illegal* | `0`/`1` only | *illegal* |
| `0`–`9`,`a`–`f` | — | 16 positions across `range` | *illegal* | — | *illegal* |
| `s` | *illegal* | *illegal* | *illegal* | *illegal* | a **burst** at `hz` for `ms` |
| any key of `tokens` | — | — | that token's value | — | — |

Anything else on any lane is a load error naming the character.

**Event durations produced by the expander** (`_add_lane_event`)

* gate lane -> `dur_s = max(min_event_s(), ms/1000)`; value `"chop"` or
  `"burst"`; `hz` carried only for a burst.
* level lane -> `dur_s = max(min_event_s(), sum(env) * frame_s())`.
* position / token / bool lane -> `dur_s = max(min_event_s(), step_s)`.

`frame_s()` = `cfg.TIMECODE_FRAME_S` = **0.025 s**;
`min_event_s()` = `frame_s() * cfg.TIMECODE_MIN_EVENT_FRAMES` = **0.050 s**
(L13's floor: "anything shorter is not a note, it is a glitch with an
author").

**The onset grid** — the reason the rebuild exists:

```json
"grid": {"onsets": "wub", "quantize": 32}
```

The step string is applied to the **transcribed onsets of that lane inside
the window** instead of to grid slots, cycling if there are more onsets than
characters. `onsets` must be one of `cfg.TIMECODE_LANES`. Each event's
duration runs to the next onset (or the window end), floored at
`min_event_s()`. **A lane that asks for an onset lane the annex does not
carry expands to nothing and fails loudly** — that is deliberate.
`quantize` (default `cfg.TIMECODE_LANE_QUANTIZE` = 32) is *not* a renderer
input: it is the resolution L7b prices that lane's gap histogram at.

**`size_follow`** — the aperture tracks the bass LFO:

```json
"size_follow": {"unit": "both", "follow": {"lane": "wub_lfo", "amp": 0.25}}
```

Emits **one event per extremum** of the annex's `wub_lfo` rate segments,
phase-locked to the authored grid (not to the segment's own start), value
`base ± amp` clamped to `0..1`, `dur_s = max(min_event_s, half_cycle)`. It
SWITCHES RATE when the bass does — that is the anti-generator tell L7e was
written for.

**`vary` — variety without randomness**

```json
"vary": {"cycle": ["A", "A", "B", "A"],
         "B": {"lanes": {"dim": {"steps": ["x...4...x...9...", "..."]}}},
         "swap_units_every_bars": 4,
         "cycle_beats": 3,
         "cycle_lane": "size"}
```

| key | effect |
|---|---|
| `cycle` | list of variant names, indexed by repetition. `"A"` = the base lanes. Every other name must have a sibling object beside it or it is a load error. A variant overrides lanes **field by field** (`_merge_lanes`), so a variant that changes one step string keeps every other lane verbatim |
| `swap_units_every_bars` | int; rotates `L`<->`R` for lanes whose `unit` is `L` or `R`, every N bars |
| `cycle_beats` | int; rotates the step string left by `(rep * len_bars * beats_per_bar) % cycle_beats` beats. **3 against a 4-beat bar is what L7d asks for, and it needs `repeat > 1` to re-phase anything.** Inert in onset mode |
| `cycle_lane` | str; restricts `cycle_beats` to one lane |

### 1.9 The GESTURE cue — the 19 macros

```json
{"at": {"t_s": 202.728}, "label": "KEEPER: DROP 2B - the dragged slam",
 "track": "lasers", "action": "gesture",
 "params": {"kind": "white_hit", "frames": 4, "crossed": true, "size": 1.0}}
```

The registry is **data**: `docs/shows/_gestures.json` (`{"gestures": {...}}`)
when it exists, else `_DEFAULT_GESTURES` in `show/timecode.py`. The JSON file
WINS wholesale — it is not merged. It carries **19** macros today (the
shipped fallback carries 16). Adding a twentieth is a data edit.

**The `reads` gate.** `_check_gesture` refuses any param outside
`{"kind", "unit"} ∪ spec["reads"]`. `tests/test_timecode.py` group 20 asserts
`reads == defaults.keys() == the set of $params the ops actually consume`,
for every macro.

**Op vocabulary** (`expand_gesture`) — deliberately not a scripting language:

| op | emits |
|---|---|
| `set` | one event; `dur_s` = `frames * frame_s`, else `beats * beat_s`, else `min_event_s` |
| `ramp` | `steps` events linearly `from` -> `to` over `beats`/`bars`; the FIRST is `kind="gesture"` (counted), the rest are `kind="sweep"` (rendered, matched on the wire, **not counted** — §5.1's "a sweep counts as one event") |
| `ramp_return` | as `ramp` but out and back; apex at `f = (n-2)/(n-1)` |
| `ladder` | as `ramp`, discrete steps |
| `burst` | one `gate` = `"burst"` event at `hz` for `ms` |
| `dark` | one `gate` = `"chop"` event for `frames` frames |
| `dark_other` | one `gate` = `"chop"` on the OTHER unit for `beats` |
| `pulse` | one level event with an `[attack, hold, release]` env |
| `mark` | one **control** event (`control=True`): rendered-obeyed, never drawn on its own instant, exempt from L11's "every event renders bytes". `canon` and `freeze` only |

**Op value grammar** (`_resolve`): a number; `"$param"` (the gesture's own
parameter); `"$state.<dim>"` (the statement in force on that unit);
`"+0.4"` / `"-$span"` (relative to the statement). Nothing else.
`"when": "$crossed"` on an op makes it conditional.

**The 19 macros**

| kind | reads (defaults) | ops | impact? |
|---|---|---|---|
| `wipe_through` | `beats` 1.0, `span` 0.4 | one `both` x-ramp from `$state.x` by `+span`, 8 steps | |
| `split` | `beats` 1.0, `span` 0.4 | **unison only**: L x-ramp `+span`, R x-ramp `-span` | |
| `flyover` | `beats` 2.0, `to` 0.35 | `both` y `ramp_return` from `$state.y` to `to`, 8 steps | |
| `stairs` | `beats` 4.0, `steps` 8, `from` 0.2, `to` 0.8 | `both` x `ladder` | |
| `stairs_rt` | `beats` 2.02, `steps` 16, `from` 0.3, `to` 0.68 | `both` x `ramp_return` | |
| `strobe_burst` | `hz` 6.0, `ms` 250 | `gate` `burst` | |
| `black_stab` | `frames` 3 | `gate` `dark` | |
| `color_snap` | `color` "c1", `frames` 2 | `both` colour `set` | |
| `white_hit` | `frames` 4, `crossed` true, `size` 1.0 | `lit` 1 + `color` white + `size` + (`when $crossed`) one `both` x `set` 0.75 | **yes** |
| `cross` | `frames` 4 | one `both` x `set` 0.75 | **yes** |
| `uncross` | `beats` 1.0, `span` 0.4 | one `both` x ramp 0.75 -> `0.75 - span` | |
| `write_on` | `beats` 2.0, `to` 63 | `both` `draw` ramp 2 -> `to` | **REFUSED today** (§3.5.5) |
| `angle_sweep` | `bars` 1.0, `to` 0.5, `steps` 8 | `both` angle ramp from `$state.angle` | |
| `solo` | `unit` "L", `beats` 1.0 | `dark_other` | |
| `canon` | `offset` "1/8", `bars` 4.0 | `canon` `mark` (control) | |
| `freeze` | `beats` 4.0 | `freeze` `mark` (control) | |
| `rehit` | `size` 0.7, `color` "c1", `frames` 4 | `lit` 1 + colour set + size `pulse` env `[0,2,6]` | **yes** |
| `fan_bounce` | `to` 0.20, `beats` 0.5, `steps` 5, `unit` "both" | one y ramp from `to` back to `$state.y` — the SNAP is the attack, the climb is the recovery | |
| `fan_bounce_x4` | same | four of the above at `at` 0.0/1.0/2.0/3.0 beats — four counted events | |

**The per-unit x/angle trap, enforced at LOAD.** The renderer passes an
excursion's `x` / `angle` through the statement's symmetry, so a `unit: "L"`
or `"R"` x/angle op is room space **only under `unison`**. `expand_gesture`
raises `TimecodeError` otherwise. Y has no such rule (`_render_unit` writes y
straight through), which is why `fan_bounce` is per-unit-expandable under
every symmetry.

### 1.10 What "EXPANDED" means

`load_show()` calls `expand_show(show)` once, at load, and stores
`(show.expanded, show.cues)`.

* `show.source_cues` — the HAND-WRITTEN list. This is what the cue sheet
  prints and what a human diffs. **This is what the app owns.**
* `show.expanded` — a tuple of `ExpandedEvent`, globally sorted by
  `(t_s, track, dim, unit)` and re-numbered `seq = 0..n-1`. **Every §5 metric
  is computed on this list**, the wire gate matches each row to a byte delta,
  and the player dispatches each individually.
* `show.cues` — the dispatchable list. Containers (`pattern`, `gesture`,
  `lasers.state`) are replaced by one `Cue` per expanded event, with
  `i = EXPANDED_CUE_BASE + seq` (`EXPANDED_CUE_BASE = 100000`) so a
  hand-written cue's id never moves when a pattern beside it gains a step,
  and a log line tells them apart at a glance.
* `cfg.TIMECODE_EXPAND_MAX` = 20000 — passing it is a load error naming the
  cue (a mistyped `repeat`).

**`ExpandedEvent` fields**

| field | meaning |
|---|---|
| `seq` | position in the canonical list |
| `src` | the source cue's authored index — **the app's back-link from a rendered event to the UI object** |
| `t_s` | library seconds; the SOUND's instant |
| `track` | `lasers` / `movers` / `ceiling` / `triangle` / `room` |
| `dim` | the lane / dimension moved (or `"state"` for a statement) |
| `value` | float, a token string, or (for `kind="state"`) the whole params dict |
| `unit` | `both` / `L` / `R` |
| `dur_s` | how long it lasts (`0` = until the next one) |
| `kind` | `step` / `state` / `gesture` / `accent` / `dim` / `sweep` / `control` |
| `source` | `pattern` / `gesture` / `cue` / `state` |
| `section`, `rank`, `bar`, `slot` | metering tags; `slot` is the sixteenth slot inside the bar, quantised to NEAREST and wrapped |
| `hz` | gate lanes only |
| `env` | level lanes: `(attack, hold, release)` frames |
| `label` | the source cue's label, or the gesture's `"<label> · <kind>"` |
| `control` | a marker the renderer obeys but does not draw (canon, freeze) — the one stated exemption from L11 |

`ExpandedEvent.counts` = `kind != "sweep" and not control` — that is the
definition of an EVENT for every density and periodicity law.
`ExpandedEvent.is_dark` = a laser event with `dim == "gate"`, or `dim == "lit"`
with a falsy value.

**`<song>.timecode.expanded.json`** (`write_expanded`, schema
`"timecode.expanded/2"`): `song`, `source_file`, `show_file`, `schema`,
`authority`, `bed`, `grid` (incl. `steps_per_bar`), `sections[]`, `counts`
(`source_cues`, `events`, `laser_events`), and `events[]` = every
`ExpandedEvent.as_json()`. **This file is what fires. The app's "show me what
this actually does" view reads it.**

**`LaserSchedule`** (`laser_schedule(show)`, published on
`ShowFrame.laser_schedule`): the laser half of the expansion, immutable and
precomputed. The consumer contract the DMX thread implements against:

```
sched.lead_s              seconds to ADD to song_pos_s before lookup
                          (cfg.LASER_SCHEDULE_LEAD_S = 0.075)
sched.state_at(t)         {"L": {...}, "R": {...}} composed statement at t
sched.active(t)           events whose [t_s, t_s+dur_s) covers t
sched.window(t0, t1)      events with t0 <= t_s < t1, in order
sched.index_at(t)         first index with t_s >= t (bisect cursor)
sched.events              the whole tuple, sorted by t_s
sched.states              ((t_s, unit, params), ...) statement changes
sched.palettes            name -> {c1, c2, ...}
sched.beat_s, .bpm, .allow_unverified, .version (= 2)
```

**`state_at()` is exactly what the app's laser preview should call** to draw
the picture at the playhead without rendering anything.

---

## 2. THE VALIDATOR AS AN API

The CLI (`python -m show.timecode <verb> <file>`) is a thin wrapper. The app
calls the functions. Everything below is importable from `show.timecode`.

### 2.1 The call table

| CLI verb | function | signature | returns | raises |
|---|---|---|---|---|
| — | `load_show` | `load_show(path, *, expectations="cache") -> TimecodeShow` | the parsed + expanded show | `TimecodeError` |
| `validate` | `validate_file` | `validate_file(path, *, build=False, timeline=None) -> (TimecodeShow, list[str])` | the show and a list of human warning strings; `show.laws` is set | `TimecodeError` |
| `precompute` | `validate_file(..., build=True)` | as above | also writes `<song>.timecode.anchors.npz` | `TimecodeError` |
| `expand` | `load_show(path, expectations="off")` then `write_expanded(show)` | `write_expanded(show, path=None) -> Path | None` | the path written, or `None` on an OS error | `TimecodeError` from the load |
| `laws` | `check_laws` | `check_laws(show) -> LawReport` | the verdict | never (each law is individually try/except'd into a `law check raised` FAIL row) |
| `cuesheet` | `cue_sheet_md` | `cue_sheet_md(show, warns=()) -> str` | the markdown | — |
| `anchors` | `load_expectations` / `build_expectations` | `build_expectations(show, *, write=True) -> AnchorExpectations` | the measured patches | needs the WAV |
| — | `laser_schedule` | `laser_schedule(show) -> LaserSchedule` | the DMX thread's view | — |
| — | `load_registry` | `load_registry(directory=None, *, expectations="cache") -> (list[TimecodeShow], list[str])` | shows + per-file error strings. **Skips `_*.timecode.json`** | never |
| — | `resolve_song_keys` | `resolve_song_keys(shows, *, db=None) -> int` | how many resolved a content key from `songbrain/db.npz` | never |
| — | `resolve_show` | `resolve_show(shows, title, song_id="") -> (show|None, how, misses)` | the ONE identity ladder; `how` ∈ `key`/`title`/`title~`/`none`/`ambiguous` | never |
| — | `known_names` | `known_names() -> dict[str, set]` | the Director's live vocabularies (§3) | never |
| — | `gesture_registry` | `gesture_registry(directory=None) -> dict` | the macro table, cached per directory | never |
| — | `laser_pattern_bytes` | `laser_pattern_bytes(name) -> (group, sel_0_1, verified, known)` | | never |
| — | `laser_color_byte` | `laser_color_byte(name, palettes=None) -> (ch2, verified)`; `ch2 < 0` = unknown | | never |
| — | `laser_pattern_class` | `laser_pattern_class(name) -> str` | the shape FAMILY (`tall` folded to `fanlike`), `""` if unknown | never |
| — | `laser_capability` | `laser_capability(name) -> bool` | is this channel capability bench-licensed | never |
| — | `parse_steps` | `parse_steps(steps, grid, len_bars, where, path) -> str` | the normalised step body | `TimecodeError` |

### 2.2 The live-editing loop

Measured on `docs/shows/levity_pop_off.timecode.json` (1105 source cues ->
2141 expanded events), `.venv\Scripts\python.exe`, this machine:

```
load_show(expectations="off")   0.194 s
check_laws(show)                0.108 s
validate_file(...)              0.381 s   (adds registry probes, the annex
                                           cross-check and the anchor report)
```

**That is fast enough to run on every edit** — the app should re-validate on
a ~250 ms debounce and paint the law table live. Two things to set first:

```python
import config as cfg
cfg.TIMECODE_EXPAND_WRITE = False   # do not churn <song>.timecode.expanded.json
                                     # on every keystroke; write it on save
```

and validate **from an in-memory dict** by writing to a temp path rather than
the real show file, so an intermediate edit never becomes the armed artifact.
`load_show` takes a path only — there is no dict entry point. (If a builder
wants one, add `load_obj(raw, path_for_messages)` in a separate change; do
not fork the parser.)

The `render`-scope law rows (`L11`, `L14`) import `dmx.laser` and dry-render
against two real `ZQ03251Laser` objects. That import is ~0.1 s once, then
cached. `cfg.TIMECODE_DRY_RENDER = False` disables them (they then report as
a `warn` PASS) — useful for a fast inner loop, but the app must run them
before it lets anyone publish.

### 2.3 `LawReport` / `LawRow`

```python
@dataclass(frozen=True)
class LawRow:
    law: str          # "L1".."L18", "L7a".."L7d", "L*"
    name: str         # the row's stable identity, WITH the law
    ok: bool
    detail: str       # ALWAYS carries the number that decided it
    scope: str        # "list" | "render" | "wire"
    severity: str     # "error" | "warn" | "info"

@dataclass
class LawReport:
    show: str
    rows: tuple
    failures  -> [r for r in rows if not r.ok and r.severity == "error"]
    warnings  -> [r for r in rows if not r.ok and r.severity == "warn"]
    ok        -> not failures
    as_json() -> {"show","ready","failed","warned","rows":[{law,name,ok,detail,scope,severity}]}
    as_text() -> one fixed-width line per row: "PASS L4   <name>  <detail>"
```

**The row identity the app keys on is `(law, name)`** — those strings are
stable and are what a UI should map to a panel row. `detail` is free text and
changes with the numbers; never parse it.

**ERROR vs WARN, precisely.**

* `severity` is a property of the ROW, fixed in the source.
* `check_laws` does **not** know about authority. `LawReport.ok` is simply
  "no failed error row".
* `validate_file` is where authority binds:
  `hard = (show.authority == "exclusive" and cfg.TIMECODE_LAWS_ENFORCE)`.
  Every non-ok, non-info row becomes a warning STRING tagged `[FAIL]` when
  `hard and severity == "error"`, else `[warn]`.
* The `laws` CLI returns rc 1 when `not report.ok and authority == "exclusive"`.
* **`scope`** says who can answer the row: `list` = from the expansion alone;
  `render` = needs `dmx.laser`; `wire` = needs a full render through the real
  Director + DMXShow (§4) — those five rows are emitted as `info` PASS
  placeholders here and are actually measured by
  `logs/gate/wire_harness/wire_gate.py`.

### 2.4 The 66 row identities

A complete `exclusive` show emits **59 or 60** rows. 60 when the song has
KEEPER instants (`_KEEPERS` covers `overthinker` and `angst`, matched on the
`source_file` stem) — the `L16 the keeper instants` row is skipped entirely
otherwise. Measured: Overthinker 60, Angst 60, Type Sh*t / Bunker Buster /
Pop Off / Postman 59.

Several rows have a **degenerate twin** emitted instead of the real one when
the show cannot be measured (no sections, no drop windows, no annex). Those
twins are `warn`, and they are the app's signal that a *measurement is
missing*, not that a design is good.

| law | scope | sev | row name | threshold and config key |
|---|---|---|---|---|
| L1 | list | info | `authority` | emitted only when `authority == "shared"` |
| L1 | list | **error** | `no ceremony.drop under exclusive` | count must be 0 |
| L1 | list | **error** | `laser cue whitelist` | `lasers.cue` name ∈ `{off, authored, auto}` |
| L2 | list | **error** | `laser share of build/drop events` | worst build/drop section `>= cfg.TIMECODE_LAW_LASER_SHARE` (0.60); target 0.70 |
| L2 | list | warn | `laser share of build/drop events` | the twin: no build or drop section declared |
| L3 | list | **error** | `the laser pin is a gate, not a level` | no `lasers.dim` below 1.0 anywhere |
| L3 | list | **error** | `arm on + dim 1.0 authored` | both present (exclusive only) |
| L4 | list | **error** | `density floors and caps by section` | the `_L4` table below |
| L4 | list | warn | `density floors by section` | the twin: no `sections` declared |
| L4 | list | **error** | `the impact bar` | every `kind == "drop"` section's bar 1: `>= 10` laser events (8 at 3/4), `>= 16` all-surface events, on `>= 4` surfaces |
| L5 | list | **error** | `one lane per dimension per section` | no two `lane_map` lanes on one dimension |
| L5 | list | **error** | `transcribed onsets answered (+-1/32)` | `>= cfg.TIMECODE_LAW_ONSET_ANSWER` (0.90) of kick+snare+wub onsets inside drops have a laser event within `beat_s/8` |
| L5 | list | warn | `transcribed onsets answered` | the twin: no kick/snare/wub lanes in the annex for the drops |
| L5 | list | **error** | `no two excursions on one dimension` | per `(dim, unit)`, no overlap between two different source cues. `gate` is deliberately EXEMPT |
| L6 | list | **error** | `longest laser statement hold` | `<= cfg.TIMECODE_LAW_STATEMENT_DROP_BARS` (8) bars inside a drop, `cfg.TIMECODE_LAW_STATEMENT_BARS` (16) outside |
| L6 | list | **error** | `statement changes per drop` | `>= 4` per drop (3 at 3/4) |
| L6 | list | **error** | `gestures per 8-bar drop window` | `>= 3` distinct gesture instants per 8-bar window of `>= 4` bars |
| L7 | list | warn | `anti-periodicity (8-bar windows)` | the twin: no window carries `>= 12` counted laser events |
| L7a | list | **error** | `subdivision entropy / slot spread` | entropy `>= cfg.TIMECODE_LAW_ENTROPY_44` (0.75) / `_34` (0.70); top slot `<= cfg.TIMECODE_LAW_SLOT_SHARE` (0.25); `>= cfg.TIMECODE_LAW_SLOTS_44` (8) / `_34` (6) distinct slots |
| L7b | list | **error** | `gap histogram per lane, against the music's own` | onset-derived lanes (`>= cfg.TIMECODE_LAW_GAP_LANE_MIN` = 6 instants): modal gap `<= source lane's own modal + cfg.TIMECODE_LAW_GAP_EXCESS` (0.10), and `>=` the source's distinct-gap count (capped at `cfg.TIMECODE_LAW_GAP_VALUES` = 4). Bar-grid residual: modal `<= cfg.TIMECODE_LAW_GAP_SHARE` (0.35) at 1/16, `>= 4` distinct values |
| L7b | list | warn | `merged-timeline modal gap (informational)` | the pre-v2.0 number, reported, never gated |
| L7b2 | list | **error** | `no two lanes running one rhythm` | two dims answering different sources sharing `>= cfg.TIMECODE_LAW_LANE_ECHO` (0.90) Jaccard of their quantised instants |
| L7c | list | **error** | `max identical bar run` | `<= cfg.TIMECODE_LAW_REPEAT_RUN` (2) identical consecutive bar vectors |
| L7d | list | **error** | `odd-cycle lane per drop` | every drop runs one `pattern` with `vary.cycle_beats` coprime with `beats_per_bar` AND `repeat > 1` |
| L8 | list | **error** | `laser-dark share inside drops` | `<= cfg.TIMECODE_LAW_DARK_CAP` (0.15) of the drop; a burst counts 0.5x, a single-unit event 0.5x |
| L8 | list | **error** | `laser rests (>= 1/8 per 2 bars)` | `>= floor(bars/2)` dark events of `>= beat_s/2` |
| L8 | list | **error** | `void before every impact` | darkness ending at the impact of `beat_s/2 .. 2*beat_s` |
| L8 | list | **error** | `pattern changes hide in the dark` | every CROSS-extent-family CH4/CH5 change while lit must sit inside a `>= 1 beat` dark window. Same-family switches are free once `pattern_chop` is verified (it is) |
| L9 | list | **error** | `white is an accent (<= 4 frames)` | no `color == "white"` event longer than `4 * frame_s` (100 ms) |
| L9 | list | **error** | `at most two hues at any instant` | `<= 2` distinct hues across both units |
| L10 | list | **error** | `symmetry changes per drop` | `2 .. 4` per drop |
| L11 | render | warn | `no-op events (restate what is already on the wire)` | the ONE row a shipped show is allowed to fail |
| L11 | render | **error** | `every authored name renders >= 1 byte` | dry-render on a real `ZQ03251Laser` |
| L11 | render | **error** | `bench-verified bytes only` | downgraded to `warn` when `allow_unverified` |
| L11 | render | **error** | `laser accents name a moment the lasers consume` | ∈ `LASER_MOMENT_NAMES` (§3.6) |
| L11 | list | warn | `no chop or re-light lost inside authored darkness` | CH1 already low on that unit at that instant |
| L11 | list | warn | `no excursion stepped over at a canon boundary` | nothing addressed to the delayed unit in the last `canon_offset` of a canon window |
| L12 | list | **error** | `the bed rests at the authored level` | no movers/ceiling/triangle `dim` event above `bed.level + cfg.TIMECODE_BED_EPS` (0.005). Regime B exempts non-mover cues tagged `regime: "B"` |
| L12 | list | **error** | `every wash surface has an authored dim` | all three of movers/ceiling/triangle (exclusive only) |
| L13 | list | **error** | `minimum event 2 frames / 50 ms` | `min_event_s()` |
| L13 | list | **error** | `no sustained 1/16 gate at a 3-beat bar` | only measured when `beats_per_bar != 4` |
| L13 | list | **error** | `gate bursts: <= 2 per bar, <= 0.5 s` | `cfg.TIMECODE_GATE_BURSTS_PER_BAR` (2), `cfg.TIMECODE_GATE_BURST_MAX_S` (0.5) |
| L13 | list | **error** | `authored strobe budget` | `sum(gate dur_s) + strobe-class room.holds (led_strobe x cfg.LED_STROBE_WEIGHT 0.5) <= strobe_budget_s` |
| L13 | list | **error** | `no burst above the strobe ceiling` | `hz <= cfg.LASER_STROBE_MAX_HZ` (8.0) |
| L13 | list | **error** | `pattern switches no faster than the bench's chop note` | every CH4/CH5 instant pair on one unit `>= chop_min_note` (`1/16`) at `chop_note_bpm` (90), floored to whole DMX frames = **150 ms** |
| L14 | render | **error** | `extent-aware authoring` | `abs(authored size - rendered size) <= cfg.TIMECODE_LAW_EXTENT_TOL` (0.05) after `_apply_extent` |
| L15 | list | **error** | `escalation strictly increasing` | per ranked drop: score `>= cfg.TIMECODE_LAW_ESCALATION` (1.15) x the previous, strictly more bar-1 events, strictly more distinct primitives, a different bar-1 sha1 |
| L15 | list | warn | `escalation by vocabulary` | the twin: fewer than two ranked drops |
| L16 | list | **error** | `the keeper instants` | every keeper authored within `cfg.TIMECODE_KEEPER_TOL_S` (0.010). Only emitted for a song with a `_KEEPERS` entry |
| L17 | list | warn | `non-drop laser event rate` | `_L17_CAP`: intro/speech/ambient/outro `<= 1.0`, breakdown `<= 1.5`, groove/verse/build-body `<= 3.0` laser ev/bar. The last `cfg.TIMECODE_BUILD_APPROACH_BARS` (2.0) bars of a build are exempt |
| L17 | list | **error** | `contrast ratio (floor 1.5x)` | drop ev/bar ÷ non-drop ev/bar `>= TIMECODE_CONTRAST_FLOOR` (default 1.5) |
| L17 | list | warn | `contrast ratio (target 2.5x)` | `>= TIMECODE_CONTRAST_TARGET` (default 2.5) |
| L17 | list | warn | `non-drop frames with any laser lit` | `<= TIMECODE_NONDROP_LIT_CAP` (default 0.95) |
| L17 | list | warn | `the longest laser rest outside the drops` | `>= TIMECODE_NONDROP_REST_BARS` (default 1.0) bars |
| L17 | list | warn | `movers in a drop are OFF or a silhouette` | max authored mover dim in/before each drop `<= TIMECODE_DROP_MOVER_SILHOUETTE` (default 0.05) |
| L18 | list | **error** | `every y excursion stays in the CH14 band` | every authored y in `0..1` |
| L18 | list | **error** | `every y excursion moves CH14` | `max(byte) - min(byte) >= 1` end to end |
| L18 | list | warn | `every y step moves a byte` | `steps - 1 <= amplitude_bytes` |
| L18 | list | warn | `y steps at least one DMX frame apart` | gap `>= frame_s` |
| L18 | list | warn | `y sweep rate inside the measured ladder` | `0.5 .. 2.0` bytes/frame (`LASER_PATTERN_TAGS.y_step_min_bytes_per_frame_usable/..._smooth`, `y_step_ladder`) |
| L18 | list | warn | `y motion does not pump the extent cap` | dry-rendered CH8 swing `<= 0.05` while CH14 travels |
| L* | wire | info | `CH1 = 235 on every lit frame without a gate event` | measured by `wire_gate.py` |
| L* | wire | info | `every expanded event matched to a wire byte delta` | ditto |
| L* | wire | info | `CH1 edges in any sliding 1 s window <= 16` | `cfg.TIMECODE_CH1_EDGES_PER_S` |
| L* | wire | info | `mover dimmer byte <= 64 on every frame` | ditto |
| L* | wire | info | `unrequested generative state changes = 0` | ditto |

**The `_L4` density table** — `(laser ev/bar floor, cap)` at 4/4, the same at
3/4, the all-surface floor, and the fraction of beats that must be touched:

| kind | 4/4 laser floor..cap | 3/4 laser floor..cap | all-surface floor | beats touched |
|---|---|---|---|---|
| `intro` `speech` `ambient` | 0.10 .. 0.50 | 0.10 .. 0.40 | 0.5 | — |
| `groove` `verse` | 1.00 .. 4.00 | 0.75 .. 3.00 | 2.0 | 25 % |
| `breakdown` | 0.25 .. 1.00 | 0.20 .. 0.80 | 1.0 | — |
| `build` | 2.00 .. 99.0 | 1.50 .. 99.0 | 3.0 | 40 % |
| `drop` `drop_body` | 6.00 .. 12.0 | 4.00 .. 9.00 | 8.0 | 90 % |
| `fill` | 8.00 .. 99.0 | 6.00 .. 99.0 | 10.0 | 100 % |
| `outro` | 0.00 .. 0.10 | 0.00 .. 0.10 | 0.3 | — |
| `void` | 0.00 .. 99.0 | 0.00 .. 99.0 | 0.0 | — |

### 2.5 What `validate_file` warns about that no law row covers

The app should surface these as their own panel — they are the ones that
cost gates:

1. **Registry misses** — a `look` / `palette` / mover program / pose / laser
   cue / LED program / moment / carrier / arc / hit name not in this build's
   registry. Also `pose: apron` ("refused on an uncalibrated rig").
2. **OFF-GRID authoring** — one line per hand-written `at.t_s` cue with its
   offset from the nearest bar AND the nearest 16th. Expanded steps are
   exempt (they are off-grid by construction). This is a decision, not an
   error, and the app should render it as an annotation on the timeline.
3. **The annex cross-check** — `grid.bpm` / `downbeat0_s` / `beats_per_bar`
   against the verified timeline; every anchor against
   `fingerprint_landmarks` (±50 ms); every off-grid cue against `landmarks`
   (±250 ms). No annex found is itself a warning.
4. **COVERAGE** — "with `confirm_n` N the hard lock cannot arm before T, so
   X of Y cues (Z %) never fire on a fresh play". Emitted above 10 %.
   **This is the single most important number in the app's header panel.**
5. **Anchor quality** — AMBIGUOUS and UNCALIBRATED (§1.2), plus
   "attack-sensitive: calibrated in the sidecar, nothing to re-author".
6. **No expectations cached** — "run `precompute` before the show".
7. **Profile unknown.**

### 2.6 The five commands, verbatim

```
.venv\Scripts\python.exe -m show.timecode validate   docs\shows\<song>.timecode.json
.venv\Scripts\python.exe -m show.timecode laws       docs\shows\<song>.timecode.json
.venv\Scripts\python.exe -m show.timecode expand     docs\shows\<song>.timecode.json
.venv\Scripts\python.exe -m show.timecode cuesheet   docs\shows\<song>.timecode.json --write
.venv\Scripts\python.exe -m show.timecode precompute docs\shows\<song>.timecode.json
.venv\Scripts\python.exe -m show.timecode anchors    docs\shows\<song>.timecode.json
```

`precompute` **must be re-run after every edit** — the `.anchors.npz` sidecar
is keyed on the file's own content (`_cache_key` hashes size+mtime of the WAV
and the anchor list, plus `SIG_VERSION`). A stale sidecar means the show
never reaches `LOCKED_HARD` and **nothing fires at all**. The app must treat
"precompute is stale" as a publish blocker and run it automatically on save.

### 2.7 REST, for a live-server view

`soundserver.py` (FastAPI) already publishes what a running show is doing:

| endpoint | what |
|---|---|
| `GET /show/timecode` | every registered show with its ARM STATE, whether it can hard-lock tonight, what `confirm_n` costs it, and the WHY-NOT when nothing matched |
| `GET /show/timecode/{song}/cues` | the authored cue list as loaded |
| `POST /show/timecode/{song}/preview/{t}` | dispatch the authored scene at `t` seconds on the real rig — every state cue up to there plus one-shots within `cfg.TIMECODE_PREVIEW_TOL_S` (0.2 s) |
| `POST /show/timecode/release` | hand every authored pin back to auto |
| `GET /status` | the live room state |

House style for anything the app renders in a browser:
`dashboard/index.html` — black ground, phosphor green `#2dff7f`, amber
`#ffb84d`, laser cyan `#5ce0ff`, `JetBrains Mono` + `VT323`, CRT scanlines,
`cursor: crosshair`. All colours are CSS variables on `:root`.

---

## 3. THE FIXTURE + EFFECT INVENTORY, AS DATA

### 3.0 Enumerate it at runtime — do not hardcode

Every list below is derivable in-process. The app should build its palettes
from these calls at startup so a new mover program or a bench unlock reaches
the UI without a code change:

```python
import show.timecode as tc
from dmx.mover_programs import MOVER_PROGRAMS      # 18 auto programs
from dmx.scenes import SCENES                      # 8 manual scenes
from effects.programs import LED_PROGRAMS          # 10 ceiling programs
from dmx.laser import LASER_CUES                   # 16 registry cues
from dmx import laser_authored as la
import show.director as d
import show.palettes as pal

vocab   = tc.known_names()        # look/palette/mover/laser/led/moment/pose/
                                  # carrier/fixture/arc/hit  (all as sets)
bench   = la.bench_table()        # {"patterns": 85, "colors": 18,
                                  #  "capabilities": 14, "version", "_doc"}
macros  = tc.gesture_registry()   # the 19 gestures, with reads/defaults/ops
lanes   = tc.LANE_KINDS           # authorable lanes per track
units   = tc.UNITS                # ("both","L","R","alt")
syms    = tc.SYMMETRIES           # the 7
kinds   = tc.SECTION_KINDS        # the 12
moments = tc.LASER_MOMENT_NAMES   # the 7 the LASER layer actually consumes
```

`known_names()` returns `{}` for any registry it cannot import — it is used
for WARNINGS only, so a show authored against a surface that lands next week
still loads. The app should treat an empty set as "unknown, do not warn",
never as "nothing available".

### 3.1 The rig, resolved

| fixture | n | universe | address | channels | notes |
|---|---|---|---|---|---|
| booth moving heads `booth1..booth8` | 8 | 0 | 300, 312, …, 384 (stride 12) | 12 | 16-bit pan/tilt; `MH_*` config band |
| mid movers `mid1..mid4` | 4 | 0 | 400, 411, 422, 433 (stride 11) | 11 | 8-bit pan/tilt; `MID_*` config band |
| lasers `laser_l` / `laser_r` | 2 | 0 | **450** / **470** | 16 | `laser_r` has `mirror=True`; ~0.9 ms apart on the wire |
| WLED ceiling | 8 rows x 200 | — | `cfg.WLED_IP` = 192.168.0.104 | — | driven by `effects.led_show.LedShow` |
| booth triangle | 1014 LEDs | — | `cfg.TRIANGLE_WLED_IP` = 192.168.0.100 | — | its OWN WLEDController; `effects.triangle.TriangleRenderer` |

Art-Net: `cfg.ARTNET_IP` 192.168.0.101 : 6454. Haze is not on the wire.
**No audience scanning** — the Y band and the extent rule are what enforce it
(§6).

Mover geometry bands (mechanical fractions, `config.py`):
`MH_PAN_MIN/MAX` 0.525/0.785, `MH_TILT_MIN/MAX` 0.0/0.05 (inverted),
`MID_PAN/TILT` full 0..1, `MH_MAX_SLEW_PER_S` 1.4, `MH_APRON_DIM_MAX` 0.4.
Colour and gobo wheels are per-fixture-class dicts —
`MH_COLORS` (8 entries), `MH_GOBOS` `{open, dots, lines, break, star}`,
`MID_COLORS` (7), `MID_GOBOS` (5) — and are chosen **by the mover program**,
never by the show file. The show file's handles on the movers are exactly:
`program`, `pose`, `dim`, and the `dim`/`pose`/`flash` pattern lanes.

### 3.2 Mover programs — 26 authorable names

`movers.program` accepts the union of `MOVER_PROGRAMS` (18 rendered programs)
and `dmx.scenes.SCENES` (8 manual scenes). `"auto"` releases the pin.

**The 18 programs** (`dmx/mover_programs.py`; each is a class with
`enter(ctx)` / `render(ctx)` driven entirely by the `ShowFrame` — they take
**no authorable parameters**):

| name | class | what it looks like |
|---|---|---|
| `ballyhoo` | `Ballyhoo` | RA rank 7 — the fast audience ballyhoo: every beam looping crowd |
| `beam_ladder` | `BeamLadder` | RA rank 12 — stepped tilts forming a diagonal ladder |
| `breakdown_drift` | `BreakdownDrift` | the breakdown; only the centre pair lit, emptiness is the tension |
| `build_rise` | `BuildRise` | the climb, and NO fast pan anywhere — the rise IS the effect |
| `center_bloom` | `CenterBloom` | peak/afterglow. CROWN held, pan static, tilts alternating |
| `crossover` | `Crossover` | CROSS held: odd heads one way, even the other, beams scissoring |
| `down_matrix` | `DownMatrix` | heads down into the crowd airspace |
| `drift` | `Drift` | idle and silence — WALL, nearly still; the line sways |
| `drop_ride` | `DropRide` | the Drop Kit voice — the ride-out after the slam |
| `drop_slam` | `DropSlam` | the drop, on the room's ONE envelope (`ShowFrame.drop_phase`) |
| `gobo_scatter` | `GoboScatter` | the SILHOUETTE's gobo voice — `scatter_chase` with a gobo |
| `lazy_ballyhoo` | `LazyBallyhoo` | THE groove static-fix: 4 of 8 heads on 12–24 s ellipses |
| `line_wave` | `LineWave` | the groove signature. FAN held, a DIMMER wave travels the line |
| `phrase_fan` | `PhraseFan` | the flower: FOCUS opens to FAN across exactly one phrase |
| `ping_pong` | `PingPong` | RA rank 17 — the crossing pendulum |
| `pod_work` | `PodWork` | RA rank 13 — the rig as four instruments trading bars |
| `prism_rake` | `PrismRake` | RA rank 6 — 8 heads x multi-facet prism = 24+ apparent beams |
| `scatter_chase` | `ScatterChase` | the user-requested signature: beams scattering in a chase |

**The 8 manual scenes** (`dmx/scenes.py`): `ambient_wash` `beam_fan`
`blackout` `build_riser` `color_cycle` `drop_strobe` `pulse_hits` `sweep`.

**Poses** (`movers.pose`, `POSE_NAMES`, 8): `wall` `fan` `fan_tight` `cross`
`crown` `focus` `sky` `apron`.
**`apron` is refused on an uncalibrated rig** and `validate_file` warns on it
by name — the app should mark it clearly and default to never offering it.

**Mover lanes** (`movers.pattern`): `dim` (a LEVEL — see §6.7), `pose`,
`flash`. A `flash` step goes through the JAM per-fixture path
(`JAM_FIXTURES`, 13 keys + `all`/`floor`) and needs `cfg.BUSK_ENABLED`
(true today; the Director logs one warning and refuses pose/dim/carrier cues
if it is ever turned off).

### 3.3 Ceiling (8 x 200 WLED) — 10 programs

`ceiling.program` / the `program` lane. `effects.programs.LED_PROGRAMS`:

| name | what it looks like |
|---|---|
| `afterglow_embers` | the shockwave's residue; per-beat soft depth pulses |
| `beat_bloom` | groove/peak; every beat an accent bloom born at the booth row |
| `breathe` | idle; a near-dark breath of the palette's dark end on an 8 s period |
| `charge` | lift; light drains from the back and piles against the booth |
| `depth_wave` | THE groove signature — one soft crest rolling booth→back |
| `embers` | deep; sparse palette embers igniting at random pixels and cooling |
| `row_tide` | deep groove; the booth→back gradient slides along the rows |
| `shockwave` | impact; the drop radiating FROM THE BOOTH |
| `starfield` | quiet groove; the dim gradient plus accent-coloured stars |
| `strobe_wall` | peak (edm/dnb); hard beat-locked full-ceiling accent pulses |

**Ceiling lanes**: `dim`, `flash`, `program`.
The ceiling consumes exactly **one** moment name today: `white_pop`
(`effects/led_show.py`). Everything else reaches it as a program change or a
dim.

### 3.4 The triangle (1014 LEDs)

Authorable surface: `triangle.dim` (v2.0 — `dim_triangle` on the ShowFrame,
folded into the output gain by `EffectRunner._apply_output_gain`),
`triangle.moment {name, bars}`, and the `dim` / `flash` pattern lanes.

Its renderer is otherwise autonomous: ambient hue eased toward the room
palette, a beat flash + one perimeter pulse per lap, a build ramp, and a drop
burst gated to the room's `hit`/`burst` phases (8 Hz off the wall clock, or a
soft palette bloom for `soft_drop` profiles) with a `sustain` plateau that
follows `frame.wub` for `wub_follow` profiles.

**Moments the triangle consumes** (7): `room_wave` `unison_hit` `re_hit`
`spotlight` `heartbeat` `laser_statement` `gasp`. Plus the ceremony blink at
`bars_to_drop <= CEREMONY_BLINK_BARS`.

### 3.5 The lasers — the authored vocabulary

Two ZQ03251 clones, universe 0, addresses **450** (`laser_l`, `mirror=False`)
and **470** (`laser_r`, `mirror=True`).

#### 3.5.1 The 16-channel map, and what a show may write

0-based indices inside the fixture (`ZQ03251Laser`), CH numbers as the manual
counts them, and `eval_show`'s `LX_*` constants for reading the wire:

| CH | idx / `LX_` | what | what a show may write |
|---|---|---|---|
| 1 | 0 `LX_SWITCH` | main switch | **`0` or `235` only** (`ON_VALUE`). No dimmer, no shutter. `<= 8 Hz` (`cfg.LASER_STROBE_MAX_HZ`) under a hard 10 Hz house rule; re-rate-limited at `blit()` |
| 2 | 1 `LX_COLOR` | colour | the bench colour names (§3.5.4). Jumps, never fades |
| 3 | 2 `LX_FLOW` | colour flow | forward band only, via `flow` 0..1. Texture, not a hit |
| 4 | 3 `LX_GROUP` | graphics group | `31` geo / `95` edge / `159` dots. **CH4 < 192 always** — the anim clipart groups are contract-banned |
| 5 | 4 `LX_PATTERN` | pattern select | the wheel: **85 named shapes** (§3.5.3) |
| 6 | 5 `LX_DYN` | built-in dynamics | never written; regression-gated `CH6 <= 1` |
| 7 | 6 `LX_DYNSPD` | dynamic speed | never written |
| 8 | 7 `LX_SIZE` | size | `int(size * 255)` then **extent-capped**. The workhorse |
| 9 | 8 `LX_SCALE` | auto scaling | never written; `CH9 == 0` |
| 10 | 9 `LX_ROT` | rotation | `angle` 0..1 -> CH10 `0..127` static angle (the only phase-lockable rotation); `spin.v` 0..0.30 -> `128..220` continuous spin (texture only, never a hit) |
| 11 | 10 `LX_XFLIP` | x-flip | pinned `[0,0]`. Can aim output out of plane |
| 12 | 11 `LX_YFLIP` | y-flip | `0` <-> `127` position band — the yflip CUT |
| 13 | 12 `LX_X` | x position | manual band `0..127`; instant galvo reposition, no slew |
| 14 | 13 `LX_Y` | y position | clamped into `cfg.LASER_Y_MIN..MAX` = **8..32** (`LASER_Y_INVERT` false, 0 = down); re-clamped at `blit()` |
| 15 | 14 `LX_WAVE` | x wave | gears; texture only, top gear unreachable under the 220 speed cap |
| 16 | 15 `LX_DRAW` | gradual draw | **REFUSED** — `draw_verified` is false |

Every speed-range write is capped at `cfg.LASER_MAX_SPEED_VAL` = 220
(scanner protection).

#### 3.5.2 The statement layer (`lasers.state`)

Eleven addressable dimensions of ONE unit in ROOM coordinates plus the pair
rules. All optional; a statement re-bases only what it names.

| key | type | range | maps to |
|---|---|---|---|
| `unit` | str | `both` / `L` / `R` / `alt` | which unit(s) this re-bases |
| `lit` | bool | — | CH1 (a GATE, never a level) |
| `pattern` | str | a bench-table name | CH4 group + CH5 select |
| `color` | str | a bench colour name, or `c1`/`c2` resolved through the palette | CH2 |
| `flow` | number | 0..1 | CH3 forward band |
| `size` | number | 0..1 | CH8, extent-capped |
| `x` | number | 0..1 | CH13; **0 = house left**, engine mirrors for the right unit |
| `y` | number | 0..1 | CH14 across the 8..32 band |
| `angle` | number | 0..1 | CH10 0..127 |
| `spin` | obj | `{v: 0..0.30, ccw: bool}` | CH10 128..220. **`v > 0` takes CH10 away from `angle`** |
| `yflip` | number | 0..1 | CH12 |
| `wave` | number | 0..1 | CH15 |
| `draw` | number | 0..255 | CH16 — **refused today** |
| `symmetry` | str | the 7 | the pair derivation, below |
| `canon_offset` | str/number | `1/8` `1/4` `1/2` or beats | how late the delayed unit replays |
| `palette` | str | a `laser_palettes` key | which palette `c1`/`c2` resolve through |
| `hero` | bool | — | hero authority flag |

**Symmetry** — a derivation of the RIGHT unit from the LEFT, applied only to
`both`-addressed state and excursions:

| mode | L | R |
|---|---|---|
| `mirror` | `x` | `1 - x` (one object, twice as wide) |
| `unison` | `x` | `x` (two sources, same aim) |
| `opposed` | as mirror | as mirror, spin counter-rotates |
| `crossed` | `max(x, 1-x)` | `min(x, 1-x)` — each aims PAST centre |
| `canon` | as mirror | R's EXCURSIONS replay `canon_offset` beats late |
| `solo_L` | — | R dark (gate) |
| `solo_R` | L dark | — |

Y is **never** mirrored. Under `mirror` the engine hands R the complement
angle (CH10 127 = 180°), which is invisible on a fan/line/ellipse and turns a
triangle/arch/V/star upside-down on R — until the rig check answers which way
R is hung, give R one explicit room angle and never write `angle` in a later
`both` statement.

#### 3.5.3 The 85 bench-verified shapes

`dmx/laser_bench.json["patterns"]`. Groups: **geo 42, edge 21, dots 22**.
Extent classes: **tall 62, line 11, fanlike 11, dot 1**.
Verified LIVE today: **84 of 85** — `pose127` is the only refused shape (it
renders, but is retired as a carrier). The raw JSON marks 83; `cone` is the
difference, unlocked by `config.LASER_BENCH_VERIFIED["patterns"]["cone"]`
after the 2026-08-21 bench session, and it resolves through `circle_sel` to
the user's ellipse at `geo 0`.

`extent_class` is the SAFETY class (§6.3); `laser_pattern_class()` folds
`tall` into `fanlike` to answer L8's "is this the same kind of picture"
question. `desc` is written for the app's shape picker — show it.

The table is generated from `dmx/laser_bench.json`. **raw** is that file's own
`verified` flag; **live** is what `laser_authored.resolve_pattern()` answers
TODAY, after `config.LASER_PATTERN_TAGS` and `config.LASER_BENCH_VERIFIED` are
applied on top. **Only `live` decides.** Enumerate it at runtime; never copy
this table into code.

| name | group | CH5 sel | extent_class | raw | live | desc |
|---|---|---|---|---|---|---|
| `two_dots` | dots | 16 | fanlike | yes | yes | two points (inferred) |
| `four_dots` | dots | 20 | tall | yes | yes | four points (inferred) |
| `8_dots` | dots | 32 | line | yes | yes | row/field of ~8 points (inferred) |
| `12_dots` | dots | 40 | line | yes | yes | ~12 points (inferred) |
| `dots` | dots | 51 | dot | yes | yes | the one dot field the v1 cues used (dots 51) (inferred) |
| `16_dots` | dots | 52 | line | yes | yes | ~16 points (inferred) |
| `20_dots` | dots | 60 | line | yes | yes | ~20 points (inferred) |
| `24_dots` | dots | 72 | line | yes | yes | ~24 points (inferred) |
| `28_dots` | dots | 80 | line | yes | yes | ~28 points (inferred) |
| `triangle_vertices` | dots | 100 | tall | yes | yes | three points at a triangle's corners (inferred) |
| `dotted_triangle` | dots | 112 | tall | yes | yes | triangle outline drawn in dots (inferred) |
| `finer_dotted_triangle` | dots | 120 | tall | yes | yes | triangle outline in finer dots (inferred) |
| `square_vertices` | dots | 132 | tall | yes | yes | four points at a square's corners (inferred) |
| `dotted_square` | dots | 140 | tall | yes | yes | square outline in dots (inferred) |
| `two_dotted_circles` | dots | 160 | tall | yes | yes | two circles drawn in dots (inferred) |
| `dotted_quarter_circle` | dots | 172 | tall | yes | yes | quarter circle in dots (inferred) |
| `dotted_semicircle` | dots | 200 | tall | yes | yes | half circle in dots (inferred) |
| `dotted_circle` | dots | 212 | tall | yes | yes | circle in dots (inferred) |
| `finer_dotted_circle` | dots | 220 | tall | yes | yes | circle in finer dots (inferred) |
| `pentagon_vertices` | dots | 232 | tall | yes | yes | five corner points (inferred) |
| `hexagon_vertices` | dots | 240 | tall | yes | yes | six corner points (inferred) |
| `octagon_vertices` | dots | 252 | tall | yes | yes | eight corner points (inferred) |
| `line_with_endpoints` | edge | 0 | line | yes | yes | line with a bright point at each end (inferred) |
| `fan_with_fill` | edge | 20 | fanlike | yes | yes | beam fan - practically the same look as dashed_line_fan (same family as the field-verified fan, byte 51) |
| `two_dashes_on_the_same_level` | edge | 32 | fanlike | yes | yes | two short beams/dashes side by side at the same height (inferred) |
| `dashed_line_fan` | edge | 40 | fanlike | yes | yes | beam fan: a spread of beams that reads as a row of dashes from the side |
| `fan` | edge | 51 | fanlike | yes | yes | the field-verified edge fan, the drop/groove carrier (byte 51) (inferred) |
| `finer_dashed_line_fan` | edge | 52 | fanlike | yes | yes | beam fan, more beams (finer spacing) than dashed_line_fan (inferred) |
| `even_finer_dashed_line_fan` | edge | 60 | fanlike | yes | yes | beam fan, finer still (inferred) |
| `finest_dashed_line_fan` | edge | 72 | fanlike | yes | yes | beam fan, the finest spacing (inferred) |
| `two_dashed_line_fans` | edge | 120 | fanlike | yes | yes | two beam fans (inferred) |
| `triangle_with_vertices` | edge | 132 | tall | yes | yes | triangle outline with bright dots at the corners (inferred) |
| `square_with_vertices` | edge | 140 | tall | yes | yes | square outline with bright corner dots (inferred) |
| `pentagon_with_vertices` | edge | 152 | tall | yes | yes | pentagon with bright corner dots (inferred) |
| `hexagon_with_vertices` | edge | 160 | tall | yes | yes | hexagon with bright corner dots (inferred) |
| `octagon_with_vertices` | edge | 172 | tall | yes | yes | octagon with bright corner dots (inferred) |
| `circle_with_points` | edge | 180 | tall | yes | yes | circle with bright points on it (inferred) |
| `dashed_circle` | edge | 192 | tall | yes | yes | circle made of dashes (inferred) |
| `coarse_dashed_circle` | edge | 200 | tall | yes | yes | circle of fewer, longer dashes (inferred) |
| `dashed_semicircle` | edge | 220 | tall | yes | yes | half circle of dashes (inferred) |
| `dashed_quarter_circle` | edge | 232 | tall | yes | yes | quarter circle of dashes (inferred) |
| `semicircle_with_endpoints` | edge | 240 | tall | yes | yes | half-circle arc with bright end points (inferred) |
| `quarter_circle_with_endpoints` | edge | 252 | tall | yes | yes | quarter-circle arc with bright end points (inferred) |
| `ellipse` | geo | 0 | tall | yes | yes | horizontal ellipse / circle - the circle_sel target; rotation-invariant |
| `line_legacy` | geo | 7 | line | yes | yes | byte 7, the line the v1/v2 generative cues used; identity on the wheel unconfirmed (inferred) |
| `dashed_elipse` | geo | 8 | tall | yes | yes | ellipse outline made of dashes (inferred) |
| `line` | geo | 12 | line | yes | yes | single straight horizontal line - the user-verified LINE (byte 12) |
| `squiggly_circle` | geo | 16 | tall | yes | yes | circle with a wavy outline (inferred) |
| `spiral` | geo | 20 | tall | yes | yes | spiral from centre outward (inferred) |
| `saw_wheel` | geo | 28 | tall | yes | yes | circle with sawtooth teeth (inferred) |
| `spiky_circle` | geo | 36 | tall | yes | yes | circle with a jagged/spiky outline (inferred) |
| `flower` | geo | 48 | tall | yes | yes | flower: petals around a centre (inferred) |
| `heart` | geo | 52 | tall | yes | yes | heart outline (inferred) |
| `triangle` | geo | 56 | tall | yes | yes | triangle outline (inferred) |
| `square` | geo | 60 | tall | yes | yes | square outline (inferred) |
| `diamond` | geo | 68 | tall | yes | yes | diamond (square on a corner) outline (inferred) |
| `cone` | geo | 71 | tall | no | yes | cone/circle - resolves to circle_sel (the user's ellipse at geo 0) (inferred) |
| `pentagon` | geo | 72 | tall | yes | yes | pentagon outline (inferred) |
| `octagon` | geo | 76 | tall | yes | yes | octagon outline (inferred) |
| `pinwheel` | geo | 80 | tall | yes | yes | pinwheel: curved blades radiating from the centre (inferred) |
| `picture_frame` | geo | 88 | tall | yes | yes | rectangle with a second rectangle inside - a frame/border (inferred) |
| `four_point_star` | geo | 92 | tall | yes | yes | four-point star (compass star) (inferred) |
| `star` | geo | 96 | tall | yes | yes | five-point star outline (inferred) |
| `arch` | geo | 100 | tall | yes | yes | arch - an upside-down U (inferred) |
| `double_arch` | geo | 108 | tall | yes | yes | two arches side by side (inferred) |
| `short_line` | geo | 116 | line | yes | yes | like 'line' but shorter (about half the width) (inferred) |
| `pose127` | geo | 127 | fanlike | no | **NO** | retired carrier, not authorable (inferred) |
| `snowflake` | geo | 132 | tall | yes | yes | six-armed snowflake (inferred) |
| `clock` | geo | 140 | tall | yes | yes | circle with radial hand(s), like a clock face (inferred) |
| `ring_of_triangles` | geo | 152 | tall | yes | yes | small triangles arranged in a ring (inferred) |
| `wide_fan` | geo | 158 | fanlike | yes | yes | the RB2 wide fan carrier (geo 158) (inferred) |
| `tri_blade_propeller` | geo | 160 | tall | yes | yes | three straight blades from the centre, propeller-like (inferred) |
| `half_arch` | geo | 168 | tall | yes | yes | one leg of an arch / a quarter curve (inferred) |
| `plus` | geo | 172 | tall | yes | yes | OUTLINE of a plus/cross shape (a drawn + with width) |
| `hourglass` | geo | 176 | tall | yes | yes | hourglass: two triangles tip to tip (inferred) |
| `four_squares` | geo | 192 | tall | yes | yes | 2x2 grid of squares (inferred) |
| `line_of_squares` | geo | 196 | tall | yes | yes | horizontal row of small squares (inferred) |
| `wide_rectangle` | geo | 200 | tall | yes | yes | one wide, flat rectangle (inferred) |
| `two_wide_rectangles` | geo | 208 | tall | yes | yes | two wide rectangles STACKED vertically |
| `segmented_circle` | geo | 212 | tall | yes | yes | circle broken into 4 arc segments with gaps |
| `dashed_line` | geo | 216 | line | yes | yes | horizontal dashed line (inferred) |
| `two_lines` | geo | 220 | tall | yes | yes | two parallel horizontal lines (inferred) |
| `v_shape` | geo | 228 | tall | yes | yes | V shape (two lines meeting at the bottom) (inferred) |
| `x_cross` | geo | 232 | tall | yes | yes | X: two crossing diagonal lines (inferred) |
| `thin_plus` | geo | 236 | tall | yes | yes | two intersecting thin lines forming a + |

#### 3.5.4 The 18 colours (CH2)

`laser_color_byte(name, palettes)` -> `(ch2, verified)`; `ch2 < 0` = unknown
name. A `laser_palettes` entry maps `c1`/`c2` onto one of these.

| name | CH2 | band | verified today |
|---|---|---|---|
| `white` | 5 | 0–69 fixed | **yes** — the brightest state the fixture has |
| `red` | 15 | 0–69 fixed | **yes** |
| `blue` | 25 | 0–69 fixed | **yes** |
| `pink` | 35 | 0–69 fixed | **yes** |
| `cyan` | 45 | 0–69 fixed | **yes** |
| `yellow` | 55 | 0–69 fixed | **yes** |
| `green` | 65 | 0–69 fixed | **yes** |
| `flow_whole` | 74 | 70–79 whole-colour flow | **NO** — never written on this clone |
| `pattern_default` | 84 | 80–89 pattern default | **NO** — never written |
| `rainbow7` | 92 | 90–94 | **NO** — never on the wire |
| `seg2_warm` | 98 | 95–109 2-seg | **yes** |
| `seg2` | 102 | 95–109 2-seg | **yes** |
| `seg2_cool` | 104 | 95–109 2-seg | **yes** |
| `seg3` | 119 | 110–129 3-seg | **NO** — unmeasured |
| `seg4` | 137 | 130–145 4-seg | **NO** — unmeasured |
| `seg8` | 153 | 146–161 8-seg | **yes** |
| `seg16` | 186 | 162–209 16-seg | **yes** (unlocked by `config.LASER_BENCH_VERIFIED`) |
| `seg32` | 232 | 210–255 32-seg | **yes** (same) |

L9 counts a segment bank as ONE gradient, not as several hues.

#### 3.5.5 The 14 capabilities, and what is REFUSED **today**

`laser_capability(name) -> bool`, resolved through three layers, lowest to
highest: `dmx/laser_bench.json` -> `config.LASER_PATTERN_TAGS` (the flags the
bench wizard's paste block writes) -> `config.LASER_BENCH_VERIFIED`
(`{section: {name: bool}}`). **Unlocking a byte after a bench session is a
DATA edit, never a code change** — the app must re-read the table at startup
and must never cache a verification decision.

| capability | verified | meaning |
|---|---|---|
| `gate` | **yes** | CH1 binary on/off — the only emission control |
| `size` | **yes** | CH8 manual size, 255 steps, no glitch, no budget |
| `colour_stab` | **yes** | CH2 jumps instantly |
| `x_step` | **yes** | CH13 manual band, instant galvo reposition |
| `y_move` | **yes** | CH14 manual band |
| `angle_band` | **yes** | CH10 0–127 static angle |
| `spin` | **yes** | CH10 128–220 continuous spin — texture only, never a hit |
| `flow` | **yes** | CH3 forward band — texture only |
| `wave` | **yes** | CH15 gears — texture only |
| `yflip_cut` | **yes** (unlocked 2026-08-21) | CH12 0<->127 |
| `pattern_chop` | **yes** (unlocked 2026-08-21) | CH4/CH5 mid-scan switch, `chop_min_note` `1/16` at `chop_note_bpm` 90 |
| `x_travel` | **yes** (unlocked 2026-08-21) | `max_span_per_beat` **0.6** |
| **`draw_band1`** | **NO** | CH16 manual band 1 (2–63) is the manual's claim, unconfirmed. Run `laser_test drawtest` |
| **`draw_band2`** | **NO** | CH16 manual band 2 (64–127), never written |

**The complete REFUSED set as of 2026-08-22 — what the app must grey out:**

| what | why | unlock |
|---|---|---|
| the `draw` statement key, the `draw` pattern lane, and the **`write_on` gesture** | `draw_band1` / `draw_band2` unverified — CH16 is the manual's claim | `laser_test.py drawtest` sets `draw_verified` |
| pattern `pose127` | renders, but retired as a carrier | data edit |
| colours `flow_whole` `pattern_default` `rainbow7` `seg3` `seg4` | never written on this clone | `laser_test.py` |

Everything else in the table above is verified and free today. The historical
refusals (`cone`, the whole pattern lane, `seg16`/`seg32`, `yflip`, x travel
> 0.4) were all closed by the 2026-08-21 bench session; `AUTHORING.md §7`
keeps that table only as history.

**The gate mechanism, so the app can reproduce it exactly.** `_RenderProbe`
(the L11 dry render) collects a name into `unverified` when:

* `laser_pattern_bytes(pattern)[2]` is false -> `"pattern:<name>"`
* `laser_color_byte(color)[1]` is false -> `"color:<name>"`
* any statement or event with `draw > 0` and `not laser_capability("draw_band1")`
  -> `"draw (CH16 manual band unmeasured)"`
* any statement or event with `yflip > 0` and `not laser_capability("yflip_cut")`
  -> `"yflip (...)"`
* any `pattern` EVENT while `not laser_capability("pattern_chop")`
  -> `"pattern chop (...)"`

and into `dead` (an unconditional ERROR — `laser_pattern_bytes(...)[3]` /
`laser_color_byte(...)[0] < 0`) when the NAME is not in the table at all.
`allow_unverified` downgrades the `unverified` row to a warning and nothing
else; it never touches `dead`.

#### 3.5.6 The 14 laser pattern lanes

`size` `size_follow` `gate` `color` `x` `y` `angle` `yflip` `draw` `pattern`
`lit` `canon` `freeze` `symmetry`.
`canon` and `freeze` are **control** markers (rendered-obeyed, not drawn,
exempt from L11's byte proof). `size_follow` is the wub follower and takes
`follow: {lane, amp}` instead of `steps`.
`gate` is exempt from L5's same-dimension overlap law (a chop legitimately
rides on top of the statement) — which is exactly why L11's
`no chop or re-light lost inside authored darkness` warn row exists.

#### 3.5.7 The 16 registry laser cues — and why only two are legal

`dmx.laser.LASER_CUES` publishes 16 names: `ambient_lines` `authored`
`beat_step` `breakdown_dots` `build_spin` `converge_diverge` `dot_scan`
`drop_burst` `fan_wipe` `gradient_line` `matrix_pop` `mirror_cross` `off`
`pillars` `scissor` `sky_fan`.

**L1 whitelists exactly `off` and `authored`** (and `auto`, which releases).
The other 13 are the generative vocabulary; authoring one under `exclusive`
is a law failure. `authored` is the CONTAINER cue that plays the published
`LaserSchedule` — it is pinned once at bar 0 and never changes.

### 3.6 Moments and accents — which names actually render, per surface

`MOMENT_BARS` publishes 16 names. Each surface reads its own subset. **A name
a surface does not read produces nothing on that surface**, silently — that
is RL-diagnosis root cause 3, and L11's `laser accents name a moment the
lasers consume` row is the fix for the laser half.

| moment | bars | lasers | movers | ceiling | triangle |
|---|---|---|---|---|---|
| `room_wave` | 2 | ● size pop at 1.75–2.0 bars | ● | | ● |
| `unison_hit` | 1 | ● size 1.12 for a beat | ● (0.25 bar) | | ● |
| `laser_statement` | 1 | ● 1 beat dark, then size 1.15 | ● (0.5 bar) | | ● |
| `re_hit` | — | ● size 1.15 for a beat | ● (1 bar) | | ● |
| `gasp` | — | ● all dark for one beat | ● | | ● |
| `fan_wipe` | 1 | ● the flyover latch | | | |
| `scissor_hero` | — | ● hero authority | ● (`PHRASE_BARS`) | | |
| `spotlight` | 2 | | ● | | ● |
| `heartbeat` | 2 | | ● | | ● |
| `call_response` | 1 | | ● | | |
| `crowd_dip` | 2 | | ● (apron; refused with no calibrated zone) | | |
| `strobe_chase` | 8 | | ● | | |
| `white_pop` | 1 | | | ● | |
| `beam_whip` | 1 | — | — | — | — |
| `triple_pop` | 1 | — | — | — | — |
| `scissor_arm` | 2 | — | — | — | — |
| `sheet_drop` | 2 | — | — | — | — |
| `laser_dark` | 1 | — | — | — | — |
| `pillars` | 4 | — | — | — | — |

The five rows marked `—` across the board are the **dead names**:
`beam_whip` `triple_pop` `scissor_arm` `sheet_drop` `laser_dark` (+ `pillars`
as a moment) are published by the Director and consumed by nothing. They are
still in `MOMENT_BARS`, so `validate_file`'s registry probe will NOT warn on
them — only L11 catches the laser ones. **The app must refuse to offer these
six as moment names at all.**

`LASER_MOMENT_NAMES` (what L11 enforces) = `fan_wipe` `gasp` `laser_statement`
`re_hit` `room_wave` `scissor_hero` `unison_hit`. It is discovered from
`dmx.laser.MOMENT_NAMES` when that module publishes it and falls back to
these seven; today the attribute does not exist, so the fallback is live.
The app should read `tc.LASER_MOMENT_NAMES`, not this list.

**`accent.hit`** is the syncopation weapon: one instant, several surfaces,
each armed with its OWN transport lead. Params: `moment` (the name),
`surfaces` (⊂ movers/lasers/ceiling/triangle, default all four), `dur_ms`
(the accent's own length — this is what lets two accents coexist in one bar),
`white`, `keys` (⊂ `JAM_FIXTURES`), `bars`. It publishes into
`ShowFrame.accents` — per-surface lanes `((surface, name, t0, dur_s), ...)` —
with `moment` still published underneath for surfaces that read only that.
**One lane per surface: a second accent on the same surface REPLACES the
first.**

### 3.7 Looks, palettes, carriers, arcs, hits, fixtures

| vocabulary | n | names |
|---|---|---|
| `look.look` (`LOOKS`) | 7 | `idle` `deep` `groove` `peak` `lift` `impact` `afterglow` |
| `look.palette` (`show.palettes.PALETTES`) | 11 | `aurora` `bloodmoon` `candy` `dusk` `ember` `jungle` `mono` `ocean` `toxic` `ultra` `voltage` |
| `room.hold/release` carriers (`MOMENTARY_NAMES`) | 15 | `strobe` `blinder` `gasp` `blackout` `sweep_l` `sweep_r` `canopy` `apron` `drop` `strobe_front` `strobe_bar` `strobe_gate` `led_strobe` `strips_dark` `lasers_dark` |
| strobe-class carriers (`STROBE_CLASS_MOMENTS`) | 5 | `strobe` `blinder` `strobe_front` `strobe_bar` `strobe_gate` — these SPEND the strobe budget while held (L13 prices them; `led_strobe` is billed at `cfg.LED_STROBE_WEIGHT` = 0.5) |
| `ceremony.drop` `arc` | 5 | `canopy` `chase` `soft` `strobe` `wub` (forbidden under `exclusive`) |
| `ceremony.drop` `hit` | 4 | `cross` `down` `scatter` `wall` (ditto) |
| `accent.hit` `keys` (`JAM_FIXTURES` + 2) | 14 | `mid1..mid4` `booth1..booth8` `floor` `all` |
| LED strobe class (`cfg.TIMECODE_STROBE_CLASS`) | 8 | `strobe_wall` `white_pop` `strobe` `blinder` `strobe_burst` `led_strobe` `white_hit` `pre_hit_flash` — the ONE exemption to the bed, capped at `cfg.TIMECODE_STROBE_EXEMPT_MAX_S` (0.60 s) per window and only on ceiling/triangle (**never movers**) |

Every look also carries its own program rings (which mover / laser / LED
programs it rotates through) — those are the *generative* layer and are inert
under `exclusive`, but the ring membership is still the best hint for "which
mover program goes with which look" in the app's presets:
`idle`→drift/off/breathe, `deep`→breakdown_drift/breakdown_dots/embers,
`groove`→line_wave·crossover·phrase_fan·lazy_ballyhoo·pod_work·beam_ladder·scatter_chase,
`peak`→center_bloom·line_wave·ballyhoo·prism_rake·ping_pong·scatter_chase·down_matrix,
`lift`→build_rise/build_spin/charge, `impact`→drop_slam/drop_burst/shockwave,
`afterglow`→center_bloom.

---

## 4. THE PREVIEW PATH — how the PLAY button works

There are **three** preview fidelities. The app should use all three, for
different interactions.

### 4.1 Fidelity 1 — the statement picture (instant, no render)

For "what do the beams look like at the playhead" while scrubbing.

```python
sched = show.schedule                    # a tc.LaserSchedule
st    = sched.state_at(t)                # {"L": {...}, "R": {...}}
live  = sched.active(t)                  # excursions sounding at t
soon  = sched.window(t, t + 0.5)
```

Compose `st[unit]` with `live` and draw the shape yourself from the bench
row's `group` / `sel_byte` / `extent_class` / `desc`. Cost: two bisects.
This is what makes a laser-pattern design canvas feel live.

To get the *bytes* rather than the picture, without a rig, instantiate the
same probe the validator uses:

```python
from dmx.laser import ZQ03251Laser
L = ZQ03251Laser(name="probeL", universe=0, addr=1,  mirror=False)
R = ZQ03251Laser(name="probeR", universe=0, addr=17, mirror=True)
for las in (L, R):
    las.set_gate(True, False, 1.0)       # MANDATORY: derives armed/emit_ok
# then exactly the sequence show.timecode._RenderProbe._apply uses:
las.reset_defaults(); las.set_gate(True, False, 1.0)
las.pattern(group, sel); las.color(ch2, flow_byte)
las.rotate_speed(v, ccw)  or  las.rotate_angle(angle)
las.size(size); las.pos(x, y); las.yflip(v); las.wave(v); las.draw(b)
las.on(lit)
bytes_out = list(las.ch)                 # 16 bytes, extent + Y band applied
```

That is a real fixture object: `_apply_extent()` runs in every setter, the Y
band clamps, the speed cap binds. **A size the extent rule cut is visible
here** — which is exactly what L14 measures and what the app should show the
designer live (§6.3).

### 4.2 Fidelity 2 — the full offline wire render (the PLAY button)

`logs/gate/wire_harness/wire_drive.py` is the reference implementation and
the app should CALL IT, not copy it.

```python
import sys, os
ROOT = r"C:\Users\gmhai\Downloads\files"
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "logs", "gate", "wire_harness"))
import wire_drive as wd
import show.timecode as tc

wd.quiet_logs()
show = tc.load_show(r"docs\shows\<song>.timecode.json", expectations="cache")
tc.resolve_song_keys([show])          # the CONTENT KEY the fake lock carries
cached = wd.load_cached(show)         # the cached analyzer sweep; builds it
                                      # from the WAV on first use (~1 min)
wire, info = wd.render(show, cached, dur_s=None, label="app-preview")
```

**What `render()` instantiates, in order** (this IS the room):

1. `dmx.show.ArtNetLink` is monkey-patched to `wire_drive.FakeLink` — a
   datagram counter. Nothing reaches the network.
2. `wire_drive.reset_room_state()` — clears `dmx.laser.DUTY`,
   `dmx.laser._FLY` and `dmx.laser._MOVER_WATCH`. **Mandatory.** These three
   are deliberately module-level ("the night is one night"), and without the
   reset run 2 of a show is a different room from run 1 (measured:
   Overthinker's fan_wipe flyover launches on run 1 and is refused on run 2).
   `eval_show.reset_render_state()` is the same function.
3. `clock = eval_show._SongClock(t0=500000.0)` — an injected clock whose
   `perf_counter()` / `time()` / `monotonic()` return SONG time. Everything
   downstream reads it.
4. `d = show.director.Director(shared)`; `d.set_night_arc(0.5)`;
   `d.arm_lasers(True)`.
5. `d.attach_songlock(_Lock(t0, show.key, show.song))` — a PERFECT lock
   carrying the show's **content key**, which is what puts the timecode layer
   into `REFINING`. `LOCKED_HARD` is then reached the only way it can be: the
   anchor tracker confirming the show's own anchors against the cached
   analyzer's published FFT bands. **Nothing forces the state.**
6. `d.attach_timecode([show])`.
7. `dm = dmx.show.DMXShow(shared, director=d)` — the real one, with the real
   `_resolve_cue`, the real mover programs, the real laser cues, the real
   busk overlay, real `finalize()` and real `blit()`.
8. `wire = eval_show.WireLog(dm.heads, dm.lasers, hz=DMX_FPS, label=...)`.

**The clocks.** One injected master at `MASTER_HZ = 200.0` (the LCM), so the
Director's 100 Hz and the DMX thread's 40 Hz keep their real 2.5 : 1
relationship on every run instead of beating differently each time:

```
base    = 1/200 s
d_every = round((1/cfg.DIRECTOR_FPS) / base) = 2     -> d._tick(state, now, ddt)
m_every = round((1/cfg.DMX_FPS)      / base) = 5     -> dm._frame(state, frame, now)
```

`cfg.DIRECTOR_FPS = 100`, `cfg.DMX_FPS = 40`.

**Returns.** `(WireLog, info)` where `info` =
`{"tc_states": [(song_t, state), ...], "tc_final": str, "dmx_faults": int,
"packets": int, "dispatched": int, "dur_s": float}`.
`tc_final` must be `"LOCKED_HARD"` or nothing below it means anything.

**Cost, measured on this machine:** 60 s of song renders in **2.6 s wall**
(~23x realtime), 2400 wire frames. A 4.5-minute show is ~12 s. That is the
app's PLAY-button precompute budget — render once on demand, cache by the
show file's hash, then scrub the array.

**Determinism is load-bearing.** Two renders of one show are byte-identical
(`wire.wire_sha()`), and the app should assert that before trusting a preview
diff.

`render()` also takes `drop_cue=<i>` (leave-one-out: drop exactly one
authored cue and change nothing else) and `timecode=False` (the generative
room, no show attached — the byte-identity control).

### 4.3 What a rendered frame contains

**`eval_show.WireLog`** — one row per DMX frame, straight off the universe
buffers *after* `blit()`, which is the last thing before the socket:

| array | shape | dtype | what |
|---|---|---|---|
| `wire.t` | `(n,)` | f64 | song seconds |
| `wire.las` | `(n, n_lasers, 16)` | u8 | **both units' 16 bytes** — index with the `LX_*` constants |
| `wire.mdim` | `(n, n_heads)` | u8 | per-head dimmer byte |
| `wire.mstrobe` | `(n, n_heads)` | u8 | per-head strobe byte |
| `wire.mpan` / `wire.mtilt` | `(n, n_heads)` | u16 | RAW 16-bit units (mid heads are `byte << 8`); `wire.head_mid[j]` says which |
| `wire.flags` | `(n,)` | u8 | bit0 `laser_armed`, bit1 `blackout` |
| `wire.gain_ceiling` / `gain_triangle` | `(n,)` | f32 | `master x dim_<surface>`, zeroed on blackout — the scalar `WLEDController.set_output_gain` multiplies every pixel by. **This is what L12 is written against** |
| `wire.master` `dim_lasers` `dim_movers` `dim_ceiling` `dim_triangle` `drop_bar` `drop_env` | `(n,)` | f32 | published frame fields |
| `wire.cue` `mover_render` `mover_program` `led` `look` `palette` `moment` `pose` `phase` `arc` `drop_block` `ceremony` `gate_refused` `beat_count` `bar_count` | `(n,)` | i32 | interned name ids — resolve with `wire.names.names[int(v)]` |
| `wire.accents` | list | | `(surface, name, t0, dur_s, wire_t)` |
| `wire.dispatches` | list | | one row per authored cue dispatch: `(song_t, i, track, action, label, reasserted, ok, detail, t_s)` |
| `wire.laser_mirror` | list[bool] | | which column is the R unit |
| `wire.n` `wire.hz` `wire.dt` | | | |
| `wire.wire_sha()` / `wire.surface_sha()` | str / dict | | byte-identity handles (`lasers` / `movers` / `ceiling` / `triangle`) |

**`show.director.ShowFrame`** — the 100 Hz publication the surfaces render
from. The fields an authored show moves, and which the app's inspector should
show at the playhead:

* identity / clock: `timecode` (`""`/`REFINING`/`HARD`), `timecode_pos`,
  `song_pos_s` (LOCKED position in library seconds, `-1` before
  `LOCKED_HARD`), `song_id`, `song_title`, `beat_count`, `bar_count`,
  `next_beat_t`, `bpm`, `beat_phase`.
* authority: `authority` (`""`/`shared`/`exclusive`).
* the laser contract: `laser_schedule` (the `LaserSchedule` object),
  `laser_armed`, `laser_override`, `laser_cue`, `laser_gate_refused`
  (**a valid show renders 0**).
* the bed: `grand_master` (= operator master x `room_dim`), `dim_movers`,
  `dim_lasers`, `dim_ceiling`, `dim_triangle`, `blackout`.
* the scene: `look`, `palette`, `mover_program`, `mover_override`,
  `led_program`, `led_override`, `pose`, `busk_hold`, `strobe_rate`,
  `motion_scale`.
* accents: `accents` (per-surface lanes), `moment`, `moment_t0`,
  `moment_until`.
* generative state that must NOT move under `exclusive`: `drop_phase`,
  `drop_env`, `drop_arc`, `drop_block`, `drop_ceremony`, `drop_hit`,
  `bars_to_drop`.

### 4.4 Fidelity 3 — the surface-only rig

`eval_show.SurfaceRig(clock, wire=None)` renders the four consuming surfaces
off Director frames in the mandated order
(`reset_defaults -> set_gate -> render -> finalize -> blit`) **without** the
`DMXShow` thread, and calls `DMXShow._resolve_cue` unbound so it cannot drift
from the shipped policy. `rig.step(state, frame, now) -> dict` returns a
per-tick summary (`any_move`, `dim_rise`, `apron`, `gap_lit`, `mover_dim`,
`mover_strobe`, `laser_ch1`, `laser_rise`, `led_max`, `tri_max`, `mover`,
`cue`). It also instantiates the real `LedShow` and `TriangleRenderer`
against a `FakeWLED`, so the app can read `rig.led.wled.last` /
`rig.tri.wled.last` — the actual pixel buffers — for a ceiling/triangle
preview. Note it patches `effects.led_show.time` and `effects.triangle.time`
with the injected clock.

Use it when the app wants ceiling and triangle pixels; use §4.2 when it wants
the wire.

### 4.5 The live-rig preview (no offline render at all)

`TimecodePlayer.preview(t, now, window_s=0.2)` dispatches the authored scene
at `t` on the REAL rig — every state cue up to there plus one-shots within
`cfg.TIMECODE_PREVIEW_TOL_S`. Exposed as
`POST /show/timecode/{song}/preview/{t}`. It does not move the player's own
cursor. This is the "point the app at the booth and audition bar 76" button.

### 4.6 The gate harnesses the app should link to, not reimplement

| harness | what it proves |
|---|---|
| `logs/gate/wire_harness/integration_probe.py` | the five contract assertions: every expanded laser event on the wire at `t_s - lead ±1 frame` **moving the byte its own dimension owns**; the bed; CH1 ≤ 10 Hz / ≤ 16 edges per second; 0 unrequested state changes; `dim_triangle` reaching the triangle gain |
| `logs/gate/wire_harness/wire_gate.py` | the full RL-BRIEF §5 wire gate per show + the NAME-NULL dead-event counterfactual + determinism + an AUTO control render. Emits `logs/gate/wire_metrics.json` and `wire_summary.txt` |
| `eval_show.wire_metrics(log, grid=…, sections=…, events=…, window=None)` | every §5 row computable from a `WireLog`, scoped by default to the `LOCKED_HARD` span (unscoped numbers are an upper bound on the show, not the show's own number) |
| `wire_drive.dead_event_probe(show, cached, base_wire, cues)` | the counterfactual: replace one cue's moment NAME (instant, surfaces and duration pinned identical) and diff the wire over the gesture's own lifetime. Plain leave-one-out is the WRONG instrument here and the docstring says why |

**The app's own preview must never be the thing that certifies a show.** It
is a design aid; `wire_gate.py` + the real-server gate are the certificate.

---

## 5. AUDIO + ANALYSIS

### 5.1 `tools/transcribe_lanes.py` — the onset lanes

```
.venv\Scripts\python.exe tools\transcribe_lanes.py --song <key>
    [--no-demucs] [--no-madmom] [--no-write] [--no-click] [--force]
    [--workdir DIR] [--rise F] [--dump-bars ...]
```

**Writes:**

| output | what |
|---|---|
| `docs/shows/<song>_timeline.json["lanes"]` | additive, **NORMATIVE** |
| `docs/shows/<song>_lanes.md` | the human lane sheet: bar-by-bar 16-step strings, copy-pasteable straight into a `steps` field |
| `logs/gate/lanes_<tag>_click.wav` | the audition proof: the song at −12 dB + one click per onset per lane + a bar-line reference |
| `logs/gate/lanes_<tag>_metrics.json` | every number in the report |

**The four methods, and the publication rule.** M1 = band-limited superflux
on the RAW MIX (this file's own detector, no separation, no third party);
M2 = the same detector on the htdemucs stem; M3 = madmom
`CNNOnsetProcessor` on the same stem, in the `.venv-mm` sidecar; M4 = madmom
on the mix, **referee only, never a lane vote**. M1 and M3 share no code and
no pre-processing. An onset publishes only when **≥ 2 of {M1,M2,M3}** agree
inside `AGREE_TOL_S` = 40 ms: 3/3 = `high`, 2/3 = `med`. A single-method peak
is published only in DEGRADED mode (fewer than three methods available) at
`SOLO_Z` = 6.0 and flagged `low`.

Detector constants: `SR` 44100, `HOP` 128 (2.90 ms, `FPS` 344.53),
`N_FFTS` (1024 for mid/high bands, 2048 for low), `RISE_FRAC` 0.60
(calibrated against five verified instants), `OFFGRID_MS` 25.0.

**Per-song configuration is a hardcoded `SONGS` dict** with six keys today:
`overthinker` `angst` `cts` `popoff` `postman` `bunker`. Each entry carries
`tag` `wav` `timeline` `sheet` `steps_per_bar` `sections` `impacts` `pickups`
`silences` `quiet_windows` `pulse_trains` `dominance_relax`
`required_lane_windows` `required_lane_windows_any` `max_pair` `acappella`
`speech_landmarks` `drop_sections` `annex_notes`.
**This is the app's sharpest integration edge:** a new song cannot be
transcribed without a `SONGS` entry, and `--song` is a `choices=` argument.
Two acceptable resolutions, pick one and write it down:
(a) the app generates the `SONGS` entry as a code patch and the human
reviews it; (b) `transcribe_lanes.py` grows a `--config <json>` entry point
in a separate change. **Do not fork the detector.**

### 5.2 The `<song>_timeline.json` annex — the normative source of every time

Top-level keys, with the shape the app must be able to create and edit:

| key | shape | who reads it |
|---|---|---|
| `song`, `source_file`, `duration_s` | str/str/float | the loader's annex matcher (`_find_timeline` / `_load_lanes` match on `song` or the `source_file` stem) |
| `analysis` | `{analysed_at, audio, methods[], *_caveat}` | humans |
| `bpm` | `{value, constant, downbeat0_s, beat_period_s, bar_s, step16_s, fitted_bpm, uncertainty_bpm, downbeat0_uncertainty_ms, beats_per_bar, meter, phrase_bars, phrase_s, grid_confidence, grid_evidence[]}` | **`_cross_check_timeline`** compares `value` (±0.05), `downbeat0_s` (±0.010) and `beats_per_bar` against the show header |
| `sections` | `[{name, t0, t1, bars, bar_first, rms, low_dB, air_dB, centroid_hz, note}]` | the app's section proposals; the show header's `sections[]` is authored FROM these |
| `landmarks` | `[{t, beat, bar, step16, name, kind, confidence, precision_ms, grid_offset_ms, evidence[]}]` | **every off-grid cue must trace to one within ±250 ms** or `validate` warns |
| `fingerprint_landmarks` | `[{t, note}]` | **every `hard_lock.anchors[].t` must be within ±50 ms of one** or `validate` warns. The `note` is the evidence paragraph |
| `sub_events` | `[{t, bar, step, res_ms, void_s, floor_dB, peak_dB}]` | sub-bass events |
| `web_cross_check` | list | the published-duration / BPM audit |
| `lanes` | see below | **`_load_lanes()` reads exactly the six keys in `cfg.TIMECODE_LANES`** |

**`lanes`** (`schema`, `generated`, `tool`, `normative`, `grid`, `methods`,
plus):

| lane | shape | note |
|---|---|---|
| `kick` `snare` `wub` `vocal` `lead` | `[t, t, ...]` raw seconds | `kick`/`snare` are **band roles** (30–110 Hz transient; 180–450 Hz + 2–8 kHz crack), not a drum taxonomy — a layered kick+clap is in both |
| `wub_lfo` | `[{t0, t1, rate, onsets, rel, margin, confidence, bars}]` | `rate` is `"1/4"`, `"1/8"`, `"1/16T"`… — `size_follow` reads these |
| `detail.<lane>` | `{t[], step[], res_ms[], agree[], sub[], sub_res_ms[], conf[], methods[], z[], db[], step_db[], step2_db[], relaxed[], lvl[], offgrid[], off16[]}` | **column-oriented.** `lvl` is the onset's measured loudness inside the lane — this is the multicoloured-waveform data. `off16 == 1` means > 25 ms off the 1/16 step, so the cue needs `at.t_s` |
| `steps.<lane>` | `[16-char string per bar]` | `.` rest, `x` hit, `1`–`9` scaled by `lvl`, `+` two onsets in one slot |
| `confidence.<lane>` | `{high, med, low, mean_agree, agree3_pct, offgrid, off16, subdivisions{1/16,1/12,1/24,1/32,off}, median_abs_sub_res_ms, median_abs_res_ms, median_spread_ms, rejected}` | the app's per-lane quality badge |
| `coverage` | `[{section, t0, t1, bars, beats, lanes{...}, onsets_total, onsets_per_bar, beats_touched_pct, madmom_mix_onsets}]` | **feeds L4 planning directly** |
| `landmark_checks` | `[{check, pass, detail}]` | PASS/FAIL against the annex; **the annex always wins** |
| `gates` | thresholds and level gates per lane | reproducibility |
| `density_for_L4`, `groove_map_drops`, `notes` | | planning aids |

**How the app should create one.** Never re-estimate the grid: the annex's
`bpm` block is the authority and `transcribe_lanes.py` takes it verbatim. The
app's annex editor should:
1. propose `bpm.value` / `downbeat0_s` from at least **two independent
   methods** and record both in `grid_evidence` (comb sweep + autocorrelation
   + a long-baseline phase lock fitted separately in two distant drops is the
   pattern `docs/shows/inzo_overthinker_evidence.md` sets);
2. let the user place `sections` and `landmarks` on the waveform, each with a
   `precision_ms` and a `confidence` — **the tolerance is part of the datum**;
3. propose `fingerprint_landmarks` from spectral uniqueness and then *prove*
   each with `precompute`'s measured rival, dropping any above 0.84;
4. write `<song>_evidence.md` beside it — the batch songbrain artifact is
   UNTRUSTED and every override must be published in a table with a reason.

### 5.3 Stem separation

**htdemucs, in the MAIN `.venv`**, invoked in-process by
`transcribe_lanes.separate()`:

```python
from demucs.pretrained import get_model
from demucs.apply import apply_model
from demucs.separate import load_track
model = get_model("htdemucs").cpu().eval()
```

Four sources: `drums` `bass` `vocals` `other`, resampled to 44100 mono and
cached as `.npy` under `logs/cache/stems/<tag>/`. **~2–4 minutes of CPU per
song** (the code's own estimate; `logs/` is gitignored and the cache is
rebuildable by deleting it). `--no-demucs` degrades M2/M3 away and flags
every onset `low`.

**madmom lives in the `.venv-mm` sidecar** (`songbrain.paths.MADMOM_VENV` =
`.venv-mm`, `madmom_python()` = `.venv-mm\Scripts\python.exe`). It is driven
as a subprocess over temp WAVs and JSON job files, cached in the workdir,
because the sidecar is deliberately dependency-free. `CNNOnsetProcessor` at
100 fps with `OnsetPeakPickingProcessor(threshold=0.30, combine=0.03)`.
`scripts/setup_madmom_sidecar.py` builds it.

**Known separation failures the app must not paper over** (they are recorded
in each annex's `analysis.*_caveat`): htdemucs cannot separate INZO's dry
spoken-word intro (the MIX is used there), it routes riddim bass to the wrong
stem on some tracks, and its `bass` stem is empty inside some drops. The
lanes carry those caveats; show them.

### 5.4 The multicoloured (Serato-style) waveform

Everything needed is already in the annex — the app does not need to analyse
anything itself:

* per-lane onset times: `lanes.<lane>` (raw seconds, never snapped);
* per-onset **loudness** for the bar height: `lanes.detail.<lane>.lvl` and
  `.db` / `.step_db`;
* per-onset **confidence** for the opacity: `.conf` (0 high / 1 med / 2 low)
  and `.agree`;
* per-onset **off-grid flag** for the "this one needs `at.t_s`" marker:
  `.off16` and `.res_ms`;
* the four stems themselves, if a true stem waveform is wanted:
  `logs/cache/stems/<tag>/{drums,bass,vocals,other}.npy`, mono float32 at
  44.1 kHz — memmap them.

Suggested lane→colour mapping, matching the house palette:
`kick` amber `#ffb84d`, `snare` phosphor `#2dff7f`, `wub` red `#ff3344`,
`vocal` cyan `#5ce0ff`, `lead` bright `#b8ffd0`.

### 5.5 The fingerprint DB — a song not in `db.npz` can never arm

```
.venv\Scripts\python.exe -m songbrain.build_db --check   :: is every music/*.wav indexed?
.venv\Scripts\python.exe -m songbrain.build_db           :: incremental; --force rebuilds
```

`songbrain/db.npz` stores one row per indexed WAV: `files[]` beside
`song_keys[]` (a **content hash**, not a row number, so re-indexing never
moves a key). The live `song_id` IS that key.
`tc.resolve_song_keys(shows)` matches each show's `source_file` **basename**
(then its normalised stem) against `files[]` and fills `resolved_key`.

**If the WAV is not in the index:**
`resolved_key` is `""`, identity falls back to display-name matching,
`LOCKED_HARD` may be structurally unreachable, and **not one authored cue can
fire**. It is not "poorly recognised", it is absent — `rig_fix_report.md`
JOB 2 is the case study.

An **ambiguous** basename (two rows, two different keys) resolves to nothing
and logs a warning. A show whose authored `song_key` disagrees with the
indexed key logs a warning and the AUTHORED key wins.

Fingerprints only — the drops/sections analysis pipeline is not needed for a
timecoded show, because the engine builds its own `_SongModel` from the show
file. Adding one song is ~26k postings, ~1.7 s.

**The app must:**
1. run `--check` when a WAV is imported and offer to run `build_db`;
2. call `resolve_song_keys([show])` after every save and display the key +
   its source (`authored` / `db` / *unresolved*);
3. refuse to publish (rename out of `_`) a show with no content key.

### 5.6 The cached analyzer sweep

The offline preview (§4.2) replays the song through the REAL
`soundserver.AudioAnalyzer` once and caches every field the Director and the
surfaces read:

```
logs/eval_cache/gate_<normalised wav stem>.npz     (wire_drive.gate_cache_path)
```

`wire_drive.load_cached(show)` builds it on first use via
`eval_show.build_cache`. It requires the WAV to be at `cfg.SAMPLE_RATE`
(44100) or it raises. `eval_show.CachedAudio` exposes `fps`, `n`,
`duration_s`, `live_bpm`, `reactive_drops`, `bands` and
`state_at(song_t, t0_wall, prev_idx) -> (AudioState, idx)` — edge flags are
OR-ed over every analyzer frame since the previous call, because a 100 Hz
consumer of an 86 Hz producer must not drop a one-frame flag.

---

## 6. SAFETY THE APP MUST NOT BYPASS

Every rule below is enforced somewhere in the engine already — most of them
twice, at the setter and again at `blit()`, so a raw byte poke cannot escape.
The app's obligation is **not** to enforce them (the engine does that); it is
to make an authoring choice that would trip one **impossible to express, or
visibly wrong at edit time, instead of a red row after validate.**

### 6.1 The Y band — the audience-safety floor

```
cfg.LASER_Y_MIN = 8        # CH14 floor: 0 = down. bench 15 -> user 10 -> user 8
cfg.LASER_Y_MAX = 32
cfg.LASER_Y_INVERT = False # bench-measured 2026-08-21: CH14 0 = down
```

Authorable `y` 0..1 maps onto **24 bytes of 128, all in the bottom quarter of
CH14**. `y = 0` is as low as the show may aim; `y = 1.0` is byte 32. Clamped
in the setter AND again at `blit()`, so an out-of-band `y` is **not a bigger
bounce — it is a flat spot at the rail.**

* **L18 error** — `every y excursion stays in the CH14 band` (values in 0..1)
  and `every y excursion moves CH14` (`>= 1` byte end to end).
* **L18 warn** — every step moves a byte (`steps - 1 <= amp_bytes`); steps
  `>= 1` DMX frame apart; sweep rate inside the measured ladder.

**Edit-time UI:** the y control must be a **24-step** control, not a
continuous slider. Show the CH14 byte beside it. When the user draws a bounce,
compute and display live:

```
amp_bytes = |y_statement - to| * 24
D_frames  = ((steps - 1) / steps) * beats * (60 / bpm) * 40
rate      = amp_bytes / D_frames        # must be 0.5 .. 2.0 bytes/frame
```

(`y_step_ladder` measured `[0.125 c, 0.25 c, 0.5 a, 1.0 s, 2.0 s]` — Y is
CHOPPY at the SLOW end and smooth at the fast end. That is the argument FOR
the bounce and AGAINST a slow y drift.)

**Y placement is a design rule, not just a safety one.** FLAT shapes
(`fanlike` / `line` / `dot`) reach the ceiling at the top of the band —
author them at **y 0.55–0.70**; reserve `y >= 0.85` for hero bars. TALL
shapes get *smaller* as they are lowered (§6.3) — keep tall statements at the
top of the band where their cap is largest, and write `y` explicitly on every
statement that switches to a tall pattern.

### 6.2 No audience scanning, structurally

* CH11 (x-flip) is pinned `[0, 0]` (`cfg.LASER_XFLIP_MIN/MAX`) — it is the
  channel that can aim output out of plane. **Not authorable at all.**
* CH4 `< 192` always — the animation clipart groups are contract-banned.
* CH6 `<= 1`, CH9 `== 0` — never written.
* Movers: `MH_TILT_MIN/MAX` 0.0/0.05 (inverted), `MH_PAN_MIN/MAX`
  0.525/0.785, `MH_APRON_DIM_MAX` 0.4, and `dmx.fixtures.tilt_band()` derives
  a forbidden "gap" band between the safe zones which the wire harness counts
  (`gap_lit` must be 0 on every song).

The app exposes none of these. If a design idea needs one, the answer is no.

### 6.3 The extent rule — the constraint the designer will hit most

The CH14 clamp holds the pattern's **centre**; a shape with vertical extent
reaches BELOW its centre. `extent_apply()` closes that gap in every setter and
again at `blit()`.

```
cfg.LASER_EXTENT_RULE     = [(0.15, 0.050), (0.65, 1.833), (1.01, 1.986)]
cfg.LASER_EXTENT_MIN_SIZE = 0.08     # never crushed below this: a zero-scan
                                     # dot concentrates power (the "hot beam")
```

Rows are `(dev_hi, half_span)` where `dev` is rotation deviation from
horizontal (0 = flat, 1 = vertical; **any continuous spin counts as dev 1.0**).
The engine caps CH8 so `y_norm - half_span(dev) * size_norm >= 0` every frame.

Four **extent classes** per select, in `dmx/laser_bench.json`:

| class | meaning | flat half-span at angle 0 | count |
|---|---|---|---|
| `fanlike` | a beam FAN — flat horizontal spread, no height of its own at angle 0 | 0.050 | 11 |
| `line` | one thin line or a single horizontal row | 0.050 | 11 |
| `dot` | separate points, no connecting lines | 0.050 | 1 |
| `tall` | a CLOSED or 2-D shape — circles, polygons, stars, frames, arches, crosses, stacked bars, dot fields. Hangs below its centre at **every** rotation including 0 | the **dev-1.0 row (1.986)** until a bench measures the shape's own `flat_half_span` | **62** |

`tall` is the SAFE default: guessing `fanlike` on a tall shape is the one
guess that puts light under the floor the user marked.

**The author's handle** is `dmx.laser.worst_dev_size_cap(y, dev)`:

```
worst_dev_size_cap(1.00, 1.0) = 0.502     worst_dev_size_cap(0.50, 1.0) = 0.251
worst_dev_size_cap(0.75, 1.0) = 0.376     worst_dev_size_cap(0.25, 1.0) = 0.125
```

Rules that fall out, all of which the app should enforce **in the size
control** rather than at validate:

1. Any rotated or spinning statement is authored for the **worst dev in the
   move**, or it visibly pumps as the cap moves under it (**L14 error**).
2. Until the ellipse's and star's flat half-spans are bench-measured, cap
   **every non-fan, non-line shape** at `worst_dev_size_cap(y, 1.0)` and put
   it at the top of the band. The cheap pattern: the white hit lands on the
   flat fan at 1.0 and the round shape blooms after it at the cap.
3. Chop only INSIDE one extent FAMILY (`laser_pattern_class`, which folds
   `tall` into `fanlike`). A cross-family chop snaps CH8 and CH14 in the same
   frame and must hide inside a `>= 1 beat` dark window (**L8 error**).

**Edit-time UI:** the size slider's maximum must move with `y`, `angle`,
`spin` and the selected shape's class. Dry-render the statement (§4.1) and
show `authored -> rendered` whenever they differ by more than 0.05 — that
number IS L14.

### 6.4 The chop floor — 150 ms

`chop_min_note` = `1/16` at `chop_note_bpm` = 90 -> 166.7 ms, rounded DOWN to
whole DMX frames = **150 ms = 6 frames**. It is an ABSOLUTE time, not a 16th
of the loaded song's tempo (at 150 BPM a 16th is 100 ms, under the floor).

Every CH4/CH5 **instant** on one unit — a chop's start, a chop's return, and
a statement whose pattern differs from the one in force — must be at least
that far from the next. Coincident instants (within 1.5 ms) are one switch.
**L13 error.** The gate floor for CH1 is `gate_min_frames = 3` (75 ms).

**Edit-time UI:** a pattern-lane step editor must refuse to place two shape
instants closer than 150 ms on one unit, and must show the *return* as an
instant too. When a 16th does not fit, the shipped builders fall back to an
aperture stab / gate chop / x punch — offer those as the substitution.

### 6.5 The edge-rate ceiling

* `cfg.LASER_STROBE_MAX_HZ` = **8.0** — the configured burst cap (**L13
  error**).
* `cfg.LASER_EDGE_MAX_HZ` = **10.0** — the hard-coded house rule; the fixture
  clamps at it on every path.
* `cfg.TIMECODE_CH1_EDGES_PER_S` = **16** — the wire row: CH1 edges in any
  sliding 1 s window.
* `cfg.LASER_GATE_PULSE_MIN_MS` 50 / `MAX_MS` 500.
* `cfg.TIMECODE_GATE_BURSTS_PER_BAR` = 2, `cfg.TIMECODE_GATE_BURST_MAX_S` = 0.5.
* At a 3-beat bar, gate instants closer than 1.5 sixteenths are refused
  outright (a 16th gate at 150 BPM is a 10 Hz gate).
* `cfg.LED_STROBE_MAX_HZ` = 10.0 for the ceiling.

**The strobe budget** (`strobe_budget_s`, default 12.0, max 45.0) is priced
by L13 as `sum(laser gate dur_s) + strobe-class room.hold seconds`
(`led_strobe` weighted `cfg.LED_STROBE_WEIGHT` = 0.5). This is the SAME
number `Director._tc_strobe_meter` bills at runtime, so a refused grant —
which degrades to a size stab and increments `frame.laser_gate_refused` — is
exactly a show that is over this line. **A valid show renders 0 refusals.**

**Edit-time UI:** a running budget meter. Every gate step and every
strobe-class `room.hold` debits it live.

### 6.6 The bed caps

`bed.level` (default 0.25) is a **hard ceiling** on movers, ceiling and
triangle under regime A. `cfg.TIMECODE_BED_EPS` = 0.005 slack.

* **L12 error** — no `dim` event on those three surfaces above the level.
  Regime B exempts a non-mover cue explicitly tagged `regime: "B"`. **Movers
  have no exemption, ever.**
* **L12 error** — under `exclusive`, all three surfaces must carry an
  authored `dim` (an unauthored surface runs at whatever the last show left,
  which is 1.0).
* **The ONE exemption**: a strobe-class accent on ceiling or triangle
  (`cfg.TIMECODE_STROBE_CLASS`, 8 names) lifts that surface for exactly the
  accent's own duration, capped at `cfg.TIMECODE_STROBE_EXEMPT_MAX_S` = 0.60 s.
  You do **not** author a dim excursion for it — name one surface in
  `accent.hit.surfaces` and the engine does the lift.
* **L17 warn** — movers inside every drop must be `0.0` or `<= 0.05`
  (a silhouette). Recorded per drop as OFF / silhouette / bed.
* Wire row: mover dimmer byte `<= 64` on every frame (0.25 x 255 = 63.75).

### 6.7 The bed `dim` step is a LEVEL, not an excursion

`Director._tc_step` lands a `dim` lane step as `set_dim(surface, value)` and
the surface **HOLDS** that value until the next step or `dim` cue. The lane's
`base` is never re-applied on its own and `dur_ms` is not a return.

So `"..6.......x....."` parks the movers at 0.18 / 0.25 for the rest of the
bar, and a ceiling "hit" of `0.25` on a surface already resting at 0.25 moves
nothing (the critic's "49 of 57 ceiling steps are no-ops").

**Write every hit or dip as the PAIR `x_`** — the excursion and its forced
return to `base` (`-` sustains, `_` returns) — and rest the surface where you
want it with a `dim` cue.
**Edit-time UI:** a bed lane editor must draw the level as a *step function
that holds*, never as a series of impulses, and should refuse to place a hit
without a return.

### 6.8 The bench-verified gate

An unverified byte is a **validator ERROR** (L11 `bench-verified bytes only`),
because a note-resolution show authored against a guessed CH5 select is wrong
on every one of thousands of cues.

* Precedence, lowest to highest: `dmx/laser_bench.json` ->
  `config.LASER_PATTERN_TAGS` -> `config.LASER_BENCH_VERIFIED`.
* Unlocking is a **DATA edit**, never a code change. The two wizards
  (`laser_bench_wizard.py`, `laser_recal_wizard.py`) are how the user
  produces it; step 15 of the bench wizard backs up `config.py` +
  `laser_bench.json`, shows a unified diff and writes by AST value-only
  replacement.
* `allow_unverified: true` overrides the row — **an ERROR on a gate run.**
  The app must not offer it.

**Edit-time UI:** grey out `write_on` and the whole `draw` dimension, and the
five unverified colours. Re-read the table on every app start (and offer a
"reload bench table" action) so the morning after a bench session the new
shapes are simply there.

### 6.9 The rest of the "surface it at edit time" list

| rule | where it bites | what the UI should do |
|---|---|---|
| CH1 is BINARY (0 / 235) | L3: any `lasers.dim` below 1.0 | there is no laser dimmer. Do not draw one. Darkness is a `gate` event or `lit: false` |
| `spin` owns CH10 | after any statement sets `spin.v > 0`, an `angle` event has no byte to move | show `angle` as disabled while a spin is in force; the validator's dry-render dedupes and will not always catch it |
| a chop on a beam that is already out | L11 warn (`gate` is exempt from the overlap law) | draw authored darkness (`lit: 0`, `solo`, `room.hold blackout`) as a band on the laser lane and refuse to drop a gate step inside it |
| the canon boundary | L11 warn: an R-addressed excursion in the last `canon_offset` of a canon window is stepped over | draw the canon window with its trailing dead zone shaded |
| the per-unit x/angle trap | a **load error** under any symmetry but `unison` | only offer per-unit x/angle when `symmetry == "unison"`; offer `split` instead |
| the 75 ms schedule lead | `cfg.LASER_SCHEDULE_LEAD_S` — the wire moves 75 ms BEFORE the authored instant so the photons land on it | **never compensate for it in the file.** Show it in a "wire time" ruler if at all |
| a void before every impact | L8 error: 1/8 to 2 beats of darkness ENDING on the impact | when the user places a `white_hit` / `cross` / `rehit`, offer to author the void with it |
| build the scene behind the void | a CH4/CH5 change needs a `>= 1 beat` dark window | author the drop's `lasers.state` a 16th BEFORE the impact, inside the void |
| `precompute` staleness | the show never reaches `LOCKED_HARD` and **nothing fires** | a persistent "anchors stale" badge; run it on save |
| L5 vs L7b | on ~18.6 onsets/bar music they are arithmetically unsatisfiable together | author for L5 (answering the music is the point) and expect the L7b row to fail on that song. Say so in the UI rather than letting a designer chase it |

### 6.10 What "done" looks like

The bar all six shipped shows clear (`AUTHORING.md §10`):

```
laws:  READY - 0 failed, 1 warned   (the warn is L11 no-op restatements)
       builder re-run byte-identical; expand byte-identical
wire:  0 DMX faults, 0 dead events, two renders IDENTICAL
       0 gate_refused / 0 edge_refused / 0 unverified_refused / 0 travel_clamped
       CH14 inside 8-32 on every lit frame, 0 below the floor
       CH1 in {0, 235} - CH16 = 0 - every lit (CH4, CH5) pair bench-verified
       mover dimmer byte max 25 outside the drops, <= 10 inside them
       ceiling above the bed only in strobe-class windows; triangle 0.25 flat
       CONTRAST >= 2.5x
real:  exclusive, lock_state HARD, 0 gate refusals, 0 unrequested state changes
```

Reference numbers, gate 9, for calibrating what a finished show weighs:

| show | BPM | metre | source cues | expanded events | laser events | law rows |
|---|---|---|---|---|---|---|
| INZO – Overthinker | 90.00 | 4/4 | 725 | 1386 | 759 | 60, READY |
| INZO – Angst | 150.01 | 3/4 | 771 | 1760 | 1292 | 60, READY |
| GRiZ x Levity – Pop Off | 142.00 | 4/4 | 1105 | 2141 | 1644 | 59, READY |
| Crankdat & NGHTMRE – TYPE SH*T | 87.50 | 4/4 | 549 | 1116 | 740 | 59, READY |
| Excision, Subtronics – Bunker Buster VIP | 145.00 | 4/4 | 980 | 1969 | 1120 | 59, READY |
| Levity – Postman | 145.00 | 4/4 | 910 | 1672 | 1130 | 59, READY |

**`_integration_probe.timecode.json` is NOT that bar** — it is a 16-bar
Overthinker excerpt frozen before L17/L18 and reads NOT READY (3 failed,
6 warned) on today's tree. It is a wire-mesh fixture for
`integration_probe.py`, not a worked example. Use
`docs/shows/inzo_overthinker.timecode.json` as the reference show and
`docs/shows/_build_inzo_overthinker.py` as the reference builder.

---

## 7. OPEN EDGES THE BUILDERS WILL HIT

Named here so nobody discovers them at 2 a.m.:

1. **`load_show` takes a path, not a dict.** Live validation must round-trip
   through a temp file. If a builder wants an in-memory entry point, add
   `load_obj(raw, path)` in `show/timecode.py` in its own change with its own
   tests — do not fork the parser.
2. **`cfg.TIMECODE_EXPAND_WRITE` is true by default**, so every `load_show`
   rewrites `<song>.timecode.expanded.json`. Turn it off for the inner loop.
3. **`transcribe_lanes.py` is per-song hardcoded** (`SONGS`, `--song
   choices=`). §5.1 names the two acceptable resolutions.
4. **`gesture_registry()` is cached per directory** (`_GESTURE_CACHE`). If
   the app edits `_gestures.json` it must clear that cache or restart.
5. **The gesture registry file WINS WHOLESALE** — it is not merged with
   `_DEFAULT_GESTURES`. Editing it can silently delete a macro.
6. **`known_names()` returns `{}` for any registry it cannot import.** Treat
   empty as "unknown", never as "none available".
7. **Unknown top-level show keys are silently ignored.** The app owns its own
   header spell-check.
8. **Six moment names render nothing anywhere** (`beam_whip` `triple_pop`
   `scissor_arm` `sheet_drop` `laser_dark` `pillars`) and only L11 catches
   the laser half. Do not offer them.
9. **`dmx.laser` keeps three module-level globals** (`DUTY`, `_FLY`,
   `_MOVER_WATCH`). Any process that renders twice must call
   `reset_room_state()` between renders or the second render is a different
   room.
10. **The strobe budget is priced but not yet fully wired to the room meter**
    (`AUTHORING.md §8 trap 10`, `logs/gate/engine_integration.json`). Author
    gates knowing a CH1 chop may degrade to a size stab until that closes.
