# INZO — Overthinker: verified show timeline

**File:** `C:\Users\gmhai\Downloads\files\music\INZO - Overthinker.wav` — 268.0 s, 48 kHz stereo
**Analysed:** 2026-08-19 · **Timeline artifact:** `docs/shows/inzo_overthinker_timeline.json`

Every landmark below was established by **at least two independent methods on this file**. The
cached `songbrain.json` was consulted and is **overridden on its two headline numbers** (see
[Where the songbrain artifact was overridden](#where-the-songbrain-artifact-was-overridden)).

**Provenance note.** `music/*.wav` was resampled 48 k → 44.1 k mono for analysis. It was then
verified sample-aligned against `training_data/session_20260611_024652_auto-inzo-overthinker/audio.wav`
(cross-correlation lag **0 samples**, r = **0.999999**), so the published times are valid on both
the music-file and session timelines.

---

## 1. The grid: 90.000 BPM, constant

| Property | Value |
|---|---|
| BPM | **90.000** (robust fit 90.0024, ±0.01) |
| Constant? | **Yes** — no drift anywhere in 47–226 s |
| Beat period | 0.6666487 s |
| Bar length | 2.6665948 s (4/4) |
| Downbeat 0 | **+0.0013 s** |
| Grid confidence | **high** |

### Why 90.000 and not anything else

**Method 1 — wide comb sweep (60–200 BPM)** over both drop bodies, scoring mean onset-envelope
energy at grid points:

| BPM | score | note |
|---|---|---|
| **90.00** | **2.473** | winner |
| 60.00 | 1.425 | = 2/3 × 90 (grid subset) |
| 67.50 | 1.374 | = 0.75 × 90 |
| 180.00 | 1.329 | = 2 × 90 |
| 135.00 | 1.244 | = 1.5 × 90 |
| 128.00 | **0.424** | the value songbpm/tunebat publish — **no support** |
| 140.00 | 0.429 | no support |

Every rival above 1.0 is a rational multiple of 90 (a grid subset or superset), not a competing pulse.

**Method 2 — autocorrelation** of the onset envelope over the drop bodies:
lag **0.6676 s** (89.88 BPM), **1.3322 s** (2 beats), **2.6674 s** (1 bar). Bar lag ÷ 4 = 0.66685 s = **89.97 BPM**.

**Method 3 — long-baseline phase lock (the decisive test).** Phase was fitted *independently* in
drop 1 (70–112 s) and drop 2 (182–226 s), **112 s apart**. A tempo error shows up as phase slip:

| trial BPM | phase drop 1 | phase drop 2 | slip |
|---|---|---|---|
| 89.90 | 0.56780 | 0.46367 | −104.1 ms |
| 89.95 | 0.62948 | 0.56889 | −60.6 ms |
| **90.00** | **0.00834** | **0.00726** | **−1.1 ms** |
| 90.05 | 0.05986 | 0.11610 | +56.2 ms |
| 90.10 | 0.11392 | 0.21950 | +105.6 ms |

1.1 ms of slip over 112 s ⇒ tempo is **90.000 ± ~0.005 BPM and constant**.

**Method 4 — sample-accurate robust fit** to 295 drum-stem onsets across both drop bodies:
period 0.6666487 s (90.0024 BPM), phase +0.001276 s, median |residual| **0.77 ms**.

**Constant-tempo proof — one grid, every section:**

| section | inliers | median residual | sd |
|---|---|---|---|
| 47–69 s (build 1) | 16/62 | −0.04 ms | 9.72 ms |
| 69–91 s (drop 1A) | 28/74 | −0.52 ms | 6.10 ms |
| 91–113 s (drop 1B) | 29/73 | **+0.08 ms** | **0.45 ms** |
| 160–179 s (build 2) | 11/50 | +3.60 ms | 0.76 ms |
| 181–202 s (drop 2A) | 26/75 | +2.44 ms | 5.84 ms |
| 202–226 s (drop 2B) | 8/73 | −9.03 ms | 27.26 ms ← syncopated section, see §4 |

A single global grid explains 47–226 s to within a few milliseconds. There is no tempo drift.

**Method 5 — structural corroboration.** Every major landmark lands on an **integer bar** of this
grid: bars 2, 10, 18, 25, 26, 34, 43, 52, 60, 67, 68, 76, 85, 92, 99. DROP 1 → DROP 2 is exactly
**42 bars (168 beats, 111.997 s)**; DROP 1 → DROP 1B and DROP 2 → DROP 2B are each exactly **8 bars**.

### Two-tracker cross-check — and why neither was adopted

Both trackers were run on **this file**:

| | madmom DBN | beat_this (final0, dbn=False) |
|---|---|---|
| beats | 379 | 393 |
| median BPM | 89.55 | 90.91 |
| IBI sd | 0.054 s | **0.849 s** |
| IBI range | 0.590–0.890 s | **0.080–13.680 s** |
| fault rate | 0.0000 | 0.301 |
| downbeats | 95 (3.99 beats/bar) | **134 (2.93 beats/bar)** |

**Agreement:** only **60.2 %** of madmom beats have a beat_this beat within 70 ms (30.3 % within
20 ms); median offset **30.0 ms**. They disagree over **17 separate runs totalling ~120 s**, all in
low-percussion passages (7.5–10.0, 12.7–20.7, 24.8–29.9, 40.0–47.3, 49.5–56.7, 112.7–127.3,
131.3–143.4, 146.5–162.0, 179.3–184.7, 226.0–240.5, 242.9–260.7 s).

**madmom's failure mode is invisible to its own confidence metric.** Measured against the constant
grid:

| window | n | median offset | sd |
|---|---|---|---|
| 65–113 s (drop 1) | 72 | −11.7 ms | **10.5 ms** ✅ |
| 30–65 s | 52 | −5.0 ms | 118.4 ms |
| 140–180 s | 56 | −10.0 ms | 125.6 ms |
| 180–228 s | 71 | −11.7 ms | 134.1 ms |
| 228–268 s | 50 | −8.3 ms | **186.7 ms** ❌ |

madmom stretches to 0.83–0.89 s IBI (**70–77 BPM**) through 150–165 s and 230–267 s, yet reports
`fault_rate = 0.0000` because the drift is slow enough for the local median to track it — precisely
the blindness `songbrain/grids.py` documents for `gap_rate`, one level further down. **This is the
mechanism behind the historic 20.4 % fault rate on this song.**

Conclusion: neither tracker was adopted. The published grid is the independently fitted
constant-tempo grid, which **both trackers agree with inside the drops** and **both fail outside them**.

---

## 2. Landmark table

| t (s) | beat | bar | name | kind | conf | ±ms |
|---|---|---|---|---|---|---|
| 0.050 | 0 | 0.00 | Alan Watts monologue begins (a cappella) | speech_start | high | 30 |
| 5.334 | 8 | 2.00 | pad + sub enter under the speech | section | high | 10 |
| 26.667 | 40 | 10.00 | sub-bass groove enters, speech continues | section | high | 60 |
| 48.000 | 72 | 18.00 | drums enter — build 1 starts | build_start | high | 50 |
| 66.666 | 100 | 25.00 | build crest — riser peak with low-band starve | build_crest | medium | 300 |
| **69.333** | **104** | **26.00** | **DROP 1 (melodic dubstep, first slam)** | **drop** | **high** | **8** |
| 86.290 | 129 | 32.36 | vocal/speech break inside drop 1 | speech | medium | 150 |
| **90.668** | **136** | **34.00** | **DROP 1B (bass-less / kick-driven variant)** | **drop** | **high** | **8** |
| 114.665 | 172 | 43.00 | breakdown 1 — everything drops away | breakdown | high | 80 |
| 118.372 | 178 | 44.39 | speech interlude begins (a cappella over pad) | speech_start | high | 40 |
| 138.295 | 207 | 51.86 | speech interlude ends | speech_end | high | 40 |
| 138.664 | 208 | 52.00 | music returns — bass and groove re-enter | section | high | 60 |
| 159.997 | 240 | 60.00 | drums re-enter — build 2 starts | build_start | high | 40 |
| 178.663 | 268 | 67.00 | bass gated off — final bar before DROP 2 | fill | high | 60 |
| 179.850 | 270 | 67.44 | final speech line before DROP 2 | speech_start | high | 40 |
| 181.013 | 272 | 67.88 | speech stops — 0.32 s gate before DROP 2 | speech_end | high | 40 |
| **181.335** | **272** | **68.00** | **DROP 2 (main drop, biggest slam)** | **drop** | **high** | **8** |
| 200.477 | 301 | 75.18 | vocal/speech break inside drop 2 | speech | medium | 150 |
| **202.728** | **304** | **76.00** | **DROP 2B (syncopated re-entry, drags 64 ms late)** | **drop** | **high** | **12** |
| 226.662 | 340 | 85.00 | outro speech begins over the drop tail | speech_start | high | 80 |
| 227.950 | 342 | 85.48 | outro breakdown — music falls away under the speech | breakdown | high | 60 |
| 245.306 | 368 | 91.99 | Alan Watts monologue ends | speech_end | high | 40 |
| 245.328 | 368 | 92.00 | lowpassed ambient tail begins | section | medium | 300 |
| 263.994 | 396 | 99.00 | final swell crest — filter opens | outro | medium | 300 |

Resulting section map:

```
bars   0- 2   0.00-  5.33  speech, a cappella      (drums -85 dB, bass -82 dB)
bars   2-10   5.33- 26.67  ambient pad + speech    (low 11.3 dB)
bars  10-18  26.67- 48.00  sub groove + speech     (low 30.9, bass 31.0 dB)
bars  18-26  48.00- 69.33  BUILD 1                 (drums +1.2, high 23.5 dB)
bars  26-34  69.33- 90.67  DROP 1A                 (low 35.4, bass 31.2 dB)
bars  34-43  90.67-114.66  DROP 1B  (bass-less)    (low 34.5, bass  4.8 dB)
bars  43-52 114.66-138.66  BREAKDOWN + speech      (low 12.4, drums -25.9 dB)
bars  52-60 138.66-160.00  rebuild                 (low 30.9, bass 31.1 dB)
bars  60-68 160.00-181.33  BUILD 2                 (drums +0.7, high 22.5 dB)
bars  68-76 181.33-202.66  DROP 2A                 (low 34.8, bass 31.4 dB)
bars  76-85 202.66-226.66  DROP 2B  (syncopated)   (low 34.9, drums 26.6 dB)
bars  85-92 226.66-245.33  OUTRO speech            (low 10.5, drums -18.8 dB)
bars  92-99 245.33-258.00  lowpassed tail          (high -5.9, low 22.3 dB)
bars  99+   258.00-268.00  final swell             (low 33.5 dB)
```

---

## 3. Per-landmark numeric evidence

Band definitions: **low** 20–120 Hz, **lmid** 120–400, **mid** 400–2000, **high** 2–8 kHz, all in dB
from a 512-point STFT at 1.45 ms hop unless noted. **Stems** are demucs `htdemucs`.

### 0.050 s — speech_start (±30 ms, high)
- Vocal stem **is** the mix: dominance (voc − mix) **−0.08 dB** at 0.0 s, **−0.02 dB** at 1.0–4.0 s.
- No music whatsoever: drums stem **−85.5 dB**, bass stem **−82.4 dB** over 0–4 s.
- Low band median **−50.5 dB** across 0–5.33 s.
- Hard start of the sampled recording: mix **−77.98 dB** at t = 0.000 → **−43.75 dB** by t = 0.099.
- Ramps in gradually; sustained speech (> −28 dB rel vocal peak) from 2.932 s. Fade, not transient — hence ±30 ms.

### 5.334 s — pad + sub enter (bar 2, ±10 ms, high)
- Low band **+71.78 dB** step (−50.0 → +21.8 dB) at 5.335 s — **the largest low-band step in the track by 50 dB**.
- Broadband **+12.34 dB** at 5.341 s (16.6 → 29.0 dB).
- Bass stem −74.50 → −34.66 dB between the 4.99 s and 5.99 s frames.
- Two estimators land at 5.335 and 5.341; bar-2 line is 5.334 s (residual **+1 ms**).

### 26.667 s — sub-bass groove (bar 10, ±60 ms, high)
- Bass stem **+38.64 dB** (−14.2 → +24.5 dB), onset 26.469 s — a 198 ms swell into the downbeat.
- Low band **+20.97 dB** at 26.569 s (8.7 → 29.6 dB).
- Section medians, low band: −50.5 (bars 0–2) → 11.3 (bars 2–10) → **30.9 dB** (bars 10–18).
- Published t is the bar line because the audio event is a swell, not a transient.

### 48.000 s — build 1 starts (bar 18, ±50 ms, high)
- Drums stem: first hits **46.99 s** (bar 17.62 pickup, −11.8 → +10.1 dB); pattern establishes into bar 18 (18.3 → 27.9 dB across 47.98–48.08 s).
- Section median drums stem **−22.3 → +1.2 dB**; high band **9.1 → 23.5 dB**.

### 66.666 s — build crest (bar 25, ±300 ms, medium)
- High band (5–12 kHz, dB rel track 99.9th pct) crests **−7.90 dB** at 65.9 s vs −12.09 dB at 63.9 s.
- Presence (2–5 kHz) crests **−3.27 dB** at 65.9 s, its highest pre-drop value.
- Low band simultaneously starved to **−16.76 dB** at 65.9 s vs −9.18 dB at 39.9 s — riser up, bass out.
- Soft ~2 s event; bar-25 line published as the cue, precision stated accordingly. **Medium** confidence.

### 69.333 s — **DROP 1** (bar 26, ±8 ms, high)
- Drums-stem spectral-flux peak **69.3319 s** = beat 103.999, residual **−0.9 ms**.
- Mix spectral step **69.335 s**: in one 1.45 ms frame drums **14.65 → 40.91 dB**, broadband 36.74 → 42.04 dB, high band **17.52 → 38.71 dB**.
- 0.4 s pre/post medians: drums **+24.08 dB** (10.9 → 35.0), low **+13.24 dB** (23.93 → 37.17), high **+14.16 dB** (13.66 → 27.83).
- Preceded by a ~0.3 s drum starve (drums stem 0–15 dB over 69.13–69.32 s).
- Cross-correlates with the DROP 2 slam at **r = 0.841**, implied alignment 181.335 s.
- Bar-26 line 69.333 s; three independent estimators bracket it within 8 ms.

### 86.290 s — vocal break inside drop 1 (±150 ms, medium)
- Vocal-stem segment 86.268–90.360 s, peak −7.16 dB, dominance −12.90 dB.
- Bass stem collapses to **−62.94 dB** at 88.86 s while drums continue.
- Not bar-aligned (bar 32.36) ⇒ **medium**. Structural mirror of the 200.5 s break.

### 90.668 s — **DROP 1B** (bar 34, ±8 ms, high)
- Drums-stem flux peak **90.6656 s** = beat 136.000, residual **+0.1 ms**.
- Mix spectral step **90.671 s**: broadband 33.50 → 42.09 dB, drums 20.25 → 40.37 dB, high 27.51 → 37.77 dB.
- 0.4 s pre/post: drums **+19.15 dB** (17.06 → 36.21), low **+17.79 dB** (15.49 → 33.28).
- **Timbral signature vs DROP 1A:** bass-stem median falls **31.2 → 4.8 dB** while low band holds 34.5 dB — the sub is carried by the kick, not the bass patch.
- Exactly 8 bars (21.333 s) after DROP 1.

### 114.665 s — breakdown 1 (bar 43, ±80 ms, high)
- Low band collapses **−20.4 dB**: 32.6 dB @113.60 → 25.9 @114.39 → 17.3 @114.59 → **12.2 dB @114.685** (bar line). Decay centred 114.55 s.
- Section medians: low **34.5 → 12.4 dB**, drums **30.5 → −25.9 dB**, bass **4.8 → −32.1 dB**.
- Drop 1 therefore runs bars 26–43 (17 bars = 16 + a 1-bar tail).

### 118.372 s — speech interlude begins (±40 ms, high)
- Vocal stem sustained > −28 dB rel peak from 118.372 s (100 ms hold).
- Dominance **−0.32 dB** @120.8, **−0.78 dB** @124.8, **−0.14 dB** @130.8 — the speech *is* the mix.
- Drums **−72.5 dB**, bass **−74.0 dB** through the passage.
- Not bar-aligned (bar 44.39): the monologue is dropped in free of the grid.

### 138.295 s — speech interlude ends (±40 ms, high)
- Last sustained vocal energy > −28 dB rel peak at 138.295 s.
- Final dominant phrases at 135.79 s (−2.45 dB) and 136.79 s (−0.70 dB).

### 138.664 s — music returns (bar 52, ±60 ms, high)
- Bass stem **+41.85 dB**: −20.25 @138.244 → **+1.46 @138.294** → +25.50 @138.688 (bar line) → 30.3 by 138.74.
- Low band **+20.53 dB** at 138.569 s (9.1 → 29.7 dB).
- Section median low **12.4 → 30.9 dB**.

### 159.997 s — build 2 starts (bar 60, ±40 ms, high)
- Drums stem **+15.80 dB** at 160.039 s (6.37 → 22.17 dB), residual **+31 ms** from the bar line.
- Section median drums **−22.4 → +0.7 dB**; high band **11.4 → 22.5 dB**.

### 178.663 s — bass gated off (bar 67, ±60 ms, high)
- Bass stem **−46.39 dB** at 178.823 s (22.0 → −24.4 dB) — sub cut for the whole of bar 67.
- Drums stem simultaneously peaks: **−6.71 dB** RMS at **178.724 s**, the loudest drums value anywhere in build 2 (bars 60–68) — the classic riser-plus-starve.
- Exactly one bar before DROP 2.

### 179.850 / 181.013 s — final speech line before DROP 2 (±40 ms, high)
- Vocal stem sustained > −28 dB rel peak **179.850 → 181.013 s**.
- Dominance **−0.51 dB** — the voice carries the mix alone.
- **The emotional pivot of the track:** last spoken line → 0.32 s gated near-silence → biggest drop.

### 181.335 s — **DROP 2** (bar 68, ±8 ms, high)
- Drums-stem flux peak **181.3319 s** = beat 272.003, residual **+2.2 ms**; **strongest onset in the entire track** (h = 98.3).
- Mix spectral step **181.341 s**: broadband 36.66 → 41.26 dB, high band **−34.08 → +33.89 dB** — a **68 dB** high-band jump in one 1.45 ms frame.
- **Unique pre-roll:** a hard lowpass gate pins the high band at −29 to −35 dB for **0.32 s (181.020–181.322 s)** while broadband stays 29–35 dB. Nothing else in the track has this signature.
- Bass stem **+39.41 dB** (−8.88 → 30.53).
- 0.4 s pre/post medians: low +6.26, broadband +3.98, high +4.85 dB (modest because the pre-drop fill is already loud).
- Cross-correlates with DROP 1 at **r = 0.841**.
- Exactly **42 bars (111.997 s)** after DROP 1.

### 200.477 s — vocal break inside drop 2 (±150 ms, medium)
- Vocal stem sustained > −28 dB from 200.477 s; segment 200.336–202.437 s, peak −7.43 dB, dominance −5.04 dB.
- Bass stem **−61.89 dB** at 200.69 s while drums thin to −33.37 dB.

### 202.728 s — **DROP 2B** (bar 76, ±12 ms, high) — *drags 64 ms late*
- Drums-stem flux peak **202.7265 s**; mix spectral step **202.728 s** (broadband 34.83 → 39.66, drums 18.59 → 38.14, high 25.82 → 37.64 dB).
- Cross-correlation against the DROP 1B slam: **r = 0.812**, implied position **202.7265 s** — the same sample, independently located.
- **Lands +65.5 ms after the bar-76 line (202.662 s).** This is real, not a grid error: a strong pickup hit sits **exactly on the last 16th of bar 75** (202.4954 s, residual **−0.4 ms**), so the grid is locally correct and the slam itself is dragged.
- The whole 202.7–226 s section is deliberately syncopated: only **34 of 103** onsets fall within 30 ms of a 16th, while a **triplet-16th** grid captures **54 of 103**.
- 0.4 s pre/post: drums **+13.95 dB** (15.37 → 29.32), low **+10.31 dB** (16.10 → 26.41).
- Exactly 8 bars after DROP 2, matching the DROP 1 → DROP 1B spacing.

> **Show note.** DROP 1B is *exactly* on its bar line (+0.1 ms) and DROP 2B is *64 ms late*. If a cue
> is placed on the bar for both, DROP 2B will fire visibly early. Use the measured 202.728 s.

### 226.662 s — outro speech begins (bar 85, ±80 ms, high)
- Vocal stem sustained > −28 dB rel peak from **226.801 s** (+139 ms after the bar line).
- Dominance −1.12 dB @228.65, −0.96 dB @232.64, **−0.21 dB @239.63**.
- **The speech starts before the music falls away:** low band still 33 dB at 226.8 s, collapsing only at 227.95 s.

### 227.950 s — outro breakdown (bar 85.48, ±60 ms, high)
- Low band **−11.88 dB** (25.0 → 13.1); frame detail **32.07 dB @227.38 → 12.10 dB @228.07**.
- Section medians: drums **26.6 → −18.8 dB**, bass **20.2 → −30.7 dB**.
- Lands mid-bar (85.48): the drop's final hit is on beat 3 of bar 85, consistent with this section's syncopation.

### 245.306 s — monologue ends (±40 ms, high)
- Last sustained vocal energy > −28 dB rel peak at **245.306 s** = bar **91.99**.
- The monologue ends **22 ms before the bar-92 line** (245.328 s) — i.e. exactly on the bar.
- Vocal stem median falls to −38.5 dB thereafter.

### 245.328 s — lowpassed tail (bar 92, ±300 ms, medium)
- High band **−8.24 dB** at 244.766 s (22.7 → 14.4 dB).
- Section medians bars 92–99: high **−5.9 dB** while low holds **22.3 dB** — the only heavily lowpassed passage in the track.
- Coarse profile: 5–12 kHz runs **−49 to −69 dB** across 245–258 s vs −8 to −20 dB in the drops.

### 263.994 s — final swell crest (bar 99, ±300 ms, medium)
- Low band climbs monotonically **14.26 dB (255.6 s) → 35.8 dB (264.0 s)** — 21 dB over 8 s.
- High band re-opens **+2.82 dB** at 263.676 s; drums stem returns −80.9 dB (254.6 s) → −16.9 dB (266.6 s).

---

## 4. Fingerprint landmarks (position-refinement locks)

Twelve acoustically distinctive instants, spread across the song. The original six were
chosen 2026-08-19; six more (marked `+`) were promoted from the verified landmark table
on 2026-08-20 for hard-lock coverage (gate blocker 3: the 118.4→181.2 and 202.7→250.0
anchor deserts stalled mid-song locks for up to 110 s). **No new analysis** — every added
time and every number below is the §2/§3 landmark, verbatim; each candidate was measured
at precompute and kept only on a discriminative rival (48.0 and 226.662 were tried and
dropped at rival 0.989 / 0.973; 159.997, rival 0.976, is kept as a documented
CONFIRM-ONLY anchor because it is the only verified instant inside 140–170 s).

| t (s) | why it is unique |
|---|---|
| **5.335** | Low band steps **+71.78 dB** in one frame out of an a cappella opening. Largest low-band step in the track **by 50 dB**. |
| **26.667** + | Sub-bass groove entry **under continuing speech**: bass stem +38.64 dB swell into the bar-10 line. The only groove onset under a voice. |
| **69.335** | First slam: drums 14.65 → 40.91 dB and high 17.52 → 38.71 dB inside one 1.45 ms frame, after a 0.3 s starve. Only slam in the first half. |
| **90.668** + | DROP 1B's kick-driven slam: drums 20.25 → 40.37 dB in one frame with the bass patch **gone** (31.2 → 4.8 dB) while the low band holds 34.5 dB. The only slam whose sub is the kick alone. |
| **118.372** | Speech with the rhythm section **completely absent** (drums −72.5, bass −74.0 dB) and the vocal carrying the mix (dominance −0.32 dB). |
| **138.295** + | The interlude's last sustained word, 0.37 s before the +41.85 dB bass re-entry — the track's only voice-to-bass handover. |
| **159.997** + | Build 2's drum re-entry (+15.80 dB step) **over an established bass groove** — build 1's 48.0 s entry rises out of sub+speech instead. |
| **179.850** + | The final spoken line **over the build-2 climax** (dominance −0.51 dB, drums at build level). Loud speech over a full riser occurs nowhere else. |
| **181.170** | The **0.32 s hard lowpass gate** before DROP 2: high band pinned at −29…−35 dB while broadband stays 29–35 dB. No other point in the track holds that band split. |
| **202.728** | DROP 2B's **dragged** slam — 64 ms after its bar line while a pickup sits exactly on the preceding 16th. The off-grid signature itself disambiguates it from DROP 1B, which is exactly on the bar. |
| **227.950** + | Outro breakdown: the music falls away **under the already-speaking voice**, mid-bar (low 32.07 → 12.10 dB). The only collapse under sustained speech. |
| **250.000** | Deep in the lowpassed tail: 5–12 kHz at **−60…−69 dB** while low holds ~22 dB. The only passage with that extreme spectral tilt. |

---

## 5. Web cross-check

| Source | Claim | Verdict on our file |
|---|---|---|
| [songbpm](https://songbpm.com/@inzo/overthinker), [Tunebat](https://tunebat.com/Info/Overthinker-INZO/3FuFfWcRmFkLtv7j3mQNY8), [gemtracks](https://www.gemtracks.com/resources/bpm-and-key/view-song.php?song=overthinker&artist=inzo&year=2018&id=4K9xid96G3YmIvQZXN9SXg) | **128 BPM**, G♯ major | **CONTRADICTED.** 128 BPM scores 0.424 vs 90.00's 2.473 in the comb sweep — no support at all. These aggregators quote three *different* Spotify IDs for the same title, so at least some entries are mis-tagged. **Audio wins.** |
| [songbpm — CloZee Remix](https://songbpm.com/@inzo/overthinker-clozee-remix) | 89 BPM | Consistent with ~90 for the family; supports 90 over 128. |
| [WhoSampled](https://www.whosampled.com/sample/779645/INZO-Overthinker-Alan-Watts-the-Art-of-Meditation-A-Person-Who-Thinks-All-the-Time/) | Samples Alan Watts, *"A Person Who Thinks All the Time"*, from *The Art of Meditation* (1998) | **CONFIRMED** — a spoken monologue dominates 0–26.7 s, 118.4–138.3 s and 226.7–245.3 s with vocal-stem dominance ≈ 0 dB. (Page itself returns HTTP 403 to automated fetch; claim taken from search result text.) |
| [Lyricsify LRC](https://www.lyricsify.com/lyrics/inzo/overthinker) | Track length **04:28** | **CONFIRMED** — our file is exactly **268.0 s = 4:28**, so we hold the same master. (LRC body 403-blocked; only the duration was recoverable.) |
| [moonlightrequisition](https://www.moonlightrequisition.com/post/overthinker), [riverbeats](https://riverbeats.life/alan-watts-overthinker-single/), [V13](https://v13.net/2022/12/drift-like-a-cloud-flow-like-water-with-inzos-single-ft-philosopher-alan-watts/) | Sample text *"A person who thinks all the time has nothing to think about except thoughts"*; "mellow melodic opening rising to a powerful drop" | **CONSISTENT** with the measured shape (26.7 s of speech-led ambience → build → slam at 69.3 s). No timestamps published anywhere. |

**No source anywhere publishes drop timestamps for this track.** Every landmark here is measured,
not borrowed. The one hard web/audio conflict (128 BPM) is resolved in favour of the audio, per the
standing rule, and the aggregators' inconsistent Spotify IDs explain it.

The briefed premise — Alan Watts monologue, long speech intro, melodic build, first drop, speech
interlude, second build, second drop, speech outro — is **confirmed in full**, with one refinement:
there are **four** slams, not two. Each main drop is followed 8 bars later by a distinct variant
(1B strips the bass patch; 2B is syncopated).

---

## Where the songbrain artifact was overridden

Source: `training_data/session_20260611_024652_auto-inzo-overthinker/songbrain.json`
(`analyzer_version` 2, grid stamped 2026-08-12, `grid.source: madmom_dbn`).

| # | Field | songbrain said | We publish | Why |
|---|---|---|---|---|
| 1 | `bpm.global` | **89.1** | **90.000** | 89.1 is the median of a drifting grid. The comb sweep, autocorrelation, 112-s phase-lock and a 295-onset robust fit all give 90.000 ± 0.005. |
| 2 | `bpm.variable` | **true** (sd 4.903, curve swinging 90.67 → 74.9) | **false — constant** | The swing is *tracker drift, not music*. One constant grid explains 47–226 s with per-section median residuals of −0.5…+3.6 ms. The reported 74.9–77.1 BPM excursions at 150–165 s and 230–267 s are exactly where madmom loses the pulse in the ambient passages. |
| 3 | `grid.grid_confidence` | **1.0**, `fault_rate 0.0` | grid rebuilt from scratch | `fault_rate` compares each IBI to a *local* median, so a slow drift is invisible to it — the documented blind spot. Against the true grid, madmom's sd is 186.7 ms over 228–268 s. |
| 4 | Drop 1 `t` | **69.3348** | **69.333** | Agrees to 2 ms. ✅ Kept, re-derived independently. |
| 5 | Drop 2 `t` | **90.6623** | **90.668** | Agrees to 6 ms. ✅ Kept, re-derived independently. |
| 6 | Drop 3 `t` | **181.3246** | **181.335** | Agrees to 10 ms. ✅ Kept, re-derived independently. |
| 7 | Drop 4 `t` | **202.7334** | **202.728** | Agrees to 5 ms. ✅ Kept — and we add the finding that it sits **65 ms off its bar line** while the other three are on-grid. |
| 8 | Drop 1 `confidence` | **medium** | **high** | Six independent estimators bracket it within 8 ms; the drums stem steps +24.08 dB. |
| 9 | `segments` | 12 segments; **"drop" labelled 64.01–114.58** | drop 1 = **69.333–114.665** | The segment start is **5.3 s early**. At 64.01 s the drums stem sits at **3.26 dB** versus **34.30 dB** just after the slam — a 31 dB gap — and the bass patch is still playing (27.60 dB). 64.01 s is inside build 1; the slam is at 69.333 s. |
| 10 | `segments[3]` | 26.66–50.92 labelled **"breakdown"** | **sub groove** (bars 10–18), then **build 1** from bar 18 | Mislabelled: low band is 30.9 dB and bass stem 31.0 dB here — this is the groove establishing, not a breakdown. |
| 11 | `segments` 138.66–170.67 | **"breakdown"** | **rebuild** (bars 52–60) + **build 2** (bars 60–68) | Low band 30.9 dB, bass 31.1 dB — full groove, not a breakdown. |
| 12 | `vibe.vocal_available` | **false**, `vocal_frac: null` | **speech is the track's spine** | No vocal analysis was run, so songbrain has **zero** speech landmarks for a track built on a spoken monologue. We add 9 speech landmarks. |
| 13 | Speech landmarks | **none** | **9** | The emotional crux — the final line at 179.850–181.013 s immediately before the main drop — was entirely absent. |

**Net:** the artifact's four drop *times* were sound (all within 10 ms) and are corroborated; its
**tempo, tempo-stability flag, grid confidence, three segment labels and the entire speech layer**
were wrong or missing and are replaced.

---

## Reproducing

```
.venv/Scripts/python.exe        # librosa 1.0.0, soundfile, scipy 1.17.1, torch 2.12.0+cpu, demucs 4.0.1, beat_this
.venv-mm/Scripts/python.exe     # madmom 0.17.dev0 / numpy 1.26.4 sidecar
```

madmom was invoked through the proven path — `songbrain/madmom_worker.py` with a jobs JSON
(`DBNDownBeatTrackingProcessor(beats_per_bar=[4], fps=100, min_bpm=70, max_bpm=200)`), 84.3 s runtime.
Stems came from `demucs.apply.apply_model` called directly: the `demucs.separate` CLI **fails on this
machine** with `ImportError: TorchCodec is required for save_with_torchcodec`, so stems must be
written with `soundfile` rather than `torchaudio.save`.
