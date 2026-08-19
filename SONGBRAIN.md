# SONGBRAIN — the v3 master contract ("the VJ who knows every song")

**Status: build contract** (same authority model as SHOW_ARCHITECTURE.md, which remains
in force for everything it covers; deviations recorded in its §11). Research annexes
with all measured evidence live in `docs/research/R1..R6*.md` — builders MUST read
their own annex before coding.

## 0. The verdict being fixed

v2 is reactive-only and partially deaf: LED groove effects miss 43–48% of kicks
(one-frame flag polling), post-AGC energy ANTI-correlates with loudness (−0.42),
only 5 of ~20 render paths carry transport lead, drop detection is a heuristic firing
3–10 s late (measured P 0.18 / R 0.33), beat grids in the training library are
half-time-wrong on 16% of songs, the ceiling ignores the palette and the room's depth
axis, and variety is a 10-minute texture loop. (Evidence: R1, R3, R5.)

v3 = three coupled programs:
1. **SYNC** — every surface fires ON the acoustic beat (predictive scheduling + leads).
2. **SONGBRAIN** — offline study of the library + live fingerprint timeline lock →
   the Director anticipates (trench → convergence → gasp → slam) instead of reacting.
3. **SHOWCRAFT** — genre profiles, per-song show plans, variety engine, moments,
   LED ceiling joins the room. (Creative authority: R4 + R6 + CHOREOGRAPHY.md.)

Fallback doctrine: **every anticipatory behavior degrades to exactly-v2 reactive
behavior when timeline confidence is low. v2 is the fallback layer — extend, never fork.**

---

## 1. SYNC program (Team S1) — R1's fix list, normative

1. **Publish the grid, not the poll.** Director computes each tick:
   `next_beat_t` (BeatClock anchor + k·period via `next_beat_eta_s`), `last_beat_t` =
   the GRID instant (not poll time). ShowFrame gains `next_beat_t: float` and
   `beat_lead_ok: bool` (grid trusted + eta valid).
2. **Scheduled accents everywhere.** Mover programs / laser cues / LED programs fire
   beat accents when `now + LEAD_surface >= next_beat_t` (one shared helper in each
   base class), where `LEAD_movers = 0.052 s` (measured DMX path), `LEAD_leds =
   TRANSPORT_LATENCY_S`, `LEAD_triangle = 0.040 s` (30.4 ms shift + send skew), all
   config keys. `beat_count` stays for phase/pattern math; ACCENTS use the schedule.
3. **Retrofit the five deaf LED effects** (beat_flash, bass_kick, dual_pulse,
   rainbow_rain, note_fall): replace `state.is_kick` edge with the timestamp/counter
   pattern (`state.last_pulse_t` latch or scheduled beats when grid trusted) so 0% of
   beats are dropped at any fps. Minimal diffs; visual language unchanged.
4. **Kill the packet-gap sleeps under DDP.** `REALTIME_PACKET_GAP_S` applies only to
   DNRGB; DDP path sends back-to-back (PUSH gives frame atomicity; R1 measured the
   gap costs 16 ms/frame in the render thread). If tail-strip loss reappears, pace at
   0.5 ms max. Send triangle BEFORE ceiling (30.4 ms strip shift vs 6 ms) to cut
   surface skew; add `TRIANGLE_BEAT_LEAD_S` in its scheduled gate.
5. **Fix triangle double-trigger:** beat gate = scheduled-beat only (drop `is_kick or`).
6. **Intensity uses raw dynamics.** Anywhere post-AGC `energy_*`/`sample_smth` drives
   a dimmer/brightness (scenes, programs, LED), swap to ShowFrame `energy` (already
   raw-based) or a new raw loudness field `loud` (0..1 rolling-peak of fft_magnitude,
   ~250 ms EMA — Director publishes it). AGC bands remain for spectrum DISPLAY only.
7. **Drop envelope t=0 stays `last_drop_t`** but SongBrain (when locked) sets it AT the
   scheduled slam instant (§3), making the whole room's hit acoustically exact.

Regression: sim group "sync" — synthetic click track through the full stack must show
every surface's accent command issued within ±½ frame of (beat − LEAD_surface); LED
effects must fire on 100% of beats at 20/50/72 fps.

## 2. SONGBRAIN offline (Team S2 + data jobs)

Package `songbrain/` (R2's measured prototype is already there — productionize, keep
the tuned constants: 8 kHz, NFFT 512/HOP 128, per-cell peak budget 3/(0.512 s×4 bands),
64 log bands 100–3800 Hz, fanout 8, dt 2..63).

- `songbrain/fp.py, match.py, build_db.py` — as validated (R2). Params baked into the
  .npz; assert on load. Songs keyed by content hash. Stop-list + two-pass scoring.
