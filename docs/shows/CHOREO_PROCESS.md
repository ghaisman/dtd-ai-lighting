# CHOREO_PROCESS.md — how a timecoded show gets choreographed

**Audience:** the next agent handed a song and told "make a show like the
Overthinker one". **Status:** process note. It is not a contract — `TIMECODE.md`
is the contract, `docs/shows/AUTHORING.md` the mechanics, `docs/research/RL-BRIEF.md`
the law, `docs/research/RL-fixture-envelope.md` the hardware ground truth,
`docs/research/RL-lasershow.md` the craft, `docs/research/RL-diagnosis.md` the
post-mortem that caused all of it. This file is the ORDER those are used in, the
numbers the last run produced, and the traps that each cost a gate.

**The result to reproduce.** `docs/shows/inzo_overthinker.timecode.json` at
gate 7 (`logs/timecode_gate7.json`, commit `1307131`): 725 source cues → 1487
expanded events, 830 of them lasers; `laws` READY 0 failed / 1 warned; 576 of
622 kick+snare+wub onsets inside the drops answered within ±83 ms (93 %);
L15 escalation 117.5 → 151.0 → 177.5 → 214.0; wire 10484 frames, 0 DMX faults,
sha `8e39352d2306e8e9`, 0 dead events, 0 gate refusals, 0 unverified refusals,
0 travel clamps; on the REAL booted server LOCKED_HARD at 5.886 s, 1484 of 1501
cues fired, worst live cue error 28.6 ms (the final file's run `ot2`; `ot1`,
the v2.2r file as received, read 1485 / 1502 / 27.8), 0 unrequested state
changes under the lock, PANIC dark in 1 DMX frame.

**Gate 8 (`logs/timecode_gate8.json`) carried the same show through the user's
room note** (v2.3: the flat statements lowered to y 0.60–0.85 on the 8–32 band,
the same 10484-frame wire with only CH14 / CH8 moved, sha `e352d838ed23f8a6`)
and gated two more songs through this pipeline: **INZO - Angst v2.2.1**
(797 cues → 1905 events, 1395 lasers; 7244 frames after the 21.15 s lock, sha
`085f4dea83d94ba9`) and **GRiZ x Levity - Pop Off v1.1.2** (1255 cues → 2418
events, 1794 lasers; 7618 frames after the 5.675 s lock). Their per-show
numbers, the real-server runs and the open items are in that file and in
`docs/shows/SHOW_TEST_NOTES.md`. Gate 8's one blocker — Pop Off arming at
16.0 s through a microphone chain, after its own first slam — was closed by
v1.1.2's ROOM LADDER (five anchors added, `riser_start` retired as an anchor,
not one cue moved); §7's open-item table carries the measurement.

**Gate 9 (`logs/timecode_gate9.json`) carried the user's DYNAMIC-RANGE
direction (§2.1) through SIX shows** — the three above rechoreographed for
contrast, plus **Crankdat & NGHTMRE - TYPE SH\*T** (549 source cues, 87.5 BPM),
**Excision, Subtronics - Bunker Buster VIP** (980 cues, 145 BPM) and
**Levity - Postman** (910 cues, 145 BPM, from scratch). All six: `laws` READY
0 failed / 1 warned, builders byte-deterministic, the wire 0 faults / 0 dead
events / determinism identical, and every one clears the 2.5× contrast target
(5.73× / 8.53× / 4.38× / 4.96× / 5.92× / 8.70×). The GOBO open item below is
closed — four of the six now carry a non-open gobo on the silhouette drops.

**The thesis, in the user's words:** *"Every single beat, every note, every
moment should be choreographed and dynamic, like a professional laser show.
Especially the drop should be coordinated."* Everything below exists to make that
literal and to prove it with numbers instead of adjectives.

---

## 1. THE PIPELINE

Ten stages, each with a gate. Do not start the next until the previous one
answers. Commands are from the repo root with the project venv.

### 1.1 Fetch the audio, and VERIFY it is the right file

```
.venv\Scripts\python.exe fetch_songs.py songs.txt --check     :: resolve matches, no download
.venv\Scripts\python.exe fetch_songs.py songs.txt             :: spotDL -> music/*.wav
```

Then verify by hand, before anything else touches it: **the title and the
duration**. `docs/shows/inzo_overthinker_evidence.md` §5 is the template — the
file is 268.0 s and a published track length of 04:28 confirms the same master,
while three BPM aggregators quoting 128 BPM (from three different Spotify IDs)
are all wrong. A show authored against a different master is wrong on every cue
and the error is invisible until the room.

### 1.2 Ingest into the fingerprint DB — a song not in `db.npz` can never arm

```
.venv\Scripts\python.exe -m songbrain.build_db --check    :: "every music/*.wav is indexed"?
.venv\Scripts\python.exe -m songbrain.build_db            :: incremental: only new files
```

`build_db` is incremental (unchanged content hashes carry their postings over;
`--force` rebuilds everything). Songs are keyed by **content hash**, not row
number: `song_keys[sid]` is stable, `sid` is only this build's row. Adding Angst
moved Overthinker from row 133 to 134 and left its key `59a38abe993e55fa`
untouched — that renumbering is exactly what the content-hash design absorbs.

Not optional, not cosmetic. `logs/gate/rig_fix_report.md` JOB 2: Angst was
reported as "not recognised", and `--check` printed `1 music file(s) NOT in the
index (unidentifiable live): INZO - Angst.wav`. A song absent from the index is
not poorly recognised, it is **absent**; `show.timecode.resolve_song_keys` never
finds a content key for the show file's `source_file`, `LOCKED_HARD` is
structurally unreachable, and not one authored cue can fire. Fingerprints only —
the drops/sections analysis pipeline is NOT needed, the timecode engine builds
its own `_SongModel` from the show file (Angst: 26 272 postings, 1.7 s, no
356-song rebuild).

### 1.3 The verified timeline annex — `<song>_timeline.json` + `<song>_evidence.md`

The normative source of every time in the show file. Rules, from
`docs/shows/inzo_overthinker_evidence.md` (read it before writing your own):

* **Two or more independent methods per number.** The 90.000 BPM grid was fixed
  by a comb sweep (90.00 scores 2.473; 128.00 scores 0.424 — no support), by
  autocorrelation (bar lag 2.6674 s), and by a long-baseline phase lock fitted
  *separately* in drop 1 (70–112 s) and drop 2 (182–226 s), **112 s apart**:
  1.1 ms of slip ⇒ 90.000 ± 0.005 BPM, constant.
* **Web cross-check, and audio wins.** WhoSampled confirmed the Alan Watts
  sample; a published 04:28 confirmed the master; the 128 BPM claim was
  contradicted by the audio and rejected. **No source anywhere publishes drop
  timestamps** — every landmark is measured, never borrowed.
* **Every landmark carries a ± and a confidence.** `69.333 s (bar 26, ±8 ms,
  high)`, `202.728 s (bar 76, ±12 ms, high) — drags 64 ms late`. The tolerance
  is part of the datum.
* **The batch songbrain artifact is UNTRUSTED.** Consult it, then override it in
  writing with the reason. Overthinker's `songbrain.json` had the four drop
  *times* right within 10 ms and was wrong or silent on: `bpm.global` 89.1 (the
  median of a drifting grid), `bpm.variable: true` (tracker drift, not music),
  `grid_confidence 1.0` (its `fault_rate` compares each IBI to a *local* median,
  so slow drift is invisible — the documented blind spot), three segment labels
  (its "drop" starts 5.3 s early: at 64.01 s the drums stem is 3.26 dB against
  34.30 dB just after the slam), and the ENTIRE speech layer
  (`vocal_available: false` on a track built on a spoken monologue; 9 speech
  landmarks added, including the crux at 179.850–181.013). Publish the override
  table.
* **6+ fingerprint anchors, each with a discriminative rival.** Overthinker
  ships 12. Each is an instant whose spectral signature is unique in the track:
  `5.335` (+71.78 dB low-band step, the largest in the track by 50 dB),
  `181.170` (the 0.32 s hard lowpass gate), `202.728` (the dragged slam — its
  off-grid-ness is itself the disambiguator against the on-grid 90.668).
  Candidates are measured at precompute and dropped on a weak rival (48.0 and
  226.662 dropped at rival 0.989 / 0.973; 159.997 kept at 0.976 as a documented
  CONFIRM-ONLY anchor because it is the only verified instant in 140–170 s).
  Anchor deserts are a defect: the 118.4→181.2 and 202.7→250.0 gaps stalled
  mid-song locks for up to 110 s and were a gate blocker.
  An anchor on near-silence is unusable through a microphone and no feature can
  fix it — prefer the louder instant.
* `confirm_n` is a per-file decision with a stated cost. Overthinker's first
  three anchors sit at 5.3 / 69.3 / 118.4 s, so `confirm_n: 3` left 51 of 118
  cues (43 %, including both first-half drops) unreachable; it ships
  `confirm_n: 1`. Either lower it or author an early anchor PAIR a few seconds
  apart. `validate` prices this and warns above 10 % of the cue list.

### 1.4 Onset lanes — `tools/transcribe_lanes.py`

```
.venv\Scripts\python.exe tools\transcribe_lanes.py --song overthinker
```

Writes `docs/shows/<song>_timeline.json["lanes"]` (additive, NORMATIVE),
`docs/shows/<song>_lanes.md` (bar-by-bar 16-step strings, copy-pasteable into a
`steps` field), `logs/gate/lanes_<tag>_click.wav` (the audition proof: the song
at −12 dB + one click per onset per lane + a bar-line reference) and
`logs/gate/lanes_<tag>_metrics.json`.

