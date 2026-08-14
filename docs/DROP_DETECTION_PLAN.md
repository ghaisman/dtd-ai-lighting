# DROP DETECTION — live overfiring on UNKNOWN songs

**Status:** research / plan only. No production code was changed.
**Date:** 2026-08-14
**Scope:** the reactive drop detector used when SongBrain has no lock. Known songs
fire off the compiled timeline and are exact; nothing here touches that path.

---

## 0. TL;DR

1. **The "fires 3–10 s late" belief is wrong, and it has been steering the work.**
   R5 measured lateness against the 15 hand taps, which mark the **riser crest**.
   Against the objective **bass slam** the shipping heuristic fires at
   **median +0.57 s** on held-out songs. The lateness people feel is not detector
   lag — it is that the slam itself arrives a median of **2.4 s** (library-wide,
   n=946) after the crest, and the heuristic has no anticipation at all.

2. **The real held-out numbers are much worse than R5's, in a different way.**
   Replayed over the 36 songs the checkpoint held out (130.6 min, 101
   high-confidence slams): heuristic **P 0.468 / R 0.218 / F1 0.297**, **0.19
   false fires per minute**. It misses 78% of drops and still manufactures about
   one false fire per song.

3. **A causal loud gate does work, but not the one that was being pursued.** The
   whole-song percentile the previous attempt measured has a *causal
   rolling-percentile* analogue — and that analogue **fails on held-out data**
   (it looked excellent in-sample: P 0.80 on the cached 12, P 0.53 held-out, and
   it costs recall). The **attack-normalized** gate (causal low-band dB jump over
   a trailing 2.5 s baseline, ≥6 dB, confirmed 0.5 s later) removes **9 of 25
   false fires at zero true-positive cost**: P 0.468 → **0.579**, FP/min 0.19 →
   **0.12**, recall unchanged.

4. **The retrained NN drop head already beats the heuristic on held-out songs, by
   a lot, and it is fully wired — only `NN_DROP_THRESHOLD = None` holds it back.**
   At **thr 0.99 / refractory 16 s**: **P 0.704 / R 0.376 / F1 0.490** at **0.12
   FP/min**. That is strictly better than the heuristic on *all three* axes
   — more precise, 1.7× the recall, and **36% fewer false fires**. Paired
   bootstrap over the 36 songs: ΔF1 = **+0.194, 95% CI [+0.039, +0.334],
   P(Δ>0) = 0.994**.

5. **Recommendation:** ship the NN head at 0.99/16 s behind an attack-normalized
   loud gate and a graduated response (below 0.995 → soft impact, not a full
   sustained arc), gated by a rewritten `eval_drops.py` v2. Keep the heuristic as
   the fallback with the attack gate applied — that is a 30-minute change worth
   +0.07 precision on its own.

---

## 1. DIAGNOSIS

### 1.1 How the truth set was built

Free ground truth already exists. `training_data/*/songbrain.json` carries
`drops[]` from the offline bass-slam detector (`songbrain/analyze.py`,
R3-calibrated): **386 artifacts, 1318 slams — 946 high / 283 medium / 89 low**.
The 946 high-confidence slams are the training labels and the eval truth here.
Hand taps are excluded (R3 measured sd 3.83 s, three taps per drop, one negative
offset — they cannot define timing).

Matching window used throughout: a fire counts for a slam if it lands in
**[slam − 4 s, slam + 10 s]**, greedy nearest. The asymmetry is deliberate: the
detector is allowed to anticipate up to a bar, and a fire inside the drop's first
phrase is still "that drop".

Two evaluation sets, and the difference between them is the whole story:

| set | songs | audio | slams | relation to the checkpoint |
|---|---|---|---|---|
| `logs/eval_cache/*.npz` | 12 | 43.8 min | 25 | **11 of 12 are in the TRAIN split** |
| checkpoint `val_sessions` | 36 | 130.6 min | 101 | genuinely held out |