- `songbrain/grids.py` — beat-grid truth layer: reads the 278 cached beat_this grids;
  `regrid` runs madmom DBN in the **sidecar venv** (`.venv-mm`: numpy 1.26.4,
  scipy<1.14, setuptools<81, Cython, `--no-build-isolation git+CPJKU/madmom`) writing
  `beats_dbn/downbeats_dbn` as NEW keys; octave reconciliation via cached
  `teacher_flux.npz` kick rate; emits `grid_confidence` + `bpm_octave_confidence`.
  beat_this stays the tracker for NEW songs; madmom is the fixer/referee (R3: don't
  swap wholesale — reconcile).
- `songbrain/analyze.py` — per-song JSON per R3's schema at
  `training_data/<session>/songbrain.json` (+ float16 curve npz): grid, bpm curve,
  segments (rich labels intro/build/drop/chorus/breakdown/outro + Director-vocab
  mapping), drops[] (slam-anchored, confidence-tiered, crest_t + lead), vibe features,
  palette (NAMES only, from show/palettes.py), energy/band curves. Pure function of
  (audio, grid); idempotent, incremental by source_file.
- `songbrain/vibe.py` — genre classifier: sklearn clustering (MFCC + contrast +
  bass_ratio + dynamics + vocal_frac when available + BPM octave-corrected) mapped to
  profile names {party_pop, house_melodic, dnb, dubstep_bass, big_room, tech_house,
  default}; hand-checked centroid naming; per-song override file honored.
- `songbrain/plan.py` — ShowPlan compiler (R4 rank 3): per-song seeded
  `showplan.json`: palette pick from genre family, opening look, groove-program
  casting, per-drop ceremony levels (first drop = 3) + reveal variants, moment
  placements (chorus entries, vocal entries when known, breakdown pre-dims), all
  expressed in BEAT INDICES (never seconds — DJ tempo warps).
- `songbrain/ingest.py` — one CLI: fetch → autolabel → grid/regrid → analyze → vibe →
  plan → fingerprint index. Idempotent; run after every fetch. Logs per-file failures
  (e.g. the corrupt HAARPER wav — soundfile everywhere, never `wave`).
- Drop labels for training: high-confidence slams → `labels['drop']` in auto sessions
  (provenance `teacher.drops='auto/bass-slam-v1'`, `drop_meta` sidecar); hand taps move
  to `hand_drop` (eval-only). ~570 expected labels.

## 3. SONGBRAIN live (Team S3)

- `songbrain/songlock.py` — own THREAD (never in the analyzer hop; NN already eats
  5.74 of 11.61 ms — R5), 0.25 s cadence, fed by decimating the existing capture to
  8 kHz. Three-stage: SEARCH (4 s window, coarse scale grid ±8% in BOTH families —
  varispeed resample AND key-lock dt-rescale), least-squares scale refine, TRACK (6 s,
  single scale) + **rival search every 2 s while LOCKED**. States SEARCHING/LOCKED/
  DRIFTING/LOST; thresholds V_MIN 30, ratio 4.0, confirm 2. **Continuity guard** vs
  wrong-repeat locks (reject discontinuous jumps unless ≥2.5× votes + 3 confirms;
  degrade confidence inside offline-computed self-similar repeat regions). Crossfades:
  COAST (extrapolate pos, BeatClock carries phase), never blank. Hard low-pass filter
  sweeps: hold via DRIFT grace.
- **TimelineDirector** (Director v3, still `show/director.py`): consumes SongLock +
  loaded songbrain.json/showplan.json. ShowFrame v3 additions (frozen defaults keep
  all sites valid):
  `song_id:str|None, song_title:str, timeline_conf:float, song_pos_beats:float,
  bars_to_drop:float(-1), next_event:str, next_event_beats:float(-1),
  drop_ceremony:int(0), moment:str(''), moment_t0:float, profile:str('default'),
  night_arc:float(0.5), wub:float(0), loud:float, next_beat_t:float,
  beat_lead_ok:bool, led_program:str('breathe')`.
- **Ceremony scheduler** (R4 rank 1 timeline, normative): −16 bars trench (room dim
  slide, palette lock, layer stripping) → −8 strip two → −4 convergence + booth→back
  ceiling fill + riser-follow (floored at trench level) → −1 bar room-wide unison
  blinks → −1 beat THE GASP (all surfaces dark 1 beat; gate: timeline_conf ≥ 0.9 AND
  fingerprint re-confirmed at −4 bars AND beat error < ±100 ms; abort = ease back over
  1 bar) → 0 the v2 hit with `last_drop_t` set at the scheduled slam. Ceremony levels
  3..0 from the plan, degraded by confidence/night-arc budget. Non-drop events:
  chorus entry = unison_hit + brightness lift; breakdown pre-dim 1 bar early; outro
  pre-rotates palette.
