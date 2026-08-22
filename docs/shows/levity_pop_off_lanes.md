# GRiZ x Levity - Pop Off · LANE SHEET

**Generated** 2026-08-21T14:15:20 by `tools/transcribe_lanes.py` · **grid** 142.0000 BPM, bar 1.6901 s, 1/16 0.1056 s, downbeat0 0.0374 s (verbatim from the annex, never re-estimated).

This is the note-resolution transcription the choreography is authored against (RL-BRIEF §4.7, L5). Every step string below is directly copy-pasteable into a `lasers.pattern` cue's `steps` field.

## How to read it

| symbol | meaning |
|---|---|
| `.` | rest |
| `x` | full hit at the lane's `hit` value (`lvl` >= 0.85) |
| `1`–`9` | scaled hit — `base + (hit − base)·n/9`, n = the onset's measured LOUDNESS `lvl` (its band level between the lane's gate and its p98), not the detector's excitement |
| `+` | **two onsets in one 16th slot** — 32nd activity; the exact times are in §4 |

A bar row is 16 characters = one bar of 4/4 at 142.000 BPM (4 beats, 16 sixteenths, one step = 105.6 ms). The BEAT columns are 0/4/8/12; every other column is an off-beat sixteenth.

**Off-grid law (RL-BRIEF L11).** Any onset whose residual exceeds 25 ms is authored to `at.t_s`, not to the step. Those are listed per bar in §4 and flagged `offgrid` in the annex.

## 1. Method agreement — what you are trusting

* **M1** — band superflux on the raw mix (this file, 344.531 fps, per-lane 1024/2048 window)
* **M2** — band superflux on the htdemucs stem (this file, 344.531 fps)
* **M3** — madmom CNNOnsetProcessor on the htdemucs stem (.venv-mm, 100 fps)
* **M4** — madmom CNNOnsetProcessor on the raw mix — referee only

An onset is published only when ≥ 2 of M1/M2/M3 fire within 40 ms. M1 and M3 share no code and no pre-processing.

| lane | published | 3/3 high | 2/3 med | 1 strong (low) | mean agree | 3/3 % | median inter-method spread | median &#124;res&#124; vs 1/16 | off the 1/16 step | truly off-grid | rejected |
|---|---|---|---|---|---|---|---|---|---|---|---|
| **kick** | 251 | 169 | 82 | 0 | 2.67 | 67.3 | 20.3 ms | 13.3 ms | 26 (10.4 %) | 9 (3.6 %) | 435 |
| **snare** | 526 | 166 | 360 | 0 | 2.32 | 31.6 | 2.9 ms | 5.4 ms | 29 (5.5 %) | 1 (0.2 %) | 261 |
| **wub** | 407 | 159 | 248 | 0 | 2.39 | 39.1 | 12.0 ms | 13.5 ms | 112 (27.5 %) | 9 (2.2 %) | 466 |
| **vocal** | 219 | 124 | 95 | 0 | 2.57 | 56.6 | 4.9 ms | 9.9 ms | 50 (22.8 %) | 4 (1.8 %) | 109 |
| **lead** | 385 | 231 | 154 | 0 | 2.60 | 60.0 | 4.2 ms | 4.4 ms | 46 (11.9 %) | 7 (1.8 %) | 375 |

**Where the notes actually sit.** A hit on a 32nd is 42 ms off the 1/16 grid by construction — that is a subdivision, not sloppiness. The `sub` column below is the finest authorable position each onset matches (1/64 is never a candidate: RL-fixture-envelope §3.6). "Truly off-grid" above means off EVERY one of them — those are the hits RL-BRIEF L11 wants authored to `at.t_s`.

| lane | on 1/16 | on 1/12 (8th T) | on 1/24 (16th T) | on 1/32 | off everything | median &#124;res&#124; vs its own subdivision |
|---|---|---|---|---|---|---|
| kick | 192 | 23 | 17 | 10 | 9 | 12.4 ms |
| snare | 494 | 12 | 1 | 18 | 1 | 5.3 ms |
| wub | 227 | 43 | 63 | 65 | 9 | 8.9 ms |
| vocal | 137 | 16 | 27 | 35 | 4 | 6.8 ms |
| lead | 305 | 21 | 29 | 23 | 7 | 4.2 ms |

| lane | role in the lane map (RL-BRIEF L5) | raw detections M1 / M2 / M3 |
|---|---|---|
| kick | T1 aperture stab (RL-BRIEF L5) | 689 / 251 / 190 |
| snare | T3 gate chop | 568 / 612 / 312 |
| wub | T2 size_follow / T1 stab | 679 / 420 / 372 |
| vocal | T6 yflip cut / freeze boundary | 206 / 173 / 395 |
| lead | T4 colour stab / T5 x-step | 572 / 290 / 557 |

## 1.1 What the transcription found that the landmark table does not say

* DROP 2 IS NOT ON A DOWNBEAT AND THE LANES MUST SHOW IT. The annex places it at 43.1556 s = beat 3 of bar 26, half a bar (845 ms) ahead of the bar-27 phrase line, and 19.6 ms behind that half-bar. In lane-sheet numbering (0-based bars) that is bar 25, step 8. Any cue authored to a bar line here fires 845 ms late. The batch songbrain artifact made exactly that mistake (43.9786 s).
* THE SUB IS ~29 ms BEHIND THE TRANSIENT AT EVERY IMPACT. Measured on the raw waveform with a zero-phase filter and a centred window, the <150 Hz 50 % crossing lands +28.9 ms after the broadband attack at bars 33/51/53/61/83/103/105/111/113 (sd 0.3 ms); drop 1 is the only exception at +9.6 ms. It is a property of the sub sound, not of the analysis - the figure moves with the filter corner (+44 ms at 80 Hz, +26.6 ms at 200 Hz) and with the crossing fraction (+21 ms at 10 %). Expect the wub lane to sit systematically later than the kick lane at section boundaries, and author flashes to the kick.
* THE INTRO HAS NO LOW END AT ALL. <150 Hz 20 ms RMS has a median of -64.5 dBFS and a maximum of -30.4 across 0.05-13.55 s, against -10.8 dBFS median immediately after DROP 1. The kick and wub lanes are empty for the first 8 bars by construction, and that is the music, not a gate. A low-end-driven look will find nothing before 13.56 s.
* THE INTRO IS A SYNTH, NOT A VOICE. pyin over 4-13 s returns a dead-stable f0 of 164-165 Hz (IQR 164-165) and the spectrum is a clean harmonic stack at 330/495/660/825/990/1320/1485 Hz on an E3 fundamental. The demucs vocals stem sits 51-65 dB under the mix there and the mix is within 0.2 dB of the 'other' stem, so the LEAD lane carries the intro figure and the VOCAL lane is correctly empty until 12.75 s.
* PERCUSSION RUNS ON STRAIGHT 8ths, WITH NO BACKBEAT. Folding the superflux drums-stem onsets onto the 16-step bar over the drop sections gives a snare-lane histogram of 16/6/15/7/16/2/16/5/16/0/13/3/17/5/15/1 (drop 2) - every even step loaded, every odd step near-empty - and a kick histogram that is close to uniform across the even steps. There is no 2-and-4 accent to hang a look on; the structure lives in the bar and half-bar fills, not in the groove.
* USE `off16`, NOT `offgrid`. At 142.000 BPM in 4/4 the 1/32 lattice is 52.8 ms, so no onset can be more than 26.4 ms from some authorable subdivision and OFFGRID_MS is 25.0 - the offgrid column is arithmetic, not a finding. The informative column is `off16` (more than 25 ms off the 105.6 ms step): measured over 13-190 s the superflux kick lane is 33.1 % off16 and the snare lane 12.2 %, with signed medians of -4.3 ms and -2.8 ms. The music sits a few milliseconds AHEAD of the 1/16 grid; author those hits to `at.t_s`.
* TWO PHRASE CHAINS. Every section boundary is on an 8-bar line, but bars 9/17/25 and 97/105/113 are 1 mod 8 while bars 27/35/43/51/67/75/83/91 are 3 mod 8. The 2-bar shift is introduced by the half-bar-early DROP 2 and undone by the 6-bar pre-drop-3 block (kill 91, reprise 93, void 96, drop 97). A show authored on a naive 8-bar-from-the-top phrase clock will be 2 bars out for the entire middle of the track.
* THE TRACK IS EXACTLY 116 BARS. 33.9 ms of digital silence, then the first audible sample on bar 1 (+5 ms); the last sample above 3e-4 at 196.1076 s against bar 117 at 196.0937 s (+14 ms). Both edits are on the grid.

## 2. Landmark cross-checks (the annex wins, always)

