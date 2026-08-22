# Levity - Postman · LANE SHEET

**Generated** 2026-08-22T03:52:11 by `tools/transcribe_lanes.py` · **grid** 145.0000 BPM, bar 1.6552 s, 1/16 0.1034 s, downbeat0 1.0369 s (verbatim from the annex, never re-estimated).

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
| **kick** | 190 | 110 | 80 | 0 | 2.58 | 57.9 | 15.6 ms | 19.0 ms | 66 (34.7 %) | 0 (0.0 %) | 437 |
| **snare** | 702 | 393 | 309 | 0 | 2.56 | 56.0 | 2.9 ms | 20.0 ms | 334 (47.6 %) | 0 (0.0 %) | 254 |
| **wub** | 349 | 157 | 192 | 0 | 2.45 | 45.0 | 11.8 ms | 15.1 ms | 102 (29.2 %) | 3 (0.9 %) | 465 |
| **vocal** | 282 | 181 | 101 | 0 | 2.64 | 64.2 | 4.1 ms | 23.3 ms | 134 (47.5 %) | 8 (2.8 %) | 200 |
| **lead** | 361 | 168 | 193 | 0 | 2.46 | 46.5 | 10.8 ms | 16.7 ms | 138 (38.2 %) | 8 (2.2 %) | 497 |

**Where the notes actually sit.** A hit on a 32nd is 42 ms off the 1/16 grid by construction — that is a subdivision, not sloppiness. The `sub` column below is the finest authorable position each onset matches (1/64 is never a candidate: RL-fixture-envelope §3.6). "Truly off-grid" above means off EVERY one of them — those are the hits RL-BRIEF L11 wants authored to `at.t_s`.

| lane | on 1/16 | on 1/12 (8th T) | on 1/24 (16th T) | on 1/32 | off everything | median &#124;res&#124; vs its own subdivision |
|---|---|---|---|---|---|---|
| kick | 101 | 36 | 6 | 47 | 0 | 8.0 ms |
| snare | 324 | 332 | 0 | 46 | 0 | 3.9 ms |
| wub | 160 | 92 | 33 | 61 | 3 | 8.9 ms |
| vocal | 101 | 52 | 32 | 89 | 8 | 8.3 ms |
| lead | 180 | 63 | 14 | 96 | 8 | 7.8 ms |

| lane | role in the lane map (RL-BRIEF L5) | raw detections M1 / M2 / M3 |
|---|---|---|
| kick | T1 aperture stab (RL-BRIEF L5) | 630 / 211 / 127 |
| snare | T3 gate chop | 672 / 820 / 571 |
| wub | T2 size_follow / T1 stab | 615 / 387 / 351 |
| vocal | T6 yflip cut / freeze boundary | 285 / 241 / 524 |
| lead | T4 colour stab / T5 x-step | 524 / 271 / 853 |

## 1.1 What the transcription found that the landmark table does not say

* THE DROPS ARE ON BEAT 4 AND THE LANES MUST SHOW IT. The annex places DROP 1 at 27.1029 s (bar 16 beat 4, -2.9 ms) and DROP 2 at 108.2076 s (bar 65 beat 4, -1.4 ms), each one beat (413.8 ms) ahead of the bar line it announces. In lane-sheet numbering (0-based bars) that is bar 15 step 12 and bar 64 step 12. Any cue authored to a bar line at either fires 414 ms late. The batch songbrain artifact made exactly that mistake at drop 1 (27.5156 s).
* TWO GATE FORMS, AND THEY MEAN DIFFERENT THINGS. The sub is cut at beat 3 (+1/16) of a bar and comes back either on BEAT 4 of the same bar (the SHORT form, 0.349 s, at annex bars 23 / 27 / 31 / 71 / 75 / 87 / 91) or on BEAT 1 of the next (the LONG form, 0.76-0.78 s, at annex bars 33 / 41 / 49 / 83 / 97 / 105 / 109). The short form is a groove device inside a section; the long form marks every phrase turnover. Both are visible as holes in the kick and wub lanes, and the difference between them is the whole rhythmic argument of the track.
* THE INTRO HAS NO SUB FOR 14.3 SECONDS - but unlike Pop Off it is FULLY ANSWERABLE through a room. <150 Hz 20 ms RMS has a median of -39.7 dBFS over 0.00-14.27 s against -10.5 in drop 1, so the kick and wub lanes are empty for the first 8 bars by construction. What is NOT empty is the mid band: the intro carries a sung melody and a light kit at 300-3500 Hz 45-48 dB, and every candidate anchor from 1.0 s onwards confirms through the gate-4/5 room chain with margins of +0.15 to +0.35. The LEAD and VOCAL lanes carry the whole intro.
* THE ONLY DRUM HIT IN THE VERSE IS A CLAP ON BEAT 3. Over annex bars 9-15 the drums stem carries exactly one event per bar - 200-900 Hz +18.8 dB and 2-8 kHz +27.8 dB over a -7 dB floor - and it lands on beat 3 (measured at beat 2.96 +- 0.01). That is the half-time backbeat, and it is the measurement that fixed the bar phase (see bpm.grid_evidence). Expect the snare lane to be one-hit-per-bar in the verse and the kick lane to be empty there.
* PERCUSSION RUNS ON 8ths WITH A LOADED BEAT 4. Folding the drums-stem band peaks onto the 16-step bar over the drops gives kicks at steps 12 and 0 (annex beats 1 and 4 in lane-sheet terms: lane-sheet step 0 IS annex beat 1) and claps at step 8. Steps 4-7 and 9-10 are near-dead in the low band (-3 to -7 dB against +36 at step 12). There is no 2-and-4 accent to hang a look on.
* USE `off16`, NOT `offgrid`. At 145.000 BPM in 4/4 the 1/32 lattice is 51.7 ms, so no onset can be more than 25.9 ms from some authorable subdivision and OFFGRID_MS is 25.0 - the offgrid column is arithmetic, not a finding. The informative column is `off16` (more than 25 ms off the 103.4 ms step).
* TWO SUB RETURNS ARE GENUINELY OFF-GRID AND MUST BE AUTHORED TO t_s: 130.0155 s (annex bar 78 beat 4 + 66 ms, 21.0 ms off the nearest 1/16) and 156.5003 s (annex bar 94 beat 4 + 64 ms, 18.9 ms off). Every other sub edge in the track sits within 18.5 ms of a beat.
* THE TRACK IS 115 BARS PLUS A FADE. The music stops on annex bar 113 (186.4184 s; 20-120 Hz per-bar mean 52.3 -> 8.2 dB) and the last sample above 3e-4 is at 190.0572 s. Bar 116 would land at 191.3839 s, 4.6 ms past the file end.
* THE VERSE HAS NO KICK LANE AT ALL. Over annex bars 9-16 the drums stem's 30-110 Hz band sits at -21 to -7 dB against the kick lane's level gate of 38.1 dB (stem) / 39.4 dB (mix), so the lane is empty by 13.2 s of construction and the first sub at 14.2731 s is answered by the LEAD lane. A kick-driven look will find nothing before 27.5 s.
* THE TWO DROPS PUT THEIR KICK IN DIFFERENT PLACES, AND THE LANES SHOW IT. At DROP 1 the sub anticipates on annex bar 16 beat 4 (wub 27.0919 s, -11 ms) while the KICK lands on bar 17's downbeat (kick 27.5127 s, -7 ms, step_db +81.5) - 410 ms apart. At DROP 2 both land on bar 65 beat 4 (kick 108.1934 s step_db +83.8, wub 108.2979 s) and the bar-66 downbeat carries only a crash (snare lane 108.620 s, 30.1 dB). Independently of the drum-profile argument in the annex, that is the bar phase confirming itself: a kick with the biggest step in the file landing exactly on a downbeat at drop 1.

**Gates the annex overruled.** A `dominance_relax` window is a place where a VERIFIED annex landmark proves a voice that the vocal lane's mix-relative dominance gate is structurally unable to see. Inside one, only the stem methods (M2/M3) are unlocked — M1 reads the raw mix and would transcribe whatever else is loud there — so such an onset can never be `high`, and it is flagged `relaxed` in the annex.

| window | dominance | why |
|---|---|---|
| 167.300–169.500 s | -35 dB | annex speech phrase 165.715-169.421 s: the outro's last long note. Measured here, the vocals stem's 300-3500 Hz band level holds 13-25 dB (against a p98-32 gate of 7.4 dB) and sits +24 to +38 dB above the mix IN THAT BAND across 167.4-169.2 s, and pyin finds 141 voiced frames with a median f0 of 336.8 Hz over 167.4-169.6 s. What falls away is the BROADBAND 150 ms dominance the lane's gate measures (-15 to -32 dB), because the note is a quiet sustained tail under a loud outro groove. The gate is structurally blind to a held note; the annex, measured band-limited and with an f0 tracker, is not. |

## 2. Landmark cross-checks (the annex wins, always)

