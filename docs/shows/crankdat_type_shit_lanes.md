# Crankdat & NGHTMRE - TYPE SH*T (feat. Duke Deuce) · LANE SHEET

**Generated** 2026-08-22T04:12:12 by `tools/transcribe_lanes.py` · **grid** 87.5000 BPM, bar 2.7429 s, 1/16 0.1714 s, downbeat0 0.3780 s (verbatim from the annex, never re-estimated).

This is the note-resolution transcription the choreography is authored against (RL-BRIEF §4.7, L5). Every step string below is directly copy-pasteable into a `lasers.pattern` cue's `steps` field.

## How to read it

| symbol | meaning |
|---|---|
| `.` | rest |
| `x` | full hit at the lane's `hit` value (`lvl` >= 0.85) |
| `1`–`9` | scaled hit — `base + (hit − base)·n/9`, n = the onset's measured LOUDNESS `lvl` (its band level between the lane's gate and its p98), not the detector's excitement |
| `+` | **two onsets in one 16th slot** — 32nd activity; the exact times are in §4 |

A bar row is 16 characters = one bar of 4/4 at 87.500 BPM (4 beats, 16 sixteenths, one step = 171.4 ms). The BEAT columns are 0/4/8/12; every other column is an off-beat sixteenth.

**Off-grid law (RL-BRIEF L11).** Any onset whose residual exceeds 25 ms is authored to `at.t_s`, not to the step. Those are listed per bar in §4 and flagged `offgrid` in the annex.

## 1. Method agreement — what you are trusting

* **M1** — band superflux on the raw mix (this file, 344.531 fps, per-lane 1024/2048 window)
* **M2** — band superflux on the htdemucs stem (this file, 344.531 fps)
* **M3** — madmom CNNOnsetProcessor on the htdemucs stem (.venv-mm, 100 fps)
* **M4** — madmom CNNOnsetProcessor on the raw mix — referee only

An onset is published only when ≥ 2 of M1/M2/M3 fire within 40 ms. M1 and M3 share no code and no pre-processing.

| lane | published | 3/3 high | 2/3 med | 1 strong (low) | mean agree | 3/3 % | median inter-method spread | median &#124;res&#124; vs 1/16 | off the 1/16 step | truly off-grid | rejected |
|---|---|---|---|---|---|---|---|---|---|---|---|
| **kick** | 399 | 279 | 120 | 0 | 2.70 | 69.9 | 11.6 ms | 12.6 ms | 84 (21.1 %) | 24 (6.0 %) | 382 |
| **snare** | 646 | 267 | 379 | 0 | 2.41 | 41.3 | 2.9 ms | 3.2 ms | 29 (4.5 %) | 9 (1.4 %) | 102 |
| **wub** | 207 | 87 | 120 | 0 | 2.42 | 42.0 | 9.7 ms | 32.6 ms | 126 (60.9 %) | 62 (30.0 %) | 645 |
| **vocal** | 278 | 157 | 121 | 0 | 2.56 | 56.5 | 8.8 ms | 12.2 ms | 86 (30.9 %) | 69 (24.8 %) | 141 |
| **lead** | 402 | 135 | 267 | 0 | 2.34 | 33.6 | 0.0 ms | 2.5 ms | 71 (17.7 %) | 25 (6.2 %) | 396 |

**Where the notes actually sit.** A hit on a 32nd is 42 ms off the 1/16 grid by construction — that is a subdivision, not sloppiness. The `sub` column below is the finest authorable position each onset matches (1/64 is never a candidate: RL-fixture-envelope §3.6). "Truly off-grid" above means off EVERY one of them — those are the hits RL-BRIEF L11 wants authored to `at.t_s`.

| lane | on 1/16 | on 1/12 (8th T) | on 1/24 (16th T) | on 1/32 | off everything | median &#124;res&#124; vs its own subdivision |
|---|---|---|---|---|---|---|
| kick | 315 | 17 | 19 | 24 | 24 | 11.2 ms |
| snare | 617 | 2 | 3 | 15 | 9 | 3.2 ms |
| wub | 81 | 14 | 17 | 33 | 62 | 12.7 ms |
| vocal | 192 | 7 | 5 | 5 | 69 | 10.6 ms |
| lead | 331 | 8 | 19 | 19 | 25 | 2.2 ms |

| lane | role in the lane map (RL-BRIEF L5) | raw detections M1 / M2 / M3 |
|---|---|---|
| kick | T1 aperture stab (RL-BRIEF L5) | 759 / 422 / 302 |
| snare | T3 gate chop | 663 / 661 / 344 |
| wub | T2 size_follow / T1 stab | 704 / 271 / 197 |
| vocal | T6 yflip cut / freeze boundary | 280 / 198 / 496 |
| lead | T4 colour stab / T5 x-step | 634 / 180 / 594 |

## 1.1 What the transcription found that the landmark table does not say