- **Genre profiles** — `show/profiles.py` dataclass exactly per R4 rank 2 (cruise_dim,
  trench_depth, motion_scale, glide_period, strobe_budget_s, strobe_max_hz,
  drop_env(hit,burst,sustain_level,tail), palette_family, color_cadence, laser_family,
  halftime, wub_follow, ceremony_cap) with the six concrete sets. **Drop envelope
  gains a SUSTAIN phase** (dnb/dubstep hold 0.75–0.8 until section end; house soft-drop
  bloom variant, no white slam). Halftime: all chase/step rates derive from the
  half-tempo for dnb/dubstep. **Wub follower**: 40–120 Hz envelope + LFO-rate estimate
  published as `wub`, driving ceiling brightness/mover dimmer/laser size during
  dubstep drop sustain.
- **Variety engine** (R4 rank 3): session ring buffers (palette no-repeat-within-3,
  reveal-variant cycling, adjacent-song plan divergence), novelty budget (canopy
  ≤1/15 min, gasp ≤1/song, floor solo ≤2/h, ceremony-3 ≤4/h), night-arc governor
  scaling cruise/strobe/rarity ±.
- **Moments**: `moment` field one-shots per R4 (room_wave, unison_hit, spotlight,
  call_response, heartbeat, laser_statement) — layered over looks, phrase-quantized.

## 4. LED ceiling (Team S4) — R6 normative

`effects/programs/` package: `LedProgram` base (mover machinery ported 1:1 — duck-typed
frame, counter edges, Director-less fallback, integrated phases, wall-clock strobe
gates ≤10 Hz), 10 programs: breathe, embers, depth_wave, row_tide, beat_bloom,
starfield, charge, shockwave, afterglow_embers, strobe_wall (+LED_PROFILES parameter
table keyed by `frame.profile`). Host `effects/led_show.py` = `LedShow(Effect)`
name **"show"**, 72 fps, one `set_pixels`, 200 ms crossfades (hard cut into
shockwave/charge), palette LUTs memoized with 400 ms palette melts. Spatial:
`CEILING_DEPTH` config (booth_at_strip0 flag + row_flip list; verify with the
front_back cascade test on the rig). Director Look table gains `leds` rings +
`led_phrases`; `DEFAULT_EFFECT="show"`; auto_pilot + all 13 effects remain manual
options (A key untouched); EffectRunner's `name=='auto_pilot'` gate removed
(duck-typed `set_show_frame`). White reserved for drop hits + final-bar blinks;
no `freq_to_hue` in programs. wled_builtin unchanged (documented opt-out) BUT
ceremonies refuse to schedule a gasp while wled_builtin is active (R4 risk).

## 5. Choreography v3 surfaces (Team S5) — extends CHOREOGRAPHY.md (v2 stays the base)

- Mover/laser programs + triangle consume: profile (motion_scale, strobe budgets,
  halftime clocks), ceremony fields (trench dim scaling, convergence pose at −4 bars,
  gasp dark), sustain drop phase, wub follower, moments.
- New palettes (R4 rank 5): candy, aurora, ember, toxic, voltage — bound to real
  wheel slots; laser 2-seg pairings flagged unverified-until-bench.
- Soft-drop variant (house): bloom + canopy GLIDE, no white slam, no strobe.
- Strobe budgets per song enforced in one place (Director publishes remaining budget;
  fixture caps stay structural).

## 6. Training (Team S6) — before any retrain

1. Fix salience floor: autolabel.py clip → [0.05, 1.0] (or median-norm); make
   train_model.py `pos_weights` and dataset truth-set (`s >= 0.5`) CONSISTENT with the
   chosen floor (R5 — today they disagree on 77% of kick labels).
2. `beatnet/dataset.py make_drop_target` → anticipatory slam-anchored window: ramp
   0→1 over [slam−4 s, slam−1 s], plateau to +2 s, decay by +4 s.
3. Retrain (CPU ~25 min at the overnight.bat settings), thresholds recalibrated,
   NN_DROP_THRESHOLD stays None until eval_drops (rewritten against auto slam labels,
   hand taps as sanity set) beats the heuristic on held-out songs; then enable.
4. Correct TRAINING.md's stale scoreboard (real numbers: flux 0.35/0.44, NN 0.77/0.76).

### 6.3 — DONE 2026-08-18: the drop head is live

`eval_drops.py` is now **eval_drops-v2** (truth = `songbrain.json` high-confidence
slams, split-aware on the checkpoint's `val_sessions`, both detectors, FP/min,
paired-bootstrap CI, writes `logs/eval_drops_v2.json`), and the head cleared it on
34 held-out songs / 124.1 min / 101 slams:

| detector | P | R | F1 | FP/min | med latency |
|---|---|---|---|---|---|
| heuristic (was shipping) | 0.500 | 0.218 | 0.303 | 0.18 | +0.57 s |
| **NN 0.99/16 s + attack ≥4 dB (shipped)** | **0.720** | **0.356** | **0.477** | **0.11** | +0.83 s |