| check | result | detail |
|---|---|---|
| impact 14.273 s answered (+-40 ms) | PASS | lead at 14.292 s (+19 ms) |
| impact 27.103 s answered (+-30 ms) | PASS | wub at 27.092 s (-11 ms) |
| impact 67.242 s answered (+-30 ms) | PASS | snare at 67.239 s (-3 ms) |
| impact 108.208 s answered (+-30 ms) | PASS | snare at 108.205 s (-3 ms) |
| impact 134.661 s answered (+-40 ms) | PASS | kick at 134.684 s (+23 ms) |
| impact 159.933 s answered (+-30 ms) | PASS | snare at 159.927 s (-5 ms) |
| impact 179.794 s answered (+-30 ms) | PASS | lead at 179.789 s (-5 ms) |
| pickup 0.197 s present | PASS | vocal at 0.195 s (-3 ms) |
| the track carries no sub at all before annex bar 9 -- wub empty over 0.010-14.073 s | PASS | clear |
| 1-beat sub starve into DROP 1 (annex bar 16 beats 3-4) -- kick/wub empty over 26.684-26.983 s | PASS | clear; in the 120 ms attack-lead allowance (the returning event's own rise): [('wub', 27.092, 11)] |
| the 4-bar sub gate, annex bar 23 -- kick/wub empty over 38.353-38.571 s | PASS | clear; in the 120 ms attack-lead allowance (the returning event's own rise): [('kick', 38.676, 15)] |
| the 4-bar sub gate, annex bar 27 -- kick/wub empty over 44.973-45.192 s | PASS | clear; in the 120 ms attack-lead allowance (the returning event's own rise): [('kick', 45.296, 15)] |
| the 4-bar sub gate, annex bar 31 -- kick/wub empty over 51.593-51.787 s | PASS | clear |
| the LONG gate across the bar-33 phrase line -- kick/wub empty over 53.249-53.881 s | PASS | clear; in the 120 ms attack-lead allowance (the returning event's own rise): [('kick', 53.995, 6)] |
| the LONG gate into DROP 1B (annex bar 41) -- kick/wub empty over 66.479-67.122 s | PASS | clear |
| the LONG gate into breakdown 2 (annex bar 49) -- kick/wub empty over 79.719-80.373 s | PASS | clear |
| THE VOID - five beats with no sub, into DROP 2 -- kick/wub empty over 106.139-108.088 s | PASS | clear; in the 120 ms attack-lead allowance (the returning event's own rise): [('kick', 108.193, 14)] |
| the 4-bar sub gate, annex bar 71 -- kick/wub empty over 117.802-118.019 s | PASS | clear; in the 120 ms attack-lead allowance (the returning event's own rise): [('kick', 118.129, 10)] |
| the 4-bar sub gate, annex bar 75 -- kick/wub empty over 124.422-124.639 s | PASS | clear; in the 120 ms attack-lead allowance (the returning event's own rise): [('kick', 124.749, 10)] |
| the KILL BAR (annex bar 81) - 1.222 s, floor -53.0 dBFS -- kick/wub empty over 133.477-134.541 s | PASS | clear |
| the 4-bar sub gate, annex bar 87 -- kick/wub empty over 144.282-144.493 s | PASS | clear |
| the 4-bar sub gate, annex bar 91 -- kick/wub empty over 150.902-151.122 s | PASS | clear; in the 120 ms attack-lead allowance (the returning event's own rise): [('kick', 151.226, 17)] |
| the LONG gate across the bar-105 phrase line -- kick/wub empty over 172.408-173.053 s | PASS | clear; in the 120 ms attack-lead allowance (the returning event's own rise): [('kick', 173.157, 16)] |
| the LONG gate into the last re-entry (annex bar 109) -- kick/wub empty over 179.033-179.674 s | PASS | clear; in the 120 ms attack-lead allowance (the returning event's own rise): [('kick', 179.778, 16)] |
| nothing below 150 Hz survives the last hit -- kick/wub empty over 185.653-191.379 s | PASS | clear |
| vocal lane carries the vocal pickup that opens the file, two beats before bar 1 (0.189-2.598 s) | PASS | 7 onset(s), first 0.195 s (high), last 2.116 s |
| vocal lane carries intro phrase 2 (3.219-9.218 s) | PASS | 13 onset(s), first 3.512 s (high), last 8.089 s |
| vocal lane carries the hook inside DROP 1 (30.099-35.039 s) | PASS | 3 onset(s), first 30.511 s (med), last 34.305 s |
| vocal lane carries DROP 1 phrase 3 (43.102-48.640 s) | PASS | 7 onset(s), first 43.665 s (med), last 47.859 s |
| vocal lane carries the DROP 2 vocal (109.584-114.744 s) | PASS | 5 onset(s), first 109.970 s (high), last 113.958 s |
| vocal lane carries DROP 2B phrase 1 (136.046-141.099 s) | PASS | 6 onset(s), first 136.060 s (med), last 140.492 s |
| vocal lane carries the longest continuous vocal of the second half (12.9 s) (149.069-161.971 s) | PASS | 18 onset(s), first 149.595 s (high), last 159.930 s |
| vocal lane carries the outro vocal over the decay (185.588-188.003 s) | PASS | 5 onset(s), first 186.018 s (high), last 187.722 s |
| the first sub in the track (annex bar 9) - a swell, answered by the lead lane, not by a low-band transient -- any of kick/wub/lead fires in 14.273-14.573 s | PASS | lead at 14.292 s |
| DROP 1 - the sub returns on annex bar 16 BEAT 4 -- any of kick/wub fires in 27.103-27.403 s | PASS | wub at 27.402 s |
| DROP 1B, on the annex bar-41 downbeat -- any of kick/wub fires in 67.242-67.542 s | PASS | kick at 67.262 s |
| DROP 2 - the largest band step in the file -- any of kick/wub fires in 108.208-108.508 s | PASS | wub at 108.298 s |
| the kill return (annex bar 81 beat 4) -- any of kick/wub fires in 134.661-134.962 s | PASS | kick at 134.684 s |
| the OUTRO entry (annex bar 97) -- any of kick/wub fires in 159.933-160.232 s | PASS | kick at 159.951 s |
| the last big re-entry (annex bar 109) -- any of kick/wub fires in 179.794-180.094 s | PASS | wub at 179.870 s |
| the last hit -- any of kick/wub/snare fires in 185.325-185.650 s | PASS | kick at 185.435 s |
| drop 2 - the largest band step in the file (108.208 s) is the largest kick+wub agreement in the file, measured as the annex measures it (2 s step) | PASS | 2 s STEP (the annex's own scale): rank 1 of 133 pairs, top 5 [(142.9, 108.193), (109.5, 134.684), (99.8, 109.293), (96.1, 179.778), (90.8, 181.02)] || 500 ms step: rank 2, top 5 [(151.8, 179.778), (150.6, 108.193), (145.4, 134.684), (133.0, 173.157), (124.5, 144.628)] || absolute PEAK: rank 35, top 5 [(104.5, 43.285), (104.4, 122.691), (103.0, 70.159), (102.7, 75.125), (101.6, 149.171)] |
| every verified speech landmark is covered by a measured vocal-dominant phrase | PASS | all 42 covered by 30 phrases (135.5 s of vocal-dominant audio); 1 of them ANNEX-ASSERTED, not independently measured (dominance_relax): [(165.703, 169.451)] |
| measured phrase edges land on the annex's speech_start / speech_end landmarks | PASS | worst edge error 1.222 s; [('speech_start', 0.189, 0.061), ('speech_end', 2.598, 0.14), ('speech_start', 3.219, 0.041), ('speech_end', 9.218, 0.165), ('speech_start', 9.7, 0.006), ('speech_end', 28.398, 0.221), ('speech_start', 30.099, 0.093), ('speech_end', 35.039, 0.154), ('speech_start', 36.754, 0.119), ('speech_end', 41.79, 0.273), ('speech_start', 43.102, 0.316), ('speech_end', 48.64, 0.459), ('speech_start', 49.215, 0.371), ('speech_end', 82.254, 0.409), ('speech_start', 82.663, 0.0), ('speech_end', 88.66, 0.439), ('speech_start', 89.156, 0.038), ('speech_end', 108.292, 0.142), ('speech_start', 109.584, 0.136), ('speech_end', 114.744, 0.432), ('speech_start', 116.21, 0.16), ('speech_end', 119.031, 0.505), ('speech_start', 119.49, 0.046), ('speech_end', 121.101, 0.186), ('speech_start', 122.558, 0.566), ('speech_end', 132.267, 0.256), ('speech_start', 132.592, 0.267), ('speech_end', 134.673, 0.273), ('speech_start', 136.046, 0.012), ('speech_end', 141.099, 0.282), ('speech_start', 142.472, 0.357), ('speech_end', 147.949, 0.531), ('speech_start', 149.069, 0.276), ('speech_end', 161.971, 1.222), ('speech_start', 165.715, 0.012), ('speech_end', 169.421, 0.03), ('speech_start', 172.301, 0.064), ('speech_end', 174.983, 1.147), ('speech_start', 178.965, 0.0), ('speech_end', 181.676, 1.06), ('speech_start', 185.588, 0.018), ('speech_end', 188.003, 0.032)] |
| kick lane's busiest drop slots are the beats | PASS | modal slot 12; top 4 slots [12, 8, 0, 7]; on-beat share 59 % |
| snare lane's busiest drop slots are the beats | PASS | modal slot 8; top 4 slots [8, 12, 0, 4]; on-beat share 47 % |

## 3. Coverage and density per section (what L4 is priced against)

| section | t0 | bars | onsets | onsets/bar | beats touched | kick/bar | snare/bar | wub/bar | vocal/bar | lead/bar | mean agree |
|---|---|---|---|---|---|---|---|---|---|---|---|
| intro | 0.000 | 8.6 | 39 | 4.52 | 62.9 % | 0.00 | 0.00 | 0.00 | 3.71 | 0.81 | 2.75 |
| verse | 14.278 | 7.8 | 53 | 6.84 | 71.9 % | 0.00 | 0.90 | 1.55 | 3.48 | 0.90 | 2.59 |
| drop1 | 27.103 | 16.2 | 294 | 18.09 | 98.5 % | 3.02 | 6.21 | 3.02 | 1.72 | 4.12 | 2.47 |
| breakdown1 | 54.002 | 8.0 | 181 | 22.63 | 97.0 % | 0.38 | 11.13 | 4.13 | 3.38 | 3.63 | 2.59 |
| drop1b | 67.244 | 8.0 | 190 | 23.75 | 97.0 % | 2.25 | 10.50 | 5.00 | 2.87 | 3.12 | 2.51 |
| breakdown2 | 80.485 | 8.0 | 75 | 9.37 | 81.8 % | 0.75 | 1.00 | 1.75 | 4.25 | 1.62 | 2.40 |
| build | 93.726 | 7.5 | 135 | 17.98 | 93.8 % | 1.07 | 6.92 | 2.13 | 4.26 | 3.60 | 2.37 |
| void | 106.156 | 1.2 | 6 | 4.84 | 80.0 % | 0.81 | 0.81 | 0.00 | 2.42 | 0.81 | 2.50 |
| drop2 | 108.208 | 15.2 | 275 | 18.03 | 96.8 % | 2.29 | 5.90 | 4.33 | 1.57 | 3.93 | 2.46 |
| kill | 133.450 | 0.7 | 5 | 6.83 | 50.0 % | 0.00 | 0.00 | 0.00 | 4.10 | 2.73 | 2.58 |
| drop2b | 134.661 | 15.3 | 274 | 17.95 | 96.8 % | 2.75 | 6.62 | 3.21 | 1.96 | 3.41 | 2.48 |
| outro | 159.933 | 16.0 | 354 | 22.12 | 98.5 % | 1.75 | 10.56 | 4.37 | 1.00 | 4.44 | 2.57 |
| tail | 186.416 | 3.0 | 3 | 1.00 | 23.1 % | 0.00 | 0.00 | 0.00 | 1.00 | 0.00 | 2.67 |

### 3.1 wub LFO rate segments (RL-BRIEF L7e — the size lane must follow these)

| bars | t0 | t1 | rate | onsets | confidence |
|---|---|---|---|---|---|
| 16–18 | 27.520 | 32.485 | **1/4** | 9 | high |
| 20–21 | 34.140 | 37.451 | **1/4** | 9 | med |
| 24–25 | 40.761 | 44.071 | **1/4** | 8 | med |
| 28–28 | 47.382 | 49.037 | **1/4** | 5 | high |
| 32–38 | 54.002 | 65.588 | **1/4** | 30 | high |
| 40–46 | 67.244 | 78.830 | **1/4** | 37 | med |
| 51–51 | 85.451 | 87.106 | **1/4** | 1 | low |
| 65–69 | 108.623 | 116.899 | **1/4** | 25 | med |
| 71–73 | 118.554 | 123.519 | **1/4** | 13 | med |
| 76–79 | 126.830 | 133.450 | **1/4** | 20 | low |
| 82–82 | 136.761 | 138.416 | **1/4** | 2 | high |
| 84–85 | 140.071 | 143.381 | **1/4** | 9 | med |
| 88–89 | 146.692 | 150.002 | **1/4** | 9 | med |
| 92–92 | 153.312 | 154.968 | **1/4** | 5 | high |
| 94–94 | 156.623 | 158.278 | **1/4** | 4 | high |
| 96–102 | 159.933 | 171.519 | **1/4** | 37 | low |
| 104–106 | 173.174 | 178.140 | **1/4** | 12 | high |
| 108–110 | 179.795 | 184.761 | **1/4** | 14 | med |

## 4. The groove map — where the notes actually sit

Median residual (raw − 1/16 step) per 16th slot, drops only. Slot 0/4/8/12 are the beats. A large residual on an off-slot is the track's own feel, not detector noise: this drop leans on 8th triplets (the 1/12 column in §1) and the odd slots pull tens of milliseconds. **Author a tick on one of those slots to `t_s`, not to the step.**

| lane | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 | 14 | 15 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| kick | +17<br>n=25 | +20<br>n=1 | · | +31<br>n=1 | · | -16<br>n=1 | +45<br>n=5 | -46<br>n=21 | +1<br>n=27 | +23<br>n=7 | +11<br>n=2 | +7<br>n=5 | -1<br>n=33 | -4<br>n=4 | +16<br>n=3 | -30<br>n=9 |
| snare | -7<br>n=43 | +31<br>n=27 | +35<br>n=10 | -37<br>n=21 | -4<br>n=35 | +25<br>n=29 | +40<br>n=4 | -40<br>n=15 | +2<br>n=53 | · | -17<br>n=8 | -36<br>n=21 | -5<br>n=45 | +30<br>n=33 | +32<br>n=5 | -37<br>n=27 |
| wub | +7<br>n=16 | -11<br>n=25 | -3<br>n=2 | -24<br>n=3 | +8<br>n=21 | +14<br>n=5 | +49<br>n=5 | -29<br>n=5 | +4<br>n=26 | +14<br>n=29 | +1<br>n=2 | -32<br>n=9 | +11<br>n=19 | -21<br>n=25 | +3<br>n=6 | -13<br>n=6 |
| vocal | -4<br>n=11 | -17<br>n=6 | -31<br>n=4 | -47<br>n=3 | +21<br>n=7 | -45<br>n=11 | · | -39<br>n=1 | -3<br>n=8 | +22<br>n=5 | +16<br>n=2 | +10<br>n=2 | +8<br>n=18 | +11<br>n=10 | +34<br>n=7 | -36<br>n=10 |
| lead | -4<br>n=19 | -14<br>n=19 | +31<br>n=7 | -4<br>n=2 | +25<br>n=19 | -35<br>n=9 | -41<br>n=7 | -38<br>n=3 | +4<br>n=32 | +10<br>n=7 | -30<br>n=15 | -34<br>n=5 | -5<br>n=18 | -12<br>n=28 | +31<br>n=3 | -17<br>n=11 |

## 5. The bars

Bars are numbered from the annex's downbeat0. `LFO` is the wub rate in force for that bar.


### intro

```
bar    t0       lane   0123456789abcdef   LFO
```

```
0      1.037    kick   ................  
                snare  ................
                wub    ................
                vocal  x....x...77.....
                lead   x...............
```

> vocal@1.071 s (step 0, +34 ms vs 1/16; sits on 1/32 -18 ms) — author to t_s; vocal@1.512 s (step 5, -42 ms vs 1/16; sits on 1/24 -7 ms) — author to t_s; vocal@1.994 s (step 9, +26 ms vs 1/16; sits on 1/12 -8 ms) — author to t_s; vocal@2.116 s (step 10, +44 ms vs 1/16; sits on 1/32 -7 ms) — author to t_s

```
1      2.692    kick   ................  
                snare  ................
                wub    ................
                vocal  .....5..x...x...
                lead   ................
```

> vocal@3.974 s (step 12, +40 ms vs 1/16; sits on 1/32 -12 ms) — author to t_s

```
2      4.347    kick   ................  
                snare  ................
                wub    ................
                vocal  x...x....x..x...
                lead   7...........x...
```

```
3      6.002    kick   ................  
                snare  ................
                wub    ................
                vocal  ....6x..x.x.x..7
                lead   .1.............1
```

> vocal@6.368 s (step 4, -48 ms vs 1/16; sits on 1/32 +4 ms) — author to t_s; vocal@6.554 s (step 5, +34 ms vs 1/16; sits on 1/12 -0 ms) — author to t_s; vocal@6.803 s (step 8, -27 ms vs 1/16; sits on off +25 ms) — author to t_s; vocal@7.004 s (step 10, -33 ms vs 1/16; sits on 1/32 +19 ms) — author to t_s; vocal@7.581 s (step 15, +27 ms vs 1/16; sits on 1/24 -7 ms) — author to t_s

```
4      7.658    kick   ................  
                snare  ................
                wub    ................
                vocal  ....x...........
                lead   ................
```

```
5      9.313    kick   ................  
                snare  ................
                wub    ................
                vocal  ........x.x....x
                lead   ................
```

> vocal@10.167 s (step 8, +27 ms vs 1/16; sits on 1/32 -25 ms) — author to t_s; vocal@10.815 s (step 15, -50 ms vs 1/16; sits on 1/32 +2 ms) — author to t_s

```
6      10.968   kick   ................  
                snare  ................
                wub    ................
                vocal  ....x.......6...
                lead   8...........7...
```

```
7      12.623   kick   ................  
                snare  ................
                wub    ................
                vocal  ....6..7x.x.x.x.
                lead   ................
```

> vocal@13.386 s (step 7, +39 ms vs 1/16; sits on 1/24 +5 ms) — author to t_s; vocal@13.499 s (step 8, +49 ms vs 1/16; sits on 1/32 -3 ms) — author to t_s; vocal@13.816 s (step 12, -48 ms vs 1/16; sits on 1/32 +3 ms) — author to t_s


### verse

```
bar    t0       lane   0123456789abcdef   LFO
```

```
8      14.278   kick   ................  
                snare  ........7.......
                wub    .....3..........
                vocal  x...............
                lead   7...............
```

```
9      15.933   kick   ................  
                snare  ........5.......
                wub    ............2...
                vocal  ....5..5..x.x.x.
                lead   ................
```

> snare@16.727 s (step 8, -34 ms vs 1/16; sits on 1/32 +18 ms) — author to t_s; vocal@16.312 s (step 4, -35 ms vs 1/16; sits on 1/32 +16 ms) — author to t_s; vocal@16.620 s (step 7, -38 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; vocal@17.006 s (step 10, +38 ms vs 1/16; sits on 1/32 -14 ms) — author to t_s

```
10     17.589   kick   ................  
                snare  ........7.......
                wub    .............1..
                vocal  x....x..7...7...
                lead   7...........6...
```

> snare@18.387 s (step 8, -29 ms vs 1/16; sits on 1/32 +23 ms) — author to t_s; wub@18.884 s (step 13, -50 ms vs 1/16; sits on 1/32 +2 ms) — author to t_s; vocal@18.390 s (step 8, -26 ms vs 1/16; sits on off +26 ms) — author to t_s; vocal@18.881 s (step 12, +51 ms vs 1/16; sits on 1/32 -1 ms) — author to t_s

```
11     19.244   kick   ................  
                snare  ........5.......
                wub    ................
                vocal  ........8...x.x.
                lead   ................
```

> vocal@20.030 s (step 8, -41 ms vs 1/16; sits on 1/32 +10 ms) — author to t_s; vocal@20.730 s (step 14, +38 ms vs 1/16; sits on 1/32 -14 ms) — author to t_s

```
12     20.899   kick   ................  
                snare  ........7.......
                wub    2...2.........1.
                vocal  x....x......6.x.
                lead   7...............
```

> snare@21.699 s (step 8, -28 ms vs 1/16; sits on 1/32 +24 ms) — author to t_s; wub@21.348 s (step 4, +35 ms vs 1/16; sits on 1/32 -17 ms) — author to t_s; vocal@21.374 s (step 5, -42 ms vs 1/16; sits on 1/24 -8 ms) — author to t_s; vocal@22.306 s (step 14, -42 ms vs 1/16; sits on 1/32 +10 ms) — author to t_s

```
13     22.554   kick   ................  
                snare  ........5.......
                wub    .......2...2.3..
                vocal  .6......x...x.x.
                lead   .1..............
```

> wub@23.655 s (step 11, -37 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; wub@23.934 s (step 13, +35 ms vs 1/16; sits on 1/12 +1 ms) — author to t_s; vocal@23.342 s (step 8, -40 ms vs 1/16; sits on 1/32 +12 ms) — author to t_s; lead@22.692 s (step 1, +34 ms vs 1/16; sits on 1/12 -0 ms) — author to t_s

```
14     24.209   kick   ................  
                snare  ........7.......
                wub    ...........1.1..
                vocal  x...x...xx..x...
                lead   x...........8...
```

> wub@25.298 s (step 11, -49 ms vs 1/16; sits on 1/32 +3 ms) — author to t_s; wub@25.504 s (step 13, -50 ms vs 1/16; sits on 1/32 +2 ms) — author to t_s; vocal@24.175 s (step 0, -34 ms vs 1/16; sits on 1/32 +17 ms) — author to t_s; vocal@25.011 s (step 8, -26 ms vs 1/16; sits on off +26 ms) — author to t_s; vocal@25.490 s (step 12, +39 ms vs 1/16; sits on 1/32 -13 ms) — author to t_s; lead@24.175 s (step 0, -34 ms vs 1/16; sits on 1/32 +17 ms) — author to t_s

```
15     25.864   kick   ................  
                snare  ................
                wub    ............1..x
                vocal  ........x...x...
                lead   ................
```


### drop1

```
bar    t0       lane   0123456789abcdef   LFO
```

```
16     27.520   kick   x...........x...  1/4
                snare  x.......x...x..4
                wub    2...x...2x.x.7..
                vocal  ..x..x..........
                lead   ..6..6....3..x..
```

> snare@29.025 s (step 15, -46 ms vs 1/16; sits on 1/32 +5 ms) — author to t_s; wub@28.610 s (step 11, -48 ms vs 1/16; sits on 1/32 +4 ms) — author to t_s; vocal@27.701 s (step 2, -25 ms vs 1/16; sits on off -25 ms) — author to t_s; vocal@27.992 s (step 5, -45 ms vs 1/16; sits on 1/32 +7 ms) — author to t_s; lead@27.681 s (step 2, -45 ms vs 1/16; sits on 1/32 +6 ms) — author to t_s

```
17     29.175   kick   .......x1.......  1/4
                snare  444.43..x...4..1
                wub    .........5..x...
                vocal  .............x..
                lead   ....x.x.x.3..56.
```

> kick@29.852 s (step 7, -47 ms vs 1/16; sits on 1/32 +5 ms) — author to t_s; kick@30.052 s (step 8, +50 ms vs 1/16; sits on 1/32 -2 ms) — author to t_s; snare@29.428 s (step 2, +47 ms vs 1/16; sits on 1/32 -5 ms) — author to t_s; snare@30.691 s (step 15, -36 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s; wub@30.073 s (step 9, -33 ms vs 1/16; sits on 1/24 +1 ms) — author to t_s; lead@29.547 s (step 4, -41 ms vs 1/16; sits on 1/32 +11 ms) — author to t_s; lead@29.753 s (step 6, -42 ms vs 1/16; sits on 1/32 +10 ms) — author to t_s; lead@29.959 s (step 8, -43 ms vs 1/16; sits on 1/32 +9 ms) — author to t_s; lead@30.174 s (step 10, -35 ms vs 1/16; sits on 1/32 +17 ms) — author to t_s; lead@30.665 s (step 14, +42 ms vs 1/16; sits on 1/32 -10 ms) — author to t_s

```
18     30.830   kick   x......71...x...  1/4
                snare  x42.44..x..3x4.4
                wub    .5.......7......
                vocal  x...............
                lead   .x........4.2...
```

> kick@31.504 s (step 7, -50 ms vs 1/16; sits on 1/32 +1 ms) — author to t_s; kick@31.707 s (step 8, +49 ms vs 1/16; sits on 1/32 -2 ms) — author to t_s; snare@31.083 s (step 2, +46 ms vs 1/16; sits on 1/32 -6 ms) — author to t_s; snare@31.927 s (step 11, -40 ms vs 1/16; sits on 1/12 -6 ms) — author to t_s; snare@32.206 s (step 13, +31 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; snare@32.331 s (step 15, -51 ms vs 1/16; sits on 1/32 +1 ms) — author to t_s; wub@30.961 s (step 1, +28 ms vs 1/16; sits on 1/12 -7 ms) — author to t_s; vocal@30.801 s (step 0, -29 ms vs 1/16; sits on 1/32 +23 ms) — author to t_s; lead@31.907 s (step 10, +43 ms vs 1/16; sits on 1/32 -9 ms) — author to t_s

```
19     32.485   kick   ........x5.5.x..  
                snare  5...55.4x......x
                wub    ................
                vocal  ................
                lead   ..x.x.x.x....1.x
```

> kick@33.457 s (step 9, +41 ms vs 1/16; sits on 1/12 +6 ms) — author to t_s; snare@33.036 s (step 5, +34 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s; snare@33.175 s (step 7, -34 ms vs 1/16; sits on 1/12 +1 ms) — author to t_s; lead@32.723 s (step 2, +31 ms vs 1/16; sits on 1/32 -21 ms) — author to t_s; lead@32.929 s (step 4, +30 ms vs 1/16; sits on 1/32 -22 ms) — author to t_s; lead@33.065 s (step 6, -41 ms vs 1/16; sits on 1/32 +11 ms) — author to t_s; lead@33.274 s (step 8, -38 ms vs 1/16; sits on 1/32 +13 ms) — author to t_s; lead@33.785 s (step 13, -45 ms vs 1/16; sits on 1/32 +7 ms) — author to t_s

```
20     34.140   kick   x.......1...x...  1/4
                snare  x.......x.x.x...
                wub    5x..x...3x.x.7..
                vocal  ..x.............
                lead   1..........3.x..
```

> kick@35.016 s (step 8, +48 ms vs 1/16; sits on 1/32 -4 ms) — author to t_s; wub@34.113 s (step 0, -27 ms vs 1/16; sits on 1/32 +24 ms) — author to t_s; wub@35.228 s (step 11, -51 ms vs 1/16; sits on 1/32 +1 ms) — author to t_s; vocal@34.305 s (step 2, -42 ms vs 1/16; sits on 1/32 +9 ms) — author to t_s; lead@35.228 s (step 11, -51 ms vs 1/16; sits on 1/32 +1 ms) — author to t_s

```
21     35.795   kick   .......x1.......  1/4
                snare  54.444..x...44.3
                wub    ........1x..x...
                vocal  ...............x
                lead   ........x....67.
```

> kick@36.476 s (step 7, -44 ms vs 1/16; sits on 1/32 +8 ms) — author to t_s; kick@36.670 s (step 8, +47 ms vs 1/16; sits on 1/32 -5 ms) — author to t_s; snare@36.055 s (step 3, -51 ms vs 1/16; sits on 1/32 +1 ms) — author to t_s; snare@37.312 s (step 15, -36 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s; vocal@37.300 s (step 15, -47 ms vs 1/16; sits on 1/32 +5 ms) — author to t_s; lead@36.580 s (step 8, -43 ms vs 1/16; sits on 1/32 +9 ms) — author to t_s

```
22     37.451   kick   x.......1...7...  
                snare  x4.43...x....4..
                wub    .4......5....4..
                vocal  ................
                lead   .6......1...67..
```

> snare@37.584 s (step 1, +30 ms vs 1/16; sits on 1/12 -4 ms) — author to t_s; snare@37.724 s (step 3, -37 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; wub@37.518 s (step 1, -36 ms vs 1/16; sits on 1/24 -2 ms) — author to t_s; lead@38.653 s (step 12, -40 ms vs 1/16; sits on 1/32 +12 ms) — author to t_s

```
23     39.106   kick   .......x.x..x.7.  
                snare  5...4...x...1...
                wub    .......5.16..1.2
                vocal  ..x.........x..7
                lead   x..x....x......x
```

> kick@40.307 s (step 12, -40 ms vs 1/16; sits on 1/32 +12 ms) — author to t_s; snare@39.068 s (step 0, -38 ms vs 1/16; sits on 1/32 +14 ms) — author to t_s; wub@39.779 s (step 7, -51 ms vs 1/16; sits on 1/32 +0 ms) — author to t_s; wub@40.168 s (step 10, +27 ms vs 1/16; sits on 1/32 -24 ms) — author to t_s; wub@40.400 s (step 13, -51 ms vs 1/16; sits on 1/32 +1 ms) — author to t_s; vocal@39.277 s (step 2, -36 ms vs 1/16; sits on 1/32 +16 ms) — author to t_s; lead@39.071 s (step 0, -35 ms vs 1/16; sits on 1/32 +16 ms) — author to t_s; lead@39.886 s (step 8, -47 ms vs 1/16; sits on 1/32 +4 ms) — author to t_s

```
24     40.761   kick   1.....7.1...x...  1/4
                snare  x...4.x.x..4x...
                wub    .4..4.6..x.x.6..
                vocal  .x...x..........
                lead   .6..6.5...2..x..
```

> kick@40.719 s (step 0, -42 ms vs 1/16; sits on 1/32 +10 ms) — author to t_s; kick@41.422 s (step 6, +40 ms vs 1/16; sits on 1/32 -12 ms) — author to t_s; kick@41.636 s (step 8, +48 ms vs 1/16; sits on 1/32 -4 ms) — author to t_s; snare@41.430 s (step 6, +49 ms vs 1/16; sits on 1/32 -3 ms) — author to t_s; wub@40.890 s (step 1, +26 ms vs 1/16; sits on 1/12 -8 ms) — author to t_s; wub@41.433 s (step 6, +52 ms vs 1/16; sits on 1/32 -0 ms) — author to t_s; wub@41.854 s (step 11, -45 ms vs 1/16; sits on 1/32 +7 ms) — author to t_s; wub@42.072 s (step 13, -34 ms vs 1/16; sits on 1/24 +0 ms) — author to t_s; vocal@41.227 s (step 5, -51 ms vs 1/16; sits on 1/32 +1 ms) — author to t_s; lead@41.224 s (step 4, +49 ms vs 1/16; sits on 1/32 -2 ms) — author to t_s; lead@41.433 s (step 6, +52 ms vs 1/16; sits on 1/32 -0 ms) — author to t_s

```
25     42.416   kick   ........x.......  1/4
                snare  544.54.5x..452..
                wub    .........x..x...
                vocal  ............x.x.
                lead   ..x.x.x.6....7..
```

> kick@43.285 s (step 8, +41 ms vs 1/16; sits on 1/32 -10 ms) — author to t_s; snare@42.670 s (step 2, +47 ms vs 1/16; sits on 1/32 -5 ms) — author to t_s; snare@43.102 s (step 7, -38 ms vs 1/16; sits on 1/12 -4 ms) — author to t_s; snare@43.517 s (step 11, -37 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@43.799 s (step 13, +38 ms vs 1/16; sits on 1/12 +3 ms) — author to t_s; lead@42.583 s (step 2, -40 ms vs 1/16; sits on 1/32 +11 ms) — author to t_s; lead@42.789 s (step 4, -41 ms vs 1/16; sits on 1/32 +10 ms) — author to t_s; lead@43.067 s (step 6, +30 ms vs 1/16; sits on 1/32 -21 ms) — author to t_s; lead@43.801 s (step 13, +41 ms vs 1/16; sits on 1/12 +6 ms) — author to t_s

```
26     44.071   kick   6......x....7...  
                snare  x4.251..x....3.4
                wub    .6.82...........
                vocal  x....x..........
                lead   .6...x..1..6.7..
```

> kick@44.757 s (step 7, -39 ms vs 1/16; sits on 1/12 -4 ms) — author to t_s; snare@44.341 s (step 3, -40 ms vs 1/16; sits on 1/12 -6 ms) — author to t_s; snare@45.578 s (step 15, -45 ms vs 1/16; sits on 1/32 +7 ms) — author to t_s; wub@44.135 s (step 1, -39 ms vs 1/16; sits on 1/24 -5 ms) — author to t_s; wub@44.344 s (step 3, -37 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; vocal@44.539 s (step 5, -50 ms vs 1/16; sits on 1/32 +2 ms) — author to t_s; lead@44.539 s (step 5, -50 ms vs 1/16; sits on 1/32 +2 ms) — author to t_s

```
27     45.726   kick   ........12.x.x.8  
                snare  ....4...x...54..
                wub    .3..............
                vocal  ............x.x.
                lead   x...x.8.x.......
```

> kick@47.247 s (step 15, -31 ms vs 1/16; sits on 1/12 +3 ms) — author to t_s; wub@45.877 s (step 1, +47 ms vs 1/16; sits on 1/32 -5 ms) — author to t_s; vocal@47.209 s (step 14, +34 ms vs 1/16; sits on 1/32 -17 ms) — author to t_s; lead@45.685 s (step 0, -41 ms vs 1/16; sits on 1/32 +11 ms) — author to t_s; lead@46.170 s (step 4, +30 ms vs 1/16; sits on 1/32 -22 ms) — author to t_s; lead@46.306 s (step 6, -41 ms vs 1/16; sits on 1/32 +11 ms) — author to t_s; lead@46.513 s (step 8, -42 ms vs 1/16; sits on 1/32 +10 ms) — author to t_s

```
28     47.382   kick   x....1..1...x...  1/4
                snare  x3.4.3..x.7.x...
                wub    .5..x...1x...5..
                vocal  .....x..........
                lead   .4...6....x..x.x
```

> kick@48.257 s (step 8, +48 ms vs 1/16; sits on 1/32 -4 ms) — author to t_s; snare@47.517 s (step 1, +32 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; snare@47.656 s (step 3, -36 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s; snare@47.935 s (step 5, +36 ms vs 1/16; sits on 1/12 +1 ms) — author to t_s; wub@47.435 s (step 1, -50 ms vs 1/16; sits on 1/32 +2 ms) — author to t_s; wub@48.245 s (step 8, +36 ms vs 1/16; sits on 1/32 -16 ms) — author to t_s; wub@48.681 s (step 13, -46 ms vs 1/16; sits on 1/32 +6 ms) — author to t_s; vocal@47.859 s (step 5, -40 ms vs 1/16; sits on 1/24 -5 ms) — author to t_s

```
29     49.037   kick   ........1...7..x  
                snare  .4..4.4.x...52..
                wub    .7..............
                vocal  .........x..x..6
                lead   ..x.....3...2...
```

> snare@49.174 s (step 1, +34 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s; snare@49.694 s (step 6, +36 ms vs 1/16; sits on 1/32 -16 ms) — author to t_s; snare@49.824 s (step 8, -40 ms vs 1/16; sits on 1/32 +12 ms) — author to t_s; snare@50.413 s (step 13, +32 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; vocal@50.550 s (step 15, -39 ms vs 1/16; sits on 1/12 -4 ms) — author to t_s; lead@49.206 s (step 2, -38 ms vs 1/16; sits on 1/32 +14 ms) — author to t_s

```
30     50.692   kick   x.......1...x...  
                snare  x4......x....2..
                wub    .5...........5..
                vocal  .x......5....x..
                lead   3.......3.x..7..
```

> snare@50.828 s (step 1, +33 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s; snare@52.062 s (step 13, +25 ms vs 1/16; sits on 1/12 -9 ms) — author to t_s; lead@51.682 s (step 10, -45 ms vs 1/16; sits on 1/32 +7 ms) — author to t_s

```
31     52.347   kick   .......x........  
                snare  ........x...55.4
                wub    ................
                vocal  ...x........x.x.
                lead   ..7.....1.....4.
```

> kick@53.026 s (step 7, -46 ms vs 1/16; sits on 1/32 +6 ms) — author to t_s; snare@53.864 s (step 15, -34 ms vs 1/16; sits on 1/12 +0 ms) — author to t_s; vocal@52.611 s (step 3, -47 ms vs 1/16; sits on 1/32 +5 ms) — author to t_s; vocal@53.830 s (step 14, +34 ms vs 1/16; sits on 1/32 -17 ms) — author to t_s; lead@52.590 s (step 2, +36 ms vs 1/16; sits on 1/32 -15 ms) — author to t_s; lead@53.827 s (step 14, +31 ms vs 1/16; sits on 1/32 -20 ms) — author to t_s


### breakdown1

```
bar    t0       lane   0123456789abcdef   LFO
```

```
32     54.002   kick   8...............  1/4
                snare  x3..2..334.343.3
                wub    .5..4...6..55...
                vocal  .x...x...x...x..
                lead   5.......2...22..
```

> snare@54.140 s (step 1, +34 ms vs 1/16; sits on 1/12 +0 ms) — author to t_s; snare@54.689 s (step 7, -38 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; snare@54.970 s (step 9, +37 ms vs 1/16; sits on 1/12 +2 ms) — author to t_s; snare@55.104 s (step 11, -36 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@55.516 s (step 15, -38 ms vs 1/16; sits on 1/12 -4 ms) — author to t_s; wub@55.095 s (step 11, -45 ms vs 1/16; sits on 1/32 +7 ms) — author to t_s; vocal@54.471 s (step 5, -48 ms vs 1/16; sits on 1/32 +3 ms) — author to t_s; vocal@54.973 s (step 9, +40 ms vs 1/16; sits on 1/12 +5 ms) — author to t_s; vocal@55.391 s (step 13, +44 ms vs 1/16; sits on 1/32 -8 ms) — author to t_s; lead@54.860 s (step 8, +30 ms vs 1/16; sits on 1/32 -22 ms) — author to t_s; lead@55.391 s (step 13, +44 ms vs 1/16; sits on 1/32 -8 ms) — author to t_s

```
33     55.657   kick   ................  1/4
                snare  .3.233.323.222.2
                wub    5...5...5...6...
                vocal  .........x....x.
                lead   ........1...1...
```

> snare@55.792 s (step 1, +31 ms vs 1/16; sits on 1/12 -4 ms) — author to t_s; snare@55.931 s (step 3, -37 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@56.207 s (step 5, +32 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@56.343 s (step 7, -38 ms vs 1/16; sits on 1/12 -4 ms) — author to t_s; snare@56.619 s (step 9, +30 ms vs 1/16; sits on 1/12 -4 ms) — author to t_s; snare@56.758 s (step 11, -37 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; snare@57.034 s (step 13, +32 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; snare@57.170 s (step 15, -39 ms vs 1/16; sits on 1/12 -4 ms) — author to t_s; vocal@56.538 s (step 9, -51 ms vs 1/16; sits on 1/32 +1 ms) — author to t_s; vocal@57.139 s (step 14, +33 ms vs 1/16; sits on 1/32 -19 ms) — author to t_s

```
34     57.313   kick   ................  1/4
                snare  22.222.322.222.2
                wub    4...4...4...5...
                vocal  7x.......x......
                lead   4...3...3...4...
```

> snare@57.446 s (step 1, +30 ms vs 1/16; sits on 1/12 -4 ms) — author to t_s; snare@57.586 s (step 3, -37 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; snare@57.861 s (step 5, +31 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; snare@58.001 s (step 7, -36 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@58.276 s (step 9, +33 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@58.413 s (step 11, -38 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; snare@58.688 s (step 13, +31 ms vs 1/16; sits on 1/12 -4 ms) — author to t_s; snare@58.828 s (step 15, -36 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; vocal@58.192 s (step 9, -52 ms vs 1/16; sits on 1/32 +0 ms) — author to t_s; lead@57.763 s (step 4, +36 ms vs 1/16; sits on 1/32 -16 ms) — author to t_s; lead@58.166 s (step 8, +26 ms vs 1/16; sits on off +26 ms) — author to t_s

```
35     58.968   kick   ................  1/4
                snare  22.231.221.221.2
                wub    4...3..44...5...
                vocal  x...7...x...x.x.
                lead   4...5...3...5...
```

> snare@59.103 s (step 1, +32 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@59.240 s (step 3, -38 ms vs 1/16; sits on 1/12 -4 ms) — author to t_s; snare@59.516 s (step 5, +31 ms vs 1/16; sits on 1/12 -4 ms) — author to t_s; snare@59.655 s (step 7, -37 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@59.931 s (step 9, +32 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; snare@60.070 s (step 11, -36 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s; snare@60.343 s (step 13, +30 ms vs 1/16; sits on 1/12 -4 ms) — author to t_s; snare@60.471 s (step 15, -49 ms vs 1/16; sits on 1/32 +3 ms) — author to t_s; vocal@58.993 s (step 0, +25 ms vs 1/16; sits on off +25 ms) — author to t_s; vocal@59.411 s (step 4, +30 ms vs 1/16; sits on 1/32 -22 ms) — author to t_s; vocal@60.453 s (step 14, +37 ms vs 1/16; sits on 1/32 -15 ms) — author to t_s; lead@59.408 s (step 4, +27 ms vs 1/16; sits on 1/32 -25 ms) — author to t_s

```
36     60.623   kick   x...............  1/4
                snare  x2.2.2.2x3.222.2
                wub    1...5...1...6...
                vocal  .x...x..6..x..x.
                lead   6...5....4..6...
```

> snare@60.758 s (step 1, +32 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; snare@60.894 s (step 3, -39 ms vs 1/16; sits on 1/12 -4 ms) — author to t_s; snare@61.173 s (step 5, +33 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@61.309 s (step 7, -38 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; snare@61.585 s (step 9, +31 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; snare@61.724 s (step 11, -36 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@61.997 s (step 13, +30 ms vs 1/16; sits on 1/12 -5 ms) — author to t_s; snare@62.137 s (step 15, -38 ms vs 1/16; sits on 1/12 -4 ms) — author to t_s; wub@61.483 s (step 8, +33 ms vs 1/16; sits on 1/32 -19 ms) — author to t_s; vocal@60.697 s (step 1, -29 ms vs 1/16; sits on 1/24 +5 ms) — author to t_s; vocal@61.097 s (step 5, -43 ms vs 1/16; sits on 1/24 -8 ms) — author to t_s; vocal@61.478 s (step 8, +27 ms vs 1/16; sits on 1/32 -24 ms) — author to t_s; vocal@62.032 s (step 14, -39 ms vs 1/16; sits on 1/32 +13 ms) — author to t_s; lead@61.907 s (step 12, +43 ms vs 1/16; sits on 1/32 -9 ms) — author to t_s

```
37     62.278   kick   ................  1/4
                snare  ...222.3x3.222.2
                wub    4...5.....3.6...
                vocal  5x..x...x....x..
                lead   5...4.......3...
```

> snare@62.552 s (step 3, -37 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@62.827 s (step 5, +32 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@62.964 s (step 7, -38 ms vs 1/16; sits on 1/12 -4 ms) — author to t_s; snare@63.242 s (step 9, +33 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s; snare@63.379 s (step 11, -37 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; snare@63.655 s (step 13, +32 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; snare@63.794 s (step 15, -36 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s; vocal@62.314 s (step 0, +36 ms vs 1/16; sits on 1/32 -16 ms) — author to t_s; vocal@62.433 s (step 1, +51 ms vs 1/16; sits on 1/32 -1 ms) — author to t_s; vocal@62.726 s (step 4, +34 ms vs 1/16; sits on 1/32 -18 ms) — author to t_s; vocal@63.652 s (step 13, +29 ms vs 1/16; sits on 1/12 -6 ms) — author to t_s; lead@62.314 s (step 0, +36 ms vs 1/16; sits on 1/32 -16 ms) — author to t_s; lead@62.720 s (step 4, +28 ms vs 1/16; sits on 1/32 -24 ms) — author to t_s

```
38     63.933   kick   x...............  1/4
                snare  x2.232.3x3.333.3
                wub    .2..5....4..4...
                vocal  x....x..x.......
                lead   44..44...3..6...
```

> snare@64.067 s (step 1, +30 ms vs 1/16; sits on 1/12 -4 ms) — author to t_s; snare@64.206 s (step 3, -38 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; snare@64.482 s (step 5, +31 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; snare@64.621 s (step 7, -36 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@64.897 s (step 9, +33 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@65.033 s (step 11, -38 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; snare@65.309 s (step 13, +31 ms vs 1/16; sits on 1/12 -4 ms) — author to t_s; snare@65.448 s (step 15, -37 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; wub@64.894 s (step 9, +30 ms vs 1/16; sits on 1/12 -5 ms) — author to t_s; lead@64.070 s (step 1, +33 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; lead@64.374 s (step 4, +27 ms vs 1/16; sits on 1/32 -24 ms) — author to t_s; lead@64.482 s (step 5, +31 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; lead@64.897 s (step 9, +33 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; lead@65.202 s (step 12, +27 ms vs 1/16; sits on 1/32 -25 ms) — author to t_s

```
39     65.588   kick   .......x........  
                snare  22.233.xx..445.3
                wub    4..55...........
                vocal  ................
                lead   4...4...........
```

> kick@66.273 s (step 7, -40 ms vs 1/16; sits on 1/12 -5 ms) — author to t_s; snare@65.724 s (step 1, +32 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@65.861 s (step 3, -38 ms vs 1/16; sits on 1/12 -4 ms) — author to t_s; snare@66.139 s (step 5, +33 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s; snare@66.270 s (step 7, -43 ms vs 1/16; sits on 1/12 -8 ms) — author to t_s; snare@66.691 s (step 11, -36 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s; snare@66.963 s (step 13, +30 ms vs 1/16; sits on 1/12 -4 ms) — author to t_s; snare@67.103 s (step 15, -37 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; wub@65.863 s (step 3, -35 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s; lead@65.617 s (step 0, +28 ms vs 1/16; sits on 1/32 -24 ms) — author to t_s; lead@66.029 s (step 4, +27 ms vs 1/16; sits on off -25 ms) — author to t_s


### drop1b

```
bar    t0       lane   0123456789abcdef   LFO
```

```
40     67.244   kick   x......x....x...  1/4
                snare  x2..1..xx..3x2.3
                wub    1...x...16..2...
                vocal  ..........x.x...
                lead   7...3....4......
```

> kick@67.921 s (step 7, -46 ms vs 1/16; sits on 1/32 +5 ms) — author to t_s; snare@67.379 s (step 1, +31 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; snare@67.927 s (step 7, -41 ms vs 1/16; sits on 1/12 -6 ms) — author to t_s; snare@68.348 s (step 11, -34 ms vs 1/16; sits on 1/12 +1 ms) — author to t_s; snare@68.615 s (step 13, +27 ms vs 1/16; sits on 1/12 -8 ms) — author to t_s; snare@68.757 s (step 15, -38 ms vs 1/16; sits on 1/12 -4 ms) — author to t_s; wub@67.283 s (step 0, +39 ms vs 1/16; sits on 1/32 -13 ms) — author to t_s; wub@68.034 s (step 8, -37 ms vs 1/16; sits on 1/32 +15 ms) — author to t_s; wub@68.519 s (step 12, +34 ms vs 1/16; sits on 1/32 -18 ms) — author to t_s

```
41     68.899   kick   ............x..2  1/4
                snare  21.332.3x..3x3.3
                wub    x...x..717...x..
                vocal  .x..x...x...x...
                lead   ....1...........
```

> snare@69.033 s (step 1, +31 ms vs 1/16; sits on 1/12 -4 ms) — author to t_s; snare@69.172 s (step 3, -37 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@69.451 s (step 5, +35 ms vs 1/16; sits on 1/12 +0 ms) — author to t_s; snare@69.587 s (step 7, -36 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s; snare@69.999 s (step 11, -37 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; snare@70.275 s (step 13, +32 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; snare@70.415 s (step 15, -36 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s

```
42     70.554   kick   x......7....x...  1/4
                snare  x3.232.xx..3x3.3
                wub    .6..7...16..15.5
                vocal  x....x.x........
                lead   4...2..21...3...
```

> kick@71.227 s (step 7, -51 ms vs 1/16; sits on 1/32 +1 ms) — author to t_s; snare@70.690 s (step 1, +33 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@70.827 s (step 3, -38 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; snare@71.105 s (step 5, +34 ms vs 1/16; sits on 1/12 -0 ms) — author to t_s; snare@71.236 s (step 7, -42 ms vs 1/16; sits on 1/12 -8 ms) — author to t_s; snare@71.654 s (step 11, -38 ms vs 1/16; sits on 1/12 -4 ms) — author to t_s; snare@71.933 s (step 13, +34 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s; snare@72.069 s (step 15, -37 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; vocal@71.111 s (step 5, +40 ms vs 1/16; sits on 1/12 +5 ms) — author to t_s; vocal@71.239 s (step 7, -39 ms vs 1/16; sits on 1/12 -5 ms) — author to t_s; lead@71.239 s (step 7, -39 ms vs 1/16; sits on 1/12 -5 ms) — author to t_s

```
43     72.209   kick   ...1............  1/4
                snare  22.332.3x..331.3
                wub    5...5.......5...
                vocal  x.......6.x..x..
                lead   .5..4....4..4...
```

> kick@72.551 s (step 3, +31 ms vs 1/16; sits on 1/24 -3 ms) — author to t_s; snare@72.345 s (step 1, +32 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@72.481 s (step 3, -38 ms vs 1/16; sits on 1/12 -4 ms) — author to t_s; snare@72.757 s (step 5, +30 ms vs 1/16; sits on 1/12 -4 ms) — author to t_s; snare@72.896 s (step 7, -37 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; snare@73.311 s (step 11, -36 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s; snare@73.584 s (step 13, +30 ms vs 1/16; sits on 1/12 -4 ms) — author to t_s; snare@73.723 s (step 15, -37 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; vocal@72.240 s (step 0, +31 ms vs 1/16; sits on 1/32 -21 ms) — author to t_s; vocal@73.001 s (step 8, -36 ms vs 1/16; sits on 1/32 +16 ms) — author to t_s; vocal@73.602 s (step 13, +48 ms vs 1/16; sits on 1/32 -4 ms) — author to t_s; lead@72.263 s (step 1, -49 ms vs 1/16; sits on 1/32 +3 ms) — author to t_s; lead@72.652 s (step 4, +29 ms vs 1/16; sits on 1/32 -22 ms) — author to t_s; lead@73.183 s (step 9, +43 ms vs 1/16; sits on 1/32 -8 ms) — author to t_s

```
44     73.864   kick   x......1....x..2  1/4
                snare  x1.322.3x..2x2.3
                wub    1...x...1....x..
                vocal  7.......7x..x...
                lead   6.......2.......
```

> snare@74.002 s (step 1, +34 ms vs 1/16; sits on 1/12 -0 ms) — author to t_s; snare@74.138 s (step 3, -36 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@74.414 s (step 5, +33 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@74.551 s (step 7, -38 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; snare@74.966 s (step 11, -37 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@75.241 s (step 13, +32 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@75.381 s (step 15, -35 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s; vocal@74.652 s (step 8, -40 ms vs 1/16; sits on 1/32 +12 ms) — author to t_s; vocal@74.829 s (step 9, +34 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s

```
45     75.519   kick   ......6........x  1/4
                snare  22.232.xx..222.x
                wub    x.7.x..41x..7...
                vocal  ....x.......x...
                lead   1...3...1..x....
```

> kick@76.191 s (step 6, +50 ms vs 1/16; sits on 1/32 -1 ms) — author to t_s; kick@77.029 s (step 15, -42 ms vs 1/16; sits on 1/12 -7 ms) — author to t_s; snare@75.656 s (step 1, +34 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s; snare@75.793 s (step 3, -37 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@76.072 s (step 5, +35 ms vs 1/16; sits on 1/12 +0 ms) — author to t_s; snare@76.202 s (step 7, -42 ms vs 1/16; sits on 1/12 -7 ms) — author to t_s; snare@76.620 s (step 11, -37 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; snare@76.896 s (step 13, +32 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; snare@77.029 s (step 15, -42 ms vs 1/16; sits on 1/12 -7 ms) — author to t_s; wub@75.752 s (step 2, +26 ms vs 1/16; sits on off +26 ms) — author to t_s; wub@76.214 s (step 7, -30 ms vs 1/16; sits on 1/12 +5 ms) — author to t_s; vocal@75.958 s (step 4, +25 ms vs 1/16; sits on off +25 ms) — author to t_s; vocal@76.800 s (step 12, +39 ms vs 1/16; sits on 1/32 -13 ms) — author to t_s; lead@76.623 s (step 11, -34 ms vs 1/16; sits on 1/12 -0 ms) — author to t_s

```
46     77.175   kick   x...........x...  1/4
                snare  x2.32..2x..3x1.3
                wub    1...7...3...1.6.
                vocal  ....x...x.......
                lead   7x.......7..6...
```

> snare@77.447 s (step 3, -38 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; snare@77.862 s (step 7, -36 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@78.275 s (step 11, -38 ms vs 1/16; sits on 1/12 -4 ms) — author to t_s; snare@78.547 s (step 13, +28 ms vs 1/16; sits on 1/12 -7 ms) — author to t_s; snare@78.689 s (step 15, -37 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; wub@77.212 s (step 0, +38 ms vs 1/16; sits on 1/32 -14 ms) — author to t_s; wub@77.973 s (step 8, -30 ms vs 1/16; sits on 1/32 +22 ms) — author to t_s; wub@78.672 s (step 14, +49 ms vs 1/16; sits on 1/32 -2 ms) — author to t_s

```
47     78.830   kick   .......x........  
                snare  22.231.xx..222.2
                wub    6...6.6.........
                vocal  ........x.....8.
                lead   x...x...........
```

> kick@79.508 s (step 7, -46 ms vs 1/16; sits on 1/32 +6 ms) — author to t_s; snare@78.965 s (step 1, +32 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@79.105 s (step 3, -36 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s; snare@79.511 s (step 7, -43 ms vs 1/16; sits on 1/12 -8 ms) — author to t_s; snare@79.932 s (step 11, -36 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s; snare@80.205 s (step 13, +30 ms vs 1/16; sits on 1/12 -4 ms) — author to t_s; snare@80.344 s (step 15, -38 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; vocal@80.312 s (step 14, +34 ms vs 1/16; sits on 1/32 -18 ms) — author to t_s; lead@78.855 s (step 0, +25 ms vs 1/16; sits on off +25 ms) — author to t_s


### breakdown2

```
bar    t0       lane   0123456789abcdef   LFO
```

```
48     80.485   kick   ...1.1..1..1.1..  
                snare  ................
                wub    ....1...3....1..
                vocal  x....x...7.6....
                lead   ........4.......
```

> kick@81.270 s (step 8, -43 ms vs 1/16; sits on 1/32 +9 ms) — author to t_s; kick@81.859 s (step 13, +29 ms vs 1/16; sits on 1/12 -5 ms) — author to t_s; wub@80.924 s (step 4, +26 ms vs 1/16; sits on off +26 ms) — author to t_s; vocal@80.518 s (step 0, +33 ms vs 1/16; sits on 1/32 -19 ms) — author to t_s; vocal@80.954 s (step 5, -49 ms vs 1/16; sits on 1/32 +3 ms) — author to t_s

```
49     82.140   kick   ................  
                snare  ........1.......
                wub    ..........2...2.
                vocal  .....5..6...x.x.
                lead   ................
```

> wub@83.203 s (step 10, +28 ms vs 1/16; sits on 1/32 -23 ms) — author to t_s; wub@83.543 s (step 14, -46 ms vs 1/16; sits on 1/32 +6 ms) — author to t_s; vocal@82.701 s (step 5, +43 ms vs 1/16; sits on 1/32 -8 ms) — author to t_s; vocal@82.927 s (step 8, -40 ms vs 1/16; sits on 1/32 +11 ms) — author to t_s; vocal@83.418 s (step 12, +36 ms vs 1/16; sits on 1/32 -16 ms) — author to t_s; vocal@83.630 s (step 14, +41 ms vs 1/16; sits on 1/32 -10 ms) — author to t_s

```
50     83.795   kick   ................  
                snare  ........3.......
                wub    .1..............
                vocal  x...x...x...x...
                lead   7...1...1...6...
```

> snare@84.590 s (step 8, -33 ms vs 1/16; sits on 1/32 +19 ms) — author to t_s; wub@83.850 s (step 1, -48 ms vs 1/16; sits on 1/32 +3 ms) — author to t_s; lead@84.593 s (step 8, -30 ms vs 1/16; sits on 1/32 +22 ms) — author to t_s; lead@85.081 s (step 12, +44 ms vs 1/16; sits on 1/32 -8 ms) — author to t_s

```
51     85.450   kick   ................  1/4
                snare  ........1.......
                wub    .1..............
                vocal  ...5.x..x.x.x..7
                lead   .1........1....1
```

> wub@85.505 s (step 1, -49 ms vs 1/16; sits on 1/32 +2 ms) — author to t_s; vocal@85.812 s (step 3, +51 ms vs 1/16; sits on 1/32 -0 ms) — author to t_s; vocal@86.001 s (step 5, +33 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s; vocal@86.239 s (step 8, -39 ms vs 1/16; sits on 1/32 +13 ms) — author to t_s; vocal@86.454 s (step 10, -31 ms vs 1/16; sits on 1/32 +20 ms) — author to t_s; vocal@87.028 s (step 15, +26 ms vs 1/16; sits on 1/24 -8 ms) — author to t_s; lead@86.454 s (step 10, -31 ms vs 1/16; sits on 1/32 +20 ms) — author to t_s; lead@87.028 s (step 15, +26 ms vs 1/16; sits on 1/24 -8 ms) — author to t_s

```
52     87.106   kick   ................  
                snare  ........2.......
                wub    3...............
                vocal  ....x...x.......
                lead   ....2...3.......
```

> lead@87.908 s (step 8, -25 ms vs 1/16; sits on off -25 ms) — author to t_s

```
53     88.761   kick   ................  
                snare  ........2.......
                wub    ........2.......
                vocal  ....5...7.x....x
                lead   ................
```

> wub@89.617 s (step 8, +29 ms vs 1/16; sits on 1/32 -23 ms) — author to t_s; vocal@89.214 s (step 4, +39 ms vs 1/16; sits on 1/32 -12 ms) — author to t_s; vocal@89.551 s (step 8, -38 ms vs 1/16; sits on 1/32 +14 ms) — author to t_s; vocal@90.262 s (step 15, -51 ms vs 1/16; sits on 1/32 +1 ms) — author to t_s

```
54     90.416   kick   ................  
                snare  ........4.......
                wub    2.11.........1..
                vocal  ....x...x...6...
                lead   8.......2...7...
```

> wub@90.770 s (step 3, +43 ms vs 1/16; sits on 1/32 -8 ms) — author to t_s; lead@91.217 s (step 8, -27 ms vs 1/16; sits on 1/32 +25 ms) — author to t_s

```
55     92.071   kick   ................  
                snare  ........1.......
                wub    .........1......
                vocal  x...5...x.x.x.x.
                lead   ................
```

> vocal@92.029 s (step 0, -42 ms vs 1/16; sits on 1/32 +10 ms) — author to t_s; vocal@92.859 s (step 8, -39 ms vs 1/16; sits on 1/32 +12 ms) — author to t_s; vocal@93.266 s (step 12, -47 ms vs 1/16; sits on 1/32 +5 ms) — author to t_s; vocal@93.544 s (step 14, +25 ms vs 1/16; sits on off +25 ms) — author to t_s


### build

```
bar    t0       lane   0123456789abcdef   LFO
```

```
56     93.726   kick   3.3.+..3.2.3...1  
                snare  x...x...x...x...
                wub    ........2.2.....
                vocal  8...x...7.......
                lead   6.......1.......
```

> kick@94.093 s (step 4, -47 ms vs 1/16; sits on 1/32 +5 ms) — author to t_s; kick@94.189 s (step 4, +49 ms vs 1/16; sits on 1/32 -3 ms) — author to t_s; kick@94.421 s (step 7, -29 ms vs 1/16; sits on 1/12 +5 ms) — author to t_s; kick 2nd onset in slot 4 @94.189 s

```
57     95.381   kick   .1..............  
                snare  x...x...x...x...
                wub    1...1.......2...
                vocal  .......58...8.x.
                lead   ....3..33...3...
```

> kick@95.457 s (step 1, -28 ms vs 1/16; sits on 1/24 +7 ms) — author to t_s; wub@95.765 s (step 4, -30 ms vs 1/16; sits on 1/32 +21 ms) — author to t_s; vocal@96.067 s (step 7, -39 ms vs 1/16; sits on 1/12 -4 ms) — author to t_s; lead@96.070 s (step 7, -36 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s

```
58     97.037   kick   ................  
                snare  x...x...x...x...
                wub    ................
                vocal  7...7...6...5...
                lead   6.......4.6.5...
```

```
59     98.692   kick   ................  
                snare  x...x...x...x...
                wub    ................
                vocal  ........7...x...
                lead   5...2.5...4..3..
```

```
60     100.347  kick   ................  
                snare  x.x.x.x.x.x.x.x.
                wub    1.....2.3...1..3
                vocal  x...x.8.7.....7.
                lead   5...4...........
```

> wub@101.941 s (step 15, +43 ms vs 1/16; sits on 1/24 +8 ms) — author to t_s; vocal@100.374 s (step 0, +27 ms vs 1/16; sits on 1/32 -25 ms) — author to t_s; lead@100.722 s (step 4, -38 ms vs 1/16; sits on 1/32 +13 ms) — author to t_s

```
61     102.002  kick   ................  
                snare  x.x.x.x.x.x.x.8.
                wub    .........33.....
                vocal  ..7.....x.x.x.x.
                lead   ..4.1.1.....2...
```

> wub@103.065 s (step 10, +28 ms vs 1/16; sits on 1/32 -24 ms) — author to t_s; vocal@102.792 s (step 8, -38 ms vs 1/16; sits on 1/32 +14 ms) — author to t_s

```
62     103.657  kick   ................  
                snare  x7xxxxx8xxxxxxx8
                wub    1..1......1.....
                vocal  xx..x.x.x..x..x.
                lead   .3....1...3.655.
```

> wub@103.935 s (step 3, -32 ms vs 1/16; sits on 1/12 +2 ms) — author to t_s; vocal@103.625 s (step 0, -32 ms vs 1/16; sits on 1/32 +19 ms) — author to t_s

```
63     105.312  kick   ................  
                snare  7..x88.x........
                wub    .....1..........
                vocal  x..7....x.....x.
                lead   ................
```

> snare@105.584 s (step 3, -39 ms vs 1/16; sits on 1/12 -4 ms) — author to t_s; snare@105.860 s (step 5, +30 ms vs 1/16; sits on 1/12 -4 ms) — author to t_s; snare@105.996 s (step 7, -40 ms vs 1/16; sits on 1/12 -6 ms) — author to t_s; wub@105.778 s (step 5, -51 ms vs 1/16; sits on 1/32 +0 ms) — author to t_s; vocal@105.587 s (step 3, -36 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s; vocal@106.794 s (step 14, +34 ms vs 1/16; sits on 1/32 -18 ms) — author to t_s


### void

```
bar    t0       lane   0123456789abcdef   LFO
```

```
64     106.968  kick   ............7...  
                snare  ............x...
                wub    .............7..
                vocal  x....x..........
                lead   ............17..
```

> vocal@107.003 s (step 0, +36 ms vs 1/16; sits on 1/32 -16 ms) — author to t_s; vocal@107.442 s (step 5, -43 ms vs 1/16; sits on 1/32 +8 ms) — author to t_s


### drop2

```
bar    t0       lane   0123456789abcdef   LFO
```

```
65     108.623  kick   .......x........  1/4
                snare  311.34..x.3.42.1
                wub    ......7.5x..x.x.
                vocal  .............x..
                lead   ........7.x..x..
```

> kick@109.299 s (step 7, -48 ms vs 1/16; sits on 1/32 +4 ms) — author to t_s; snare@108.759 s (step 1, +33 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s; snare@108.861 s (step 2, +31 ms vs 1/16; sits on 1/32 -20 ms) — author to t_s; snare@109.709 s (step 10, +51 ms vs 1/16; sits on 1/32 -0 ms) — author to t_s; snare@109.999 s (step 13, +31 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; snare@110.138 s (step 15, -36 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; wub@109.293 s (step 6, +50 ms vs 1/16; sits on 1/32 -2 ms) — author to t_s; wub@109.404 s (step 8, -47 ms vs 1/16; sits on 1/32 +5 ms) — author to t_s; wub@110.022 s (step 14, -49 ms vs 1/16; sits on 1/32 +3 ms) — author to t_s; lead@109.409 s (step 8, -41 ms vs 1/16; sits on 1/32 +11 ms) — author to t_s; lead@109.624 s (step 10, -33 ms vs 1/16; sits on 1/32 +19 ms) — author to t_s

```
66     110.278  kick   7......x....6...  1/4
                snare  x...32..x...x2..
                wub    .5......1..x1...
                vocal  ................
                lead   .7........x.....
```

> kick@110.960 s (step 7, -43 ms vs 1/16; sits on 1/12 -8 ms) — author to t_s; wub@110.353 s (step 1, -29 ms vs 1/16; sits on 1/24 +6 ms) — author to t_s; lead@111.279 s (step 10, -34 ms vs 1/16; sits on 1/32 +18 ms) — author to t_s

```
67     111.933  kick   ........x.2.4.4.  1/4
                snare  .....8..x...1...
                wub    ........16.x.x8.
                vocal  .........x...x.x
                lead   ............x..x
```

> kick@113.409 s (step 14, +28 ms vs 1/16; sits on 1/32 -24 ms) — author to t_s; snare@113.221 s (step 12, +46 ms vs 1/16; sits on 1/32 -6 ms) — author to t_s; wub@113.020 s (step 11, -51 ms vs 1/16; sits on 1/32 +1 ms) — author to t_s; wub@113.241 s (step 13, -37 ms vs 1/16; sits on 1/24 -3 ms) — author to t_s; wub@113.432 s (step 14, +51 ms vs 1/16; sits on 1/32 -1 ms) — author to t_s; vocal@113.235 s (step 13, -43 ms vs 1/16; sits on 1/24 -8 ms) — author to t_s; vocal@113.447 s (step 15, -38 ms vs 1/16; sits on 1/12 -4 ms) — author to t_s; lead@113.215 s (step 12, +40 ms vs 1/16; sits on 1/32 -12 ms) — author to t_s; lead@113.444 s (step 15, -41 ms vs 1/16; sits on 1/12 -6 ms) — author to t_s

```
68     113.588  kick   x.......1...x...  1/4
                snare  x.......x.7.x..4
                wub    x7...x..1x..1...
                vocal  ....x...........
                lead   55...x....x..7..
```

> kick@114.466 s (step 8, +50 ms vs 1/16; sits on 1/32 -2 ms) — author to t_s; snare@115.093 s (step 15, -48 ms vs 1/16; sits on 1/32 +4 ms) — author to t_s; wub@113.650 s (step 1, -42 ms vs 1/16; sits on 1/24 -7 ms) — author to t_s; wub@114.448 s (step 8, +32 ms vs 1/16; sits on 1/32 -19 ms) — author to t_s; vocal@113.958 s (step 4, -44 ms vs 1/16; sits on 1/32 +7 ms) — author to t_s; lead@114.065 s (step 5, -40 ms vs 1/16; sits on 1/24 -6 ms) — author to t_s

```
69     115.243  kick   .......x........  1/4
                snare  .2.2.3..x..34...
                wub    ........+x..x.x.
                vocal  .............x..
                lead   ....x...xx...x..
```

> kick@115.920 s (step 7, -48 ms vs 1/16; sits on 1/32 +4 ms) — author to t_s; snare@115.516 s (step 3, -37 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; snare@116.332 s (step 11, -49 ms vs 1/16; sits on 1/32 +2 ms) — author to t_s; wub@116.021 s (step 8, -50 ms vs 1/16; sits on 1/32 +2 ms) — author to t_s; wub@116.103 s (step 8, +32 ms vs 1/16; sits on 1/32 -20 ms) — author to t_s; wub@116.660 s (step 14, -32 ms vs 1/16; sits on 1/32 +20 ms) — author to t_s; vocal@116.625 s (step 13, +37 ms vs 1/16; sits on 1/12 +2 ms) — author to t_s; lead@115.691 s (step 4, +33 ms vs 1/16; sits on 1/32 -18 ms) — author to t_s; lead@116.030 s (step 8, -41 ms vs 1/16; sits on 1/32 +11 ms) — author to t_s; wub 2nd onset in slot 8 @116.103 s

```
70     116.899  kick   x.......1...x...  
                snare  x.......x....32.
                wub    .5...........5..
                vocal  ................
                lead   .8.....x..x.7x..
```

> kick@117.682 s (step 8, -45 ms vs 1/16; sits on 1/32 +7 ms) — author to t_s; snare@118.378 s (step 14, +31 ms vs 1/16; sits on 1/32 -20 ms) — author to t_s; lead@117.882 s (step 10, -51 ms vs 1/16; sits on 1/32 +0 ms) — author to t_s; lead@118.103 s (step 12, -38 ms vs 1/16; sits on 1/32 +14 ms) — author to t_s

```
71     118.554  kick   .......x5.......  1/4
                snare  ..3..3..x...1...
                wub    ..5......x......
                vocal  ................
                lead   ..x..x..1.......
```

> kick@119.232 s (step 7, -46 ms vs 1/16; sits on 1/32 +5 ms) — author to t_s; snare@118.793 s (step 2, +33 ms vs 1/16; sits on 1/32 -19 ms) — author to t_s; wub@118.729 s (step 2, -31 ms vs 1/16; sits on 1/32 +20 ms) — author to t_s; wub@119.516 s (step 9, +31 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; lead@118.796 s (step 2, +36 ms vs 1/16; sits on 1/32 -16 ms) — author to t_s

```
72     120.209  kick   ......x.1...x...  1/4
                snare  3...3...x...x...
                wub    .6..4.x.1x...7..
                vocal  x....x..........
                lead   xx..x...13..17..
```

> kick@120.874 s (step 6, +45 ms vs 1/16; sits on 1/32 -7 ms) — author to t_s; kick@121.086 s (step 8, +50 ms vs 1/16; sits on 1/32 -2 ms) — author to t_s; wub@120.871 s (step 6, +42 ms vs 1/16; sits on 1/32 -10 ms) — author to t_s; vocal@120.686 s (step 5, -40 ms vs 1/16; sits on 1/24 -6 ms) — author to t_s; lead@120.343 s (step 1, +31 ms vs 1/16; sits on 1/12 -4 ms) — author to t_s; lead@120.648 s (step 4, +25 ms vs 1/16; sits on off +25 ms) — author to t_s

```
73     121.864  kick   ........x.......  1/4
                snare  ..4........3422.
                wub    .....7...x.xx.x.
                vocal  .............x.x
                lead   ......x.x.4..6.x
```

> snare@122.105 s (step 2, +34 ms vs 1/16; sits on 1/32 -18 ms) — author to t_s; snare@122.961 s (step 11, -41 ms vs 1/16; sits on 1/12 -6 ms) — author to t_s; snare@123.243 s (step 13, +34 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s; snare@123.362 s (step 14, +49 ms vs 1/16; sits on 1/32 -2 ms) — author to t_s; wub@123.040 s (step 11, +38 ms vs 1/16; sits on 1/24 +3 ms) — author to t_s; wub@123.269 s (step 14, -44 ms vs 1/16; sits on 1/32 +8 ms) — author to t_s; vocal@123.382 s (step 15, -34 ms vs 1/16; sits on 1/12 +1 ms) — author to t_s; lead@122.520 s (step 6, +35 ms vs 1/16; sits on 1/32 -16 ms) — author to t_s; lead@122.868 s (step 10, -30 ms vs 1/16; sits on 1/32 +22 ms) — author to t_s; lead@123.246 s (step 13, +37 ms vs 1/16; sits on 1/12 +2 ms) — author to t_s

```
74     123.519  kick   7......7....x...  
                snare  x..152..x....2..
                wub    .7.8.........3..
                vocal  .....x..........
                lead   .6...x.......x..
```

> kick@124.195 s (step 7, -49 ms vs 1/16; sits on 1/32 +3 ms) — author to t_s; snare@123.791 s (step 3, -38 ms vs 1/16; sits on 1/12 -4 ms) — author to t_s; snare@124.897 s (step 13, +33 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s; vocal@123.989 s (step 5, -48 ms vs 1/16; sits on 1/32 +4 ms) — author to t_s; lead@123.986 s (step 5, -51 ms vs 1/16; sits on 1/32 +1 ms) — author to t_s

```
75     125.175  kick   .........6.7.x1.  
                snare  43...2..x...52..
                wub    ............1..2
                vocal  ...xx......x..x.
                lead   ....x.x.3...1...
```

> snare@125.312 s (step 1, +34 ms vs 1/16; sits on 1/12 -0 ms) — author to t_s; snare@125.722 s (step 5, +30 ms vs 1/16; sits on 1/12 -5 ms) — author to t_s; wub@126.456 s (step 12, +40 ms vs 1/16; sits on 1/32 -12 ms) — author to t_s; wub@126.688 s (step 15, -38 ms vs 1/16; sits on 1/12 -4 ms) — author to t_s; vocal@125.434 s (step 3, -51 ms vs 1/16; sits on 1/32 +1 ms) — author to t_s; vocal@125.620 s (step 4, +32 ms vs 1/16; sits on 1/32 -20 ms) — author to t_s; vocal@126.659 s (step 14, +36 ms vs 1/16; sits on 1/32 -16 ms) — author to t_s; lead@125.544 s (step 4, -44 ms vs 1/16; sits on 1/32 +8 ms) — author to t_s; lead@125.751 s (step 6, -45 ms vs 1/16; sits on 1/32 +7 ms) — author to t_s

```
76     126.830  kick   x.......1...x...  1/4
                snare  x4.3.3..x.x.x...
                wub    1x..x....x...7..
                vocal  ..x..x..........
                lead   .4...5....x..7..
```

> kick@126.865 s (step 0, +35 ms vs 1/16; sits on 1/32 -16 ms) — author to t_s; kick@127.707 s (step 8, +50 ms vs 1/16; sits on 1/32 -2 ms) — author to t_s; snare@127.103 s (step 3, -37 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@127.382 s (step 5, +35 ms vs 1/16; sits on 1/12 +0 ms) — author to t_s; wub@128.136 s (step 13, -38 ms vs 1/16; sits on 1/24 -4 ms) — author to t_s; vocal@127.062 s (step 2, +26 ms vs 1/16; sits on off -26 ms) — author to t_s; vocal@127.306 s (step 5, -41 ms vs 1/16; sits on 1/24 -6 ms) — author to t_s

```
77     128.485  kick   ...............x  1/4
                snare  ..1.2...x..343.x
                wub    ..........6.....
                vocal  ............x..7
                lead   x.......x4..2..+
```

> kick@129.997 s (step 15, -40 ms vs 1/16; sits on 1/12 -5 ms) — author to t_s; snare@128.723 s (step 2, +31 ms vs 1/16; sits on 1/32 -21 ms) — author to t_s; snare@128.865 s (step 4, -34 ms vs 1/16; sits on 1/32 +18 ms) — author to t_s; snare@129.588 s (step 11, -35 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s; snare@129.861 s (step 13, +31 ms vs 1/16; sits on 1/12 -4 ms) — author to t_s; snare@129.994 s (step 15, -43 ms vs 1/16; sits on 1/12 -8 ms) — author to t_s; vocal@129.997 s (step 15, -40 ms vs 1/16; sits on 1/12 -5 ms) — author to t_s; lead@128.517 s (step 0, +32 ms vs 1/16; sits on 1/32 -20 ms) — author to t_s; lead@129.274 s (step 8, -38 ms vs 1/16; sits on 1/32 +14 ms) — author to t_s; lead@129.997 s (step 15, -40 ms vs 1/16; sits on 1/12 -5 ms) — author to t_s; lead@130.087 s (step 15, +50 ms vs 1/16; sits on 1/32 -1 ms) — author to t_s; lead 2nd onset in slot 15 @130.087 s

```
78     130.140  kick   x...........x...  1/4
                snare  x3.243..x..4x3.4
                wub    .7..77..17...6.6
                vocal  .x......6...x...
                lead   .5...........5..
```

> snare@130.276 s (step 1, +32 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@130.403 s (step 3, -47 ms vs 1/16; sits on 1/32 +5 ms) — author to t_s; snare@130.688 s (step 5, +30 ms vs 1/16; sits on 1/12 -4 ms) — author to t_s; snare@131.242 s (step 11, -36 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s; snare@131.515 s (step 13, +30 ms vs 1/16; sits on 1/12 -4 ms) — author to t_s; snare@131.654 s (step 15, -38 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s

```
79     131.795  kick   .......x........  1/4
                snare  53.354.xx.......
                wub    66..6..41x..x...
                vocal  x...........x...
                lead   6...6..5....5...
```

> kick@132.476 s (step 7, -44 ms vs 1/16; sits on 1/32 +8 ms) — author to t_s; snare@131.930 s (step 1, +31 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; snare@132.069 s (step 3, -36 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@132.345 s (step 5, +33 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@132.478 s (step 7, -41 ms vs 1/16; sits on 1/12 -6 ms) — author to t_s; wub@132.490 s (step 7, -29 ms vs 1/16; sits on 1/12 +5 ms) — author to t_s; wub@132.664 s (step 8, +42 ms vs 1/16; sits on 1/32 -10 ms) — author to t_s; lead@132.482 s (step 7, -38 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; lead@133.071 s (step 12, +34 ms vs 1/16; sits on 1/32 -18 ms) — author to t_s


### kill

```
bar    t0       lane   0123456789abcdef   LFO
```

```
80     133.450  kick   ............x...  
                snare  ................
                wub    .............7..
                vocal  x.x..x..........
                lead   4.7..........x..
```

> wub@134.769 s (step 13, -27 ms vs 1/16; sits on 1/24 +8 ms) — author to t_s; vocal@133.486 s (step 0, +35 ms vs 1/16; sits on 1/32 -16 ms) — author to t_s; vocal@133.619 s (step 2, -38 ms vs 1/16; sits on 1/32 +14 ms) — author to t_s; vocal@133.924 s (step 5, -44 ms vs 1/16; sits on 1/32 +8 ms) — author to t_s; lead@133.480 s (step 0, +30 ms vs 1/16; sits on 1/32 -22 ms) — author to t_s; lead@133.619 s (step 2, -38 ms vs 1/16; sits on 1/32 +14 ms) — author to t_s


### drop2b

```
bar    t0       lane   0123456789abcdef   LFO
```

```
81     135.106  kick   .......x....5...  
                snare  3.......x..34..2
                wub    .......6........
                vocal  .........x..x...
                lead   ....x...7.......
```

> kick@135.787 s (step 7, -42 ms vs 1/16; sits on 1/12 -8 ms) — author to t_s; snare@136.208 s (step 11, -35 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s; snare@136.626 s (step 15, -31 ms vs 1/16; sits on 1/12 +3 ms) — author to t_s; wub@135.869 s (step 7, +39 ms vs 1/16; sits on 1/24 +5 ms) — author to t_s; vocal@136.385 s (step 12, +38 ms vs 1/16; sits on 1/32 -13 ms) — author to t_s; lead@135.555 s (step 4, +36 ms vs 1/16; sits on 1/32 -16 ms) — author to t_s; lead@135.895 s (step 8, -38 ms vs 1/16; sits on 1/32 +13 ms) — author to t_s

```
82     136.761  kick   x.....6.....x...  1/4
                snare  .2..2...x...x...
                wub    .4...........6..
                vocal  ................
                lead   .x......1x..5...
```

> kick@137.433 s (step 6, +52 ms vs 1/16; sits on 1/32 -0 ms) — author to t_s; wub@136.827 s (step 1, -38 ms vs 1/16; sits on 1/24 -3 ms) — author to t_s

```
83     138.416  kick   ........xx.x.5.5  
                snare  ...132.1x...2..x
                wub    ........3.......
                vocal  .............x.x
                lead   ........4......1
```

> kick@139.389 s (step 9, +42 ms vs 1/16; sits on 1/12 +8 ms) — author to t_s; kick@139.790 s (step 13, +29 ms vs 1/16; sits on 1/12 -5 ms) — author to t_s; kick@139.938 s (step 15, -30 ms vs 1/16; sits on 1/12 +5 ms) — author to t_s; snare@138.684 s (step 3, -42 ms vs 1/16; sits on 1/12 -8 ms) — author to t_s; snare@139.096 s (step 7, -44 ms vs 1/16; sits on 1/32 +8 ms) — author to t_s; snare@139.706 s (step 12, +49 ms vs 1/16; sits on 1/32 -3 ms) — author to t_s; vocal@139.720 s (step 13, -40 ms vs 1/16; sits on 1/24 -6 ms) — author to t_s

```
84     140.071  kick   x.......1...x...  1/4
                snare  x.......x.8.x..2
                wub    .7..x...1x.x.4..
                vocal  .x..x...........
                lead   1.........77.x..
```

> kick@140.945 s (step 8, +46 ms vs 1/16; sits on 1/32 -5 ms) — author to t_s; snare@141.575 s (step 15, -48 ms vs 1/16; sits on 1/32 +4 ms) — author to t_s; wub@140.130 s (step 1, -45 ms vs 1/16; sits on 1/32 +7 ms) — author to t_s; wub@140.934 s (step 8, +35 ms vs 1/16; sits on 1/32 -17 ms) — author to t_s; wub@141.366 s (step 13, -50 ms vs 1/16; sits on 1/32 +2 ms) — author to t_s; lead@141.055 s (step 10, -50 ms vs 1/16; sits on 1/32 +2 ms) — author to t_s; lead@141.160 s (step 11, -49 ms vs 1/16; sits on 1/32 +3 ms) — author to t_s

```
85     141.726  kick   .......x........  1/4
                snare  4...4...x..3432.
                wub    ........2...x.x.
                vocal  .............x.x
                lead   ........x.x..x.x
```

> snare@142.109 s (step 4, -31 ms vs 1/16; sits on 1/32 +21 ms) — author to t_s; snare@142.832 s (step 11, -32 ms vs 1/16; sits on 1/12 +2 ms) — author to t_s; snare@143.206 s (step 14, +32 ms vs 1/16; sits on 1/32 -20 ms) — author to t_s; wub@142.591 s (step 8, +37 ms vs 1/16; sits on 1/32 -15 ms) — author to t_s; wub@143.212 s (step 14, +38 ms vs 1/16; sits on 1/32 -14 ms) — author to t_s; vocal@143.314 s (step 15, +36 ms vs 1/16; sits on 1/24 +1 ms) — author to t_s; lead@142.510 s (step 8, -44 ms vs 1/16; sits on 1/32 +8 ms) — author to t_s; lead@142.727 s (step 10, -33 ms vs 1/16; sits on 1/32 +18 ms) — author to t_s; lead@143.314 s (step 15, +36 ms vs 1/16; sits on 1/24 +1 ms) — author to t_s

```
86     143.381  kick   x.......1...x...  
                snare  x.2.....x.4..23.
                wub    .5...........5..
                vocal  .........x......
                lead   .x......1...77..
```

> snare@143.618 s (step 2, +30 ms vs 1/16; sits on 1/32 -22 ms) — author to t_s; snare@144.454 s (step 10, +38 ms vs 1/16; sits on 1/32 -13 ms) — author to t_s; snare@144.759 s (step 13, +33 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@144.881 s (step 14, +51 ms vs 1/16; sits on 1/32 -0 ms) — author to t_s; lead@144.585 s (step 12, -38 ms vs 1/16; sits on 1/32 +14 ms) — author to t_s

```
87     145.037  kick   .......x.1......  
                snare  3...22..x...1.1.
                wub    .5.......4..6...
                vocal  ................
                lead   ........7.......
```

> kick@145.714 s (step 7, -47 ms vs 1/16; sits on 1/32 +5 ms) — author to t_s; kick@146.001 s (step 9, +34 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s; snare@145.412 s (step 4, -38 ms vs 1/16; sits on 1/32 +14 ms) — author to t_s; wub@145.099 s (step 1, -41 ms vs 1/16; sits on 1/24 -7 ms) — author to t_s; wub@146.231 s (step 12, -47 ms vs 1/16; sits on 1/32 +4 ms) — author to t_s; lead@145.818 s (step 8, -46 ms vs 1/16; sits on 1/32 +6 ms) — author to t_s

```
88     146.692  kick   ......7.1.7.x...  1/4
                snare  4.1.57..x...x...
                wub    7...67..17..1x..
                vocal  x..x.x..........
                lead   2..7.6......1...
```

> kick@147.351 s (step 6, +38 ms vs 1/16; sits on 1/32 -13 ms) — author to t_s; kick@147.566 s (step 8, +46 ms vs 1/16; sits on 1/32 -5 ms) — author to t_s; kick@147.766 s (step 10, +40 ms vs 1/16; sits on 1/32 -12 ms) — author to t_s; snare@146.936 s (step 2, +37 ms vs 1/16; sits on 1/32 -14 ms) — author to t_s; wub@147.554 s (step 8, +35 ms vs 1/16; sits on 1/32 -17 ms) — author to t_s; wub@147.650 s (step 9, +27 ms vs 1/16; sits on 1/12 -7 ms) — author to t_s; vocal@147.162 s (step 5, -47 ms vs 1/16; sits on 1/32 +5 ms) — author to t_s; lead@147.162 s (step 5, -47 ms vs 1/16; sits on 1/32 +5 ms) — author to t_s

```
89     148.347  kick   ........x.......  1/4
                snare  ..4...5.x..342.1
                wub    .....x...x..x...
                vocal  ............xx..
                lead   ..8.x...7......x
```

> snare@148.590 s (step 2, +36 ms vs 1/16; sits on 1/32 -15 ms) — author to t_s; snare@148.997 s (step 6, +29 ms vs 1/16; sits on 1/32 -23 ms) — author to t_s; snare@149.449 s (step 11, -35 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s; snare@149.725 s (step 13, +34 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s; snare@149.862 s (step 15, -37 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; wub@148.820 s (step 5, -44 ms vs 1/16; sits on 1/32 +7 ms) — author to t_s; wub@149.624 s (step 12, +35 ms vs 1/16; sits on 1/32 -16 ms) — author to t_s; vocal@149.728 s (step 13, +36 ms vs 1/16; sits on 1/12 +2 ms) — author to t_s; lead@148.587 s (step 2, +34 ms vs 1/16; sits on 1/32 -18 ms) — author to t_s; lead@148.793 s (step 4, +33 ms vs 1/16; sits on 1/32 -19 ms) — author to t_s; lead@149.864 s (step 15, -34 ms vs 1/16; sits on 1/12 +0 ms) — author to t_s

```
90     150.002  kick   76.....x....6...  
                snare  x3.34..xx....2..
                wub    .2.4..6......5..
                vocal  x....x..........
                lead   .7..x...1....7..
```

> kick@150.697 s (step 7, -29 ms vs 1/16; sits on 1/12 +6 ms) — author to t_s; snare@150.140 s (step 1, +35 ms vs 1/16; sits on 1/12 +0 ms) — author to t_s; snare@150.277 s (step 3, -36 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s; snare@150.367 s (step 4, -49 ms vs 1/16; sits on 1/32 +2 ms) — author to t_s; snare@150.686 s (step 7, -40 ms vs 1/16; sits on 1/12 -6 ms) — author to t_s; snare@151.382 s (step 13, +36 ms vs 1/16; sits on 1/12 +1 ms) — author to t_s; wub@150.671 s (step 6, +49 ms vs 1/16; sits on 1/32 -3 ms) — author to t_s; lead@150.445 s (step 4, +29 ms vs 1/16; sits on 1/32 -23 ms) — author to t_s

```
91     151.657  kick   ........1x.6...4  
                snare  5....3.3x..655.6
                wub    .4..4....1.....3
                vocal  .....x.....xx..7
                lead   ........3..55..4
```

> kick@152.436 s (step 8, -49 ms vs 1/16; sits on 1/32 +3 ms) — author to t_s; kick@152.834 s (step 11, +39 ms vs 1/16; sits on 1/24 +4 ms) — author to t_s; kick@153.176 s (step 15, -33 ms vs 1/16; sits on 1/12 +2 ms) — author to t_s; snare@152.207 s (step 5, +32 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@152.346 s (step 7, -35 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s; snare@153.170 s (step 15, -38 ms vs 1/16; sits on 1/12 -4 ms) — author to t_s; vocal@152.128 s (step 5, -46 ms vs 1/16; sits on 1/32 +6 ms) — author to t_s

```
92     153.312  kick   x.......1...x...  1/4
                snare  x4.31...x.5.x...
                wub    1x.......x.x.7..
                vocal  ....x.........x.
                lead   .7...5....x.17..
```

> kick@154.189 s (step 8, +49 ms vs 1/16; sits on 1/32 -2 ms) — author to t_s; snare@153.585 s (step 3, -37 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; wub@154.418 s (step 11, -32 ms vs 1/16; sits on 1/12 +3 ms) — author to t_s; wub@154.619 s (step 13, -38 ms vs 1/16; sits on 1/24 -4 ms) — author to t_s; vocal@153.774 s (step 4, +48 ms vs 1/16; sits on 1/32 -4 ms) — author to t_s; vocal@154.720 s (step 14, -40 ms vs 1/16; sits on 1/32 +12 ms) — author to t_s; lead@153.794 s (step 5, -35 ms vs 1/16; sits on 1/24 -1 ms) — author to t_s

```
93     154.968  kick   ........1...7..x  
                snare  ......3.x...53.x
                wub    ........2.......
                vocal  ............x..7
                lead   ........3...1...
```

> snare@155.632 s (step 6, +44 ms vs 1/16; sits on 1/32 -8 ms) — author to t_s; snare@156.343 s (step 13, +30 ms vs 1/16; sits on 1/12 -4 ms) — author to t_s; snare@156.476 s (step 15, -43 ms vs 1/16; sits on 1/12 -8 ms) — author to t_s; vocal@156.479 s (step 15, -40 ms vs 1/16; sits on 1/12 -6 ms) — author to t_s

```
94     156.623  kick   x...........7...  1/4
                snare  x3.243..x..4x1.3
                wub    1.......1..6.5..
                vocal  .x......7...x.x.
                lead   46...........7..
```

> snare@156.758 s (step 1, +32 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; snare@156.888 s (step 3, -45 ms vs 1/16; sits on 1/32 +7 ms) — author to t_s; snare@157.173 s (step 5, +33 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s; snare@157.724 s (step 11, -36 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@158.000 s (step 13, +33 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@158.139 s (step 15, -35 ms vs 1/16; sits on 1/12 -0 ms) — author to t_s; wub@157.733 s (step 11, -27 ms vs 1/16; sits on 1/12 +7 ms) — author to t_s; vocal@156.697 s (step 1, -29 ms vs 1/16; sits on 1/24 +5 ms) — author to t_s; vocal@158.099 s (step 14, +28 ms vs 1/16; sits on 1/32 -24 ms) — author to t_s

```
95     158.278  kick   .......x........  
                snare  5..253.xx..443.3
                wub    6...6...........
                vocal  x...............
                lead   x...x...1.......
```

> kick@158.958 s (step 7, -44 ms vs 1/16; sits on 1/32 +8 ms) — author to t_s; snare@158.552 s (step 3, -36 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@158.827 s (step 5, +32 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@158.961 s (step 7, -41 ms vs 1/16; sits on 1/12 -7 ms) — author to t_s; snare@159.382 s (step 11, -34 ms vs 1/16; sits on 1/12 +0 ms) — author to t_s; snare@159.785 s (step 15, -44 ms vs 1/16; sits on 1/32 +7 ms) — author to t_s; vocal@158.305 s (step 0, +27 ms vs 1/16; sits on 1/32 -25 ms) — author to t_s; lead@158.717 s (step 4, +25 ms vs 1/16; sits on off +25 ms) — author to t_s


### outro

```
bar    t0       lane   0123456789abcdef   LFO
```

```
96     159.933  kick   x..3.......3....  1/4
                snare  x1.31..2x..232.3
                wub    .6..x...2...x.7.
                vocal  x...............
                lead   4........4..3...
```

> snare@160.067 s (step 1, +30 ms vs 1/16; sits on 1/12 -4 ms) — author to t_s; snare@160.206 s (step 3, -37 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; snare@160.621 s (step 7, -36 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@161.033 s (step 11, -38 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; snare@161.309 s (step 13, +31 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; snare@161.448 s (step 15, -36 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; lead@161.202 s (step 12, +27 ms vs 1/16; sits on 1/32 -24 ms) — author to t_s

```
97     161.588  kick   ...1...1...3...1  1/4
                snare  22.332.3x..332.3
                wub    7...x...1x..x...
                vocal  ................
                lead   4....5...2..6...
```

> snare@161.724 s (step 1, +32 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@161.863 s (step 3, -35 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s; snare@162.139 s (step 5, +34 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s; snare@162.276 s (step 7, -37 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@162.691 s (step 11, -36 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s; snare@162.966 s (step 13, +33 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s; snare@163.103 s (step 15, -37 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; wub@162.548 s (step 9, +29 ms vs 1/16; sits on 1/12 -5 ms) — author to t_s; lead@162.061 s (step 5, -45 ms vs 1/16; sits on 1/32 +7 ms) — author to t_s

```
98     163.243  kick   ...............1  1/4
                snare  2..332.3x..332.3
                wub    6.7.7...177.5.5.
                vocal  ................
                lead   6...4...23..5...
```

> snare@163.518 s (step 3, -36 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s; snare@163.794 s (step 5, +33 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@163.930 s (step 7, -38 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; snare@164.345 s (step 11, -36 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@164.618 s (step 13, +30 ms vs 1/16; sits on 1/12 -5 ms) — author to t_s; snare@164.757 s (step 15, -38 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; wub@164.203 s (step 9, +28 ms vs 1/16; sits on 1/12 -6 ms) — author to t_s; wub@164.661 s (step 14, -30 ms vs 1/16; sits on 1/32 +22 ms) — author to t_s; lead@163.274 s (step 0, +31 ms vs 1/16; sits on 1/32 -21 ms) — author to t_s; lead@164.023 s (step 8, -48 ms vs 1/16; sits on 1/32 +4 ms) — author to t_s; lead@164.513 s (step 12, +29 ms vs 1/16; sits on 1/32 -23 ms) — author to t_s

```
99     164.899  kick   ................  1/4
                snare  23.332.3x..333..
                wub    6...6...1...1...
                vocal  ........x...x.x.
                lead   5...6.......5...
```

> snare@165.033 s (step 1, +31 ms vs 1/16; sits on 1/12 -4 ms) — author to t_s; snare@165.172 s (step 3, -37 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@165.448 s (step 5, +32 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@165.587 s (step 7, -35 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s; snare@166.000 s (step 11, -37 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@166.272 s (step 13, +29 ms vs 1/16; sits on 1/12 -6 ms) — author to t_s; vocal@166.383 s (step 14, +36 ms vs 1/16; sits on 1/32 -16 ms) — author to t_s; lead@164.925 s (step 0, +27 ms vs 1/16; sits on 1/32 -25 ms) — author to t_s

```
100    166.554  kick   x...............  1/4
                snare  x3.21..3x..333.3
                wub    1...7...16..x...
                vocal  .x...x....5..5..
                lead   5...3...15..2...
```

> snare@166.690 s (step 1, +33 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@166.827 s (step 3, -37 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; snare@167.242 s (step 7, -36 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@167.654 s (step 11, -38 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; snare@167.933 s (step 13, +34 ms vs 1/16; sits on 1/12 -0 ms) — author to t_s; snare@168.069 s (step 15, -36 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; wub@167.515 s (step 9, +30 ms vs 1/16; sits on 1/12 -5 ms) — author to t_s; vocal@167.038 s (step 5, -32 ms vs 1/16; sits on 1/24 +2 ms) — author to t_s; vocal@167.622 s (step 10, +34 ms vs 1/16; sits on 1/32 -18 ms) — author to t_s; vocal@167.872 s (step 13, -27 ms vs 1/16; sits on 1/24 +8 ms) — author to t_s

```
101    168.209  kick   ...1...1........  1/4
                snare  22.332.3x..332.3
                wub    7...7...3x..7...
                vocal  ........3.......
                lead   5...6....3..5...
```

> snare@168.345 s (step 1, +32 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@168.481 s (step 3, -38 ms vs 1/16; sits on 1/12 -4 ms) — author to t_s; snare@168.760 s (step 5, +34 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s; snare@168.896 s (step 7, -37 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@169.311 s (step 11, -36 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s; snare@169.587 s (step 13, +33 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s; snare@169.723 s (step 15, -37 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; wub@169.175 s (step 9, +35 ms vs 1/16; sits on 1/12 +0 ms) — author to t_s; lead@168.237 s (step 0, +28 ms vs 1/16; sits on 1/32 -23 ms) — author to t_s; lead@168.649 s (step 4, +27 ms vs 1/16; sits on off -25 ms) — author to t_s; lead@169.178 s (step 9, +38 ms vs 1/16; sits on 1/12 +3 ms) — author to t_s; lead@169.477 s (step 12, +26 ms vs 1/16; sits on off -25 ms) — author to t_s

```
102    169.864  kick   x...............  1/4
                snare  x2.332.3x..332.3
                wub    .6..8...17..6...
                vocal  ................
                lead   7...2..211..x...
```

> snare@169.999 s (step 1, +32 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; snare@170.138 s (step 3, -36 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@170.414 s (step 5, +33 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@170.551 s (step 7, -38 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; snare@170.966 s (step 11, -36 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@171.241 s (step 13, +32 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@171.381 s (step 15, -35 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s; wub@170.821 s (step 9, +25 ms vs 1/16; sits on 1/12 -9 ms) — author to t_s; lead@169.831 s (step 0, -33 ms vs 1/16; sits on 1/32 +18 ms) — author to t_s; lead@170.554 s (step 7, -35 ms vs 1/16; sits on 1/12 -0 ms) — author to t_s

```
103    171.519  kick   ..1....x........  
                snare  22.332.xx..334.3
                wub    6...7...........
                vocal  ............x...
                lead   2...2..1....2...
```

> kick@171.764 s (step 2, +38 ms vs 1/16; sits on 1/32 -14 ms) — author to t_s; snare@171.654 s (step 1, +31 ms vs 1/16; sits on 1/12 -4 ms) — author to t_s; snare@171.793 s (step 3, -37 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@172.069 s (step 5, +32 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@172.202 s (step 7, -41 ms vs 1/16; sits on 1/12 -7 ms) — author to t_s; snare@172.620 s (step 11, -37 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; snare@173.032 s (step 15, -39 ms vs 1/16; sits on 1/12 -4 ms) — author to t_s; lead@171.549 s (step 0, +30 ms vs 1/16; sits on 1/32 -22 ms) — author to t_s; lead@172.202 s (step 7, -41 ms vs 1/16; sits on 1/12 -7 ms) — author to t_s

```
104    173.174  kick   6......8....7...  1/4
                snare  x3.2.3.xx..3x3.3
                wub    .7..x..41.......
                vocal  .....x..........
                lead   x......5..x.1...
```

> kick@173.851 s (step 7, -48 ms vs 1/16; sits on 1/32 +4 ms) — author to t_s; snare@173.308 s (step 1, +30 ms vs 1/16; sits on 1/12 -4 ms) — author to t_s; snare@173.436 s (step 3, -49 ms vs 1/16; sits on 1/32 +3 ms) — author to t_s; snare@173.723 s (step 5, +31 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; snare@173.857 s (step 7, -42 ms vs 1/16; sits on 1/12 -8 ms) — author to t_s; snare@174.277 s (step 11, -35 ms vs 1/16; sits on 1/12 -0 ms) — author to t_s; snare@174.550 s (step 13, +31 ms vs 1/16; sits on 1/12 -4 ms) — author to t_s; snare@174.690 s (step 15, -37 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; wub@173.865 s (step 7, -33 ms vs 1/16; sits on 1/12 +1 ms) — author to t_s; vocal@173.650 s (step 5, -41 ms vs 1/16; sits on 1/24 -7 ms) — author to t_s; lead@173.857 s (step 7, -42 ms vs 1/16; sits on 1/12 -8 ms) — author to t_s; lead@174.161 s (step 10, -48 ms vs 1/16; sits on 1/32 +4 ms) — author to t_s

```
105    174.830  kick   ............x...  1/4
                snare  23.333.3x..3x3.3
                wub    x...x...1....x..
                vocal  ................
                lead   38..6...1.......
```

> snare@174.965 s (step 1, +32 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@175.102 s (step 3, -38 ms vs 1/16; sits on 1/12 -4 ms) — author to t_s; snare@175.377 s (step 5, +31 ms vs 1/16; sits on 1/12 -4 ms) — author to t_s; snare@175.517 s (step 7, -37 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@175.932 s (step 11, -36 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s; snare@176.208 s (step 13, +33 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s; snare@176.344 s (step 15, -37 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; lead@174.965 s (step 1, +32 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s

```
106    176.485  kick   x.....6.....7...  1/4
                snare  x3.333.xx..3x3.3
                wub    .6..5..6.....3..
                vocal  ................
                lead   6......32...6..6
```

> kick@177.157 s (step 6, +51 ms vs 1/16; sits on 1/32 -0 ms) — author to t_s; snare@176.620 s (step 1, +32 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; snare@176.759 s (step 3, -36 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@177.035 s (step 5, +33 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@177.168 s (step 7, -41 ms vs 1/16; sits on 1/12 -6 ms) — author to t_s; snare@177.586 s (step 11, -36 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@177.862 s (step 13, +32 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@178.001 s (step 15, -35 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s; wub@177.160 s (step 7, -49 ms vs 1/16; sits on 1/32 +2 ms) — author to t_s; lead@177.168 s (step 7, -41 ms vs 1/16; sits on 1/12 -6 ms) — author to t_s; lead@178.001 s (step 15, -35 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s

```
107    178.140  kick   ................  
                snare  23.333.3x..333.3
                wub    4...4...........
                vocal  ........x...x.x.
                lead   .6..7.74....3...
```

> snare@178.277 s (step 1, +34 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s; snare@178.413 s (step 3, -37 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@178.689 s (step 5, +32 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@178.828 s (step 7, -36 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s; snare@179.244 s (step 11, -34 ms vs 1/16; sits on 1/12 +0 ms) — author to t_s; snare@179.511 s (step 13, +26 ms vs 1/16; sits on 1/12 -9 ms) — author to t_s; snare@179.656 s (step 15, -36 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s; vocal@179.624 s (step 14, +36 ms vs 1/16; sits on 1/32 -16 ms) — author to t_s; lead@178.277 s (step 1, +34 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s; lead@178.828 s (step 7, -36 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s

```
108    179.795  kick   6...........6...  1/4
                snare  x3.2.3.3x..3x3.3
                wub    .7..x...2....7..
                vocal  .....x..........
                lead   6.......3...16.5
```

> snare@179.929 s (step 1, +30 ms vs 1/16; sits on 1/12 -4 ms) — author to t_s; snare@180.068 s (step 3, -38 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; snare@180.344 s (step 5, +31 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; snare@180.483 s (step 7, -36 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@180.898 s (step 11, -35 ms vs 1/16; sits on 1/12 -0 ms) — author to t_s; snare@181.171 s (step 13, +31 ms vs 1/16; sits on 1/12 -4 ms) — author to t_s; snare@181.310 s (step 15, -37 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; wub@179.870 s (step 1, -28 ms vs 1/16; sits on 1/24 +6 ms) — author to t_s; vocal@180.271 s (step 5, -41 ms vs 1/16; sits on 1/24 -7 ms) — author to t_s; lead@181.310 s (step 15, -37 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s

```
109    181.450  kick   .......x......6.  1/4
                snare  23.333.xx..333.x
                wub    x...x..82...x..7
                vocal  ................
                lead   .7..5..5....6..2
```

> kick@182.950 s (step 14, +52 ms vs 1/16; sits on 1/32 -0 ms) — author to t_s; snare@181.586 s (step 1, +32 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@181.722 s (step 3, -38 ms vs 1/16; sits on 1/12 -4 ms) — author to t_s; snare@181.998 s (step 5, +30 ms vs 1/16; sits on 1/12 -4 ms) — author to t_s; snare@182.131 s (step 7, -43 ms vs 1/16; sits on 1/12 -8 ms) — author to t_s; snare@182.552 s (step 11, -36 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s; snare@182.828 s (step 13, +33 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s; snare@182.959 s (step 15, -43 ms vs 1/16; sits on 1/32 +8 ms) — author to t_s; wub@181.476 s (step 0, +25 ms vs 1/16; sits on off +25 ms) — author to t_s; wub@182.123 s (step 7, -52 ms vs 1/16; sits on 1/32 +0 ms) — author to t_s; wub@182.962 s (step 15, -40 ms vs 1/16; sits on 1/12 -6 ms) — author to t_s; lead@181.586 s (step 1, +32 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; lead@182.134 s (step 7, -40 ms vs 1/16; sits on 1/12 -6 ms) — author to t_s; lead@182.962 s (step 15, -40 ms vs 1/16; sits on 1/12 -6 ms) — author to t_s

```
110    183.105  kick   x...........7...  1/4
                snare  x3.333.3x..3x3.3
                wub    .6..6...1...1...
                vocal  ................
                lead   xxx.7.66....7...
```

> snare@183.240 s (step 1, +31 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; snare@183.380 s (step 3, -36 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@183.655 s (step 5, +33 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@183.792 s (step 7, -38 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; snare@184.207 s (step 11, -36 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@184.482 s (step 13, +32 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@184.622 s (step 15, -35 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s; lead@183.072 s (step 0, -34 ms vs 1/16; sits on 1/32 +18 ms) — author to t_s; lead@183.240 s (step 1, +31 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; lead@183.345 s (step 2, +32 ms vs 1/16; sits on 1/32 -19 ms) — author to t_s; lead@183.690 s (step 6, -36 ms vs 1/16; sits on 1/32 +16 ms) — author to t_s; lead@183.792 s (step 7, -38 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s

```
111    184.761  kick   .......7........  
                snare  23.333.xx..333.3
                wub    6...6..5........
                vocal  ............x.x.
                lead   ..x.5..2........
```

> kick@185.435 s (step 7, -50 ms vs 1/16; sits on 1/32 +2 ms) — author to t_s; snare@184.898 s (step 1, +34 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s; snare@185.034 s (step 3, -37 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@185.310 s (step 5, +32 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@185.443 s (step 7, -41 ms vs 1/16; sits on 1/12 -7 ms) — author to t_s; snare@185.864 s (step 11, -34 ms vs 1/16; sits on 1/12 +0 ms) — author to t_s; snare@186.134 s (step 13, +29 ms vs 1/16; sits on 1/12 -6 ms) — author to t_s; snare@186.276 s (step 15, -36 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; wub@185.438 s (step 7, -47 ms vs 1/16; sits on 1/32 +4 ms) — author to t_s; vocal@186.244 s (step 14, +36 ms vs 1/16; sits on 1/32 -16 ms) — author to t_s; lead@185.005 s (step 2, +38 ms vs 1/16; sits on 1/32 -14 ms) — author to t_s; lead@185.443 s (step 7, -41 ms vs 1/16; sits on 1/12 -7 ms) — author to t_s


### tail

```
bar    t0       lane   0123456789abcdef   LFO
```

```
112    186.416  kick   ................  
                snare  ................
                wub    ................
                vocal  x....x.......2..
                lead   ................
```

> vocal@186.450 s (step 0, +35 ms vs 1/16; sits on 1/32 -17 ms) — author to t_s; vocal@186.889 s (step 5, -44 ms vs 1/16; sits on 1/32 +7 ms) — author to t_s; vocal@187.722 s (step 13, -39 ms vs 1/16; sits on 1/24 -4 ms) — author to t_s

