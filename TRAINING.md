# BeatNet — train your own kick/hat extractor

The live beat engine is a small causal TCN ("the student") that runs every
~11.6 ms inside `soundserver.py`. It is trained by **distillation from offline
teachers** — not from hand-tapping (we tried; human timing noise capped F1 at
~0.3 no matter how much data was tapped).

```
audio files / recorded sessions
        │  python autolabel.py
        ▼
demucs (drum stem)  ──►  sample-accurate kick/hat labels
beat_this           ──►  beat + downbeat grid (stored per session)
        │
        ▼
training_data/  ──►  python train_model.py  ──►  models/beatnet.pt
        │
        ▼
python eval_engines.py     # causal A/B: NN vs spectral flux, same labels
        │                  # NN won 2/2 on 2026-06-10 → BEAT_ENGINE = "nn"
        ▼
python soundserver.py
```

Current scoreboard — 28 held-out songs, causal, ±50 ms, vs teacher labels
(`logs/3_ab.log`, independently reproduced by R5):

| engine | kick P/R/F1 | hat P/R/F1 |
|---|---|---|
| spectral flux | 0.21 / 0.98 / **0.35** | 0.28 / 0.97 / **0.44** |
| **BeatNet TCN** | 0.68 / 0.88 / **0.77** | 0.65 / 0.91 / **0.76** |

> This table used to claim flux 0.84/0.74 and NN 0.85/0.92. Those numbers were
> never measured — R5 re-ran `eval_engines.py` and reproduced the logged
> 0.35/0.44 and 0.77/0.76 exactly. The NN still wins 2/2, by much more than the
> old table implied, and hat detection is **not** near-solved at 0.92.
>
> These are **pre-v3** numbers, measured against the old truth set (salient
> onsets only, every sub-salient onset scored as a false positive). The v3
> retrain changes the scoring semantics — see *Salience semantics* below — so
> the first v3 numbers are a new baseline, not a delta on this one.

The drop head's advertised 0.56 F1 was scored **in-sample over 15 labels** (the
trainer logged the warning itself). Treat drop quality as UNMEASURED.

## 1. Get training data — `python autolabel.py`

No tapping needed. Any audio becomes training data:

```
python autolabel.py D:\path\to\music\folder     # batch a folder of mp3/wav/flac
python autolabel.py song.mp3 other.wav          # specific files
python autolabel.py --sessions                  # label collector recordings
```

- **~3.2 min of CPU per song** (htdemucs runs at 1.16x realtime on this box —
  R5 measured it; the old "20–40 s" claim was wrong by ~5x). A full-library
  re-pass is ~15 h. Batch it, don't babysit it.
- Each file becomes an auto-session: full-mix audio + drum-stem-derived
  kick/hat labels + a beat_this beat/downbeat grid. Idempotent — re-runs skip
  files already labeled.
- **No music files on disk?** Record them: run `python collector.py`, hit
  Record, play music, hit Stop — no tapping required — then
  `python autolabel.py --sessions`.
- Labels are *acoustic* (every true kick-drum hit, including off-beat ones)
  and **salience-weighted** — see the next section. Pulse selection is the
  BeatClock's job at runtime.
- The stem flux curves are cached per session as `teacher_flux.npz`, which is
  what makes `--resalience` (below) a seconds-per-library operation.

Passes over an already-labeled library, cheapest first:

| flag | cost | what it recomputes |
|---|---|---|
| `--resalience` | ~ms/song | `label_strengths` only, from the cached stem flux. **The v3 way to change `SALIENCE_FLOOR`.** No demucs, no audio decode. |
| `--rescore` | ~3 s/song | mix-proxy salience for sessions that have none. The trainer **ignores** proxy salience (measured too noisy: val F1 0.59 vs 0.77). |
| `--relabel` | ~3.2 min/song | full demucs re-pass: new onsets, new salience, new flux cache. Resumable. |

`--resalience` needs `teacher_flux.npz`, which the 278 stem-labeled sessions
all have; the 16 hand-recorded ones do not and are skipped with a message
(they carry no stem salience for the trainer to read either — the only way to
give one real salience is `--relabel` on that session).

More variety (genres/tempos/production styles) beats more minutes of one style.

## 1b. Salience semantics — one definition, three files

R5 found the pipeline disagreeing with itself on **77% of kick labels**, which
was a standing precision tax on every metric in the project. The v3 rule, with
all four knobs in the `TEAM S6` block of `config.py`:

```
strength = clip(peak_flux / P95_flux, SALIENCE_FLOOR, 1.0)      # autolabel.py

POSITIVE   strength >= SALIENCE_FLOOR      (0.05)  -> trains; the strength IS
                                                     the BCE target amplitude,
                                                     and counts in pos_weights
SCOREABLE  strength >= SALIENCE_TRUTH_MIN  (0.50)  -> counts in the F1 truth set
DON'T CARE  0.05 <= strength < 0.50                -> trained, never scored
```

**Why the floor moved 0.25 -> 0.05.** The old floor pinned 65.5% of kick and
56.4% of hat labels *exactly* at 0.25 — two thirds of the library had its
gradation flattened into a plateau, which is the opposite of what a
salience-weighted target is for. Nothing is dropped at either floor; a lower
floor simply restores the continuum. (Measured on the first two resalienced
sessions: kick median strength 0.25 -> 0.15 and 0.25 -> 0.076, with the
`>= 0.5` population bit-identical, because a clip only ever moves the bottom.)

**Why "positive" is the floor, not 0.5.** `pos_weights()` used to count
positives as `target > 0.5`, so ~77% of kick labels sat in the BCE target but
not in the imbalance count. The ratio was overstated ~4x: the Jun-12 run
trained at `pos_weight=[29.5 22.5 16.1]` against `[4.5 3.3 19.9]` the run
before, scored "Best mean F1 (thr 0.5) = 0.293", and was only rescued by
calibrating every threshold to 0.9 — a fragile operating point that would not
survive any front-end change. Counting every teacher onset as a positive puts
it back around 4–6. Salience is a **weight, not a gate**.

**Why the truth set did NOT move to the floor.** The obvious symmetric fix is
to score against every onset too, but that is wrong for a light show: the
threshold calibrator maximizes F1 on the truth set, so a truth set full of
ghost notes drags the runtime threshold down until the lights fire on
everything and the room stops punching. Instead the eval keeps its
"hits that deserve light" truth set and adds a **don't-care band**: a
prediction that lands within tolerance of a real-but-sub-salient teacher onset
is discarded — neither TP nor FP (`f_measure(..., ignore=...)` in
`beatnet/dataset.py`). The model is not wrong there; it is simply below the
show's commit level. This removes the precision tax without moving the
operating point.

Consequence for anyone reading a scoreboard: **recall is comparable across the
v3 boundary (same truth set), precision is not** (false positives that were
really teacher onsets no longer count). The checkpoint records what it was
trained under in `ckpt["label_semantics"]`. `eval_engines.py` still hardcodes
its own `>= 0.5` truth filter with no ignore band; until it adopts
`cfg.SALIENCE_TRUTH_MIN` and passes an ignore list, its precision column stays
on the old, pessimistic convention.

## 2. Train — `python train_model.py`

```
python train_model.py --epochs 60 --channels 64 --blocks 6 --val-split 0.1
```

On large libraries each epoch trains on one random ~30 s crop per song
(`--crop-s`, 0 = whole songs) with a cosine learning-rate decay — fast epochs,
better regularization, and no LR-bounce plateau.

- Trains on auto-sessions by default when any exist (`--sources all|hand|auto`
  to override). Hand-tapped sessions are excluded from kick/hat training —
  their timing noise is what broke the first attempt.
- Whole songs are held out for validation; their ids are stored in the
  checkpoint so the engine A/B never scores on training data.
- Per-class loss masking, gain/EQ/noise augmentation, and validation-calibrated
  thresholds are applied automatically; thresholds are baked into the
  checkpoint (config `NN_*_THRESHOLD = None` inherits them).
- The run prints `salient kicks / salient hats / sub-salient (trained, not
  scored)` and a `pos_weight` line. **Sanity check the pos_weight**: it should
  land around 4–6 per onset class. If it is in the twenties, something has
  re-broken the positive definition (see *Salience semantics*), and the run
  will only be rescuable by calibrating thresholds to 0.9.
- `--force-drop-head` is required to train a drop head below
  `cfg.DROP_HEAD_MIN_LABELS` labels; otherwise the head is refused and
  kick/hat training continues without it.

## 3. Decide the engine — `python eval_engines.py`

Streams the held-out songs through both engines exactly as soundserver runs
them (causal, frame by frame) and scores both against the teacher labels.
**Re-run after every retrain**; keep `BEAT_ENGINE = "nn"` only while the NN
wins. The dashboard's `NN K/H` row shows live shadow probabilities either way.

## 4. The drop head — slam-anchored and anticipatory (v3)

Drop labels no longer come from hand-tapping. SongBrain's offline detector
finds the objective **bass-slam instant** at a downbeat and writes it into
`labels["drop"]` of the matching auto session with provenance
`teacher.drops = "auto/bass-slam-v1"` (~570 expected, vs 15 hand taps). The
15 hand taps move to a separate `hand_drop` key and become an **eval-only
sanity set**: R3 measured their slam-offset spread at sd 3.83 s, with three
taps collapsing onto one slam and one landing *after* it. `hand_drop` is not
inside `labels`, so the trainer cannot see it — by construction, not by a flag.