* **Voting, because the user distrusts automated analysis.** M1 = band-limited
  superflux on the RAW MIX; M2 = the same detector on the demucs stem; M3 =
  madmom `CNNOnsetProcessor` on the stem (in the `.venv-mm` sidecar); M4 =
  madmom on the mix, **referee only, never a lane vote**. M1 and M3 share no
  code and no pre-processing. An onset publishes only when ≥ 2 of {M1,M2,M3}
  agree within 40 ms: 3/3 = `high`, 2/3 = `med`, a single very strong peak is
  published `low` so the choreographer can see which hits are one detector's word.
* Overthinker published kick 226 / snare 280 / wub 364 / vocal 327 / lead 375,
  mean agreement 2.42–2.75, median inter-method spread 2.9–10.4 ms.
* Every onset keeps its RAW time; the grid snap and the residual sit beside it,
  and > 25 ms is flagged — those hits are authored to `at.t_s` (L11), not to a
  step. Overthinker: 41 kick / 15 snare / 59 wub onsets are off EVERY authorable
  subdivision.
* **The grid comes verbatim from the annex and is never re-estimated here.**
* **Landmark cross-checks are PASS/FAIL and the annex always wins.** Overthinker
  10/10, Angst 24/24 (`logs/gate/lanes_angst_report.md`). A lane that disagrees
  with a verified landmark is wrong; never reconcile silently.
* `kick` / `snare` are **band roles** (30–110 Hz transient; 180–450 Hz + 2–8 kHz
  crack), not a drum-kit taxonomy — a layered kick+clap is in both. Also
  published: `wub`, `wub_lfo` rate segments, `vocal`, `lead`.
* **Listen to the click WAV.** It is the one stage where a human ear is the gate.

### 1.5 The builder — `docs/shows/_build_<song>.py`

The show is authored as **a Python builder that emits the JSON**, not as
hand-typed JSON: ~950 events is 7–9 k lines of JSON, unreviewable by eye and
unfixable in bulk when the bench corrects a byte or the transcription corrects a
lane. Read `docs/shows/_build_inzo_overthinker.py` (2095 lines at v2.3) as the reference;
its docstring is a changelog of every critic finding it answers.

**The JSON is the authority.** The engine reads
`docs/shows/<song>.timecode.json`. The builder must be deterministic — re-running
it produces a byte-identical file. The cue sheet has its own generator
(`docs/shows/_build_inzo_overthinker_sheet.py`).

A file whose name starts with `_` is **never armed**: `load_registry` skips
`docs/shows/_*.timecode.json`. Draft there, rename when ready.

Helpers worth copying verbatim:

| helper | what it buys |
|---|---|
| `on(lane, bar, slot)` | the transcribed onset nearest a grid slot — authors to the SOUND, not the grid |
| `PBASE` / `pchop` / `pclass` | tracks the pattern in force, so a chop always returns to the carrier and never crosses an extent class |
| `CHOP_MIN_S` / `pat_instants` | the bench's `chop_min_note` in whole DMX frames; a chop that cannot hold a 16th falls back to an aperture stab / gate chop / x punch |
| `cap_size` / `check_tall` | refuses any statement, stab, lane or chop over the round-shape cap (§4) |
| `emit_ride` | the tick generator: one laser event per transcribed onset cluster, with the deletion rule (per bar, never a loud note, never a hole) |
| `_scale_mover_dims` | ONE place scales every mover level, so the bed's dips keep their proportions when the bed level changes |

### 1.6 Expand → precompute → laws

```
.venv\Scripts\python.exe -m show.timecode expand     docs\shows\<song>.timecode.json
.venv\Scripts\python.exe -m show.timecode precompute docs\shows\<song>.timecode.json
.venv\Scripts\python.exe -m show.timecode laws       docs\shows\<song>.timecode.json
.venv\Scripts\python.exe -m show.timecode validate   docs\shows\<song>.timecode.json
.venv\Scripts\python.exe -m show.timecode cuesheet   docs\shows\<song>.timecode.json --write
```

* `expand` writes `<song>.timecode.expanded.json` — every pattern and gesture
  step with its instant, unit, dimension, value and source cue. **That file is
  what fires. Read it.**
* `precompute` measures the anchors off the WAV into `<song>.timecode.anchors.npz`.
  **Re-run after EVERY edit** — the sidecar is keyed on the file's own content,
  and a stale one means the show never reaches `LOCKED_HARD` and nothing fires
  at all. It also warns when an anchor's evidence peaks more than 40 ms off its
  authored instant; that anchor drags the position by that much on every play.
* `laws` prints **59-60 rows** (48 before the dynamic-range direction; L17 and
  L18 added 12 between them), PASS/FAIL **with the number that decided each**. Under
  `authority: "exclusive"` a failed row is an ERROR. **READY = 0 failed.**
* Rows carry a SCOPE: **list** (from the expansion), **render** (needs
  `dmx.laser`), **wire** (needs the full render — §1.7 / §6).

### 1.7 The wire harness

```
.venv\Scripts\python.exe logs\gate\wire_harness\wire_gate.py --show Overthinker --loo none
```

One full render through the real Director + the real `DMXShow` at 40 Hz with the
byte logger, every RL-BRIEF §5 row the wire can answer, a determinism check, and
(once) an AUTO control render with no show attached so the non-timecoded room
stays provably un-regressed. Emits `logs/gate/wire_metrics.json` and
`logs/gate/wire_summary.txt`. How to read it: §6.

### 1.8 THE ADVERSARIAL CRITIC — on the wire, not on the file

A separate agent, briefed to find what would still bore the user. It re-runs
`laws` and `wire_gate.py` on the current tree, dumps a second render to numpy,
and walks it **frame by frame** through every drop — both units' 16 bytes plus
master, ceiling/triangle gain, mover dimmer/pan/tilt. Checklist in §6; worked
examples in `logs/gate/critic_ot.md` and `logs/gate/critic_ot_v22.md`.

Both critics returned **NOT READY on a show whose law table said READY**. The
file passed and the wire did not. That is the entire reason this stage exists.

### 1.9 Revise

The author (or a reviser) answers the punch list item by item with **APPLIED /
DECLINED and a measurement after** — `logs/gate/revise_ot_v22_report.md` is the
format. Findings that belong to the engine or the harness are declined
explicitly and listed under "still owed", never worked around inside the show.
Ship the critic's measurements as a probe script
(`logs/gate/wire_harness/revise_ot_v22_probe.py`) so the next run re-measures
the same thing.

### 1.10 Gate on the REAL booted server, then hand it to the user

```
sh logs/gate/gate9_harness/run_real9.sh       :: drive9.py -> the real soundserver.py (six shows, clean audio)
sh logs/gate/gate9_harness/run_room9.sh       :: the three NEW shows through the room chain + one panic mid-drop
sh logs/gate/gate8_harness/run_suites8.sh     :: 13 suites + check_dashboard + laser_test bench + regress5 + auto identity
.venv\Scripts\python.exe logs\gate\gate8_harness\wire8.py --show <Name> --panic-at <s> --out logs\gate\gate8_harness\wire8_<tag>.json
```

(gate 7's `gate7_harness/run_real.sh` / `run_suites7.sh` / `wire7.py` are the
Overthinker-only originals; `drive9.py` is `drive8.py` re-homed, itself gate 6's `drive6.py` verbatim; `wire8.py` is `wire7.py` made per-show plus the
y-placement, drop-motion, tape-stop, 0.10-bed and keeper-on-the-wire rows.)

`drive7.py <tag> --wav <path> [--seconds 290] [--scenario ot|panic]
[--panic-at 190] [--resume-after 4]` boots the **real `soundserver.py`** as a
subprocess, feeds the WAV through the capture shim, and asserts **through the
REST API only**. Run at minimum: clean audio ×2, a degraded room chain
(`room_ot_full.wav` — Overthinker locked at 7.405 s, anchor score 0.774 there
against 0.995 clean), a panic mid-drop, and the other shipped show as a
regression. Write the verdict to `logs/timecode_gate<N>.json` with `ready`,
`blockers`, `user_decisions_verified`, the law table, the wire summary, safety,
regressions, `edits_made` and `open_items_not_blocking`.

Then write the user's test notes. `docs/shows/OVERTHINKER_TEST_NOTES.md` is the
template: what changed and why, a 10-minute test script (haze on, close QLC+ and
anything else sending Art-Net, what the chip should say and when), a table of
what to watch at each big moment, what is still locked, and the calibration
follow-ups.

---

## 2. THE CRAFT LAWS (L1–L16)