> **`logs/eval_cache` is not a valid gate set for the NN.** Eleven of its twelve
> songs were trained on. Every NN number measured there is in-sample and inflated
> — on the cache the head scores F1 0.76; held out it scores 0.49. The cache is
> still the right tool for *heuristic* work (the heuristic has no training set)
> and for causal-feature prototyping, which is what it was used for below.

**Replay fidelity.** `structure.py` was replayed offline by reconstructing
`raw_low` / `raw_high` / `rms` from the same 16-band log-spaced FFT the analyzer
builds (`BAND_EDGES = logspace(40, 20000, 17)`, 4096-pt Hann, hop 512), with
onsets from the checkpoint's own kick/hat heads. Fire times are **bit-identical**
to the cached `is_drop` on the validation songs, e.g.
`cached=[36.5, 89.9, 97.9, 134.5]` vs `replay=[36.5, 89.9, 97.9, 134.5]`. The
offline `drop_prob` also tracks the live cached `drop_prob` at **r = 0.95–0.99**
(live runs ~0.01–0.03 higher because of the analyzer's `nn_gain` peak
normalization — see §5 risks).

### 1.2 Heuristic scoreboard, held-out (36 songs, 101 slams)

| detector | fires | TP | FP | FN | P | R | F1 | FP/min | median latency |
|---|---|---|---|---|---|---|---|---|---|
| heuristic (shipping) | 47 | 22 | 25 | 79 | 0.468 | 0.218 | 0.297 | 0.19 | **+0.57 s** |

For contrast, the same heuristic on the 12 cached songs scores P 0.435 / R 0.400.
**Recall halves on unseen material** (0.400 → 0.218). The overfiring complaint and
the missing-drops problem are the same problem: the tracker only recognises one
narrow arrangement shape.

R5's published P 0.18 / R 0.33 was measured against the 15 hand taps and is not
comparable to either column; it should be retired from the scoreboard.

### 1.3 Where the late-firing belief came from

Library-wide over the 946 high-confidence slams, `crest_t → t` lead:
**median 2.39 s, mean 3.12 s, p25 0.68 s, p75 5.29 s, p90 7.10 s**.

The heuristic fires at slam +0.57 s ⇒ **crest +3.0 s**, which is exactly R5's
"3–10 s late". Both observations are true; they measure different anchors. The
actionable version: **the detector is on time for the slam and has no
anticipation.** Anticipation is a separate capability, and §1.6 shows the current
NN head does not provide it either.

### 1.4 False-fire taxonomy (25 held-out FPs)

Classified by causal low-band attack at the fire, the tracker's own section state
in the preceding 2 s, and distance to the nearest real slam:

| class | count | share |
|---|---|---|
| **loudness-step far from any drop** (≥3 dB low-band jump, >20 s from any slam) | 12 | 48% |
| **loudness-step near a real drop** (≥3 dB jump within 20 s of a slam — right neighbourhood, wrong instant) | 9 | 36% |
| **build-crest, no real slam** (<3 dB jump; the riser resolved into nothing) | 4 | 16% |
| **breakdown-exit** | **0** | 0% |

Section occupancy over the same 36 songs: **steady 87.4%, build 10.4%,
breakdown 2.2%, drop 0.0%.**

Three consequences:

- **The breakdown→drop branch is dead code in practice.** `STRUCT_BREAKDOWN_RATIO
  = 0.45` requires the 0.5 s loudness EMA to fall below 45% of the 8 s EMA *and*
  onset rate < 0.02 for 1.5 s. That state holds 2.2% of the time and produced
  **zero** fires across 36 songs. Do not spend effort tuning it; every live fire
  comes through `build → drop`.
- **84% of false fires are real energy events at the wrong moment**, not
  hallucinations. So a loudness gate cannot be the whole fix — the errors are
  loud. What separates them is the *shape* of the loudness change (§1.5) and the
  *musical* context (§1.6).
- **The 16% build-crest group is partly a feature.** On the cached set, widening
  the early tolerance from 4 s to 5 s converts 2 of 13 "false" fires into true
  positives (P 0.435 → 0.522, R 0.400 → 0.480): they were anticipating the real
  slam by 4.2 s and 4.7 s. Whatever ships should not punish early fires inside
  one bar.

