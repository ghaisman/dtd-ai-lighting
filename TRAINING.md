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

Current scoreboard (held-out songs, causal, ±50 ms, vs teacher labels):

| engine | kick F1 | hat F1 |
|---|---|---|
| spectral flux | 0.84 | 0.74 |
| **BeatNet TCN** | **0.85** | **0.92** |

## 1. Get training data — `python autolabel.py`

No tapping needed. Any audio becomes training data:

```
python autolabel.py D:\path\to\music\folder     # batch a folder of mp3/wav/flac
python autolabel.py song.mp3 other.wav          # specific files
python autolabel.py --sessions                  # label collector recordings
```

- ~20–40 s of CPU per song (htdemucs separation); batch it, don't babysit it.
- Each file becomes an auto-session: full-mix audio + drum-stem-derived
  kick/hat labels + a beat_this beat/downbeat grid. Idempotent — re-runs skip
  files already labeled.
- **No music files on disk?** Record them: run `python collector.py`, hit
  Record, play music, hit Stop — no tapping required — then
  `python autolabel.py --sessions`.
- Labels are *acoustic* (every true kick-drum hit, including off-beat ones)
  and **salience-weighted**: a slammed kick trains toward probability 1.0, a
  ghost note toward ~0.3. The runtime threshold then naturally selects the
  hits that deserve light. Pulse selection is the BeatClock's job at runtime.
- `python autolabel.py --rescore` — fast pass (no demucs) that adds mix-proxy
  salience to already-labeled sessions after teacher upgrades.
  `--relabel` is the slow, exact version (full demucs re-pass, ~4 min/song);
  new songs always get true stem salience automatically.

More variety (genres/tempos/production styles) beats more minutes of one style.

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

## 3. Decide the engine — `python eval_engines.py`

Streams the held-out songs through both engines exactly as soundserver runs
them (causal, frame by frame) and scores both against the teacher labels.
**Re-run after every retrain**; keep `BEAT_ENGINE = "nn"` only while the NN
wins. The dashboard's `NN K/H` row shows live shadow probabilities either way.

## 4. What hand-tapping is still for: the drop head

The collector (`python collector.py`, port 8770) is no longer the kick/hat
data source. Its job now is **drops** (ENTER), the only training signal for
the model's drop head:

- The trainer **auto-enables the drop head** whenever drop labels exist
  (`--no-drop-head` to disable). It's a long-context branch (~7 s receptive
  field) on the same trunk; kick/hat training is unaffected, and hand
  sessions join training for the drop class only (their tapped kick/hat
  stay masked).
- Drop labels mark the riser crest; targets are a trapezoid zone from the
  label through +3 s, scored at ±4 s tolerance.
- **Trust threshold**: under ~100 labels the head trains but isn't reliable —
  the trainer warns. Its probability shows on the dashboard (`NN K/H/D`)
  either way; it only *fires* `is_drop` once you set `NN_DROP_THRESHOLD`
  in config.py (None = probe-only, the heuristic stays in charge).
- Label fast via overdub: scrub to the drop, press Enter (~30–60 s/song).

## Pipeline tooling map

| Command | Role |
|---|---|
| `python fetch_songs.py songs.txt` | song list → download (spotDL) → auto-label |
| `python autolabel.py <paths>` | teacher labeling (demucs + beat_this) |
| `python train_model.py` | train the causal TCN student |
| `python eval_engines.py` | flux-vs-NN A/B on held-out songs |
| `python eval_clock.py` | BeatClock BPM/phase regression vs labels |
| `python collector.py` | record audio; tap drops/strobes; overdub |
| `python soundserver.py` | the live server (port 8765) |

The single most important invariant is unchanged: **`beatnet/features.py` is
the only place audio becomes model input** — collector, teachers, trainer and
live inference all share it. Changing FFT geometry there means relabeling and
retraining.
