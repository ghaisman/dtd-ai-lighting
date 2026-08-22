# INZO - Overthinker · LANE SHEET

**Generated** 2026-08-21T14:07:16 by `tools/transcribe_lanes.py` · **grid** 90.0000 BPM, bar 2.6666 s, 1/16 0.1667 s, downbeat0 0.0013 s (verbatim from the annex, never re-estimated).

This is the note-resolution transcription the choreography is authored against (RL-BRIEF §4.7, L5). Every step string below is directly copy-pasteable into a `lasers.pattern` cue's `steps` field.

## How to read it

| symbol | meaning |
|---|---|
| `.` | rest |
| `x` | full hit at the lane's `hit` value (`lvl` >= 0.85) |
| `1`–`9` | scaled hit — `base + (hit − base)·n/9`, n = the onset's measured LOUDNESS `lvl` (its band level between the lane's gate and its p98), not the detector's excitement |
| `+` | **two onsets in one 16th slot** — 32nd activity; the exact times are in §4 |

A bar row is 16 characters = one bar of 4/4 at 90.000 BPM (4 beats, 16 sixteenths, one step = 166.7 ms). The BEAT columns are 0/4/8/12; every other column is an off-beat sixteenth.

**Off-grid law (RL-BRIEF L11).** Any onset whose residual exceeds 25 ms is authored to `at.t_s`, not to the step. Those are listed per bar in §4 and flagged `offgrid` in the annex.

## 1. Method agreement — what you are trusting

* **M1** — band superflux on the raw mix (this file, 344.531 fps, per-lane 1024/2048 window)
* **M2** — band superflux on the htdemucs stem (this file, 344.531 fps)
* **M3** — madmom CNNOnsetProcessor on the htdemucs stem (.venv-mm, 100 fps)
* **M4** — madmom CNNOnsetProcessor on the raw mix — referee only

An onset is published only when ≥ 2 of M1/M2/M3 fire within 40 ms. M1 and M3 share no code and no pre-processing.

| lane | published | 3/3 high | 2/3 med | 1 strong (low) | mean agree | 3/3 % | median inter-method spread | median &#124;res&#124; vs 1/16 | off the 1/16 step | truly off-grid | rejected |
|---|---|---|---|---|---|---|---|---|---|---|---|
| **kick** | 226 | 109 | 117 | 0 | 2.48 | 48.2 | 10.4 ms | 24.8 ms | 110 (48.7 %) | 41 (18.1 %) | 750 |
| **snare** | 280 | 142 | 138 | 0 | 2.51 | 50.7 | 2.9 ms | 4.8 ms | 89 (31.8 %) | 15 (5.4 %) | 411 |
| **wub** | 364 | 153 | 211 | 0 | 2.42 | 42.0 | 9.2 ms | 31.5 ms | 209 (57.4 %) | 59 (16.2 %) | 702 |
| **vocal** | 327 | 245 | 82 | 0 | 2.75 | 74.9 | 5.5 ms | 36.4 ms | 214 (65.4 %) | 71 (21.7 %) | 139 |
| **lead** | 375 | 180 | 195 | 0 | 2.48 | 48.0 | 3.9 ms | 27.5 ms | 200 (53.3 %) | 56 (14.9 %) | 498 |

**Where the notes actually sit.** A hit on a 32nd is 42 ms off the 1/16 grid by construction — that is a subdivision, not sloppiness. The `sub` column below is the finest authorable position each onset matches (1/64 is never a candidate: RL-fixture-envelope §3.6). "Truly off-grid" above means off EVERY one of them — those are the hits RL-BRIEF L11 wants authored to `at.t_s`.

| lane | on 1/16 | on 1/12 (8th T) | on 1/24 (16th T) | on 1/32 | off everything | median &#124;res&#124; vs its own subdivision |
|---|---|---|---|---|---|---|
| kick | 103 | 44 | 15 | 23 | 41 | 12.4 ms |
| snare | 159 | 67 | 19 | 20 | 15 | 3.6 ms |
| wub | 143 | 71 | 36 | 55 | 59 | 11.9 ms |
| vocal | 107 | 47 | 31 | 71 | 71 | 12.7 ms |
| lead | 156 | 77 | 36 | 50 | 56 | 8.2 ms |

| lane | role in the lane map (RL-BRIEF L5) | raw detections M1 / M2 / M3 |
|---|---|---|
| kick | T1 aperture stab (RL-BRIEF L5) | 976 / 242 / 120 |
| snare | T3 gate chop | 682 / 288 / 159 |
| wub | T2 size_follow / T1 stab | 804 / 542 / 260 |
| vocal | T6 yflip cut / freeze boundary | 323 / 321 / 549 |
| lead | T4 colour stab / T5 x-step | 659 / 264 / 589 |

## 2. Landmark cross-checks (the annex wins, always)

| check | result | detail |
|---|---|---|
| impact 69.335 s answered (+-60 ms) | PASS | kick at 69.335 s (-0 ms) |
| impact 90.668 s answered (+-60 ms) | PASS | kick at 90.671 s (+3 ms) |
| impact 181.335 s answered (+-60 ms) | PASS | wub at 181.327 s (-8 ms) |
| impact 202.728 s answered (+-60 ms) | PASS | lead at 202.725 s (-3 ms) |
| pickup 202.501 s present | PASS | snare at 202.493 s (-8 ms) |
| verified gap 181.020-181.322 s stays empty | PASS | clear |
| every verified speech landmark is covered by a measured vocal-dominant phrase | PASS | all 9 covered by 37 phrases (119.6 s of vocal-dominant audio) |
| measured phrase edges land on the annex's speech_start / speech_end landmarks | PASS | worst edge error 1.590 s; [('speech_start', 0.05, 0.655), ('speech_start', 118.372, 0.052), ('speech_end', 138.295, 0.177), ('speech_start', 179.85, 0.058), ('speech_end', 181.013, 0.047), ('speech_start', 226.662, 1.59), ('speech_end', 245.306, 0.106)] |
| kick lane's busiest drop slots are the beats | PASS | modal slot 0; top 4 slots [0, 12, 4, 8]; on-beat share 45 % |
| snare lane's busiest drop slots are the beats | PASS | modal slot 4; top 4 slots [4, 0, 12, 8]; on-beat share 46 % |

## 3. Coverage and density per section (what L4 is priced against)

| section | t0 | bars | onsets | onsets/bar | beats touched | kick/bar | snare/bar | wub/bar | vocal/bar | lead/bar | mean agree |
|---|---|---|---|---|---|---|---|---|---|---|---|
| intro_speech | 0.001 | 2.0 | 2 | 1.00 | 12.5 % | 0.00 | 0.00 | 0.00 | 0.50 | 0.50 | 2.00 |
| pad_speech | 5.334 | 8.0 | 80 | 10.00 | 81.2 % | 0.00 | 0.00 | 0.12 | 7.75 | 2.12 | 2.67 |
| groove_speech | 26.667 | 8.0 | 114 | 14.25 | 96.9 % | 0.00 | 0.00 | 3.88 | 5.63 | 4.75 | 2.34 |
| build1 | 48.000 | 8.0 | 163 | 20.38 | 96.9 % | 1.13 | 5.50 | 3.63 | 5.38 | 4.75 | 2.31 |
| drop1 | 69.333 | 8.0 | 194 | 24.25 | 97.0 % | 5.75 | 6.25 | 6.62 | 0.75 | 4.87 | 2.63 |
| drop1b | 90.666 | 9.0 | 224 | 24.89 | 97.2 % | 6.44 | 5.56 | 5.33 | 0.00 | 7.56 | 2.56 |
| breakdown | 114.665 | 9.0 | 78 | 8.67 | 80.6 % | 0.00 | 0.00 | 0.00 | 7.11 | 1.56 | 2.55 |
| return | 138.664 | 8.0 | 98 | 12.25 | 87.9 % | 0.00 | 0.00 | 4.50 | 5.25 | 2.50 | 2.34 |
| build2 | 159.997 | 8.0 | 133 | 16.63 | 84.4 % | 1.13 | 5.25 | 3.50 | 3.25 | 3.50 | 2.39 |
| drop2 | 181.330 | 8.0 | 200 | 25.00 | 100.0 % | 5.25 | 5.75 | 7.62 | 1.00 | 5.37 | 2.64 |
| drop2b | 202.663 | 9.5 | 232 | 24.46 | 97.4 % | 5.59 | 5.06 | 7.07 | 0.11 | 6.64 | 2.45 |
| outro | 227.950 | 6.5 | 32 | 4.91 | 55.6 % | 0.00 | 0.00 | 0.00 | 4.45 | 0.46 | 2.40 |
| tail | 245.328 | 8.5 | 22 | 2.59 | 28.6 % | 1.06 | 0.00 | 1.18 | 0.00 | 0.35 | 2.18 |

### 3.1 wub LFO rate segments (RL-BRIEF L7e — the size lane must follow these)

| bars | t0 | t1 | rate | onsets | confidence |
|---|---|---|---|---|---|
| 11–11 | 29.334 | 32.000 | **1/4T** | 3 | med |
| 12–12 | 32.000 | 34.667 | **1/4** | 2 | high |
| 13–13 | 34.667 | 37.334 | **1/4T** | 2 | med |
| 19–19 | 50.667 | 53.333 | **1/4** | 2 | high |
| 21–21 | 56.000 | 58.666 | **1/4** | 5 | high |
| 22–22 | 58.666 | 61.333 | **1/8** | 4 | low |
| 25–32 | 66.666 | 87.999 | **1/4** | 56 | low |
| 35–35 | 93.332 | 95.999 | **1/4** | 4 | high |
| 39–41 | 103.999 | 111.998 | **1/4** | 28 | low |
| 54–54 | 143.997 | 146.664 | **1/4** | 2 | high |
| 56–56 | 149.331 | 151.997 | **1/8** | 7 | med |
| 57–57 | 151.997 | 154.664 | **1/4** | 8 | low |
| 63–63 | 167.997 | 170.663 | **1/4** | 1 | low |
| 71–73 | 189.329 | 197.329 | **1/4** | 26 | low |
| 77–77 | 205.329 | 207.996 | **1/4** | 6 | med |
| 80–80 | 213.329 | 215.995 | **1/4** | 6 | med |
| 82–83 | 218.662 | 223.995 | **1/4** | 19 | low |
| 94–95 | 250.661 | 255.994 | **1/4** | 2 | low |

## 4. The groove map — where the notes actually sit

Median residual (raw − 1/16 step) per 16th slot, drops only. Slot 0/4/8/12 are the beats. A large residual on an off-slot is the track's own feel, not detector noise: this drop leans on 8th triplets (the 1/12 column in §1) and the odd slots pull tens of milliseconds. **Author a tick on one of those slots to `t_s`, not to the step.**

| lane | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 | 14 | 15 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| kick | +4<br>n=26 | -27<br>n=13 | +0<br>n=5 | -13<br>n=4 | -11<br>n=21 | +26<br>n=8 | +34<br>n=8 | -27<br>n=7 | -10<br>n=20 | -3<br>n=13 | +18<br>n=5 | -33<br>n=12 | +4<br>n=22 | +45<br>n=9 | +16<br>n=10 | -48<br>n=16 |
| snare | -4<br>n=23 | +47<br>n=7 | +41<br>n=3 | -49<br>n=4 | -3<br>n=24 | +32<br>n=6 | -4<br>n=7 | -45<br>n=6 | -4<br>n=21 | +52<br>n=7 | -4<br>n=8 | -4<br>n=17 | -5<br>n=21 | +53<br>n=12 | -3<br>n=12 | -32<br>n=16 |
| wub | -3<br>n=16 | -23<br>n=14 | +28<br>n=2 | -31<br>n=11 | -3<br>n=16 | +6<br>n=19 | +15<br>n=20 | -36<br>n=14 | -5<br>n=16 | +42<br>n=19 | +16<br>n=12 | -22<br>n=16 | +2<br>n=13 | +48<br>n=13 | +12<br>n=16 | +11<br>n=12 |
| vocal | -40<br>n=1 | +18<br>n=1 | · | -6<br>n=1 | -23<br>n=1 | +14<br>n=2 | · | -52<br>n=2 | +0<br>n=3 | +57<br>n=2 | · | · | +16<br>n=2 | · | · | · |
| lead | -4<br>n=22 | +22<br>n=9 | +1<br>n=8 | -26<br>n=11 | +24<br>n=4 | +26<br>n=18 | +28<br>n=15 | -37<br>n=17 | +1<br>n=10 | +64<br>n=15 | +18<br>n=12 | -41<br>n=20 | +7<br>n=14 | +53<br>n=13 | +14<br>n=14 | -34<br>n=11 |

## 5. The bars

Bars are numbered from the annex's downbeat0. `LFO` is the wub rate in force for that bar.


### intro_speech

```
bar    t0       lane   0123456789abcdef   LFO
```


### pad_speech

```
bar    t0       lane   0123456789abcdef   LFO
```

```
2      5.334    kick   ................  
                snare  ................
                wub    ................
                vocal  7...6.6..xx.xx.x
                lead   5...4....1...5..
```

> vocal@6.043 s (step 4, +42 ms vs 1/16; sits on off -42 ms) — author to t_s; vocal@6.751 s (step 9, -83 ms vs 1/16; sits on 1/32 +0 ms) — author to t_s; vocal@6.972 s (step 10, -29 ms vs 1/16; sits on off -29 ms) — author to t_s; vocal@7.285 s (step 12, -49 ms vs 1/16; sits on off +34 ms) — author to t_s; lead@6.043 s (step 4, +42 ms vs 1/16; sits on off -42 ms) — author to t_s; lead@6.769 s (step 9, -66 ms vs 1/16; sits on 1/24 -10 ms) — author to t_s; lead@7.422 s (step 13, -79 ms vs 1/16; sits on 1/32 +4 ms) — author to t_s

```
3      8.001    kick   ................  
                snare  ................
                wub    ................
                vocal  .5x.x7.3......xx
                lead   ...1.1..........
```

> vocal@8.092 s (step 1, -76 ms vs 1/16; sits on 1/32 +8 ms) — author to t_s; vocal@8.748 s (step 4, +80 ms vs 1/16; sits on 1/32 -3 ms) — author to t_s; vocal@8.893 s (step 5, +59 ms vs 1/16; sits on 1/12 +3 ms) — author to t_s; lead@8.574 s (step 3, +73 ms vs 1/16; sits on 1/32 -10 ms) — author to t_s; lead@8.876 s (step 5, +41 ms vs 1/16; sits on 1/12 -14 ms) — author to t_s

```
4      10.668   kick   ................  
                snare  ................
                wub    ................
                vocal  xxx+.xx5x6....4.
                lead   5......1........
```

> vocal@10.696 s (step 0, +28 ms vs 1/16; sits on off +28 ms) — author to t_s; vocal@11.117 s (step 3, -51 ms vs 1/16; sits on 1/12 +4 ms) — author to t_s; vocal@11.250 s (step 3, +82 ms vs 1/16; sits on 1/32 -1 ms) — author to t_s; vocal@11.450 s (step 5, -51 ms vs 1/16; sits on 1/24 +5 ms) — author to t_s; vocal@11.697 s (step 6, +29 ms vs 1/16; sits on off +29 ms) — author to t_s; vocal 2nd onset in slot 3 @11.250 s