### 1.5 Causal loud-gate variants — which one separates

The previous attempt's stopping point was that `songbrain/analyze.py`'s
`absolute_ok` gate uses `low_loud = percentile(low_db, 75)` over the **whole
song**, which cannot exist live. Three causal replacements were tested as
post-filters on the heuristic's fires. All operate on the causal low-band level
`low_db = 10·log10(Σ raw_bands[0:3])`, which is pre-AGC and already computed
every frame.

**Held-out (36 songs) — the number that counts:**

| gate | FPs killed | TPs killed | P | R | FP/min |
|---|---|---|---|---|---|
| (none) | 0 | 0 | 0.468 | 0.218 | 0.19 |
| rolling 30 s p75 − 3 dB | 5 | 2 | 0.500 | 0.198 | 0.15 |
| rolling 60 s p75 − 3 dB | 8 | 2 | 0.541 | 0.198 | 0.13 |
| rolling 90 s p75 − 3 dB | 7 | 2 | 0.526 | 0.198 | 0.14 |
| rolling 90 s p90 − 3 dB | 11 | 3 | 0.576 | 0.188 | 0.11 |
| **attack-normalized ≥ 6 dB @0.5 s** | **9** | **0** | **0.579** | **0.218** | **0.12** |
| attack-normalized ≥ 8 dB @0.5 s | 10 | 1 | 0.583 | 0.208 | 0.11 |
| attack + sustain ≥ 6 dB @3.0 s | 8 | 0 | 0.564 | 0.218 | 0.13 |
| attack ≥ 6 dB AND rolling 90 s p75 − 3 dB | 11 | 2 | 0.588 | 0.198 | 0.11 |

Definition of the winner:

```
attack_db(t) = mean(low_db[t+0.05 .. t+0.55]) - mean(low_db[t-2.5 .. t-0.3])
gate: attack_db(t) >= 6.0
```

Causal, one 2.5 s ring buffer, **0.5 s of confirm latency** — negligible next to
the 2.4 s crest→slam lead the detector is already giving away.

**Why the rolling percentile must be rejected despite looking good.** On the 12
cached songs it was the star: rolling 90 s p75 − 0 dB scored **P 0.800 / R 0.320**
and beat the non-causal whole-song reference (P 0.562). Held out, the same gate
collapses to **P 0.538 / R 0.139** — it kills recall because a trailing percentile
over a *quiet* passage sets a low bar and over a *loud* passage sets an
unreachable one, and which of those you get depends on arrangement, not on
whether a drop happened. This is precisely the trap the previous attempt was
walking into, and it is only visible because the eval moved to held-out songs.

The attack-normalized gate generalizes because it measures a *difference the
music makes*, not a level the mix happens to sit at.

**Paired bootstrap, heuristic + attack ≥ 6 dB vs heuristic:**
ΔF1 = **+0.020, 95% CI [+0.008, +0.034], P(Δ>0) = 1.000**, ΔFP/min = **−0.070**.
Small but unambiguous, and free.

### 1.6 The NN drop head, measured properly

`models/beatnet.pt` (2026-08-12): TCN trunk (64ch × 6 blocks) + drop branch
(dilations 16/32/64/128), **receptive field 607 frames = 7.05 s**, trained on
**882** `auto/bass-slam-v1` labels with the anticipatory target
(`anticipatory/slam-anchored-v3`), calibrated `drop: 0.9`. `NN_DROP_THRESHOLD =
None` (probe-only) per SONGBRAIN 6.3.

**Held-out sweep (36 songs, 101 slams, window [−4 s, +10 s]):**

