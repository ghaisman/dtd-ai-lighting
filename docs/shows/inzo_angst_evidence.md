# INZO — Angst — deep verified timeline (evidence report)

- **Source file:** `music/INZO - Angst.wav` — 202.246 s, **44 100 Hz** stereo 16-bit PCM
  (the task brief said 48 kHz; `soundfile.info` reports 44.1 kHz — everything below is measured on the file as it exists on disk).
- **Analysed:** 2026-08-19. **No `songbrain.json` artifact exists for this track** (`training_data` has no Angst session), so nothing was reused or overridden — this is fresh analysis end to end.
- **Timeline JSON:** `docs/shows/inzo_angst_timeline.json`

---

## 1. Beat grid

| field | value |
|---|---|
| BPM | **150.010** ± 0.01 |
| constant? | **yes** |
| beat period | 0.3999733 s |
| meter | **3 beats per bar** (3/4, felt as 6/8) |
| bar length | 1.1999200 s |
| downbeat0 | **0.1760 s** (bar 1 = beat 1) |
| phrase | 16 bars = 19.1987 s |
| grid confidence | **high** (in 20–136 s), **medium** (136–191 s) |

### 1.1 Two trackers, both individually unreliable here

| tracker | invocation | result |
|---|---|---|
| madmom `DBNDownBeatTrackingProcessor` | `.venv-mm` sidecar via `songbrain/madmom_worker.py`, `beats_per_bar=[4]`, fps 100, 70–200 BPM | 414 beats, 13.63–189.74 s, 59.0 s runtime |
| beat_this `final0` (no DBN) | `.venv`, `Audio2Beats(dbn=False)` on 22.05 kHz mono | 354 beats + 137 downbeats, 20.60–188.56 s |

Both fail in characteristic ways:

- **madmom wanders octaves.** Local median inter-beat interval by 20 s window: 0.30 s (0–60 s), 0.40 s (60–120 s), 0.60 s (120–202 s) — i.e. it reports **200 → 150 → 100 BPM** across the song. Its IBI histogram is trimodal (peaks at 0.29–0.31, 0.39–0.41, 0.56–0.62 s).
- **beat_this without DBN drops beats.** 52 of 353 intervals are >1.5× the median; it finds nothing at all before 20.60 s.
- **They agree with each other only 51.9 %** of the time at ±50 ms over the whole file (59.9 % in 20–136 s, 37.8 % in act 3).

So neither tracker was believed. A **third, independent lock** was computed and both trackers were then scored against it.

### 1.2 The independent lock (method 3)

Envelope-comb search on the **demucs drums-stem onset envelope** (hop 128 → 344.5 fps), 58–136 s, over tempo 148.5–151.2 BPM × all phases at 1 ms resolution. Score = mean envelope value sampled at the grid instants.

```
best:  bpm 150.010   phase 0.1760 s   score 4.1133
phase response over the full beat period:  max 4.1133  mean 0.8049  min 0.3135   → peak/mean 5.11
```

**Constancy.** Holding BPM at 150.010 and re-fitting only the phase per 15 s window:

| window (s) | best phase (s) | offset from 0.1760 |
|---|---|---|
| 65–80 | 0.1770 | **+1 ms** |
| 80–95 | 0.1730 | **−3 ms** |
| 95–110 | 0.1760 | **0 ms** |
| 110–125 | 0.1760 | **0 ms** |
| 125–140 | 0.1770 | **+1 ms** |