* THE TRACK IS 87.500 BPM, NOT 172-175. madmom's DBN flips octave INSIDE the file - 0.34 s beats over 0-70 s and 120-160 s, 0.69 s beats over 70-120 s and 160-195 s - and the batch songbrain artifact publishes 172.27 BPM with octave_ratio 1.9239 and grid.disputed true. The envelope comb, a 1/16-lattice resultant on three independent onset sets, a 16-impact structural regression and a 1464-attack drums-stem regression all return 87.500 +- 0.005. At 87.500 a sixteenth is 171.429 ms, so a 1/16 chop clears the engine's 150 ms floor with 21 ms to spare - the only song in this repo with that much room.
* THE MASTER IS NOT TRIMMED TO ITS DOWNBEAT. 33.6 ms of digital silence, first audible sample 0.0341 s, BAR 1 at 0.3780 s: a 343 ms (2/16) pickup. Anything that assumes downbeat0 ~ 0 (as the Pop Off and Angst masters allow) is two sixteenths out for the entire song. The downbeat was decided by four independent methods - madmom's own downbeat phase (0.3831, resultant 0.938), a 45-event crash fold, the mel novelty peaks and the drums-stem kick pattern - and the annex publishes the rejected alternative and why.
* DROP 1 PUSHES 13 ms AND DROP 3 DRAGS 39 ms, AND THEIR INSIDES ARE A SIXTEENTH APART. Measured on the 2 ms broadband RMS 50 % crossing: DROP 1's slam is at 68.9360 (bar 26 - 13.4 ms), DROP 3's at 167.7310 (bar 62 + 38.7 ms) - 52 ms of difference between two entries that are otherwise the same music. Inside the drops the five sub void -> re-entry pairs sit at bar 26.01 / 28.08 / 30.01 / 30.09 / 32.06 in DROP 1, all within 10 ms of their sixteenths, and at bar 62.01 / 64.09 / 66.02 / 66.10 / 68.09 in DROP 3, dragging +31 to +68 ms. DROP 3 is a sixteenth LATER in the bar AND behind the grid. Author every one of them to at.t_s (L11).
* DROP 1 HAS A PICKUP AND DROP 3 DOES NOT. A hit at 68.7640 s (bar 25 step 15, -14.0 ms) puts 2 ms broadband RMS -7.2 -> -0.8 dBFS and <150 Hz -9.9 -> -4.4 one sixteenth before the slam. At the mirror instant in DROP 3 (167.5208) there is nothing: the riser runs continuously at -4.5 to -7.8 dBFS with <150 Hz decaying from -9.7 to -27. The vocal lane DOES publish an onset at 167.520 - that is a rap syllable inside the 162.229-167.663 phrase, not a pickup.
* DROP 3 IS DROP 1 RE-CUT AND KILL B IS KILL A RE-CUT. mel-band correlation 0.908 between the two 8-bar drop bodies and 0.985 between the two 4-bar kill+riser blocks, against raw-sample correlations of 0.522 and 0.722 - a re-performance, not a paste. The MUSIC repeats; under L7c the LASERS may not. Every difference the transcription can offer is in the annex: DROP 3 adds a second re-entry at bar 67 (+15.0 dB of 20-120 Hz) and an odd-sixteenth syncopation at bar 68 step 7 that DROP 1 does not have.
* THE KICK LEAVES THE '&' OF 2 AND OF 4 OPEN. Folding the drums-stem 30-110 Hz attacks onto the 16-step bar over the three drops gives 13/0/6/0/8/0/1/12/9/0/12/0/7/0 style histograms with steps 0, 2, 4, 7, 8, 10, 12 loaded and steps 6 and 14 empty. The crack lane (2-8 kHz) plays every even step plus step 7. That step-7 sixteenth is the track's signature and the one place a per-note chop can syncopate without inventing anything.
* USE `off16`, NOT `offgrid`. At 87.500 BPM in 4/4 the 1/32 lattice is 85.7 ms, so an onset can be up to 42.9 ms from an authorable subdivision and OFFGRID_MS is 25.0 - here the offgrid column IS informative, unlike Pop Off's. But the column that prices L11 is still `off16` (more than 25 ms off the 171.4 ms step).
* TWO SECTION BOUNDARIES HAVE NO TRANSIENT TO HIT. Annex bar 45 (123.8066, DROP 2 -> verse B) is a FILTER close: 2 s 8-16 kHz -11.2 dB with 20-120 Hz only -3.8, the nearest broadband transient +95.9 ms late and the mel novelty peak +0.40 s late. Annex bar 49 (134.7780) lands on the AIR band (+0.7 ms) with a broadband pickup 94 ms EARLY. Author both to the bar line and let the look cross-fade; do not chase the late transient.
* THE RIDDIM SUB IS NOT IN ANY LANE, AND IT IS A BAND EDGE, NOT A BUG. FFT inside all three drops puts the sub fundamental at 37.7-40.4 Hz (Eb1 = 38.89; the intro drone is 39.0 Hz). The wub lane looks at 90-300 Hz on the mix and 45-300 Hz on the bass stem - both ABOVE the fundamental - so it transcribes the growl's harmonics, not the note (207 published, 645 rejected, 60.9 % of survivors off16). The kick lane's M1 (mix 30-110 Hz) does reach it, but M2 and M3 read the DRUMS stem where a bass note is not, so a sub-only event gets one vote of three and is rejected. NOT ONE of the ten sub void -> re-entry pairs inside DROP 1 and DROP 3 appears in any lane here. The annex's `sub_events` block is the missing lane: 82 measured events with bar, step, residual, preceding void length and floor/peak levels. Author the drops' aperture pumps, re-hits and voids against THAT, and use these lanes for the kit and the top.
* THE BUILD AND BREAK SUB PULSE IS NOT TEMPO-SYNCED. The measured sub events fit a uniform pulse of 0.34358 s in build A (n=12), 0.34366 s in build B (n=14) and 0.34366 s in the break (n=15), each with a residual RMS of 1.8-2.0 ms - a very tight fit to a rate that is NOT the grid's eighth (0.342857 s). That is 87.30 BPM against the drums' 87.500: 0.7 ms of slip per pulse, ~28 ms across a 4-bar build, reset at each section line. The drums do not do it (the crack lane's phase in the same windows is stable at 39.5-40.7 ms). A size_follow in build A, build B or the break must be authored to the measured pulse, not to the 1/8 grid, or it is a whole DMX frame out by the last bar.
* THE `wub` LANE IS ALSO STEM-BLIND IN DROP 2 AND DROP 3, AND THE MUSIC IS NOT. htdemucs routes this track's riddim bass to the `bass` stem in DROP 1 (median 150 ms level -9.9 dBFS) and to the `other` stem in DROP 2 bars 38-43 and the whole of DROP 3 (bass -50.1 and -58.2 dBFS; other -11.3 and -7.1). The wub lane's M2 and M3 both read the bass stem, so its level gate rejects everything there and the lane publishes 68 / 31 / 0 onsets in the three drops. THE MUSIC IS EQUALLY DENSE IN ALL THREE: the same superflux run on the RAW MIX at 90-300 Hz - no separation in the path at all - finds 107 / 80 / 97 raw peaks (13.4 / 10.0 / 12.1 per bar), and the `other` stem at 45-300 Hz finds 34 / 50 / 75. DO NOT read drop 3's 18.25 onsets per bar as a sparser drop: it is the same music as drop 1 (mel correlation 0.908) with one lane missing. Price L4/L5 in DROP 2 and DROP 3 against kick + snare + lead, and treat the `lead` lane's 69 and 48 onsets there as carrying the bass growl. Owner: the lane tool - the fix is a `bass_carrier` splice exactly analogous to the existing a cappella splice, and it is NOT made here.
* TWO MORE PUBLISHED LOW-BAND ONSETS ARE ARTEFACTS OF THE SAME KIND, and they are the two the max_pair ranking puts first: kick+wub at 81.2785 s and 81.6268 s. On the raw waveform the 30-110 Hz zero-phase 10 ms RMS reads -55 dBFS at 81.281 and the <150 Hz reads -50.7; the actual sub re-entry is at 81.480 (-78.1 -> -4.0 dBFS), one sixteenth later, and no lane contains it. Both artefacts sit inside a 1.24 s engineered sub void, which is exactly where a hard gate's step discontinuity lives. Trust `sub_events`, not the lane, for anything below 90 Hz.
* ONE PUBLISHED KICK IS WRONG, AND IT IS THE ONE THE ANNEX CATCHES. kick 100.4756 s (agree 3/3, z 84.2) sits inside the verified pre-DROP-2 starve, where the 30-110 Hz zero-phase Butterworth 10 ms RMS reads -74 dBFS against -8.4 dBFS inside DROP 1 - 66 dB down. It is the stutter edit's own hard-gate discontinuity: a step in the waveform puts energy in every bin of a 2048-point STFT frame, including the kick band, and all three methods share that artefact. THE ANNEX WINS: do not author a low-end hit at 100.4756. The quiet_window check is left FAILING on purpose so the disagreement stays visible.
* THE DRUMS STOP DEAD AT ANNEX BAR 70 (189.6351). The drums stem falls 42.5 dB across the line and the kick, snare and crack lanes carry ZERO attacks from there to the end of the file - 23.2 s of vocal over a decaying sub, then nothing under 150 Hz from 195.566 s. An onset-driven look has nothing to answer in the outro by construction, which is what makes it the right place for the calm, sustained laser statement the dynamic-range direction asks for.

## 2. Landmark cross-checks (the annex wins, always)

| check | result | detail |
|---|---|---|
| impact 25.064 s answered (+-25 ms) | PASS | snare at 25.060 s (-4 ms) |
| impact 68.936 s answered (+-25 ms) | PASS | kick at 68.937 s (+1 ms) |
| impact 75.797 s answered (+-25 ms) | PASS | snare at 75.796 s (-1 ms) |
| impact 101.864 s answered (+-30 ms) | PASS | snare at 101.860 s (-4 ms) |
| impact 112.835 s answered (+-25 ms) | PASS | snare at 112.826 s (-9 ms) |
| impact 115.578 s answered (+-25 ms) | PASS | snare at 115.574 s (-4 ms) |
| impact 167.692 s answered (+-25 ms) | PASS | lead at 167.689 s (-4 ms) |
| impact 188.949 s answered (+-25 ms) | PASS | snare at 188.950 s (+0 ms) |
| pickup 68.764 s present | PASS | kick at 68.772 s (+8 ms) |
| <150 Hz 20 ms RMS median -44.0 dBFS before the first stab -- kick/wub empty over 0.000-2.235 s | PASS | clear |
| kill_void_a - annex bar 22, <150 Hz under -30 dBFS for 3.97 s -- kick/wub empty over 58.257-60.521 s | PASS | clear |
| kill_void_b - annex bar 58, the twin of bar 22 (mel corr 0.985) -- kick/wub empty over 157.224-159.264 s | PASS | clear |
| pre-DROP-2 starve, <150 Hz median -62.8 dBFS -- kick/wub empty over 99.541-100.512 s | **FAIL** | 1 onset(s): [('kick', 100.476, 'high', 46.1)] |
| 0.64 s hole after DROP 3's last hit, into the outro -- kick/wub empty over 189.700-189.920 s | PASS | clear |
| outro_tail - <150 Hz under -30 dBFS continuously for 11.4 s -- kick/wub empty over 195.566-206.781 s | PASS | clear |
| vocal lane carries verse A, phrase 1 (10.4 s) (24.874-35.251 s) | PASS | 36 onset(s), first 25.063 s (med), last 35.007 s |
| vocal lane carries the riser vocal that runs into DROP 1 (63.483-68.920 s) | PASS | 19 onset(s), first 63.501 s (med), last 68.778 s |
| vocal lane carries the break vocal (11.5 s) (90.308-101.828 s) | PASS | 38 onset(s), first 90.549 s (high), last 101.178 s |
| vocal lane carries verse B - the longest continuous vocal in the track (23.4 s) (123.371-146.759 s) | PASS | 72 onset(s), first 123.420 s (high), last 145.403 s |
| vocal lane carries the riser vocal that runs into DROP 3 (162.229-167.663 s) | PASS | 19 onset(s), first 162.238 s (med), last 167.520 s |
| vocal lane carries outro vocal over the decay (17.3 s) (189.205-206.539 s) | PASS | 17 onset(s), first 189.243 s (high), last 203.851 s |
| verse A - the first full-kit bar -- any of kick/wub fires in 25.019-25.364 s | PASS | kick at 25.051 s |
| DROP 1 (bar 26, pushes 13 ms) -- any of kick/wub fires in 68.891-69.236 s | PASS | kick at 68.937 s |
| DROP 1's re-entry region, bar 30 steps 8-10 -- any of kick/wub fires in 81.220-81.761 s | PASS | kick at 81.278 s |
| DROP 2 -- any of kick/wub fires in 101.819-102.164 s | PASS | kick at 101.880 s |
| DROP 3 (bar 62, drags 39 ms) -- any of kick/wub fires in 167.647-168.031 s | PASS | kick at 167.677 s |
| DROP 3's re-entry region, bar 66 steps 8-10 -- any of kick/wub fires in 179.990-180.530 s | PASS | kick at 180.021 s |
| the last kit hit of the track, annex bar 69 step 12 -- any of kick/wub/snare fires in 188.904-189.220 s | PASS | snare at 188.950 s |
| every verified speech landmark is covered by a measured vocal-dominant phrase | PASS | all 36 covered by 18 phrases (106.4 s of vocal-dominant audio) |
| measured phrase edges land on the annex's speech_start / speech_end landmarks | PASS | worst edge error 0.000 s; [('speech_start', 0.0, 0.0), ('speech_end', 2.276, 0.0), ('speech_start', 12.37, 0.0), ('speech_end', 13.055, 0.0), ('speech_start', 13.839, 0.0), ('speech_end', 14.425, 0.0), ('speech_start', 15.084, 0.0), ('speech_end', 23.995, 0.0), ('speech_start', 24.874, 0.0), ('speech_end', 35.251, 0.0), ('speech_start', 36.026, 0.0), ('speech_end', 40.638, 0.0), ('speech_start', 41.607, 0.0), ('speech_end', 44.722, 0.0), ('speech_start', 45.439, 0.0), ('speech_end', 51.447, 0.0), ('speech_start', 63.483, 0.0), ('speech_end', 68.92, 0.0), ('speech_start', 79.505, 0.0), ('speech_end', 81.308, 0.0), ('speech_start', 85.821, 0.0), ('speech_end', 86.718, 0.0), ('speech_start', 90.308, 0.0), ('speech_end', 101.828, 0.0), ('speech_start', 109.717, 0.0), ('speech_end', 111.404, 0.0), ('speech_start', 123.371, 0.0), ('speech_end', 146.759, 0.0), ('speech_start', 162.229, 0.0), ('speech_end', 167.663, 0.0), ('speech_start', 178.248, 0.0), ('speech_end', 180.042, 0.0), ('speech_start', 184.967, 0.0), ('speech_end', 185.484, 0.0), ('speech_start', 189.205, 0.0), ('speech_end', 206.539, 0.0)] |
| kick lane's busiest drop slots are the beats | PASS | modal slot 0; top 4 slots [0, 8, 10, 7]; on-beat share 47 % |
| snare lane's busiest drop slots are the beats | PASS | modal slot 4; top 4 slots [4, 8, 12, 0]; on-beat share 48 % |

## 3. Coverage and density per section (what L4 is priced against)

| section | t0 | bars | onsets | onsets/bar | beats touched | kick/bar | snare/bar | wub/bar | vocal/bar | lead/bar | mean agree |
|---|---|---|---|---|---|---|---|---|---|---|---|
| intro_hit | 0.000 | 1.1 | 19 | 16.70 | 100.0 % | 2.64 | 6.15 | 0.88 | 7.03 | 0.00 | 2.76 |
| intro_drone | 3.121 | 7.0 | 47 | 6.71 | 58.6 % | 4.14 | 0.43 | 0.71 | 0.86 | 0.57 | 2.29 |
| intro_fill | 22.321 | 1.0 | 15 | 15.00 | 60.0 % | 4.00 | 4.00 | 0.00 | 2.00 | 5.00 | 2.44 |
| verse_a | 25.064 | 8.0 | 319 | 39.88 | 97.0 % | 6.62 | 15.38 | 5.12 | 8.75 | 4.00 | 2.34 |
| build_a | 47.007 | 4.0 | 147 | 36.75 | 94.1 % | 11.00 | 16.00 | 0.00 | 2.00 | 7.75 | 2.32 |
| kill_void_a | 57.978 | 1.0 | 4 | 4.00 | 60.0 % | 1.00 | 0.00 | 0.00 | 0.00 | 3.00 | 2.83 |
| riser_a | 60.721 | 3.0 | 99 | 33.00 | 92.3 % | 8.00 | 9.33 | 1.33 | 6.33 | 8.00 | 2.42 |
| drop1 | 68.949 | 8.0 | 206 | 25.75 | 97.0 % | 3.88 | 7.12 | 8.50 | 1.25 | 5.00 | 2.61 |
| break_mid | 90.892 | 4.0 | 140 | 35.00 | 94.1 % | 8.00 | 12.50 | 0.25 | 9.00 | 5.25 | 2.60 |
| drop2 | 101.864 | 8.0 | 220 | 27.50 | 97.0 % | 4.88 | 9.25 | 3.88 | 0.88 | 8.62 | 2.56 |
| verse_b | 123.807 | 8.0 | 291 | 36.38 | 97.0 % | 5.00 | 10.25 | 6.25 | 8.75 | 6.13 | 2.42 |
| build_b | 145.749 | 4.0 | 146 | 36.50 | 94.1 % | 11.00 | 16.00 | 0.00 | 0.00 | 9.50 | 2.50 |
| kill_void_b | 156.721 | 1.0 | 7 | 7.00 | 80.0 % | 1.00 | 0.00 | 0.00 | 0.00 | 6.00 | 2.67 |
| riser_b | 159.464 | 3.0 | 98 | 32.67 | 92.3 % | 8.00 | 9.00 | 2.00 | 6.33 | 7.33 | 2.53 |
| drop3 | 167.692 | 8.0 | 146 | 18.25 | 97.0 % | 3.75 | 7.62 | 0.00 | 0.87 | 6.00 | 2.65 |
| outro | 189.635 | 2.0 | 7 | 3.50 | 55.6 % | 0.00 | 0.00 | 0.00 | 2.00 | 1.50 | 2.33 |
| outro_tail | 195.121 | 4.0 | 19 | 4.75 | 58.8 % | 0.00 | 0.00 | 0.00 | 3.00 | 1.75 | 2.38 |
| tail | 206.092 | 2.5 | 2 | 0.81 | 9.1 % | 0.00 | 0.81 | 0.00 | 0.00 | 0.00 | 2.00 |

### 3.1 wub LFO rate segments (RL-BRIEF L7e — the size lane must follow these)

| bars | t0 | t1 | rate | onsets | confidence |
|---|---|---|---|---|---|
| 2–3 | 5.864 | 11.349 | **1/4** | 0 | low |
| 12–12 | 33.292 | 36.035 | **1/8** | 5 | low |
| 13–13 | 36.035 | 38.778 | **1/16** | 4 | low |
| 14–14 | 38.778 | 41.521 | **1/4** | 6 | med |
| 25–25 | 68.949 | 71.692 | **1/8** | 8 | high |
| 31–31 | 85.407 | 88.149 | **1/8** | 10 | high |
| 45–45 | 123.807 | 126.549 | **1/4T** | 5 | med |
| 47–47 | 129.292 | 132.035 | **1/4T** | 1 | low |
| 48–48 | 132.035 | 134.778 | **1/4** | 5 | high |
| 49–49 | 134.778 | 137.521 | **1/16** | 7 | low |
| 50–50 | 137.521 | 140.264 | **1/4** | 10 | low |
| 51–51 | 140.264 | 143.007 | **1/16** | 6 | low |

## 4. The groove map — where the notes actually sit

Median residual (raw − 1/16 step) per 16th slot, drops only. Slot 0/4/8/12 are the beats. A large residual on an off-slot is the track's own feel, not detector noise: this drop leans on 8th triplets (the 1/12 column in §1) and the odd slots pull tens of milliseconds. **Author a tick on one of those slots to `t_s`, not to the step.**

| lane | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 | 14 | 15 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| kick | -12<br>n=24 | -12<br>n=2 | -13<br>n=8 | -1<br>n=1 | -19<br>n=1 | -10<br>n=1 | -12<br>n=2 | -14<br>n=17 | -14<br>n=22 | -11<br>n=2 | -14<br>n=19 | -72<br>n=1 | · | · | · | · |
| snare | -4<br>n=22 | +17<br>n=2 | -4<br>n=18 | +25<br>n=2 | -1<br>n=24 | +16<br>n=3 | -2<br>n=13 | -2<br>n=17 | -5<br>n=23 | +15<br>n=3 | -5<br>n=22 | +0<br>n=2 | -3<br>n=23 | +28<br>n=2 | +0<br>n=15 | +46<br>n=1 |
| wub | -6<br>n=13 | +25<br>n=1 | -4<br>n=6 | +45<br>n=1 | -4<br>n=8 | +54<br>n=4 | -10<br>n=9 | +55<br>n=8 | +68<br>n=11 | +62<br>n=3 | -5<br>n=10 | · | +17<br>n=12 | +9<br>n=3 | -3<br>n=8 | -32<br>n=2 |
| vocal | -1<br>n=4 | · | · | · | · | · | -2<br>n=5 | +21<br>n=5 | · | · | · | · | · | · | -25<br>n=8 | -2<br>n=2 |
| lead | -4<br>n=22 | -56<br>n=3 | -2<br>n=8 | +29<br>n=4 | -1<br>n=16 | +22<br>n=5 | +0<br>n=8 | +1<br>n=15 | -2<br>n=22 | -46<br>n=5 | -2<br>n=17 | +0<br>n=3 | +0<br>n=16 | +23<br>n=3 | +1<br>n=6 | +52<br>n=4 |

## 5. The bars

Bars are numbered from the annex's downbeat0. `LFO` is the wub rate in force for that bar.


### intro_hit

```
bar    t0       lane   0123456789abcdef   LFO
```

```
0      0.378    kick   ..............x+  
                snare  ........3..4+x78
                wub    ................
                vocal  x..x+.....75....
                lead   ................
```

> kick@2.714 s (step 14, -64 ms vs 1/16; sits on 1/32 +22 ms) — author to t_s; kick@2.876 s (step 15, -73 ms vs 1/16; sits on 1/32 +13 ms) — author to t_s; kick@3.013 s (step 15, +63 ms vs 1/16; sits on 1/24 +6 ms) — author to t_s; snare@2.232 s (step 11, -32 ms vs 1/16; sits on off +25 ms) — author to t_s; snare@2.357 s (step 12, -78 ms vs 1/16; sits on 1/32 +7 ms) — author to t_s; snare@2.508 s (step 12, +73 ms vs 1/16; sits on 1/32 -13 ms) — author to t_s; snare@2.673 s (step 13, +67 ms vs 1/16; sits on 1/12 +10 ms) — author to t_s; snare@2.853 s (step 14, +75 ms vs 1/16; sits on 1/32 -10 ms) — author to t_s; snare@2.990 s (step 15, +40 ms vs 1/16; sits on 1/24 -17 ms) — author to t_s; vocal@0.412 s (step 0, +34 ms vs 1/16; sits on off +34 ms) — author to t_s; vocal@0.845 s (step 3, -48 ms vs 1/16; sits on 1/12 +10 ms) — author to t_s; vocal@1.010 s (step 4, -54 ms vs 1/16; sits on off +32 ms) — author to t_s; vocal@1.135 s (step 4, +71 ms vs 1/16; sits on 1/32 -14 ms) — author to t_s; vocal@2.043 s (step 10, -49 ms vs 1/16; sits on off +37 ms) — author to t_s; vocal@2.232 s (step 11, -32 ms vs 1/16; sits on off +25 ms) — author to t_s; kick 2nd onset in slot 15 @3.013 s; snare 2nd onset in slot 12 @2.508 s; vocal 2nd onset in slot 4 @1.135 s


### intro_drone

```
bar    t0       lane   0123456789abcdef   LFO
```

```
1      3.121    kick   x6..6756.4666.62  
                snare  x...............
                wub    5..+.......4....
                vocal  ................
                lead   .3..............
```

> kick@3.361 s (step 1, +69 ms vs 1/16; sits on 1/12 +12 ms) — author to t_s; kick@3.936 s (step 5, -42 ms vs 1/16; sits on 1/24 +15 ms) — author to t_s; kick@4.194 s (step 6, +45 ms vs 1/16; sits on off -41 ms) — author to t_s; kick@4.368 s (step 7, +47 ms vs 1/16; sits on 1/24 -10 ms) — author to t_s; kick@4.583 s (step 9, -81 ms vs 1/16; sits on 1/32 +5 ms) — author to t_s; kick@5.077 s (step 11, +70 ms vs 1/16; sits on 1/24 +13 ms) — author to t_s; kick@5.253 s (step 12, +76 ms vs 1/16; sits on 1/32 -10 ms) — author to t_s; kick@5.442 s (step 14, -79 ms vs 1/16; sits on 1/32 +7 ms) — author to t_s; kick@5.642 s (step 15, -50 ms vs 1/16; sits on 1/12 +7 ms) — author to t_s; wub@3.091 s (step 0, -30 ms vs 1/16; sits on off -30 ms) — author to t_s; wub@3.550 s (step 3, -85 ms vs 1/16; sits on 1/32 +0 ms) — author to t_s; wub@3.692 s (step 3, +57 ms vs 1/16; sits on 1/24 -0 ms) — author to t_s; wub@4.975 s (step 11, -32 ms vs 1/16; sits on off +26 ms) — author to t_s; wub 2nd onset in slot 3 @3.692 s

```
2      5.864    kick   2.2+.12.112.....  1/4
                snare  ................
                wub    ................
                vocal  ................
                lead   ................
```

> kick@6.310 s (step 3, -68 ms vs 1/16; sits on 1/12 -11 ms) — author to t_s; kick@6.441 s (step 3, +63 ms vs 1/16; sits on 1/24 +6 ms) — author to t_s; kick@6.658 s (step 5, -63 ms vs 1/16; sits on 1/24 -5 ms) — author to t_s; kick@7.181 s (step 8, -54 ms vs 1/16; sits on off +31 ms) — author to t_s; kick@7.349 s (step 9, -58 ms vs 1/16; sits on 1/24 -0 ms) — author to t_s; kick@7.610 s (step 10, +32 ms vs 1/16; sits on off +32 ms) — author to t_s; kick 2nd onset in slot 3 @6.441 s

```
3      8.607    kick   ................  1/4
                snare  ................
                wub    ................
                vocal  ................
                lead   4...............
```

> lead@8.638 s (step 0, +31 ms vs 1/16; sits on off +31 ms) — author to t_s

```
4      11.349   kick   ..............6.  
                snare  ..............7.
                wub    ................
                vocal  ................
                lead   ................
```

> kick@13.775 s (step 14, +26 ms vs 1/16; sits on off +26 ms) — author to t_s

```
5      14.092   kick   .4342.111.......  
                snare  3...............
                wub    .23.............
                vocal  ......6.......7.
                lead   4...............
```

> kick@14.832 s (step 4, +54 ms vs 1/16; sits on off -32 ms) — author to t_s; kick@15.041 s (step 6, -80 ms vs 1/16; sits on 1/32 +6 ms) — author to t_s; kick@15.238 s (step 7, -54 ms vs 1/16; sits on 1/12 +3 ms) — author to t_s; kick@15.421 s (step 8, -43 ms vs 1/16; sits on off -43 ms) — author to t_s; wub@14.472 s (step 2, +37 ms vs 1/16; sits on off +37 ms) — author to t_s; vocal@15.084 s (step 6, -37 ms vs 1/16; sits on off -37 ms) — author to t_s

```
6      16.835   kick   ................  
                snare  ................
                wub    ................
                vocal  ......6.......7.
                lead   ................
```

> vocal@17.839 s (step 6, -25 ms vs 1/16; sits on off -25 ms) — author to t_s; vocal@19.203 s (step 14, -32 ms vs 1/16; sits on off -32 ms) — author to t_s

```
7      19.578   kick   ................  
                snare  ................
                wub    ................
                vocal  ......7.......7.
                lead   4...............
```

> vocal@21.946 s (step 14, -32 ms vs 1/16; sits on off -32 ms) — author to t_s; lead@19.606 s (step 0, +28 ms vs 1/16; sits on off +28 ms) — author to t_s


### intro_fill

```
bar    t0       lane   0123456789abcdef   LFO
```

```
8      22.321   kick   ........2.3.3...  
                snare  ........x.x.x...
                wub    ................
                vocal  ......7.........
                lead   ........3...6.xx
```

> vocal@23.322 s (step 6, -28 ms vs 1/16; sits on off -28 ms) — author to t_s; lead@24.413 s (step 12, +35 ms vs 1/16; sits on off +35 ms) — author to t_s; lead@24.668 s (step 14, -53 ms vs 1/16; sits on off +33 ms) — author to t_s; lead@24.854 s (step 15, -38 ms vs 1/16; sits on 1/12 +19 ms) — author to t_s


### verse_a

```
bar    t0       lane   0123456789abcdef   LFO
```

```
9      25.064   kick   726+.+.6.2..12.2  
                snare  x.76775666x77577
                wub    ...+.2.3......5.
                vocal  x.x.x.x.x.x7x..x
                lead   x..........1....
```

> kick@25.191 s (step 1, -44 ms vs 1/16; sits on 1/24 +13 ms) — author to t_s; kick@25.493 s (step 3, -85 ms vs 1/16; sits on 1/32 +0 ms) — author to t_s; kick@25.838 s (step 5, -83 ms vs 1/16; sits on 1/32 +3 ms) — author to t_s; kick@25.986 s (step 5, +65 ms vs 1/16; sits on 1/12 +8 ms) — author to t_s; kick@26.192 s (step 7, -72 ms vs 1/16; sits on 1/32 +14 ms) — author to t_s; kick@26.523 s (step 9, -84 ms vs 1/16; sits on 1/32 +2 ms) — author to t_s; kick@27.066 s (step 12, -55 ms vs 1/16; sits on off +31 ms) — author to t_s; kick@27.333 s (step 13, +40 ms vs 1/16; sits on 1/12 -17 ms) — author to t_s; kick@27.681 s (step 15, +46 ms vs 1/16; sits on 1/24 -11 ms) — author to t_s; snare@27.434 s (step 14, -29 ms vs 1/16; sits on off -29 ms) — author to t_s; wub@25.545 s (step 3, -33 ms vs 1/16; sits on 1/12 +24 ms) — author to t_s; wub@25.632 s (step 3, +54 ms vs 1/16; sits on 1/24 -3 ms) — author to t_s; wub@25.852 s (step 5, -68 ms vs 1/16; sits on 1/24 -11 ms) — author to t_s; wub@26.346 s (step 7, +82 ms vs 1/16; sits on 1/32 -4 ms) — author to t_s; wub@27.516 s (step 14, +52 ms vs 1/16; sits on off -34 ms) — author to t_s; vocal@26.735 s (step 10, -43 ms vs 1/16; sits on off +43 ms) — author to t_s; lead@25.034 s (step 0, -30 ms vs 1/16; sits on off -30 ms) — author to t_s; kick 2nd onset in slot 3 @25.603 s; kick 2nd onset in slot 5 @25.986 s; wub 2nd onset in slot 3 @25.632 s

```
10     27.807   kick   .+77.76+......x7  
                snare  767777777887x7x8
                wub    ..3.443.4.35..31
                vocal  xx....xx87.7...x
                lead   ................
```

> kick@27.936 s (step 1, -42 ms vs 1/16; sits on 1/24 +16 ms) — author to t_s; kick@28.041 s (step 1, +63 ms vs 1/16; sits on 1/12 +6 ms) — author to t_s; kick@28.230 s (step 2, +80 ms vs 1/16; sits on 1/32 -5 ms) — author to t_s; kick@28.360 s (step 3, +39 ms vs 1/16; sits on 1/24 -18 ms) — author to t_s; kick@28.581 s (step 5, -83 ms vs 1/16; sits on 1/32 +3 ms) — author to t_s; kick@28.804 s (step 6, -31 ms vs 1/16; sits on off -31 ms) — author to t_s; kick@28.967 s (step 7, -40 ms vs 1/16; sits on 1/12 +18 ms) — author to t_s; kick@29.089 s (step 7, +82 ms vs 1/16; sits on 1/32 -4 ms) — author to t_s; snare@28.802 s (step 6, -34 ms vs 1/16; sits on off -34 ms) — author to t_s; wub@28.087 s (step 2, -62 ms vs 1/16; sits on 1/32 +24 ms) — author to t_s; wub@28.430 s (step 4, -62 ms vs 1/16; sits on 1/32 +23 ms) — author to t_s; wub@28.584 s (step 5, -80 ms vs 1/16; sits on 1/32 +6 ms) — author to t_s; wub@29.219 s (step 8, +41 ms vs 1/16; sits on off +41 ms) — author to t_s; wub@29.495 s (step 10, -26 ms vs 1/16; sits on off -26 ms) — author to t_s; wub@29.649 s (step 11, -43 ms vs 1/16; sits on 1/12 +14 ms) — author to t_s; wub@30.163 s (step 14, -44 ms vs 1/16; sits on off +42 ms) — author to t_s; kick 2nd onset in slot 1 @28.041 s; kick 2nd onset in slot 7 @29.089 s

```
11     30.549   kick   .4....4.........  
                snare  x777.77777777.77
                wub    ......3.......15
                vocal  xxx.xxxxx.xxx.xx
                lead   .1..............
```

> kick@30.636 s (step 1, -85 ms vs 1/16; sits on 1/32 +1 ms) — author to t_s; snare@32.917 s (step 14, -32 ms vs 1/16; sits on off -32 ms) — author to t_s; wub@31.509 s (step 6, -68 ms vs 1/16; sits on 1/32 +17 ms) — author to t_s; wub@33.004 s (step 14, +55 ms vs 1/16; sits on off -31 ms) — author to t_s; vocal@31.893 s (step 8, -28 ms vs 1/16; sits on off -28 ms) — author to t_s; vocal@32.238 s (step 10, -26 ms vs 1/16; sits on off -26 ms) — author to t_s

```
12     33.292   kick   ..2213........x.  1/8
                snare  767777767778x8x7
                wub    ..4..5.....3.43.
                vocal  .x....7xxx6.....
                lead   ............2...
```

> kick@35.660 s (step 14, -32 ms vs 1/16; sits on off -32 ms) — author to t_s; wub@33.559 s (step 2, -76 ms vs 1/16; sits on 1/32 +9 ms) — author to t_s; wub@34.113 s (step 5, -36 ms vs 1/16; sits on 1/24 +21 ms) — author to t_s; wub@35.103 s (step 11, -75 ms vs 1/16; sits on 1/32 +10 ms) — author to t_s; wub@35.550 s (step 13, +29 ms vs 1/16; sits on off -28 ms) — author to t_s; vocal@34.287 s (step 6, -34 ms vs 1/16; sits on off -34 ms) — author to t_s

```
13     36.035   kick   71.2.2..........  1/16
                snare  x578x677x67x75x7
                wub    .2......13..3...
                vocal  x.x.x.xxx.x8x..x
                lead   ....1.1.1..345.4
```

> kick@36.165 s (step 1, -42 ms vs 1/16; sits on 1/24 +16 ms) — author to t_s; kick@36.972 s (step 5, +80 ms vs 1/16; sits on 1/32 -6 ms) — author to t_s; wub@36.258 s (step 1, +51 ms vs 1/16; sits on 1/12 -6 ms) — author to t_s; wub@37.538 s (step 9, -40 ms vs 1/16; sits on 1/24 +17 ms) — author to t_s; wub@38.139 s (step 12, +46 ms vs 1/16; sits on off -39 ms) — author to t_s; vocal@37.718 s (step 10, -32 ms vs 1/16; sits on off -32 ms) — author to t_s; vocal@38.060 s (step 12, -32 ms vs 1/16; sits on off -32 ms) — author to t_s

```
14     38.778   kick   ..............x.  1/4
                snare  8777x7x7x77xx7x7
                wub    54.5..4..6......
                vocal  7x....787.......
                lead   2311.53..444.544
```

> wub@38.806 s (step 0, +28 ms vs 1/16; sits on off +28 ms) — author to t_s; wub@38.995 s (step 1, +46 ms vs 1/16; sits on 1/12 -12 ms) — author to t_s; wub@39.358 s (step 3, +66 ms vs 1/16; sits on 1/24 +8 ms) — author to t_s; wub@39.886 s (step 6, +80 ms vs 1/16; sits on 1/32 -6 ms) — author to t_s; lead@40.359 s (step 9, +38 ms vs 1/16; sits on 1/12 -19 ms) — author to t_s

```
15     41.521   kick   7.21.1........23  
                snare  x6x8x7x6x76x8577
                wub    2.4.2.+.........
                vocal  .xxxxxxx7.xxx...
                lead   3.........321...
```

> kick@41.915 s (step 2, +51 ms vs 1/16; sits on off -34 ms) — author to t_s; kick@42.063 s (step 3, +28 ms vs 1/16; sits on off +28 ms) — author to t_s; kick@42.336 s (step 5, -42 ms vs 1/16; sits on 1/24 +15 ms) — author to t_s; kick@43.947 s (step 14, +26 ms vs 1/16; sits on off +26 ms) — author to t_s; kick@44.045 s (step 15, -47 ms vs 1/16; sits on 1/12 +10 ms) — author to t_s; wub@41.805 s (step 2, -59 ms vs 1/16; sits on off +27 ms) — author to t_s; wub@42.507 s (step 6, -42 ms vs 1/16; sits on off -42 ms) — author to t_s; wub@42.597 s (step 6, +48 ms vs 1/16; sits on off -38 ms) — author to t_s; vocal@41.665 s (step 1, -27 ms vs 1/16; sits on off -27 ms) — author to t_s; vocal@42.864 s (step 8, -28 ms vs 1/16; sits on off -28 ms) — author to t_s; vocal@43.209 s (step 10, -26 ms vs 1/16; sits on off -26 ms) — author to t_s; wub 2nd onset in slot 6 @42.597 s

```
16     44.264   kick   +6.5765+6.6.6.xx  
                snare  x687x7x7+.x.x.xx
                wub    ..2.334.1.......
                vocal  xx.....xx.x.x.xx
                lead   1...1332........
```

> kick@44.344 s (step 0, +81 ms vs 1/16; sits on 1/32 -5 ms) — author to t_s; kick@44.501 s (step 1, +66 ms vs 1/16; sits on 1/12 +9 ms) — author to t_s; kick@44.736 s (step 3, -42 ms vs 1/16; sits on 1/12 +15 ms) — author to t_s; kick@44.890 s (step 4, -59 ms vs 1/16; sits on off +26 ms) — author to t_s; kick@45.067 s (step 5, -54 ms vs 1/16; sits on 1/24 +3 ms) — author to t_s; kick@45.253 s (step 6, -40 ms vs 1/16; sits on off -40 ms) — author to t_s; kick@45.383 s (step 7, -80 ms vs 1/16; sits on 1/32 +5 ms) — author to t_s; kick@45.502 s (step 7, +39 ms vs 1/16; sits on 1/24 -18 ms) — author to t_s; snare@45.575 s (step 8, -60 ms vs 1/16; sits on off +26 ms) — author to t_s; snare@45.709 s (step 8, +73 ms vs 1/16; sits on 1/32 -12 ms) — author to t_s; wub@44.687 s (step 2, +80 ms vs 1/16; sits on 1/32 -6 ms) — author to t_s; wub@45.319 s (step 6, +27 ms vs 1/16; sits on off +27 ms) — author to t_s; wub@45.584 s (step 8, -51 ms vs 1/16; sits on off +34 ms) — author to t_s; vocal@46.005 s (step 10, +26 ms vs 1/16; sits on off +26 ms) — author to t_s; vocal@46.359 s (step 12, +38 ms vs 1/16; sits on off +38 ms) — author to t_s; vocal@46.690 s (step 14, +26 ms vs 1/16; sits on off +26 ms) — author to t_s; vocal@46.864 s (step 15, +29 ms vs 1/16; sits on off +29 ms) — author to t_s; kick 2nd onset in slot 0 @44.344 s; kick 2nd onset in slot 7 @45.502 s; snare 2nd onset in slot 8 @45.709 s


### build_a

```
bar    t0       lane   0123456789abcdef   LFO
```

```
17     47.007   kick   x.5.5.5.5.5.5.5.  
                snare  x6xxx5x7x7xxx5x7
                wub    ................
                vocal  7.777.77x.77....
                lead   1...5.6.6.5.6.67
```

> vocal@48.428 s (step 8, +50 ms vs 1/16; sits on off -36 ms) — author to t_s

```
18     49.749   kick   5.5.5.5.6.5.5.5.  
                snare  x7xxx7x7x7xxx6x6
                wub    ................
                vocal  ................
                lead   7.5...6.6.6.....
```

```
19     52.492   kick   666.666.666.666.  
                snare  xxx7xxx5xxx7xxx5
                wub    ................
                vocal  ................
                lead   656.7.6.7x...6..
```

```
20     55.235   kick   x67x67x6x676x776  
                snare  xxxxxxxxxxxxxxxx
                wub    ................
                vocal  ................
                lead   .6.5..x77.x7.254
```


### kill_void_a

```
bar    t0       lane   0123456789abcdef   LFO
```

```
21     57.978   kick   x...............  
                snare  x...............
                wub    ................
                vocal  ................
                lead   1.......x...x...
```

> lead@60.119 s (step 12, +84 ms vs 1/16; sits on 1/32 -2 ms) — author to t_s


### riser_a

```
bar    t0       lane   0123456789abcdef   LFO
```

```
22     60.721   kick   ..........1...4.  
                snare  ........+.x.8.x.
                wub    ................
                vocal  ................
                lead   x+..x...+....xx.
```

> snare@62.029 s (step 8, -63 ms vs 1/16; sits on 1/32 +23 ms) — author to t_s; snare@62.166 s (step 8, +73 ms vs 1/16; sits on 1/32 -12 ms) — author to t_s; lead@60.810 s (step 1, -82 ms vs 1/16; sits on 1/32 +4 ms) — author to t_s; lead@60.935 s (step 1, +43 ms vs 1/16; sits on 1/12 -14 ms) — author to t_s; lead@62.169 s (step 8, +76 ms vs 1/16; sits on 1/32 -10 ms) — author to t_s; lead@62.906 s (step 13, -44 ms vs 1/16; sits on 1/24 +14 ms) — author to t_s; snare 2nd onset in slot 8 @62.166 s; lead 2nd onset in slot 1 @60.935 s; lead 2nd onset in slot 8 @62.169 s

```
23     63.464   kick   1.3.1.2.1.1.2.2.  
                snare  x.x.x.x.x.x.x.x.
                wub    ................
                vocal  x.x.xxx.x.x.x...
                lead   ..6.6.4..x..4.6.
```

> vocal@63.501 s (step 0, +37 ms vs 1/16; sits on off +37 ms) — author to t_s; vocal@64.290 s (step 5, -31 ms vs 1/16; sits on off +26 ms) — author to t_s; lead@64.978 s (step 9, -28 ms vs 1/16; sits on off -28 ms) — author to t_s

```
24     66.207   kick   111111116.5.5.xx  
                snare  xxxxxxxx+.x.x.xx
                wub    21....12........
                vocal  .xxx7xxxx...x.x7
                lead   4..746.5+.1.2.3.
```

> snare@67.651 s (step 8, +73 ms vs 1/16; sits on 1/32 -12 ms) — author to t_s; wub@67.274 s (step 6, +39 ms vs 1/16; sits on off +39 ms) — author to t_s; vocal@66.345 s (step 1, -33 ms vs 1/16; sits on 1/24 +24 ms) — author to t_s; vocal@68.638 s (step 14, +32 ms vs 1/16; sits on off +32 ms) — author to t_s; lead@67.553 s (step 8, -25 ms vs 1/16; sits on off -25 ms) — author to t_s; lead@67.651 s (step 8, +73 ms vs 1/16; sits on 1/32 -12 ms) — author to t_s; snare 2nd onset in slot 8 @67.651 s; lead 2nd onset in slot 8 @67.651 s


### drop1

```
bar    t0       lane   0123456789abcdef   LFO
```

```
25     68.949   kick   x.......x.x.....  1/8
                snare  x...x...x.x.x.6.
                wub    ..2..5..1.5.46x.
                vocal  ................
                lead   1...x...x.7.7...
```

> wub@69.262 s (step 2, -30 ms vs 1/16; sits on off -30 ms) — author to t_s; wub@69.846 s (step 5, +39 ms vs 1/16; sits on 1/12 -18 ms) — author to t_s; wub@70.743 s (step 10, +79 ms vs 1/16; sits on 1/32 -7 ms) — author to t_s

```
26     71.692   kick   x......xx.x.....  
                snare  x.7.x.7xx.x.x.7.
                wub    +.x.x.xxx.x.7.x.
                vocal  ................
                lead   7...5..xx.6.....
```

> wub@71.660 s (step 0, -33 ms vs 1/16; sits on off -33 ms) — author to t_s; wub@71.747 s (step 0, +54 ms vs 1/16; sits on off -31 ms) — author to t_s; wub@72.948 s (step 7, +56 ms vs 1/16; sits on 1/24 -1 ms) — author to t_s; wub@73.137 s (step 8, +73 ms vs 1/16; sits on 1/32 -12 ms) — author to t_s; wub@73.799 s (step 12, +49 ms vs 1/16; sits on off -36 ms) — author to t_s; lead@72.937 s (step 7, +44 ms vs 1/16; sits on 1/24 -13 ms) — author to t_s; wub 2nd onset in slot 0 @71.747 s

```
27     74.435   kick   x.x....xx.......  
                snare  x.x.x..xx.7.x.7.
                wub    +.x.8...x.x.+.x.
                vocal  ......x.........
                lead   x.7.....1.....7.
```

> wub@74.403 s (step 0, -33 ms vs 1/16; sits on off -33 ms) — author to t_s; wub@74.513 s (step 0, +78 ms vs 1/16; sits on 1/32 -8 ms) — author to t_s; wub@75.883 s (step 8, +76 ms vs 1/16; sits on 1/32 -10 ms) — author to t_s; wub@76.460 s (step 12, -32 ms vs 1/16; sits on off -32 ms) — author to t_s; wub@76.542 s (step 12, +49 ms vs 1/16; sits on off -36 ms) — author to t_s; wub@76.800 s (step 14, -35 ms vs 1/16; sits on off -35 ms) — author to t_s; wub 2nd onset in slot 0 @74.513 s; wub 2nd onset in slot 12 @76.542 s

```
28     77.178   kick   x.x....xx.x.....  
                snare  x.x.x..xx.x.x...
                wub    x.xxx.xxx.x.x...
                vocal  ..............x.
                lead   x.5.4..84.7.....
```

> wub@77.145 s (step 0, -33 ms vs 1/16; sits on off -33 ms) — author to t_s; wub@77.737 s (step 3, +45 ms vs 1/16; sits on 1/24 -12 ms) — author to t_s; wub@78.443 s (step 7, +65 ms vs 1/16; sits on 1/24 +8 ms) — author to t_s; wub@78.623 s (step 8, +73 ms vs 1/16; sits on 1/32 -12 ms) — author to t_s; lead@78.422 s (step 7, +44 ms vs 1/16; sits on 1/24 -13 ms) — author to t_s

```
29     79.921   kick   x.......x.x.....  
                snare  x...x...x.x.x.7.
                wub    ........x.x.+.x.
                vocal  7.....7x......8.
                lead   4......1176.....
```

> wub@81.360 s (step 8, +68 ms vs 1/16; sits on 1/32 -18 ms) — author to t_s; wub@81.949 s (step 12, -29 ms vs 1/16; sits on off -29 ms) — author to t_s; wub@82.027 s (step 12, +49 ms vs 1/16; sits on off -36 ms) — author to t_s; vocal@80.924 s (step 6, -25 ms vs 1/16; sits on off -25 ms) — author to t_s; vocal@82.376 s (step 14, +55 ms vs 1/16; sits on off -31 ms) — author to t_s; lead@81.406 s (step 9, -57 ms vs 1/16; sits on 1/24 -0 ms) — author to t_s; wub 2nd onset in slot 12 @82.027 s

```
30     82.664   kick   x......xx.x.....  
                snare  x...x..xx.x.x.7.
                wub    +x..x.xx787.7.x.
                vocal  ................
                lead   6......x6.6.5...
```

> wub@82.634 s (step 0, -30 ms vs 1/16; sits on off -30 ms) — author to t_s; wub@82.718 s (step 0, +54 ms vs 1/16; sits on off -31 ms) — author to t_s; wub@82.860 s (step 1, +25 ms vs 1/16; sits on off +25 ms) — author to t_s; wub@83.400 s (step 4, +51 ms vs 1/16; sits on off -35 ms) — author to t_s; wub@83.920 s (step 7, +56 ms vs 1/16; sits on 1/24 -1 ms) — author to t_s; wub@84.109 s (step 8, +73 ms vs 1/16; sits on 1/32 -12 ms) — author to t_s; wub@84.268 s (step 9, +62 ms vs 1/16; sits on 1/12 +4 ms) — author to t_s; wub@84.431 s (step 10, +53 ms vs 1/16; sits on off -33 ms) — author to t_s; wub@84.770 s (step 12, +49 ms vs 1/16; sits on off -36 ms) — author to t_s; lead@83.891 s (step 7, +27 ms vs 1/16; sits on off +27 ms) — author to t_s; wub 2nd onset in slot 0 @82.718 s

```
31     85.407   kick   x......xx.x.....  1/8
                snare  x.6.x..xx1x.x...
                wub    7...7xx21.7.7.x.
                vocal  ......77........
                lead   .7....55386.....
```

> snare@86.904 s (step 9, -46 ms vs 1/16; sits on 1/24 +11 ms) — author to t_s; wub@85.470 s (step 0, +63 ms vs 1/16; sits on 1/32 -22 ms) — author to t_s; wub@87.185 s (step 10, +64 ms vs 1/16; sits on 1/32 -22 ms) — author to t_s; wub@87.510 s (step 12, +46 ms vs 1/16; sits on off -39 ms) — author to t_s; lead@85.507 s (step 1, -70 ms vs 1/16; sits on 1/24 -13 ms) — author to t_s; lead@86.904 s (step 9, -46 ms vs 1/16; sits on 1/24 +11 ms) — author to t_s

```
32     88.149   kick   x.x....xx.......  
                snare  x.x.x..xx...x...
                wub    7.7.x.x+7.x.....
                vocal  ..............x.
                lead   6.6....x7.......
```

> wub@88.517 s (step 2, +25 ms vs 1/16; sits on off +25 ms) — author to t_s; wub@88.886 s (step 4, +51 ms vs 1/16; sits on off -35 ms) — author to t_s; wub@89.316 s (step 7, -34 ms vs 1/16; sits on 1/12 +23 ms) — author to t_s; wub@89.408 s (step 7, +59 ms vs 1/16; sits on 1/24 +2 ms) — author to t_s; wub 2nd onset in slot 7 @89.408 s


### break_mid

```
bar    t0       lane   0123456789abcdef   LFO
```

```
33     90.892   kick   5.5.5.5.5.5.5.5.  
                snare  x.xx7.x5x5xxx.x5
                wub    .2..............
                vocal  7.x7x.x.x.xxx.7.
                lead   4.6........7..5.
```

> vocal@91.202 s (step 2, -33 ms vs 1/16; sits on off -33 ms) — author to t_s; vocal@92.909 s (step 12, -41 ms vs 1/16; sits on off -41 ms) — author to t_s; vocal@93.263 s (step 14, -29 ms vs 1/16; sits on off -29 ms) — author to t_s

```
34     93.635   kick   5.5.5.5.5.5.6.5.  
                snare  x5xxx4x5x5xxx3x5
                wub    ................
                vocal  8.xxx.x.xxx.x.x.
                lead   5.35363.5.332.1.
```

> vocal@94.264 s (step 4, -57 ms vs 1/16; sits on off +29 ms) — author to t_s; vocal@95.623 s (step 12, -70 ms vs 1/16; sits on 1/32 +16 ms) — author to t_s; vocal@96.006 s (step 14, -29 ms vs 1/16; sits on off -29 ms) — author to t_s

```
35     96.378   kick   566.666.566.566.  
                snare  xxx7xxx4xxx6x7x5
                wub    ................
                vocal  x.x...x.x.x7x.x.
                lead   ..6.775....6....
```

```
36     99.121   kick   x.......5.5.6..4  
                snare  x.......+.x.x...
                wub    ................
                vocal  xxx..xxx5.7.x...
                lead   ............1...
```

> kick@101.750 s (step 15, +58 ms vs 1/16; sits on 1/24 +0 ms) — author to t_s; snare@100.429 s (step 8, -63 ms vs 1/16; sits on 1/32 +23 ms) — author to t_s; snare@100.566 s (step 8, +73 ms vs 1/16; sits on 1/32 -12 ms) — author to t_s; vocal@99.254 s (step 1, -39 ms vs 1/16; sits on 1/24 +19 ms) — author to t_s; vocal@99.431 s (step 2, -33 ms vs 1/16; sits on off -33 ms) — author to t_s; vocal@100.429 s (step 8, -63 ms vs 1/16; sits on 1/32 +23 ms) — author to t_s; snare 2nd onset in slot 8 @100.566 s


### drop2

```
bar    t0       lane   0123456789abcdef   LFO
```

```
37     101.864  kick   x.....x...x.....  
                snare  x...x7x...x.x...
                wub    ................
                vocal  ................
                lead   1...151...7.6...
```

```
38     104.607  kick   x6.212.xx2x.....  
                snare  xxx7x7xxx7x6x.7.
                wub    ................
                vocal  ................
                lead   3..21.1.35.44.6.
```

> lead@106.922 s (step 14, -84 ms vs 1/16; sits on 1/32 +1 ms) — author to t_s

```
39     107.349  kick   x.....x...x.....  
                snare  x.7.x.x.4.x.x.6.
                wub    ................
                vocal  ..............x.
                lead   5..7383...6.6...
```

> vocal@109.723 s (step 14, -26 ms vs 1/16; sits on off -26 ms) — author to t_s; lead@107.897 s (step 3, +34 ms vs 1/16; sits on 1/24 -24 ms) — author to t_s

```
40     110.092  kick   x.x....xx.x.....  
                snare  x.x.x57xx.x.x...
                wub    .............x.+
                vocal  7......7........
                lead   1.1615655.584..+
```

> kick@111.778 s (step 10, -29 ms vs 1/16; sits on off -29 ms) — author to t_s; wub@112.292 s (step 13, -29 ms vs 1/16; sits on off +28 ms) — author to t_s; wub@112.591 s (step 15, -73 ms vs 1/16; sits on 1/32 +13 ms) — author to t_s; lead@110.652 s (step 3, +45 ms vs 1/16; sits on 1/24 -12 ms) — author to t_s; lead@112.016 s (step 11, +38 ms vs 1/16; sits on 1/24 -19 ms) — author to t_s; lead@112.631 s (step 15, -32 ms vs 1/16; sits on 1/12 +25 ms) — author to t_s; lead@112.721 s (step 15, +58 ms vs 1/16; sits on 1/24 +0 ms) — author to t_s; wub 2nd onset in slot 15 @112.672 s; lead 2nd onset in slot 15 @112.721 s

```
41     112.835  kick   x.......x.x.....  
                snare  x.6.x.7.x.x.x..6
                wub    ......4..2......
                vocal  ..............x6
                lead   6...6x4.x.8.6..1
```

> snare@115.453 s (step 15, +46 ms vs 1/16; sits on 1/24 -11 ms) — author to t_s; wub@114.353 s (step 9, -26 ms vs 1/16; sits on off -26 ms) — author to t_s; vocal@115.290 s (step 14, +55 ms vs 1/16; sits on off -31 ms) — author to t_s; vocal@115.455 s (step 15, +49 ms vs 1/16; sits on 1/24 -8 ms) — author to t_s; lead@114.257 s (step 8, +50 ms vs 1/16; sits on off -36 ms) — author to t_s; lead@115.453 s (step 15, +46 ms vs 1/16; sits on 1/24 -11 ms) — author to t_s

```
42     115.578  kick   x4.....xx1xx....  
                snare  xxx7x.7xx8x7x57.
                wub    .....12...3.6.2.
                vocal  ................
                lead   14.1....22.43x8.
```

> kick@117.092 s (step 9, -28 ms vs 1/16; sits on off -28 ms) — author to t_s; kick@117.267 s (step 10, -26 ms vs 1/16; sits on off -26 ms) — author to t_s; kick@117.391 s (step 11, -72 ms vs 1/16; sits on 1/32 +13 ms) — author to t_s; snare@116.532 s (step 6, -74 ms vs 1/16; sits on 1/32 +11 ms) — author to t_s; snare@117.841 s (step 13, +35 ms vs 1/16; sits on 1/12 -22 ms) — author to t_s; wub@116.515 s (step 5, +80 ms vs 1/16; sits on 1/32 -6 ms) — author to t_s; wub@117.374 s (step 10, +82 ms vs 1/16; sits on 1/32 -4 ms) — author to t_s; lead@117.841 s (step 13, +35 ms vs 1/16; sits on 1/12 -22 ms) — author to t_s

```
43     118.321  kick   x......xx.x.....  
                snare  x.6.x.7xx.x.x47.
                wub    7...x.xxx.x.+x..
                vocal  ................
                lead   +...7.7x7.7.5+7.
```

> wub@118.384 s (step 0, +63 ms vs 1/16; sits on 1/32 -23 ms) — author to t_s; wub@119.298 s (step 6, -51 ms vs 1/16; sits on off +35 ms) — author to t_s; wub@119.574 s (step 7, +53 ms vs 1/16; sits on 1/24 -4 ms) — author to t_s; wub@120.340 s (step 12, -38 ms vs 1/16; sits on off -38 ms) — author to t_s; wub@120.416 s (step 12, +38 ms vs 1/16; sits on off +38 ms) — author to t_s; wub@120.581 s (step 13, +32 ms vs 1/16; sits on off -25 ms) — author to t_s; lead@118.251 s (step 0, -70 ms vs 1/16; sits on 1/32 +15 ms) — author to t_s; lead@118.372 s (step 0, +52 ms vs 1/16; sits on off -34 ms) — author to t_s; lead@119.565 s (step 7, +44 ms vs 1/16; sits on 1/24 -13 ms) — author to t_s; lead@120.471 s (step 13, -78 ms vs 1/16; sits on 1/32 +7 ms) — author to t_s; wub 2nd onset in slot 12 @120.416 s; lead 2nd onset in slot 0 @118.372 s; lead 2nd onset in slot 13 @120.573 s

```
44     121.064  kick   x.x....xx.......  
                snare  x.x.x.7xx.......
                wub    +.x.xxxx+x....7.
                vocal  ..............xx
                lead   5.6.5x.67x......
```

> wub@121.130 s (step 0, +66 ms vs 1/16; sits on 1/32 -20 ms) — author to t_s; wub@121.466 s (step 2, +60 ms vs 1/16; sits on off -26 ms) — author to t_s; wub@121.786 s (step 4, +36 ms vs 1/16; sits on off +36 ms) — author to t_s; wub@121.989 s (step 5, +68 ms vs 1/16; sits on 1/12 +11 ms) — author to t_s; wub@122.503 s (step 8, +68 ms vs 1/16; sits on 1/32 -18 ms) — author to t_s; wub@122.691 s (step 9, +85 ms vs 1/16; sits on 1/32 -1 ms) — author to t_s; wub@123.405 s (step 14, -58 ms vs 1/16; sits on off +27 ms) — author to t_s; vocal@123.420 s (step 14, -44 ms vs 1/16; sits on off +42 ms) — author to t_s; vocal@123.582 s (step 15, -53 ms vs 1/16; sits on 1/12 +4 ms) — author to t_s; lead@122.549 s (step 9, -58 ms vs 1/16; sits on 1/24 -0 ms) — author to t_s; wub 2nd onset in slot 0 @121.130 s; wub 2nd onset in slot 8 @122.503 s


### verse_b

```
bar    t0       lane   0123456789abcdef   LFO
```

```
45     123.807  kick   7..1............  1/4T
                snare  ....1.3.2.2.2.3.
                wub    xx.7..7.3.....x.
                vocal  ..x.x..xx.x.x.x.
                lead   ......5.2.4...1.
```

> kick@124.349 s (step 3, +28 ms vs 1/16; sits on off +28 ms) — author to t_s; snare@125.469 s (step 10, -52 ms vs 1/16; sits on off +34 ms) — author to t_s; wub@124.012 s (step 1, +34 ms vs 1/16; sits on 1/12 -23 ms) — author to t_s; wub@124.247 s (step 3, -74 ms vs 1/16; sits on 1/32 +12 ms) — author to t_s; wub@125.132 s (step 8, -46 ms vs 1/16; sits on off +40 ms) — author to t_s; wub@126.163 s (step 14, -44 ms vs 1/16; sits on off +42 ms) — author to t_s; vocal@124.114 s (step 2, -36 ms vs 1/16; sits on off -36 ms) — author to t_s; vocal@124.433 s (step 4, -60 ms vs 1/16; sits on off +26 ms) — author to t_s; vocal@124.941 s (step 7, -66 ms vs 1/16; sits on 1/12 -9 ms) — author to t_s; vocal@125.135 s (step 8, -43 ms vs 1/16; sits on off -43 ms) — author to t_s; vocal@125.469 s (step 10, -52 ms vs 1/16; sits on off +34 ms) — author to t_s; lead@125.472 s (step 10, -49 ms vs 1/16; sits on off +37 ms) — author to t_s

```
46     126.549  kick   ..............x5  
                snare  3.2.3.3.3.3.3.x.
                wub    ...+.x..776+..7.
                vocal  x.x.x..xx.x.x.x.
                lead   ..1............3
```

> wub@126.984 s (step 3, -80 ms vs 1/16; sits on 1/32 +6 ms) — author to t_s; wub@127.123 s (step 3, +60 ms vs 1/16; sits on 1/24 +2 ms) — author to t_s; wub@128.131 s (step 9, +38 ms vs 1/16; sits on 1/12 -19 ms) — author to t_s; wub@128.305 s (step 10, +41 ms vs 1/16; sits on off +41 ms) — author to t_s; wub@128.395 s (step 11, -40 ms vs 1/16; sits on 1/12 +17 ms) — author to t_s; wub@128.470 s (step 11, +35 ms vs 1/16; sits on 1/24 -22 ms) — author to t_s; vocal@127.684 s (step 7, -66 ms vs 1/16; sits on 1/12 -9 ms) — author to t_s; vocal@128.923 s (step 14, -26 ms vs 1/16; sits on off -26 ms) — author to t_s; lead@129.088 s (step 15, -32 ms vs 1/16; sits on 1/12 +25 ms) — author to t_s; wub 2nd onset in slot 3 @127.123 s; wub 2nd onset in slot 11 @128.470 s

```
47     129.292  kick   .65.4.4.32...2.2  1/4T
                snare  8...3.1.3.3.3...
                wub    43..............
                vocal  x.8.x.xxx.x.xxx.
                lead   2...3.2.3...3.1.
```

> kick@129.382 s (step 1, -82 ms vs 1/16; sits on 1/32 +4 ms) — author to t_s; kick@129.689 s (step 2, +54 ms vs 1/16; sits on off -32 ms) — author to t_s; kick@129.927 s (step 4, -51 ms vs 1/16; sits on off +35 ms) — author to t_s; kick@130.270 s (step 6, -51 ms vs 1/16; sits on off +35 ms) — author to t_s; kick@131.593 s (step 13, +72 ms vs 1/16; sits on 1/32 -13 ms) — author to t_s; kick@131.895 s (step 15, +31 ms vs 1/16; sits on off -26 ms) — author to t_s; wub@129.405 s (step 1, -59 ms vs 1/16; sits on 1/24 -2 ms) — author to t_s; vocal@129.321 s (step 0, +28 ms vs 1/16; sits on off +28 ms) — author to t_s; vocal@130.456 s (step 7, -37 ms vs 1/16; sits on 1/12 +20 ms) — author to t_s; lead@129.948 s (step 4, -30 ms vs 1/16; sits on off -30 ms) — author to t_s

```
48     132.035  kick   .3.56534......x.  1/4
                snare  2.3.3.3.3.3...x1
                wub    .....6..66.5..5.
                vocal  x.x.x.7xxxx..xx.
                lead   4.3.2..4..4.121.
```

> kick@132.171 s (step 1, -36 ms vs 1/16; sits on 1/24 +22 ms) — author to t_s; kick@132.499 s (step 3, -50 ms vs 1/16; sits on 1/12 +7 ms) — author to t_s; kick@133.126 s (step 6, +62 ms vs 1/16; sits on 1/32 -24 ms) — author to t_s; wub@132.923 s (step 5, +30 ms vs 1/16; sits on off -27 ms) — author to t_s; wub@133.434 s (step 8, +27 ms vs 1/16; sits on off +27 ms) — author to t_s; wub@133.550 s (step 9, -28 ms vs 1/16; sits on off -28 ms) — author to t_s; wub@133.956 s (step 11, +35 ms vs 1/16; sits on 1/24 -22 ms) — author to t_s; vocal@133.184 s (step 7, -51 ms vs 1/16; sits on 1/12 +6 ms) — author to t_s; vocal@133.550 s (step 9, -28 ms vs 1/16; sits on off -28 ms) — author to t_s; vocal@134.235 s (step 13, -29 ms vs 1/16; sits on off +28 ms) — author to t_s; lead@132.751 s (step 4, +30 ms vs 1/16; sits on off +30 ms) — author to t_s; lead@133.187 s (step 7, -48 ms vs 1/16; sits on 1/12 +9 ms) — author to t_s; lead@134.238 s (step 13, -26 ms vs 1/16; sits on off -26 ms) — author to t_s

```
49     134.778  kick   x4.1.1..........  1/16
                snare  x346..6.84375233
                wub    .....4..56.5766.
                vocal  7.x6x.x.x.x7x.x.
                lead   1..2.3..2.42..3.
```

> kick@134.911 s (step 1, -39 ms vs 1/16; sits on 1/24 +18 ms) — author to t_s; kick@135.259 s (step 3, -33 ms vs 1/16; sits on 1/12 +24 ms) — author to t_s; kick@135.697 s (step 5, +62 ms vs 1/16; sits on 1/12 +5 ms) — author to t_s; wub@135.695 s (step 5, +59 ms vs 1/16; sits on 1/12 +2 ms) — author to t_s; wub@136.696 s (step 11, +32 ms vs 1/16; sits on 1/24 -25 ms) — author to t_s; wub@136.786 s (step 12, -49 ms vs 1/16; sits on off +36 ms) — author to t_s; vocal@136.191 s (step 8, +41 ms vs 1/16; sits on off +41 ms) — author to t_s; vocal@136.795 s (step 12, -40 ms vs 1/16; sits on off -40 ms) — author to t_s

```
50     137.521  kick   ..............x5  1/4
                snare  74577.7.x43853x5
                wub    ..+65...66...561
                vocal  x..xx.x.xxx.x.x.
                lead   2422....3.45..2.
```

> kick@140.054 s (step 15, -38 ms vs 1/16; sits on 1/12 +19 ms) — author to t_s; wub@137.784 s (step 2, -79 ms vs 1/16; sits on 1/32 +6 ms) — author to t_s; wub@137.912 s (step 2, +48 ms vs 1/16; sits on off -37 ms) — author to t_s; wub@138.246 s (step 4, +39 ms vs 1/16; sits on off +39 ms) — author to t_s; wub@138.818 s (step 8, -75 ms vs 1/16; sits on 1/32 +11 ms) — author to t_s; wub@139.125 s (step 9, +62 ms vs 1/16; sits on 1/12 +4 ms) — author to t_s; wub@139.807 s (step 13, +58 ms vs 1/16; sits on 1/12 +1 ms) — author to t_s; vocal@137.558 s (step 0, +37 ms vs 1/16; sits on off +37 ms) — author to t_s; vocal@139.506 s (step 12, -72 ms vs 1/16; sits on 1/32 +13 ms) — author to t_s; wub 2nd onset in slot 2 @137.912 s

```
51     140.264  kick   7321............  1/16
                snare  x4577..3x567x4x7
                wub    4.4..7..5..5..+.
                vocal  x.x.x.x.x.x.7...
                lead   2...2.1.1..32.12
```

> kick@140.399 s (step 1, -36 ms vs 1/16; sits on 1/24 +22 ms) — author to t_s; kick@140.690 s (step 2, +83 ms vs 1/16; sits on 1/32 -3 ms) — author to t_s; kick@140.806 s (step 3, +28 ms vs 1/16; sits on off +28 ms) — author to t_s; wub@140.521 s (step 2, -85 ms vs 1/16; sits on 1/32 +0 ms) — author to t_s; wub@141.662 s (step 8, +27 ms vs 1/16; sits on off +27 ms) — author to t_s; wub@142.065 s (step 11, -84 ms vs 1/16; sits on 1/32 +2 ms) — author to t_s; wub@142.608 s (step 14, -55 ms vs 1/16; sits on off +30 ms) — author to t_s; wub@142.721 s (step 14, +58 ms vs 1/16; sits on off -28 ms) — author to t_s; vocal@140.307 s (step 0, +43 ms vs 1/16; sits on off -43 ms) — author to t_s; vocal@141.952 s (step 10, -26 ms vs 1/16; sits on off -26 ms) — author to t_s; wub 2nd onset in slot 14 @142.721 s

```
52     143.007  kick   1.77+5.47.6.6.xx  
                snare  x788.6x.+.x.x.xx
                wub    ..15445.2.......
                vocal  .xx7.x.xx.7.x.8.
                lead   2.2333..5.......
```

> kick@143.270 s (step 2, -79 ms vs 1/16; sits on 1/32 +6 ms) — author to t_s; kick@143.464 s (step 3, -56 ms vs 1/16; sits on 1/12 +1 ms) — author to t_s; kick@143.633 s (step 4, -60 ms vs 1/16; sits on off +26 ms) — author to t_s; kick@143.772 s (step 4, +80 ms vs 1/16; sits on 1/32 -6 ms) — author to t_s; kick@143.917 s (step 5, +54 ms vs 1/16; sits on 1/12 -4 ms) — author to t_s; snare@144.353 s (step 8, -25 ms vs 1/16; sits on off -25 ms) — author to t_s; snare@144.451 s (step 8, +73 ms vs 1/16; sits on 1/32 -12 ms) — author to t_s; wub@143.375 s (step 2, +25 ms vs 1/16; sits on off +25 ms) — author to t_s; wub@143.607 s (step 4, -86 ms vs 1/16; sits on 1/32 +0 ms) — author to t_s; wub@143.894 s (step 5, +30 ms vs 1/16; sits on off -27 ms) — author to t_s; wub@144.327 s (step 8, -52 ms vs 1/16; sits on off +34 ms) — author to t_s; vocal@143.131 s (step 1, -47 ms vs 1/16; sits on 1/24 +10 ms) — author to t_s; vocal@144.181 s (step 7, -25 ms vs 1/16; sits on off -25 ms) — author to t_s; lead@143.734 s (step 4, +42 ms vs 1/16; sits on off +42 ms) — author to t_s; lead@144.321 s (step 8, -57 ms vs 1/16; sits on off +28 ms) — author to t_s; kick 2nd onset in slot 4 @143.772 s; snare 2nd onset in slot 8 @144.451 s


### build_b

```
bar    t0       lane   0123456789abcdef   LFO
```

```
53     145.749  kick   x.5.5.5.5.5.5.5.  
                snare  x5xx74x6x5xxx5x5
                wub    ................
                vocal  ................
                lead   x.66x...x.x.x.xx
```

```
54     148.492  kick   5.5.5.5.5.5.5.5.  
                snare  86xxx7x7x6xx86x7
                wub    ................
                vocal  ................
                lead   x..xx.7.7...x.7.
```

```
55     151.235  kick   566.666.566.666.  
                snare  x7x7x7x5xxx7xxx5
                wub    ................
                vocal  ................
                lead   x.x.x.x..x7.x77.
```

> lead@151.261 s (step 0, +26 ms vs 1/16; sits on off +26 ms) — author to t_s

```
56     153.978  kick   x67x67x6x676x676  
                snare  xxxxxxxxxxxxxxxx
                wub    ................
                vocal  ................
                lead   67.68.x877.7.353
```


### kill_void_b

```
bar    t0       lane   0123456789abcdef   LFO
```

```
57     156.721  kick   x...............  
                snare  x...............
                wub    ................
                vocal  ................
                lead   47.x....x8..x...
```

> lead@156.807 s (step 1, -85 ms vs 1/16; sits on 1/32 +1 ms) — author to t_s; lead@157.289 s (step 3, +54 ms vs 1/16; sits on 1/24 -3 ms) — author to t_s; lead@158.862 s (step 12, +84 ms vs 1/16; sits on 1/32 -2 ms) — author to t_s


### riser_b

```
bar    t0       lane   0123456789abcdef   LFO
```

```
58     159.464  kick   ............1.4.  
                snare  ........+.7.x.x.
                wub    ................
                vocal  ................
                lead   xx..x...+.....x.
```

> snare@160.772 s (step 8, -63 ms vs 1/16; sits on 1/32 +23 ms) — author to t_s; snare@160.909 s (step 8, +73 ms vs 1/16; sits on 1/32 -12 ms) — author to t_s; lead@159.562 s (step 1, -73 ms vs 1/16; sits on 1/32 +12 ms) — author to t_s; lead@160.909 s (step 8, +73 ms vs 1/16; sits on 1/32 -12 ms) — author to t_s; snare 2nd onset in slot 8 @160.909 s; lead 2nd onset in slot 8 @160.909 s

```
59     162.207  kick   1.3.2.2.1.1.1.2.  
                snare  x.x.x.x.x.x.x.x.
                wub    2.2...1.2.......
                vocal  x.7.xxx...x.x...
                lead   ..6.6..7x.4.4.6.
```

> wub@163.286 s (step 6, +50 ms vs 1/16; sits on off -35 ms) — author to t_s; vocal@162.238 s (step 0, +31 ms vs 1/16; sits on off +31 ms) — author to t_s; lead@163.338 s (step 7, -69 ms vs 1/16; sits on 1/12 -12 ms) — author to t_s

```
60     164.949  kick   111111116.4.5.xx  
                snare  xxxxxxxxx.x.x.xx
                wub    21..............
                vocal  .x8x7xxxx.4.x.x8
                lead   4.4..656+.1.6...
```

> snare@166.394 s (step 8, +73 ms vs 1/16; sits on 1/32 -12 ms) — author to t_s; vocal@165.091 s (step 1, -30 ms vs 1/16; sits on off +27 ms) — author to t_s; vocal@166.296 s (step 8, -25 ms vs 1/16; sits on off -25 ms) — author to t_s; vocal@166.629 s (step 10, -34 ms vs 1/16; sits on off -34 ms) — author to t_s; vocal@167.033 s (step 12, +26 ms vs 1/16; sits on off +26 ms) — author to t_s; vocal@167.381 s (step 14, +32 ms vs 1/16; sits on off +32 ms) — author to t_s; lead@166.261 s (step 8, -60 ms vs 1/16; sits on off +26 ms) — author to t_s; lead@166.394 s (step 8, +73 ms vs 1/16; sits on 1/32 -12 ms) — author to t_s; lead@166.626 s (step 10, -37 ms vs 1/16; sits on off -37 ms) — author to t_s; lead 2nd onset in slot 8 @166.394 s


### drop3

```
bar    t0       lane   0123456789abcdef   LFO
```

```
61     167.692  kick   x.......x.x.....  
                snare  x...x.7.x.x.x.6.
                wub    ................
                vocal  ................
                lead   1...5...x.x.7...
```

> lead@169.123 s (step 8, +59 ms vs 1/16; sits on off -27 ms) — author to t_s

```
62     170.435  kick   x......xx.x.....  
                snare  x.6.x..xx.x.x.7.
                wub    ................
                vocal  ................
                lead   x...6..xx.7.7...
```

> lead@170.493 s (step 0, +57 ms vs 1/16; sits on off -28 ms) — author to t_s; lead@171.677 s (step 7, +42 ms vs 1/16; sits on 1/24 -16 ms) — author to t_s; lead@171.868 s (step 8, +62 ms vs 1/16; sits on 1/32 -24 ms) — author to t_s

```
63     173.178  kick   x.x....xx.......  
                snare  x.x.x..xx.6.x.6.
                wub    ................
                vocal  ......x.........
                lead   x.7.....1...6...
```

```
64     175.921  kick   x.x....xx.x.....  
                snare  x.x.x..xx.x.x...
                wub    ................
                vocal  ..............x.
                lead   x.7.5..x6.x....3
```

> vocal@178.294 s (step 14, -26 ms vs 1/16; sits on off -26 ms) — author to t_s; lead@177.162 s (step 7, +42 ms vs 1/16; sits on 1/24 -16 ms) — author to t_s; lead@178.570 s (step 15, +78 ms vs 1/16; sits on 1/32 -8 ms) — author to t_s

```
65     178.664  kick   x.......x.x.....  
                snare  x...x...x.x.x.5.
                wub    ................
                vocal  6.....7x........
                lead   2......21.7.5.7.
```

> vocal@179.659 s (step 6, -34 ms vs 1/16; sits on off -34 ms) — author to t_s

```
66     181.407  kick   x......xx.x.....  
                snare  x.6.x.5xx.x.x.7.
                wub    ................
                vocal  ................
                lead   5...6..x6.x.7...
```

> lead@182.634 s (step 7, +27 ms vs 1/16; sits on off +27 ms) — author to t_s

```
67     184.149  kick   x......xx.x.....  
                snare  x.6.x.5xx.x.x.5.
                wub    ................
                vocal  .......7........
                lead   xx..4.345.x.5...
```

> snare@185.147 s (step 6, -31 ms vs 1/16; sits on off -31 ms) — author to t_s; vocal@185.385 s (step 7, +36 ms vs 1/16; sits on 1/24 -21 ms) — author to t_s; lead@184.265 s (step 1, -56 ms vs 1/16; sits on 1/24 +1 ms) — author to t_s; lead@185.147 s (step 6, -31 ms vs 1/16; sits on off -31 ms) — author to t_s

```
68     186.892  kick   x.x....x7.......  
                snare  x.x.x.6xx.5.x...
                wub    ................
                vocal  ..............x.
                lead   7.6.6..xx...7.x.
```

> vocal@189.243 s (step 14, -50 ms vs 1/16; sits on off +36 ms) — author to t_s; lead@189.260 s (step 14, -32 ms vs 1/16; sits on off -32 ms) — author to t_s


### outro

```
bar    t0       lane   0123456789abcdef   LFO
```

```
69     189.635  kick   ................  
                snare  ................
                wub    ................
                vocal  ......x.......x.
                lead   x...............
```

> vocal@192.081 s (step 14, +46 ms vs 1/16; sits on off -40 ms) — author to t_s; lead@189.719 s (step 0, +84 ms vs 1/16; sits on 1/32 -2 ms) — author to t_s

```
70     192.378  kick   ................  
                snare  ................
                wub    ................
                vocal  .......x....7...
                lead   .....x........x.
```

> vocal@193.541 s (step 7, -37 ms vs 1/16; sits on 1/12 +20 ms) — author to t_s; lead@193.199 s (step 5, -36 ms vs 1/16; sits on 1/24 +21 ms) — author to t_s; lead@194.708 s (step 14, -70 ms vs 1/16; sits on 1/32 +16 ms) — author to t_s


### outro_tail

```
bar    t0       lane   0123456789abcdef   LFO
```

```
71     195.121  kick   ................  
                snare  ................
                wub    ................
                vocal  ..x..x.x....x...
                lead   ..7....xx.......
```

> vocal@195.509 s (step 2, +45 ms vs 1/16; sits on off -40 ms) — author to t_s; vocal@195.898 s (step 5, -80 ms vs 1/16; sits on 1/32 +6 ms) — author to t_s; vocal@196.296 s (step 7, -25 ms vs 1/16; sits on off -25 ms) — author to t_s; lead@195.544 s (step 2, +80 ms vs 1/16; sits on 1/32 -6 ms) — author to t_s; lead@196.296 s (step 7, -25 ms vs 1/16; sits on off -25 ms) — author to t_s; lead@196.409 s (step 8, -83 ms vs 1/16; sits on 1/32 +2 ms) — author to t_s

```
72     197.864  kick   ................  
                snare  ................
                wub    ................
                vocal  ..x.....x.x...x.
                lead   ..x.....7.......
```

> vocal@199.262 s (step 8, +27 ms vs 1/16; sits on off +27 ms) — author to t_s; vocal@199.544 s (step 10, -34 ms vs 1/16; sits on off -34 ms) — author to t_s; vocal@200.232 s (step 14, -32 ms vs 1/16; sits on off -32 ms) — author to t_s; lead@199.306 s (step 8, +70 ms vs 1/16; sits on 1/32 -15 ms) — author to t_s

```
73     200.607  kick   ................  
                snare  ................
                wub    ................
                vocal  ..x.x...x.......
                lead   .........x......
```

> vocal@200.896 s (step 2, -53 ms vs 1/16; sits on off +32 ms) — author to t_s; vocal@201.250 s (step 4, -42 ms vs 1/16; sits on off -42 ms) — author to t_s; vocal@201.950 s (step 8, -28 ms vs 1/16; sits on off -28 ms) — author to t_s; lead@202.092 s (step 9, -57 ms vs 1/16; sits on 1/24 -0 ms) — author to t_s

```
74     203.349  kick   ................  
                snare  ................
                wub    ................
                vocal  ...7............
                lead   ...x............
```


### tail

```
bar    t0       lane   0123456789abcdef   LFO
```

```
75     206.092  kick   ................  
                snare  .1x.............
                wub    ................
                vocal  ................
                lead   ................
```

> snare@206.289 s (step 1, +25 ms vs 1/16; sits on off +25 ms) — author to t_s; snare@206.501 s (step 2, +66 ms vs 1/16; sits on 1/32 -20 ms) — author to t_s