```
5      13.334   kick   ................  
                snare  ................
                wub    ................
                vocal  3...5.....1x...x
                lead   ..........1.....
```

> vocal@13.256 s (step 0, -79 ms vs 1/16; sits on 1/32 +5 ms) — author to t_s; vocal@14.925 s (step 10, -76 ms vs 1/16; sits on 1/32 +7 ms) — author to t_s; vocal@15.102 s (step 11, -66 ms vs 1/16; sits on 1/12 -10 ms) — author to t_s; vocal@15.868 s (step 15, +34 ms vs 1/16; sits on 1/24 -22 ms) — author to t_s

```
6      16.001   kick   ................  
                snare  ................
                wub    ................
                vocal  ..6x7x..54......
                lead   3..1.1..2.......
```

> vocal@16.451 s (step 3, -50 ms vs 1/16; sits on 1/12 +6 ms) — author to t_s; vocal@16.782 s (step 5, -52 ms vs 1/16; sits on 1/24 +4 ms) — author to t_s; lead@16.782 s (step 5, -52 ms vs 1/16; sits on 1/24 +4 ms) — author to t_s

```
7      18.667   kick   ................  
                snare  ................
                wub    ................
                vocal  ..xx5.8xx.+7.344
                lead   ....1...........
```

> vocal@18.950 s (step 2, -50 ms vs 1/16; sits on off +33 ms) — author to t_s; vocal@19.087 s (step 3, -81 ms vs 1/16; sits on 1/32 +3 ms) — author to t_s; vocal@19.403 s (step 4, +69 ms vs 1/16; sits on 1/32 -14 ms) — author to t_s; vocal@19.734 s (step 6, +67 ms vs 1/16; sits on 1/32 -17 ms) — author to t_s; vocal@20.274 s (step 10, -60 ms vs 1/16; sits on 1/32 +23 ms) — author to t_s; vocal@20.399 s (step 10, +65 ms vs 1/16; sits on 1/32 -19 ms) — author to t_s; vocal@20.538 s (step 11, +37 ms vs 1/16; sits on 1/24 -18 ms) — author to t_s; vocal@20.869 s (step 13, +35 ms vs 1/16; sits on 1/12 -21 ms) — author to t_s; vocal@21.136 s (step 15, -31 ms vs 1/16; sits on 1/12 +24 ms) — author to t_s; lead@19.395 s (step 4, +60 ms vs 1/16; sits on 1/32 -23 ms) — author to t_s; vocal 2nd onset in slot 10 @20.399 s

```
8      21.334   kick   ................  
                snare  ................
                wub    ................
                vocal  7.......x.x..xx.
                lead   6.......1.......
```

> vocal@22.715 s (step 8, +48 ms vs 1/16; sits on off -36 ms) — author to t_s; vocal@23.055 s (step 10, +54 ms vs 1/16; sits on off -30 ms) — author to t_s; vocal@23.420 s (step 13, -80 ms vs 1/16; sits on 1/32 +3 ms) — author to t_s; vocal@23.632 s (step 14, -35 ms vs 1/16; sits on off -35 ms) — author to t_s; lead@22.718 s (step 8, +50 ms vs 1/16; sits on off -33 ms) — author to t_s

```
9      24.001   kick   ................  
                snare  ................
                wub    ................
                vocal  xx+....6.x.6x7..
                lead   ..1...1.........
```

> vocal@24.140 s (step 1, -27 ms vs 1/16; sits on off -27 ms) — author to t_s; vocal@24.271 s (step 2, -63 ms vs 1/16; sits on 1/32 +20 ms) — author to t_s; vocal@24.384 s (step 2, +50 ms vs 1/16; sits on off -33 ms) — author to t_s; vocal@25.118 s (step 7, -49 ms vs 1/16; sits on 1/12 +6 ms) — author to t_s; vocal@25.420 s (step 9, -81 ms vs 1/16; sits on 1/32 +3 ms) — author to t_s; vocal@25.794 s (step 11, -39 ms vs 1/16; sits on 1/12 +16 ms) — author to t_s; lead@24.271 s (step 2, -63 ms vs 1/16; sits on 1/32 +20 ms) — author to t_s; vocal 2nd onset in slot 2 @24.384 s


### groove_speech

```
bar    t0       lane   0123456789abcdef   LFO
```

```
10     26.667   kick   ................  
                snare  ................
                wub    6......6...666..
                vocal  ...........x.x6.
                lead   5.34.........2..
```

> wub@27.754 s (step 7, -80 ms vs 1/16; sits on 1/32 +3 ms) — author to t_s; wub@28.595 s (step 12, -72 ms vs 1/16; sits on 1/32 +12 ms) — author to t_s; wub@28.764 s (step 13, -70 ms vs 1/16; sits on 1/32 +13 ms) — author to t_s; vocal@28.584 s (step 11, +83 ms vs 1/16; sits on 1/32 -0 ms) — author to t_s; vocal@28.775 s (step 13, -59 ms vs 1/16; sits on 1/24 -3 ms) — author to t_s; vocal@28.970 s (step 14, -31 ms vs 1/16; sits on off -31 ms) — author to t_s; lead@28.778 s (step 13, -56 ms vs 1/16; sits on 1/24 -0 ms) — author to t_s

```
11     29.334   kick   ................  1/4T
                snare  ................
                wub    .........66.....
                vocal  .68.+xx7.xx.....
                lead   .4.....1..3.....
```

> wub@30.775 s (step 9, -59 ms vs 1/16; sits on 1/24 -3 ms) — author to t_s; vocal@29.710 s (step 2, +43 ms vs 1/16; sits on off -41 ms) — author to t_s; vocal@29.925 s (step 4, -76 ms vs 1/16; sits on 1/32 +8 ms) — author to t_s; vocal@30.049 s (step 4, +49 ms vs 1/16; sits on off -34 ms) — author to t_s; vocal@30.224 s (step 5, +56 ms vs 1/16; sits on 1/12 +1 ms) — author to t_s; vocal@30.366 s (step 6, +32 ms vs 1/16; sits on off +32 ms) — author to t_s; vocal@31.057 s (step 10, +56 ms vs 1/16; sits on off -27 ms) — author to t_s; lead@29.463 s (step 1, -37 ms vs 1/16; sits on 1/24 +18 ms) — author to t_s; lead@30.528 s (step 7, +28 ms vs 1/16; sits on off -28 ms) — author to t_s; lead@31.057 s (step 10, +56 ms vs 1/16; sits on off -27 ms) — author to t_s; vocal 2nd onset in slot 4 @30.049 s

```
12     32.000   kick   ................  1/4
                snare  ................
                wub    6.......3....3..
                vocal  ......xx.6..x8..
                lead   5...4.2..+2..2.3
```

> wub@33.387 s (step 8, +54 ms vs 1/16; sits on off -30 ms) — author to t_s; wub@34.238 s (step 13, +71 ms vs 1/16; sits on 1/32 -13 ms) — author to t_s; vocal@33.048 s (step 6, +47 ms vs 1/16; sits on off -36 ms) — author to t_s; vocal@33.239 s (step 7, +72 ms vs 1/16; sits on 1/32 -11 ms) — author to t_s; vocal@33.559 s (step 9, +58 ms vs 1/16; sits on 1/12 +3 ms) — author to t_s; vocal@33.974 s (step 12, -27 ms vs 1/16; sits on off -27 ms) — author to t_s; vocal@34.197 s (step 13, +30 ms vs 1/16; sits on off -25 ms) — author to t_s; lead@33.074 s (step 6, +74 ms vs 1/16; sits on 1/32 -10 ms) — author to t_s; lead@33.434 s (step 9, -67 ms vs 1/16; sits on 1/24 -11 ms) — author to t_s; lead@33.562 s (step 9, +61 ms vs 1/16; sits on 1/12 +6 ms) — author to t_s; lead@33.721 s (step 10, +54 ms vs 1/16; sits on off -29 ms) — author to t_s; lead@34.200 s (step 13, +33 ms vs 1/16; sits on 1/12 -22 ms) — author to t_s; lead@34.421 s (step 15, -80 ms vs 1/16; sits on 1/32 +4 ms) — author to t_s; lead 2nd onset in slot 9 @33.562 s

```
13     34.667   kick   ................  1/4T
                snare  ................
                wub    ...........33...
                vocal  ................
                lead   ....4.......4...
```

> wub@36.731 s (step 12, +64 ms vs 1/16; sits on 1/32 -19 ms) — author to t_s

```
14     37.334   kick   ................  
                snare  ................
                wub    5.......4....5..
                vocal  ....xx2x.xx27.x7
                lead   ..4......3334.1+
```

> wub@38.626 s (step 8, -40 ms vs 1/16; sits on off -40 ms) — author to t_s; wub@39.430 s (step 13, -70 ms vs 1/16; sits on 1/32 +14 ms) — author to t_s; vocal@38.380 s (step 6, +46 ms vs 1/16; sits on off -37 ms) — author to t_s; vocal@38.539 s (step 7, +39 ms vs 1/16; sits on 1/24 -16 ms) — author to t_s; vocal@39.137 s (step 11, -30 ms vs 1/16; sits on off +26 ms) — author to t_s; vocal@39.593 s (step 14, -74 ms vs 1/16; sits on 1/32 +9 ms) — author to t_s; lead@39.140 s (step 11, -27 ms vs 1/16; sits on off -27 ms) — author to t_s; lead@39.596 s (step 14, -71 ms vs 1/16; sits on 1/32 +12 ms) — author to t_s; lead@39.790 s (step 15, -43 ms vs 1/16; sits on 1/12 +12 ms) — author to t_s; lead@39.909 s (step 15, +76 ms vs 1/16; sits on 1/32 -8 ms) — author to t_s; lead 2nd onset in slot 15 @39.909 s

```
15     40.000   kick   ................  
                snare  ................
                wub    5..5.5...5.5.5.5
                vocal  ...........xxxx.
                lead   ....5......42.2.
```

> wub@39.921 s (step 0, -79 ms vs 1/16; sits on 1/32 +4 ms) — author to t_s; wub@40.426 s (step 3, -74 ms vs 1/16; sits on 1/32 +9 ms) — author to t_s; wub@41.781 s (step 11, -52 ms vs 1/16; sits on 1/12 +3 ms) — author to t_s; wub@42.214 s (step 13, +47 ms vs 1/16; sits on 1/12 -8 ms) — author to t_s; wub@42.472 s (step 15, -28 ms vs 1/16; sits on off +28 ms) — author to t_s; vocal@41.755 s (step 11, -78 ms vs 1/16; sits on 1/32 +5 ms) — author to t_s; vocal@42.136 s (step 13, -31 ms vs 1/16; sits on 1/24 +24 ms) — author to t_s; vocal@42.286 s (step 14, -47 ms vs 1/16; sits on off +36 ms) — author to t_s; lead@41.781 s (step 11, -52 ms vs 1/16; sits on 1/12 +3 ms) — author to t_s; lead@41.944 s (step 12, -56 ms vs 1/16; sits on off +27 ms) — author to t_s; lead@42.289 s (step 14, -44 ms vs 1/16; sits on off +39 ms) — author to t_s

```
16     42.667   kick   ................  
                snare  ................
                wub    76.6..6....6...6
                vocal  7..6xxxx7.......
                lead   5.3.322.4.......
```

