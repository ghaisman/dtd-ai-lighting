# Excision, Subtronics - Bunker Buster VIP · LANE SHEET

**Generated** 2026-08-22T03:58:50 by `tools/transcribe_lanes.py` · **grid** 145.0000 BPM, bar 1.6552 s, 1/16 0.1034 s, downbeat0 0.0000 s (verbatim from the annex, never re-estimated).

This is the note-resolution transcription the choreography is authored against (RL-BRIEF §4.7, L5). Every step string below is directly copy-pasteable into a `lasers.pattern` cue's `steps` field.

## How to read it

| symbol | meaning |
|---|---|
| `.` | rest |
| `x` | full hit at the lane's `hit` value (`lvl` >= 0.85) |
| `1`–`9` | scaled hit — `base + (hit − base)·n/9`, n = the onset's measured LOUDNESS `lvl` (its band level between the lane's gate and its p98), not the detector's excitement |
| `+` | **two onsets in one 16th slot** — 32nd activity; the exact times are in §4 |

A bar row is 16 characters = one bar of 4/4 at 145.000 BPM (4 beats, 16 sixteenths, one step = 103.4 ms). The BEAT columns are 0/4/8/12; every other column is an off-beat sixteenth.

**Off-grid law (RL-BRIEF L11).** Any onset whose residual exceeds 25 ms is authored to `at.t_s`, not to the step. Those are listed per bar in §4 and flagged `offgrid` in the annex.

## 1. Method agreement — what you are trusting

* **M1** — band superflux on the raw mix (this file, 344.531 fps, per-lane 1024/2048 window)
* **M2** — band superflux on the htdemucs stem (this file, 344.531 fps)
* **M3** — madmom CNNOnsetProcessor on the htdemucs stem (.venv-mm, 100 fps)
* **M4** — madmom CNNOnsetProcessor on the raw mix — referee only

An onset is published only when ≥ 2 of M1/M2/M3 fire within 40 ms. M1 and M3 share no code and no pre-processing.

| lane | published | 3/3 high | 2/3 med | 1 strong (low) | mean agree | 3/3 % | median inter-method spread | median &#124;res&#124; vs 1/16 | off the 1/16 step | truly off-grid | rejected |
|---|---|---|---|---|---|---|---|---|---|---|---|
| **kick** | 510 | 330 | 180 | 0 | 2.65 | 64.7 | 18.0 ms | 16.2 ms | 106 (20.8 %) | 4 (0.8 %) | 554 |
| **snare** | 593 | 257 | 336 | 0 | 2.43 | 43.3 | 2.9 ms | 3.8 ms | 68 (11.5 %) | 5 (0.8 %) | 672 |
| **wub** | 317 | 103 | 214 | 0 | 2.33 | 32.5 | 8.7 ms | 13.9 ms | 103 (32.5 %) | 4 (1.3 %) | 934 |
| **vocal** | 95 | 60 | 35 | 0 | 2.63 | 63.2 | 6.0 ms | 13.3 ms | 26 (27.4 %) | 0 (0.0 %) | 52 |
| **lead** | 907 | 657 | 250 | 0 | 2.72 | 72.4 | 3.6 ms | 4.4 ms | 90 (9.9 %) | 10 (1.1 %) | 594 |

**Where the notes actually sit.** A hit on a 32nd is 42 ms off the 1/16 grid by construction — that is a subdivision, not sloppiness. The `sub` column below is the finest authorable position each onset matches (1/64 is never a candidate: RL-fixture-envelope §3.6). "Truly off-grid" above means off EVERY one of them — those are the hits RL-BRIEF L11 wants authored to `at.t_s`.

| lane | on 1/16 | on 1/12 (8th T) | on 1/24 (16th T) | on 1/32 | off everything | median &#124;res&#124; vs its own subdivision |
|---|---|---|---|---|---|---|
| kick | 389 | 29 | 23 | 65 | 4 | 11.9 ms |
| snare | 522 | 14 | 1 | 51 | 5 | 3.5 ms |
| wub | 192 | 19 | 30 | 72 | 4 | 7.8 ms |
| vocal | 59 | 10 | 6 | 20 | 0 | 7.5 ms |
| lead | 800 | 22 | 2 | 73 | 10 | 4.1 ms |

| lane | role in the lane map (RL-BRIEF L5) | raw detections M1 / M2 / M3 |
|---|---|---|
| kick | T1 aperture stab (RL-BRIEF L5) | 1066 / 528 / 373 |
| snare | T3 gate chop | 1093 / 668 / 372 |
| wub | T2 size_follow / T1 stab | 1162 / 343 / 199 |
| vocal | T6 yflip cut / freeze boundary | 105 / 78 / 169 |
| lead | T4 colour stab / T5 x-step | 1006 / 797 / 1392 |

## 1.1 What the transcription found that the landmark table does not say

* THE SECOND HALF OF THE TRACK IS THE FIRST HALF, 84 BARS LATER. Bars 85-168 are a re-render of bars 1-84: mel-spectrogram correlation at an exactly-84-bar lag (139.0344828 s) is 0.87-0.98 in 4-bar blocks against 0.02-0.85 at 83 or 85 bars, and the RAW WAVEFORM correlation is 0.60-0.87 against 0.020 for an unmatched block. Every lane in this sheet should show the same figure twice, 139.0345 s apart, and a lane that does NOT is either a real arrangement difference (the 4-bar build, bars 33-36 vs 117-120, waveform corr 0.224; and the deep breakdown vs the outro, bars 81-84 vs 165-168, corr 0.020) or a transcription error.
* THE WUB LANE IS EMPTY IN ALL FOUR DROPS, AND THAT IS A SEPARATION FAILURE, NOT A MUSICAL FACT. htdemucs routes this track's growl bass to `other` (DROP 1 and DROP 2) or splits it between `drums` and `other` (DROP 1B and DROP 2B) and leaves the `bass` stem EMPTY: measured 20-60 Hz medians in DROP 1 are mix -8.4 dBFS, other -10.2, drums -38.1, bass -70.0 - the bass stem is 62 dB under the mix in the loudest low end of the track. In the intro and the melodic section, where the bass IS tonal, the same stem tracks the mix to within 1 dB (-29.1 against -28.1). The growl is a broadband, transient-rich noise source, not a tonal bass, and the model will not call it one. Because M2 and M3 both read the bass stem, the wub lane loses its vote in the drops and publishes ZERO onsets there while publishing 100 in the intro and 74 in the melodic section. DO NOT read that as 'there is no wobble in the drops'. The substitutes, both verified in this sheet: the KICK lane (drums stem + mix, 30-110 Hz) answers every drop at 2.27-6.43 onsets per bar and the SNARE lane at 3.57-6.80, against a whole-lane mean agreement of 2.65 and 2.43. For the wobble RATE inside the drops use the `growl_supplement` block in the annex, which is a single-method (M1, raw mix) measurement published separately precisely because it is NOT voted.
* THE SUB IS +25.6 ms BEHIND THE TRANSIENT AT EVERY IMPACT. Measured on the raw waveform with a zero-phase filter and a centred window, the 20-150 Hz 50 % crossing lands +25.1 to +26.1 ms after the broadband attack at annex bars 33/37/38/42/46/61/122/126/134/145 (median +25.6, sd 0.3 ms). It is a property of the sub sound, not of the analysis - the figure moves with the filter corner (+60.9 ms at 60 Hz, +34.7 at 100 Hz, +16.6 at 200 Hz, +9.6 at 300 Hz) and with the crossing fraction (+2.8 ms at 10 %, +26.9 at 75 %). DROP 1 and DROP 2 give the same number to 0.1 ms. Expect the wub lane to sit systematically later than the kick lane at every section boundary, and author flashes to the KICK.
* THERE ARE NO RISERS INTO THE DROPS. The only uplift ramp in the track is 136.620-140.235 s (2-8 kHz +20.1 dB, 8-16 kHz +32.1 dB, peak slope 15.7 dB/s) and it leads into the MELODIC RETURN, not into a drop. Both drops are approached by SUBTRACTION: the two bars before DROP 1 fall -27.6 dB in 8-16 kHz and the two before DROP 2 fall -9.9 dB. The pre-drop device here is the VOID, and the lane sheet will show it as a hole, not a ramp.
* THE VOIDS ARE LOW-END VOIDS, NOT SILENCES. Across 60.000-61.241 s the 20-150 Hz median is -70.9 dBFS while the broadband RMS still bursts to -13.9 dBFS (60.49 s) and -15.0 (60.90 s): the top keeps chopping all the way to the slam. A show that goes fully dark through these bars is contradicting the music; a show that kills only the low-driven looks is agreeing with it.
* THE IN-DROP GATE CLOSES ON BEAT 4, NOT ON THE BAR LINE. One bar in four inside every drop has its sub gated out, and the gate shuts one beat EARLY: measured at 65.820 s (20-150 Hz -6.5 -> -26.8 dBFS in 30 ms) against a bar line of 66.2069 s. Gated bars, 1-based: 41/45/49, 65/69/73, 125/129/133, 149/153/157. Author the gate to t_s.
* THE GROOVES BREATHE ON TWO BARS, NOT ONE. In both grooves the sub alternates BAR ON / BAR OFF with an 8 dB swing (annex bars 17-24 and 101-108). The 2-bar cycle is the unit a groove look should move on - a per-bar look will read as twice the tempo the music is playing.
* THE TRACK IS FELT HALFTIME. The envelope comb's strongest peak anywhere in the file is 72.50 BPM (0.0533) against 145.000 (0.0370): the backbeat carries more weight than the beat, and songbpm publishes the same reading ('can also be used half-time at 73 BPM'). The step strings below are 1/16 of a 145 BPM bar; the PULSE they should be read against is 72.5.
* TWO EVENTS ARE GENUINELY OFF THE BAR GRID. The build's hard low cut sits at 58.660 s, 99 ms AHEAD of the bar-36.5 half-bar (58.7586 s), and its 84-bar mirror at 197.700 s is 93 ms ahead of 197.7931 s. Author both to at.t_s. Everything else in the track is inside +-18.5 ms of the grid - this master does not drag.
* THE INTRO HAS NO SUB, BUT IT IS NOT EMPTY. 20-60 Hz sits at a median of -29.0 dBFS across bars 1-16 against -8.4 in DROP 1, and the first bar with real low end is bar 16 (24.8276 s, +7.3 dB). But the broadband RMS is -11.8 dBFS the whole time - there is a 1/16 hat/arp figure from bar 3 and a mid pad throughout. Unlike Pop Off, this file has plenty for a microphone to lock onto in its first second.

## 2. Landmark cross-checks (the annex wins, always)