- Writing frames into `labels["drop"]` is all that is required: it flips
  `labeled_classes` and the per-class loss mask on by itself (R3 verified the
  flow end to end; no code change was needed in `library.py`/`dataset.py`).
- **The target window is anticipatory.** Slam-anchored labels fed to the old
  crest-shaped window would put the entire positive region at and after the
  slam — training the head to fire late, which is the whole complaint v3
  exists to fix. The v3 window (`make_drop_target`, edges in `config.py`):

  ```
  0 --ramp--> 1 ------plateau------ 1 --fall--> 0
  |           |                     |           |
  slam-4 s   slam-1 s            slam+2 s    slam+4 s
  ```

  The head is therefore already confident through the final bar of the build,
  which is what lets the Director pre-arm the ceremony instead of reacting.
  The ±4 s match tolerance and 6 s peak-pick refractory are unchanged and
  still valid: the whole window sits inside the tolerance.
- **Trust gate is now a refusal, not a warning.** Below
  `cfg.DROP_HEAD_MIN_LABELS` (100) the trainer **refuses** to enable the head
  and trains kick/hat only; `--force-drop-head` overrides for deliberate
  experiments. The old behaviour merely warned — and the warned-about
  checkpoint shipped, advertising an in-sample 0.56.
- The trainer logs drop-label provenance counts every run, e.g.
  `drop-label provenance: auto/bass-slam-v1=573` plus the number of
  `hand_drop` taps held out.
- `NN_DROP_THRESHOLD` **is `0.99` as of 2026-08-18** — it stayed `None`
  (probe-only) until `eval_drops` beat the heuristic on held-out songs, and
  now it has. See §4c.

## 4c. The drop head went live — 2026-08-18

`eval_drops.py` was rewritten as **eval_drops-v2** first, because the old
harness could not have gated anything: it scored against the operator's hand
taps, which mark the RISER CREST, not the slam. That is where "P 0.18 / R 0.33,
firing 3–10 s late" came from. Against the objective bass slam
(`songbrain.json` `drops[]`, `confidence == "high"`) the shipping heuristic
fires at **+0.57 s**, and it is the SLAM that arrives late — a library-wide
median 2.4 s after the crest.

v2 splits on the checkpoint's own `val_sessions` and refuses to print a blended
number. On the 34 held-out songs that carry high-confidence slams
(124.1 min, 101 slams, match window [slam−4 s, slam+10 s]):

| detector | P | R | F1 | FP/min | median latency |
|---|---|---|---|---|---|
| heuristic (the old shipping detector) | 0.500 | 0.218 | 0.303 | 0.18 | +0.57 s |
| heuristic + attack gate ≥ 6 dB | 0.611 | 0.218 | 0.321 | 0.11 | +1.11 s |
| **NN 0.99 / 16 s + attack ≥ 4 dB (SHIPPED)** | **0.720** | **0.356** | **0.477** | **0.11** | +0.83 s |
| union of both on one bus (REJECTED) | 0.558 | 0.475 | 0.513 | 0.31 | +0.87 s |

Paired bootstrap over songs, shipped vs heuristic: **ΔF1 +0.173, 95% CI
[+0.011, +0.325], P(Δ>0) 0.979**, ΔFP/min **−0.064**.

Three things that are easy to get wrong and are settled here:

1. **The checkpoint's calibrated `drop: 0.9` is far too low for live use** —
   0.93 false fires per minute, five times the heuristic's rate. F1 peaks near
   0.93 but F1 is the wrong objective: a false fire costs a bogus sustained arc
   of up to 90 s. The operating point is chosen on precision and FP/min.
2. **The head OWNS the drop bus while it is armed.** OR-ing it with the
   heuristic triples false fires (0.31 vs 0.11 FP/min) because `drop_prob`
   averages ~0.28 everywhere — the two detectors are correlated, not
   independent evidence. The heuristic is the FALLBACK: what runs when no head
   is loaded or `NN_DROP_THRESHOLD` goes back to `None`.