| thr | refr | fires | TP | FP | FN | P | R | F1 | FP/min | med latency |
|---|---|---|---|---|---|---|---|---|---|---|
| 0.90 | 8 | 200 | 79 | 121 | 22 | 0.395 | 0.782 | 0.525 | 0.93 | −0.35 |
| 0.93 | 8 | 165 | 74 | 91 | 27 | 0.448 | 0.733 | **0.556** | 0.70 | +0.02 |
| 0.95 | 12 | 133 | 64 | 69 | 37 | 0.481 | 0.634 | 0.547 | 0.53 | +0.06 |
| 0.97 | 12 | 107 | 56 | 51 | 45 | 0.523 | 0.554 | 0.538 | 0.39 | +0.09 |
| 0.98 | 12 | 83 | 47 | 36 | 54 | 0.566 | 0.465 | 0.511 | 0.28 | +0.13 |
| **0.99** | **16** | **54** | **38** | **16** | **63** | **0.704** | **0.376** | **0.490** | **0.12** | **+0.33** |
| 0.995 | 16 | 32 | 24 | 8 | 77 | 0.750 | 0.238 | 0.361 | 0.06 | +0.30 |

The checkpoint's calibrated 0.9 is far too low for live use — it produces
**0.93 false fires per minute**, five times the heuristic's rate. F1 peaks at
0.93, but F1 is the wrong objective here: a false fire costs a 90-second arc
(§1.7). **0.99/16 s is the operating point that dominates the heuristic on every
axis simultaneously.**

**Paired bootstrap over the 36 held-out songs (2000 resamples):**

| comparison | ΔF1 | 95% CI | P(Δ>0) | ΔFP/min |
|---|---|---|---|---|
| NN 0.99/16 − heuristic | **+0.194** | [+0.039, +0.334] | 0.994 | **−0.069** |
| NN 0.98/12 − heuristic | +0.212 | [+0.071, +0.358] | 0.999 | +0.087 |
| NN 0.995/16 − heuristic | +0.065 | [−0.082, +0.210] | 0.802 | −0.130 |
| NN 0.99/16 − (heuristic + attack ≥6 dB) | +0.173 | [+0.032, +0.316] | 0.992 | +0.001 |
| NN 0.98/12 − NN 0.99/16 | +0.022 | [−0.070, +0.117] | 0.685 | +0.154 |

0.98/12 buys +0.09 recall for +0.09 FP/min (+71% more false fires) and the F1
difference from 0.99/16 is **not significant**. Take the quieter point.

**The head does not anticipate.** Measuring where the probability run covering
each slam *starts*:

| threshold | slams covered | run start vs slam (median) | p90 |
|---|---|---|---|
| 0.80 | 85/101 | −0.01 s | +1.07 s |
| 0.90 | 71/101 | −0.02 s | +0.46 s |
| 0.95 | 59/101 | −0.03 s | +0.29 s |