| check | result | detail |
|---|---|---|
| impact 38.080 s answered (+-40 ms) | PASS | wub at 38.066 s (-14 ms) |
| impact 39.724 s answered (+-40 ms) | PASS | snare at 39.726 s (+2 ms) |
| impact 52.966 s answered (+-40 ms) | PASS | snare at 52.962 s (-4 ms) |
| impact 59.586 s answered (+-40 ms) | PASS | snare at 59.580 s (-6 ms) |
| impact 61.241 s answered (+-30 ms) | PASS | snare at 61.237 s (-5 ms) |
| impact 67.862 s answered (+-40 ms) | PASS | lead at 67.860 s (-2 ms) |
| impact 74.483 s answered (+-40 ms) | PASS | snare at 74.481 s (-2 ms) |
| impact 99.311 s answered (+-40 ms) | PASS | snare at 99.306 s (-5 ms) |
| impact 100.978 s answered (+-45 ms) | PASS | snare at 100.960 s (-18 ms) |
| impact 139.035 s answered (+-40 ms) | PASS | wub at 139.032 s (-3 ms) |
| impact 177.114 s answered (+-40 ms) | PASS | kick at 177.116 s (+2 ms) |
| impact 178.759 s answered (+-40 ms) | PASS | lead at 178.756 s (-3 ms) |
| impact 192.008 s answered (+-40 ms) | PASS | snare at 191.994 s (-14 ms) |
| impact 198.621 s answered (+-40 ms) | PASS | snare at 198.615 s (-6 ms) |
| impact 200.276 s answered (+-30 ms) | PASS | snare at 200.272 s (-4 ms) |
| impact 206.897 s answered (+-40 ms) | PASS | snare at 206.893 s (-4 ms) |
| impact 220.138 s answered (+-40 ms) | PASS | snare at 220.134 s (-4 ms) |
| impact 238.345 s answered (+-40 ms) | PASS | snare at 238.338 s (-7 ms) |
| impact 240.001 s answered (+-40 ms) | PASS | snare at 239.993 s (-8 ms) |
| pickup 24.430 s present | PASS | lead at 24.422 s (-8 ms) |
| pickup 163.470 s present | PASS | lead at 163.454 s (-16 ms) |
| the 1-bar total sub void before the build (annex bar 32); 20-150 Hz median -52.3 dBFS -- kick/wub empty over 51.460-52.760 s | PASS | clear; in the 200 ms attack-lead allowance (the returning event's own rise): [('kick', 52.95, 10)] |
| THE VOID BEFORE DROP 1 - 0.75 bar, 20-150 Hz median -70.9 dBFS. The TOP keeps chopping through it (broadband bursts to -13.9 dBFS at 60.49 s), so only the low lanes are asserted empty -- kick/wub empty over 60.000-61.040 s | PASS | clear; in the 200 ms attack-lead allowance (the returning event's own rise): [('kick', 61.222, 18)] |
| the kill bar before refill 1 (annex bar 60); median -51.8 dBFS -- kick/wub empty over 97.810-99.100 s | PASS | clear; in the 200 ms attack-lead allowance (the returning event's own rise): [('kick', 99.294, 6)] |
| THE DEEP BREAKDOWN - 10.33 s with 20-150 Hz continuously below -25 dBFS (median -46.9). The longest verified low-end gap in the file -- kick/wub empty over 128.710-138.830 s | PASS | clear; in the 200 ms attack-lead allowance (the returning event's own rise): [('kick', 139.021, 9)] |
| the mirror of the bar-32 void (annex bar 116); median -50.9 dBFS -- kick/wub empty over 190.500-191.790 s | PASS | clear; in the 200 ms attack-lead allowance (the returning event's own rise): [('kick', 191.983, 7)] |
| THE VOID BEFORE DROP 2 - the mirror of the drop-1 void; median -72.8 dBFS -- kick/wub empty over 199.050-200.070 s | PASS | clear; in the 200 ms attack-lead allowance (the returning event's own rise): [('kick', 200.258, 12)] |
| the kill bar before refill 2 (annex bar 144); median -52.1 dBFS -- kick/wub empty over 236.840-238.140 s | PASS | clear; in the 200 ms attack-lead allowance (the returning event's own rise): [('kick', 238.33, 10)] |
| nothing below 150 Hz survives the outro: 23.42 s continuously below -25 dBFS, median -79.2 -- kick/wub empty over 267.900-291.110 s | PASS | clear |
| vocal lane carries THE FIRST OF THE TRACK'S TWO VOCAL SHOUTS - it fills annex bar 24 exactly and releases 4 ms before the bar-25 sub return (38.150-39.720 s) | PASS | 5 onset(s), first 38.159 s (med), last 39.619 s |
| vocal lane carries THE SECOND AND LAST VOCAL SHOUT, 84 bars later; mel correlation 0.968 with the first (177.185-178.750 s) | PASS | 5 onset(s), first 177.194 s (med), last 178.654 s |
| the sub return that ends the kill bar (+47.2 dB in 20-60 Hz) -- any of kick/wub fires in 39.674-40.024 s | PASS | kick at 39.718 s |
| the build's entry out of the 1-bar void (+42.0 dB 20-150 Hz) -- any of kick/wub fires in 52.916-53.266 s | PASS | kick at 52.950 s |
| DROP 1 - the biggest low-band step in the track, +60.4 dB -- any of kick/wub fires in 61.191-61.541 s | PASS | kick at 61.222 s |
| DROP 1B -- any of kick/wub fires in 100.928-101.278 s | PASS | kick at 100.949 s |
| the mirror sub return (annex bar 109) -- any of kick/wub fires in 178.709-179.059 s | PASS | kick at 178.753 s |
| build 2's entry -- any of kick/wub fires in 191.958-192.308 s | PASS | kick at 191.983 s |
| DROP 2 - +59.6 dB 20-150 Hz, exactly 84 bars after DROP 1 -- any of kick/wub fires in 200.226-200.576 s | PASS | kick at 200.258 s |
| DROP 2B -- any of kick/wub fires in 239.951-240.301 s | PASS | kick at 239.981 s |
| the last drop-class bar line (annex bar 161); everything after it is decay -- any of kick/wub/snare fires in 264.700-265.050 s | PASS | snare at 264.722 s |
| DROP 2 - the largest simultaneous impact in the file (200.276 s) is the largest kick+snare agreement in the file, measured as the annex measures it (2 s step) | PASS | 2 s STEP (the annex's own scale): rank 1 of 352 pairs, top 5 [(126.2, 200.258), (122.2, 61.222), (115.7, 191.983), (115.2, 52.95), (107.9, 198.606)] || 500 ms step: rank 3, top 5 [(156.0, 52.95), (153.8, 198.606), (152.1, 200.258), (151.0, 61.222), (150.9, 191.983)] || absolute PEAK: rank 44, top 5 [(106.1, 119.159), (106.0, 79.436), (106.0, 102.618), (106.0, 104.272), (106.0, 241.65)] |
| every verified speech landmark is covered by a measured vocal-dominant phrase | PASS | all 4 covered by 20 phrases (36.3 s of vocal-dominant audio) |
| measured phrase edges land on the annex's speech_start / speech_end landmarks | PASS | worst edge error 0.015 s; [('speech_start', 38.15, 0.0), ('speech_end', 39.72, 0.012), ('speech_start', 177.185, 0.002), ('speech_end', 178.75, 0.015)] |
| kick lane's busiest drop slots are the beats | PASS | modal slot 0; top 4 slots [0, 8, 12, 4]; on-beat share 66 % |
| snare lane's busiest drop slots are the beats | PASS | modal slot 0; top 4 slots [0, 8, 12, 4]; on-beat share 64 % |

## 3. Coverage and density per section (what L4 is priced against)

| section | t0 | bars | onsets | onsets/bar | beats touched | kick/bar | snare/bar | wub/bar | vocal/bar | lead/bar | mean agree |
|---|---|---|---|---|---|---|---|---|---|---|---|
| intro | 0.000 | 16.0 | 281 | 17.56 | 98.5 % | 0.75 | 0.69 | 6.25 | 0.00 | 9.88 | 2.53 |
| groove | 26.483 | 7.0 | 126 | 18.00 | 96.6 % | 5.86 | 1.86 | 1.57 | 1.00 | 7.71 | 2.55 |
| kill_bar | 38.069 | 1.0 | 9 | 9.00 | 60.0 % | 1.00 | 1.00 | 1.00 | 5.00 | 1.00 | 2.72 |
| groove_b | 39.724 | 7.0 | 173 | 24.71 | 96.6 % | 6.43 | 7.00 | 5.14 | 0.00 | 6.14 | 2.56 |
| void_bar | 51.310 | 1.0 | 8 | 8.00 | 80.0 % | 2.00 | 1.00 | 0.00 | 5.00 | 0.00 | 2.53 |
| build | 52.966 | 4.0 | 53 | 13.25 | 94.1 % | 2.50 | 3.50 | 2.75 | 0.75 | 3.75 | 2.73 |
| starve | 59.586 | 1.0 | 6 | 6.00 | 80.0 % | 1.00 | 1.00 | 0.00 | 0.00 | 4.00 | 2.58 |
| drop1 | 61.241 | 15.0 | 180 | 12.00 | 90.2 % | 2.53 | 5.33 | 0.00 | 0.13 | 4.00 | 2.63 |
| drop1_ride | 86.069 | 7.0 | 146 | 20.86 | 96.6 % | 6.29 | 5.00 | 3.43 | 0.57 | 5.57 | 2.53 |
| kill_1b | 97.655 | 2.0 | 25 | 12.50 | 88.9 % | 1.50 | 4.50 | 0.00 | 4.50 | 2.00 | 2.66 |
| drop1b | 100.966 | 15.0 | 247 | 16.47 | 95.1 % | 4.27 | 6.80 | 0.00 | 0.47 | 4.93 | 2.56 |
| breakdown | 125.793 | 8.0 | 51 | 6.38 | 75.8 % | 0.38 | 0.00 | 0.13 | 0.38 | 5.50 | 2.58 |
| melodic | 139.034 | 15.0 | 214 | 14.27 | 96.7 % | 0.80 | 0.27 | 4.93 | 0.00 | 8.27 | 2.37 |
| lift2 | 163.862 | 1.0 | 23 | 23.00 | 80.0 % | 7.00 | 7.00 | 3.00 | 0.00 | 6.00 | 2.61 |
| groove2 | 165.517 | 7.0 | 94 | 13.43 | 96.6 % | 4.14 | 1.43 | 0.00 | 0.57 | 7.29 | 2.55 |
| kill_bar2 | 177.103 | 1.0 | 10 | 10.00 | 80.0 % | 2.00 | 1.00 | 0.00 | 5.00 | 2.00 | 2.77 |
| groove2_b | 178.759 | 7.0 | 174 | 24.86 | 96.6 % | 6.71 | 7.29 | 4.00 | 0.00 | 6.86 | 2.55 |
| void_bar2 | 190.345 | 1.0 | 8 | 8.00 | 60.0 % | 2.00 | 2.00 | 0.00 | 4.00 | 0.00 | 2.67 |
| build2 | 192.000 | 4.0 | 58 | 14.50 | 94.1 % | 3.25 | 3.75 | 2.50 | 1.00 | 4.00 | 2.76 |
| starve2 | 198.621 | 1.0 | 6 | 6.00 | 80.0 % | 1.00 | 1.00 | 0.00 | 0.00 | 4.00 | 2.58 |
| drop2 | 200.276 | 15.0 | 170 | 11.33 | 80.3 % | 2.27 | 4.47 | 0.00 | 0.13 | 4.47 | 2.66 |
| drop2_ride | 225.103 | 7.0 | 142 | 20.29 | 96.6 % | 6.43 | 3.57 | 2.57 | 2.00 | 5.71 | 2.52 |
| kill_2b | 236.690 | 2.0 | 18 | 9.00 | 88.9 % | 1.50 | 5.00 | 0.00 | 2.50 | 0.00 | 2.77 |
| drop2b | 240.000 | 15.0 | 194 | 12.93 | 95.1 % | 3.20 | 5.47 | 0.00 | 0.73 | 3.53 | 2.54 |
| outro | 264.828 | 8.0 | 6 | 0.75 | 12.1 % | 0.37 | 0.25 | 0.00 | 0.12 | 0.00 | 2.44 |
| tail | 278.069 | 8.0 | 0 | 0.00 | 0.0 % | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |

### 3.1 wub LFO rate segments (RL-BRIEF L7e — the size lane must follow these)

| bars | t0 | t1 | rate | onsets | confidence |
|---|---|---|---|---|---|
| 2–2 | 3.310 | 4.965 | **1/4** | 6 | med |
| 4–4 | 6.621 | 8.276 | **1/4** | 4 | high |
| 6–6 | 9.931 | 11.586 | **1/4** | 6 | med |
| 8–8 | 13.241 | 14.897 | **1/4T** | 9 | med |
| 9–9 | 14.897 | 16.552 | **1/4** | 6 | med |
| 11–11 | 18.207 | 19.862 | **1/4** | 6 | med |
| 17–17 | 28.138 | 29.793 | **1/4T** | 5 | med |
| 25–29 | 41.379 | 49.655 | **1/4** | 28 | low |
| 54–55 | 89.379 | 92.690 | **1/4** | 11 | med |
| 85–86 | 140.690 | 144.000 | **1/4** | 10 | med |
| 87–87 | 144.000 | 145.655 | **1/8** | 8 | high |
| 88–88 | 145.655 | 147.310 | **1/4** | 4 | high |
| 90–90 | 148.965 | 150.621 | **1/4** | 7 | med |
| 92–92 | 152.276 | 153.931 | **1/4T** | 9 | med |
| 93–95 | 153.931 | 158.897 | **1/4** | 7 | low |
| 111–113 | 183.724 | 188.690 | **1/4** | 20 | low |
| 138–141 | 228.414 | 235.035 | **1/4** | 18 | med |

## 4. The groove map — where the notes actually sit

Median residual (raw − 1/16 step) per 16th slot, drops only. Slot 0/4/8/12 are the beats. A large residual on an off-slot is the track's own feel, not detector noise: this drop leans on 8th triplets (the 1/12 column in §1) and the odd slots pull tens of milliseconds. **Author a tick on one of those slots to `t_s`, not to the step.**

| lane | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 | 14 | 15 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| kick | -11<br>n=70 | +34<br>n=4 | +17<br>n=10 | -24<br>n=9 | +14<br>n=19 | +27<br>n=3 | +8<br>n=15 | +33<br>n=3 | -9<br>n=69 | +42<br>n=4 | +8<br>n=10 | -16<br>n=10 | -4<br>n=22 | -8<br>n=5 | +0<br>n=15 | +1<br>n=5 |
| snare | -4<br>n=70 | +18<br>n=4 | +9<br>n=7 | +8<br>n=3 | +5<br>n=58 | -23<br>n=6 | +9<br>n=30 | +4<br>n=16 | -4<br>n=64 | +15<br>n=2 | +0<br>n=5 | +0<br>n=14 | +2<br>n=58 | +0<br>n=8 | +11<br>n=33 | -2<br>n=13 |
| wub | +4<br>n=2 | -13<br>n=4 | · | +2<br>n=2 | +14<br>n=2 | -18<br>n=3 | -9<br>n=2 | +9<br>n=2 | -4<br>n=4 | -11<br>n=6 | +18<br>n=2 | +1<br>n=2 | -2<br>n=6 | +9<br>n=1 | -13<br>n=1 | -13<br>n=3 |
| vocal | +0<br>n=2 | · | · | +0<br>n=1 | +2<br>n=2 | · | +2<br>n=5 | · | +7<br>n=2 | -16<br>n=3 | +36<br>n=1 | -12<br>n=4 | +8<br>n=11 | +30<br>n=2 | +22<br>n=6 | -2<br>n=1 |
| lead | -2<br>n=26 | +15<br>n=44 | +12<br>n=4 | +0<br>n=9 | +5<br>n=53 | +1<br>n=6 | +9<br>n=28 | +5<br>n=8 | -2<br>n=21 | +3<br>n=21 | +11<br>n=11 | +0<br>n=10 | +3<br>n=56 | +0<br>n=1 | +4<br>n=27 | +1<br>n=8 |

## 5. The bars

Bars are numbered from the annex's downbeat0. `LFO` is the wub rate in force for that bar.


### intro

```
bar    t0       lane   0123456789abcdef   LFO
```

```
0      0.000    kick   ................  
                snare  11..............
                wub    5.56.6.x....6...
                vocal  ................
                lead   31.2..3..3..3.32
```

> wub@0.337 s (step 3, +26 ms vs 1/16; sits on 1/24 -8 ms) — author to t_s; wub@0.673 s (step 7, -51 ms vs 1/16; sits on 1/32 +1 ms) — author to t_s; wub@1.202 s (step 12, -40 ms vs 1/16; sits on 1/32 +12 ms) — author to t_s

```
1      1.655    kick   ................  
                snare  ...1............
                wub    7.....x7.....6.7
                vocal  ................
                lead   2.12..3..3..4.3.
```

> wub@2.952 s (step 13, -48 ms vs 1/16; sits on 1/32 +4 ms) — author to t_s; wub@3.175 s (step 15, -32 ms vs 1/16; sits on 1/12 +3 ms) — author to t_s

```
2      3.310    kick   ................  1/4
                snare  ................
                wub    x.x...x.x6..x...
                vocal  ................
                lead   4.15.15..5..5.31
```

```
3      4.966    kick   ................  
                snare  ................
                wub    x.x.x.7...6.6..8
                vocal  ................
                lead   4225.24.14.25.52
```

> wub@5.216 s (step 2, +43 ms vs 1/16; sits on 1/32 -8 ms) — author to t_s; wub@5.332 s (step 4, -47 ms vs 1/16; sits on 1/32 +4 ms) — author to t_s; wub@5.561 s (step 6, -25 ms vs 1/16; sits on off -25 ms) — author to t_s; wub@6.237 s (step 12, +31 ms vs 1/16; sits on 1/32 -21 ms) — author to t_s; wub@6.484 s (step 15, -33 ms vs 1/16; sits on 1/12 +1 ms) — author to t_s

```
4      6.621    kick   ................  1/4
                snare  ................
                wub    x.x..7x.....x...
                vocal  ................
                lead   4225135.35.25.52
```

```
5      8.276    kick   ................  
                snare  ................
                wub    .x.xx.x.x.7..x.x
                vocal  ................
                lead   4235135125.25.43
```

> wub@8.728 s (step 4, +38 ms vs 1/16; sits on 1/32 -14 ms) — author to t_s; wub@9.146 s (step 8, +42 ms vs 1/16; sits on 1/32 -9 ms) — author to t_s

```
6      9.931    kick   ................  1/4
                snare  ................
                wub    x....x6x.76.x...
                vocal  ................
                lead   4.35.35.35..5.4.
```

> wub@10.405 s (step 5, -43 ms vs 1/16; sits on 1/24 -8 ms) — author to t_s; wub@11.128 s (step 12, -44 ms vs 1/16; sits on 1/32 +8 ms) — author to t_s

```
7      11.586   kick   ................  
                snare  ................
                wub    x..x67..x..xx.7.
                vocal  ................
                lead   41.5.35.25.25.5.
```

> wub@12.443 s (step 8, +29 ms vs 1/16; sits on 1/32 -22 ms) — author to t_s; wub@12.698 s (step 11, -26 ms vs 1/16; sits on 1/12 +9 ms) — author to t_s

```
8      13.241   kick   ................  1/4T
                snare  ................
                wub    7..x.xx..xx.7.x.
                vocal  ................
                lead   5.46.36.35.35.53
```

> wub@14.312 s (step 10, +36 ms vs 1/16; sits on 1/32 -15 ms) — author to t_s

```
9      14.897   kick   ................  1/4
                snare  ................
                wub    x..x.x.x.x.x...7
                vocal  ................
                lead   5.35.36.35.36.53
```

> wub@14.849 s (step 0, -47 ms vs 1/16; sits on 1/32 +4 ms) — author to t_s; wub@15.781 s (step 9, -47 ms vs 1/16; sits on 1/32 +5 ms) — author to t_s; wub@16.080 s (step 11, +45 ms vs 1/16; sits on 1/32 -6 ms) — author to t_s

```
10     16.552   kick   ................  
                snare  ................
                wub    7.xx.x..7..8..x.
                vocal  ................
                lead   4.36.46.46.36.6.
```

> wub@16.898 s (step 3, +36 ms vs 1/16; sits on 1/24 +2 ms) — author to t_s

```
11     18.207   kick   ................  1/4
                snare  ................
                wub    ...x.x..x.x77...
                vocal  ................
                lead   5.36.45.36.36.5.
```

> wub@18.480 s (step 3, -37 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; wub@18.773 s (step 5, +49 ms vs 1/16; sits on 1/32 -3 ms) — author to t_s; wub@19.493 s (step 12, +45 ms vs 1/16; sits on 1/32 -7 ms) — author to t_s

```
12     19.862   kick   ................  
                snare  ................
                wub    .......6.4.7x...
                vocal  ................
                lead   5.36.37.36.47.7.
```

> wub@20.613 s (step 7, +27 ms vs 1/16; sits on 1/24 -7 ms) — author to t_s; wub@20.973 s (step 11, -27 ms vs 1/16; sits on 1/12 +8 ms) — author to t_s

```
13     21.517   kick   ................  
                snare  ................
                wub    ...7..x.x...x...
                vocal  ................
                lead   6.46.47..6.27.7.
```

> wub@21.867 s (step 3, +40 ms vs 1/16; sits on 1/24 +5 ms) — author to t_s

```
14     23.172   kick   5...8...x...x...  
                snare  1...........x...
                wub    7.xxx.x.....7...
                vocal  ................
                lead   6..7.37..7..6.7.
```

```
15     24.828   kick   8.x.x.x.x.x.71..  
                snare  x.....x.x.x.x.x.
                wub    6.x....77..x..3.
                vocal  ................
                lead   6..7..6..7.57.4.
```

> kick@26.224 s (step 13, +52 ms vs 1/16; sits on 1/32 -0 ms) — author to t_s; wub@25.524 s (step 7, -27 ms vs 1/16; sits on 1/12 +7 ms) — author to t_s; wub@25.934 s (step 11, -32 ms vs 1/16; sits on 1/12 +3 ms) — author to t_s


### groove

```
bar    t0       lane   0123456789abcdef   LFO
```

```
16     26.483   kick   7.78575.65...43.  
                snare  51...5.....6....
                wub    ...1...........3
                vocal  ................
                lead   x..x..x..x..x.x.
```

> kick@26.517 s (step 0, +34 ms vs 1/16; sits on 1/32 -17 ms) — author to t_s; kick@26.932 s (step 4, +36 ms vs 1/16; sits on 1/32 -16 ms) — author to t_s; kick@27.025 s (step 5, +25 ms vs 1/16; sits on 1/12 -9 ms) — author to t_s; kick@27.150 s (step 6, +46 ms vs 1/16; sits on 1/32 -5 ms) — author to t_s; kick@27.957 s (step 14, +26 ms vs 1/16; sits on off +26 ms) — author to t_s; wub@26.761 s (step 3, -32 ms vs 1/16; sits on 1/12 +2 ms) — author to t_s

```
17     28.138   kick   2.11..1.......7.  1/4T
                snare  .....3........x.
                wub    4..3.32..1......
                vocal  ...7............
                lead   x..x.7x..x.xx.x.
```

> wub@28.186 s (step 0, +48 ms vs 1/16; sits on 1/32 -4 ms) — author to t_s; wub@28.610 s (step 5, -45 ms vs 1/16; sits on 1/32 +6 ms) — author to t_s; wub@29.031 s (step 9, -38 ms vs 1/16; sits on 1/24 -4 ms) — author to t_s

```
18     29.793   kick   x6.7.6..6..44.4.  
                snare  7....2.....2....
                wub    ................
                vocal  ................
                lead   x..x.xx..x.xx.x.
```

> kick@29.939 s (step 1, +43 ms vs 1/16; sits on 1/12 +8 ms) — author to t_s; kick@30.888 s (step 11, -43 ms vs 1/16; sits on 1/12 -8 ms) — author to t_s; kick@30.996 s (step 12, -39 ms vs 1/16; sits on 1/32 +13 ms) — author to t_s

```
19     31.448   kick   2..2..1.........  
                snare  ................
                wub    ................
                vocal  ...7............
                lead   x..x.xx..x.xx.x.
```

> kick@31.478 s (step 0, +29 ms vs 1/16; sits on 1/32 -22 ms) — author to t_s

```
20     33.103   kick   7.774.65.5.44.33  
                snare  5...............
                wub    ................
                vocal  ......x..x..x...
                lead   x..x.xx..x.8x.x.
```

> kick@33.277 s (step 2, -33 ms vs 1/16; sits on 1/32 +18 ms) — author to t_s; kick@33.683 s (step 6, -41 ms vs 1/16; sits on 1/32 +11 ms) — author to t_s; kick@34.000 s (step 9, -35 ms vs 1/16; sits on 1/24 -0 ms) — author to t_s; kick@34.206 s (step 11, -36 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s

```
21     34.759   kick   ...1..........6.  
                snare  ..............7.
                wub    ................
                vocal  ...x.......x....
                lead   x..x.xx..x.xx.x.
```

> vocal@35.033 s (step 3, -36 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s

```
22     36.414   kick   5...............  
                snare  3...............
                wub    1....1...4......
                vocal  ................
                lead   x..x.xx..x.xx.x.
```

> wub@36.888 s (step 5, -43 ms vs 1/16; sits on 1/32 +8 ms) — author to t_s


### kill_bar

```
bar    t0       lane   0123456789abcdef   LFO
```

```
23     38.069   kick   x...............  
                snare  x.............1.
                wub    2...............
                vocal  .xx..x.x.......x
                lead   6..............x
```

> snare@39.486 s (step 14, -32 ms vs 1/16; sits on 1/32 +20 ms) — author to t_s; vocal@38.316 s (step 2, +40 ms vs 1/16; sits on 1/32 -12 ms) — author to t_s; vocal@38.539 s (step 5, -47 ms vs 1/16; sits on 1/32 +5 ms) — author to t_s; vocal@38.760 s (step 7, -33 ms vs 1/16; sits on 1/12 +1 ms) — author to t_s; lead@39.671 s (step 15, +51 ms vs 1/16; sits on 1/32 -1 ms) — author to t_s


### groove_b

```
bar    t0       lane   0123456789abcdef   LFO
```

```
24     39.724   kick   6...6...7...6...  
                snare  6...71..x..18...
                wub    34...4..45..5...
                vocal  ................
                lead   ...x.xx..x.xx.x.
```

> wub@39.796 s (step 1, -32 ms vs 1/16; sits on 1/24 +3 ms) — author to t_s; wub@40.516 s (step 8, -36 ms vs 1/16; sits on 1/32 +16 ms) — author to t_s; wub@40.940 s (step 12, -26 ms vs 1/16; sits on off -26 ms) — author to t_s

```
25     41.379   kick   6...6...7...6...  1/4
                snare  6.......x..37.1.
                wub    4....5...5..5...
                vocal  ................
                lead   x..x.xx..x..x.x.
```

```
26     43.034   kick   6...6...7...6...  1/4
                snare  6....2...4..x...
                wub    5..6..6..6......
                vocal  ................
                lead   x..x..x..x..x.x.
```

```
27     44.690   kick   6...6...7...6...  1/4
                snare  7....1...1.37...
                wub    .6..6....6...67.
                vocal  ................
                lead   x..x.xx..x..x.x.
```

> wub@44.765 s (step 1, -28 ms vs 1/16; sits on 1/24 +7 ms) — author to t_s

```
28     46.345   kick   6.7.5.7.6.7.5.7.  1/4
                snare  7.x.7.x67.x.x.x6
                wub    7...7....7..66.x
                vocal  ................
                lead   x...x...x...x...
```

> wub@47.305 s (step 9, +29 ms vs 1/16; sits on 1/12 -5 ms) — author to t_s; wub@47.726 s (step 13, +36 ms vs 1/16; sits on 1/12 +2 ms) — author to t_s

```
29     48.000   kick   5.7.5.7.6.7.5.7.  1/4
                snare  x.x.x.x7x.x.x.x5
                wub    747.757.x7..8...
                vocal  ................
                lead   x.7.x.6.x...x...
```

> wub@48.649 s (step 6, +28 ms vs 1/16; sits on 1/32 -24 ms) — author to t_s

```
30     49.655   kick   45654554.544232.  
                snare  8.7...5.6.676.7.
                wub    .4..1...........
                vocal  ................
                lead   x.x.x.x.....x.x.
```

> kick@50.199 s (step 5, +26 ms vs 1/16; sits on 1/12 -8 ms) — author to t_s; kick@50.727 s (step 10, +37 ms vs 1/16; sits on 1/32 -14 ms) — author to t_s; kick@50.828 s (step 11, +35 ms vs 1/16; sits on 1/24 +1 ms) — author to t_s; kick@50.942 s (step 12, +45 ms vs 1/16; sits on 1/32 -7 ms) — author to t_s; kick@51.046 s (step 13, +46 ms vs 1/16; sits on 1/32 -6 ms) — author to t_s; kick@51.145 s (step 14, +42 ms vs 1/16; sits on 1/32 -10 ms) — author to t_s


### void_bar

```
bar    t0       lane   0123456789abcdef   LFO
```

```
31     51.310   kick   6...............  
                snare  x...............
                wub    3...............
                vocal  x.....x.7x......
                lead   ................
```

> vocal@51.354 s (step 0, +44 ms vs 1/16; sits on 1/32 -8 ms) — author to t_s; vocal@51.891 s (step 6, -40 ms vs 1/16; sits on 1/32 +12 ms) — author to t_s


### build

```
bar    t0       lane   0123456789abcdef   LFO
```

```
32     52.966   kick   x.......2.......  
                snare  x...5...x...x...
                wub    ............4...
                vocal  7.x.............
                lead   .5..58...x..x...
```

> wub@54.169 s (step 12, -38 ms vs 1/16; sits on 1/32 +14 ms) — author to t_s; lead@53.513 s (step 5, +30 ms vs 1/16; sits on 1/12 -4 ms) — author to t_s; lead@53.847 s (step 9, -50 ms vs 1/16; sits on 1/32 +2 ms) — author to t_s; lead@54.253 s (step 12, +46 ms vs 1/16; sits on 1/32 -5 ms) — author to t_s

```
33     54.621   kick   ....1...1...1...  
                snare  7...x...x...x...
                wub    5...6...7...4...
                vocal  ................
                lead   x...7...x...x...
```

> wub@54.578 s (step 0, -42 ms vs 1/16; sits on 1/32 +10 ms) — author to t_s; wub@54.996 s (step 4, -38 ms vs 1/16; sits on 1/32 +14 ms) — author to t_s; wub@55.824 s (step 12, -38 ms vs 1/16; sits on 1/32 +13 ms) — author to t_s; lead@54.666 s (step 0, +45 ms vs 1/16; sits on 1/32 -7 ms) — author to t_s; lead@55.060 s (step 4, +26 ms vs 1/16; sits on off +26 ms) — author to t_s; lead@55.481 s (step 8, +33 ms vs 1/16; sits on 1/32 -19 ms) — author to t_s; lead@55.902 s (step 12, +40 ms vs 1/16; sits on 1/32 -12 ms) — author to t_s

```
34     56.276   kick   2.......3...1...  
                snare  x...x...x...x...
                wub    6...4...7...6...
                vocal  ................
                lead   x...x...8...x...
```

> wub@56.236 s (step 0, -40 ms vs 1/16; sits on 1/32 +12 ms) — author to t_s; wub@56.660 s (step 4, -30 ms vs 1/16; sits on 1/32 +22 ms) — author to t_s; wub@57.075 s (step 8, -29 ms vs 1/16; sits on 1/32 +23 ms) — author to t_s; wub@57.475 s (step 12, -42 ms vs 1/16; sits on 1/32 +10 ms) — author to t_s; lead@56.308 s (step 0, +32 ms vs 1/16; sits on 1/32 -19 ms) — author to t_s; lead@56.715 s (step 4, +25 ms vs 1/16; sits on off +25 ms) — author to t_s; lead@57.144 s (step 8, +41 ms vs 1/16; sits on 1/32 -11 ms) — author to t_s; lead@57.565 s (step 12, +48 ms vs 1/16; sits on 1/32 -4 ms) — author to t_s

```
35     57.931   kick   1...1...........  
                snare  x...x...........
                wub    7...6...........
                vocal  ........x...x...
                lead   x...x...........
```

> wub@57.905 s (step 0, -26 ms vs 1/16; sits on off +26 ms) — author to t_s; wub@58.308 s (step 4, -37 ms vs 1/16; sits on 1/32 +15 ms) — author to t_s; vocal@58.790 s (step 8, +31 ms vs 1/16; sits on 1/32 -20 ms) — author to t_s; lead@57.971 s (step 0, +40 ms vs 1/16; sits on 1/32 -11 ms) — author to t_s; lead@58.375 s (step 4, +30 ms vs 1/16; sits on 1/32 -22 ms) — author to t_s


### starve

```
bar    t0       lane   0123456789abcdef   LFO
```

```
36     59.586   kick   x...............  
                snare  x...............
                wub    ................
                vocal  ................
                lead   .1...7..6...6...
```

> lead@60.053 s (step 5, -51 ms vs 1/16; sits on 1/32 +1 ms) — author to t_s; lead@60.465 s (step 8, +51 ms vs 1/16; sits on 1/32 -1 ms) — author to t_s


### drop1

```
bar    t0       lane   0123456789abcdef   LFO
```

```
37     61.241   kick   x.......x.......  
                snare  x...7...x...7...
                wub    ................
                vocal  ................
                lead   .6..x...x...x...
```

> lead@62.026 s (step 8, -43 ms vs 1/16; sits on 1/32 +9 ms) — author to t_s

```
38     62.897   kick   x.......x.......  
                snare  x...7...x...x...
                wub    ................
                vocal  ................
                lead   67..7.......x...
```

> lead@64.099 s (step 12, -39 ms vs 1/16; sits on 1/32 +12 ms) — author to t_s

```
39     64.552   kick   x.......7.......  
                snare  x...7.7.x...146.
                wub    ................
                vocal  ................
                lead   x...x...x...x..x
```

> snare@65.945 s (step 13, +48 ms vs 1/16; sits on 1/32 -4 ms) — author to t_s; snare@66.049 s (step 14, +49 ms vs 1/16; sits on 1/32 -2 ms) — author to t_s; lead@64.926 s (step 4, -40 ms vs 1/16; sits on 1/32 +12 ms) — author to t_s; lead@65.338 s (step 8, -41 ms vs 1/16; sits on 1/32 +10 ms) — author to t_s; lead@65.843 s (step 12, +50 ms vs 1/16; sits on 1/32 -2 ms) — author to t_s; lead@66.052 s (step 15, -51 ms vs 1/16; sits on 1/32 +0 ms) — author to t_s

```
40     66.207   kick   x...............  
                snare  x...x.x.2...5.1.
                wub    ................
                vocal  ............x.x.
                lead   16..2...4...2...
```

> snare@66.647 s (step 4, +26 ms vs 1/16; sits on off -25 ms) — author to t_s; snare@66.859 s (step 6, +31 ms vs 1/16; sits on 1/32 -20 ms) — author to t_s; snare@67.085 s (step 8, +51 ms vs 1/16; sits on 1/32 -1 ms) — author to t_s; snare@67.489 s (step 12, +40 ms vs 1/16; sits on 1/32 -11 ms) — author to t_s; snare@67.698 s (step 14, +43 ms vs 1/16; sits on 1/32 -9 ms) — author to t_s; vocal@67.698 s (step 14, +43 ms vs 1/16; sits on 1/32 -9 ms) — author to t_s; lead@66.647 s (step 4, +26 ms vs 1/16; sits on off -25 ms) — author to t_s; lead@67.085 s (step 8, +51 ms vs 1/16; sits on 1/32 -1 ms) — author to t_s; lead@67.498 s (step 12, +49 ms vs 1/16; sits on 1/32 -2 ms) — author to t_s

```
41     67.862   kick   x.......8.......  
                snare  x...7...x...x..x
                wub    ................
                vocal  ................
                lead   45..x...7...7...
```

```
42     69.517   kick   x.......x.......  
                snare  x.5.x...x...6...
                wub    ................
                vocal  ................
                lead   .6..4.......x...
```

> snare@69.758 s (step 2, +34 ms vs 1/16; sits on 1/32 -17 ms) — author to t_s; snare@69.965 s (step 4, +34 ms vs 1/16; sits on 1/32 -18 ms) — author to t_s; lead@69.965 s (step 4, +34 ms vs 1/16; sits on 1/32 -18 ms) — author to t_s; lead@70.722 s (step 12, -36 ms vs 1/16; sits on 1/32 +15 ms) — author to t_s

```
43     71.172   kick   x.......7.......  
                snare  x...7...x...7.x.
                wub    ................
                vocal  ................
                lead   x7..........x...
```

> lead@71.134 s (step 0, -38 ms vs 1/16; sits on 1/32 +14 ms) — author to t_s

```
44     72.828   kick   x.......x.......  
                snare  x...7.x.x.....7.
                wub    ................
                vocal  ................
                lead   67..7.2..5..x.x.
```

> snare@73.273 s (step 4, +32 ms vs 1/16; sits on 1/32 -20 ms) — author to t_s; snare@73.482 s (step 6, +34 ms vs 1/16; sits on 1/32 -18 ms) — author to t_s; snare@74.327 s (step 14, +51 ms vs 1/16; sits on 1/32 -0 ms) — author to t_s; lead@72.957 s (step 1, +26 ms vs 1/16; sits on 1/12 -8 ms) — author to t_s; lead@73.273 s (step 4, +32 ms vs 1/16; sits on 1/32 -20 ms) — author to t_s; lead@73.482 s (step 6, +34 ms vs 1/16; sits on 1/32 -18 ms) — author to t_s; lead@74.316 s (step 14, +40 ms vs 1/16; sits on 1/32 -12 ms) — author to t_s

```
45     74.483   kick   x.......x.......  
                snare  x...x.x.x...x.3.
                wub    ................
                vocal  ................
                lead   .7..2.5.....2...
```

> lead@74.934 s (step 4, +37 ms vs 1/16; sits on 1/32 -15 ms) — author to t_s; lead@75.761 s (step 12, +37 ms vs 1/16; sits on 1/32 -15 ms) — author to t_s

```
46     76.138   kick   x.......x.......  
                snare  x....6..x...x.x.
                wub    ................
                vocal  ................
                lead   .7..x....5..5.1.
```

> snare@76.608 s (step 5, -47 ms vs 1/16; sits on 1/32 +5 ms) — author to t_s; lead@76.501 s (step 4, -51 ms vs 1/16; sits on 1/32 +1 ms) — author to t_s; lead@77.418 s (step 12, +39 ms vs 1/16; sits on 1/32 -13 ms) — author to t_s

```
47     77.793   kick   x.......8.......  
                snare  x2..x.x.x...7.x.
                wub    ................
                vocal  ................
                lead   .6..7.x.....5.6.
```

> lead@78.245 s (step 4, +38 ms vs 1/16; sits on 1/32 -13 ms) — author to t_s; lead@78.457 s (step 6, +44 ms vs 1/16; sits on 1/32 -8 ms) — author to t_s; lead@79.073 s (step 12, +38 ms vs 1/16; sits on 1/32 -14 ms) — author to t_s

```
48     79.448   kick   x.......x.......  
                snare  x...x.x.x.....6.
                wub    ................
                vocal  ................
                lead   35..3.......x.x.
```

> snare@79.891 s (step 4, +29 ms vs 1/16; sits on 1/32 -23 ms) — author to t_s; snare@80.103 s (step 6, +34 ms vs 1/16; sits on 1/32 -18 ms) — author to t_s; snare@80.945 s (step 14, +48 ms vs 1/16; sits on 1/32 -4 ms) — author to t_s; lead@79.894 s (step 4, +32 ms vs 1/16; sits on 1/32 -20 ms) — author to t_s; lead@80.716 s (step 12, +26 ms vs 1/16; sits on off +26 ms) — author to t_s; lead@80.939 s (step 14, +42 ms vs 1/16; sits on 1/32 -9 ms) — author to t_s

```
49     81.103   kick   x.....4.x....1..  
                snare  x...5...x.....3.
                wub    ................
                vocal  ................
                lead   ..........7.....
```

> kick@82.408 s (step 13, -41 ms vs 1/16; sits on 1/24 -6 ms) — author to t_s; snare@82.591 s (step 14, +39 ms vs 1/16; sits on 1/32 -13 ms) — author to t_s; lead@82.106 s (step 10, -32 ms vs 1/16; sits on 1/32 +20 ms) — author to t_s

```
50     82.759   kick   x.......x.....57  
                snare  x....6..x....4.4
                wub    ................
                vocal  ................
                lead   .........5......
```

> kick@84.178 s (step 14, -29 ms vs 1/16; sits on 1/32 +23 ms) — author to t_s; snare@83.229 s (step 5, -47 ms vs 1/16; sits on 1/32 +5 ms) — author to t_s; snare@84.053 s (step 13, -50 ms vs 1/16; sits on 1/32 +2 ms) — author to t_s; snare@84.271 s (step 15, -39 ms vs 1/16; sits on 1/12 -5 ms) — author to t_s; lead@83.717 s (step 9, +27 ms vs 1/16; sits on 1/12 -8 ms) — author to t_s

```
51     84.414   kick   x..32.6.x.x3..x.  
                snare  x...5...x...xx7x
                wub    ................
                vocal  ................
                lead   1...........1...
```

> kick@84.872 s (step 4, +44 ms vs 1/16; sits on 1/32 -8 ms) — author to t_s


### drop1_ride

```
bar    t0       lane   0123456789abcdef   LFO
```

```
52     86.069   kick   x.2.6...8...6...  
                snare  x....5...3.4x...
                wub    ................
                vocal  ................
                lead   15.x.xx..x.x6.x.
```

> kick@86.236 s (step 2, -40 ms vs 1/16; sits on 1/32 +12 ms) — author to t_s

```
53     87.724   kick   7...7...8...7...  
                snare  7..........3x...
                wub    ................
                vocal  ................
                lead   x..x..x..x.x7.x.
```

```
54     89.379   kick   7...7...8...7...  1/4
                snare  7....1.....3x...
                wub    5....6...7.77...
                vocal  ................
                lead   .x.x..x..x.xx.x.
```

```
55     91.034   kick   6...7..1....7...  1/4
                snare  7..........1x.1.
                wub    6...6...77.87...
                vocal  ................
                lead   x..x.xx..x.xx.x.
```

> kick@91.791 s (step 7, +33 ms vs 1/16; sits on 1/24 -2 ms) — author to t_s; wub@91.498 s (step 4, +50 ms vs 1/16; sits on 1/32 -2 ms) — author to t_s

```
56     92.690   kick   6.x.6.7.6.x.7.x.  
                snare  6...6..77...x..8
                wub    .x.....x.x7..77x
                vocal  ................
                lead   x...x...x...x...
```

```
57     94.345   kick   7.x.7.x.8.x.7.x.  
                snare  x...x..7x...x..7
                wub    .7...7..xx......
                vocal  ......6.........
                lead   7...4...1.......
```

> vocal@95.010 s (step 6, +45 ms vs 1/16; sits on 1/32 -7 ms) — author to t_s

```
58     96.000   kick   x687x.7.x76.x6..  
                snare  x.x.x...x.8.x.7.
                wub    .2...4..........
                vocal  .........x..x.x.
                lead   ........1.....2.
```

> kick@96.133 s (step 1, +30 ms vs 1/16; sits on 1/12 -4 ms) — author to t_s; kick@96.235 s (step 2, +28 ms vs 1/16; sits on 1/32 -24 ms) — author to t_s; kick@96.337 s (step 3, +26 ms vs 1/16; sits on 1/24 -8 ms) — author to t_s; kick@96.978 s (step 9, +47 ms vs 1/16; sits on 1/32 -5 ms) — author to t_s; kick@97.077 s (step 10, +42 ms vs 1/16; sits on 1/32 -9 ms) — author to t_s; kick@97.396 s (step 13, +51 ms vs 1/16; sits on 1/32 -0 ms) — author to t_s; wub@96.055 s (step 1, -48 ms vs 1/16; sits on 1/32 +3 ms) — author to t_s; wub@96.467 s (step 5, -50 ms vs 1/16; sits on 1/32 +2 ms) — author to t_s


### kill_1b

```
bar    t0       lane   0123456789abcdef   LFO
```

```
59     97.655   kick   x...............  
                snare  x...............
                wub    ................
                vocal  ......x.7x.....x
                lead   ................
```

> vocal@98.235 s (step 6, -41 ms vs 1/16; sits on 1/32 +11 ms) — author to t_s

```
60     99.310   kick   x...............  
                snare  x1......xx.xxx.x
                wub    ................
                vocal  7x.......x.xx...
                lead   .1...3..1...2...
```

> snare@100.270 s (step 9, +28 ms vs 1/16; sits on 1/12 -6 ms) — author to t_s; snare@100.409 s (step 11, -39 ms vs 1/16; sits on 1/12 -5 ms) — author to t_s; snare@100.690 s (step 13, +35 ms vs 1/16; sits on 1/12 +1 ms) — author to t_s; snare@100.827 s (step 15, -35 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s; vocal@99.439 s (step 1, +26 ms vs 1/16; sits on 1/12 -9 ms) — author to t_s; vocal@100.287 s (step 9, +46 ms vs 1/16; sits on 1/32 -6 ms) — author to t_s; lead@99.776 s (step 5, -52 ms vs 1/16; sits on 1/32 +0 ms) — author to t_s


### drop1b

```
bar    t0       lane   0123456789abcdef   LFO
```

```
61     100.966  kick   x...8367x..84.6.  
                snare  x.xxx..xx..xx.xx
                wub    ................
                vocal  ................
                lead   ..x.1......1....
```

> kick@101.341 s (step 4, -39 ms vs 1/16; sits on 1/32 +13 ms) — author to t_s; kick@101.445 s (step 5, -38 ms vs 1/16; sits on 1/24 -3 ms) — author to t_s; kick@101.547 s (step 6, -40 ms vs 1/16; sits on 1/32 +12 ms) — author to t_s; kick@101.651 s (step 7, -38 ms vs 1/16; sits on 1/12 -4 ms) — author to t_s; kick@102.153 s (step 11, +50 ms vs 1/16; sits on 1/32 -2 ms) — author to t_s; kick@102.252 s (step 12, +45 ms vs 1/16; sits on 1/32 -7 ms) — author to t_s; kick@102.385 s (step 14, -28 ms vs 1/16; sits on 1/32 +23 ms) — author to t_s

```
62     102.621  kick   x.11....x..x4.6.  
                snare  x...7.x.x..xx..x
                wub    ................
                vocal  ................
                lead   1...1.....4....1
```

> kick@102.792 s (step 2, -36 ms vs 1/16; sits on 1/32 +16 ms) — author to t_s; kick@102.888 s (step 3, -43 ms vs 1/16; sits on 1/32 +8 ms) — author to t_s; kick@103.721 s (step 11, -38 ms vs 1/16; sits on 1/12 -4 ms) — author to t_s; kick@103.906 s (step 12, +44 ms vs 1/16; sits on 1/32 -7 ms) — author to t_s; snare@103.274 s (step 6, +32 ms vs 1/16; sits on 1/32 -19 ms) — author to t_s

```
63     104.276  kick   x..x.7..x..x6...  
                snare  x...x.xxx..xx.x.
                wub    ................
                vocal  ................
                lead   ..7....2........
```

> kick@104.638 s (step 3, +52 ms vs 1/16; sits on 1/32 -0 ms) — author to t_s; kick@104.841 s (step 5, +48 ms vs 1/16; sits on 1/32 -4 ms) — author to t_s; kick@105.378 s (step 11, -36 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s; kick@105.488 s (step 12, -29 ms vs 1/16; sits on 1/32 +23 ms) — author to t_s; snare@105.749 s (step 14, +25 ms vs 1/16; sits on off +25 ms) — author to t_s

```
64     105.931  kick   x...1...........  
                snare  x...x.x.xx.xx.x.
                wub    ................
                vocal  ............x.x.
                lead   ....1.4.1..1..4x
```

> kick@106.391 s (step 4, +46 ms vs 1/16; sits on 1/32 -6 ms) — author to t_s; snare@106.371 s (step 4, +26 ms vs 1/16; sits on off +26 ms) — author to t_s; snare@106.585 s (step 6, +34 ms vs 1/16; sits on 1/32 -18 ms) — author to t_s; snare@106.890 s (step 9, +28 ms vs 1/16; sits on 1/12 -6 ms) — author to t_s; snare@107.029 s (step 11, -40 ms vs 1/16; sits on 1/12 -5 ms) — author to t_s; snare@107.328 s (step 14, -51 ms vs 1/16; sits on 1/32 +1 ms) — author to t_s; lead@106.585 s (step 6, +34 ms vs 1/16; sits on 1/32 -18 ms) — author to t_s; lead@107.032 s (step 11, -37 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; lead@107.328 s (step 14, -51 ms vs 1/16; sits on 1/32 +1 ms) — author to t_s

```
65     107.586  kick   x...1...x..23...  
                snare  x.x.x...x.xxx...
                wub    ................
                vocal  ................
                lead   7.x.......4x....
```

> kick@107.958 s (step 4, -42 ms vs 1/16; sits on 1/32 +10 ms) — author to t_s; kick@108.681 s (step 11, -43 ms vs 1/16; sits on 1/32 +9 ms) — author to t_s; kick@108.797 s (step 12, -30 ms vs 1/16; sits on 1/32 +21 ms) — author to t_s

```
66     109.241  kick   x2......x...21.6  
                snare  x...x.x.x..xx.x.
                wub    ................
                vocal  ................
                lead   14..1.1...x.3...
```

> kick@109.392 s (step 1, +47 ms vs 1/16; sits on 1/32 -4 ms) — author to t_s; kick@110.443 s (step 12, -40 ms vs 1/16; sits on 1/32 +12 ms) — author to t_s; snare@109.688 s (step 4, +33 ms vs 1/16; sits on 1/32 -19 ms) — author to t_s; snare@109.888 s (step 6, +26 ms vs 1/16; sits on off -25 ms) — author to t_s; lead@109.691 s (step 4, +36 ms vs 1/16; sits on 1/32 -16 ms) — author to t_s; lead@109.888 s (step 6, +26 ms vs 1/16; sits on off -25 ms) — author to t_s

```
67     110.897  kick   x...2...x.......  
                snare  x..xx.x7x...x.x.
                wub    ................
                vocal  ................
                lead   .2.x2...4.xx5...
```

> kick@111.279 s (step 4, -32 ms vs 1/16; sits on 1/32 +20 ms) — author to t_s

```
68     112.552  kick   x.......x7......  
                snare  x...5...x...x...
                wub    ................
                vocal  ................
                lead   55..x.x..6..x...
```

> snare@113.006 s (step 4, +40 ms vs 1/16; sits on 1/32 -12 ms) — author to t_s

```
69     114.207  kick   x.......x.......  
                snare  x...7.x.x...x.xx
                wub    ................
                vocal  ................
                lead   .7..7.x.34..2.x.
```

```
70     115.862  kick   x.......x.......  
                snare  x..22.45x...x.7.
                wub    ................
                vocal  ................
                lead   25..x.x7.5..3.8.
```

```
71     117.517  kick   x2......8.......  
                snare  x...x.7xx...6...
                wub    ................
                vocal  ......x.......x.
                lead   15..1.53.3..6...
```

> kick@117.658 s (step 1, +38 ms vs 1/16; sits on 1/12 +3 ms) — author to t_s; vocal@118.999 s (step 14, +34 ms vs 1/16; sits on 1/32 -18 ms) — author to t_s

```
72     119.172  kick   x.......x.......  
                snare  x...5...x...2...
                wub    ................
                vocal  ...........x5...
                lead   .3..x.......x.x.
```

> snare@119.638 s (step 4, +52 ms vs 1/16; sits on 1/32 -0 ms) — author to t_s; lead@120.665 s (step 14, +45 ms vs 1/16; sits on 1/32 -7 ms) — author to t_s

```
73     120.828  kick   x.....4.x.......  
                snare  x...3...x...7...
                wub    ................
                vocal  ................
                lead   .6..x....4..7...
```

```
74     122.483  kick   x.......x.....3.  
                snare  x...1.34x...x...
                wub    ................
                vocal  ................
                lead   ....x.x8....1...
```

> kick@123.963 s (step 14, +32 ms vs 1/16; sits on 1/32 -20 ms) — author to t_s; snare@122.932 s (step 4, +36 ms vs 1/16; sits on 1/32 -16 ms) — author to t_s

```
75     124.138  kick   x..1.27.x.x46.x.  
                snare  x...x.xxx..xxx.x
                wub    ................
                vocal  ............x...
                lead   ..............11
```

> kick@124.415 s (step 3, -33 ms vs 1/16; sits on 1/12 +2 ms) — author to t_s; kick@124.682 s (step 5, +27 ms vs 1/16; sits on 1/12 -7 ms) — author to t_s; kick@124.802 s (step 6, +43 ms vs 1/16; sits on 1/32 -9 ms) — author to t_s; kick@125.353 s (step 12, -26 ms vs 1/16; sits on off +25 ms) — author to t_s


### breakdown

```
bar    t0       lane   0123456789abcdef   LFO
```

```
76     125.793  kick   x.7.............  
                snare  ................
                wub    ................
                vocal  ....x...........
                lead   ............2...
```

> kick@125.823 s (step 0, +30 ms vs 1/16; sits on 1/32 -22 ms) — author to t_s; lead@127.060 s (step 12, +25 ms vs 1/16; sits on off +25 ms) — author to t_s

```
78     129.103  kick   ................  
                snare  ................
                wub    ................
                vocal  ................
                lead   4.............3.
```

```
79     130.759  kick   ................  
                snare  ................
                wub    ................
                vocal  ................
                lead   ...4..3..4..4.52
```

```
80     132.414  kick   ................  
                snare  ................
                wub    ................
                vocal  ................
                lead   3325..5..4..4.4.
```

```
81     134.069  kick   ................  
                snare  ................
                wub    ................
                vocal  ................
                lead   3..4.24..4.25.43
```

```
82     135.724  kick   ................  
                snare  ................
                wub    ................
                vocal  ................
                lead   3323234.45..3.43
```

```
83     137.379  kick   ................  
                snare  ................
                wub    ................
                vocal  .........6..7...
                lead   .3.4..4..3..4...
```


### melodic

```
bar    t0       lane   0123456789abcdef   LFO
```

```
84     139.034  kick   2....4.3.31.11..  
                snare  ................
                wub    1..1..4..x......
                vocal  ................
                lead   4...............
```

> kick@139.723 s (step 7, -35 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s; kick@139.999 s (step 9, +33 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s; kick@140.103 s (step 10, +34 ms vs 1/16; sits on 1/32 -17 ms) — author to t_s; kick@140.246 s (step 12, -30 ms vs 1/16; sits on 1/32 +22 ms) — author to t_s; kick@140.353 s (step 13, -26 ms vs 1/16; sits on 1/24 +8 ms) — author to t_s; wub@139.294 s (step 3, -51 ms vs 1/16; sits on 1/32 +0 ms) — author to t_s

```
85     140.690  kick   .2..............  1/4
                snare  ...1............
                wub    6..x.......x7..x
                vocal  ................
                lead   ...4.....4..64.4
```

> wub@141.790 s (step 11, -38 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; wub@142.211 s (step 15, -31 ms vs 1/16; sits on 1/12 +4 ms) — author to t_s

```
86     142.345  kick   ................  1/4
                snare  ................
                wub    x.xx....xx..x...
                vocal  ................
                lead   64.65.6..6..6465
```

> wub@142.594 s (step 2, +42 ms vs 1/16; sits on 1/32 -10 ms) — author to t_s; lead@142.785 s (step 4, +27 ms vs 1/16; sits on off -25 ms) — author to t_s

```
87     144.000  kick   ................  1/8
                snare  ................
                wub    ..+.x.7...776.x.
                vocal  ................
                lead   65.6.5.556.67575
```

> wub@144.179 s (step 2, -28 ms vs 1/16; sits on 1/32 +23 ms) — author to t_s; wub@144.254 s (step 2, +47 ms vs 1/16; sits on 1/32 -5 ms) — author to t_s; wub@144.367 s (step 4, -47 ms vs 1/16; sits on 1/32 +5 ms) — author to t_s; wub@145.072 s (step 10, +38 ms vs 1/16; sits on 1/32 -14 ms) — author to t_s; wub@145.168 s (step 11, +30 ms vs 1/16; sits on 1/24 -4 ms) — author to t_s; wub@145.273 s (step 12, +31 ms vs 1/16; sits on 1/32 -20 ms) — author to t_s; wub@145.482 s (step 14, +33 ms vs 1/16; sits on 1/32 -18 ms) — author to t_s; lead@144.141 s (step 1, +37 ms vs 1/16; sits on 1/12 +3 ms) — author to t_s; lead@144.686 s (step 7, -38 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; wub 2nd onset in slot 2 @144.254 s

```
88     145.655  kick   ................  1/4
                snare  ................
                wub    x.....x..x....x.
                vocal  ................
                lead   5547.67..7..7.75
```

```
89     147.310  kick   ................  
                snare  ................
                wub    .x.x..x.x.7..xxx
                vocal  ................
                lead   .6..566.67.67.65
```

> wub@147.664 s (step 3, +44 ms vs 1/16; sits on 1/32 -8 ms) — author to t_s; wub@148.178 s (step 8, +40 ms vs 1/16; sits on 1/32 -12 ms) — author to t_s

```
90     148.966  kick   ................  1/4
                snare  ................
                wub    ..x..x.xx8..x.x.
                vocal  ................
                lead   6.67567..7..6...
```

> wub@149.206 s (step 2, +33 ms vs 1/16; sits on 1/32 -18 ms) — author to t_s; wub@150.163 s (step 12, -44 ms vs 1/16; sits on 1/32 +8 ms) — author to t_s

```
91     150.621  kick   ................  
                snare  ................
                wub    ...x..x.x..x.x..
                vocal  ................
                lead   5..6..6.45..6.64
```

> wub@151.487 s (step 8, +39 ms vs 1/16; sits on 1/32 -13 ms) — author to t_s; lead@150.654 s (step 0, +33 ms vs 1/16; sits on 1/32 -18 ms) — author to t_s

```
92     152.276  kick   ................  1/4T
                snare  ................
                wub    x..x.x..xxx.xxx.
                vocal  ................
                lead   7.57567..7.66.7.
```

```
93     153.931  kick   ................  1/4
                snare  ................
                wub    ..x..x..7..x....
                vocal  ................
                lead   6..65.7.56.57.76
```

> wub@154.108 s (step 2, -30 ms vs 1/16; sits on 1/32 +22 ms) — author to t_s; lead@155.019 s (step 11, -50 ms vs 1/16; sits on 1/32 +2 ms) — author to t_s

```
94     155.586  kick   ................  1/4
                snare  ................
                wub    ......x.........
                vocal  ................
                lead   6.57667.67.67.7.
```

```
95     157.241  kick   ................  1/4
                snare  ................
                wub    x..............x
                vocal  ................
                lead   7.67.77.67.67.7.
```

> wub@158.755 s (step 15, -38 ms vs 1/16; sits on 1/12 -4 ms) — author to t_s

```
96     158.897  kick   ................  
                snare  ................
                wub    x..........xx...
                vocal  ................
                lead   6..7.58..x..8.x.
```

> wub@158.941 s (step 0, +44 ms vs 1/16; sits on 1/32 -8 ms) — author to t_s

```
97     160.552  kick   ................  
                snare  ................
                wub    ...7....x.x.x...
                vocal  ................
                lead   7..8..x.57..x.8.
```

```
98     162.207  kick   5...x...x...x...  
                snare  3...6.......x...
                wub    x.x.x.x.......7.
                vocal  ................
                lead   7..x..x..7..7.x.
```

> wub@162.386 s (step 2, -28 ms vs 1/16; sits on 1/32 +24 ms) — author to t_s; wub@162.595 s (step 4, -26 ms vs 1/16; sits on off +26 ms) — author to t_s


### lift2

```
bar    t0       lane   0123456789abcdef   LFO
```

```
99     163.862  kick   x.x.x.x.x.x.8.x.  
                snare  x.....x.x.x.x.x.
                wub    x.......4...3...
                vocal  ................
                lead   ...x..7..8..7.7.
```

> wub@163.910 s (step 0, +48 ms vs 1/16; sits on 1/32 -4 ms) — author to t_s; wub@165.152 s (step 12, +48 ms vs 1/16; sits on 1/32 -3 ms) — author to t_s; lead@165.274 s (step 14, -36 ms vs 1/16; sits on 1/32 +15 ms) — author to t_s


### groove2

```
bar    t0       lane   0123456789abcdef   LFO
```

```
100    165.517  kick   8.x..676.6.554.2  
                snare  5....5.....4....
                wub    ................
                vocal  ................
                lead   x..x..x..x..x.x.
```

> kick@165.558 s (step 0, +41 ms vs 1/16; sits on 1/32 -11 ms) — author to t_s; kick@166.005 s (step 5, -29 ms vs 1/16; sits on 1/24 +5 ms) — author to t_s; kick@166.284 s (step 7, +42 ms vs 1/16; sits on 1/24 +8 ms) — author to t_s; kick@166.606 s (step 11, -49 ms vs 1/16; sits on 1/32 +3 ms) — author to t_s; kick@166.899 s (step 13, +37 ms vs 1/16; sits on 1/12 +3 ms) — author to t_s

```
101    167.172  kick   4..2.21.1.....8.  
                snare  .....2........x.
                wub    ................
                vocal  ...8............
                lead   x..x..x..x.xx.x.
```

> kick@168.034 s (step 8, +34 ms vs 1/16; sits on 1/32 -18 ms) — author to t_s

```
102    168.828  kick   x.x5.67.66.32.1.  
                snare  6....1.....3....
                wub    ................
                vocal  ................
                lead   x..x.xx..x..x.x.
```

> kick@169.189 s (step 3, +51 ms vs 1/16; sits on 1/32 -0 ms) — author to t_s; kick@169.305 s (step 5, -39 ms vs 1/16; sits on 1/24 -5 ms) — author to t_s; kick@169.613 s (step 8, -42 ms vs 1/16; sits on 1/32 +10 ms) — author to t_s; kick@169.726 s (step 9, -32 ms vs 1/16; sits on 1/24 +2 ms) — author to t_s; kick@170.112 s (step 12, +43 ms vs 1/16; sits on 1/32 -8 ms) — author to t_s

```
103    170.483  kick   ................  
                snare  ................
                wub    ................
                vocal  ................
                lead   x..x.xx..x.xx.x.
```

```
104    172.138  kick   x...............  
                snare  2...............
                wub    ................
                vocal  .........x.x....
                lead   x..x.xx..x.xx.x.
```

```
105    173.793  kick   ..............5.  
                snare  ................
                wub    ................
                vocal  ...x............
                lead   x..x.xx..x.xx.x.
```

```
106    175.448  kick   7...............  
                snare  2...............
                wub    ................
                vocal  ................
                lead   x..x.xx..x.xx.x.
```


### kill_bar2

```
bar    t0       lane   0123456789abcdef   LFO
```

```
107    177.103  kick   x...............  
                snare  x..............1
                wub    ................
                vocal  .x...x.x...x...x
                lead   ...............5
```

> snare@178.704 s (step 15, +48 ms vs 1/16; sits on 1/32 -3 ms) — author to t_s; vocal@177.786 s (step 7, -41 ms vs 1/16; sits on 1/12 -7 ms) — author to t_s; vocal@178.268 s (step 11, +27 ms vs 1/16; sits on 1/24 -8 ms) — author to t_s


### groove2_b

```
bar    t0       lane   0123456789abcdef   LFO
```

```
108    178.759  kick   6...6...7...5...  
                snare  .....1..x..37...
                wub    .........2..1...
                vocal  ................
                lead   x..x.xx..x..xxx.
```

> wub@179.638 s (step 9, -51 ms vs 1/16; sits on 1/32 +0 ms) — author to t_s; wub@180.039 s (step 12, +39 ms vs 1/16; sits on 1/32 -13 ms) — author to t_s

```
109    180.414  kick   6...6...7...6...  
                snare  4.......x1..6...
                wub    ......2.........
                vocal  ................
                lead   x..x.xx..x.xx...
```

> wub@181.005 s (step 6, -29 ms vs 1/16; sits on 1/32 +23 ms) — author to t_s

```
110    182.069  kick   6...6...7...6...  
                snare  6...x32.x4.48.4.
                wub    .3..2....5..6..4
                vocal  ................
                lead   x..x..x.6x..x...
```

> wub@182.131 s (step 1, -41 ms vs 1/16; sits on 1/24 -6 ms) — author to t_s

```
111    183.724  kick   6...6...7...6...  1/4
                snare  7..1.33..1..7.3.
                wub    .7..2.6..5..5422
                vocal  ................
                lead   x..x.xx..x..x...
```

> wub@184.169 s (step 4, +31 ms vs 1/16; sits on 1/32 -21 ms) — author to t_s; wub@185.214 s (step 14, +42 ms vs 1/16; sits on 1/32 -10 ms) — author to t_s; wub@185.310 s (step 15, +34 ms vs 1/16; sits on 1/24 -0 ms) — author to t_s

```
112    185.379  kick   6.7.5.7.5.7.5.74  1/4
                snare  6.x.6.x7x.x.x.x7
                wub    .67..5..6.6...4.
                vocal  ................
                lead   x.x.x...x.x.x.xx
```

```
113    187.034  kick   5.7.5.7.6.7.5.7.  1/4
                snare  7.x.x.x7x..6x..6
                wub    ..3.75......4.66
                vocal  ................
                lead   x...x.7.x..7x..7
```

> wub@187.205 s (step 2, -36 ms vs 1/16; sits on 1/32 +15 ms) — author to t_s; wub@187.603 s (step 5, +51 ms vs 1/16; sits on 1/32 -1 ms) — author to t_s; wub@188.322 s (step 12, +47 ms vs 1/16; sits on 1/32 -5 ms) — author to t_s; wub@188.523 s (step 14, +40 ms vs 1/16; sits on 1/32 -12 ms) — author to t_s

```
114    188.690  kick   456545442534141.  
                snare  x.7.7...4.657.5.
                wub    ................
                vocal  ................
                lead   8.x.x.x...x.x.x.
```

> kick@189.443 s (step 7, +29 ms vs 1/16; sits on 1/24 -5 ms) — author to t_s; kick@189.544 s (step 8, +27 ms vs 1/16; sits on 1/32 -24 ms) — author to t_s; kick@189.649 s (step 9, +28 ms vs 1/16; sits on 1/12 -6 ms) — author to t_s; kick@189.759 s (step 10, +35 ms vs 1/16; sits on 1/32 -17 ms) — author to t_s; kick@189.861 s (step 11, +33 ms vs 1/16; sits on 1/24 -1 ms) — author to t_s; kick@189.974 s (step 12, +43 ms vs 1/16; sits on 1/32 -9 ms) — author to t_s; kick@190.078 s (step 13, +44 ms vs 1/16; sits on 1/32 -8 ms) — author to t_s; kick@190.180 s (step 14, +42 ms vs 1/16; sits on 1/32 -10 ms) — author to t_s


### void_bar2

```
bar    t0       lane   0123456789abcdef   LFO
```

```
115    190.345  kick   7...............  
                snare  x...............
                wub    ................
                vocal  x.......7x......
                lead   ................
```

> vocal@190.389 s (step 0, +44 ms vs 1/16; sits on 1/32 -8 ms) — author to t_s


### build2

```
bar    t0       lane   0123456789abcdef   LFO
```

```
116    192.000  kick   x.......3...3...  
                snare  x...7...x...x...
                wub    ........2...4...
                vocal  7.x.............
                lead   .5..67..x...x...
```

> kick@192.853 s (step 8, +26 ms vs 1/16; sits on off +26 ms) — author to t_s; wub@193.199 s (step 12, -43 ms vs 1/16; sits on 1/32 +9 ms) — author to t_s; lead@192.853 s (step 8, +26 ms vs 1/16; sits on off +26 ms) — author to t_s; lead@193.286 s (step 12, +44 ms vs 1/16; sits on 1/32 -7 ms) — author to t_s

```
117    193.655  kick   1...2...1...1...  
                snare  7...x...x...x...
                wub    3...6...7...4...
                vocal  ................
                lead   x...x...7...x...
```

> wub@193.611 s (step 0, -44 ms vs 1/16; sits on 1/32 +8 ms) — author to t_s; wub@194.026 s (step 4, -43 ms vs 1/16; sits on 1/32 +9 ms) — author to t_s; wub@194.441 s (step 8, -42 ms vs 1/16; sits on 1/32 +10 ms) — author to t_s; wub@194.859 s (step 12, -38 ms vs 1/16; sits on 1/32 +14 ms) — author to t_s; lead@193.698 s (step 0, +43 ms vs 1/16; sits on 1/32 -9 ms) — author to t_s; lead@194.531 s (step 8, +48 ms vs 1/16; sits on 1/32 -4 ms) — author to t_s; lead@194.934 s (step 12, +38 ms vs 1/16; sits on 1/32 -14 ms) — author to t_s

```
118    195.310  kick   1.....1.1...1...  
                snare  x...x.x.8...x...
                wub    6...........6...
                vocal  ................
                lead   7...8.x.x...8...
```

> wub@195.268 s (step 0, -42 ms vs 1/16; sits on 1/32 +10 ms) — author to t_s; wub@196.511 s (step 12, -41 ms vs 1/16; sits on 1/32 +10 ms) — author to t_s; lead@195.762 s (step 4, +38 ms vs 1/16; sits on 1/32 -14 ms) — author to t_s; lead@195.974 s (step 6, +42 ms vs 1/16; sits on 1/32 -9 ms) — author to t_s; lead@196.180 s (step 8, +42 ms vs 1/16; sits on 1/32 -10 ms) — author to t_s; lead@196.598 s (step 12, +46 ms vs 1/16; sits on 1/32 -6 ms) — author to t_s

```
119    196.966  kick   1...1...........  
                snare  8...x...........
                wub    6...4...........
                vocal  ........x...x..x
                lead   .7..8...........
```

> wub@196.937 s (step 0, -28 ms vs 1/16; sits on 1/32 +23 ms) — author to t_s; wub@197.344 s (step 4, -36 ms vs 1/16; sits on 1/32 +16 ms) — author to t_s; vocal@197.825 s (step 8, +32 ms vs 1/16; sits on 1/32 -20 ms) — author to t_s; vocal@198.238 s (step 12, +31 ms vs 1/16; sits on 1/32 -21 ms) — author to t_s; lead@197.021 s (step 1, -48 ms vs 1/16; sits on 1/32 +4 ms) — author to t_s; lead@197.410 s (step 4, +31 ms vs 1/16; sits on 1/32 -21 ms) — author to t_s


### starve2

```
bar    t0       lane   0123456789abcdef   LFO
```

```
120    198.621  kick   x...............  
                snare  x...............
                wub    ................
                vocal  ................
                lead   .3...x..7...6...
```

> lead@199.088 s (step 5, -50 ms vs 1/16; sits on 1/32 +2 ms) — author to t_s; lead@199.500 s (step 8, +52 ms vs 1/16; sits on 1/32 -0 ms) — author to t_s


### drop2

```
bar    t0       lane   0123456789abcdef   LFO
```

```
121    200.276  kick   x.......x......1  
                snare  x.......x.......
                wub    ................
                vocal  ................
                lead   .x..x.......x...
```

> kick@201.857 s (step 15, +29 ms vs 1/16; sits on 1/24 -5 ms) — author to t_s

```
122    201.931  kick   x.......x.......  
                snare  x...x.x.x.......
                wub    ................
                vocal  ................
                lead   .6..7.5.....x...
```

```
123    203.586  kick   x.......x.......  
                snare  x...8...x....47.
                wub    ................
                vocal  ................
                lead   .8..x.......xxx6
```

> snare@204.980 s (step 13, +49 ms vs 1/16; sits on 1/32 -3 ms) — author to t_s; snare@205.084 s (step 14, +50 ms vs 1/16; sits on 1/32 -2 ms) — author to t_s

```
124    205.241  kick   x...............  
                snare  x...5.x.........
                wub    ................
                vocal  ............x.x.
                lead   .7..7.5.7...x...
```

> snare@205.894 s (step 6, +32 ms vs 1/16; sits on 1/32 -20 ms) — author to t_s; vocal@206.730 s (step 14, +40 ms vs 1/16; sits on 1/32 -11 ms) — author to t_s; lead@205.894 s (step 6, +32 ms vs 1/16; sits on 1/32 -20 ms) — author to t_s; lead@206.121 s (step 8, +52 ms vs 1/16; sits on 1/32 -0 ms) — author to t_s

```
125    206.897  kick   x.......7.......  
                snare  x...1...x..17..7
                wub    ................
                vocal  ................
                lead   .x..x...6...x..6
```

> snare@207.345 s (step 4, +35 ms vs 1/16; sits on 1/32 -17 ms) — author to t_s

```
126    208.552  kick   x.......8.......  
                snare  x.2.....x.....5.
                wub    ................
                vocal  ................
                lead   ....x...3.......
```

> snare@208.794 s (step 2, +35 ms vs 1/16; sits on 1/32 -16 ms) — author to t_s; snare@210.036 s (step 14, +36 ms vs 1/16; sits on 1/32 -16 ms) — author to t_s; lead@209.000 s (step 4, +34 ms vs 1/16; sits on 1/32 -17 ms) — author to t_s

```
127    210.207  kick   x.......7.......  
                snare  x.......x..22.4.
                wub    ................
                vocal  ................
                lead   .x..x.......x...
```

> lead@210.649 s (step 4, +28 ms vs 1/16; sits on 1/32 -24 ms) — author to t_s

```
128    211.862  kick   x.......x1......  
                snare  x1..1.x.x......1
                wub    ................
                vocal  ................
                lead   .7..x.3.....x.x.
```

> kick@212.831 s (step 9, +38 ms vs 1/16; sits on 1/12 +4 ms) — author to t_s; snare@211.992 s (step 1, +27 ms vs 1/16; sits on 1/12 -8 ms) — author to t_s; snare@212.309 s (step 4, +33 ms vs 1/16; sits on 1/32 -19 ms) — author to t_s; snare@212.515 s (step 6, +32 ms vs 1/16; sits on 1/32 -20 ms) — author to t_s; snare@213.371 s (step 15, -43 ms vs 1/16; sits on 1/12 -8 ms) — author to t_s; lead@211.992 s (step 1, +27 ms vs 1/16; sits on 1/12 -8 ms) — author to t_s; lead@212.518 s (step 6, +35 ms vs 1/16; sits on 1/32 -17 ms) — author to t_s; lead@213.351 s (step 14, +40 ms vs 1/16; sits on 1/32 -11 ms) — author to t_s

```
129    213.517  kick   x.......x.......  
                snare  x2..3...x...3...
                wub    ................
                vocal  ................
                lead   .7..x.5.....x...
```

> lead@214.169 s (step 6, +31 ms vs 1/16; sits on 1/32 -20 ms) — author to t_s

```
130    215.172  kick   x.......x.......  
                snare  x...5..5x...3.6.
                wub    ................
                vocal  ................
                lead   ....x.......x.5.
```

> snare@215.638 s (step 4, +52 ms vs 1/16; sits on 1/32 -0 ms) — author to t_s

```
131    216.828  kick   x.......7.......  
                snare  x...3...x...1.x.
                wub    ................
                vocal  ................
                lead   .8..x...14..x.1.
```

> snare@217.278 s (step 4, +36 ms vs 1/16; sits on 1/32 -15 ms) — author to t_s

```
132    218.483  kick   x.......x.......  
                snare  x...3.x.x.....4.
                wub    ................
                vocal  ................
                lead   26..x.......x.x.
```

> snare@218.929 s (step 4, +33 ms vs 1/16; sits on 1/32 -19 ms) — author to t_s; snare@219.135 s (step 6, +32 ms vs 1/16; sits on 1/32 -20 ms) — author to t_s; snare@219.980 s (step 14, +49 ms vs 1/16; sits on 1/32 -3 ms) — author to t_s; lead@218.932 s (step 4, +36 ms vs 1/16; sits on 1/32 -16 ms) — author to t_s; lead@219.980 s (step 14, +49 ms vs 1/16; sits on 1/32 -3 ms) — author to t_s

```
133    220.138  kick   x.......7.......  
                snare  x.......x.......
                wub    ................
                vocal  ................
                lead   2x..x.5.1...x.7.
```

> lead@220.802 s (step 6, +43 ms vs 1/16; sits on 1/32 -9 ms) — author to t_s

```
134    221.793  kick   x.......7.......  
                snare  x...1...x.......
                wub    ................
                vocal  ................
                lead   ....x...4...x...
```

```
135    223.448  kick   x.......7.736.x.  
                snare  x....1..x....x6x
                wub    ................
                vocal  ................
                lead   6...x.6.7......4
```

> kick@224.662 s (step 12, -28 ms vs 1/16; sits on 1/32 +24 ms) — author to t_s; snare@224.014 s (step 5, +49 ms vs 1/16; sits on 1/32 -3 ms) — author to t_s


### drop2_ride

```
bar    t0       lane   0123456789abcdef   LFO
```

```
136    225.103  kick   x...6...7...6...  
                snare  x...........x...
                wub    ................
                vocal  ................
                lead   xx.x.xx..x.xx.x.
```

```
137    226.759  kick   6...6...7...6...  
                snare  ............x...
                wub    ................
                vocal  ................
                lead   ...x.xx..x..x.x.
```

```
138    228.414  kick   6...7...7...7...  1/4
                snare  6...........x...
                wub    ........46..5...
                vocal  ................
                lead   ...x.xx..x..x...
```

```
139    230.069  kick   6...6...7...7...  1/4
                snare  ............x...
                wub    .6.6..6..5..6..7
                vocal  ...x..x..x..x...
                lead   ...x.xx..x.xx.x.
```

> wub@230.420 s (step 3, +41 ms vs 1/16; sits on 1/24 +6 ms) — author to t_s; wub@230.972 s (step 9, -28 ms vs 1/16; sits on 1/24 +6 ms) — author to t_s

```
140    231.724  kick   6.8.6.7.5.7.5.7.  1/4
                snare  ....7..66...7.x.
                wub    ....7..77...3..1
                vocal  ............x...
                lead   ....x..3x...x.x.
```

> vocal@233.004 s (step 12, +38 ms vs 1/16; sits on 1/32 -14 ms) — author to t_s

```
141    233.379  kick   6.7.6.6.5.6.5.6.  1/4
                snare  7...7..5x.x.x.7.
                wub    ...5..4...5.1...
                vocal  x...x...x..x....
                lead   ....x...7.4.6...
```

> wub@233.654 s (step 3, -36 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; wub@233.961 s (step 6, -39 ms vs 1/16; sits on 1/32 +13 ms) — author to t_s; wub@234.452 s (step 10, +38 ms vs 1/16; sits on 1/32 -14 ms) — author to t_s; wub@234.664 s (step 12, +43 ms vs 1/16; sits on 1/32 -9 ms) — author to t_s; vocal@234.545 s (step 11, +28 ms vs 1/16; sits on 1/24 -7 ms) — author to t_s; lead@234.440 s (step 10, +26 ms vs 1/16; sits on off -25 ms) — author to t_s

```
142    235.034  kick   x676x.76x64.x.+.  
                snare  x.7.x...x.6.x.7.
                wub    ................
                vocal  x.....x..x..8.x.
                lead   4...1...1.5.....
```

> kick@235.166 s (step 1, +28 ms vs 1/16; sits on 1/12 -6 ms) — author to t_s; kick@235.270 s (step 2, +29 ms vs 1/16; sits on 1/32 -23 ms) — author to t_s; kick@235.793 s (step 7, +34 ms vs 1/16; sits on 1/24 -0 ms) — author to t_s; kick@236.011 s (step 9, +45 ms vs 1/16; sits on 1/32 -7 ms) — author to t_s; kick@236.112 s (step 10, +43 ms vs 1/16; sits on 1/32 -9 ms) — author to t_s; kick@236.431 s (step 14, -51 ms vs 1/16; sits on 1/32 +0 ms) — author to t_s; kick@236.530 s (step 14, +47 ms vs 1/16; sits on 1/32 -4 ms) — author to t_s; kick 2nd onset in slot 14 @236.530 s


### kill_2b

```
bar    t0       lane   0123456789abcdef   LFO
```

```
143    236.690  kick   x...............  
                snare  x...............
                wub    ................
                vocal  7.....x.7.......
                lead   1...............
```

> vocal@237.273 s (step 6, -37 ms vs 1/16; sits on 1/32 +14 ms) — author to t_s

```
144    238.345  kick   x...............  
                snare  x6...3..xxxxx.x.
                wub    ................
                vocal  7..........x....
                lead   ................
```

> snare@238.811 s (step 5, -51 ms vs 1/16; sits on 1/32 +1 ms) — author to t_s


### drop2b

```
bar    t0       lane   0123456789abcdef   LFO
```

```
145    240.000  kick   x..5..5.x....1.7  
                snare  x...x.x.x...x...
                wub    ................
                vocal  ................
                lead   ............2...
```

> kick@240.588 s (step 6, -33 ms vs 1/16; sits on 1/32 +19 ms) — author to t_s

```
146    241.655  kick   x.1.....x....2.6  
                snare  x...x.x.x...x...
                wub    ................
                vocal  ......x.........
                lead   .2........6.....
```

> snare@242.309 s (step 6, +33 ms vs 1/16; sits on 1/32 -19 ms) — author to t_s; vocal@242.315 s (step 6, +39 ms vs 1/16; sits on 1/32 -13 ms) — author to t_s

```
147    243.310  kick   x..3..4.x..2x...  
                snare  x...x...x...x...
                wub    ................
                vocal  ............x...
                lead   ..........7.....
```

> kick@243.586 s (step 3, -35 ms vs 1/16; sits on 1/12 -0 ms) — author to t_s; kick@243.905 s (step 6, -26 ms vs 1/16; sits on off -26 ms) — author to t_s; kick@244.413 s (step 11, -35 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s; vocal@244.602 s (step 12, +50 ms vs 1/16; sits on 1/32 -2 ms) — author to t_s

```
148    244.966  kick   x.....1.........  
                snare  x...x.x.x..x.x..
                wub    ................
                vocal  ........x..x.x..
                lead   .5....1.........
```

> snare@245.618 s (step 6, +32 ms vs 1/16; sits on 1/32 -20 ms) — author to t_s; snare@246.068 s (step 11, -36 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s; snare@246.340 s (step 13, +30 ms vs 1/16; sits on 1/12 -4 ms) — author to t_s; vocal@246.355 s (step 13, +45 ms vs 1/16; sits on 1/32 -7 ms) — author to t_s; lead@245.618 s (step 6, +32 ms vs 1/16; sits on 1/32 -20 ms) — author to t_s

```
149    246.621  kick   x.1.....x.......  
                snare  x.x.x...x.x.x...
                wub    ................
                vocal  ................
                lead   .37.......x.5...
```

> kick@246.872 s (step 2, +44 ms vs 1/16; sits on 1/32 -8 ms) — author to t_s

```
150    248.276  kick   5.......x.......  
                snare  x...x.xx....x...
                wub    ................
                vocal  ................
                lead   36..1.1.........
```

> kick@248.236 s (step 0, -40 ms vs 1/16; sits on 1/32 +12 ms) — author to t_s; snare@248.718 s (step 4, +28 ms vs 1/16; sits on 1/32 -24 ms) — author to t_s; snare@248.924 s (step 6, +27 ms vs 1/16; sits on 1/32 -25 ms) — author to t_s; snare@249.025 s (step 7, +25 ms vs 1/16; sits on 1/24 -9 ms) — author to t_s; lead@248.723 s (step 4, +34 ms vs 1/16; sits on 1/32 -18 ms) — author to t_s; lead@248.924 s (step 6, +27 ms vs 1/16; sits on 1/32 -25 ms) — author to t_s

```
151    249.931  kick   x.......x.......  
                snare  x...x.xxx...x...
                wub    ................
                vocal  ................
                lead   ....5..5....5...
```

```
152    251.586  kick   x.......x.......  
                snare  x...4...x...5...
                wub    ................
                vocal  ................
                lead   .5..x.x..4..x...
```

> snare@252.038 s (step 4, +38 ms vs 1/16; sits on 1/32 -14 ms) — author to t_s

```
153    253.241  kick   x.......x.......  
                snare  x3..x.x.x...x.x.
                wub    ................
                vocal  ................
                lead   .5..7.......7.5.
```

```
154    254.897  kick   x.......x.......  
                snare  x...1.1.x...x.x.
                wub    ................
                vocal  ................
                lead   .7..x.xx12..7.1.
```

> snare@256.372 s (step 14, +27 ms vs 1/16; sits on off -25 ms) — author to t_s; lead@256.372 s (step 14, +27 ms vs 1/16; sits on off -25 ms) — author to t_s

```
155    256.552  kick   x.......7.......  
                snare  x...x.x.x...x.x.
                wub    ................
                vocal  ................
                lead   .6..5....4..7.1.
```

> snare@258.032 s (step 14, +32 ms vs 1/16; sits on 1/32 -20 ms) — author to t_s; lead@258.032 s (step 14, +32 ms vs 1/16; sits on 1/32 -20 ms) — author to t_s

```
156    258.207  kick   x.......x.......  
                snare  x....2..x.......
                wub    ................
                vocal  ....x......x.x..
                lead   .2..x.....6.x..x
```

> snare@258.673 s (step 5, -51 ms vs 1/16; sits on 1/32 +1 ms) — author to t_s; lead@259.291 s (step 10, +50 ms vs 1/16; sits on 1/32 -2 ms) — author to t_s; lead@259.712 s (step 15, -46 ms vs 1/16; sits on 1/32 +5 ms) — author to t_s

```
157    259.862  kick   x.....1.x..1..1.  
                snare  x...6...x...7...
                wub    ................
                vocal  ................
                lead   .5..x.......x...
```

> kick@261.039 s (step 11, +39 ms vs 1/16; sits on 1/24 +4 ms) — author to t_s; kick@261.274 s (step 14, -36 ms vs 1/16; sits on 1/32 +15 ms) — author to t_s

```
158    261.517  kick   x.......x.......  
                snare  x...3.57x...5...
                wub    ................
                vocal  ................
                lead   ....x..5.4..x...
```

> snare@261.967 s (step 4, +36 ms vs 1/16; sits on 1/32 -15 ms) — author to t_s

```
159    263.172  kick   x..1....x.x4..x.  
                snare  x...8.7xx...xx7x
                wub    ................
                vocal  ..........x.x..x
                lead   .6..7...........
```

> kick@263.448 s (step 3, -35 ms vs 1/16; sits on 1/12 -0 ms) — author to t_s; snare@264.362 s (step 12, -52 ms vs 1/16; sits on 1/32 +0 ms) — author to t_s; vocal@264.243 s (step 10, +36 ms vs 1/16; sits on 1/32 -16 ms) — author to t_s


### outro

```
bar    t0       lane   0123456789abcdef   LFO
```

```
160    264.828  kick   x.7.6...........  
                snare  7...........4...
                wub    ................
                vocal  ....x...........
                lead   ................
```

> kick@264.861 s (step 0, +34 ms vs 1/16; sits on 1/32 -18 ms) — author to t_s; kick@265.198 s (step 4, -43 ms vs 1/16; sits on 1/32 +8 ms) — author to t_s

```
161    266.483  kick   ................  
                snare  .......2........
                wub    ................
                vocal  ................
                lead   ................
```


### tail

```
bar    t0       lane   0123456789abcdef   LFO
```


### -

```
bar    t0       lane   0123456789abcdef   LFO
```