3. **The head does not anticipate.** At 0.99 the fire lands +0.33 s after the
   slam (+0.83 s with the attack interlock's confirm window) — punctual, not
   early, despite a 7 s receptive field and an anticipatory target. Known songs
   remain the only path to real anticipation.

**After any retrain, re-run `python eval_drops.py`.** A retrain invalidates
every number above; the threshold has to be re-earned, not inherited.

## 4b. The v3 retrain flow — `scripts\retrain_v3.bat`

```
scripts\retrain_v3.bat          REM 8-song A/B subset (default)
scripts\retrain_v3.bat 16       REM wider A/B
scripts\retrain_v3.bat 0        REM every held-out song (~3 h)
```

Three stages, each logging to `logs\`:

1. `autolabel.py --resalience` -> `logs\v3_1_resalience.log`. Re-clips every
   auto session's strengths to the current `SALIENCE_FLOOR` from the cached
   stem flux. Seconds, not the ~15 h a `--relabel` re-pass costs. Idempotent:
   sessions already at the floor are skipped (`teacher.salience_floor`
   records it).
2. `train_model.py --epochs 60 --channels 64 --blocks 6 --val-split 0.1`
   -> `logs\v3_2_train.log`. The settings `overnight.bat` proved; ~25 min CPU.
3. `scripts\eval_subset.py` + `eval_engines.py --data-dir logs\ab_subset`
   -> `logs\v3_3_ab.log`. `eval_engines` has no `--limit`, so the subset
   script hands it a directory of junctions to the first N held-out sessions
   (no data copied). A full pass is ~3 h; the subset is ~1 min a song.

Order matters: resalience must land **before** training, or the retrain
optimizes the old flattened targets.

**Do not** redirect these logs through `timeout` or a pipe and then kill the
run — `autolabel.py`, `train_model.py` and `eval_engines.py` all call
`sys.stdout.reconfigure()`, which re-enables block buffering; `python -u` does
not defeat it and a killed run loses 100% of its output (R5 lost a full
eval pass that way).

## 4c. The madmom sidecar venv (`.venv-mm`)

The beat grids the whole show rests on are **octave-wrong on ~16% of the
library** — 45 of 278 cached grids sit below 100 BPM in a party/EDM library,
and madmom confirms exact 2.00x half-time errors concentrated in the
drop-heavy bass music. Root cause is one argument: `autolabel.py` constructs
`Audio2Beats(..., dbn=False)` because beat_this's DBN post-processor imports
madmom, which was believed uninstallable.

It is installable, just not in the main venv: madmom's C extensions need
numpy<2 while the main venv is on numpy 2.4.5 for torch 2.12/librosa 1.0. It
therefore lives in its **own interpreter**, built by
`python scripts/setup_madmom_sidecar.py` (`--check` to verify, `--force` to
rebuild) and driven over a subprocess boundary by `songbrain/grids.py`.

Every pin is load-bearing (`numpy==1.26.4`, `scipy<1.14`, `setuptools<81`,
`Cython`, `--no-build-isolation`, git master rather than the PyPI 0.16.1 which
dies on py3.12). Nothing in the main venv imports madmom, and a casual
`pip install -U` inside `.venv-mm` will break it. madmom is the **referee, not
the replacement**: beat_this stays the tracker for new songs and the two are
reconciled (R3 found madmom worse on some clean tracks), with the result
written to NEW `beats_dbn`/`downbeats_dbn` keys so the original grid survives
for A/B.

Grid quality is not a salience question, but it is a *training* one: a
half-time grid is a perfectly regular grid at the wrong tempo, invisible to
any consistency metric, and it poisons every bar-relative label built on it.

## Pipeline tooling map

| Command | Role |
|---|---|
| `python fetch_songs.py songs.txt` | song list → download (spotDL) → auto-label |
| `python autolabel.py <paths>` | teacher labeling (demucs + beat_this) |
| `python autolabel.py --resalience` | re-clip label strengths from cached flux |
| `python train_model.py` | train the causal TCN student |
| `scripts\retrain_v3.bat` | resalience → retrain → engine A/B subset |
| `python eval_engines.py` | flux-vs-NN A/B on held-out songs |
| `python scripts/eval_subset.py` | build a small held-out dir for the A/B |
| `python eval_clock.py` | BeatClock **phase** regression vs labels |
| `python eval_drops.py` | drop detection vs `hand_drop` sanity taps |
| `python scripts/setup_madmom_sidecar.py` | build/verify the `.venv-mm` referee |
| `python collector.py` | record audio; tap drops/strobes; overdub |
| `python soundserver.py` | the live server (port 8765) |

`eval_clock.py`'s **BPM column is not trustworthy** — its "truth" is
`60/median(inter-kick interval)` under a four-on-the-floor assumption, which
teacher labels (every off-beat and ghost kick) violate: on auto sessions it
produced 207–246 BPM. Use the phase column, where the BeatClock beats aubio
43 ms to 163 ms.

The single most important invariant is unchanged: **`beatnet/features.py` is
the only place audio becomes model input** — collector, teachers, trainer and
live inference all share it. Changing FFT geometry there means relabeling and
retraining.