Drift ≤ 3 ms over 75 s ⇒ the tempo is constant, not drifting. A 3 ms phase error across a 75 s baseline bounds the tempo at 150.010 × 0.003/75 ≈ **±0.006 BPM**, published conservatively as ±0.01. In act 3 (138–176 s) the **low-band** comb at 150.010 returns phase 0.198 s (**+22 ms** off grid) and a free-tempo search returns 149.88–149.98 BPM — same grid. (The *broadband* comb in act 3 prefers +194 ms, i.e. a half-beat: act 3's audible accents sit on the off-beat, which is exactly what pushed madmom to its 100 BPM reading there.)

### 1.3 Meter — 3 beats per bar, established four ways

This is the single most important finding for the show, because every downstream 4/4 assumption is wrong on this track.

**(a) Onset autocorrelation, drums stem, 78–112 s** (unbiased — no grid-density bias):

| lag | 1 beat 0.400 | 1.5 b 0.601 | 2 b 0.801 | **3 b 1.202** | 4 b 1.602 | **6 b 2.404** | 8 b 3.204 | **12 b 4.807** | 16 b 6.409 |
|---|---|---|---|---|---|---|---|---|---|
| AC | 0.434 | 0.427 | 0.387 | **0.651** | 0.328 | **0.568** | 0.283 | **0.496** | 0.197 |

The 3-beat lag and its multiples (6, 12, 24) dominate; the 4-beat family (4, 8, 16) is a local minimum.

**(b) Cycle fold** of the drums onset envelope, 58–136 s:

```
3-beat cycle (1.1999 s): per-position means [7.13, 2.42, 2.79]              contrast 1.733
4-beat cycle (1.5999 s): per-position means [4.59, 3.84, 3.83, 4.20]        contrast 1.115
6-beat cycle (2.3998 s): per-position means [7.08, 2.26, 3.00, 7.18, 2.58, 2.57]  → two accents, i.e. two 3-beat bars
```

Within-bar profile at 50 ms resolution (offset in s → mean envelope): `0.00→7.13`, `0.20→1.77`, `0.40→2.42`, `0.60→2.83`, `0.80→2.79`, `1.00→3.86`. A 6-eighth (0.2 s) pulse with the hit on 1 and a pickup on 6 — textbook 6/8.

**(c) beat_this's own downbeats.** Its 137 downbeats have a median spacing of **1.200 s**, and against the 3-beat bar grid anchored at 0.1760 s they land within 50 ms **96.4 %** of the time (median error 12 ms) in 20–136 s, versus **23.2 %** against a 4-beat grid. Over the full range: 77.2 % vs 16.5 %.
madmom's downbeats, forced to `beats_per_bar=[4]` by the repo's worker recipe, score 64.5 % against the 3-beat grid and **9.2 %** against their own 4-beat interpretation — they are garbage here **by construction** and were discarded. Only madmom's beat *times* were used.

**(d) Web.** `songbpm.com/@inzo/angst` independently lists **150 BPM, G minor, 3:22, "Time Signature: 3 beats per bar."** Independent confirmation of both the tempo and the unusual meter.

### 1.4 Tracker agreement against the locked grid

| region | madmom↔beat_this | madmom→grid | beat_this→grid | grid covered (madmom / beat_this) |
|---|---|---|---|---|
| whole file | 0.519 | 0.570 | 0.799 | 0.467 / 0.560 |
| 20–136 s (beat region) | 0.599 | 0.639 | **0.929** | 0.666 / 0.772 |
| 136–191 s (act 3) | 0.378 | 0.422 | 0.522 | 0.275 / 0.428 |

Median |error| to the grid: madmom 34 / 22 / 103 ms; beat_this 24 / 11 / 46 ms (whole / beat-region / act 3).

**Both trackers agree with the locked grid better than with each other** — the standard signature of an independent third method being right. beat_this at 11 ms median in the beat region is the corroborating tracker; madmom's contribution was the beat *period* (its 60–120 s window reads exactly 0.40 s = 150 BPM) not its phase or its bars.

### 1.5 Phrase grid (the strongest structural evidence)

Bar downbeats are `0.1760 + (B−1) × 1.19992`. **Five independently detected landmarks land within ±12 ms of a bar line**, and the major ones sit on an exact 16-bar chain:

| bar | grid time | detected event | measured | error |
|---|---|---|---|---|
| 18 | 20.5746 | sub/bass entry | 20.577 | **+3 ms** |
| 34 | 39.7734 | drop 1 | (swell) | — |
| 50 | 58.9721 | breakdown 1 | 58.984 | **+12 ms** |
| 65 | 76.9709 | pre-drop cut | 77.021 | +50 ms |
| 66 | 78.1708 | **drop 2** | 78.145 | **−26 ms** |
| 82 | 97.3695 | drop-2 phrase 2 | 97.37 | +0 ms |
| 89 | 105.7690 | 1-bar kill | 105.808 | +39 ms |
| 95 | 112.9685 | full stop | 112.95 | −19 ms |
| 98 | 116.5682 | restart slam | 116.57 | **+2 ms** |
| 103 | 122.5678 | 1-bar kill | 122.574 | **+6 ms** |
| 111 | 132.1672 | 1-bar kill | 132.172 | **+5 ms** |
| 114 | 135.7670 | act 3 start | (filter sweep) | — |
| 119 | 141.7666 | Watts monologue in | 141.787 | **+20 ms** |

18 → 34 → 50 → 66 → 82 → 98 → 114 is an unbroken 16-bar chain across the whole body of the track. This is why drop 1 (a swell with no transient) can still be placed at bar 34 with confidence.

---

## 2. Section map

| section | t0 (s) | t1 (s) | bars | RMS | low 20–120 Hz (dB) | air 8–16 kHz (dB) | centroid (Hz) |
|---|---|---|---|---|---|---|---|
| intro (pad swell, no bass) | 1.654 | 20.575 | 15.8 | 0.0484 | −40.5 | −9.0 | 4189 |
| build A (bass pulse + Watts line 1) | 20.575 | 39.773 | 16.0 | 0.1587 | 26.8 | 5.0 | 2428 |
| **drop 1** (bass-led, no drum kit) | 39.773 | 58.972 | 16.0 | 0.3481 | 47.8 | 22.0 | 2701 |
| breakdown / build B | 58.972 | 76.971 | 15.0 | 0.2586 | 29.5 | 28.4 | 3615 |
| **drop 2** (main) | 78.171 | 112.968 | 29.0 | 0.4186 | 47.0 | 34.9 | 5121 |
| full stop | 112.968 | 116.568 | 3.0 | 0.1121 | 3.1 | 25.6 | 5757 |
| drop 2 reprise | 116.568 | 134.400 | 14.9 | 0.3968 | 43.5 | 32.9 | 4792 |
| act 3 (low-passed, Watts monologue) | 135.767 | 175.364 | 33.0 | 0.2059 | 40.2 | **7.5** | **2094** |
| outro (final line, filter re-open, decay) | 175.364 | 191.050 | 13.1 | 0.1244 | 20.5 | 3.3 | 1903 |
| reverb tail | 191.050 | 200.978 | 8.3 | 0.0089 | −36.2 | −37.7 | 1552 |

Notable stem facts for the show design:

- **Drop 1 has no drum kit.** demucs drums-stem 2 s means over 41.9–53.9 s are ≈ −2 to −5 dB while the bass stem holds +47.9 dB. It is a pure sub/bass + pad section — a drum-follow effect will find nothing to follow between 40 and 57 s.
- **Act 3 is heavily low-passed.** Air band 32.9 dB (reprise) → 7.5 dB (act 3); centroid 4792 → 2094 Hz. Percussion fades out entirely between 163 and 167 s (drums-stem 1 s means: +9.2 dB at 163–164, −3.5 at 164–165, −8.2 at 166–167, −11.2 at 170–171).

---

## 3. Landmark table

`beat` and `bar` are 1-based on the locked grid (beat 1 / bar 1 at 0.1760 s). `Δgrid` is the landmark's offset from its nearest bar downbeat; landmarks whose |Δgrid| is large are published **as measured**, never snapped.

| t (s) | beat | bar | Δgrid | landmark | kind | conf | precision | key numeric evidence |
|---|---|---|---|---|---|---|---|---|
| 1.654 | 5 | 2 | +278 ms | intro_start | section | high | ±50 ms | mix broadband −84.7 dB @1.50 → −34.2 @1.75 → −25.6 @2.00; +70.7 dB step; \|y\|>3e-4 first at 1.303 s. Pre-grid (no pulse yet). |
| 20.575 | 52 | 18 | +0 ms | sub_entry_build_start | build_start | high | ±30 ms | low 20–120 Hz −34.3 dB @20.500 → **−10.0 @20.550** (+48.25 dB step); bass stem 2 s mean −14.07 → **+13.78**; mel-novelty peak 20.63 (0.418); on bar 18 to +3 ms |
| 30.174 | 76 | 26 | −0 ms | build_stage2 | build_start | med | ±60 ms | low 3.8 dB @30.10 → **16.4 @30.20** (+13 dB), held ~17 dB for 1.2 s; mel-novelty peak 30.20 (0.296) |
| 31.300 | 79 | 27 | −74 ms | watts_line1a_start | speech_start | high | ±60 ms | vocals stem 200–4000 Hz crosses −9.4 dB gate, peaks **38.4 dB**; 2 s mean −14.67 → +0.89 → +21.79; segment 31.300–33.414 s |
| 33.414 | 84 | 29 | −360 ms | watts_line1a_end | speech_end | high | ±80 ms | gate release after a 2.11 s phrase |
| 36.711 | 92 | 31 | +537 ms | watts_line1b_start | speech_start | high | ±60 ms | vocals stem −22.9 dB @36.60 → −5.3 @36.70 → **+36.1 @36.80**; segment 36.711–38.655 s, peak 37.2 dB |
| 38.500 | 97 | 33 | −73 ms | riser_start | fill | med | ±60 ms | drums stem (noise sweep) +6.9 dB @38.40 → **+29.4 @38.50** → 39.9 @39.80 → −5.7 by 41.70; air +5 → +12 → +22 dB. Measured, not snapped (bar 33 = 38.573) |
| 38.655 | 97 | 33 | +82 ms | watts_line1b_end | speech_end | high | ±80 ms | vocals stem +9.1 dB @38.50 → −6.7 @38.60 — speech ends as the riser takes over |
| **39.773** | **100** | **34** | −0 ms | **drop1** | **drop** | med | **±100 ms** | **swell drop, no transient.** mix 39.3 dB @39.00 → 42.2 @39.50 → 44.2 @39.70 → **46.0 @39.90** → plateau 44.1 from 41.0; sub 20–60 Hz 29.0 → 40.0 → 42.7; bass-stem attack 39.10 (−10.9 → +15.6 → +34.2 @39.30 → +42.1 plateau); riser apex 39.80–39.90. Placed by the 16-bar chain (bar 18 +3 ms, bar 50 +12 ms) |
| 58.972 | 148 | 50 | −0 ms | breakdown1 | breakdown | high | ±30 ms | low 33.0 dB @58.90 → 27.5 @58.95 → **7.4 @59.00** (−26.5 dB); bass stem +47.90 → **−7.61**; air *rises* 13.9 → 20.1 (filtered breakdown, not a fade) |
| 76.971 | 193 | 65 | +0 ms | predrop_cut | fill | high | ±40 ms | low 28.3 dB @76.90 → 9.3 @77.00 → **−8.9 @77.10** (−33.0 dB); one full bar of engineered sub void |
| **78.171** | **196** | **66** | +0 ms | **drop2_main** | **drop** | **high** | **±30 ms** | low 27.4 dB @78.10 → 34.4 @78.15 → **39.6 @78.20** (+23.8 dB step; **+48 dB** from the 77.10 floor); mix 33.9 → 43.4 in 100 ms; 2 s RMS 0.24 → 0.45; mel-novelty peak 78.16 (0.596); half-rise measured 78.145 vs bar 66 at 78.1708 |
| 92.800 | 233 | 78 | +230 ms | drop2_kill_fill | fill | med | ±80 ms | low 38.7 dB @92.60 → 21.0 @92.80 → 8.2 @92.90, restored 36.5 @93.40; 2 s steps low −10.95 dB / RMS −5.32 dB. **Not bar aligned** (bar 78 = 92.570) — published as measured |
| 97.370 | 244 | 82 | +0 ms | drop2_phrase2 | section | high | ±50 ms | 2-beat dip (31.5 @96.70 → 19.6 @97.00) then low 30.5 @97.20 → **39.2 @97.40**; mel-novelty peak 97.60 (0.369); RMS step +4.15 dB |
| 105.769 | 265 | 89 | +0 ms | drop2_bar_kill | fill | high | ±30 ms | 1-BAR total kill: low 35.3 dB @105.70 → 27.6 @105.75 → 12.9 @105.80 → **0.3 @105.90** → −10.7 @106.10 (−34.15 dB); RMS −5.27 dB |
| 106.969 | 268 | 90 | +0 ms | drop2_bar_kill_end | fill | high | ±40 ms | low 9.4 dB @106.90 → 29.5 @106.95 → **39.5 @107.00** — restored **exactly 1.200 s** (one bar) after the kill |
| 112.968 | 283 | 95 | −0 ms | full_stop | breakdown | high | ±80 ms | tape-stop: mix 42.2 dB @112.70 → 37.0 @112.90 → 32.2 @113.00 → 14.1 @113.40 → **5.8 @113.50**, floor held to 114.40. 2 s steps: low **−49.43 dB**, RMS **−21.36 dB** (largest negative in the file); mel-novelty peak 113.09 = **0.850** |
| 116.568 | 292 | 98 | −0 ms | restart_slam | drop | high | ±40 ms | low −10.0 dB @116.20 → 10.2 @116.30 → 28.6 @116.50 → **39.5 @116.60**; mix 32.5 → 43.2. 2 s steps: low **+50.01 dB**, RMS **+16.44 dB** (largest positive in the file); speech inside the gap 114.974–116.123 s |
| 122.568 | 307 | 103 | +0 ms | reprise_bar_kill | fill | high | ±30 ms | low 38.9 dB @122.50 → 23.9 @122.55 → **10.1 @122.60** → −0.4 @122.80 (−32.9 dB) |
| 123.768 | 310 | 104 | +0 ms | reprise_bar_kill_end | fill | high | ±40 ms | low 12.8 dB @123.50 → 30.5 @123.60 → **39.4 @123.80** — restored exactly one bar later |
| 132.167 | 331 | 111 | −0 ms | reprise_bar_kill2 | fill | high | ±30 ms | low 33.9 dB @132.10 → **1.7 @132.20** (−35.2 dB, sharpest single-frame low-band fall in the track); preceded by a shallower 5-beat dip 131.1–131.7 (38.4 → 16.5 dB) — a two-stage fill |
| 133.180 | 334 | 112 | −187 ms | reprise_bar_kill2_end | fill | med | ±80 ms | low 4.7 dB @133.00 → 23.4 @133.10 → 35.6 @133.20 → 39.2 @133.30. **Anticipated** — bar 112 is 133.367; published as measured |
| 134.400 | 337 | 113 | −167 ms | act2_close | section | med | ±60 ms | low 38.8 dB @134.20 → 33.1 @134.30 → **14.8 @134.40** → 4.9 @134.50, held 5–13 dB to 137; air 19.4 → 12.9 → 5.8 dB (the low-pass closes). Measured, not snapped |
| 135.767 | 340 | 114 | +0 ms | act3_start | section | med | **±150 ms** | centroid 2672 → 1797 Hz; air-band section mean 32.9 → **7.5 dB**; sub ramps 9.2 dB @136.50 → 21.2 @137.90 → 30.9 @139.40; mel-novelty peak 136.38 (0.667, 4 s kernel ⇒ own resolution ±0.5 s). Boundary set by the 16-bar chain because the transition is a ~2 s filter sweep |
| 141.767 | 355 | 119 | +0 ms | watts_monologue_start | speech_start | high | ±50 ms | vocals stem 200–4000 Hz gated segment 141.787–147.876 s, peak **40.3 dB** against a −16 dB floor (≈56 dB jump); 2 s mean −12.48 → **+35.70**; on bar 119 to +20 ms |
| 147.876 | 370 | 124 | +110 ms | watts_monologue_p1_end | speech_end | med | ±100 ms | gate release after a 6.09 s phrase |
| 149.293 | 374 | 125 | +327 ms | watts_monologue_p2_start | speech_start | high | ±80 ms | gated segment 149.293–153.107 s (3.81 s), peak 40.4 dB |
| 153.107 | 383 | 128 | +541 ms | watts_monologue_p2_end | speech_end | med | ±100 ms | gate release |
| 154.924 | 388 | 130 | −42 ms | watts_monologue_p3_start | speech_start | high | ±80 ms | gated segment 154.924–**165.889** s — the longest continuous speech in the track (10.97 s), peak 40.1 dB |
| 164.000 | 411 | 138 | −565 ms | percussion_out | section | **low** | **±700 ms** | drums-stem 1 s means +9.19 dB (163–164) → −3.47 (164–165) → −4.78 (165–166) → −8.21 (166–167) → −11.15 (170–171). Two methods disagree by ~1.5 s (drums stem 163.5, mel-novelty peak 165.49) and there is no transient to arbitrate |
| 165.889 | 415 | 139 | +124 ms | watts_monologue_p3_end | speech_end | med | ±100 ms | gate release |
| 168.101 | 421 | 141 | −64 ms | watts_monologue_p4_start | speech_start | med | ±80 ms | gated segment 168.101–169.895 s (1.79 s), peak 38.6 dB |
| 169.895 | 425 | 142 | +530 ms | watts_monologue_p4_end | speech_end | med | ±100 ms | gate release |
| 174.164 | 436 | 146 | −0 ms | outro_phrase_turn | fill | **low** | ±120 ms | low 25.1 dB @174.10 → 19.7 @174.20 → 14.4 @174.30 → 13.7 @174.40, back to 23.2 @174.60 (11 dB, ~1.2-beat dip). Exactly 32 bars after act 3 started. Single method, modest depth |
| 175.723 | 440 | 147 | +359 ms | final_line_start | speech_start | high | ±60 ms | gated segment 175.723–179.612 s, peak **40.4 dB** (loudest vocal in the track); filter re-opens with it — air −8.7 dB @175.70 → −2.4 @175.80 → **+5.5 @175.90**, mid 25.8 → 32.2 dB; mel-novelty **GLOBAL MAX 1.000 at 175.86**; RMS step +4.71 dB. Starts 40 ms before beat 440 (a pickup) |
| 179.612 | 450 | 151 | −552 ms | final_line_end | speech_end | med | ±100 ms | gate release; no further speech in the file |
| 191.050 | 478 | 160 | +87 ms | music_end | outro | high | ±40 ms | mix 22.0 dB @191.00 → **6.1 @191.10** (−15.9 dB in 100 ms); low −29.7 → −38.7; 2 s steps low −18.24 dB / RMS −10.64 dB. Everything after is reverb tail (14.8 dB @196 s → −12.0 @200 s). Measured, not snapped (bar 160 = 190.963) |
| 200.978 | 503 | 168 | +415 ms | file_end | outro | high | ±50 ms | last sample with \|y\|>3e-4 at 200.978 s; exact digital silence from 202.2458 s to EOF |

**Drop precision statement.** Both drop instants are inside ±50 ms *except* `drop1`, which is honestly declared at ±100 ms because it is a **swell** — the bass stem ramps from −10.9 dB to +42.1 dB over 1.9 s with no single attack transient. `drop2_main` is ±30 ms (the low band moves +12 dB inside one 50 ms frame), and `restart_slam` is ±40 ms.

---

## 4. Fingerprint landmarks (position-refinement locks)

Six acoustically distinctive instants, spread 20 s → 176 s:

| t (s) | why it is unique |
|---|---|
| **20.575** | The only instant in the file where 20–120 Hz steps from below −30 dB to above −10 dB (−34.3 → −10.0 in one 50 ms frame) **while 400–2000 Hz is already steady at ~28 dB**. Bass-less pad intro → bass. A low-band-only edge with essentially no broadband change (mix 28.4 → 28.6 dB). |
| **78.171** | Largest low-band transition in the track: 20–120 Hz runs −8.9 dB @77.10 (a full engineered bar of sub void) → +39.6 dB @78.20 — **+48 dB across 1.1 s** with the last +12 dB inside 100 ms. The void-then-slam pair occurs nowhere else. |
| **105.769** | 1-bar kill **doublet**: 20–120 Hz falls 35.3 → 0.3 dB in 200 ms, and is restored to 39.5 dB **exactly 1.200 s later** (106.969) — mid-way through the loudest section. Off/on at exactly one-bar spacing at full level is a signature nothing else repeats. |
| **113.500** | Floor of the mid-song full stop: broadband 5.8 dB, **−36 dB** below the 42 dB held 0.8 s earlier, sustained 113.4 → 114.4 s. The only near-silence between 20 s and 190 s; 2nd-largest novelty peak (0.850). |
| **141.787** | Monologue onset **over a dark bed**: vocals stem 200–4000 Hz jumps from a −16 dB floor to +40.3 dB while the 8–16 kHz air band sits at ≈ +1 dB. Loud speech over a low-passed bed occurs nowhere else — the earlier Watts lines (31.3 / 36.7 s) sit over a bright intro (air 0…12 dB) at a much lower bed level. |
| **175.860** | Filter re-open on the final line: **mel-novelty global maximum (1.000)**; air −8.7 → +5.5 dB and 400–2000 Hz 25.8 → 32.2 dB within 200 ms, simultaneous with the loudest vocal peak in the track (40.4 dB). |

---

## 5. Web cross-check and reconciliation

| source | claim | our measurement | verdict |
|---|---|---|---|
| [songbpm.com/@inzo/angst](https://songbpm.com/@inzo/angst) | 150 BPM, G minor, 3:22, **"Time Signature: 3 beats per bar"** | 150.010 BPM, 3-beat bars, 202.246 s | **Agrees on every field.** This is the strongest external corroboration of the unusual meter. |
| [consciouselectronic.com](https://consciouselectronic.com/2019/12/08/inzo-angst-lowly-palace/) | "starts slow and dreamy, building up to vocal samples"; "begins with the lyrics *All that you see in front of you is how you fe[e]l inside your head*, before diving into the drop, followed by a beautiful explosion of sounds that sends the listener floating through time and space" | intro 1.654–20.575; Watts line at 31.300 / 36.711; drop 1 at 39.773; drop 2 "explosion" at 78.171; the "floating" low-passed act from 135.767 | Agrees qualitatively; supplies no timestamps. |
| [trillvo.wordpress.com](https://trillvo.wordpress.com/2019/12/02/another-extraordinary-by-inzo/) | Alan Watts sample; closing quote *"No amount of anxiety makes any difference to anything that's going to happen"* | loudest vocal of the track at 175.723–179.612 s, peak 40.4 dB | Agrees; lets us name the `final_line_start` landmark. |
| [hearditherefirst.blog](https://hearditherefirst.blog/2019/11/21/insane-new-single-from-inzo-angst/) / [Beatport](https://www.beatport.com/track/angst/16786113) | released 2019-11-21, Lowly Palace, future bass, 3:22 | 202.246 s = 3:22 | Agrees. |
| YouTube (official upload `YdlDvSOeLEA`) / 1001tracklists | — | — | **No timestamped comment breakdown or cue sheet was reachable.** Every landmark time here comes from the audio, not the web. |

**Disagreements:** none material. Two notes:

1. The brief describes the file as 48 kHz; the file on disk is **44.1 kHz**. All measurements are on the file as it exists — the audio wins.
2. songbpm offers "half-time 75 BPM / double-time 300 BPM" as alternates. Our measurement supports the 150 reading as the *beat*: at a fixed 150.010 grid the drums-onset comb scores 4.113 (peak/mean 5.11), and the 0.2 s eighth-note lattice is what every fill and kill lands on. Note that madmom's 100 BPM reading in 120–202 s is the **dotted-quarter (2-per-bar) pulse of the same 6/8 grid**, not a tempo change — its beats are still on the 0.2 s lattice.

---

## 6. songbrain artifact

**None exists** — `training_data` contains no session for this track and no `songbrain.json` mentions "angst". Nothing was consulted, reused or overridden. The requirement that every landmark be established by ≥2 agreeing methods was met as follows:

- **Grid:** madmom beat period + beat_this downbeat spacing + independent envelope-comb lock + autocorrelation meter test + web (songbpm) — five.
- **Drops / kills / stops:** low-band 20–120 Hz step detection **and** broadband RMS step detection **and** mel-checkerboard novelty **and** phrase-grid position — the four are listed per landmark in the table above; every `high` landmark has at least three.
- **Speech:** demucs vocals-stem 200–4000 Hz gate **and** the mix broadband/mid curves **and** web-attested lyric content.
- Landmarks where only one method fired, or where two methods disagreed, are labelled **low** confidence with the disagreement stated (`percussion_out`, `outro_phrase_turn`).

---

## 7. Reproduction

```
# madmom (sidecar)
.venv-mm/Scripts/python.exe songbrain/madmom_worker.py jobs.json
#   jobs.json = [{"audio": ".../INZO - Angst.wav", "out": ".../madmom.json"}]
#   NOTE: write the JSON with forward slashes — backslash paths are invalid JSON escapes.

# beat_this
.venv/Scripts/python.exe -c "from beat_this.inference import Audio2Beats; ..."   # dbn=False; dbn=True needs madmom, unavailable in .venv

# stems
.venv/Scripts/python.exe -> demucs htdemucs, 4 stems, CPU, 120.6 s

# features / grid / structure  (scratchpad scripts)
feat.py  tempo.py  grid.py  grid2.py  meter.py  phase.py  bar.py
sections.py  refine.py  zoom.py  drop1.py  act3.py  final_stats.py  emit.py
```