| check | result | detail |
|---|---|---|
| impact 13.559 s answered (+-30 ms) | PASS | snare at 13.555 s (-4 ms) |
| impact 43.156 s answered (+-30 ms) | PASS | lead at 43.157 s (+2 ms) |
| impact 84.544 s answered (+-30 ms) | PASS | snare at 84.538 s (-6 ms) |
| impact 155.530 s answered (+-40 ms) | PASS | snare at 155.522 s (-9 ms) |
| impact 162.291 s answered (+-30 ms) | PASS | snare at 162.281 s (-10 ms) |
| pickup 12.750 s present | PASS | vocal at 12.748 s (-2 ms) |
| the track carries NO energy below 150 Hz before DROP 1 -- kick/wub empty over 0.000-13.359 s | PASS | clear; in the 200 ms attack-lead allowance (the returning event's own rise): [('kick', 13.546, 13), ('wub', 13.546, 13)] |
| 1.5-bar sub void before DROP 2 (annex bars 25-26.5) -- kick/wub empty over 40.900-42.955 s | PASS | clear; in the 200 ms attack-lead allowance (the returning event's own rise): [('wub', 43.125, 30)] |
| one-bar sub void before DROP 3 (annex bar 96) -- kick/wub empty over 160.850-162.091 s | PASS | clear |
| outro sub kill, annex bar 112.5 -> last hit on annex bar 113 -- kick/wub empty over 188.560-189.133 s | PASS | clear; in the 200 ms attack-lead allowance (the returning event's own rise): [('kick', 189.318, 15)] |
| nothing below 150 Hz survives the final hit -- kick/wub empty over 189.700-195.916 s | PASS | clear |
| vocal lane carries hook A - the longest continuous vocal in the track (15.35 s) (12.750-28.100 s) | PASS | 59 onset(s), first 12.936 s (med), last 27.498 s |
| vocal lane carries hook A phrase 2 (32.750-40.550 s) | PASS | 19 onset(s), first 33.074 s (med), last 39.758 s |
| vocal lane carries the vocal stab ON drop 2 (43.150-43.850 s) | PASS | 3 onset(s), first 43.154 s (high), last 43.793 s |
| vocal lane carries vocal through the breakdown edge (109.900-113.500 s) | PASS | 3 onset(s), first 110.762 s (med), last 111.415 s |
| vocal lane carries pre-drop vocal - it ends 50 ms before the bar-91 filter kill (148.200-152.100 s) | PASS | 9 onset(s), first 148.762 s (high), last 151.722 s |
| vocal lane carries solo vocal inside the final void, ending 141 ms before DROP 3 (160.850-162.150 s) | PASS | 4 onset(s), first 160.999 s (high), last 161.901 s |
| vocal lane carries outro vocal over the decay (188.150-194.900 s) | PASS | 18 onset(s), first 188.282 s (med), last 194.090 s |
| DROP 1 - the first sub in the track -- any of kick/wub fires in 13.559-13.859 s | PASS | wub at 13.645 s |
| DROP 2 - anticipated to beat 3 of bar 26 -- any of kick/wub fires in 43.155-43.455 s | PASS | wub at 43.363 s |
| DROP 2b, out of a 145 ms total sub void -- any of kick/wub fires in 84.544-84.844 s | PASS | wub at 84.689 s |
| reprise slam (annex bar 93) -- any of kick/wub fires in 155.530-155.830 s | PASS | kick at 155.548 s |
| DROP 3 (annex bar 97) -- any of kick/wub fires in 162.291-162.591 s | PASS | kick at 162.305 s |
| the last hit, exactly on annex bar 113 -- any of kick/wub/snare fires in 189.308-189.633 s | PASS | kick at 189.318 s |
| drop 1 - first sub in the track (13.559 s) is the largest kick+wub agreement in the file, measured as the annex measures it (2 s step) | PASS | 2 s STEP (the annex's own scale): rank 1 of 145 pairs, top 5 [(128.5, 13.546), (118.7, 14.179), (105.4, 162.305), (103.6, 155.548), (97.3, 131.855)] || 500 ms step: rank 6, top 5 [(138.3, 155.548), (133.1, 172.42), (131.3, 185.94), (127.7, 64.25), (126.6, 20.309)] || absolute PEAK: rank 140, top 5 [(105.6, 62.137), (105.5, 66.374), (105.4, 89.182), (105.1, 102.702), (103.5, 56.221)] |
| every verified speech landmark is covered by a measured vocal-dominant phrase | PASS | all 52 covered by 30 phrases (87.3 s of vocal-dominant audio) |
| measured phrase edges land on the annex's speech_start / speech_end landmarks | PASS | worst edge error 1.211 s; [('speech_start', 12.75, 0.084), ('speech_end', 28.1, 0.001), ('speech_start', 32.75, 0.065), ('speech_end', 40.5, 0.478), ('speech_start', 43.2, 0.069), ('speech_end', 43.75, 0.101), ('speech_start', 50.05, 0.052), ('speech_end', 50.95, 0.011), ('speech_start', 52.15, 1.211), ('speech_end', 57.3, 0.045), ('speech_start', 58.85, 0.018), ('speech_end', 59.35, 0.041), ('speech_start', 60.55, 0.094), ('speech_end', 63.65, 0.327), ('speech_start', 65.65, 0.312), ('speech_end', 67.6, 0.011), ('speech_start', 69.95, 0.061), ('speech_end', 79.65, 0.055), ('speech_start', 82.9, 0.37), ('speech_end', 84.5, 0.029), ('speech_start', 86.7, 0.183), ('speech_end', 87.9, 0.017), ('speech_start', 90.55, 0.071), ('speech_end', 92.0, 0.119), ('speech_start', 96.55, 0.228), ('speech_end', 98.55, 0.036), ('speech_start', 100.2, 0.061), ('speech_end', 101.4, 0.001), ('speech_start', 104.05, 0.057), ('speech_end', 105.55, 0.075), ('speech_start', 109.9, 0.058), ('speech_end', 112.6, 0.888), ('speech_start', 115.75, 0.306), ('speech_end', 118.95, 1.022), ('speech_start', 123.85, 0.093), ('speech_end', 125.05, 0.323), ('speech_start', 130.65, 0.081), ('speech_end', 132.0, 0.066), ('speech_start', 148.2, 0.045), ('speech_end', 152.1, 0.014), ('speech_start', 153.15, 0.197), ('speech_end', 155.6, 0.029), ('speech_start', 160.85, 0.09), ('speech_end', 162.15, 0.028), ('speech_start', 174.15, 0.038), ('speech_end', 175.8, 0.004), ('speech_start', 181.5, 0.03), ('speech_end', 182.35, 0.191), ('speech_start', 185.35, 0.119), ('speech_end', 185.8, 0.07), ('speech_start', 188.15, 0.114), ('speech_end', 194.9, 0.217)] |
| kick lane's busiest drop slots are the beats | PASS | modal slot 0; top 4 slots [0, 12, 4, 6]; on-beat share 72 % |
| snare lane's busiest drop slots are the beats | PASS | modal slot 8; top 4 slots [8, 0, 12, 4]; on-beat share 55 % |

## 3. Coverage and density per section (what L4 is priced against)

| section | t0 | bars | onsets | onsets/bar | beats touched | kick/bar | snare/bar | wub/bar | vocal/bar | lead/bar | mean agree |
|---|---|---|---|---|---|---|---|---|---|---|---|
| intro | 0.037 | 8.0 | 23 | 2.88 | 51.5 % | 0.12 | 0.12 | 0.12 | 0.50 | 2.00 | 2.39 |
| hookA | 13.559 | 16.0 | 425 | 26.56 | 98.5 % | 3.06 | 6.19 | 7.12 | 4.81 | 5.38 | 2.52 |
| starve | 40.601 | 1.5 | 17 | 11.25 | 85.7 % | 0.66 | 3.31 | 0.66 | 0.66 | 5.96 | 2.68 |
| drop2 | 43.155 | 16.5 | 269 | 16.31 | 97.0 % | 1.88 | 5.88 | 4.18 | 1.21 | 3.15 | 2.49 |
| mid_break | 71.023 | 8.0 | 176 | 22.00 | 97.0 % | 5.50 | 7.87 | 1.75 | 2.75 | 4.12 | 2.47 |
| drop2b | 84.544 | 16.0 | 235 | 14.69 | 90.8 % | 1.19 | 4.44 | 3.56 | 1.81 | 3.69 | 2.54 |
| breakdown | 111.587 | 8.0 | 24 | 3.00 | 57.6 % | 0.00 | 0.00 | 1.25 | 1.00 | 0.75 | 2.29 |
| build1 | 125.108 | 8.0 | 77 | 9.63 | 93.9 % | 1.75 | 4.75 | 0.63 | 0.50 | 2.00 | 2.41 |
| build2 | 138.629 | 8.0 | 215 | 26.88 | 97.0 % | 4.75 | 10.50 | 6.75 | 1.25 | 3.63 | 2.37 |
| kill | 152.150 | 2.0 | 9 | 4.50 | 44.4 % | 0.50 | 0.50 | 0.50 | 2.50 | 0.50 | 2.60 |
| reprise | 155.530 | 3.0 | 53 | 17.67 | 76.9 % | 7.67 | 3.67 | 4.67 | 0.00 | 1.67 | 2.50 |
| void | 160.601 | 1.0 | 10 | 10.00 | 80.0 % | 1.00 | 2.00 | 0.00 | 5.00 | 2.00 | 2.33 |
| drop3 | 162.291 | 15.5 | 230 | 14.84 | 98.4 % | 1.81 | 3.42 | 4.32 | 1.16 | 4.13 | 2.60 |
| outro | 188.490 | 1.5 | 13 | 8.67 | 85.7 % | 0.67 | 0.67 | 0.00 | 4.67 | 2.67 | 2.62 |
| tail | 191.023 | 3.0 | 11 | 3.67 | 46.2 % | 0.00 | 0.00 | 0.00 | 3.00 | 0.67 | 2.64 |

### 3.1 wub LFO rate segments (RL-BRIEF L7e — the size lane must follow these)

| bars | t0 | t1 | rate | onsets | confidence |
|---|---|---|---|---|---|
| 10–10 | 16.939 | 18.629 | **1/8** | 8 | high |
| 14–14 | 23.699 | 25.390 | **1/8** | 8 | high |
| 16–18 | 27.080 | 32.150 | **1/8** | 24 | high |
| 21–21 | 35.530 | 37.221 | **1/4** | 9 | low |
| 26–29 | 43.981 | 50.742 | **1/4** | 16 | high |
| 31–32 | 52.432 | 55.812 | **1/4** | 11 | med |
| 34–36 | 57.502 | 62.573 | **1/4** | 15 | med |
| 38–40 | 64.263 | 69.333 | **1/4** | 14 | high |
| 43–43 | 72.713 | 74.404 | **1/8** | 5 | low |
| 52–56 | 87.925 | 96.375 | **1/4** | 19 | high |
| 60–64 | 101.446 | 109.897 | **1/4** | 20 | high |
| 67–67 | 113.277 | 114.967 | **1/4** | 4 | high |
| 83–87 | 140.319 | 148.770 | **1/4** | 38 | low |
| 90–90 | 152.150 | 153.840 | **1/8** | 1 | low |
| 93–93 | 157.220 | 158.911 | **1/8** | 8 | high |
| 94–94 | 158.911 | 160.601 | **1/4** | 5 | high |
| 96–102 | 162.291 | 174.122 | **1/4** | 29 | med |
| 104–104 | 175.812 | 177.502 | **1/4** | 4 | high |
| 106–107 | 179.192 | 182.573 | **1/4** | 9 | high |
| 108–108 | 182.573 | 184.263 | **1/8** | 6 | med |
| 109–110 | 184.263 | 187.643 | **1/4** | 7 | high |

## 4. The groove map — where the notes actually sit

Median residual (raw − 1/16 step) per 16th slot, drops only. Slot 0/4/8/12 are the beats. A large residual on an off-slot is the track's own feel, not detector noise: this drop leans on 8th triplets (the 1/12 column in §1) and the odd slots pull tens of milliseconds. **Author a tick on one of those slots to `t_s`, not to the step.**

| lane | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 | 14 | 15 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| kick | -12<br>n=31 | +34<br>n=2 | -13<br>n=6 | · | -12<br>n=27 | +7<br>n=1 | -16<br>n=8 | +19<br>n=1 | -5<br>n=3 | · | +7<br>n=2 | -30<br>n=1 | -11<br>n=31 | +15<br>n=5 | -12<br>n=5 | +13<br>n=4 |
| snare | -6<br>n=45 | +14<br>n=1 | -5<br>n=28 | -40<br>n=3 | -6<br>n=37 | -24<br>n=4 | -7<br>n=31 | -5<br>n=2 | -6<br>n=55 | -2<br>n=1 | -4<br>n=23 | -18<br>n=7 | -6<br>n=40 | -2<br>n=5 | -6<br>n=32 | -5<br>n=6 |
| wub | +3<br>n=19 | -8<br>n=26 | +12<br>n=20 | -29<br>n=2 | +3<br>n=30 | -7<br>n=21 | +4<br>n=19 | -35<br>n=6 | +3<br>n=33 | -23<br>n=24 | +9<br>n=19 | +17<br>n=5 | +0<br>n=32 | -12<br>n=25 | +2<br>n=20 | -2<br>n=6 |
| vocal | -1<br>n=14 | +0<br>n=4 | -2<br>n=5 | +18<br>n=3 | -3<br>n=7 | +14<br>n=6 | -1<br>n=12 | -18<br>n=2 | -3<br>n=15 | -14<br>n=4 | +0<br>n=20 | -4<br>n=6 | -6<br>n=18 | -22<br>n=7 | -2<br>n=17 | -12<br>n=4 |
| lead | -4<br>n=31 | -18<br>n=12 | -3<br>n=18 | -7<br>n=3 | -3<br>n=27 | -24<br>n=16 | -3<br>n=19 | -21<br>n=2 | -4<br>n=22 | -15<br>n=6 | -3<br>n=23 | -9<br>n=4 | -4<br>n=27 | -11<br>n=19 | -3<br>n=28 | -3<br>n=4 |

## 5. The bars

Bars are numbered from the annex's downbeat0. `LFO` is the wub rate in force for that bar.


### intro

```
bar    t0       lane   0123456789abcdef   LFO
```

```
0      0.037    kick   ................  
                snare  ................
                wub    ................
                vocal  ................
                lead   6.7.....6.......
```

> lead@0.209 s (step 2, -40 ms vs 1/16; sits on 1/32 +13 ms) — author to t_s

```
1      1.728    kick   ................  
                snare  ................
                wub    ................
                vocal  ................
                lead   7.......7.......
```

```
2      3.418    kick   ................  
                snare  ................
                wub    ................
                vocal  ................
                lead   7.7.....7.......
```

> lead@3.587 s (step 2, -41 ms vs 1/16; sits on 1/32 +11 ms) — author to t_s

```
3      5.108    kick   ................  
                snare  ................
                wub    ................
                vocal  ................
                lead   7.......x.......
```

```
4      6.798    kick   ................  
                snare  ................
                wub    ................
                vocal  ................
                lead   x.......8.......
```

```
5      8.488    kick   ................  
                snare  ................
                wub    ................
                vocal  ...............5
                lead   x.......x.......
```

> vocal@10.101 s (step 15, +28 ms vs 1/16; sits on 1/24 -7 ms) — author to t_s

```
6      10.178   kick   ................  
                snare  ................
                wub    ................
                vocal  ................
                lead   7...............
```

```
7      11.868   kick   ................  
                snare  ................
                wub    ................
                vocal  ........7.7...x.
                lead   ..........6.6...
```

> vocal@12.748 s (step 8, +34 ms vs 1/16; sits on 1/32 -18 ms) — author to t_s


### hookA

```
bar    t0       lane   0123456789abcdef   LFO
```

```
8      13.559   kick   x.....x.....x...  
                snare  x..6.3x.x..3x..1
                wub    16....567.5.6..5
                vocal  ......x.x.x6...x
                lead   .7..4..2..23..2.
```

> snare@14.690 s (step 11, -31 ms vs 1/16; sits on 1/12 +4 ms) — author to t_s; snare@15.102 s (step 15, -41 ms vs 1/16; sits on 1/12 -6 ms) — author to t_s; wub@14.260 s (step 7, -38 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; wub@14.655 s (step 10, +40 ms vs 1/16; sits on 1/32 -13 ms) — author to t_s; lead@14.025 s (step 4, +44 ms vs 1/16; sits on 1/32 -9 ms) — author to t_s; lead@14.690 s (step 11, -31 ms vs 1/16; sits on 1/12 +4 ms) — author to t_s

```
9      15.249   kick   ..x.x4........x5  
                snare  7.x.x.5.x.5.5.x.
                wub    4.545...6.7.4.42
                vocal  x..7....x...x...
                lead   6..2....16.65..6
```

> wub@15.540 s (step 3, -26 ms vs 1/16; sits on 1/12 +10 ms) — author to t_s; wub@16.135 s (step 8, +41 ms vs 1/16; sits on 1/32 -12 ms) — author to t_s; wub@16.274 s (step 10, -31 ms vs 1/16; sits on 1/32 +22 ms) — author to t_s; wub@16.541 s (step 12, +25 ms vs 1/16; sits on off +25 ms) — author to t_s; vocal@16.057 s (step 8, -37 ms vs 1/16; sits on 1/32 +16 ms) — author to t_s; lead@16.054 s (step 8, -40 ms vs 1/16; sits on 1/32 +13 ms) — author to t_s; lead@16.161 s (step 9, -38 ms vs 1/16; sits on 1/24 -3 ms) — author to t_s; lead@16.562 s (step 12, +45 ms vs 1/16; sits on 1/32 -8 ms) — author to t_s

```
10     16.939   kick   x.....x.....x4..  1/8
                snare  x.5.5.x5x..1.1.1
                wub    1.6.4.564...544.
                vocal  ..x..4..x..5x.x.
                lead   .6...31....4.3.3
```

> snare@18.065 s (step 11, -36 ms vs 1/16; sits on 1/12 -0 ms) — author to t_s; wub@17.389 s (step 4, +28 ms vs 1/16; sits on off -25 ms) — author to t_s; wub@17.824 s (step 8, +40 ms vs 1/16; sits on 1/32 -12 ms) — author to t_s; wub@18.286 s (step 13, -26 ms vs 1/16; sits on 1/24 +9 ms) — author to t_s; vocal@18.379 s (step 14, -39 ms vs 1/16; sits on 1/32 +14 ms) — author to t_s; lead@17.003 s (step 1, -42 ms vs 1/16; sits on 1/24 -6 ms) — author to t_s

```
11     18.629   kick   ..x.x.........x.  
                snare  ..x.x.4.x.....x.
                wub    4.545.4.5.......
                vocal  xx.7.x7.x.x.x...
                lead   ...1........4.1.
```

> wub@18.913 s (step 3, -33 ms vs 1/16; sits on 1/12 +2 ms) — author to t_s; vocal@18.585 s (step 0, -44 ms vs 1/16; sits on 1/32 +9 ms) — author to t_s; vocal@18.698 s (step 1, -37 ms vs 1/16; sits on 1/24 -2 ms) — author to t_s; vocal@19.305 s (step 6, +42 ms vs 1/16; sits on 1/32 -11 ms) — author to t_s

```
12     20.319   kick   x.....x4....x6..  
                snare  x..1.1x....1x.5.
                wub    2.7.4.563.4.544.
                vocal  .xx..x.77..8..x7
                lead   1.6...121..41..2
```

> kick@21.664 s (step 13, -28 ms vs 1/16; sits on 1/24 +7 ms) — author to t_s; snare@20.596 s (step 3, -40 ms vs 1/16; sits on 1/12 -5 ms) — author to t_s; snare@20.811 s (step 5, -36 ms vs 1/16; sits on 1/24 -1 ms) — author to t_s; snare@21.449 s (step 11, -32 ms vs 1/16; sits on 1/12 +4 ms) — author to t_s; wub@20.489 s (step 2, -42 ms vs 1/16; sits on 1/32 +11 ms) — author to t_s; wub@21.023 s (step 7, -36 ms vs 1/16; sits on 1/12 -0 ms) — author to t_s; wub@21.203 s (step 8, +38 ms vs 1/16; sits on 1/32 -14 ms) — author to t_s; wub@21.661 s (step 13, -31 ms vs 1/16; sits on 1/24 +4 ms) — author to t_s; vocal@20.576 s (step 2, +45 ms vs 1/16; sits on 1/32 -7 ms) — author to t_s; vocal@20.811 s (step 5, -36 ms vs 1/16; sits on 1/24 -1 ms) — author to t_s; lead@20.576 s (step 2, +45 ms vs 1/16; sits on 1/32 -7 ms) — author to t_s; lead@20.924 s (step 6, -29 ms vs 1/16; sits on 1/32 +24 ms) — author to t_s

```
13     22.009   kick   ..x.x.x.........  
                snare  .1..x.x.x.6.5..1
                wub    ..5.5...6...4...
                vocal  xx....x.x.x.xx.7
                lead   .1.......5...6.5
```

> snare@23.548 s (step 15, -46 ms vs 1/16; sits on 1/32 +7 ms) — author to t_s; wub@22.886 s (step 8, +32 ms vs 1/16; sits on 1/32 -21 ms) — author to t_s; wub@23.304 s (step 12, +27 ms vs 1/16; sits on off -26 ms) — author to t_s; vocal@22.819 s (step 8, -35 ms vs 1/16; sits on 1/32 +18 ms) — author to t_s; vocal@23.249 s (step 12, -28 ms vs 1/16; sits on 1/32 +25 ms) — author to t_s; lead@22.921 s (step 9, -39 ms vs 1/16; sits on 1/24 -4 ms) — author to t_s

```
14     23.699   kick   x.....x.....x...  1/8
                snare  ..6.6...x.6.x1..
                wub    166.4.46.4..54..
                vocal  x...x.x.7x.x.x..
                lead   .6..3.....5..1..
```

> snare@25.112 s (step 13, +40 ms vs 1/16; sits on 1/12 +5 ms) — author to t_s; wub@23.768 s (step 1, -36 ms vs 1/16; sits on 1/24 -1 ms) — author to t_s; wub@24.149 s (step 4, +27 ms vs 1/16; sits on off -26 ms) — author to t_s; wub@24.404 s (step 7, -35 ms vs 1/16; sits on 1/12 +1 ms) — author to t_s; wub@24.599 s (step 9, -52 ms vs 1/16; sits on 1/32 +1 ms) — author to t_s; wub@24.938 s (step 12, -29 ms vs 1/16; sits on 1/32 +24 ms) — author to t_s; wub@25.040 s (step 13, -33 ms vs 1/16; sits on 1/24 +2 ms) — author to t_s; vocal@23.728 s (step 0, +28 ms vs 1/16; sits on 1/32 -24 ms) — author to t_s; vocal@24.285 s (step 6, -48 ms vs 1/16; sits on 1/32 +5 ms) — author to t_s; vocal@24.828 s (step 11, -33 ms vs 1/16; sits on 1/12 +2 ms) — author to t_s; vocal@25.115 s (step 13, +43 ms vs 1/16; sits on 1/12 +8 ms) — author to t_s; lead@25.115 s (step 13, +43 ms vs 1/16; sits on 1/12 +8 ms) — author to t_s

```
15     25.390   kick   ..x.x.......5x55  
                snare  6.x.x.5.x...xxx.
                wub    x...............
                vocal  xx.7.x.xx..x.x.x
                lead   ................
```

> wub@25.426 s (step 0, +36 ms vs 1/16; sits on 1/32 -16 ms) — author to t_s; vocal@25.530 s (step 1, +35 ms vs 1/16; sits on 1/12 -0 ms) — author to t_s; vocal@25.969 s (step 5, +51 ms vs 1/16; sits on 1/32 -2 ms) — author to t_s; vocal@26.720 s (step 13, -42 ms vs 1/16; sits on 1/24 -7 ms) — author to t_s

```
16     27.080   kick   x...............  1/8
                snare  x.......1.......
                wub    .45.5.5.5.5.5.5.
                vocal  x...x...........
                lead   ..7.7.8.7.7.8.7.
```

> snare@27.887 s (step 8, -38 ms vs 1/16; sits on 1/32 +15 ms) — author to t_s; wub@27.159 s (step 1, -27 ms vs 1/16; sits on 1/24 +8 ms) — author to t_s

```
17     28.770   kick   ................  1/8
                snare  ................
                wub    5.5.5.5.5.5.5.5.
                vocal  ................
                lead   6.7.6.7.x.x.8.x.
```

```
18     30.460   kick   5...............  1/8
                snare  x...............
                wub    .7x.x.x.x.x.x.x.
                vocal  ................
                lead   ..7.x.7.x.x.7.7.
```

> wub@31.332 s (step 8, +27 ms vs 1/16; sits on off -25 ms) — author to t_s

```
19     32.150   kick   ............7x55  
                snare  2.......x.x.xxxx
                wub    x.x.8.x.........
                vocal  ......x..xx.x...
                lead   7.7.7.6.........
```

> vocal@32.743 s (step 6, -41 ms vs 1/16; sits on 1/32 +12 ms) — author to t_s; vocal@33.074 s (step 9, -27 ms vs 1/16; sits on 1/24 +8 ms) — author to t_s

```
20     33.840   kick   75......6.......  
                snare  x.x.x.xxx.xxx.x.
                wub    .45.5.5..45.5.5.
                vocal  ..6...6...7...5.
                lead   ..6.5.6...6.6.6.
```

> kick@33.869 s (step 0, +29 ms vs 1/16; sits on 1/32 -24 ms) — author to t_s

```
21     35.530   kick   6.1.....6.......  1/4
                snare  x.x.x.x.x.xxx.xx
                wub    125.5.5..25.5.5.
                vocal  x.....5...6.....
                lead   ..7.4.7...6.5.7.
```

> vocal@35.559 s (step 0, +28 ms vs 1/16; sits on 1/32 -25 ms) — author to t_s; lead@36.975 s (step 14, -34 ms vs 1/16; sits on 1/32 +18 ms) — author to t_s

```
22     37.220   kick   6...6...6.1.7...  
                snare  x.8.x.x.x.x.x7x8
                wub    1.x.17x.57x.678.
                vocal  ....8.x.8.8.7.7.
                lead   ..6...2.1.5.1.7.
```

> kick@38.519 s (step 12, +31 ms vs 1/16; sits on 1/32 -22 ms) — author to t_s; wub@38.568 s (step 13, -25 ms vs 1/16; sits on 1/24 +10 ms) — author to t_s; vocal@37.808 s (step 6, -46 ms vs 1/16; sits on 1/32 +6 ms) — author to t_s; vocal@38.095 s (step 8, +30 ms vs 1/16; sits on 1/32 -23 ms) — author to t_s

```
23     38.911   kick   .............7..  
                snare  3...............
                wub    ..........55.5..
                vocal  x...x...x.......
                lead   ..4.3.....1.7...
```

> kick@40.327 s (step 13, +43 ms vs 1/16; sits on 1/12 +8 ms) — author to t_s; vocal@39.361 s (step 4, +28 ms vs 1/16; sits on off -25 ms) — author to t_s; lead@39.361 s (step 4, +28 ms vs 1/16; sits on off -25 ms) — author to t_s; lead@40.008 s (step 10, +41 ms vs 1/16; sits on 1/32 -12 ms) — author to t_s


### starve

```
bar    t0       lane   0123456789abcdef   LFO
```

```
24     40.601   kick   x...............  
                snare  x.............1.
                wub    ................
                vocal  ................
                lead   .47.7.8.x.....x.
```

```
25     42.291   kick   ................  
                snare  1.1.12..........
                wub    ........x.x.....
                vocal  ........x....xx.
                lead   7.8.7...7.x.8.x.
```

> snare@42.855 s (step 5, +36 ms vs 1/16; sits on 1/12 +1 ms) — author to t_s; vocal@43.630 s (step 13, -34 ms vs 1/16; sits on 1/24 +1 ms) — author to t_s


### drop2

```
bar    t0       lane   0123456789abcdef   LFO
```

```
26     43.981   kick   x..........6x...  1/4
                snare  x...5.5.x...x...
                wub    .8..7....7...4..
                vocal  ................
                lead   ....x.x.....1...
```

> kick@45.114 s (step 11, -30 ms vs 1/16; sits on 1/12 +6 ms) — author to t_s; wub@44.138 s (step 1, +52 ms vs 1/16; sits on 1/32 -1 ms) — author to t_s

```
27     45.671   kick   ....x.2.........  1/4
                snare  3.1.x.3.x.3.3.2.
                wub    .....5..65......
                vocal  ................
                lead   .....x..........
```

> kick@46.263 s (step 6, -42 ms vs 1/16; sits on 1/32 +11 ms) — author to t_s; wub@46.486 s (step 8, -30 ms vs 1/16; sits on 1/32 +23 ms) — author to t_s

```
28     47.361   kick   x...........x...  1/4
                snare  x.2.4.4.x...x.3.
                wub    35......76...3..
                vocal  ................
                lead   7x...........8..
```

```
29     49.051   kick   ....x...........  1/4
                snare  4.3...3.x.3.3...
                wub    .....3..43....4.
                vocal  ............x.x.
                lead   .....7..........
```

> lead@49.554 s (step 5, -25 ms vs 1/16; sits on 1/24 +10 ms) — author to t_s

```
30     50.742   kick   x...........x...  
                snare  x...5.1.x...x.3.
                wub    .x......x....5..
                vocal  ................
                lead   2...x.x.....1...
```

> wub@50.886 s (step 1, +39 ms vs 1/16; sits on 1/12 +4 ms) — author to t_s; wub@51.551 s (step 8, -36 ms vs 1/16; sits on 1/32 +17 ms) — author to t_s

```
31     52.432   kick   ....x...........  1/4
                snare  6.4.x.4.x.1.4.3.
                wub    6...76..6.7.x.x.
                vocal  ..........x..x..
                lead   x...1.....x.....
```

> wub@52.460 s (step 0, +28 ms vs 1/16; sits on 1/32 -25 ms) — author to t_s; wub@53.731 s (step 12, +32 ms vs 1/16; sits on 1/32 -21 ms) — author to t_s; vocal@53.777 s (step 13, -28 ms vs 1/16; sits on 1/24 +8 ms) — author to t_s

```
32     54.122   kick   x.1.........x...  1/4
                snare  x.2.....x.....3.
                wub    .x......x7...x..
                vocal  ..x.....7.....x.
                lead   1.......5....6..
```

> snare@54.288 s (step 2, -45 ms vs 1/16; sits on 1/32 +8 ms) — author to t_s; wub@55.034 s (step 9, -38 ms vs 1/16; sits on 1/24 -3 ms) — author to t_s; vocal@55.559 s (step 14, -41 ms vs 1/16; sits on 1/32 +12 ms) — author to t_s

```
33     55.812   kick   ....x...........  
                snare  ..2.....x.6.4.4.
                wub    .....x..........
                vocal  ............x.7.
                lead   .....6....x.x.x.
```

```
34     57.502   kick   x...........x...  1/4
                snare  x.......x.....5.
                wub    1.....7.5...76..
                vocal  ................
                lead   1...x.x......8..
```

> lead@58.166 s (step 6, +30 ms vs 1/16; sits on 1/32 -23 ms) — author to t_s

```
35     59.192   kick   ....x.1.........  1/4
                snare  6.5.x.5.x...5.6.
                wub    x...76..3....3.7
                vocal  ............x.x.
                lead   7....x........5.
```

> wub@60.514 s (step 13, -52 ms vs 1/16; sits on 1/32 +1 ms) — author to t_s; vocal@60.697 s (step 14, +26 ms vs 1/16; sits on off +26 ms) — author to t_s; lead@59.748 s (step 5, +27 ms vs 1/16; sits on 1/12 -8 ms) — author to t_s; lead@60.700 s (step 14, +29 ms vs 1/16; sits on 1/32 -24 ms) — author to t_s

```
36     60.882   kick   5...........x...  1/4
                snare  x...4...x...x.3.
                wub    .x.......x..x7..
                vocal  ..........x.....
                lead   1............5..
```

> kick@60.854 s (step 0, -29 ms vs 1/16; sits on 1/32 +24 ms) — author to t_s; snare@61.695 s (step 8, -32 ms vs 1/16; sits on 1/32 +21 ms) — author to t_s; wub@61.031 s (step 1, +43 ms vs 1/16; sits on 1/12 +7 ms) — author to t_s; wub@61.806 s (step 9, -28 ms vs 1/16; sits on 1/24 +8 ms) — author to t_s

```
37     62.573   kick   ....x...........  
                snare  3.2...4...4.1.5.
                wub    x....x..........
                vocal  ............7...
                lead   .....6....x.x.x.
```

> wub@62.534 s (step 0, -38 ms vs 1/16; sits on 1/32 +14 ms) — author to t_s

```
38     64.263   kick   x...........x...  1/4
                snare  x.4.5.6.x.....4.
                wub    .7..7.7..5...6..
                vocal  ................
                lead   .x..x.x.....5...
```

```
39     65.953   kick   ....x...........  1/4
                snare  5.5.x.4.x...4.3.
                wub    ..x.x5..x...x...
                vocal  x..........6..x.
                lead   8...1.........2.
```

> wub@66.197 s (step 2, +33 ms vs 1/16; sits on 1/32 -20 ms) — author to t_s; wub@67.254 s (step 12, +33 ms vs 1/16; sits on 1/32 -20 ms) — author to t_s; vocal@67.143 s (step 11, +28 ms vs 1/16; sits on 1/24 -7 ms) — author to t_s

```
40     67.643   kick   x...........x...  1/4
                snare  x.5.4.4.x.4.x.5.
                wub    .6......76...1..
                vocal  ................
                lead   1........7...6..
```

```
41     69.333   kick   ....x.......1.52  
                snare  ..5.x.4...x...7.
                wub    ....235.5.6...1.
                vocal  .....x....x.....
                lead   .....6....7...5.
```

> kick@70.960 s (step 15, +42 ms vs 1/16; sits on 1/24 +7 ms) — author to t_s; wub@69.785 s (step 4, +29 ms vs 1/16; sits on 1/32 -24 ms) — author to t_s; wub@70.014 s (step 6, +47 ms vs 1/16; sits on 1/32 -6 ms) — author to t_s; wub@70.211 s (step 8, +33 ms vs 1/16; sits on 1/32 -20 ms) — author to t_s; wub@70.348 s (step 10, -42 ms vs 1/16; sits on 1/32 +11 ms) — author to t_s; lead@69.834 s (step 5, -27 ms vs 1/16; sits on 1/24 +8 ms) — author to t_s


### mid_break

```
bar    t0       lane   0123456789abcdef   LFO
```

```
42     71.023   kick   7.4.....5.4.....  
                snare  x...7...x...7...
                wub    3...5...4.3.1.1.
                vocal  ....x.....x.7...
                lead   ..........7.....
```

> kick@71.050 s (step 0, +27 ms vs 1/16; sits on off -26 ms) — author to t_s; kick@71.187 s (step 2, -48 ms vs 1/16; sits on 1/32 +5 ms) — author to t_s; kick@72.034 s (step 10, -46 ms vs 1/16; sits on 1/32 +7 ms) — author to t_s; wub@72.319 s (step 12, +28 ms vs 1/16; sits on off -25 ms) — author to t_s; vocal@72.046 s (step 10, -34 ms vs 1/16; sits on 1/32 +19 ms) — author to t_s; lead@72.046 s (step 10, -34 ms vs 1/16; sits on 1/32 +19 ms) — author to t_s

```
43     72.713   kick   6.......6.......  1/8
                snare  x...7...x...x...
                wub    ....1.3...2.1.2.
                vocal  ................
                lead   ....6.....7.....
```

> wub@73.805 s (step 10, +35 ms vs 1/16; sits on 1/32 -18 ms) — author to t_s; wub@74.008 s (step 12, +27 ms vs 1/16; sits on off -26 ms) — author to t_s

```
44     74.404   kick   6.1.5...6...6...  
                snare  x...x...x...x...
                wub    ..1...1.........
                vocal  ..............6.
                lead   4.......5.8...x.
```

```
45     76.094   kick   5...6...........  
                snare  x...x...x...1...
                wub    ................
                vocal  ...7x.x.7.x.x...
                lead   4.8.....1.......
```

> snare@77.328 s (step 12, -33 ms vs 1/16; sits on 1/32 +20 ms) — author to t_s; vocal@76.896 s (step 8, -43 ms vs 1/16; sits on 1/32 +10 ms) — author to t_s; vocal@77.189 s (step 10, +39 ms vs 1/16; sits on 1/32 -14 ms) — author to t_s; vocal@77.331 s (step 12, -30 ms vs 1/16; sits on 1/32 +23 ms) — author to t_s

```
46     77.784   kick   7.5.5.6.5.6.5.6.  
                snare  x.x7x7xxx.x7x.x8
                wub    3...............
                vocal  x.8.......7.7.7.
                lead   1......56.5.5.5.
```

> kick@77.810 s (step 0, +26 ms vs 1/16; sits on off +26 ms) — author to t_s

```
47     79.474   kick   5.5.5.6.6.5.5.7.  
                snare  x.x7x.x7x.x7x.x7
                wub    ................
                vocal  ..............6.
                lead   6.5.6...6.6.....
```

```
48     81.164   kick   7.7.6.6.5.5.4.4.  
                snare  x.x7x.xxx7xxx7xx
                wub    ................
                vocal  ................
                lead   5.6.7.6.6.....4.
```

> kick@81.400 s (step 2, +25 ms vs 1/16; sits on off +25 ms) — author to t_s

```
49     82.854   kick   .44.4444........  
                snare  x.xxxxxxx.......
                wub    ................
                vocal  x.x.x.x.7.x.....
                lead   4.5.6.6.2.1.....
```


### drop2b

```
bar    t0       lane   0123456789abcdef   LFO
```

```
50     84.544   kick   x...............  
                snare  x...............
                wub    .x7.........6...
                vocal  ................
                lead   .x..............
```

> wub@84.689 s (step 1, +39 ms vs 1/16; sits on 1/12 +4 ms) — author to t_s; wub@84.785 s (step 2, +29 ms vs 1/16; sits on 1/32 -24 ms) — author to t_s

```
51     86.235   kick   ................  
                snare  ........x.......
                wub    ....6.6.........
                vocal  ..........x..x..
                lead   x...............
```

```
52     87.925   kick   x...........x...  1/4
                snare  x.2...2.x.2.x.1.
                wub    ........4...x.x.
                vocal  ................
                lead   1...x...2.....8.
```

```
53     89.615   kick   ....x...........  1/4
                snare  2.4.x.1.x.1.5...
                wub    ..x.x...3.5.....
                vocal  ........x.x.x.x.
                lead   8.8.2...2...4.7.
```

> vocal@90.508 s (step 8, +49 ms vs 1/16; sits on 1/32 -4 ms) — author to t_s

```
54     91.305   kick   6...........x...  1/4
                snare  x.5.4.5.x.......
                wub    .....15..x..6...
                vocal  x...x.x.........
                lead   1.x...6.2....x..
```

> kick@91.278 s (step 0, -27 ms vs 1/16; sits on off +25 ms) — author to t_s; wub@91.803 s (step 5, -30 ms vs 1/16; sits on 1/24 +5 ms) — author to t_s; vocal@91.350 s (step 0, +45 ms vs 1/16; sits on 1/32 -8 ms) — author to t_s; vocal@91.966 s (step 6, +27 ms vs 1/16; sits on off -26 ms) — author to t_s; lead@91.966 s (step 6, +27 ms vs 1/16; sits on off -26 ms) — author to t_s

```
55     92.995   kick   ....x...........  1/4
                snare  ..1.x...x.2.7.4.
                wub    .....5......x.x.
                vocal  ..........x.....
                lead   .....7....1..23.
```

> wub@94.290 s (step 12, +28 ms vs 1/16; sits on off -25 ms) — author to t_s; lead@93.486 s (step 5, -37 ms vs 1/16; sits on 1/24 -2 ms) — author to t_s

```
56     94.685   kick   x...........x...  1/4
                snare  x...5...x...x.3.
                wub    47......7...74..
                vocal  ................
                lead   .x..7....7..1.7.
```

```
57     96.375   kick   ....x...........  
                snare  ....x.3.x...5.6.
                wub    ....14..5.......
                vocal  x.x.........x...
                lead   7...1...........
```

```
58     98.066   kick   x...............  
                snare  x...............
                wub    .x............x6
                vocal  5...............
                lead   ..............7.
```

> wub@99.506 s (step 14, -38 ms vs 1/16; sits on 1/32 +15 ms) — author to t_s

```
59     99.756   kick   ................  
                snare  ........x..1....
                wub    ....7..75.......
                vocal  ....x.x...x..x..
                lead   7.8.6...1.......
```

> wub@100.130 s (step 4, -48 ms vs 1/16; sits on 1/32 +5 ms) — author to t_s

```
60     101.446  kick   x...........x...  1/4
                snare  x...3...x.4.x.3.
                wub    ........x...x.x.
                vocal  ................
                lead   1...x...1...1.7.
```

```
61     103.136  kick   ....x...........  1/4
                snare  3.4.x.3.x.......
                wub    ....xx..4...3...
                vocal  ........x.x.x.x.
                lead   8.8.1.......1.4.
```

> wub@104.449 s (step 12, +46 ms vs 1/16; sits on 1/32 -7 ms) — author to t_s

```
62     104.826  kick   x...........x...  1/4
                snare  x.5.6.5.x.....3.
                wub    .....1..1.x..5..
                vocal  ....x.x.........
                lead   ..x...6.2....x..
```

> wub@105.323 s (step 5, -32 ms vs 1/16; sits on 1/24 +4 ms) — author to t_s; vocal@105.488 s (step 6, +28 ms vs 1/16; sits on 1/32 -24 ms) — author to t_s; lead@105.488 s (step 6, +28 ms vs 1/16; sits on 1/32 -24 ms) — author to t_s

```
63     106.516  kick   ....x...........  1/4
                snare  ......1.x.1.6.4.
                wub    ....65......x.x.
                vocal  ..........x.....
                lead   .....x..6.7.2.6.
```

> lead@107.018 s (step 5, -26 ms vs 1/16; sits on 1/24 +9 ms) — author to t_s

```
64     108.206  kick   x...........x...  1/4
                snare  x.1.5...x...x.4.
                wub    66...7..7...4...
                vocal  ................
                lead   1...6...3....57.
```

> wub@108.693 s (step 5, -42 ms vs 1/16; sits on 1/24 -7 ms) — author to t_s

```
65     109.897  kick   ....x...........  
                snare  ....x1..x...6...
                wub    ........3..6..6.
                vocal  x.......x...x.x.
                lead   ........4.......
```

> snare@110.463 s (step 5, +38 ms vs 1/16; sits on 1/12 +3 ms) — author to t_s; wub@111.087 s (step 11, +29 ms vs 1/16; sits on 1/24 -6 ms) — author to t_s; vocal@111.415 s (step 14, +40 ms vs 1/16; sits on 1/32 -13 ms) — author to t_s


### breakdown

```
bar    t0       lane   0123456789abcdef   LFO
```

```
66     111.587  kick   ................  
                snare  ................
                wub    6.66.5..5..4....
                vocal  ................
                lead   5...............
```

> wub@111.845 s (step 2, +47 ms vs 1/16; sits on 1/32 -6 ms) — author to t_s; wub@111.952 s (step 3, +48 ms vs 1/16; sits on 1/32 -4 ms) — author to t_s; wub@112.164 s (step 5, +49 ms vs 1/16; sits on 1/32 -4 ms) — author to t_s; wub@112.405 s (step 8, -27 ms vs 1/16; sits on off +26 ms) — author to t_s; wub@112.707 s (step 11, -42 ms vs 1/16; sits on 1/12 -7 ms) — author to t_s

```
67     113.277  kick   ................  1/4
                snare  ................
                wub    33....2.11......
                vocal  ................
                lead   ................
```

> wub@113.226 s (step 0, -50 ms vs 1/16; sits on 1/32 +2 ms) — author to t_s; wub@114.280 s (step 9, +52 ms vs 1/16; sits on 1/32 -0 ms) — author to t_s

```
68     114.967  kick   ................  
                snare  ................
                wub    ................
                vocal  ............5...
                lead   5...........5...
```

> vocal@116.271 s (step 12, +36 ms vs 1/16; sits on 1/32 -16 ms) — author to t_s

```
69     116.657  kick   ................  
                snare  ................
                wub    ................
                vocal  ....x...x.....x.
                lead   ................
```

```
70     118.347  kick   ................  
                snare  ................
                wub    ................
                vocal  .....7..........
                lead   5...............
```

> vocal@118.825 s (step 5, -50 ms vs 1/16; sits on 1/32 +3 ms) — author to t_s; lead@118.320 s (step 0, -27 ms vs 1/16; sits on off +26 ms) — author to t_s

```
72     121.728  kick   ................  
                snare  ................
                wub    ................
                vocal  ................
                lead   5..............6
```

> lead@123.356 s (step 15, +44 ms vs 1/16; sits on 1/24 +9 ms) — author to t_s

```
73     123.418  kick   ................  
                snare  ................
                wub    ................
                vocal  ....8...x.....x.
                lead   ................
```

> vocal@124.932 s (step 14, +36 ms vs 1/16; sits on 1/32 -17 ms) — author to t_s


### build1

```
bar    t0       lane   0123456789abcdef   LFO
```

```
74     125.108  kick   ................  
                snare  ....4...4.......
                wub    ..1...1......2..
                vocal  ................
                lead   8...............
```

> wub@125.359 s (step 2, +40 ms vs 1/16; sits on 1/32 -13 ms) — author to t_s; wub@125.704 s (step 6, -38 ms vs 1/16; sits on 1/32 +15 ms) — author to t_s

```
75     126.798  kick   ................  
                snare  4...5...4...5...
                wub    ................
                vocal  ................
                lead   7.......7.......
```

```
76     128.488  kick   ................  
                snare  ....6...3...6...
                wub    ................
                vocal  ................
                lead   8...........x...
```

```
77     130.178  kick   ................  
                snare  6...4...4...5...
                wub    ................
                vocal  ....7.7.7...7...
                lead   ........7...6...
```

```
78     131.868  kick   2.......4.1.....  
                snare  6...5...5...6...
                wub    1...............
                vocal  ................
                lead   ............7...
```

```
79     133.559  kick   2.......4.1.....  
                snare  7..46.4.5...6...
                wub    ................
                vocal  ................
                lead   ........7.......
```

> snare@134.159 s (step 6, -33 ms vs 1/16; sits on 1/32 +20 ms) — author to t_s

```
80     135.249  kick   4.......4.1.....  
                snare  x..46.3.5...7.4.
                wub    ................
                vocal  ................
                lead   57......8...8...
```

> snare@135.851 s (step 6, -31 ms vs 1/16; sits on 1/32 +22 ms) — author to t_s

```
81     136.939  kick   4.......4.3.6..1  
                snare  x..47.4.x.5.7...
                wub    ...1............
                vocal  ................
                lead   ........6.x.6...
```

> snare@137.538 s (step 6, -35 ms vs 1/16; sits on 1/32 +18 ms) — author to t_s; wub@137.305 s (step 3, +50 ms vs 1/16; sits on 1/32 -3 ms) — author to t_s


### build2

```
bar    t0       lane   0123456789abcdef   LFO
```

```
82     138.629  kick   5.......5.......  
                snare  x.x.x.x.x.xxx.xx
                wub    ..11....1.1.11..
                vocal  ................
                lead   6...6.7.......6.
```

> snare@139.233 s (step 6, -30 ms vs 1/16; sits on 1/32 +23 ms) — author to t_s; snare@140.077 s (step 14, -30 ms vs 1/16; sits on 1/32 +22 ms) — author to t_s; wub@139.436 s (step 8, -38 ms vs 1/16; sits on 1/32 +15 ms) — author to t_s; wub@139.863 s (step 12, -34 ms vs 1/16; sits on 1/32 +19 ms) — author to t_s; lead@139.233 s (step 6, -30 ms vs 1/16; sits on 1/32 +23 ms) — author to t_s

```
83     140.319  kick   5.2.....5.......  1/4
                snare  x.x.x.xxx.x.x.x.
                wub    ..1.11.....1.1.1
                vocal  ................
                lead   ....6....6..5...
```

> kick@140.484 s (step 2, -47 ms vs 1/16; sits on 1/32 +6 ms) — author to t_s; snare@140.922 s (step 6, -31 ms vs 1/16; sits on 1/32 +22 ms) — author to t_s; snare@141.767 s (step 14, -32 ms vs 1/16; sits on 1/32 +21 ms) — author to t_s

```
84     142.009  kick   4.2.....3......1  1/4
                snare  x6x.x...x.x8xx..
                wub    .4..5.5.5...544.
                vocal  ....7...........
                lead   6...5....x..7...
```

> kick@142.173 s (step 2, -48 ms vs 1/16; sits on 1/32 +5 ms) — author to t_s; wub@142.077 s (step 1, -38 ms vs 1/16; sits on 1/24 -3 ms) — author to t_s; wub@142.469 s (step 4, +37 ms vs 1/16; sits on 1/32 -16 ms) — author to t_s; lead@143.311 s (step 12, +34 ms vs 1/16; sits on 1/32 -19 ms) — author to t_s

```
85     143.699  kick   ........3...3534  1/4
                snare  x7x.x..7x.x7xx.x
                wub    44.4.....34.4.33
                vocal  ................
                lead   ..8.....7.7.7.6.
```

> wub@144.057 s (step 3, +40 ms vs 1/16; sits on 1/24 +5 ms) — author to t_s; lead@144.782 s (step 10, +26 ms vs 1/16; sits on off -26 ms) — author to t_s; lead@145.148 s (step 14, -30 ms vs 1/16; sits on 1/32 +22 ms) — author to t_s

```
86     145.390  kick   5...5...5...5...  1/4
                snare  x.x.x...x.xxx.x.
                wub    3.111.1..1....1.
                vocal  ................
                lead   7.x.7.........6.
```

> kick@145.418 s (step 0, +28 ms vs 1/16; sits on 1/32 -24 ms) — author to t_s; kick@145.839 s (step 4, +27 ms vs 1/16; sits on off -26 ms) — author to t_s; kick@146.683 s (step 12, +26 ms vs 1/16; sits on off +26 ms) — author to t_s; snare@146.837 s (step 14, -31 ms vs 1/16; sits on 1/32 +22 ms) — author to t_s; lead@146.837 s (step 14, -31 ms vs 1/16; sits on 1/32 +22 ms) — author to t_s

```
87     147.080  kick   4...4...5...5...  1/4
                snare  x88.x...878xx.xx
                wub    2...11111.111..1
                vocal  ................
                lead   ..777...7..5....
```

> lead@147.528 s (step 4, +26 ms vs 1/16; sits on off +26 ms) — author to t_s

```
88     148.770  kick   2222.22212222222  
                snare  xxxxx..xxxxxxxxx
                wub    .5.5.........444
                vocal  x.x.x...x...x...
                lead   .3........1.....
```

> kick@149.641 s (step 8, +26 ms vs 1/16; sits on off +26 ms) — author to t_s; kick@149.853 s (step 10, +27 ms vs 1/16; sits on off -26 ms) — author to t_s; wub@148.843 s (step 1, -33 ms vs 1/16; sits on 1/24 +3 ms) — author to t_s; wub@149.119 s (step 3, +32 ms vs 1/16; sits on 1/24 -3 ms) — author to t_s; wub@150.184 s (step 13, +41 ms vs 1/16; sits on 1/12 +6 ms) — author to t_s; vocal@150.010 s (step 12, -28 ms vs 1/16; sits on off +25 ms) — author to t_s

```
89     150.460  kick   ................  
                snare  x7.777.6665676.6
                wub    .4.....44.4.....
                vocal  x..x...x....7...
                lead   ....1..2.2......
```

> wub@151.336 s (step 8, +31 ms vs 1/16; sits on 1/32 -22 ms) — author to t_s


### kill

```
bar    t0       lane   0123456789abcdef   LFO
```

```
90     152.150  kick   5.2.............  1/8
                snare  ................
                wub    5.4.............
                vocal  ................
                lead   ................
```

```
91     153.840  kick   ................  
                snare  ................
                wub    ................
                vocal  ........x.x.x.x.
                lead   ................
```


### reprise

```
bar    t0       lane   0123456789abcdef   LFO
```

```
92     155.530  kick   x...............  
                snare  x...............
                wub    .7..............
                vocal  x...............
                lead   1...............
```

> wub@155.597 s (step 1, -39 ms vs 1/16; sits on 1/24 -4 ms) — author to t_s

```
93     157.220  kick   ....1.1.1.3.4.5.  1/8
                snare  1....4..5.......
                wub    .66.7.7.7.4.6.7.
                vocal  ................
                lead   ............3...
```

> kick@157.881 s (step 6, +27 ms vs 1/16; sits on off -26 ms) — author to t_s; wub@157.275 s (step 1, -52 ms vs 1/16; sits on 1/32 +1 ms) — author to t_s; wub@157.472 s (step 2, +40 ms vs 1/16; sits on 1/32 -13 ms) — author to t_s; wub@157.692 s (step 4, +50 ms vs 1/16; sits on 1/32 -3 ms) — author to t_s; wub@157.899 s (step 6, +44 ms vs 1/16; sits on 1/32 -8 ms) — author to t_s; wub@158.328 s (step 10, +51 ms vs 1/16; sits on 1/32 -2 ms) — author to t_s; wub@158.540 s (step 12, +52 ms vs 1/16; sits on 1/32 -1 ms) — author to t_s; wub@158.752 s (step 14, +52 ms vs 1/16; sits on 1/32 -0 ms) — author to t_s

```
94     158.911  kick   6556655665566556  1/4
                snare  7...x...xxx.xx..
                wub    .x.7.5...8...5..
                vocal  ................
                lead   2...5...3...4...
```

> kick@159.893 s (step 9, +31 ms vs 1/16; sits on 1/12 -4 ms) — author to t_s; kick@160.314 s (step 13, +30 ms vs 1/16; sits on 1/12 -6 ms) — author to t_s; kick@160.522 s (step 15, +27 ms vs 1/16; sits on 1/24 -8 ms) — author to t_s; wub@159.405 s (step 5, -34 ms vs 1/16; sits on 1/24 +1 ms) — author to t_s


### void

```
bar    t0       lane   0123456789abcdef   LFO
```

```
95     160.601  kick   5...............  
                snare  7..............2
                wub    ................
                vocal  ..x.x...6.x.x...
                lead   ..............1.
```

> snare@162.145 s (step 15, -40 ms vs 1/16; sits on 1/12 -5 ms) — author to t_s; vocal@161.399 s (step 8, -47 ms vs 1/16; sits on 1/32 +6 ms) — author to t_s; vocal@161.901 s (step 12, +33 ms vs 1/16; sits on 1/32 -20 ms) — author to t_s; lead@162.113 s (step 14, +33 ms vs 1/16; sits on 1/32 -20 ms) — author to t_s


### drop3

```
bar    t0       lane   0123456789abcdef   LFO
```

```
96     162.291  kick   x...........x...  1/4
                snare  x.......5.......
                wub    .6.......5...6..
                vocal  ................
                lead   1.......7....x..
```

> wub@163.204 s (step 9, -37 ms vs 1/16; sits on 1/24 -2 ms) — author to t_s

```
97     163.981  kick   ....x...........  1/4
                snare  ........7.1.2...
                wub    .....6...57.7.77
                vocal  ................
                lead   .....x....x.x.x.
```

> wub@164.905 s (step 9, -27 ms vs 1/16; sits on 1/24 +9 ms) — author to t_s

```
98     165.671  kick   x...........x...  1/4
                snare  x...2...7...x...
                wub    .xx......7.x.7..
                vocal  ................
                lead   1........x...7..
```

> wub@165.912 s (step 2, +30 ms vs 1/16; sits on 1/32 -23 ms) — author to t_s; wub@166.580 s (step 9, -42 ms vs 1/16; sits on 1/24 -7 ms) — author to t_s; lead@167.012 s (step 13, -32 ms vs 1/16; sits on 1/24 +3 ms) — author to t_s

```
99     167.361  kick   ....x...........  1/4
                snare  2.2.....6545....
                wub    .....7...5x.x.x.
                vocal  .........xx.x.7.
                lead   .....7....7.6.7.
```

> snare@168.165 s (step 8, -42 ms vs 1/16; sits on 1/32 +11 ms) — author to t_s; wub@168.263 s (step 9, -49 ms vs 1/16; sits on 1/32 +4 ms) — author to t_s; wub@168.681 s (step 12, +52 ms vs 1/16; sits on 1/32 -0 ms) — author to t_s; wub@168.795 s (step 14, -46 ms vs 1/16; sits on 1/32 +7 ms) — author to t_s

```
100    169.051  kick   x...........x...  1/4
                snare  x...1.1.x.......
                wub    .x.......6...6..
                vocal  ................
                lead   16.......x...7..
```

> wub@169.967 s (step 9, -35 ms vs 1/16; sits on 1/24 +0 ms) — author to t_s; lead@170.037 s (step 9, +35 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s

```
101    170.742  kick   ....x...........  1/4
                snare  1.......7.5.3.3.
                wub    ....1.....56....
                vocal  ..........x.x...
                lead   .....8....4.x...
```

> snare@171.964 s (step 12, -45 ms vs 1/16; sits on 1/32 +8 ms) — author to t_s; wub@171.950 s (step 11, +46 ms vs 1/16; sits on 1/32 -7 ms) — author to t_s; lead@171.236 s (step 5, -34 ms vs 1/16; sits on 1/24 +1 ms) — author to t_s; lead@171.825 s (step 10, +27 ms vs 1/16; sits on off -26 ms) — author to t_s

```
102    172.432  kick   x...........x...  1/4
                snare  x.......7...x...
                wub    .x.......7..4x..
                vocal  ................
                lead   67...........5..
```

> lead@173.764 s (step 13, -41 ms vs 1/16; sits on 1/24 -6 ms) — author to t_s

```
103    174.122  kick   ....x.......1...  
                snare  ....x...........
                wub    ..x.74..35......
                vocal  x.........x...x.
                lead   .....2..........
```

> wub@174.512 s (step 4, -32 ms vs 1/16; sits on 1/32 +21 ms) — author to t_s; wub@174.997 s (step 8, +30 ms vs 1/16; sits on 1/32 -23 ms) — author to t_s; vocal@175.572 s (step 14, -29 ms vs 1/16; sits on 1/32 +24 ms) — author to t_s; lead@174.602 s (step 5, -48 ms vs 1/16; sits on 1/32 +5 ms) — author to t_s

```
104    175.812  kick   x4..........x...  1/4
                snare  x.......x...x...
                wub    .5.......5.6.5..
                vocal  ................
                lead   1.x.x.x.1.x..7x.
```

> kick@175.970 s (step 1, +52 ms vs 1/16; sits on 1/32 -1 ms) — author to t_s; wub@176.930 s (step 11, -44 ms vs 1/16; sits on 1/12 -9 ms) — author to t_s

```
105    177.502  kick   ....x.1.........  
                snare  ....x...x...1...
                wub    .6...5.......+..
                vocal  ..............x.
                lead   x.x.17x.1.......
```

> wub@178.828 s (step 13, -47 ms vs 1/16; sits on 1/32 +6 ms) — author to t_s; wub@178.921 s (step 13, +46 ms vs 1/16; sits on 1/32 -7 ms) — author to t_s; wub 2nd onset in slot 13 @178.921 s

```
106    179.192  kick   x...........x...  1/4
                snare  x.......x...x...
                wub    1x.....x.x..3...
                vocal  ................
                lead   66x.x.x.2.x.1.x.
```

> wub@179.331 s (step 1, +33 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; wub@179.888 s (step 7, -44 ms vs 1/16; sits on 1/12 -9 ms) — author to t_s; wub@180.108 s (step 9, -34 ms vs 1/16; sits on 1/24 +1 ms) — author to t_s; wub@180.500 s (step 12, +40 ms vs 1/16; sits on 1/32 -12 ms) — author to t_s; lead@179.151 s (step 0, -42 ms vs 1/16; sits on 1/32 +11 ms) — author to t_s; lead@179.273 s (step 1, -25 ms vs 1/16; sits on 1/24 +10 ms) — author to t_s

```
107    180.882  kick   ....x.....1.....  1/4
                snare  ....x...x.......
                wub    ....4....4..7..7
                vocal  .....x...x..x.7.
                lead   x.x.1.8...6.7.6.
```

> wub@181.789 s (step 9, -44 ms vs 1/16; sits on 1/32 +9 ms) — author to t_s; vocal@181.458 s (step 5, +48 ms vs 1/16; sits on 1/32 -5 ms) — author to t_s

```
108    182.573  kick   x...........x...  1/8
                snare  x..1.2..x.......
                wub    .6x..xx.5....6..
                vocal  ................
                lead   1..1....1....1..
```

> snare@182.843 s (step 3, -47 ms vs 1/16; sits on 1/32 +6 ms) — author to t_s; snare@183.052 s (step 5, -49 ms vs 1/16; sits on 1/32 +4 ms) — author to t_s; wub@182.651 s (step 1, -27 ms vs 1/16; sits on 1/24 +8 ms) — author to t_s; wub@182.828 s (step 2, +44 ms vs 1/16; sits on 1/32 -9 ms) — author to t_s; wub@183.049 s (step 5, -52 ms vs 1/16; sits on 1/32 +1 ms) — author to t_s; wub@183.467 s (step 8, +49 ms vs 1/16; sits on 1/32 -4 ms) — author to t_s; lead@182.840 s (step 3, -50 ms vs 1/16; sits on 1/32 +3 ms) — author to t_s

```
109    184.263  kick   ....x...........  1/4
                snare  ....x.3.8.1.4.3.
                wub    ....2.....5.6...
                vocal  ..........x.x...
                lead   .....7....1.x...
```

> snare@185.345 s (step 10, +26 ms vs 1/16; sits on off +26 ms) — author to t_s; snare@185.501 s (step 12, -29 ms vs 1/16; sits on 1/32 +24 ms) — author to t_s; wub@185.490 s (step 12, -41 ms vs 1/16; sits on 1/32 +12 ms) — author to t_s; lead@184.747 s (step 5, -44 ms vs 1/16; sits on 1/32 +9 ms) — author to t_s; lead@185.345 s (step 10, +26 ms vs 1/16; sits on off +26 ms) — author to t_s

```
110    185.953  kick   x...........x...  1/4
                snare  x.......8...x...
                wub    .7.......6..5x..
                vocal  ................
                lead   .7...........5..
```

> wub@186.863 s (step 9, -41 ms vs 1/16; sits on 1/24 -6 ms) — author to t_s; wub@187.191 s (step 12, -30 ms vs 1/16; sits on 1/32 +23 ms) — author to t_s; lead@187.280 s (step 13, -46 ms vs 1/16; sits on 1/32 +7 ms) — author to t_s

```
111    187.643  kick   ....x...........  
                snare  ....x...6.......
                wub    ..x.6.4.........
                vocal  ......x.x.x..xx.
                lead   .....8..........
```

> wub@187.905 s (step 2, +50 ms vs 1/16; sits on 1/32 -2 ms) — author to t_s; wub@188.233 s (step 6, -44 ms vs 1/16; sits on 1/32 +9 ms) — author to t_s


### outro

```
bar    t0       lane   0123456789abcdef   LFO
```

```
112    189.333  kick   x...............  
                snare  x...............
                wub    ................
                vocal  x...x...x...7...
                lead   1...6...6...5...
```

> vocal@189.385 s (step 0, +52 ms vs 1/16; sits on 1/32 -1 ms) — author to t_s


### tail

```
bar    t0       lane   0123456789abcdef   LFO
```

```
113    191.023  kick   ................  
                snare  ................
                wub    ................
                vocal  6...6.6.....6.7.
                lead   4...........2...
```

> vocal@191.710 s (step 6, +53 ms vs 1/16; sits on 1/32 -0 ms) — author to t_s

```
114    192.713  kick   ................  
                snare  ................
                wub    ................
                vocal  7.5.......6..5..
                lead   ................
```

> vocal@192.685 s (step 0, -28 ms vs 1/16; sits on 1/32 +24 ms) — author to t_s; vocal@193.718 s (step 10, -52 ms vs 1/16; sits on 1/32 +1 ms) — author to t_s


### -

```
bar    t0       lane   0123456789abcdef   LFO
```