Normative text: `docs/research/RL-BRIEF.md` §1 and §5, `TIMECODE.md` §5,
`docs/shows/AUTHORING.md` §6. Thresholds below are the ones the validator uses at
90 BPM 4/4 (the 3/4 @150 numbers are in RL-BRIEF's tables). **Every one of these
exists because a measurement in `RL-diagnosis.md` or a gate critic found the
failure it now makes impossible.**

| law | threshold the gate uses | why it exists — the failure it caught |
|---|---|---|
| **L1** authority | `authority: "exclusive"`; 0 unrequested published state changes from `LOCKED_HARD` to show end; no `ceremony.drop`; the only legal `lasers.cue` values are `off` and `authored` | The generative layer fought the show: the hero scheduler dimmed the room to 40 % four times inside Angst's main drop (9.4 s of its loudest 35 s); three ring rotations changed laser/movers/LEDs on clocks nobody authored; the peak laser ring is 107 s at 90 BPM, longer than any drop, so both halves of each Overthinker drop pair wore the same statement |
| **L2** laser-primary | lasers ≥ 60 % of events in every build/drop section (target 70 %) | "Use the lasers better." The bed must never carry geometry or a lane the lasers play in the same bar |
| **L3** the pin is a gate | no `lasers.dim` < 1.0 anywhere; `arm on` + `dim 1.0` authored at bar 0 | CH1 is BINARY (0/235) and `dim_lasers` is a 0.05 threshold: 0.5 and 1.0 are byte-identical. v1 authored 11 `lasers.dim` moves; the 69.335 "dim 1.0" made a pinned line brighter and nothing else |
| **L4** density | drop body 6–12 laser ev/bar, ≥ 8 all-surface, ≥ 90 % of beats touched; **impact bar ≥ 10 laser and ≥ 16 all-surface on ≥ 4 surfaces**; per-section FLOOR/CAP table for intro→outro | v1 authored **0.2 events per beat inside the drops** — 8 instants for 32 beats, 128 sixteenths and ~70 onsets, of which 6 rendered; the slam bar had 2 events. Density above the CAP reads as shimmer, so the cap is a failure too |
| **L5** hierarchy | one transcribed lane per laser dimension per section; **≥ 90 % of kick+snare+wub onsets inside drops answered within ±1/32 (±83 ms @90)**; no two excursions live on one dimension | "Every single beat, every note." v1 touched 25 % of drop beats. Hats get silence — a 1-frame tick is below the 50 ms floor |
| **L6** three rates | statement hold ≤ 8 bars in a drop / ≤ 16 elsewhere; ≥ 4 statement changes per drop; ≥ 3 gesture instants per 8-bar drop window | One laser statement held **88 s across two drops** (a horizontal line pinned at bar 10, released at bar 43 — nobody wrote the release); statement changes per drop = 0 |
| **L7a** slot spread | normalised sixteenth-slot entropy ≥ 0.75; no slot > 25 %; ≥ 8 distinct slots per 8-bar window | 21 of 26 Overthinker drop one-shots sat on four slots |
| **L7b** gap histogram | **per lane**: an onset-derived lane ≤ its own source lane's modal share + 10 % (never below 35 %) and ≥ min(4, source distinct gaps); every other lane merged ≤ 35 % modal, ≥ 4 distinct values at 1/16 | Re-priced 2026-08-20: as a merged row it is arithmetically unsatisfiable with L5 on music at 18.6 onsets/bar. The minimum point cover of DROP 2's onsets is 74 points over 8 bars (9.11/bar) with gap histogram `{1:48, 2:15, 3:6, 4:3, 6:1}` — a **66 % modal gap** as a LOWER BOUND. Best periodic configuration inside the L4 cap: 92.6 % coverage at 74 % modal; best clearing 35 %: 67.8 % coverage, 22 points under L5. *A size lane may mirror the wub rhythm; what it may not be is more regular than the bass.* |
| **L7b2** lane echo | no two lanes answering DIFFERENT sources share ≥ 90 % of their instants (Jaccard) | The tell the merged row could never see, because it merged exactly the lanes that would show it |
| **L7c** repeat runs | ≤ 2 identical consecutive bar vectors; ≤ 2 identical gesture kinds on consecutive turnarounds; 0 shared bar-1 sequence hashes across drops | **Three of four v1 drops placed the same three gestures on the same three sub-beats of the same three bars**, each with the same sentence in the WHY column |
| **L7d** odd cycle | ≥ 1 lane per drop on a cycle coprime with the bar (`cycle_beats: 3`, needs `repeat` > 1) | So the composite repeats only every 12 beats instead of every bar |
| **L8** space is a note | laser-dark ≤ 15 % of a drop; ≥ 1 rest of ≥ 1/8 per 2 bars; **a void of 1/8–2 beats ENDING on every impact**; every CROSS-class CH4/CH5 change hidden inside a ≥ 1 beat dark window (same-class changes are legal in the light since `pattern_chop` was bench-verified 2026-08-21) | The mid-scan CH4/CH5 switch was unmeasured, so shape changes had to hide. The void is what makes the slam read: "a 0.31 s hole in a dense field reads bigger than a hole in a sparse one" |
| **L9** two colours | white ≤ 4 frames; ≤ 2 distinct hues across both units at any instant | White is the brightest state the fixture has — it is an accent, not a colour |
| **L10** symmetry | 2–4 symmetry changes per drop | Symmetry is a statement variable, not per-beat wallpaper; `crossed` is reserved for impacts and hero bars |
| **L11** the dry render | every authored name moves ≥ 1 byte on a real `ZQ03251Laser` **against the statement in force at its own instant**; every bench-unverified byte refused; every laser accent names a moment the laser layer actually consumes; + 3 warning rows (pure restatement, a chop lost inside authored darkness, an excursion stepped over at a canon boundary) | **15 of 18 authored laser gestures produced no light at all** — `beam_whip` ×4, `triple_pop`, `scissor_arm`, `sheet_drop`, `laser_dark` are names `dmx/laser.py` never reads. The v1 validator checked only that the name was in a dictionary |
| **L12** the bed | movers/ceiling/triangle never above `bed.level`; all three carry an authored dim; mover dimmer byte ≤ 64 (the validator's 0.25 row; since `fafa50b` the movers ride a 0.10 bed, so the gate measures byte ≤ 26. At gate 8 that read 25 on every DROP frame of all three shows; under the dynamic-range direction the drops are OFF or a silhouette instead, so at gate 9 the 25 is the OUTSIDE-drop bed and every drop BODY of all six shows reads **0 or ≤ 10** — see L17) | The user's decision, and a wash brighter than the beams erases them. Bed hue = laser hue ± 30° (analogous, darker) — never the same hue, never the complement at equal saturation |
| **L13** timing floors | ≥ 2 frames / 50 ms (bench-measured gate floor: 3 frames / 75 ms); ≤ 2 gate bursts per bar, ≤ 0.5 s each; ≤ 8 Hz (10 Hz house ceiling); authored gate seconds ≤ `strobe_budget_s`, **the same number the room's meter bills**; **no two CH4/CH5 pattern instants on one unit closer than the bench's `chop_min_note`** — 1/16 @90 = 166.7 ms rounded DOWN to whole DMX frames = **150 ms = 6 frames**; a chop's start, its return, and a statement's pattern change each count; coincident instants are one switch | Art-Net is unacknowledged UDP: a 1-frame event is 50 % jitter and one lost packet erases it. The chop row is gate 7's: v2.2r as received had 125 ms polygon snaps, chops shortened to 78–113 ms, chops 6 ms apart, and a shortest wire hold of ONE frame — the tear the bench session was about |
| **L14** extent | `|authored − rendered|` size ≤ 0.05 after `_apply_extent` — a silent cap is an AUTHORING error | v2.1 shipped 8 states the fixture quietly shrank (0.55→0.36, 0.56→0.32, 0.66→0.29). The fan the author drew was not the fan the room got |
| **L15** escalation | `S(r+1) ≥ 1.15·S(r)` where `S = 1.0·bar-1 laser events + 2.0·distinct primitives + 1.0·peak ev/bar + 3.0·reserved words + 0.5·colour events`; bar-1 count strictly increasing; distinct primitives strictly increasing; bar-1 hashes distinct | "Escalation by *subtraction* made the first drop of each song a non-event." Every drop gets the full rig; later drops add **vocabulary** |
| **L16** from scratch | 0 registry cue names; `lasers.cue` ∈ {off, authored}; 0 `ceremony.drop`; the song's keeper instants present within ±10 ms | "Instead of reusing effects from the show, come up with the choreography from scratch." The keepers are the moments the diagnosis judged worth keeping verbatim (§3) |

### 2.1 DYNAMIC RANGE — the contrast law (user, 2026-08-22)

> "For drops or laser dominated scenes, the movers need to be less distracting
> or even off fully... A mix of fully off and ~4 % silhouette maybe with
> gobos/prisms. **This also means that the lasers should be somewhat
> de-emphasized during other parts of the show. Think slower movement, calmer,
> gradients/tunnels/planes or off sometimes. Then the bright fans, beams, chops
> and scanning come during the drops.**"

Read it as a CONTRAST law, not a volume cut. **The drops are approved and keep
everything they have** — the drop template, the density, the chops, the
scanning, L4's 6–12 laser ev/bar. What was missing is the QUIET that makes them
land, and no law before L17 could see it: L4 floors and caps each section on its
own, so a show can clear every per-section band and still author a build as busy
as its drop. Overthinker's `build1` runs **13.0 laser ev/bar** against its own
drops' 10.5, and passed every row.

So the non-drop half of the show changes:

* **Cut the event rate.** ≤ 3 laser events per bar in grooves and in build
  BODIES, ≤ 1 in speech / ambient / intro / outro, ≤ 1.5 in a breakdown. The
  **last 2 bars of a build are exempt** — the approach still accelerates; it is
  the four bars before it that were shimmer.
* **One sustained statement, not a busy one.** Slow parameter movement (angle
  sweeps at the SLOW end of the measured smooth band, size breathing over bars
  rather than beats), gradients (`seg16` / `seg32` flows), planes and tunnels
  (`two_lines`, line pairs, concentric-reading shapes), long holds.
* **Real darkness.** A laser rest of 2+ bars is a legitimate section choice and
  "lasers off entirely" is licensed for whole passages — the Watts speech, a
  quiet breakdown, an intro pad. L8 caps darkness INSIDE a drop at 15 %; outside
  one there is no cap at all.
* **Movers in a drop are OFF or a silhouette** — `dim 0.0` through some impacts
  and rides, ~0.04 as a moving silhouette in others, with GOBO and/or PRISM on
  the silhouette passes where the fixture allows it (`dmx/fixtures.py`
  MovingHead: a mid head clamps gobo ≤ 127 and has an inverted prism band, and
  must never be commanded into a banned one). Choose per drop so consecutive
  drops differ, and record the choice per drop in the cue sheet. Outside the
  drops the bed stays at its authored `MOVER_BED` 0.10 with its rhythm chases.

**The number that decides it is the CONTRAST RATIO** — drop laser ev/bar ÷
non-drop laser ev/bar, printed by `laws` on every show with sections. A show
whose builds are nearly as busy as its drops has failed this direction even if
every other law passes. The gate errors below 1.5× and warns below the 2.5×
target.

**Where the three shipped shows stood the day the direction landed**
(`logs/gate/engine_dynrange_report.md` has the per-section table) — this is the
BEFORE, kept because it is what the rechoreography was measured against:

| show | drop ev/bar | non-drop ev/bar | contrast | non-drop lit | longest calm rest |
|---|---|---|---|---|---|
| Overthinker v2.3 | 10.53 | 3.61 | **2.92×** | 78.2 % | 5.01 bars (breakdown) |
| Angst v2.2.1 | 6.87 | 1.51 | **4.54×** | 65.8 % | 15.97 bars (act3) |
| Pop Off v1.1.2 | 10.53 | 5.22 | **2.02×** | 75.9 % | 4.00 bars (breakdown) |

**Where the six shows stand at gate 9** (`logs/timecode_gate9.json`; the law
table's own L17 rows, re-run on this tree). All six clear the 2.5× target on
the normative measure, and the three that were already shipped all improved:

| show | drop ev/bar | non-drop ev/bar | contrast | non-drop lit | longest calm rest |
|---|---|---|---|---|---|
| Overthinker | 10.50 | 1.83 | **5.73×** | 64.0 % | 5.01 bars (breakdown) |
| Angst | 6.92 | 0.81 | **8.53×** | 55.4 % | 15.97 bars (act3) |
| Pop Off | 10.56 | 2.41 | **4.38×** | 56.1 % | 5.00 bars (intro) |
| Type Shit | 10.67 | 2.15 | **4.96×** | 64.0 % | 2.50 bars (intro) |
| Bunker Buster VIP | 7.77 | 1.31 | **5.92×** | 77.4 % | 8.00 bars (intro) |
| Postman | 10.65 | 1.23 | **8.70×** | 72.0 % | 4.45 bars (intro) |

**Read the ev/bar rows and the WIRE rows as two different questions.** The table
above counts AUTHORED events, where RL-BRIEF §5.1 prices a sweep as ONE. That is
the normative definition and the one `laws` prints. The wire counts BYTE CHANGES,
and the calm vocabulary this direction asks for — a gradient, a plane breathed
over bars, an angle sweep at the slow end — is one authored event that moves a
byte every few frames for a whole section. So the same shows read LOWER on the
wire, and the gap between the two numbers is the direction working, not a
discrepancy:

| show | authored contrast | wire byte-change contrast | drop lit | non-drop lit | lit ratio |
|---|---|---|---|---|---|
| Overthinker | 5.73× | 3.63× | 93.2 % | 62.2 % | 1.50× |
| Angst | 8.53× | 1.87× | 89.8 % | 60.7 % | 1.48× |
| Pop Off | 4.38× | 2.42× | 94.8 % | 61.4 % | 1.54× |
| Type Shit | 4.96× | 1.85× | 90.3 % | 62.6 % | 1.44× |
| Bunker Buster VIP | 5.92× | 1.82× | 89.9 % | 80.4 % | 1.12× |
| Postman | 8.70× | 2.27× | 94.3 % | 78.0 % | 1.21× |

On the wire measure **five of six sit under 2.5×**, and the two shows whose
non-drop half is still the most LIT are Bunker Buster (80.4 %) and Postman
(78.0 %) — both flagged by L17's own rest row for calm sections of ≥ 4 bars that
carry no rest of a bar (7 sections and 2 sections respectively). Those two are
where the next darkness pass belongs; nothing there fails a law.


The **fan bounce** (`fan_bounce`, `fan_bounce_x4`) belongs to the loud half:
"bouncing fans up and down quickly for pulsations/beats for edm" is a DROP
primitive, because Y is smooth only at the fast end of its measured ladder. Its
grammar is in `AUTHORING.md` §5 and `logs/gate/engine_dynrange_report.md`.

---

Two definitions decide most of the numbers (RL-BRIEF §5.1): **a sweep counts as
ONE event** (pricing a wipe-through as eight events would blow the L4 cap and
flatten the gap histogram onto one value) and **a follow lane counts one event
per extremum**. Darkness is counted physically: a gate burst is 50 % duty so it
is dark for half its length, and one unit dark while the other plays is half the
room's darkness.

**The drop template** (RL-BRIEF §3, frame-by-frame at both tempos) is the
starting point, not a suggestion: approach by SUBTRACTION over bars −4…−1 → void
→ white hit 4 frames crossed at size 1.0 → colour snap at +100 ms → ticks on the
sound → un-cross on beat 2 → gate stab on the beat-3 snare → yflip/x cut on
beat 4 → black stab on the "and of 4" → carrier lands on bar 2. Then change
SOMETHING every 2 bars, the STATEMENT every 4–8, EVERYTHING (symmetry included)
every 16, and give every internal re-entry its own void + a **coloured** re-hit
at ≤ 0.7 (the second hit must not out-shout the first).

---

## 3. THE USER'S TASTE, AS EVIDENCE

### 3.1 What they rejected, verbatim

> "choreography for these shows is boring. Should be more dynamic and changing
> faster during high energy times. Drop is very underwhelming. Use the lasers
> better. Pin the laser brightness setting to 100 % so it can shine through the
> other lights. Dim movers, ceiling, and tri to 25 %. Instead of reusing effects
> from the show, come up with the choreography from scratch. Every single beat,
> every note, every moment should be choreographed and dynamic, like a
> professional laser show. Especially the drop should be coordinated."

The diagnosis measured each complaint (`RL-diagnosis.md`):

| complaint | the number under it |
|---|---|
| "boring" | 0.65 authored instants per bar song-wide; one mover gesture + one laser statement + one LED program held **18.7–25.6 s** inside each drop |
| "one thing pumping" | the only continuous variation in the ride was the wub follower (mover dim + laser size + ceiling together) — a follower cannot anticipate, cut or syncopate |
| "drop underwhelming" | the slam is a 0.5 s hit + a 2.1 s generic burst identical for all four slams, then nothing authored; **2 events in the slam bar**; +2.6 s the envelope is in tail, +2.8 s the room is in *afterglow* while the track is at full volume |
| "lasers under-used" | CH5 = 4 bytes of a 768-value space; 3 working laser instructions across four drops; **13 % of bars differ from the previous bar**; the most-shown laser image of a dubstep show was one horizontal ambient line, 37 % of the song |
| "static movers" | pose `focus` pinned 58.62 → 114.67 s: pan range 0, tilt range 0 on all 12 heads for 21 bars (found by the v2.0 critic, not by the laws) |
| "too bright a wash" | the wash competing with the beams; hence the hard bed, and later the mover bed at 0.10 |

### 3.2 What they praised — the v2.2r Overthinker

From `docs/shows/OVERTHINKER_TEST_NOTES.md` and the critic's own keep-list
(`critic_ot_v22.md` §5), the things that must survive any rewrite:

1. **Three laser layers.** STATEMENT (`lasers.state`, the persistent per-unit
   base), TICK (`lasers.pattern` / `lasers.step`, one event per transcribed
   note), GESTURE (`lasers.gesture`, one of the 16 macros).
2. **90 shape chops on the onsets.** Per-note CH4/CH5 switching, **100 % within
   25 ms of a transcribed kick/snare/wub onset (median 0 ms)**, inside one
   extent class, never the carrier in force, every hold ≥ 150 ms, modal gap
   share 24–32 %, 11–13 of 16 slots used.
3. **A distinct shape family per drop** — THE TEETH (saw wheel / spiky circle),
   THE ANGLES (x-cross / v-shape / square), STARS & BLADES (star / four-point
   star / propeller), THE CIRCLES (segmented / squiggly / dashed ellipse /
   flower). Pairwise overlap of the chop sets = `{fan, ellipse}` only. **The
   family CARRIES ≥ 2 bars of its drop** and the fan is the accent — the inverse
   was the critic's P1-2 ("in the room, three of four drops are the same fan pair
   with 150 ms flickers").
4. **Escalation by vocabulary**: bar-1 event counts 15/17/18/19, distinct
   primitives 24/35/41/43, wire byte-change counts in bar 1 48/54/57/68, four
   distinct bar-1 hashes.
5. **The crux and the keepers, verbatim** (L16): 179.850 (dims to 0.12/0.08/0
   for the last spoken line) → 181.013 (room black riding the 0.32 s lowpass
   gate) → 181.335 (DROP 2); the 202.501 pickup 16th + the **202.728 dragged
   slam authored to the sound, 65 ms behind its bar**; the 128.001 arrival after
   13.3 s of laser silence; the 227.950 fall with the music.
6. **Movers moving at a low bed**: pan/tilt bytes change in ≥ 96 % of the frames
   of every drop bar, never parked, under a dimmer byte max of 63 (the 0.25 bed
   the room test ran at; 25 at today's 0.10 bed — gate 8).

### 3.3 Standing decisions — treat as given unless the user says otherwise

| decision | how it is expressed |
|---|---|
| **Lasers at 100 %** | `lasers.arm on` + `lasers.dim 1.0` at bar 0, never lower (L3). Every darkness is a gate event or `lit: false` |
| **Movers at 0.10** | `MOVER_BED = 0.10` in the builder; every mover level is written against the original 0.25 and scaled at the one place a cue is emitted, so dips, ducks and swells keep their PROPORTIONS (0.25→0.06 becomes 0.10→0.024). The header's `bed.level` stays 0.25 — it is the L12 CEILING |
| **Ceiling + triangle 0.25, HARD** | regime A, a multiplicative ceiling. The slam renders at 25 % too: the lasers are the voice |
| **Strobe-class exempt** | only a ceiling/triangle event named in `config.TIMECODE_STROBE_CLASS` (`strobe_wall`, `white_pop`, `strobe`, `blinder`, `strobe_burst`, `led_strobe`, `white_hit`, `pre_hit_flash`) may exceed the bed, for ≤ `TIMECODE_STROBE_EXEMPT_MAX_S` = 0.60 s. **The movers have no exemption at all.** Overthinker: 4 exempt windows, 1.775 s total, 0 unexempt |
| **The blend** | the bed colour blends *with* the beams: bed hue = laser hue ± 30° (analogous, darker) — never the same hue (the beams vanish into it), never the complement at equal saturation. Carried per palette as `bed_hue_deg` in the show header (`watts` 225, `bloodmoon` 20, `venom` 160 …) |
| **Chop- and scan-heavy drops** | the drop's motion is X (wipes/stairs/punches at the measured travel cap), SIZE (the aperture pumps on every bass note), SHAPE (per-note chops), COLOUR, SYMMETRY and YFLIP — not Y, not rotation |
| **Lasers lower in the band** | the user lowered the CH14 floor twice on 2026-08-21 (15 → 10 → 8). The band is DATA; read it from config at authoring time (§4) |
| **Haze, not fog** | assumed present. "The geometry does not read without it" — step 1 of the test script. Without haze the bed level should drop further |

---

## 4. THE HARDWARE TRUTH (2× ZQ03251 clone)

Ground truth: `docs/research/RL-fixture-envelope.md`; the live table:
`dmx/laser_bench.json` + `config.LASER_PATTERN_TAGS` / `LASER_BENCH_VERIFIED`.
**Read the config, not this section, for the current numbers** — everything here
is data that a bench session can change.

### 4.1 CH1 is binary — there is no laser dimmer

`on()` writes **0 or 235** (`ON_VALUE`). No dimmer, no shutter, no intensity
band. Apparent brightness is authored with the only levers that exist: **white**
(the brightest state), **small size** (brighter per line), and **fixed colour
over segment banks**. "Pin at 100 %" therefore means the L3 pin, and every
laser darkness is a gate event.

### 4.2 The 16-channel map, in one screen

| CH | what | what the show may write |
|---|---|---|
| 1 | main switch | `0` or `235` only, through `strobe()` / `gate_pulse()`; ≤ 8 Hz config cap under a hard-coded 10 Hz house rule; rate-limited again at `blit()` |
| 2 | colour | fixed white/red/blue/pink/cyan/yellow/green; `seg2` (102), `seg8` (153), `seg16` (186), `seg32` (232). Jumps, never fades |
| 3 | colour flow | forward band only, via `_flow_forward` — texture, not a hit |
| 4 | graphics group | `31` geo / `95` edge / `159` dots. **CH4 < 192 always** — the animation clipart groups are contract-banned |
| 5 | pattern select | the wheel: **85 named shapes** with a `desc` each since the 2026-08-21 bench sweep |
| 6/7 | built-in dynamics | never written. Regression-gated `CH6 ≤ 1` |
| 8 | size | `int(v·255)`, then extent-capped. The one truly continuous channel and the workhorse primitive |
| 9 | auto scaling | never written. `CH9 == 0` |
| 10 | rotation | `0–127` static angle (**the only phase-lockable rotation**); `128–220` continuous spin (texture only, never a hit) |
| 11 | x-flip | pinned `[0,0]`. This channel can aim output out of plane |
| 12 | y-flip | `0` ↔ `127` position band only — the yflip CUT, the cheapest "something changed" there is |
| 13 | x position | manual band `0–127`; instant galvo reposition, no slew |
| 14 | y position | clamped into the calibrated band, re-clamped at `blit()` |
| 15 | x wave | gears, texture only; top gear unreachable under the 220 speed cap |
| 16 | gradual draw | **refused** — `draw_verified` is still false |

Every speed-range write is capped at 220 (scanner protection). Both units are on
Art-Net universe 0: `laser_l` @ 450, `laser_r` @ 470 (`mirror=True`), ~0.9 ms
apart on the wire.

### 4.3 Bench-verified vs refused — and unlocks are DATA

`dmx/laser_bench.json` carries one entry per CH5 select and per capability:
`group`, `sel_byte`, `extent_class`, `verified` + a named `reason`, a human
`desc`. Precedence, lowest to highest: this file → `config.LASER_PATTERN_TAGS`
(what the wizard's paste block writes) → `config.LASER_BENCH_VERIFIED`.
**Unlocking a byte after a bench session is a DATA edit, never a code change.**
A show may set `"allow_unverified": true` to author past the gate; that flag is
an ERROR on a gate run.

State after the 2026-08-21 session (`.venv\Scripts\python.exe laser_test.py bench`
prints the live list): **84 patterns OK**; verified capabilities `gate`, `size`,
`colour_stab`, `x_step`, `y_move`, `angle_band`, `spin`, `flow`, `wave`,
`yflip_cut`, `pattern_chop` (`chop_min_note: 1/16`), `x_travel` (0.6 span/beat),
`circle_verified`, `seg_verified`, `gate_min_frames: 3`. **Still REFUSED:** the
CH16 draw bands (`draw_band1` / `draw_band2` — so `write_on` may not be
authored), the retired `pose127` carrier, and the colour bands nobody authors
(`flow_whole`, `pattern_default`, `rainbow7`, `seg3`, `seg4`).

The two wizards are how the user produces this data, and neither asks for a
paste block:

* `laser_bench_wizard.py` — the hour-long guided session. 18 steps in safety
  order (arm → `ycal` → `loss` → the geo/edge/dots wheel sweeps with the extent
  class asked **at the moment the shape is named** → circle/yflip/chop/seg/draw/
  whip/gate/step → extent → write → verify). Calls `laser_test.py`'s methods
  verbatim — no measurement is re-implemented. Saves `logs/bench/session.json`
  after **every** step; `skip` / `redo` / `back` / `quit` work at every prompt;
  resumes on restart. Step 15 backs up `config.py` + `dmx/laser_bench.json`,
  shows a unified diff, writes on confirmation by AST value-only replacement,
  proves both files parse and auto-restores on failure. `--dry-run` runs the
  whole flow with no hardware.
* `laser_recal_wizard.py` — the three-step morning session: `ycal` re-check
  (is CH14 at its lowest manual angle actually low enough, or is the fixture
  physically out of range?), `drawtest` (the write-on unlock), and the **per-axis
  smoothness LADDER** for X, Y and rotation, which asks at EVERY rate instead of
  stopping at the first "no" — that is what found a problem at the SLOW end.

### 4.4 The Y band, and what it costs

Current config (`config.py` l.597-599, after the user's own edits on 2026-08-21):

```
LASER_Y_MIN = 8      # CH14 safe band FLOOR — bench 15 -> user 10 -> user 8; 0 = down
LASER_Y_MAX = 32
LASER_Y_INVERT = False   # bench-measured: CH14 0 = down
```

So the authorable band is **25 bytes of 128, all of it in the bottom quarter of
CH14, with a LOW ceiling**: `y = 0` is as low as the show may aim, `y = 1.0` is
byte 32. Consequences the gate-7 show is built around, and which hold for any
band this narrow:

* **Y is not a gesture.** At the gate-7 calibration the band was 12 steps and
  every flyover, sheet lift and build descent was DEMOTED — 8 flyovers and two
  descents deleted, their slots given to X wipes, stairs, shape holds, solos and
  yflip cuts. On the wire, statement re-bases of y moved CH14 by 1–5 bytes and
  were invisible. Author every statement at ONE height (the top of the band,
  where the size cap is largest) and put the motion in X, size, shape, symmetry
  and yflip.
* Y sweeps are still legal as texture within `y_travel_max_span_per_beat` (1.0)
  and the measured `y_step` ladder, but do not expect them to read.

### 4.5 The extent rule — the constraint you will hit most

The CH14 clamp holds the pattern's **centre**; a shape with vertical extent
reaches *below* its centre. `extent_apply()` closes that gap in every setter AND
at `blit()`, so a raw `ch[]` poke cannot escape it.

Four **extent classes**, per select, in `dmx/laser_bench.json`:

| class | meaning | flat half-span at angle 0 |
|---|---|---|
| `fanlike` | a beam FAN — a flat horizontal spread, no height of its own at angle 0 | the table's flat row, 0.050 |
| `line` | one thin line or a single horizontal row | 0.050 |
| `dot` | separate points, no connecting lines | 0.050 |
| `tall` | a CLOSED or 2-D shape — circles, polygons, stars, frames, arches, crosses, stacked bars, dot fields. It hangs below its centre at EVERY rotation including 0 | the table's **dev-1.0 row** (1.986 bands here) until a bench measures the shape's own `flat_half_span` |

`tall` is the SAFE default: guessing `fanlike` on a tall shape is the one guess
that puts light under the floor the user marked. 62 of 85 selects were
reclassified `tall` in `logs/gate/engine_tall_report.md`, each with its reason
recorded in `extent_class_reason`.

**The cap formula.** `LASER_EXTENT_RULE` is `[(0.15, 0.050), (0.65, 1.833),
(1.01, 1.986)]` — rows of `(dev_hi, half_span)` where `dev` is rotation
deviation-from-horizontal (0 = flat, 1 = vertical; **any continuous spin counts
as dev 1.0**). The engine caps CH8 so that

```
y_norm − half_span(dev) · size_norm ≥ 0        # the band floor, every frame
size_cap = max(hs_rot(dev), hs_flat(shape)) → cap = y_norm / that
```

never crushing below `LASER_EXTENT_MIN_SIZE = 0.08` (a zero-scan dot concentrates
power — the banned "hot beam"). The author's handle is
`dmx.laser.worst_dev_size_cap(y, dev)`:

```
worst_dev_size_cap(1.00, 1.0) = 0.502     worst_dev_size_cap(0.50, 1.0) = 0.251
worst_dev_size_cap(0.75, 1.0) = 0.376     worst_dev_size_cap(0.25, 1.0) = 0.125
```

Rules that fall out of it, all in the reference builder:

* Any rotated or spinning statement is authored for the **worst** dev in the
  move, or it visibly pumps as the cap moves under it (L14).
* Until the ellipse's and star's flat half-spans are bench-measured, the SHOW
  also caps every non-fan, non-line shape at `worst_dev_size_cap(y, 1.0)` and
  puts it at the top of the band. The cheap pattern: **the white hit lands on
  the flat fan at 1.0 and the round shape blooms after it at the cap**; a ride
  carrier sits at 0.50 and the bass pumps a flat carrier UP (to 0.97) and a
  round one DOWN (to 0.26), so every chop inherits a safe size.
* Chop only INSIDE one extent class. A chop from `edge 51` (fanlike) to `geo 7`
  (line) while rotated snaps CH8 and raises CH14 in the same frame.

### 4.6 The 150 ms chop floor

`chop_min_note` is `1/16`. At 90 BPM that is 166.7 ms, rounded DOWN to whole DMX
frames = **150 ms = 6 frames**. Every CH4/CH5 pattern instant on one unit — a
chop's start, a chop's return, and a statement's pattern change — must be at
least that far from the previous one; coincident instants count as one switch.
Gate 7 measured the shipped show at a minimum wire gap of exactly 6 frames,
0 pairs under it, 0 cross-class switches in the light, 0 cross-class switches
while rotated. (The harness's cross-class row reads the bench's four literal
classes; after the `tall` split of `engine_tall_report.md` the SAME wire reads
175 literal fan→saw-wheel style switches in the light — one extent FAMILY to
the engine, which refused 0. Gate 8: OT 175 / 4 rotated, Angst 6 / 0, Pop Off
147 / 0, `edge_refused` 0 on all three.) The gate floor for CH1 is
`gate_min_frames = 3` (75 ms).

### 4.7 The smoothness ladder (what "smooth" measured as)

From `laser_recal_wizard.py` step 3, into `LASER_PATTERN_TAGS`:

| axis | ladder result |
|---|---|
| X sweep | `x_sweep_ladder [1, 2, 4, 8, 16] → all 'c'`; travel cap **0.6 span/beat** (`whiptest_verified`, `whip_x_lo/hi` 0.3/0.7) |
| Y step | `y_step_ladder [0.125 c, 0.25 c, 0.5 a, 1.0 s, 2.0 s]`; smooth at **1–2 bytes/frame**, usable from 0.5 — i.e. Y is choppy at the SLOW end, which is why slow Y drifts were dropped |
| rotation | `angle_sweep_ladder [0.25 c, 0.5 a, 1.0 s, 2.0 s, 4.0 s]` in half-turns per bar at 90 BPM: smooth 1.0–4.0, usable from 0.5, `angle_sweep_min_bars 0.25` — choppy slow, better fast |
| spin | `spin_ladder [0.15 s, 0.45 s, 0.8 s]`, smooth from 0.15 |

### 4.8 Symmetry, the per-unit trap, and the lead

Modes: `mirror` `unison` `opposed` `crossed` `canon` (with `canon_offset` 1/8,
1/4, 1/2) `solo_L` `solo_R`. Authors write **room space** (0 = house left) and
the engine converts for the mirrored right unit.

**The trap (critic P0-1, `dmx/laser_authored._render_unit`).** The renderer
passes an excursion's x/angle through the statement's symmetry — mirror →
R = 1−x, crossed → L = max(x, 1−x) / R = min — and only a unit-addressed
**state** opts a dimension out. So a `unit: "L"`/`"R"` x op is room space ONLY
under `unison`; anywhere else it is re-mapped. Measured: all 8 wipe-throughs
rendered as a unison pan to house right with the R unit **pinned against CH13
127 for 75–425 ms**, and all 4 un-crosses as a bounce off centre followed by a
38–56 byte jump in the light. The loader now refuses a per-unit x/angle op under
any non-unison symmetry; `wipe_through`, `white_hit`, `cross` and `uncross` are
each ONE `both` op that lets the symmetry derive the pair; `split` is the
unison-only per-unit macro.

Under `mirror` the engine hands R the complement angle (CH10 127 = 180°), which
is invisible on a fan/line/ellipse and turns a triangle, arch, V or star
upside-down on R. Until the rig check answers which way R is hung, give R one
explicit room angle (`{"unit": "R", "angle": 0.0}` once, inside a dark beat) and
never write `angle` in a later `both` statement.

**The 75 ms schedule lead.** `dmx/laser.py`'s `authored` cue evaluates the
`LaserSchedule` at `song_pos_s + LASER_SCHEDULE_LEAD_S` (**0.075 s**) in the
40 Hz DMX thread, not on Director tick dispatch — so steps land at frame
precision and the wire moves 75 ms BEFORE the authored instant so the photons
land on it. **Never compensate for it in the file.** It is also why a
`room.hold blackout` that ends one frame before a slam eats the first two frames
of the white hit (§5).

---

## 5. THE TRAPS

Each is: **symptom → root cause → the rule now.**

1. **Dead cue names.** *Symptom:* 15 of 18 authored laser gestures produced no
   light; `beam_whip` ×4, `triple_pop`, `scissor_arm`, `sheet_drop`, `laser_dark`
   were "vocabulary" for a year. *Cause:* the v1 validator checked only that the
   name was in a dictionary (`tests/test_busk.py:289`); `dmx/laser.py` reads
   `frame.moment` in exactly three places. *Rule:* L11 dry-renders every authored
   name against a real `ZQ03251Laser` and requires ≥ 1 byte to move against the
   statement in force at that instant; an unknown gesture `kind` is a LOAD error.

2. **A gate that measured a show the room was not showing.** *Symptom:* gate 3
   reported `fan_wipe 15.1 %` for a show whose lasers were never on `fan_wipe`;
   an `ambient_lines` line pinned at bar 10 and released at bar 43 — **88 s
   across two drops** — was certified READY. *Cause:* `eval_show.SurfaceRig.step`
   read `frame.laser_cue` and ignored `laser_override`, while the real
   `DMXShow._resolve_cue` returns the override first. *Rule:* the wire harness
   renders through the real `DMXShow` with a byte logger and resolves exactly as
   the room does; every metric is read off the bytes.

3. **Tautological identity tests.** *Symptom:* three gates green, then the first
   live test: Overthinker never entered REFINING, `LOCKED_HARD` was structurally
   unreachable, not one cue fired — and Angst, which had no artifact, worked.
   *Cause:* the room publishes the songbrain artifact's display name
   (`auto INZO - Overthinker`), not the WAV stem the show is authored against,
   and every harness fed synthetic titles matched against show files built from
   those same titles. *Rule:* identity is decided by **content key**
   (`show.timecode.resolve_song_keys` against `songbrain/db.npz`), with a name
   ladder underneath (exact normalised, then an ANCHORED prefix/suffix of ≥ 8
   chars — `Overthink` must not arm the Overthinker show); ambiguity is refused
   at every rung; and `tests/test_timecode.py` group 11 asserts up front that the
   v1 exact-name rule still REJECTS the live title, so the regression cannot
   quietly stop being reproducible.

4. **Placeholder calibration doing double duty.** *Symptom:* pasting the user's
   measured extent table broke tests and, worse, put light **~0.09 band below the
   marked floor** with CH14 in band. *Cause:* RB's interim pair for an unmeasured
   rotated select (`size ≤ 0.35`, `y` raised to 0.55) had been priced against the
   *placeholder* half-span 0.50 and was never re-derived for the measured
   1.833/1.986; and several tests hard-coded placeholder values. *Rule:* the
   proportional cap is applied on top of the interim pair from the RAISED y (a
   strict tightening, byte-neutral on the shipped table), tests are fixtured on
   an explicit `calibration()` context, and a live-calibration invariant group
   (111 227 checks over the real band) runs on the real config
   (commit `a972115`).

5. **Per-unit x ops re-mapped by symmetry.** See §4.8. *Rule:* one `both` op per
   macro; the loader refuses a per-unit x/angle op under any non-unison symmetry;
   and the wire probe asserts `sign(L−R)` flips inside every wipe window with no
   CH13 pinned at 0/127 for more than 2 frames.

6. **Tall shapes uncapped at angle 0.** *Symptom:* **8516 of 16819 lit
   unit-frames** carried a round/polygonal shape with CH10 parked, all uncapped;
   the DROP 1B ellipse bloom at size 1.0 put its bottom **1.40 bands below the
   floor the user marked**, and L14 passed because it asked the same
   rotation-keyed function. *Cause:* `extent_apply` returned early on
   `dev ≤ 0.12 and rot < 128` — true of a beam fan, false of every closed shape;
   and the bench rubric's single word `fanlike` had promised the user the
   opposite. *Rule:* the `tall` class + per-class flat half-span (§4.5), the cap
   is `max(hs_rot, hs_flat)`, both the setter path and the `blit()` re-derive go
   through it, and the show additionally caps every non-fan/non-line shape at
   `worst_dev_size_cap(y, 1.0)`.

7. **Chops under the floor.** *Symptom:* on the v2.2r wire as received the
   shortest gap between two CH4/CH5 switches on one unit was **1 frame**, and 67
   switch pairs were faster than 1/16 minus a frame (125 ms polygon snaps, ride
   chops shortened by the next size instant, back-to-back chops 6 ms apart, a
   statement's pattern change 6–44 ms from a chop). *Cause:* the bench verified
   the mid-scan switch clean **at 1/16** — i.e. a shape HELD for a sixteenth —
   and the builder priced only the chop's own duration. *Rule:* L13's chop row
   (§4.6); a chop that cannot hold a 16th falls back to an aperture stab, a gate
   chop or an x punch; the builder runs a closing audit over every pattern
   instant per unit.

8. **Voids that end before the slam.** *Symptom:* one wire frame at 181.250
   carrying PINK crossed fans at CH8 178 with master 1.00 — a 25 ms coloured
   pre-flash on the biggest slam of the show. *Cause:* the laser void's `lit 0`
   ended 10 ms before the slam instant and the schedule runs 75 ms ahead.
   *Rule:* every void's `lit 0` ends **AT** the slam instant (`dur = t_slam − t0`;
   touching excursions are legal) and the white hit's own `lit 1.0` re-lights it.
   Related: a `room.hold blackout` that holds master at 0 until one frame before
   the slam ate 2 of the 4 white frames on three of four impacts — end the hold
   ≥ 100 ms before, and author explicit `dim 0` on the bed instead.

9. **The 27 s arm cliff.** *Symptom:* six fresh boots of the same song locked at
   3.63/4.12/5.38 s and armed at ~6.0 s, or locked at 6.51/6.56/7.40 s and armed
   at **27.0 s**. *Cause:* the engine asked for "the first anchor still ahead of
   us", so the arm time depended on which side of one instant recognition landed
   — while the passed anchor's audio was still sitting in the band ring,
   recorded and unasked. *Rule:* the engine asks the **oldest anchor it has not
   yet asked whose whole confirm scan is still resident in the ring**, oldest
   first, and falls back to "first ahead" only when nothing behind can be
   answered. Reach is the ring's own span read from `LiveBands.span`, never
   assumed (10 s at 100 Hz is 1000 rows holding ~11.6 s of an 86 Hz feed).
   `confirm_n` still counts WITNESSES; nothing fires on an unproven position.

10. **The strobe meter billing inert windows.** *Symptom:* 55 of 61 authored
    gate steps refused and degraded to size stabs on a show priced at 6.74 s
    against a 12.00 s budget; `strobe_budget_left` pinned at 0.0 five seconds
    into DROP 2. *Cause:* the validator priced the header's number while the
    Director's room meter kept billing the **generative** licensed windows (drop
    envelope, halftime plateau, arc FILL bars) that were standing down under
    exclusive authority — and separately `dmx/laser_authored._gate` double-billed
    on top of `_strobe_grant`. *Rule:* under `exclusive` the budget IS
    `Director.strobe_budget_for()` (the header's number, capped at
    `TIMECODE_STROBE_BUDGET_MAX`), the spend is exactly each authored gate step's
    own `dur_s` billed once on dispatch — the same number L13 prices — no
    generative window is billed, and there is no one-bar reserve. "`gate_s ≤
    budget`" in the validator and "0 refusals in the room" are now the same
    statement. **No budget can raise a ceiling** (`LASER_STROBE_MAX_HZ`, the
    10 Hz rule in `blit()`, the 2-frame floor, 500 ms cap, ≤ 2 bursts/bar).

11. **Sticky lock and the RE-SEARCH cooldown.** *Symptom:* "Angst is not being
    recognised" — nothing on the dashboard for 5–13 s. *Cause:* two independent
    things: the DB gap (trap 2 of §1.2) and `SongLock` in `sticky` mode, which
    never releases on low confidence — a new song must win the full search grid
    `N_CONFIRM_SWITCH` times consecutively to steal the hold. Angst from its own
    start is the slowest lock in the library (median 11.5 s vs 2.5 s) because its
    intro is quiet and sparse. *Rule:* the room must be able to SAY so —
    `timecode_state()` publishes a WHY-NOT (live title, live `song_id`, every
    show's near-miss) and, under a hard lock, a `tracker_disagrees` advisory with
    both sides and the remedy (RE-SEARCH). RE-SEARCH is gated on the *tracker's*
    reading so it never disappears under `TC HARD` — manual relock is one of the
    four sanctioned exits. After PANIC the show may not re-arm for **30 s**
    (cool-down), then re-locks on the next anchor.

12. **The wizard losing tags on quit / leaking the live config.** *Symptom:* a
    session that ended early lost its answers; and `--dry-run` seeded itself from
    the real `config.LASER_PATTERN_TAGS`, so a test could "verify" bytes nobody
    had looked at. *Rule:* `logs/bench/session.json` is written after **every**
    step and the session resumes; `bench_dir()` / `session_path_for()` resolve
    from `--session-dir` / `$LASER_BENCH_DIR`; `--dry-run` sandboxes its session
    and starts from an EMPTY tag sheet (`--seed-config` opts back in);
    `tests/test_bench_wizard.py` g8/g9 prove the real session, config and JSON
    are never read or written by a test.

13. **`sed -i` breaking CRLF.** *Symptom:* a one-line config edit produced a
    whole-file diff. *Cause:* `sed -i` normalised the checkout's line endings
    (`config.py` is CRLF; `docs/**.md` are LF). *Rule:* edit config with the
    wizard's AST value-only writer or a targeted editor; never `sed -i` a file
    whose line endings you have not checked; check the diff is one line before
    committing (commit `5bc6b4d` restored it).

---

## 6. THE CRITIC, AND HOW TO READ THE WIRE

### 6.1 How to run the critic

A separate agent with a separate context. Give it: the show JSON + expanded
JSON, the builder, the lanes annex, RL-BRIEF, RL-fixture-envelope, AUTHORING.md,
the current `dmx/laser_bench.json` + config calibration, and the previous
critic/revise reports. Tell it the verdict is READY / NOT READY on the WIRE and
that "the laws pass" is not an answer.

Method (from `critic_ot_v22.md`):

```
.venv\Scripts\python.exe -m show.timecode laws docs\shows\<song>.timecode.json > logs\gate\critic_<tag>_laws.out
.venv\Scripts\python.exe logs\gate\wire_harness\wire_gate.py --show <Name> --loo none
:: then a second render dumped to numpy and walked frame by frame
```

It must MEASURE, not opine, at least:

- [ ] **Law table on this tree** — rows failed/warned, with the number.
- [ ] **Wire render** — frames, faults, sha (three renders must agree byte for
      byte), `gate_refused / degraded / edge_refused / unverified_refused /
      travel_clamped` all 0, dead events 0.
- [ ] **Every tick lane against the transcription** — % of chops/stabs/gates
      within 25 ms of a transcribed onset, median and p90 deviation, modal gap
      share and slots used per drop. ("Musical or metronome?")
- [ ] **The four impacts, frame by frame** — white LIT frames (must be 4, not 2),
      L/R CH13 at the X (95/32), master at the instant, the frame BEFORE the
      white (must be dark), the colour snap at +100 ms.
- [ ] **Every gesture on the wire** — wipes: does `sign(L−R)` flip? is either
      CH13 pinned at 0/127? un-crosses: monotone, no lit jump > ~12 bytes?
      solos, canons (measure the lag: 325 ms is `canon_offset 1/8` at 90 BPM),
      yflip cuts per unit, bursts (real cycles, not one dark gap).
- [ ] **Carrier share per drop** — lit-frame share of each shape. If the carrier
      fan is 62–81 % of every drop, the families are accents, not identities.
- [ ] **Every lit unit-frame against the extent floor** — round shapes at angle 0,
      rotated states, worst overhang in bands. This is a SAFETY row.
- [ ] **Colour** — hues per frame (≤ 2), white run lengths (≤ 4 frames), frames
      where L and R CH2 differ (the split flip is a reserved word, not decoration).
- [ ] **The bed** — mover dimmer byte max, mover pan/tilt movement share per drop
      bar, ceiling/triangle gain and every exceedance window with its class,
      hero-bar ducks reaching ≤ 0.10.
- [ ] **Any-change gaps** — longest laser gap inside each drop and build, and
      what music sits inside them (an unanswered full-loudness wub is a finding).
- [ ] **The keepers** — byte-diff the render against the previous version at each
      keeper instant; report which bytes changed and whether by design.
- [ ] **What must not be touched** — a keep list. `critic_ot_v22.md` §5 is the
      model: nine items the reviser is forbidden to "improve".

Then rank: **P0** (wrong on the wire / breaks a law), **P1** (the room reads it
wrong and the laws cannot see it), **P2** (polish), and give each a fix with a
cost estimate and an owner (show / engine / harness / rig).

### 6.2 Reading `logs/gate/wire_metrics.json`

Structure: `shows[<label>]` → `sections` (from the header's `section` tags —
that is the normative source; the derived cut at look cues is a stopgap for
pre-v2.0 files), `metrics` (name → `{value, spec, pass, cap, unit, note}`),
`detail`, `window` (the LOCKED_HARD scope) vs `whole_render`, `wire_sha`,
`render_faults`, `not_computed_here`. `pass: null` means informational — the row
has no cap. `logs/gate/wire_summary.txt` is the same thing as text, with the
un-evaluated rows listed so a designer can see which promises this harness is
not the one keeping.

**The SIX FAIL rows that are NOT the show's.** Five have failed identically
since v2.1; the sixth arrived with the dynamic-range direction. Every gate has
recorded them as explained (the figures below are Overthinker's at gate 9):

| row | reads | why it is not the show |
|---|---|---|
| `laser_any_change_gap_s_max_drop` | 1.125 s vs cap 0.667 | the DROP 2 vocal-break FREEZE at 200.477 + its lead-in — a freeze the brief LICENSES ("lasers freeze for the break, resume with a re-hit"). The harness has no licensed-freeze list |
| `laser_any_change_gap_s_max_build` | 3.0 s vs cap 1.333 | **NEW at gate 9, and it is §2.1 landing.** The cap is 2 beats; a build BODY is now capped at 3 laser ev/bar and a rest of 2+ bars outside a drop is a legitimate section choice. Every over-cap gap measured at gate 9 is 0.97–1.42 bars of AUTHORED DARKNESS, and in 9 of 11 cases the last 2 bars — the licensed approach — then accelerate hard over the body (Overthinker build2: body 12.2 byte-changes/bar → approach 39.5). The two that do not (Angst buildA, buildB) approach by SUBTRACTION, which is the drop template. Measured per section by `logs/gate/gate9/gaps_probe.py` |
| `led_any_change_gap_s_max_drop` | 4.025 s vs 0.667 | the logger sees the LED *program* and *gain*, not pixels; the program is legitimately held while the pixels move |
| `laser_modal_gap_share_max` | 0.904 vs 0.35 | the merged-1/16 form of L7b, informational since the per-lane re-pricing; on the wire every sweep/stab frame counts as a change, which is what a ramp is |
| `ceiling_gain_max` | 1.0 vs 0.255 | the RAW maximum — the strobe-class exemption working. The exemption-aware row (`ceiling_bed_exceed_windows_unexempt`) reads 0 on all six shows |
| `unrequested_state_changes` | 23 vs 0 | authored `look.palette`, `ceiling.program` and `movers.pose` cues that the attribution table in `eval_show.wire_metrics` does not know. All land within one frame of their dispatch. On the REAL server, where L1 attribution is done properly, the same show reads **0** |

A seventh row, `laser_byte_change_events_per_bar_drop_min`, fails on Angst (3),
Pop Off (5) and Postman (5) against a floor of 6. On Pop Off and Postman it is a
**bar-grid artefact and not a thin drop bar at all**: `eval_show` counts any bar
with one frame inside the drop, so the bar that straddles the authored pre-slam
VOID — the void L8 REQUIRES to end exactly at the slam — reads thin. Recomputed
over bars ENTIRELY inside the drop the same shows read **15** and **13**
(`logs/gate/gate9/dynrange_wire.py`, the `drop_min_bars_fully_inside` row; the thin bars themselves are in `logs/gate/gate9/gaps.json`). Angst's
3 is a real full bar: bar 102 at 122.58 s, 94 % dark, the 1.12 s rest inside the
`restart` re-entry, unchanged since gate 8 and inside L8's 15 % drop-darkness
budget.

Anything else failing is yours. And note the asymmetry that keeps catching
people: `laws` is the file, `wire_gate.py` is the render, `drive7.py` is the
room. A show is not done until all three agree.

---

## 7. OPEN ITEMS, AND WHO DECIDES THEM

| item | state | who decides |
|---|---|---|
| **Extent re-measure** — the ellipse's and star's `flat_half_span` at size 1.0, angle 0 | The engine now charges every `tall` select the dev-1.0 row (1.986 bands) as conservative physics, and the SHOW caps round shapes at `worst_dev_size_cap(y, 1.0)` = 0.50 on top of that. Both are placeholders for one 2-minute bench case per shape | **User** runs `extent` on `geo 0` and `star` (walk the centre down until the lowest lit point touches the floor); **engine (T1)** puts the measured `flat_half_span` in `dmx/laser_bench.json` and prices it per class. Then the authoring cap relaxes — a saw-wheel carrier can probably be 0.7 |
| **R-head orientation (`rhead`)** | Under `mirror` the engine hands R the complement angle (CH10 127 = 180°); under `unison` R gets 0. One of the two draws asymmetric shapes upside-down on R. The show currently gives R one explicit room angle so BOTH heads draw everything at CH10 0 | **User**, 30 seconds on the rig: `arch` on both heads under `mirror`, then under `unison`. The answer goes into `dmx/laser_bench.json` as `r_unit_upright_at`; the engine then picks the convention |
| **Write-on (CH16 `draw`)** | REFUSED. `draw_verified` false; the validator refuses the draw lane and CH16 reads 0 on every frame of the wire. The two places a write-on belongs (the 5.334 ring, the 128.001 arrival) render as plain arrivals | **User** runs `drawtest` (`laser_recal_wizard.py` step 2 / bench wizard step 10, ~2 min): does the shape draw on progressively and hold each partial state? `y` writes `draw_verified` and the choreographer can author it with no engine change |
| **Anchor 5.335 skew** | `precompute` reports +52 ms live-publish skew against a 40 ms cap. Kept anyway: without it the show arms at 26.667 and the intro line + speech bed never fire on a fresh play | **Engineer's call**: calibrate the per-anchor publish path, or drop the anchor and accept a later arm. Not a choreography decision |
| **Wire attribution table** | `eval_show.wire_metrics` does not know `look.palette` / `ceiling.program` / `movers.pose`, so the raw L1 row reads 25 while the real server reads 0; and there is no licensed-freeze list, so the D2 freeze fails a gap row | **Harness owner.** Declined twice by the reviser as harness work, correctly — do not distort a show to make a harness row go green |
| **The Y band** | 8–32 today, after the user moved the floor twice. If the beam at CH14's lowest manual angle is still too high, the fix is PHYSICAL (tilt both yokes down) and then a re-measure; a new band re-fits every extent cap in the show | **User** (`laser_recal_wizard.py` step 1). Then re-run the builder → `expand` → `precompute` → `laws` → wire |
| **Angst rebuild** | DONE at gate 8: `inzo_angst.timecode.json` v2.2.1 (`exclusive`, 797 cues, `logs/gate/revise_angst_report.md`; the v1.x file is parked as `_v1_inzo_angst.timecode.json` and never arms). D1 is the full impact with a bass-only ride (the dotted-circle bloom), as RL-BRIEF Q4 ruled | — |
| **Pop Off on a degraded room** | DONE at gate 8 (v1.1.2, THE ROOM LADDER). Was: clean audio armed at 5.7 s (anchor 5.113, score 0.90) but through the gate-5 room chain (EQ + 25 dB SNR) anchors 5.113 / 11.883 read 0.34 / 0.55 and the show armed on 13.559 at **16.0 s - after the hookA slam** (three boots: 16.02 / 16.07 / 16.05). Diagnosis: the intro has no low end (`popoff_analysis_report.md`: < 150 Hz median -64.5 dBFS before 13.559) and its top five analyzer bands sit UNDER a room's own noise floor (8 of 16 bands over 6 dB band SNR at 5.113 against 15 of 16 at 13.148), so nothing before ~7.6 s scores at all - and a MISSED anchor holds the pre-lock chain for `SIG_POST_S + TIMECODE_RESEED_WINDOW_S` = 4.0 s, which is where the 16 s came from. Fix: five anchors added (7.6423 / 8.4898 / 9.3344 / 10.1907 / 13.1483, verified `lead` lane onsets promoted additively to fingerprint landmarks in the annex, marked `[Added 2026-08-21 for room lock]`), riser_start 11.8835 retired as an anchor; NO cue moved (expanded md5 unchanged, wire sha unchanged). Three fresh room boots: **9.250 / 9.276 / 9.300 s**, all 4.3 s before the slam, 0 cues on an unconfirmed position; clean audio unchanged. Instrument: `logs/gate/gate8_harness/anchor_room_bench.py` | Done (analyst / choreographer). The critic's P2-15 (the lock seed) is answered: the annex now carries fingerprint landmarks between 7.6 and 13.2 s |
| **Mover GOBO under `exclusive` authority** | **CLOSED at gate 9.** The direction asks for "~4 % silhouette maybe with gobos/prisms" on the drop movers. At gate 8 PRISM worked (booth CH-PRISM 166, mid 216 inverted, 0 banned-band frames) and GOBO was on **zero frames of any show**: `scatter_chase` -> `MoverPrograms.g_scatter` hard-coded `h.set_gobo("open")`, and the `_GOBO_RING` walk lived only in `g_chase_deck` (reachable from `_render_arc`, which stands down under exclusive authority) and `g_gobo_morph` (the bench path). The engine added the **`gobo_scatter`** program (`dmx/mover_programs.py`), which walks the ring through `set_gobo` while `scatter_chase`'s yokes keep moving. Measured at gate 9 off the universe buffers (`logs/gate/gate9/movers_gobo_prism.py` — `WireLog` still does not carry the byte): non-open gobo on **15 397** unit-frames of Pop Off, **14 633** of Postman, **8 776** of Bunker Buster and **2 628** of Type Shit, values {20, 24, 40, 48, 60, 72, 80, 96}, **0 frames with a mid head over its GOBO_MAX 127**. Overthinker and Angst carry the silhouette on PRISM instead (166 / 216, and 178 / 204 on Angst's restart), which is the same instruction answered the other way | Done (engine). Remaining: `WireLog` still has no gobo/prism column, so the row is measured by a side probe rather than by `wire_gate.py` — **harness owner** |
| **The generative drop envelope under `exclusive`** | `Director._latch_envelope` still latches on the reactive detector while an exclusive show conducts: on Angst the restart (116.6) fires a SOFT impact and a `strobe` arc 124.7 → 141.2, published as `drop_arc` / `drop_phase`. The WIRE is byte-identical with the latch inert (gate 8 A/B, `logs/gate/gate8_harness/arc_ab.py`): the only effect is one unrequested dashboard field flip (L1 raw 1 on both Angst runs) | **Engineer**: guard `_latch_envelope` (and the arc promotion) with `_tc_exclusive()`, the way the ceremony, the heroes and the meter already are (`3b278cf` did it for one-shots) |
| **A `both` excursion inside one DMX frame of a canon entry** | Angst 87.7395 / 124.964: a size stab 3–4 ms before the canon statement has its R half replayed an 8th late (G12 — the engine resolves the symmetry per frame). Delayed, not lost; the wire classifier names it `canon_entry_delayed_half` | **Show / validator**: the Pop Off builder refuses a live excursion inside `canon_offset` of an entry; Angst's does not yet |

Two standing questions the brief left to the user and that a new song re-opens:
**bed regime A or B** (author for A and tag the impact excursions `"regime": "B"`
so the loader keeps whichever half the header asks for) and **the strobe budget
per song** (the template spends ~1–1.5 s of gate time per drop plus build stabs;
Overthinker declares 18.0 s and authors 16.80 s).

---

*Written 2026-08-21 against commit `eb689d1`; numbers re-checked against the
reports at gate 8 (`logs/timecode_gate8.json`, which lists what was corrected).
If a number here disagrees with `config.py`, `dmx/laser_bench.json` or
`logs/timecode_gate<N>.json`, those win — they are measurements and this is a
note about them.*