ΔF1 +0.173, 95% CI [+0.011, +0.325], P(Δ>0) 0.979; ΔFP/min −0.064. Config:
`NN_DROP_THRESHOLD = 0.99`, `NN_DROP_REFRACTORY_S = 16.0`,
`NN_DROP_ARC_THRESHOLD = 0.995`, `NN_DROP_ATTACK_DB = 4.0`,
`STRUCT_DROP_ATTACK_DB = 6.0`.

Three shape changes go with it:

- **One drop bus, one owner.** While the head is armed `soundserver` does not
  publish the heuristic's slam. OR-ing them was measured and is strictly worse
  (0.31 vs 0.11 FP/min) — `drop_prob` sits near 0.28 everywhere, so the two
  detectors are correlated, not independent. The heuristic + its attack gate is
  the fallback path, one config line away.
- **Attack-normalized confirm** (`structure.AttackGate`) in front of both: a
  causal low-band jump measured against a 2.5 s trailing baseline, confirmed
  0.5 s later. It is what a loudness threshold cannot be, because 84% of the
  false fires are real energy events at the wrong moment.
- **Graduated response** in the Director: a reactive drop below
  `NN_DROP_ARC_THRESHOLD` is a SOFT impact — hit + burst + tail, no plateau, and
  `_update_sustain` may not promote it. Held out, the ≥0.995 band is 0.77
  precise and the band below it 0.67, so only the top band may start a 48-bar
  sustain. A drop carrying NO head confidence (heuristic, manual) is unchanged:
  that is the v2/v3 fallback identity, asserted by test_timeline group 16.

The retired `breakdown → drop` branch: 2.2% state occupancy, ZERO fires across
130 min of held-out audio. Every live fire came through `build → drop`.

## 7. Data jobs (background, tonight, in order)

J1 autolabel the new party corpus (fetch already running; ~37+ files × ~3.2 min demucs)
→ J2 sidecar venv + madmom re-grid full library (~1–1.5 h, workers) → J3 analyze +
vibe + plans + drop labels + fingerprint DB (~10 min) → J4 retrain + calibrate
(~30 min) → J5 evals (eval_engines subset, eval_drops-v2, eval_show). Each job logs to
logs/ and is restartable. RAM guard: ≤4 workers for demucs-class jobs (15.4 GiB total).

## 8. Evals & gates (Team S7)

- `eval_show.py` — NEW: drive the real Director + surface render paths from an
  analyzed song's timeline (simulated lock) and score: drop-hit timing error (target
  |median| ≤ 30 ms known / ≤ 120 ms unknown), gasp presence, % look changes on
  section boundaries, palette-section coherence, variety metrics (program entropy,
  repeat distance), strobe-budget compliance. Runs on 10+ songs across genres,
  prints a scoreboard. This is the "does it feel pro" number.
- Sim additions: group "sync" (§1), group "ceiling realism" (R6's list: palette hull
  compliance, depth ordering, fps invariance, ≤10 Hz, no-black-while-loud), group
  "timeline" (ceremony state machine: gates, aborts, budget depletion, confidence
  degradation → v2 fallback equivalence: with timeline_conf=0 the system must render
  byte-identical to v2 across the standard timeline).
- Safety invariants UNCHANGED and re-asserted (laser gates, strobe caps, mover pins).
- Adversarial review wave before the morning report.

## 9. Team assignments

| Team | Owns | Annex |
|---|---|---|
| S1 sync | soundserver.py (runner/effects glue), effects/* retrofit, show/director.py (grid publish), config | R1 |
| S2 songbrain-offline | songbrain/*, scripts (sidecar bootstrap), .gitignore (index/curves) | R2, R3 |
| S3 songbrain-live | show/director.py v3, show/profiles.py, songlock integration in soundserver | R2, R4 |
| S4 LED | effects/programs/, effects/led_show.py, Look rings, dashboard EFFECT_INFO line | R6 |
| S5 surfaces | dmx/mover_programs.py, dmx/laser.py, effects/triangle.py, show/palettes.py | R4, CHOREOGRAPHY |
| S6 training | autolabel.py, beatnet/dataset.py, train_model.py, TRAINING.md | R3, R5 |
| S7 gates | tests/test_show_sim.py, eval_show.py, docs | all |
| S8 dashboard | index.html (NOW PLAYING strip: song, conf, next-event countdown, ceremony, profile) | R2, R4 |

Shared-file rule: show/director.py is touched by S1 then S3 (sequenced); config.py
additions land per-team in clearly-marked blocks, integration gate reconciles.
Model policy: creative teams (S4 programs' looks, S5) = fable; engineering = opus;
gates = fable high-effort.