> wub@43.192 s (step 3, +25 ms vs 1/16; sits on off +25 ms) — author to t_s; wub@43.616 s (step 6, -51 ms vs 1/16; sits on off +32 ms) — author to t_s; wub@44.472 s (step 11, -28 ms vs 1/16; sits on off +28 ms) — author to t_s; vocal@42.736 s (step 0, +70 ms vs 1/16; sits on 1/32 -14 ms) — author to t_s; vocal@43.108 s (step 3, -59 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; vocal@43.259 s (step 4, -75 ms vs 1/16; sits on 1/32 +9 ms) — author to t_s; vocal@43.549 s (step 5, +49 ms vs 1/16; sits on 1/12 -7 ms) — author to t_s; vocal@43.799 s (step 7, -35 ms vs 1/16; sits on 1/12 +21 ms) — author to t_s; vocal@43.929 s (step 8, -71 ms vs 1/16; sits on 1/32 +12 ms) — author to t_s; lead@42.641 s (step 0, -26 ms vs 1/16; sits on off -26 ms) — author to t_s; lead@43.073 s (step 2, +73 ms vs 1/16; sits on 1/32 -10 ms) — author to t_s; lead@43.549 s (step 5, +49 ms vs 1/16; sits on 1/12 -7 ms) — author to t_s; lead@43.929 s (step 8, -71 ms vs 1/16; sits on 1/32 +12 ms) — author to t_s

```
17     45.333   kick   ................  
                snare  ................
                wub    ...........7.7.7
                vocal  xx+..x.x.8......
                lead   4.....4...4.....
```

> wub@47.212 s (step 11, +45 ms vs 1/16; sits on 1/24 -10 ms) — author to t_s; wub@47.804 s (step 15, -29 ms vs 1/16; sits on off +26 ms) — author to t_s; vocal@45.279 s (step 0, -54 ms vs 1/16; sits on off +29 ms) — author to t_s; vocal@45.436 s (step 1, -64 ms vs 1/16; sits on 1/24 -9 ms) — author to t_s; vocal@45.601 s (step 2, -66 ms vs 1/16; sits on 1/32 +18 ms) — author to t_s; vocal@45.711 s (step 2, +45 ms vs 1/16; sits on off -39 ms) — author to t_s; vocal@46.425 s (step 7, -75 ms vs 1/16; sits on 1/32 +9 ms) — author to t_s; lead@45.282 s (step 0, -52 ms vs 1/16; sits on off +32 ms) — author to t_s; lead@46.257 s (step 6, -76 ms vs 1/16; sits on 1/32 +7 ms) — author to t_s; lead@46.945 s (step 10, -55 ms vs 1/16; sits on off +28 ms) — author to t_s; vocal 2nd onset in slot 2 @45.711 s


### build1

```
bar    t0       lane   0123456789abcdef   LFO
```

```
18     48.000   kick   1312231.........  
                snare  ................
                wub    x.....1........4
                vocal  .......xx..xx.x.
                lead   ............2...
```

> kick@48.028 s (step 0, +28 ms vs 1/16; sits on off +28 ms) — author to t_s; kick@48.141 s (step 1, -26 ms vs 1/16; sits on off -26 ms) — author to t_s; kick@48.289 s (step 2, -44 ms vs 1/16; sits on off +39 ms) — author to t_s; kick@48.469 s (step 3, -31 ms vs 1/16; sits on 1/12 +24 ms) — author to t_s; kick@48.701 s (step 4, +34 ms vs 1/16; sits on off +34 ms) — author to t_s; kick@48.805 s (step 5, -28 ms vs 1/16; sits on off +28 ms) — author to t_s; kick@48.968 s (step 6, -32 ms vs 1/16; sits on off -32 ms) — author to t_s; wub@49.049 s (step 6, +49 ms vs 1/16; sits on off -34 ms) — author to t_s; vocal@49.363 s (step 8, +29 ms vs 1/16; sits on off +29 ms) — author to t_s; vocal@49.789 s (step 11, -44 ms vs 1/16; sits on 1/12 +12 ms) — author to t_s; vocal@49.969 s (step 12, -31 ms vs 1/16; sits on off -31 ms) — author to t_s; lead@49.972 s (step 12, -28 ms vs 1/16; sits on off -28 ms) — author to t_s

```
19     50.667   kick   ................  1/4
                snare  ................
                wub    44....5.........
                vocal  .+.83.....xxxxxx
                lead   ....5.........45
```

> wub@50.585 s (step 0, -82 ms vs 1/16; sits on 1/32 +1 ms) — author to t_s; wub@50.791 s (step 1, -43 ms vs 1/16; sits on 1/24 +13 ms) — author to t_s; wub@51.606 s (step 6, -60 ms vs 1/16; sits on 1/32 +23 ms) — author to t_s; vocal@50.782 s (step 1, -51 ms vs 1/16; sits on 1/24 +4 ms) — author to t_s; vocal@50.898 s (step 1, +65 ms vs 1/16; sits on 1/12 +9 ms) — author to t_s; vocal@51.124 s (step 3, -42 ms vs 1/16; sits on 1/12 +14 ms) — author to t_s; vocal@51.258 s (step 4, -75 ms vs 1/16; sits on 1/32 +8 ms) — author to t_s; vocal@52.442 s (step 11, -58 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; vocal@52.640 s (step 12, -27 ms vs 1/16; sits on off -27 ms) — author to t_s; vocal@52.910 s (step 13, +76 ms vs 1/16; sits on 1/32 -7 ms) — author to t_s; vocal@53.069 s (step 14, +69 ms vs 1/16; sits on 1/32 -14 ms) — author to t_s; vocal@53.194 s (step 15, +28 ms vs 1/16; sits on off +28 ms) — author to t_s; lead@51.258 s (step 4, -75 ms vs 1/16; sits on 1/32 +8 ms) — author to t_s; lead@53.072 s (step 14, +72 ms vs 1/16; sits on 1/32 -11 ms) — author to t_s; lead@53.194 s (step 15, +28 ms vs 1/16; sits on off +28 ms) — author to t_s; vocal 2nd onset in slot 1 @50.898 s

```
20     53.333   kick   ................  
                snare  ................
                wub    7......44.....4.
                vocal  8.x...x.xx......
                lead   .........8..7...
```

> wub@55.586 s (step 14, -81 ms vs 1/16; sits on 1/32 +3 ms) — author to t_s; vocal@54.413 s (step 6, +80 ms vs 1/16; sits on 1/32 -3 ms) — author to t_s; vocal@54.877 s (step 9, +44 ms vs 1/16; sits on 1/12 -11 ms) — author to t_s; lead@54.767 s (step 9, -66 ms vs 1/16; sits on 1/24 -10 ms) — author to t_s

```
21     56.000   kick   ................  1/4
                snare  ................
                wub    4.........4..43.
                vocal  xx.......x..x4..
                lead   .6..x...x...x...
```

> wub@56.056 s (step 0, +56 ms vs 1/16; sits on off -27 ms) — author to t_s; wub@57.614 s (step 10, -52 ms vs 1/16; sits on off +31 ms) — author to t_s; wub@58.381 s (step 14, +48 ms vs 1/16; sits on off -36 ms) — author to t_s; vocal@56.079 s (step 0, +79 ms vs 1/16; sits on 1/32 -4 ms) — author to t_s; vocal@56.218 s (step 1, +52 ms vs 1/16; sits on 1/12 -4 ms) — author to t_s; vocal@57.423 s (step 9, -77 ms vs 1/16; sits on 1/32 +6 ms) — author to t_s; vocal@58.053 s (step 12, +53 ms vs 1/16; sits on off -30 ms) — author to t_s; vocal@58.201 s (step 13, +34 ms vs 1/16; sits on 1/12 -21 ms) — author to t_s; lead@56.105 s (step 1, -61 ms vs 1/16; sits on 1/24 -6 ms) — author to t_s

```
22     58.666   kick   ................  1/8
                snare  ....1.3.1244..54
                wub    5.5......56...5.
                vocal  x.x.xxx.x...x...
                lead   7..77.77xxxxx.x.
```

> wub@58.627 s (step 0, -39 ms vs 1/16; sits on off -39 ms) — author to t_s; wub@59.051 s (step 2, +52 ms vs 1/16; sits on off -32 ms) — author to t_s; wub@60.259 s (step 10, -74 ms vs 1/16; sits on 1/32 +9 ms) — author to t_s; vocal@58.619 s (step 0, -48 ms vs 1/16; sits on off +36 ms) — author to t_s; vocal@58.929 s (step 2, -70 ms vs 1/16; sits on 1/32 +13 ms) — author to t_s; vocal@59.562 s (step 5, +62 ms vs 1/16; sits on 1/12 +7 ms) — author to t_s; vocal@59.733 s (step 6, +67 ms vs 1/16; sits on 1/32 -16 ms) — author to t_s; vocal@60.064 s (step 8, +64 ms vs 1/16; sits on 1/32 -19 ms) — author to t_s; vocal@60.590 s (step 12, -77 ms vs 1/16; sits on 1/32 +7 ms) — author to t_s; lead@59.199 s (step 3, +33 ms vs 1/16; sits on 1/24 -23 ms) — author to t_s

```
23     61.333   kick   ................  
                snare  444553..55667.65
                wub    .5...54......3..
                vocal  .....x2xx.......
                lead   x.xxx..xx.x.x.x.
```

> wub@61.568 s (step 1, +68 ms vs 1/16; sits on 1/12 +12 ms) — author to t_s; wub@62.096 s (step 5, -70 ms vs 1/16; sits on 1/32 +13 ms) — author to t_s; wub@63.446 s (step 13, -54 ms vs 1/16; sits on 1/24 +2 ms) — author to t_s; vocal@62.447 s (step 7, -52 ms vs 1/16; sits on 1/12 +3 ms) — author to t_s; vocal@62.587 s (step 8, -80 ms vs 1/16; sits on 1/32 +4 ms) — author to t_s

```
24     64.000   kick   ................  
                snare  65548..xxxxxxxxx
                wub    6......3.3......
                vocal  x..7x.x.........
                lead   ..x.x...x.x...x.
```

> wub@65.225 s (step 7, +59 ms vs 1/16; sits on 1/24 +3 ms) — author to t_s; wub@65.428 s (step 9, -72 ms vs 1/16; sits on 1/32 +12 ms) — author to t_s

```
25     66.666   kick   .......7x.......  1/4
                snare  xxxxxxx.x.......
                wub    ...2..2........3
                vocal  ...........x..x6
                lead   x...x...........
```

> kick@67.863 s (step 7, +30 ms vs 1/16; sits on off -25 ms) — author to t_s; wub@67.129 s (step 3, -37 ms vs 1/16; sits on 1/12 +18 ms) — author to t_s; wub@69.088 s (step 15, -78 ms vs 1/16; sits on 1/32 +5 ms) — author to t_s; vocal@68.560 s (step 11, +60 ms vs 1/16; sits on 1/24 +5 ms) — author to t_s; vocal@69.030 s (step 14, +31 ms vs 1/16; sits on off +31 ms) — author to t_s; vocal@69.204 s (step 15, +38 ms vs 1/16; sits on 1/24 -18 ms) — author to t_s


### drop1

```
bar    t0       lane   0123456789abcdef   LFO
```

```
26     69.333   kick   x...6123x1.2x..3  1/4
                snare  x...x.5.x.x.x.5.
                wub    x4..xxx...x...x.
                vocal  ................
                lead   1....6x.1.x2..x.
```

> kick@70.380 s (step 6, +47 ms vs 1/16; sits on off -36 ms) — author to t_s; kick@70.862 s (step 9, +29 ms vs 1/16; sits on off -27 ms) — author to t_s; kick@71.239 s (step 11, +73 ms vs 1/16; sits on 1/32 -11 ms) — author to t_s; kick@71.912 s (step 15, +80 ms vs 1/16; sits on 1/32 -4 ms) — author to t_s; wub@69.419 s (step 1, -80 ms vs 1/16; sits on 1/32 +3 ms) — author to t_s; wub@69.973 s (step 4, -26 ms vs 1/16; sits on off -26 ms) — author to t_s; wub@70.362 s (step 6, +30 ms vs 1/16; sits on off +30 ms) — author to t_s; lead@70.371 s (step 6, +38 ms vs 1/16; sits on off +38 ms) — author to t_s; lead@71.033 s (step 10, +33 ms vs 1/16; sits on off +33 ms) — author to t_s; lead@71.692 s (step 14, +26 ms vs 1/16; sits on off +26 ms) — author to t_s

```
27     71.999   kick   x...71..x...7...  1/4
                snare  x...x.5.x.6.x...
                wub    1....6x.2.......
                vocal  ................
                lead   1....7x.1...2...
```

> snare@73.929 s (step 12, -70 ms vs 1/16; sits on 1/32 +13 ms) — author to t_s; lead@73.027 s (step 6, +28 ms vs 1/16; sits on off +28 ms) — author to t_s; lead@73.950 s (step 12, -50 ms vs 1/16; sits on off +34 ms) — author to t_s

```
28     74.666   kick   x...7...x1..7...  1/4
                snare  x...x...x.x1x.6.
                wub    ....6.x..5x...x.
                vocal  ................
                lead   6.....x..xx...x.
```

> wub@75.694 s (step 6, +28 ms vs 1/16; sits on off +28 ms) — author to t_s; lead@75.694 s (step 6, +28 ms vs 1/16; sits on off +28 ms) — author to t_s; lead@77.026 s (step 14, +27 ms vs 1/16; sits on off +27 ms) — author to t_s

```
29     77.333   kick   x...7.1.x1.x77xx  1/4
                snare  x...x..xx.xx.xxx
                wub    .4..7.7x.6x55.6.
                vocal  ................
                lead   1......+.xx...4.
```

> kick@78.376 s (step 6, +44 ms vs 1/16; sits on off -40 ms) — author to t_s; kick@78.858 s (step 9, +25 ms vs 1/16; sits on off +25 ms) — author to t_s; snare@78.460 s (step 7, -39 ms vs 1/16; sits on 1/12 +17 ms) — author to t_s; snare@79.244 s (step 11, +78 ms vs 1/16; sits on 1/32 -5 ms) — author to t_s; wub@78.373 s (step 6, +41 ms vs 1/16; sits on off +41 ms) — author to t_s; lead@78.417 s (step 7, -82 ms vs 1/16; sits on 1/32 +1 ms) — author to t_s; lead 2nd onset in slot 7 @78.518 s

```
30     79.999   kick   x...6...x...7...  1/4
                snare  x...x...x.x.x.5.
                wub    46...6x.33x..3x.
                vocal  ................
                lead   1.....x...x...x.
```

> kick@80.028 s (step 0, +28 ms vs 1/16; sits on off +28 ms) — author to t_s; wub@80.141 s (step 1, -25 ms vs 1/16; sits on off -25 ms) — author to t_s; wub@80.800 s (step 5, -33 ms vs 1/16; sits on 1/24 +23 ms) — author to t_s; wub@81.029 s (step 6, +30 ms vs 1/16; sits on off +30 ms) — author to t_s; wub@81.456 s (step 9, -44 ms vs 1/16; sits on 1/24 +12 ms) — author to t_s; lead@81.040 s (step 6, +41 ms vs 1/16; sits on off +41 ms) — author to t_s

```
31     82.666   kick   x.............57  1/4
                snare  x...........x.6.
                wub    3...xx.xxx.x667x
                vocal  ................
                lead   1.x...........2.
```

> kick@85.113 s (step 15, -53 ms vs 1/16; sits on 1/12 +3 ms) — author to t_s; wub@83.540 s (step 5, +41 ms vs 1/16; sits on 1/12 -15 ms) — author to t_s; wub@83.763 s (step 7, -69 ms vs 1/16; sits on 1/12 -14 ms) — author to t_s; wub@84.207 s (step 9, +42 ms vs 1/16; sits on 1/12 -14 ms) — author to t_s; wub@84.431 s (step 11, -68 ms vs 1/16; sits on 1/12 -13 ms) — author to t_s; wub@84.863 s (step 13, +31 ms vs 1/16; sits on 1/12 -25 ms) — author to t_s; wub@85.040 s (step 14, +41 ms vs 1/16; sits on off +41 ms) — author to t_s; wub@85.232 s (step 15, +66 ms vs 1/16; sits on 1/24 +10 ms) — author to t_s

```
32     85.332   kick   x1..6.........31  1/4
                snare  x...x...........
                wub    8...x.x.6x.x.x.x
                vocal  ................
                lead   1.....x.xx.xxx.x
```

> kick@85.525 s (step 1, +26 ms vs 1/16; sits on off +26 ms) — author to t_s; wub@86.370 s (step 6, +37 ms vs 1/16; sits on off +37 ms) — author to t_s; wub@86.898 s (step 9, +66 ms vs 1/16; sits on 1/12 +10 ms) — author to t_s; wub@87.124 s (step 11, -41 ms vs 1/16; sits on 1/12 +14 ms) — author to t_s; wub@87.580 s (step 13, +81 ms vs 1/16; sits on 1/32 -2 ms) — author to t_s; wub@87.769 s (step 15, -64 ms vs 1/16; sits on 1/12 -8 ms) — author to t_s; lead@86.370 s (step 6, +37 ms vs 1/16; sits on off +37 ms) — author to t_s; lead@86.898 s (step 9, +66 ms vs 1/16; sits on 1/12 +10 ms) — author to t_s; lead@87.124 s (step 11, -41 ms vs 1/16; sits on 1/12 +14 ms) — author to t_s; lead@87.568 s (step 13, +69 ms vs 1/16; sits on 1/12 +14 ms) — author to t_s; lead@87.792 s (step 15, -41 ms vs 1/16; sits on 1/12 +15 ms) — author to t_s

```
33     87.999   kick   x..........xx..x  
                snare  x...6x.xxx.+x..x
                wub    3...............
                vocal  .x..xx.7xx......
                lead   ...........13...
```

> kick@89.768 s (step 11, -64 ms vs 1/16; sits on 1/12 -8 ms) — author to t_s; kick@89.934 s (step 12, -65 ms vs 1/16; sits on 1/32 +18 ms) — author to t_s; kick@90.439 s (step 15, -60 ms vs 1/16; sits on 1/12 -4 ms) — author to t_s; snare@88.883 s (step 5, +51 ms vs 1/16; sits on 1/12 -5 ms) — author to t_s; snare@89.107 s (step 7, -59 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; snare@89.551 s (step 9, +52 ms vs 1/16; sits on 1/12 -4 ms) — author to t_s; snare@89.774 s (step 11, -58 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; snare@89.884 s (step 11, +52 ms vs 1/16; sits on 1/24 -3 ms) — author to t_s; snare@90.442 s (step 15, -57 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; wub@88.050 s (step 0, +51 ms vs 1/16; sits on off -32 ms) — author to t_s; vocal@88.886 s (step 5, +54 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; vocal@89.109 s (step 7, -56 ms vs 1/16; sits on 1/12 -0 ms) — author to t_s; vocal@89.577 s (step 9, +78 ms vs 1/16; sits on 1/32 -5 ms) — author to t_s; lead@89.774 s (step 11, -58 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; lead@89.940 s (step 12, -59 ms vs 1/16; sits on 1/32 +24 ms) — author to t_s; snare 2nd onset in slot 11 @89.884 s


### drop1b

```
bar    t0       lane   0123456789abcdef   LFO
```

```
34     90.666   kick   xx..x7.xx+.xx4x.  
                snare  x...x.6.x...x...
                wub    ...7............
                vocal  ................
                lead   .7xx.8.x.x.x..x.
```

> kick@90.778 s (step 1, -54 ms vs 1/16; sits on 1/24 +2 ms) — author to t_s; kick@91.577 s (step 5, +78 ms vs 1/16; sits on 1/32 -6 ms) — author to t_s; kick@91.803 s (step 7, -29 ms vs 1/16; sits on off +26 ms) — author to t_s; kick@92.111 s (step 9, -55 ms vs 1/16; sits on 1/24 +1 ms) — author to t_s; kick@92.247 s (step 9, +82 ms vs 1/16; sits on 1/32 -2 ms) — author to t_s; kick@92.468 s (step 11, -31 ms vs 1/16; sits on 1/12 +24 ms) — author to t_s; kick@92.877 s (step 13, +45 ms vs 1/16; sits on 1/12 -11 ms) — author to t_s; kick@93.028 s (step 14, +29 ms vs 1/16; sits on off +29 ms) — author to t_s; snare@91.588 s (step 6, -77 ms vs 1/16; sits on 1/32 +6 ms) — author to t_s; wub@91.194 s (step 3, +28 ms vs 1/16; sits on off -28 ms) — author to t_s; lead@90.775 s (step 1, -57 ms vs 1/16; sits on 1/24 -1 ms) — author to t_s; lead@91.220 s (step 3, +54 ms vs 1/16; sits on 1/24 -2 ms) — author to t_s; lead@91.571 s (step 5, +72 ms vs 1/16; sits on 1/32 -11 ms) — author to t_s; lead@91.783 s (step 7, -50 ms vs 1/16; sits on 1/12 +6 ms) — author to t_s; lead@92.230 s (step 9, +64 ms vs 1/16; sits on 1/12 +9 ms) — author to t_s; lead@92.450 s (step 11, -49 ms vs 1/16; sits on 1/12 +7 ms) — author to t_s; kick 2nd onset in slot 9 @92.247 s

```
35     93.332   kick   xx..x3.3xx..x..x  1/4
                snare  x...x...x...xx.x
                wub    ...x.6.x.3......
                vocal  ................
                lead   1xx+.x.x....17..
```

> kick@93.446 s (step 1, -53 ms vs 1/16; sits on 1/24 +3 ms) — author to t_s; kick@94.244 s (step 5, +79 ms vs 1/16; sits on 1/32 -5 ms) — author to t_s; kick@94.470 s (step 7, -28 ms vs 1/16; sits on off +27 ms) — author to t_s; kick@94.778 s (step 9, -54 ms vs 1/16; sits on 1/24 +2 ms) — author to t_s; kick@95.765 s (step 15, -67 ms vs 1/16; sits on 1/12 -12 ms) — author to t_s; snare@95.263 s (step 12, -69 ms vs 1/16; sits on 1/32 +14 ms) — author to t_s; snare@95.553 s (step 13, +54 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s; snare@95.776 s (step 15, -56 ms vs 1/16; sits on 1/12 +0 ms) — author to t_s; wub@93.861 s (step 3, +29 ms vs 1/16; sits on off -27 ms) — author to t_s; wub@94.232 s (step 5, +67 ms vs 1/16; sits on 1/12 +11 ms) — author to t_s; wub@94.450 s (step 7, -49 ms vs 1/16; sits on 1/12 +7 ms) — author to t_s; wub@94.755 s (step 9, -77 ms vs 1/16; sits on 1/32 +6 ms) — author to t_s; lead@93.777 s (step 3, -55 ms vs 1/16; sits on 1/12 +0 ms) — author to t_s; lead@93.887 s (step 3, +55 ms vs 1/16; sits on 1/24 -1 ms) — author to t_s; lead@94.238 s (step 5, +73 ms vs 1/16; sits on 1/32 -11 ms) — author to t_s; lead@94.450 s (step 7, -49 ms vs 1/16; sits on 1/12 +7 ms) — author to t_s; lead@95.283 s (step 12, -49 ms vs 1/16; sits on off +34 ms) — author to t_s; lead@95.553 s (step 13, +54 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s; lead 2nd onset in slot 3 @93.887 s

```
36     95.999   kick   x.......x..1x...  
                snare  x...x...x..3x...
                wub    ...x.....xxx6...
                vocal  ................
                lead   6..x.xxx.+xx2..+
```

> kick@96.026 s (step 0, +27 ms vs 1/16; sits on off +27 ms) — author to t_s; kick@97.791 s (step 11, -41 ms vs 1/16; sits on 1/12 +14 ms) — author to t_s; kick@98.026 s (step 12, +27 ms vs 1/16; sits on off +27 ms) — author to t_s; snare@97.753 s (step 11, -79 ms vs 1/16; sits on 1/32 +4 ms) — author to t_s; wub@96.435 s (step 3, -63 ms vs 1/16; sits on 1/12 -8 ms) — author to t_s; wub@97.556 s (step 9, +57 ms vs 1/16; sits on 1/12 +2 ms) — author to t_s; wub@97.791 s (step 11, -41 ms vs 1/16; sits on 1/12 +14 ms) — author to t_s; lead@96.462 s (step 3, -37 ms vs 1/16; sits on 1/12 +18 ms) — author to t_s; lead@96.885 s (step 5, +53 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; lead@97.054 s (step 6, +55 ms vs 1/16; sits on off -28 ms) — author to t_s; lead@97.219 s (step 7, +54 ms vs 1/16; sits on 1/24 -2 ms) — author to t_s; lead@97.454 s (step 9, -45 ms vs 1/16; sits on 1/24 +11 ms) — author to t_s; lead@97.561 s (step 9, +63 ms vs 1/16; sits on 1/12 +7 ms) — author to t_s; lead@97.776 s (step 11, -56 ms vs 1/16; sits on 1/12 -0 ms) — author to t_s; lead@98.464 s (step 15, -34 ms vs 1/16; sits on 1/12 +21 ms) — author to t_s; lead@98.560 s (step 15, +61 ms vs 1/16; sits on 1/24 +6 ms) — author to t_s; lead 2nd onset in slot 9 @97.561 s; lead 2nd onset in slot 15 @98.560 s

```
37     98.665   kick   x...7...x..+x8.x  
                snare  x...x...x+6+xx.x
                wub    .2.x2....7x..1..
                vocal  ................
                lead   7..x.xx+.+x+.7.x
```

> kick@100.432 s (step 11, -66 ms vs 1/16; sits on 1/12 -11 ms) — author to t_s; kick@100.566 s (step 11, +67 ms vs 1/16; sits on 1/24 +12 ms) — author to t_s; kick@100.891 s (step 13, +59 ms vs 1/16; sits on 1/12 +3 ms) — author to t_s; kick@101.117 s (step 15, -48 ms vs 1/16; sits on 1/12 +7 ms) — author to t_s; snare@100.121 s (step 9, -44 ms vs 1/16; sits on 1/24 +12 ms) — author to t_s; snare@100.232 s (step 9, +66 ms vs 1/16; sits on 1/12 +11 ms) — author to t_s; snare@100.438 s (step 11, -61 ms vs 1/16; sits on 1/12 -5 ms) — author to t_s; snare@100.551 s (step 11, +52 ms vs 1/16; sits on 1/24 -3 ms) — author to t_s; snare@100.885 s (step 13, +53 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; snare@101.106 s (step 15, -60 ms vs 1/16; sits on 1/12 -4 ms) — author to t_s; wub@98.754 s (step 1, -78 ms vs 1/16; sits on 1/32 +6 ms) — author to t_s; wub@99.135 s (step 3, -31 ms vs 1/16; sits on 1/12 +25 ms) — author to t_s; wub@100.223 s (step 9, +58 ms vs 1/16; sits on 1/12 +2 ms) — author to t_s; wub@100.882 s (step 13, +50 ms vs 1/16; sits on 1/12 -6 ms) — author to t_s; lead@99.129 s (step 3, -36 ms vs 1/16; sits on 1/12 +19 ms) — author to t_s; lead@99.550 s (step 5, +51 ms vs 1/16; sits on 1/12 -4 ms) — author to t_s; lead@99.776 s (step 7, -56 ms vs 1/16; sits on 1/12 -0 ms) — author to t_s; lead@99.886 s (step 7, +54 ms vs 1/16; sits on 1/24 -1 ms) — author to t_s; lead@100.124 s (step 9, -41 ms vs 1/16; sits on 1/24 +15 ms) — author to t_s; lead@100.235 s (step 9, +69 ms vs 1/16; sits on 1/12 +14 ms) — author to t_s; lead@100.441 s (step 11, -58 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; lead@100.551 s (step 11, +52 ms vs 1/16; sits on 1/24 -3 ms) — author to t_s; lead@100.885 s (step 13, +53 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; lead@101.108 s (step 15, -57 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s; kick 2nd onset in slot 11 @100.566 s; snare 2nd onset in slot 9 @100.232 s; snare 2nd onset in slot 11 @100.551 s; lead 2nd onset in slot 7 @99.886 s; lead 2nd onset in slot 9 @100.235 s; lead 2nd onset in slot 11 @100.551 s

```
38     101.332  kick   x1..6...7...6..x  
                snare  x...x...x...xx.x
                wub    .4...6...6......
                vocal  ................
                lead   x.......3....4..
```

> kick@103.764 s (step 15, -68 ms vs 1/16; sits on 1/12 -12 ms) — author to t_s; snare@103.552 s (step 13, +54 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@103.776 s (step 15, -56 ms vs 1/16; sits on 1/12 -0 ms) — author to t_s; wub@101.457 s (step 1, -42 ms vs 1/16; sits on 1/24 +14 ms) — author to t_s; wub@102.197 s (step 5, +32 ms vs 1/16; sits on 1/12 -24 ms) — author to t_s; lead@103.541 s (step 13, +42 ms vs 1/16; sits on 1/12 -13 ms) — author to t_s

```
39     103.998  kick   x...7...x...x...  1/4
                snare  x...x...x..x....
                wub    1...8x.x3+x+.x.x
                vocal  ................
                lead   1....x.x..4+.7.x
```

> kick@104.025 s (step 0, +27 ms vs 1/16; sits on off +27 ms) — author to t_s; snare@105.900 s (step 11, +69 ms vs 1/16; sits on 1/24 +13 ms) — author to t_s; wub@104.899 s (step 5, +67 ms vs 1/16; sits on 1/12 +12 ms) — author to t_s; wub@105.120 s (step 7, -46 ms vs 1/16; sits on 1/12 +10 ms) — author to t_s; wub@105.445 s (step 9, -54 ms vs 1/16; sits on 1/24 +2 ms) — author to t_s; wub@105.558 s (step 9, +59 ms vs 1/16; sits on 1/12 +4 ms) — author to t_s; wub@105.784 s (step 11, -48 ms vs 1/16; sits on 1/12 +8 ms) — author to t_s; wub@105.895 s (step 11, +63 ms vs 1/16; sits on 1/24 +7 ms) — author to t_s; wub@106.237 s (step 13, +72 ms vs 1/16; sits on 1/32 -11 ms) — author to t_s; wub@106.452 s (step 15, -46 ms vs 1/16; sits on 1/12 +9 ms) — author to t_s; lead@104.902 s (step 5, +70 ms vs 1/16; sits on 1/32 -13 ms) — author to t_s; lead@105.128 s (step 7, -37 ms vs 1/16; sits on 1/12 +19 ms) — author to t_s; lead@105.790 s (step 11, -42 ms vs 1/16; sits on 1/12 +14 ms) — author to t_s; lead@105.897 s (step 11, +66 ms vs 1/16; sits on 1/24 +10 ms) — author to t_s; lead@106.228 s (step 13, +63 ms vs 1/16; sits on 1/12 +8 ms) — author to t_s; lead@106.455 s (step 15, -44 ms vs 1/16; sits on 1/12 +12 ms) — author to t_s; wub 2nd onset in slot 9 @105.558 s; wub 2nd onset in slot 11 @105.895 s; lead 2nd onset in slot 11 @105.897 s

```
40     106.665  kick   x...7.1.xx1.x...  1/4
                snare  x...x...x...x...
                wub    ....75x.4x.x1x.x
                vocal  ................
                lead   1....6x..x.x.x.x
```

> kick@107.720 s (step 6, +55 ms vs 1/16; sits on off -28 ms) — author to t_s; kick@108.112 s (step 9, -53 ms vs 1/16; sits on 1/24 +3 ms) — author to t_s; wub@107.442 s (step 5, -57 ms vs 1/16; sits on 1/24 -1 ms) — author to t_s; wub@107.691 s (step 6, +26 ms vs 1/16; sits on off +26 ms) — author to t_s; wub@108.231 s (step 9, +66 ms vs 1/16; sits on 1/12 +10 ms) — author to t_s; wub@108.452 s (step 11, -47 ms vs 1/16; sits on 1/12 +9 ms) — author to t_s; wub@108.902 s (step 13, +70 ms vs 1/16; sits on 1/32 -13 ms) — author to t_s; wub@109.122 s (step 15, -43 ms vs 1/16; sits on 1/12 +13 ms) — author to t_s; lead@107.456 s (step 5, -42 ms vs 1/16; sits on 1/24 +13 ms) — author to t_s; lead@107.703 s (step 6, +38 ms vs 1/16; sits on off +38 ms) — author to t_s; lead@108.231 s (step 9, +66 ms vs 1/16; sits on 1/12 +10 ms) — author to t_s; lead@108.455 s (step 11, -44 ms vs 1/16; sits on 1/12 +12 ms) — author to t_s; lead@108.887 s (step 13, +55 ms vs 1/16; sits on 1/12 -0 ms) — author to t_s; lead@109.125 s (step 15, -40 ms vs 1/16; sits on 1/12 +16 ms) — author to t_s

```
41     109.332  kick   xx.........6x..7  1/4
                snare  x...xx.xxx.xxx.x
                wub    15..x..xx..x57..
                vocal  ................
                lead   1....+.x...615.3
```

> kick@109.444 s (step 1, -54 ms vs 1/16; sits on 1/24 +2 ms) — author to t_s; kick@111.360 s (step 12, +28 ms vs 1/16; sits on off +28 ms) — author to t_s; kick@111.781 s (step 15, -51 ms vs 1/16; sits on 1/12 +5 ms) — author to t_s; snare@110.219 s (step 5, +54 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s; snare@110.440 s (step 7, -58 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; snare@110.884 s (step 9, +52 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; snare@111.108 s (step 11, -58 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@111.273 s (step 12, -59 ms vs 1/16; sits on 1/32 +25 ms) — author to t_s; snare@111.555 s (step 13, +56 ms vs 1/16; sits on 1/12 +1 ms) — author to t_s; snare@111.775 s (step 15, -56 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s; wub@109.462 s (step 1, -36 ms vs 1/16; sits on 1/24 +19 ms) — author to t_s; wub@110.440 s (step 7, -58 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; wub@111.192 s (step 11, +27 ms vs 1/16; sits on off +27 ms) — author to t_s; wub@111.546 s (step 13, +48 ms vs 1/16; sits on 1/12 -8 ms) — author to t_s; lead@110.109 s (step 5, -56 ms vs 1/16; sits on 1/24 -0 ms) — author to t_s; lead@110.219 s (step 5, +54 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s; lead@110.443 s (step 7, -56 ms vs 1/16; sits on 1/12 +0 ms) — author to t_s; lead@111.108 s (step 11, -58 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; lead@111.555 s (step 13, +56 ms vs 1/16; sits on 1/12 +1 ms) — author to t_s; lead@111.778 s (step 15, -54 ms vs 1/16; sits on 1/12 +2 ms) — author to t_s; lead 2nd onset in slot 5 @110.219 s

```
42     111.998  kick   x.........5...1.  
                snare  ................
                wub    ................
                vocal  ................
                lead   ................
```

> kick@113.615 s (step 10, -50 ms vs 1/16; sits on off +34 ms) — author to t_s


### breakdown

```
bar    t0       lane   0123456789abcdef   LFO
```

```
44     117.331  kick   ................  
                snare  ................
                wub    ................
                vocal  ......x7x.x6x5..
                lead   ........1.......
```

> vocal@118.370 s (step 6, +38 ms vs 1/16; sits on off +38 ms) — author to t_s; vocal@118.549 s (step 7, +51 ms vs 1/16; sits on 1/24 -4 ms) — author to t_s; vocal@118.706 s (step 8, +41 ms vs 1/16; sits on off +41 ms) — author to t_s; vocal@119.052 s (step 10, +54 ms vs 1/16; sits on off -30 ms) — author to t_s; vocal@119.293 s (step 12, -39 ms vs 1/16; sits on off -39 ms) — author to t_s; vocal@119.580 s (step 13, +82 ms vs 1/16; sits on 1/32 -2 ms) — author to t_s; lead@118.709 s (step 8, +44 ms vs 1/16; sits on off -39 ms) — author to t_s

```
45     119.998  kick   ................  
                snare  ................
                wub    ................
                vocal  ...x.xx.x7..xx..
                lead   ................
```

> vocal@120.773 s (step 5, -59 ms vs 1/16; sits on 1/24 -3 ms) — author to t_s; vocal@121.368 s (step 8, +36 ms vs 1/16; sits on off +36 ms) — author to t_s; vocal@121.562 s (step 9, +64 ms vs 1/16; sits on 1/12 +9 ms) — author to t_s

```
46     122.665  kick   ................  
                snare  ................
                wub    ................
                vocal  8.....6...xx.x..
                lead   4...............
```

> vocal@123.739 s (step 6, +74 ms vs 1/16; sits on 1/32 -9 ms) — author to t_s; vocal@124.302 s (step 10, -29 ms vs 1/16; sits on off -29 ms) — author to t_s; vocal@124.465 s (step 11, -33 ms vs 1/16; sits on 1/12 +22 ms) — author to t_s; vocal@124.891 s (step 13, +60 ms vs 1/16; sits on 1/12 +5 ms) — author to t_s

```
47     125.331  kick   ................  
                snare  ................
                wub    ................
                vocal  xxx..x.x.x.+xx65
                lead   1.............1.
```

> vocal@125.533 s (step 1, +35 ms vs 1/16; sits on 1/12 -21 ms) — author to t_s; vocal@125.748 s (step 2, +83 ms vs 1/16; sits on 1/32 -0 ms) — author to t_s; vocal@126.119 s (step 5, -45 ms vs 1/16; sits on 1/24 +10 ms) — author to t_s; vocal@126.804 s (step 9, -27 ms vs 1/16; sits on off -27 ms) — author to t_s; vocal@127.103 s (step 11, -61 ms vs 1/16; sits on 1/12 -6 ms) — author to t_s; vocal@127.225 s (step 11, +60 ms vs 1/16; sits on 1/24 +5 ms) — author to t_s; vocal@127.527 s (step 13, +29 ms vs 1/16; sits on off -26 ms) — author to t_s; vocal@127.867 s (step 15, +35 ms vs 1/16; sits on 1/24 -20 ms) — author to t_s; vocal 2nd onset in slot 11 @127.225 s

```
48     127.998  kick   ................  
                snare  ................
                wub    ................
                vocal  7...........x.7.
                lead   4.............1.
```

> vocal@130.293 s (step 14, -38 ms vs 1/16; sits on off -38 ms) — author to t_s

```
49     130.664  kick   ................  
                snare  ................
                wub    ................
                vocal  .x.xxx+5x.xx4xx.
                lead   .......1........
```

> vocal@130.859 s (step 1, +28 ms vs 1/16; sits on off -28 ms) — author to t_s; vocal@131.268 s (step 4, -63 ms vs 1/16; sits on 1/32 +20 ms) — author to t_s; vocal@131.437 s (step 5, -61 ms vs 1/16; sits on 1/24 -6 ms) — author to t_s; vocal@131.582 s (step 6, -83 ms vs 1/16; sits on 1/32 +1 ms) — author to t_s; vocal@131.698 s (step 6, +33 ms vs 1/16; sits on off +33 ms) — author to t_s; vocal@132.273 s (step 10, -59 ms vs 1/16; sits on 1/32 +25 ms) — author to t_s; vocal@132.432 s (step 11, -66 ms vs 1/16; sits on 1/12 -10 ms) — author to t_s; vocal@132.714 s (step 12, +49 ms vs 1/16; sits on off -34 ms) — author to t_s; vocal@133.027 s (step 14, +29 ms vs 1/16; sits on off +29 ms) — author to t_s; vocal 2nd onset in slot 6 @131.698 s

```
50     133.331  kick   ................  
                snare  ................
                wub    ................
                vocal  7...x.x584....x.
                lead   5...21.1......1.
```

> vocal@134.557 s (step 7, +59 ms vs 1/16; sits on 1/24 +4 ms) — author to t_s; vocal@134.690 s (step 8, +26 ms vs 1/16; sits on off +26 ms) — author to t_s; vocal@134.864 s (step 9, +33 ms vs 1/16; sits on 1/12 -22 ms) — author to t_s; lead@134.557 s (step 7, +59 ms vs 1/16; sits on 1/24 +4 ms) — author to t_s

```
51     135.998  kick   ................  
                snare  ................
                wub    ................
                vocal  x.5.x..x7x5.6x5.
                lead   ........1.....1.
```

> vocal@136.374 s (step 2, +43 ms vs 1/16; sits on off -41 ms) — author to t_s; vocal@137.366 s (step 8, +35 ms vs 1/16; sits on off +35 ms) — author to t_s; vocal@137.575 s (step 9, +78 ms vs 1/16; sits on 1/32 -6 ms) — author to t_s; vocal@138.388 s (step 14, +57 ms vs 1/16; sits on off -26 ms) — author to t_s; lead@137.366 s (step 8, +35 ms vs 1/16; sits on off +35 ms) — author to t_s; lead@138.391 s (step 14, +60 ms vs 1/16; sits on 1/32 -23 ms) — author to t_s


### return

```
bar    t0       lane   0123456789abcdef   LFO
```

```
52     138.664  kick   ................  
                snare  ................
                wub    6....6....6.....
                vocal  ................
                lead   5...............
```

```
53     141.331  kick   ................  
                snare  ................
                wub    ................
                vocal  ..x..xxxx.......
                lead   ..1..1..........
```

> vocal@141.584 s (step 2, -80 ms vs 1/16; sits on 1/32 +3 ms) — author to t_s; vocal@142.359 s (step 6, +28 ms vs 1/16; sits on off +28 ms) — author to t_s; vocal@142.527 s (step 7, +30 ms vs 1/16; sits on off -26 ms) — author to t_s; vocal@142.719 s (step 8, +54 ms vs 1/16; sits on off -29 ms) — author to t_s; lead@141.604 s (step 2, -60 ms vs 1/16; sits on 1/32 +23 ms) — author to t_s

```
54     143.997  kick   ................  1/4
                snare  ................
                wub    ..........3....3
                vocal  ....+..x.xx..xxx
                lead   5........23....1
```

> wub@145.609 s (step 10, -55 ms vs 1/16; sits on off +29 ms) — author to t_s; vocal@144.591 s (step 4, -73 ms vs 1/16; sits on 1/32 +10 ms) — author to t_s; vocal@144.718 s (step 4, +54 ms vs 1/16; sits on off -29 ms) — author to t_s; vocal@145.238 s (step 7, +74 ms vs 1/16; sits on 1/32 -10 ms) — author to t_s; vocal@146.190 s (step 13, +26 ms vs 1/16; sits on off +26 ms) — author to t_s; vocal@146.373 s (step 14, +42 ms vs 1/16; sits on off -41 ms) — author to t_s; lead@145.691 s (step 10, +27 ms vs 1/16; sits on off +27 ms) — author to t_s; vocal 2nd onset in slot 4 @144.718 s

```
55     146.664  kick   ................  
                snare  ................
                wub    .3....3.3.33.333
                vocal  ..x.x7..x.x6x73.
                lead   .....31.......3.
```

> wub@146.878 s (step 1, +47 ms vs 1/16; sits on 1/12 -8 ms) — author to t_s; wub@148.370 s (step 10, +39 ms vs 1/16; sits on off +39 ms) — author to t_s; wub@148.550 s (step 11, +52 ms vs 1/16; sits on 1/24 -3 ms) — author to t_s; wub@148.753 s (step 13, -78 ms vs 1/16; sits on 1/32 +6 ms) — author to t_s; wub@149.089 s (step 15, -74 ms vs 1/16; sits on 1/32 +9 ms) — author to t_s; vocal@147.075 s (step 2, +78 ms vs 1/16; sits on 1/32 -6 ms) — author to t_s; vocal@147.273 s (step 4, -58 ms vs 1/16; sits on off +25 ms) — author to t_s; vocal@147.566 s (step 5, +68 ms vs 1/16; sits on 1/12 +13 ms) — author to t_s; vocal@148.251 s (step 10, -80 ms vs 1/16; sits on 1/32 +3 ms) — author to t_s; vocal@148.465 s (step 11, -32 ms vs 1/16; sits on 1/12 +24 ms) — author to t_s; vocal@148.587 s (step 12, -77 ms vs 1/16; sits on 1/32 +7 ms) — author to t_s; vocal@148.773 s (step 13, -57 ms vs 1/16; sits on 1/24 -2 ms) — author to t_s; lead@147.464 s (step 5, -33 ms vs 1/16; sits on 1/24 +22 ms) — author to t_s; lead@147.589 s (step 6, -75 ms vs 1/16; sits on 1/32 +8 ms) — author to t_s

```
56     149.331  kick   ................  1/8
                snare  ................
                wub    4...4....445..55
                vocal  ...x.x.x.x......
                lead   .....33..4.3.3..
```

> wub@150.886 s (step 9, +56 ms vs 1/16; sits on 1/12 +0 ms) — author to t_s; wub@151.635 s (step 14, -29 ms vs 1/16; sits on off -29 ms) — author to t_s; wub@151.748 s (step 15, -82 ms vs 1/16; sits on 1/32 +1 ms) — author to t_s; vocal@149.902 s (step 3, +72 ms vs 1/16; sits on 1/32 -12 ms) — author to t_s; vocal@150.224 s (step 5, +60 ms vs 1/16; sits on 1/12 +5 ms) — author to t_s; lead@150.407 s (step 6, +77 ms vs 1/16; sits on 1/32 -7 ms) — author to t_s; lead@150.790 s (step 9, -40 ms vs 1/16; sits on 1/24 +15 ms) — author to t_s; lead@151.240 s (step 11, +76 ms vs 1/16; sits on 1/32 -7 ms) — author to t_s; lead@151.426 s (step 13, -71 ms vs 1/16; sits on 1/32 +12 ms) — author to t_s

```
57     151.997  kick   ................  1/4
                snare  ................
                wub    ..55.+..4.544...
                vocal  ...x7x.x.xx..x..
                lead   ..........1.....
```

> wub@152.398 s (step 2, +68 ms vs 1/16; sits on 1/32 -16 ms) — author to t_s; wub@152.578 s (step 3, +81 ms vs 1/16; sits on 1/32 -2 ms) — author to t_s; wub@152.767 s (step 5, -64 ms vs 1/16; sits on 1/24 -8 ms) — author to t_s; wub@152.889 s (step 5, +58 ms vs 1/16; sits on 1/12 +3 ms) — author to t_s; wub@153.722 s (step 10, +58 ms vs 1/16; sits on off -25 ms) — author to t_s; wub@153.881 s (step 11, +51 ms vs 1/16; sits on 1/24 -4 ms) — author to t_s; vocal@152.564 s (step 3, +67 ms vs 1/16; sits on 1/24 +11 ms) — author to t_s; vocal@152.744 s (step 4, +80 ms vs 1/16; sits on 1/32 -3 ms) — author to t_s; vocal@152.874 s (step 5, +44 ms vs 1/16; sits on 1/12 -12 ms) — author to t_s; vocal@153.466 s (step 9, -31 ms vs 1/16; sits on 1/24 +25 ms) — author to t_s; vocal@154.085 s (step 13, -79 ms vs 1/16; sits on 1/32 +4 ms) — author to t_s; wub 2nd onset in slot 5 @152.889 s

```
58     154.664  kick   ................  
                snare  ................
                wub    76..6.....6.....
                vocal  .xxx.xx.........
                lead   4....3..........
```

> wub@154.886 s (step 1, +55 ms vs 1/16; sits on 1/12 -0 ms) — author to t_s; wub@155.397 s (step 4, +66 ms vs 1/16; sits on 1/32 -17 ms) — author to t_s; wub@156.363 s (step 10, +33 ms vs 1/16; sits on off +33 ms) — author to t_s; vocal@154.778 s (step 1, -52 ms vs 1/16; sits on 1/24 +4 ms) — author to t_s; vocal@154.921 s (step 2, -76 ms vs 1/16; sits on 1/32 +7 ms) — author to t_s; vocal@155.443 s (step 5, -54 ms vs 1/16; sits on 1/24 +2 ms) — author to t_s; vocal@155.701 s (step 6, +38 ms vs 1/16; sits on off +38 ms) — author to t_s; lead@154.607 s (step 0, -57 ms vs 1/16; sits on off +27 ms) — author to t_s; lead@155.443 s (step 5, -54 ms vs 1/16; sits on 1/24 +2 ms) — author to t_s

```
59     157.330  kick   ................  
                snare  ................
                wub    ....6....6....6.
                vocal  ........7..xx.x.
                lead   ........3.....3.
```

> wub@157.933 s (step 4, -64 ms vs 1/16; sits on 1/32 +20 ms) — author to t_s; wub@158.877 s (step 9, +46 ms vs 1/16; sits on 1/12 -9 ms) — author to t_s; vocal@158.708 s (step 8, +45 ms vs 1/16; sits on off -39 ms) — author to t_s; vocal@159.193 s (step 11, +29 ms vs 1/16; sits on off -26 ms) — author to t_s; vocal@159.402 s (step 12, +72 ms vs 1/16; sits on 1/32 -12 ms) — author to t_s; vocal@159.605 s (step 14, -58 ms vs 1/16; sits on 1/32 +25 ms) — author to t_s; lead@158.708 s (step 8, +45 ms vs 1/16; sits on off -39 ms) — author to t_s; lead@159.727 s (step 14, +64 ms vs 1/16; sits on 1/32 -20 ms) — author to t_s


### build2

```
bar    t0       lane   0123456789abcdef   LFO
```

```
60     159.997  kick   52122.11........  
                snare  ................
                wub    x32.............
                vocal  ................
                lead   ................
```

> kick@160.026 s (step 0, +29 ms vs 1/16; sits on off +29 ms) — author to t_s; kick@160.293 s (step 2, -37 ms vs 1/16; sits on off -37 ms) — author to t_s; kick@160.435 s (step 3, -62 ms vs 1/16; sits on 1/12 -6 ms) — author to t_s; kick@160.702 s (step 4, +39 ms vs 1/16; sits on off +39 ms) — author to t_s; kick@160.969 s (step 6, -28 ms vs 1/16; sits on off -28 ms) — author to t_s

```
61     162.664  kick   ................  
                snare  ................
                wub    ................
                vocal  .xx..xxx7.......
                lead   ..4.............
```

> vocal@162.772 s (step 1, -58 ms vs 1/16; sits on 1/24 -3 ms) — author to t_s; vocal@163.724 s (step 6, +60 ms vs 1/16; sits on 1/32 -23 ms) — author to t_s; vocal@163.901 s (step 7, +71 ms vs 1/16; sits on 1/32 -12 ms) — author to t_s; vocal@164.069 s (step 8, +72 ms vs 1/16; sits on 1/32 -11 ms) — author to t_s

```
62     165.330  kick   ................  
                snare  ................
                wub    ...............4
                vocal  x.xx..x.........
                lead   .6..7...........
```

> wub@167.872 s (step 15, +42 ms vs 1/16; sits on 1/24 -14 ms) — author to t_s; vocal@165.413 s (step 0, +83 ms vs 1/16; sits on 1/32 -0 ms) — author to t_s; vocal@165.613 s (step 2, -50 ms vs 1/16; sits on off +33 ms) — author to t_s; lead@165.416 s (step 1, -81 ms vs 1/16; sits on 1/32 +3 ms) — author to t_s

```
63     167.997  kick   ................  1/4
                snare  ................
                wub    ....4...........
                vocal  .x.x.x.x........
                lead   ..+.........x...
```

> wub@168.612 s (step 4, -52 ms vs 1/16; sits on off +32 ms) — author to t_s; vocal@168.545 s (step 3, +48 ms vs 1/16; sits on 1/24 -7 ms) — author to t_s; vocal@168.867 s (step 5, +37 ms vs 1/16; sits on 1/12 -18 ms) — author to t_s; vocal@169.085 s (step 7, -79 ms vs 1/16; sits on 1/32 +5 ms) — author to t_s; lead@168.281 s (step 2, -49 ms vs 1/16; sits on off +34 ms) — author to t_s; lead@168.391 s (step 2, +61 ms vs 1/16; sits on 1/32 -22 ms) — author to t_s; lead 2nd onset in slot 2 @168.391 s

```
64     170.663  kick   ................  
                snare  1232..41325.7.24
                wub    6.....5...6.5.5.
                vocal  ....x....x5....x
                lead   8...7...x.7.6.xx
```

> wub@171.610 s (step 6, -53 ms vs 1/16; sits on off +30 ms) — author to t_s; wub@172.637 s (step 12, -26 ms vs 1/16; sits on off -26 ms) — author to t_s; vocal@172.202 s (step 9, +39 ms vs 1/16; sits on 1/12 -17 ms) — author to t_s; vocal@173.241 s (step 15, +78 ms vs 1/16; sits on 1/32 -5 ms) — author to t_s; lead@172.402 s (step 10, +72 ms vs 1/16; sits on 1/32 -11 ms) — author to t_s

```
65     173.330  kick   ................  
                snare  44524.67777xx.x8
                wub    ..........5.3.33
                vocal  .xx.x...........
                lead   8x.77.x.x.x.x.x.
```

> wub@175.377 s (step 12, +48 ms vs 1/16; sits on off -36 ms) — author to t_s; vocal@173.465 s (step 1, -32 ms vs 1/16; sits on 1/24 +24 ms) — author to t_s; vocal@173.941 s (step 4, -56 ms vs 1/16; sits on off +27 ms) — author to t_s

```
66     175.997  kick   ................  
                snare  x7xxxxxxxxxxx.xx
                wub    554...345.4334.3
                vocal  ................
                lead   x.....x...x.x.x.
```

> wub@177.966 s (step 12, -30 ms vs 1/16; sits on off -30 ms) — author to t_s

```
67     178.663  kick   x.............3.  
                snare  ................
                wub    24...1..........
                vocal  .......x.x5.x.7.
                lead   ................
```

> wub@178.889 s (step 1, +60 ms vs 1/16; sits on 1/12 +4 ms) — author to t_s; wub@179.450 s (step 5, -47 ms vs 1/16; sits on 1/24 +9 ms) — author to t_s; vocal@180.227 s (step 9, +64 ms vs 1/16; sits on 1/12 +9 ms) — author to t_s; vocal@180.698 s (step 12, +35 ms vs 1/16; sits on off +35 ms) — author to t_s; vocal@180.939 s (step 14, -58 ms vs 1/16; sits on off +26 ms) — author to t_s


### drop2

```
bar    t0       lane   0123456789abcdef   LFO
```

```
68     181.330  kick   x.....1.........  
                snare  x...............
                wub    2x...x.x6x.x6.x.
                vocal  ............7...
                lead   1......xxx.xx.x.
```

> kick@182.355 s (step 6, +25 ms vs 1/16; sits on off +25 ms) — author to t_s; wub@182.245 s (step 5, +82 ms vs 1/16; sits on 1/32 -2 ms) — author to t_s; wub@182.462 s (step 7, -34 ms vs 1/16; sits on 1/12 +22 ms) — author to t_s; wub@182.692 s (step 8, +29 ms vs 1/16; sits on off +29 ms) — author to t_s; wub@182.898 s (step 9, +68 ms vs 1/16; sits on 1/12 +12 ms) — author to t_s; wub@183.124 s (step 11, -39 ms vs 1/16; sits on 1/12 +17 ms) — author to t_s; wub@183.356 s (step 12, +27 ms vs 1/16; sits on off +27 ms) — author to t_s; lead@182.471 s (step 7, -25 ms vs 1/16; sits on off -25 ms) — author to t_s; lead@182.904 s (step 9, +74 ms vs 1/16; sits on 1/32 -9 ms) — author to t_s; lead@183.124 s (step 11, -39 ms vs 1/16; sits on 1/12 +17 ms) — author to t_s; lead@183.356 s (step 12, +27 ms vs 1/16; sits on off +27 ms) — author to t_s

```
69     183.996  kick   .......1....53..  
                snare  ............x...
                wub    5.x.5x.xx......2
                vocal  ........7.......
                lead   x.x.x.xx2...2...
```

> kick@185.136 s (step 7, -27 ms vs 1/16; sits on off -27 ms) — author to t_s; kick@186.195 s (step 13, +32 ms vs 1/16; sits on 1/12 -24 ms) — author to t_s; wub@184.900 s (step 5, +71 ms vs 1/16; sits on 1/32 -12 ms) — author to t_s; wub@185.127 s (step 7, -36 ms vs 1/16; sits on 1/12 +20 ms) — author to t_s; wub@185.405 s (step 8, +76 ms vs 1/16; sits on 1/32 -8 ms) — author to t_s; wub@186.532 s (step 15, +35 ms vs 1/16; sits on 1/24 -20 ms) — author to t_s; lead@184.689 s (step 4, +26 ms vs 1/16; sits on off +26 ms) — author to t_s; lead@184.915 s (step 6, -81 ms vs 1/16; sits on 1/32 +2 ms) — author to t_s; lead@185.136 s (step 7, -27 ms vs 1/16; sits on off -27 ms) — author to t_s

```
70     186.663  kick   xx..5...x...7...  
                snare  x...x...x...x...
                wub    3...627x2x.x3.x.
                vocal  ................
                lead   6....x.x.x.x..x.
```

> kick@186.778 s (step 1, -51 ms vs 1/16; sits on 1/24 +4 ms) — author to t_s; wub@187.429 s (step 5, -68 ms vs 1/16; sits on 1/24 -12 ms) — author to t_s; wub@187.585 s (step 6, -78 ms vs 1/16; sits on 1/32 +6 ms) — author to t_s; wub@187.791 s (step 7, -38 ms vs 1/16; sits on 1/12 +17 ms) — author to t_s; wub@188.236 s (step 9, +73 ms vs 1/16; sits on 1/32 -11 ms) — author to t_s; wub@188.456 s (step 11, -40 ms vs 1/16; sits on 1/12 +15 ms) — author to t_s; lead@187.788 s (step 7, -41 ms vs 1/16; sits on 1/12 +14 ms) — author to t_s; lead@188.233 s (step 9, +70 ms vs 1/16; sits on 1/32 -14 ms) — author to t_s; lead@188.456 s (step 11, -40 ms vs 1/16; sits on 1/12 +15 ms) — author to t_s; lead@189.031 s (step 14, +34 ms vs 1/16; sits on off +34 ms) — author to t_s

```
71     189.330  kick   x...7...xx.x8xxx  1/4
                snare  x...x...x..+xx.x
                wub    25..6.+x2x.+.4.7
                vocal  ................
                lead   1......x.x.5.1..
```

> kick@190.778 s (step 9, -52 ms vs 1/16; sits on 1/24 +4 ms) — author to t_s; kick@191.234 s (step 11, +71 ms vs 1/16; sits on 1/32 -12 ms) — author to t_s; kick@191.559 s (step 13, +63 ms vs 1/16; sits on 1/12 +7 ms) — author to t_s; kick@191.782 s (step 15, -47 ms vs 1/16; sits on 1/12 +8 ms) — author to t_s; snare@191.106 s (step 11, -57 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s; snare@191.216 s (step 11, +54 ms vs 1/16; sits on 1/24 -2 ms) — author to t_s; snare@191.553 s (step 13, +57 ms vs 1/16; sits on 1/12 +1 ms) — author to t_s; snare@191.771 s (step 15, -59 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; wub@190.247 s (step 6, -83 ms vs 1/16; sits on 1/32 +1 ms) — author to t_s; wub@190.456 s (step 7, -40 ms vs 1/16; sits on 1/12 +15 ms) — author to t_s; wub@190.897 s (step 9, +68 ms vs 1/16; sits on 1/12 +12 ms) — author to t_s; wub@191.231 s (step 11, +68 ms vs 1/16; sits on 1/24 +12 ms) — author to t_s; wub@191.550 s (step 13, +54 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; wub@191.791 s (step 15, -38 ms vs 1/16; sits on 1/12 +17 ms) — author to t_s; lead@190.453 s (step 7, -43 ms vs 1/16; sits on 1/12 +12 ms) — author to t_s; lead@190.897 s (step 9, +68 ms vs 1/16; sits on 1/12 +12 ms) — author to t_s; lead@191.106 s (step 11, -57 ms vs 1/16; sits on 1/12 -1 ms) — author to t_s; lead@191.553 s (step 13, +57 ms vs 1/16; sits on 1/12 +1 ms) — author to t_s; snare 2nd onset in slot 11 @191.216 s; wub 2nd onset in slot 6 @190.322 s; wub 2nd onset in slot 11 @191.231 s

```
72     191.996  kick   x2..6...7x..xx.+  1/4
                snare  x...x...x...xx.+
                wub    .6..x7...3x..3x6
                vocal  ................
                lead   1.......5.x...x.
```

> kick@193.445 s (step 9, -51 ms vs 1/16; sits on 1/24 +5 ms) — author to t_s; kick@194.220 s (step 13, +58 ms vs 1/16; sits on 1/12 +2 ms) — author to t_s; kick@194.447 s (step 15, -49 ms vs 1/16; sits on 1/12 +6 ms) — author to t_s; kick@194.577 s (step 15, +81 ms vs 1/16; sits on 1/32 -2 ms) — author to t_s; snare@194.220 s (step 13, +58 ms vs 1/16; sits on 1/12 +2 ms) — author to t_s; snare@194.438 s (step 15, -58 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@194.548 s (step 15, +52 ms vs 1/16; sits on 1/24 -3 ms) — author to t_s; wub@192.119 s (step 1, -44 ms vs 1/16; sits on 1/24 +12 ms) — author to t_s; wub@193.469 s (step 9, -27 ms vs 1/16; sits on off -27 ms) — author to t_s; wub@194.212 s (step 13, +49 ms vs 1/16; sits on 1/12 -7 ms) — author to t_s; kick 2nd onset in slot 15 @194.577 s; snare 2nd onset in slot 15 @194.548 s

```
73     194.663  kick   xx.xx...x...x..x  1/4
                snare  xx.xx...x..xxx.x
                wub    7..x.x.x3x......
                vocal  ................
                lead   .....x.x.x......
```

> kick@194.888 s (step 1, +59 ms vs 1/16; sits on 1/12 +3 ms) — author to t_s; kick@195.112 s (step 3, -51 ms vs 1/16; sits on 1/12 +4 ms) — author to t_s; kick@197.097 s (step 15, -66 ms vs 1/16; sits on 1/12 -10 ms) — author to t_s; snare@194.882 s (step 1, +53 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; snare@195.106 s (step 3, -57 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; snare@196.441 s (step 11, -55 ms vs 1/16; sits on 1/12 +0 ms) — author to t_s; snare@196.595 s (step 12, -68 ms vs 1/16; sits on 1/32 +15 ms) — author to t_s; snare@196.888 s (step 13, +58 ms vs 1/16; sits on 1/12 +3 ms) — author to t_s; snare@197.108 s (step 15, -54 ms vs 1/16; sits on 1/12 +1 ms) — author to t_s; wub@194.711 s (step 0, +48 ms vs 1/16; sits on off -35 ms) — author to t_s; wub@195.106 s (step 3, -57 ms vs 1/16; sits on 1/12 -2 ms) — author to t_s; wub@195.564 s (step 5, +68 ms vs 1/16; sits on 1/12 +13 ms) — author to t_s; wub@195.794 s (step 7, -36 ms vs 1/16; sits on 1/12 +20 ms) — author to t_s; wub@196.232 s (step 9, +69 ms vs 1/16; sits on 1/12 +14 ms) — author to t_s; lead@195.559 s (step 5, +62 ms vs 1/16; sits on 1/12 +7 ms) — author to t_s; lead@195.791 s (step 7, -39 ms vs 1/16; sits on 1/12 +17 ms) — author to t_s; lead@196.232 s (step 9, +69 ms vs 1/16; sits on 1/12 +14 ms) — author to t_s

```
74     197.329  kick   x...7...x.......  
                snare  x...x...x..47.73
                wub    1...x4+.x1.12...
                vocal  ................
                lead   18......1.xxx.xx
```

> kick@197.358 s (step 0, +29 ms vs 1/16; sits on off +29 ms) — author to t_s; snare@199.399 s (step 12, +69 ms vs 1/16; sits on 1/32 -14 ms) — author to t_s; snare@199.625 s (step 14, -38 ms vs 1/16; sits on off -38 ms) — author to t_s; snare@199.860 s (step 15, +31 ms vs 1/16; sits on 1/24 -25 ms) — author to t_s; wub@198.089 s (step 5, -73 ms vs 1/16; sits on 1/32 +10 ms) — author to t_s; wub@198.298 s (step 6, -31 ms vs 1/16; sits on off -31 ms) — author to t_s; wub@198.383 s (step 6, +53 ms vs 1/16; sits on off -30 ms) — author to t_s; wub@198.766 s (step 9, -64 ms vs 1/16; sits on 1/24 -8 ms) — author to t_s; wub@199.372 s (step 12, +43 ms vs 1/16; sits on off -40 ms) — author to t_s; lead@197.463 s (step 1, -34 ms vs 1/16; sits on 1/24 +22 ms) — author to t_s; lead@198.928 s (step 10, -68 ms vs 1/16; sits on 1/32 +16 ms) — author to t_s; lead@199.399 s (step 12, +69 ms vs 1/16; sits on 1/32 -14 ms) — author to t_s; lead@199.616 s (step 14, -46 ms vs 1/16; sits on off +37 ms) — author to t_s; wub 2nd onset in slot 6 @198.383 s

```
75     199.996  kick   x..........xx..x  
                snare  x...xx.xxx.+6..x
                wub    4...............
                vocal  ...x.x.x6x..x...
                lead   ...........+6..7
```

> kick@201.784 s (step 11, -45 ms vs 1/16; sits on 1/12 +11 ms) — author to t_s; snare@200.887 s (step 5, +58 ms vs 1/16; sits on 1/12 +3 ms) — author to t_s; snare@201.111 s (step 7, -52 ms vs 1/16; sits on 1/12 +4 ms) — author to t_s; snare@201.564 s (step 9, +68 ms vs 1/16; sits on 1/12 +12 ms) — author to t_s; snare@201.793 s (step 11, -36 ms vs 1/16; sits on 1/12 +19 ms) — author to t_s; snare@201.909 s (step 11, +80 ms vs 1/16; sits on 1/32 -3 ms) — author to t_s; snare@202.025 s (step 12, +29 ms vs 1/16; sits on off +29 ms) — author to t_s; wub@200.069 s (step 0, +73 ms vs 1/16; sits on 1/32 -10 ms) — author to t_s; vocal@200.803 s (step 5, -26 ms vs 1/16; sits on off -26 ms) — author to t_s; vocal@201.114 s (step 7, -49 ms vs 1/16; sits on 1/12 +7 ms) — author to t_s; vocal@201.363 s (step 8, +34 ms vs 1/16; sits on off +34 ms) — author to t_s; vocal@201.532 s (step 9, +36 ms vs 1/16; sits on 1/12 -20 ms) — author to t_s; vocal@202.028 s (step 12, +32 ms vs 1/16; sits on off +32 ms) — author to t_s; lead@201.793 s (step 11, -36 ms vs 1/16; sits on 1/12 +19 ms) — author to t_s; lead@201.909 s (step 11, +80 ms vs 1/16; sits on 1/32 -3 ms) — author to t_s; lead@202.025 s (step 12, +29 ms vs 1/16; sits on off +29 ms) — author to t_s; snare 2nd onset in slot 11 @201.909 s; lead 2nd onset in slot 11 @201.909 s


### drop2b

```
bar    t0       lane   0123456789abcdef   LFO
```

```
76     202.663  kick   .x...x.7.xx81x2.  
                snare  x....x...x...x..
                wub    ...7..xx..+.x.1x
                vocal  ................
                lead   77.x.+xx..x.x..x
```

> kick@202.754 s (step 1, -76 ms vs 1/16; sits on 1/32 +8 ms) — author to t_s; kick@203.427 s (step 5, -69 ms vs 1/16; sits on 1/24 -13 ms) — author to t_s; kick@203.746 s (step 7, -83 ms vs 1/16; sits on 1/32 +1 ms) — author to t_s; kick@204.251 s (step 10, -78 ms vs 1/16; sits on 1/32 +6 ms) — author to t_s; kick@204.460 s (step 11, -35 ms vs 1/16; sits on 1/12 +20 ms) — author to t_s; kick@204.635 s (step 12, -28 ms vs 1/16; sits on off -28 ms) — author to t_s; kick@205.050 s (step 14, +54 ms vs 1/16; sits on off -30 ms) — author to t_s; snare@202.722 s (step 0, +59 ms vs 1/16; sits on 1/32 -24 ms) — author to t_s; snare@203.427 s (step 5, -69 ms vs 1/16; sits on 1/24 -13 ms) — author to t_s; snare@204.132 s (step 9, -30 ms vs 1/16; sits on off +26 ms) — author to t_s; wub@203.233 s (step 3, +70 ms vs 1/16; sits on 1/32 -13 ms) — author to t_s; wub@203.909 s (step 7, +80 ms vs 1/16; sits on 1/32 -4 ms) — author to t_s; wub@204.283 s (step 10, -46 ms vs 1/16; sits on off +38 ms) — author to t_s; wub@204.382 s (step 10, +53 ms vs 1/16; sits on off -30 ms) — author to t_s; wub@204.617 s (step 12, -45 ms vs 1/16; sits on off +38 ms) — author to t_s; wub@204.936 s (step 14, -59 ms vs 1/16; sits on 1/32 +24 ms) — author to t_s; wub@205.206 s (step 15, +44 ms vs 1/16; sits on 1/24 -12 ms) — author to t_s; lead@202.725 s (step 0, +62 ms vs 1/16; sits on 1/32 -21 ms) — author to t_s; lead@202.902 s (step 1, +73 ms vs 1/16; sits on 1/32 -11 ms) — author to t_s; lead@203.137 s (step 3, -26 ms vs 1/16; sits on off -26 ms) — author to t_s; lead@203.430 s (step 5, -66 ms vs 1/16; sits on 1/24 -10 ms) — author to t_s; lead@203.558 s (step 5, +62 ms vs 1/16; sits on 1/12 +6 ms) — author to t_s; lead@203.691 s (step 6, +29 ms vs 1/16; sits on off +29 ms) — author to t_s; lead@203.909 s (step 7, +80 ms vs 1/16; sits on 1/32 -4 ms) — author to t_s; lead@204.379 s (step 10, +50 ms vs 1/16; sits on off -33 ms) — author to t_s; lead@204.617 s (step 12, -45 ms vs 1/16; sits on off +38 ms) — author to t_s; lead@205.203 s (step 15, +41 ms vs 1/16; sits on 1/24 -15 ms) — author to t_s; wub 2nd onset in slot 10 @204.382 s; lead 2nd onset in slot 5 @203.558 s

```
77     205.329  kick   2xx.1.x.35x...8.  1/4
                snare  .x....x...x...xx
                wub    .2...86xx.3.....
                vocal  ................
                lead   .1x.x.+xx.....25
```

> kick@205.288 s (step 0, -42 ms vs 1/16; sits on off -42 ms) — author to t_s; kick@205.552 s (step 1, +56 ms vs 1/16; sits on 1/12 +0 ms) — author to t_s; kick@206.266 s (step 6, -63 ms vs 1/16; sits on 1/32 +20 ms) — author to t_s; kick@206.878 s (step 9, +49 ms vs 1/16; sits on 1/12 -6 ms) — author to t_s; kick@207.076 s (step 10, +80 ms vs 1/16; sits on 1/32 -4 ms) — author to t_s; snare@205.543 s (step 1, +47 ms vs 1/16; sits on 1/12 -8 ms) — author to t_s; snare@206.251 s (step 6, -78 ms vs 1/16; sits on 1/32 +6 ms) — author to t_s; snare@206.957 s (step 10, -39 ms vs 1/16; sits on off -39 ms) — author to t_s; snare@207.589 s (step 14, -73 ms vs 1/16; sits on 1/32 +10 ms) — author to t_s; snare@207.903 s (step 15, +74 ms vs 1/16; sits on 1/32 -10 ms) — author to t_s; wub@205.543 s (step 1, +47 ms vs 1/16; sits on 1/12 -8 ms) — author to t_s; wub@206.118 s (step 5, -45 ms vs 1/16; sits on 1/24 +11 ms) — author to t_s; wub@206.248 s (step 6, -81 ms vs 1/16; sits on 1/32 +3 ms) — author to t_s; wub@206.739 s (step 8, +76 ms vs 1/16; sits on 1/32 -7 ms) — author to t_s; wub@207.067 s (step 10, +71 ms vs 1/16; sits on 1/32 -12 ms) — author to t_s; lead@205.546 s (step 1, +50 ms vs 1/16; sits on 1/12 -5 ms) — author to t_s; lead@205.726 s (step 2, +64 ms vs 1/16; sits on 1/32 -20 ms) — author to t_s; lead@205.961 s (step 4, -35 ms vs 1/16; sits on off -35 ms) — author to t_s; lead@206.251 s (step 6, -78 ms vs 1/16; sits on 1/32 +6 ms) — author to t_s; lead@206.376 s (step 6, +47 ms vs 1/16; sits on off -36 ms) — author to t_s; lead@206.742 s (step 8, +79 ms vs 1/16; sits on 1/32 -4 ms) — author to t_s; lead@207.613 s (step 14, -50 ms vs 1/16; sits on off +34 ms) — author to t_s; lead@207.903 s (step 15, +74 ms vs 1/16; sits on 1/32 -10 ms) — author to t_s; lead 2nd onset in slot 6 @206.376 s

```
78     207.996  kick   .xx...7....x...x  
                snare  .xx...x....x...x
                wub    ...1.x2.....+xx7
                vocal  ................
                lead   ..6..x..xx.+xxx.
```

> kick@208.135 s (step 1, -27 ms vs 1/16; sits on off -27 ms) — author to t_s; kick@208.399 s (step 2, +70 ms vs 1/16; sits on 1/32 -13 ms) — author to t_s; kick@209.067 s (step 6, +71 ms vs 1/16; sits on 1/32 -12 ms) — author to t_s; kick@209.769 s (step 11, -60 ms vs 1/16; sits on 1/12 -4 ms) — author to t_s; snare@208.370 s (step 2, +41 ms vs 1/16; sits on off +41 ms) — author to t_s; snare@209.072 s (step 6, +77 ms vs 1/16; sits on 1/32 -6 ms) — author to t_s; snare@209.781 s (step 11, -48 ms vs 1/16; sits on 1/12 +7 ms) — author to t_s; wub@208.460 s (step 3, -36 ms vs 1/16; sits on 1/12 +20 ms) — author to t_s; wub@209.064 s (step 6, +68 ms vs 1/16; sits on 1/32 -15 ms) — author to t_s; wub@209.914 s (step 12, -81 ms vs 1/16; sits on 1/32 +2 ms) — author to t_s; wub@210.033 s (step 12, +38 ms vs 1/16; sits on off +38 ms) — author to t_s; wub@210.265 s (step 14, -64 ms vs 1/16; sits on 1/32 +20 ms) — author to t_s; lead@208.370 s (step 2, +41 ms vs 1/16; sits on off +41 ms) — author to t_s; lead@208.861 s (step 5, +32 ms vs 1/16; sits on 1/12 -24 ms) — author to t_s; lead@209.781 s (step 11, -48 ms vs 1/16; sits on 1/12 +7 ms) — author to t_s; lead@209.911 s (step 11, +82 ms vs 1/16; sits on 1/32 -1 ms) — author to t_s; lead@210.027 s (step 12, +32 ms vs 1/16; sits on off +32 ms) — author to t_s; lead@210.268 s (step 14, -61 ms vs 1/16; sits on 1/32 +23 ms) — author to t_s; wub 2nd onset in slot 12 @210.033 s; lead 2nd onset in slot 11 @209.911 s

```
79     210.662  kick   ...x...x....x.6x  
                snare  ...x...x....x5+x
                wub    ....2.x3.....7x3
                vocal  ................
                lead   ..x+..x..7+x7x7.
```

> kick@211.908 s (step 7, +79 ms vs 1/16; sits on 1/32 -4 ms) — author to t_s; kick@212.593 s (step 12, -69 ms vs 1/16; sits on 1/32 +14 ms) — author to t_s; kick@213.063 s (step 14, +68 ms vs 1/16; sits on 1/32 -16 ms) — author to t_s; kick@213.220 s (step 15, +58 ms vs 1/16; sits on 1/24 +2 ms) — author to t_s; snare@211.191 s (step 3, +29 ms vs 1/16; sits on off -26 ms) — author to t_s; snare@211.897 s (step 7, +68 ms vs 1/16; sits on 1/24 +12 ms) — author to t_s; snare@212.605 s (step 12, -57 ms vs 1/16; sits on off +26 ms) — author to t_s; snare@212.970 s (step 14, -25 ms vs 1/16; sits on off -25 ms) — author to t_s; snare@213.075 s (step 14, +79 ms vs 1/16; sits on 1/32 -4 ms) — author to t_s; snare@213.194 s (step 15, +32 ms vs 1/16; sits on 1/24 -24 ms) — author to t_s; wub@211.891 s (step 7, +62 ms vs 1/16; sits on 1/24 +6 ms) — author to t_s; wub@212.970 s (step 14, -25 ms vs 1/16; sits on off -25 ms) — author to t_s; wub@213.214 s (step 15, +52 ms vs 1/16; sits on 1/24 -4 ms) — author to t_s; lead@211.087 s (step 3, -76 ms vs 1/16; sits on 1/32 +8 ms) — author to t_s; lead@211.194 s (step 3, +32 ms vs 1/16; sits on 1/24 -24 ms) — author to t_s; lead@212.132 s (step 9, -30 ms vs 1/16; sits on off +25 ms) — author to t_s; lead@212.254 s (step 10, -75 ms vs 1/16; sits on 1/32 +8 ms) — author to t_s; lead@212.370 s (step 10, +41 ms vs 1/16; sits on off +41 ms) — author to t_s; lead@212.738 s (step 12, +76 ms vs 1/16; sits on 1/32 -7 ms) — author to t_s; lead@212.854 s (step 13, +26 ms vs 1/16; sits on off +26 ms) — author to t_s; lead@213.058 s (step 14, +62 ms vs 1/16; sits on 1/32 -21 ms) — author to t_s; snare 2nd onset in slot 14 @213.075 s; lead 2nd onset in slot 3 @211.194 s; lead 2nd onset in slot 10 @212.370 s

```
80     213.329  kick   87.xx...6....x..  1/4
                snare  xx.xx...x....x..
                wub    .1.3.3x......x7.
                vocal  ................
                lead   .6.xx........4..
```

> kick@213.551 s (step 1, +56 ms vs 1/16; sits on 1/12 -0 ms) — author to t_s; kick@213.786 s (step 3, -43 ms vs 1/16; sits on 1/12 +13 ms) — author to t_s; kick@214.021 s (step 4, +26 ms vs 1/16; sits on off +26 ms) — author to t_s; kick@214.715 s (step 8, +53 ms vs 1/16; sits on off -31 ms) — author to t_s; kick@215.420 s (step 13, -75 ms vs 1/16; sits on 1/32 +8 ms) — author to t_s; snare@213.548 s (step 1, +53 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; snare@213.780 s (step 3, -49 ms vs 1/16; sits on 1/12 +7 ms) — author to t_s; snare@214.721 s (step 8, +58 ms vs 1/16; sits on 1/32 -25 ms) — author to t_s; snare@215.429 s (step 13, -67 ms vs 1/16; sits on 1/24 -11 ms) — author to t_s; wub@213.545 s (step 1, +50 ms vs 1/16; sits on 1/12 -6 ms) — author to t_s; wub@213.795 s (step 3, -34 ms vs 1/16; sits on 1/12 +22 ms) — author to t_s; wub@214.123 s (step 5, -39 ms vs 1/16; sits on 1/24 +16 ms) — author to t_s; wub@215.429 s (step 13, -67 ms vs 1/16; sits on 1/24 -11 ms) — author to t_s; wub@215.597 s (step 14, -65 ms vs 1/16; sits on 1/32 +18 ms) — author to t_s; lead@213.548 s (step 1, +53 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; lead@213.780 s (step 3, -49 ms vs 1/16; sits on 1/12 +7 ms) — author to t_s; lead@215.432 s (step 13, -64 ms vs 1/16; sits on 1/24 -8 ms) — author to t_s

```
81     215.995  kick   .6..xx...6...x..  
                snare  .xx.xx...x....x.
                wub    ......3..7.xx.+x
                vocal  ................
                lead   ..4..1......x...
```

> kick@216.123 s (step 1, -40 ms vs 1/16; sits on 1/24 +16 ms) — author to t_s; kick@216.596 s (step 4, -66 ms vs 1/16; sits on 1/32 +17 ms) — author to t_s; kick@216.869 s (step 5, +40 ms vs 1/16; sits on 1/12 -16 ms) — author to t_s; kick@217.533 s (step 9, +38 ms vs 1/16; sits on 1/12 -18 ms) — author to t_s; kick@218.242 s (step 13, +79 ms vs 1/16; sits on 1/32 -4 ms) — author to t_s; snare@216.134 s (step 1, -28 ms vs 1/16; sits on off +28 ms) — author to t_s; snare@216.372 s (step 2, +43 ms vs 1/16; sits on off -40 ms) — author to t_s; snare@216.604 s (step 4, -58 ms vs 1/16; sits on off +26 ms) — author to t_s; snare@217.545 s (step 9, +50 ms vs 1/16; sits on 1/12 -6 ms) — author to t_s; snare@218.250 s (step 14, -78 ms vs 1/16; sits on 1/32 +5 ms) — author to t_s; wub@216.941 s (step 6, -54 ms vs 1/16; sits on off +29 ms) — author to t_s; wub@217.533 s (step 9, +38 ms vs 1/16; sits on 1/12 -18 ms) — author to t_s; wub@217.803 s (step 11, -26 ms vs 1/16; sits on off -26 ms) — author to t_s; wub@218.035 s (step 12, +40 ms vs 1/16; sits on off +40 ms) — author to t_s; wub@218.250 s (step 14, -78 ms vs 1/16; sits on 1/32 +5 ms) — author to t_s; wub@218.389 s (step 14, +61 ms vs 1/16; sits on 1/32 -23 ms) — author to t_s; lead@216.372 s (step 2, +43 ms vs 1/16; sits on off -40 ms) — author to t_s; lead@218.035 s (step 12, +40 ms vs 1/16; sits on off +40 ms) — author to t_s; wub 2nd onset in slot 14 @218.389 s

```
82     218.662  kick   ..8...x...7...x.  1/4
                snare  .x....x...x...x.
                wub    +x.x.x....x5xx5.
                vocal  6...............
                lead   +x.5.x1......x..
```

> kick@218.964 s (step 2, -31 ms vs 1/16; sits on off -31 ms) — author to t_s; kick@220.363 s (step 10, +34 ms vs 1/16; sits on off +34 ms) — author to t_s; kick@221.057 s (step 14, +62 ms vs 1/16; sits on 1/32 -22 ms) — author to t_s; snare@218.880 s (step 1, +51 ms vs 1/16; sits on 1/12 -4 ms) — author to t_s; snare@220.369 s (step 10, +40 ms vs 1/16; sits on off +40 ms) — author to t_s; snare@221.074 s (step 14, +79 ms vs 1/16; sits on 1/32 -4 ms) — author to t_s; wub@218.619 s (step 0, -43 ms vs 1/16; sits on off +40 ms) — author to t_s; wub@218.738 s (step 0, +76 ms vs 1/16; sits on 1/32 -8 ms) — author to t_s; wub@219.208 s (step 3, +46 ms vs 1/16; sits on 1/24 -10 ms) — author to t_s; wub@219.443 s (step 5, -52 ms vs 1/16; sits on 1/24 +3 ms) — author to t_s; wub@220.369 s (step 10, +40 ms vs 1/16; sits on off +40 ms) — author to t_s; wub@221.037 s (step 14, +41 ms vs 1/16; sits on off +41 ms) — author to t_s; vocal@218.622 s (step 0, -40 ms vs 1/16; sits on off -40 ms) — author to t_s; lead@218.619 s (step 0, -43 ms vs 1/16; sits on off +40 ms) — author to t_s; lead@218.735 s (step 0, +73 ms vs 1/16; sits on 1/32 -10 ms) — author to t_s; lead@219.202 s (step 3, +40 ms vs 1/16; sits on 1/24 -15 ms) — author to t_s; lead@219.446 s (step 5, -49 ms vs 1/16; sits on 1/24 +6 ms) — author to t_s; lead@220.767 s (step 13, -62 ms vs 1/16; sits on 1/24 -6 ms) — author to t_s; wub 2nd onset in slot 0 @218.738 s; lead 2nd onset in slot 0 @218.735 s

```
83     221.329  kick   ..1....x........  1/4
                snare  ...x...x...x.xxx
                wub    xx.3x.x17..x..xx
                vocal  ................
                lead   xx..x.x1.....xx.
```

> snare@221.780 s (step 3, -49 ms vs 1/16; sits on 1/12 +6 ms) — author to t_s; snare@223.193 s (step 11, +31 ms vs 1/16; sits on 1/24 -24 ms) — author to t_s; snare@223.428 s (step 13, -67 ms vs 1/16; sits on 1/24 -12 ms) — author to t_s; snare@223.898 s (step 15, +70 ms vs 1/16; sits on 1/32 -14 ms) — author to t_s; wub@221.562 s (step 1, +67 ms vs 1/16; sits on 1/12 +11 ms) — author to t_s; wub@221.777 s (step 3, -52 ms vs 1/16; sits on 1/12 +4 ms) — author to t_s; wub@222.032 s (step 4, +37 ms vs 1/16; sits on off +37 ms) — author to t_s; wub@222.267 s (step 6, -61 ms vs 1/16; sits on 1/32 +22 ms) — author to t_s; wub@222.630 s (step 8, -32 ms vs 1/16; sits on off -32 ms) — author to t_s; wub@223.890 s (step 15, +61 ms vs 1/16; sits on 1/24 +6 ms) — author to t_s; lead@221.562 s (step 1, +67 ms vs 1/16; sits on 1/12 +11 ms) — author to t_s; lead@222.041 s (step 4, +46 ms vs 1/16; sits on off -38 ms) — author to t_s; lead@222.270 s (step 6, -58 ms vs 1/16; sits on 1/32 +25 ms) — author to t_s; lead@223.431 s (step 13, -64 ms vs 1/16; sits on 1/24 -9 ms) — author to t_s

```
84     223.995  kick   ...xx11.x5......  
                snare  .xx.xxx.........
                wub    .xxx.7x.x.......
                vocal  ................
                lead   .6.3.7..........
```

> kick@224.630 s (step 4, -32 ms vs 1/16; sits on off -32 ms) — author to t_s; kick@224.856 s (step 5, +28 ms vs 1/16; sits on off +28 ms) — author to t_s; snare@224.133 s (step 1, -28 ms vs 1/16; sits on off +27 ms) — author to t_s; snare@224.369 s (step 2, +40 ms vs 1/16; sits on off +40 ms) — author to t_s; snare@224.604 s (step 4, -58 ms vs 1/16; sits on off +25 ms) — author to t_s; snare@225.077 s (step 6, +82 ms vs 1/16; sits on 1/32 -2 ms) — author to t_s; wub@224.131 s (step 1, -31 ms vs 1/16; sits on 1/24 +24 ms) — author to t_s; wub@224.369 s (step 2, +40 ms vs 1/16; sits on off +40 ms) — author to t_s; wub@224.761 s (step 5, -68 ms vs 1/16; sits on 1/24 -12 ms) — author to t_s; wub@225.074 s (step 6, +79 ms vs 1/16; sits on 1/32 -5 ms) — author to t_s; lead@224.133 s (step 1, -28 ms vs 1/16; sits on off +27 ms) — author to t_s

```
85     226.662  kick   ..5..3..........  
                snare  ................
                wub    ................
                vocal  ..........x.xx.x
                lead   ................
```

> kick@227.460 s (step 5, -35 ms vs 1/16; sits on 1/24 +20 ms) — author to t_s; vocal@228.612 s (step 12, -50 ms vs 1/16; sits on off +34 ms) — author to t_s; vocal@228.891 s (step 13, +62 ms vs 1/16; sits on 1/12 +7 ms) — author to t_s


### outro

```
bar    t0       lane   0123456789abcdef   LFO
```

```
87     231.995  kick   ................  
                snare  ................
                wub    ................
                vocal  ..8..x.xx..x7...
                lead   ................
```

> vocal@232.298 s (step 2, -30 ms vs 1/16; sits on off -30 ms) — author to t_s; vocal@232.795 s (step 5, -34 ms vs 1/16; sits on 1/24 +22 ms) — author to t_s; vocal@233.114 s (step 7, -48 ms vs 1/16; sits on 1/12 +8 ms) — author to t_s; vocal@233.288 s (step 8, -40 ms vs 1/16; sits on off -40 ms) — author to t_s; vocal@233.770 s (step 11, -58 ms vs 1/16; sits on 1/12 -3 ms) — author to t_s; vocal@234.028 s (step 12, +33 ms vs 1/16; sits on off +33 ms) — author to t_s

```
88     234.662  kick   ................  
                snare  ................
                wub    ................
                vocal  ........7.x.x7.5
                lead   ........4.......
```

> vocal@236.251 s (step 10, -77 ms vs 1/16; sits on 1/32 +6 ms) — author to t_s; vocal@236.582 s (step 12, -79 ms vs 1/16; sits on 1/32 +4 ms) — author to t_s

```
89     237.328  kick   ................  
                snare  ................
                wub    ................
                vocal  4............+.7
                lead   ................
```

> vocal@239.459 s (step 13, -36 ms vs 1/16; sits on 1/24 +19 ms) — author to t_s; vocal@239.575 s (step 13, +80 ms vs 1/16; sits on 1/32 -3 ms) — author to t_s; vocal@239.746 s (step 15, -82 ms vs 1/16; sits on 1/32 +1 ms) — author to t_s; vocal 2nd onset in slot 13 @239.575 s

```
90     239.995  kick   ................  
                snare  ................
                wub    ................
                vocal  xx5.......x+.6..
                lead   ........4.3.....
```

> vocal@240.094 s (step 1, -67 ms vs 1/16; sits on 1/24 -12 ms) — author to t_s; vocal@240.411 s (step 2, +82 ms vs 1/16; sits on 1/32 -1 ms) — author to t_s; vocal@241.630 s (step 10, -32 ms vs 1/16; sits on off -32 ms) — author to t_s; vocal@241.755 s (step 11, -74 ms vs 1/16; sits on 1/32 +10 ms) — author to t_s; vocal@241.905 s (step 11, +77 ms vs 1/16; sits on 1/32 -6 ms) — author to t_s; lead@241.633 s (step 10, -29 ms vs 1/16; sits on off -29 ms) — author to t_s; vocal 2nd onset in slot 11 @241.905 s

```
91     242.661  kick   ................  
                snare  ................
                wub    ................
                vocal  ..........xx.x..
                lead   ................
```

> vocal@244.410 s (step 10, +82 ms vs 1/16; sits on 1/32 -1 ms) — author to t_s; vocal@244.573 s (step 11, +78 ms vs 1/16; sits on 1/32 -5 ms) — author to t_s; vocal@244.904 s (step 13, +76 ms vs 1/16; sits on 1/32 -8 ms) — author to t_s


### tail

```
bar    t0       lane   0123456789abcdef   LFO
```

```
92     245.328  kick   ........3.......  
                snare  ................
                wub    ................
                vocal  ................
                lead   ........3.......
```

```
94     250.661  kick   ................  1/4
                snare  ................
                wub    ..1....1........
                vocal  ................
                lead   ................
```

> wub@250.918 s (step 2, -77 ms vs 1/16; sits on 1/32 +6 ms) — author to t_s; wub@251.788 s (step 7, -39 ms vs 1/16; sits on 1/12 +16 ms) — author to t_s

```
97     258.661  kick   ................  
                snare  ................
                wub    ..........7...x.
                vocal  ................
                lead   ................
```

> wub@260.264 s (step 10, -64 ms vs 1/16; sits on 1/32 +20 ms) — author to t_s; wub@260.963 s (step 14, -31 ms vs 1/16; sits on off -31 ms) — author to t_s

```
99     263.994  kick   .............121  
                snare  ................
                wub    .........7....5.
                vocal  ................
                lead   ................
```

> kick@266.272 s (step 14, -56 ms vs 1/16; sits on off +28 ms) — author to t_s; kick@266.452 s (step 15, -42 ms vs 1/16; sits on 1/12 +13 ms) — author to t_s; wub@265.570 s (step 9, +75 ms vs 1/16; sits on 1/32 -8 ms) — author to t_s; wub@266.356 s (step 14, +29 ms vs 1/16; sits on off +29 ms) — author to t_s

```
100    266.661  kick   .23.34.1........  
                snare  ................
                wub    .4.2.11.........
                vocal  ................
                lead   .......+........
```

> kick@267.053 s (step 2, +59 ms vs 1/16; sits on 1/32 -25 ms) — author to t_s; kick@267.279 s (step 4, -48 ms vs 1/16; sits on off +35 ms) — author to t_s; wub@267.230 s (step 3, +69 ms vs 1/16; sits on 1/24 +14 ms) — author to t_s; wub@267.416 s (step 5, -79 ms vs 1/16; sits on 1/32 +5 ms) — author to t_s; lead@267.897 s (step 7, +70 ms vs 1/16; sits on 1/32 -13 ms) — author to t_s; lead 2nd onset in slot 7 @267.897 s