Despite a 7 s receptive field and a target window that ramps 0→1 over
[slam−4 s, slam−1 s], the head's confidence arrives **at the slam**, not before
it. The anticipatory target did not produce anticipation. Two plausible causes,
both testable: model selection uses **kick/hat F1 only** (`train_model.py`: "with
few drop labels the drop F1 is noise and must not pick the checkpoint"), so the
trunk is never optimised for drop context; and the drop branch is a single
`Conv1d(64, 1, 1)` on trunk features shared with a 1.5 s onset task. **Anticipation
is a v2 objective, not a threshold choice.**

**Hybrid heuristic+NN was measured and is the worst option.** `heur AND NN≥0.95
(−2 s)`: P 0.536 / R 0.149 / F1 0.233. `heur OR NN≥0.95`: P 0.463 / R 0.683 /
F1 0.552 but **0.61 FP/min**, three times worse than either alone. The AND
inherits the heuristic's recall floor; the OR inherits both detectors' false
fires. There is no useful agreement region because `drop_prob` has mean ≈ 0.28
everywhere — the two detectors are not independent evidence.

### 1.7 What a false fire actually costs under v4

`show/director.py` `_update_triggers` → `_latch_envelope` → `_drop_envelope` →
`_update_sustain`. A reactive fire that is not suppressed:

- sets `_last_drop_t`, bumps `_drop_count`, latches the envelope: **hit 0.5 s →
  burst 2.6 s → tail 8 s**;
- at the tail's **last 10%**, if `loud ≥ SUSTAIN_PROMOTE_LOUD (0.55)` and the
  profile has an arc cycle, `_update_sustain` **promotes**: `_env_slevel = 0.6`,
  open-ended, `_arc_begin(now)`;
- open-ended sustain with an arc running is capped at **`SUSTAIN_MAX_BARS = 48`**
  — at 128 BPM that is **90 seconds** — and exits only via loudness collapse
  below `SUSTAIN_HOLD_LOUD = 0.45` or the graceful tail.

So a false fire during a loud passage — and §1.4 says **84% of false fires happen
during loud passages** — reliably promotes into a ~90 s sustained arc. At the
heuristic's 0.19 FP/min that is roughly one bogus 90 s arc per song. This is why
precision matters more than F1 here, and it is the direct justification for the
graduated response in Option (e).

The suppression path only protects **known** songs (`_drop_suppress_t0/t1` and
the `echo` check both key off `_slam_fired_t`). On unknown songs there is no
suppression at all.

---

## 2. OPTIONS

### (a) NN head behind an eval_drops-v2 gate — PR-curve threshold, refractory, loud gate

**What:** rewrite `eval_drops.py` against artifact slams with a real train/val
split; pick the threshold from the held-out PR curve; set
`NN_DROP_THRESHOLD = 0.99`, `NN_DROP_REFRACTORY_S = 16.0`; add the
attack-normalized gate in front of `is_drop` in the analyzer.

**Effort:** 4–6 h. The inference path is already complete
(`beatnet/infer.py:145-152` peak-picks and applies the refractory;
`soundserver.py:1050` ORs it into `is_drop`). Only `NN_DROP_THRESHOLD = None`
holds it back. The eval harness is the real work, and a working prototype exists
(§4).

**Risk:** Low-medium. Reversible with one config line. Main exposures: (i) the
live `nn_gain` bias (+0.01–0.03 on `drop_prob`, r = 0.95–0.99 vs offline) can
shift the effective threshold — must be verified on live-path traces, not just
offline; (ii) 36 songs / 101 slams is a modest gate set, hence the bootstrap CIs
above; (iii) the truth set is itself a detector — no human has confirmed the auto
slams (R3's own caveat, still open).

**Gain:** **measured, held-out**: F1 0.297 → 0.490, P 0.468 → 0.704, R 0.218 →
0.376, FP/min 0.19 → 0.12. Adding the attack gate at ≥4 dB is neutral
(0.698/0.366) and buys a cheap sanity interlock. **This is the only option with a
statistically significant win in hand.**

### (b) Hybrid NN + heuristic agreement

**Effort:** 2 h. **Risk:** low. **Gain: negative — reject.**
Measured above: AND collapses recall to 0.149; OR triples the false-fire rate to
0.61/min. The detectors are correlated, not complementary. Documented here so it
is not re-proposed.

### (c) Heuristic parameter fixes alone

**What:** add the attack gate to `structure.py`'s `build → drop` branch; delete
or fix the never-firing breakdown branch; widen the early tolerance so 4 s-early
anticipations count.

**Effort:** 1–2 h (the gate itself is ~30 min).
**Risk:** Very low, fully local to `structure.py` + `config.py`.
**Gain:** P 0.468 → 0.579, FP/min 0.19 → 0.12, **recall unchanged at 0.218**.
ΔF1 = +0.020 [+0.008, +0.034]. It fixes a third of the overfiring and none of the
missing 78%. **Worth doing regardless — it is also the fallback path's core.**

### (d) Bigger / better-trained drop head on the 946 labels

**What:** (1) the library now has **946** high-confidence labels vs the **882**
baked into the checkpoint (the Levity ingest landed after the retrain);
(2) **stop selecting the checkpoint on kick/hat F1 alone** — with 946 labels the
drop F1 is no longer noise, so add it to model selection (e.g. mean of kick/hat
plus a weighted drop term) or train a separate drop checkpoint; (3) widen the
drop branch (its own trunk, or channels 64→96, dilations up to 256 for ~14 s of
context); (4) re-examine the target window now that we know confidence arrives at
the slam rather than before it.

**CPU budget:** the last full retrain was **30 min** wall clock
(`logs/j4_retrain.log`: 05:36:59 → 06:06:53) at `overnight.bat` settings on this
box. A wider drop branch is maybe 1.5–2× that. Offline scoring is cheap: mel +
TCN over 130.6 min of audio takes **41 s (191× realtime)**, so the entire
386-song library scores in ~7 min.

**Effort:** 1–2 days including evaluation.
**Risk:** Medium. A retrain invalidates the calibrated thresholds and every
number in §1.6 — treat it as a fresh calibration (R3's own warning). It also
touches the kick/hat path everything else depends on unless the drop head is
split into its own checkpoint.
**Gain:** unknown but plausibly large, and it is the **only** option that can buy
anticipation. Not a prerequisite for shipping (a).

### (e) Graduated response — medium-confidence fires get a soft impact, not an arc

**What:** two thresholds instead of one. A high band fires the full drop path
(latch → promote → arc). A medium band fires a **low-ceremony impact**: hit +
burst, `_env_slevel = 0` forced, `_arc_reset()`, no promotion — i.e. the v2
envelope, which `_drop_envelope` already renders byte-for-byte when
`sustain_level == 0`.

**Precision by probability band, held out** (band = peak `drop_prob` in the 4 s
after the fire):

| band | fires | TP | FP | precision | fires/min |
|---|---|---|---|---|---|
| [0.900, 0.950) | 55 | 12 | 43 | 0.218 | 0.42 |
| [0.950, 0.980) | 50 | 17 | 33 | 0.340 | 0.38 |
| [0.980, 0.990) | 30 | 12 | 18 | 0.400 | 0.23 |
| **[0.990, 0.995)** | 22 | 14 | 8 | **0.636** | 0.17 |
| **[0.995, 1.000]** | 33 | 24 | 9 | **0.727** | 0.25 |

Clean separation at 0.99. Proposed mapping: **≥0.995 → full arc** (P 0.727);
**[0.99, 0.995) → soft impact** (P 0.636); **<0.99 → nothing**. Recall rises to
0.376 while only the P 0.727 band can start a 90 s arc.

**Effort:** 3–5 h. v4 makes it cheap: publish the confidence alongside the drop
timestamp and take the `else: self._arc_reset()` branch that already exists at
`director.py:1913-1914`, plus a suppression of `_update_sustain`'s promotion for
soft fires.
**Risk:** Medium — it adds a state to the Director's drop path, which is the most
load-bearing state machine in the show. Must be covered by the timeline-group
sim invariants (SONGBRAIN 8) so the `drop_arc == ''` fallback identity is
preserved.
**Gain:** decouples the recall/precision trade-off from a single number. Turns the
cost of the remaining errors from "90 s bogus arc" into "one 3 s accent", which is
the actual complaint.

---

## 3. RECOMMENDED PATH

### Phase 1 — build the gate (blocking, ~4 h)

Rewrite `eval_drops.py` as **eval_drops-v2**. Requirements:

- truth = `songbrain.json` `drops[]` with `confidence == "high"`; hand taps kept
  as a separate sanity print only.
- **split-aware**: read `val_sessions` from `models/beatnet.pt` and report
  train / held-out **separately**. Refuse to print a single blended number.
- scores **both** detectors on the same songs: the `structure.py` replay
  (bit-identical to live, see §1.1) and the NN head, plus the loud-gate variants.
- reports P, R, F1, **FP/min**, median latency vs slam, and a **paired bootstrap
  ΔF1 with 95% CI** vs the heuristic baseline.
- writes `logs/eval_drops_v2.json` for the gate.

Runtime today: 170 s for 36 songs (the per-frame Python FFT dominates; a strided
`rfft` makes it seconds). NN-only path is 41 s.

### Phase 2 — the cheap win, independent of the NN (~1 h)

Add the attack-normalized gate to `structure.py`'s `build → drop` branch and
delete the dead breakdown→drop path (0 fires in 36 songs).

```python
# config.py
STRUCT_DROP_ATTACK_DB    = 6.0   # causal low-band jump required at the slam
STRUCT_DROP_ATTACK_PRE_S = (2.5, 0.3)   # trailing baseline window
STRUCT_DROP_ATTACK_POST_S = 0.5         # confirm window (fire latency cost)
```

This stands on its own (P +0.111, FP/min −0.07) **and** becomes the fallback if
Phase 3 fails its gate.

### Phase 3 — enable the head, graduated (~4 h)

```python
# config.py
NN_DROP_THRESHOLD        = 0.99   # was None
NN_DROP_REFRACTORY_S     = 16.0   # was 8.0
NN_DROP_ARC_THRESHOLD    = 0.995  # >= this earns a full sustained arc
NN_DROP_ATTACK_DB        = 4.0    # interlock; measured neutral, catches drift
```

Plus Option (e)'s soft-impact path in the Director. Ship Phase 2 and Phase 3
together so the heuristic is not simultaneously overfiring underneath.

### Phase 4 — optional, after a night of real use

Option (d): retrain on the 946 labels with drop F1 in model selection and a wider
drop branch, targeting **anticipation** (probability run starting ≥1 bar before
the slam on ≥50% of held-out slams). Re-run the Phase 1 gate from scratch.

### Fallback

If Phase 3 fails its acceptance gate: keep `NN_DROP_THRESHOLD = None`, ship
**Phase 2 only** (heuristic + attack gate, P 0.579 / R 0.218 / FP/min 0.12), and
move to Option (d). Phase 2 is independently gated and independently valuable, so
the fallback is never "nothing shipped".

### Acceptance gates — all measured on held-out songs only

`NN_DROP_THRESHOLD` may leave `None` only when **every** line passes:

| # | gate | threshold | current value |
|---|---|---|---|
| G1 | precision ≥ heuristic + 0.15 | ≥ 0.62 | **0.704** ✓ |
| G2 | recall ≥ heuristic × 1.5 | ≥ 0.33 | **0.376** ✓ |
| G3 | **false fires/min ≤ heuristic** | ≤ 0.19 | **0.12** ✓ |
| G4 | paired bootstrap ΔF1 vs heuristic, 95% CI excludes 0 | P(Δ>0) ≥ 0.95 | **0.994**, CI [+0.039, +0.334] ✓ |
| G5 | median latency vs slam within ±1.0 s | \|med\| ≤ 1.0 s | **+0.33 s** ✓ |
| G6 | no held-out song with > 2 false fires | max ≤ 2 | **verify in v2** — at 0.97/12 four songs hit 3–4; recheck at 0.99/16 |
| G7 | gate set ≥ 30 songs and ≥ 90 high-confidence slams | — | **36 songs / 101 slams** ✓ |
| G8 | live-path confirmation: `drop_prob` from a real `AudioAnalyzer` sweep reproduces the offline fire set on ≥ 8 songs | ≥ 90% fire agreement | **not yet run** — see §5 |
| G9 | `eval_show.py` unknown-song sustain coverage does not regress | ≥ SUSTAIN_COV_UNKNOWN (0.60) | **not yet run** |

G1–G5 and G7 already pass on the numbers in this document. **G6, G8 and G9 are
the remaining work** — G8 in particular, because every NN number here comes from
the offline replay.

`NN_DROP_ARC_THRESHOLD` (the full-arc band) has its own gate: **precision ≥ 0.70
on held-out** (currently 0.727 at ≥0.995), because that band is the only one
allowed to start a 90 s sustain.

### Files touched

| file | change | phase |
|---|---|---|
| `eval_drops.py` | full rewrite: artifact-slam truth, split-aware, both detectors, FP/min, bootstrap CI | 1 |
| `config.py` | `STRUCT_DROP_ATTACK_*` (new) | 2 |
| `structure.py` | attack gate on the `build → drop` slam; retire the dead breakdown→drop branch | 2 |
| `config.py` | `NN_DROP_THRESHOLD` None→0.99, `NN_DROP_REFRACTORY_S` 8→16, `NN_DROP_ARC_THRESHOLD`, `NN_DROP_ATTACK_DB` | 3 |
| `soundserver.py` | publish drop confidence next to `_last_drop_t`; apply the attack interlock to `nn_drop` (~`:1042-1056`) | 3 |
| `show/director.py` | soft-impact branch in `_update_triggers` (~`:1888-1914`); suppress promotion for soft fires in `_update_sustain` (~`:2210-2222`) | 3 |
| `effects/base.py` (AudioState) | carry `last_drop_conf` | 3 |
| `tests/` | soft-fire never promotes; full-fire identity unchanged vs v3 | 3 |
| `SONGBRAIN.md` §6.3, `TRAINING.md` | record the enabled threshold and the held-out numbers that earned it | 3 |
| `docs/research/R5-inventory.md` | correct the "3–10 s late" claim to "+0.57 s vs slam / +3.0 s vs crest" | 1 |

### Time estimate

| phase | work | estimate |
|---|---|---|
| 1 | eval_drops-v2 | 4 h |
| 2 | attack gate in structure.py | 1 h |
| 3 | enable head + graduated response + tests | 4–5 h |
| — | G8/G9 live-path + eval_show confirmation | 1–2 h |
| **total to ship** | | **10–12 h** |
| 4 | retrain for anticipation (optional) | 1–2 days |

---

## 4. Reproduction

Prototype scripts (scratchpad, not production):
`C:\Users\gmhai\AppData\Local\Temp\claude\c--Users-gmhai-Downloads-files\ef359c2f-265a-4e0e-9292-62357bbf88ba\scratchpad\`

| script | what it produces |
|---|---|
| `diag.py` | loader (eval_cache + artifacts), matcher, FP taxonomy, causal rolling percentile |
| `diag2.py` … `diag4.py` | in-sample sweeps on the 12 cached songs (loud gates, NN PR, bands) |
| `oos.py` | NN-only held-out sweep (41 s, 191× realtime) |
| `heur_oos.py` | **the harness eval_drops-v2 should become**: exact `structure.py` replay + NN + gates over `val_sessions`; caches to `oos_cache.pkl` |
| `final.py` | held-out FP taxonomy, gate comparison, graduated bands, bootstrap CIs |
| `paired.py` | paired bootstrap ΔF1 / ΔFP-per-min |
| `gainchk.py` | live-vs-offline `drop_prob` correlation |

---

## 5. Risks and open questions

1. **G8 is unretired.** Every NN number is from the offline replay. Live
   `drop_prob` correlates at r = 0.95–0.99 but runs 0.01–0.03 higher because of
   `soundserver.py`'s `nn_gain` peak normalization. At a threshold of 0.99 a
   +0.02 bias is not negligible. Confirm with a real `AudioAnalyzer` sweep before
   enabling.
2. **The truth set is a detector, not a human.** R3 flagged that no one has
   verified a single auto slam by ear. A systematic bias in
   `songbrain/analyze.py` would be inherited by both the trained head and this
   evaluation, invisibly. Spot-check ~20 detections before Phase 3.
3. **36 songs is a modest gate set.** The bootstrap CIs are honest about this
   (heuristic F1 [0.20, 0.38]; NN 0.99/16 F1 [0.35, 0.60]). The library has 386
   artifacts — a proper 80/20 split at the next retrain would give ~77 gate songs.
4. **`logs/eval_cache` cannot gate the NN** (11/12 in-sample). It remains valid
   for heuristic work and causal-feature prototyping. Any future cache built for
   NN gating must be drawn from `val_sessions`.
5. **Enabling the head does not fix anticipation.** At 0.99 the fire lands
   +0.33 s after the slam — punctual, not early. Known songs stay the only path to
   true anticipation until Option (d) lands.
6. **Tempo-shifted DJ playback** (R3 caveat 63) affects the *timeline* path, not
   this one — reactive detection has no stored timestamps. Noted so it is not
   conflated.
7. **The 0.995 arc band is thin**: 33 fires / 24 TP across 130 min. Its precision
   estimate (0.727) is the least stable number in this document and should be
   re-measured on the wider gate set before `SUSTAIN_MAX_BARS`-scale ceremony is
   hung on it.
