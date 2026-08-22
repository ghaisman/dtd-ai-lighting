# Excision, Subtronics — *Bunker Buster VIP* · VERIFIED TIMELINE, EVIDENCE

**File** `music/Excision, Subtronics - Bunker Buster VIP.wav` · **analysed** 2026-08-22 ·
**annex** `docs/shows/excision_bunker_buster_timeline.json` ·
**lanes** `docs/shows/excision_bunker_buster_lanes.md` ·
**click proof** `logs/gate/lanes_excision_bunker_buster_click.wav` ·
**analysis report** `logs/gate/analysis_excision_bunker_buster_report.md`

This is the normative source of every time in the show file. It follows
`docs/shows/CHOREO_PROCESS.md` §1.3–§1.4. Nothing below is borrowed: no source
anywhere publishes a drop timestamp, a section map or a bar count for this
track, so every landmark is measured from this file and every number carries
the method that produced it.

---

## 0. THE HEADLINE, IN SIX LINES

| | |
|---|---|
| **BPM** | **145.000**, constant, ± 0.005 |
| **downbeat0** | **0.0000 s** — the file starts on a downbeat, at full level, on sample 0 |
| **meter** | 4/4, but **felt halftime**: the comb's strongest peak anywhere is 72.50 BPM |
| **duration** | 291.310375 s = **exactly 176 bars** (176 × 1.6551724 = 291.310345; error 1.5 samples) |
| **structure** | **bars 85–168 are a re-render of bars 1–84.** The whole second half is the first half + 139.0344828 s |
| **drops** | 61.2414 · 100.9781 · 200.2758 · 240.0008 s — and DROP 2 is *exactly* 84 bars after DROP 1 |

---

## 1. THE FILE IS THE RIGHT FILE

* 48 000 Hz, stereo, 16-bit PCM, **13 982 898 frames = 291.310375 s (04:51.31)**.
* Peak 1.0, whole-file RMS −6.67 dBFS. A loudness-war master with no headroom;
  every "level step" in this annex is quoted **per band** because the broadband
  number is compressed flat.
* **The published length is 4:51** on Beatport, songbpm and the Spotify listing
  — track 24 of Subtronics' *ANTIFRACTALS*, Cyclops Recordings, 2022-12-16.
  Same master.
* Indexed in `songbrain/db.npz` at row 90, **content key `4d3fd41b5570943b`**,
  38 576 postings, `durs[90] = 291.310375` — an exact match. `build_db --check`
  reports *every music/\*.wav is indexed*. The show file's `source_file` must
  resolve to that key or `LOCKED_HARD` is unreachable (CHOREO_PROCESS trap 3).

### Web cross-check, and where the audio overrules it

| claim | source | verdict |
|---|---|---|
| 145 BPM, key C | songbpm.com, Musicstax | **CONFIRMED** — measured 145.000 ± 0.005 |
| "can also be used half-time at 73 BPM" | songbpm.com | **CONFIRMED** — the comb agrees, see §2 |
| 4:51 | Beatport, songbpm, Spotify | **CONFIRMED** — 291.310 s |
| **109 BPM, E minor** | **Beatport** | **REJECTED.** The comb finds nothing at 109. 108.75 = 145 × 0.75 *does* score (0.0223) — a three-quarter mis-latch |
| drop timestamps / section map | *nobody* | **does not exist**. 1001tracklists carries only the non-VIP original |
| the 84-bar mirror | *nobody* | **not documented anywhere.** Found by correlation, §4 |

---

## 2. THE GRID — 145.000 BPM, downbeat0 = 0.000, proven five ways

`beat 0.4137931034 s · bar 1.6551724138 s · 1/16 step 0.1034482759 s · 176 bars`

### Method 1 — envelope comb (no library, no tracker)

Band-limited superflux on the raw mix at 375 fps (2048/128 STFT, 3-bin max
filter, 8 ms lag), drift removed, then a comb over every phase.

| BPM | comb score | note |
|---|---|---|
| 72.50 | **0.0533** | the halftime pulse — the strongest peak in the file |
| **145.00** | **0.0370** | the beat |
| 108.75 | 0.0223 | = 145 × ¾ |
| 217.50 | 0.0183 | = 145 × 1.5 |
| 116.00 | 0.0147 | first non-harmonic rival |
| 144.00 | 0.0063 | |
| 146.00 | 0.0060 | |
| **143.55** (songbrain) | **0.0055** | 6.7× under 145 |
| **150.00** | **0.0048** | 7.8× under 145 |

At 0.01 BPM resolution the peak is a razor: **145.000 → 0.03695**, 145.010 →
0.03164, 144.990 → 0.02889.

**Nine independent windows** (0.005 BPM resolution) — intro / groove / drop 1 /
drop 1B / melodic / groove 2 / drop 2 / drop 2B / whole file — peak at
145.030 / 145.005 / 144.985 / 144.990 / 145.035 / 145.005 / 144.985 / 144.990 /
**145.000**. Spread 0.050 BPM over 291 s with **no monotonic trend**: constant,
not drifting.

### Method 2 — madmom (shares no code with method 1)

`RNNDownBeatProcessor` + `DBNDownBeatTrackingProcessor` (4/4, 100 fps,
120–180 BPM) in the `.venv-mm` sidecar, scored **against** the locked grid — the
grid was never taken from it.

| read | n | \|err\| < 20 ms | < 30 ms | < 50 ms | median |
|---|---|---|---|---|---|
| DBN downbeat-tracker beats | 677 | **90.0 %** | 95.9 % | **97.2 %** | +4.5 ms |
| DBN plain beat-tracker | 699 | 80.8 % | 90.3 % | 94.8 % | +9.3 ms |
| DBN **downbeats** vs our **bar lines** | 170 | — | — | **97.1 % < 60 ms** | +2.4 ms |

Per section, within 50 ms: intro **100 %**, groove+build **100 %**, drop-1
complex **100 %**, breakdown+melodic **100 %**, groove-2+build-2 **100 %**,
drop-2 complex **98.1 %**, outro+tail **56.8 %** — the last figure is the music
decaying below −45 dBFS, not a disagreement.

madmom's own least-squares fit of its 170 downbeats gives a bar of 1.655605 s
(**144.9621 BPM**) with an intercept of **−0.021 s**: it agrees on the tempo to
0.04 BPM and on the phase to 21 ms, independently.

### Method 3 — the structural regression (the decisive one)

Sixteen bar-line impacts located on the raw waveform by the **50 % crossing of
the floor-to-plateau step** in a zero-phase 20 Hz–16 kHz envelope (3 ms window).
Fitted against `t = k × 1.6551724 s`, k integer, anchored on **nothing**:

| annex bar | measured | grid | drag |
|---|---|---|---|
| 33 | 52.9657 | 52.96552 | **+0.2 ms** |
| 37 | 59.5857 | 59.58621 | −0.5 |
| **38 (DROP 1)** | **61.2414** | 61.24138 | **−0.0** |
| 42 | 67.8620 | 67.86207 | −0.1 |
| 46 | 74.4829 | 74.48276 | +0.1 |
| 53 | 86.0704 | 86.06897 | +1.4 |
| 61 | 99.3107 | 99.31034 | +0.4 |
| 85 | 139.0351 | 139.03448 | +0.6 |
| 117 | 192.0080 | 192.00000 | +8.0 |
| **122 (DROP 2)** | **200.2758** | 200.27586 | **−0.1** |
| 126 | 206.8968 | 206.89655 | +0.2 |
| 134 | 220.1380 | 220.13793 | +0.1 |
| 137 | 225.1053 | 225.10345 | +1.9 |
| 145 | 238.3453 | 238.34483 | +0.5 |
| 146 | 240.0008 | 240.00000 | +0.8 |
| 24 | 38.0799 | 38.06897 | +10.9 |

Twelve of sixteen inside ±1 ms.

### Method 3b — the long baseline

**DROP 1 at 61.2414 s and DROP 2 at 200.2758 s are 139.0344 s apart.
84 bars at 145.000 BPM is 139.034483 s.** The slip is **0.1 ms over 336 beats**,
which bounds the tempo at 145.000 ± 0.0005 BPM. `uncertainty_bpm` is published
at the more cautious 0.005 only because the crossing estimator itself is not
better than a millisecond.

### Method 3c — the file length

**176 bars at 145.000 BPM = 291.310345 s. The file is 291.310375 s.**
Difference: 30 microseconds — **1.5 samples**. The master is an exact integer
number of bars, and it starts at full level on sample 0 with no fade and no
digital silence (|y| per 1 ms = 0.472 at sample 0, 0.900 by 0.020 s).
So `downbeat0_s = 0.0000` is not "close to zero", it *is* zero.

### Method 4 — the 1/16 lattice

Circular (von Mises) fit of every detected onset against the 103.448 ms step:

| band | intro | groove A | drop 1 | drop 1B | groove B | drop 2 | drop 2B | all |
|---|---|---|---|---|---|---|---|---|
| 2–8 kHz | R 0.99, −3.9 ms | 0.99, −8.3 | 0.84, −4.8 | 0.82, −1.1 | 0.98, −8.1 | 0.87, −5.7 | 0.78, −2.2 | 0.89, −5.1 |
| 450–2000 Hz | 0.99, −1.7 | 0.98, −7.0 | 0.80, −1.9 | 0.58, +11.8 | 0.94, −7.2 | 0.85, −3.7 | 0.64, +2.6 | 0.85, −2.3 |
| 20–150 Hz | — | 0.74, **+9.9** | 0.70, **+15.1** | 0.53, +13.2 | 0.79, +9.1 | 0.66, +13.8 | 0.62, −0.6 | 0.66, **+12.2** |

The −2 to −8 ms on the transient bands is the known early bias of a
60 %-of-peak attack estimator. **The +9 to +15 ms on the low band is not a
different grid — it is the sub lag (§3).**

### What was rejected, and why

* **songbrain's 143.55 BPM.** Its `fault_rate` compares each inter-beat interval
  to a *local* median, so a grid that is 1 % slow everywhere still reports
  `fault_rate 0.0` and `grid_confidence 1.0` — the documented blind spot. At
  143.55 BPM the accumulated error over 291 s is **2.9 s, nearly two bars**. Its
  own `curve_bpm` wanders 143.55 → 198.77 while `bpm.variable` is `false`, and
  its `sd` is 8.725 on a track whose tempo is constant to ±0.005.
* **Beatport's 109 BPM.** No comb support. See §1.

---

## 3. THE SUB LAG — +25.6 ms, and why every flash goes on the kick

The 20–150 Hz 50 % crossing lands **+25.1 to +26.1 ms behind the broadband
50 % crossing** at annex bars 33 / 37 / 38 / 42 / 46 / 61 / 122 / 126 / 134 / 145:
**median +25.6 ms, sd 0.3 ms over ten slams.** DROP 1 and DROP 2 give the same
number to 0.1 ms.

It is a property of the **sound**, not of the analysis — it moves with the
filter corner and with the crossing fraction, exactly as a physical
group-delay/attack effect must:

| corner | < 60 Hz | < 80 | < 100 | < 150 | < 200 | < 300 |
|---|---|---|---|---|---|---|
| lag | +60.9 ms | +47.5 | +34.7 | **+25.6** | +16.6 | +9.6 |

| crossing fraction | 10 % | 25 % | 50 % | 75 % |
|---|---|---|---|---|
| lag | +2.8 ms | +21.5 | **+25.6** | +26.9 |

**Consequence for authoring:** put every flash, stab and slam on the **kick**
lane (the broadband transient). A cue placed on the wub/sub lane at a section
boundary is a DMX frame late. This is the same phenomenon Pop Off measured at
+28.9 ms; here it is +25.6.

---

## 4. THE STRUCTURE — 176 bars, and the second half *is* the first half

### 4.1 The phrase map

```
bars   1– 16  (16)  INTRO          no sub at all; 1/16 hat figure from bar 3
bars  17– 32  (16)  GROOVE A       sub alternates bar-on / bar-off
                    bar 24  KILL   whole-bar sub kill + VOCAL SHOUT 1
                    bar 32  VOID   1-bar total sub kill
bars  33– 36  ( 4)  BUILD          a DESCENDING filter, not a riser
bars  37– 52  (16)  DROP 1         bar 37 starve, bar 38 SLAM 61.2414 s
bars  53– 60  ( 8)  DROP 1 RIDE    mid-forward roll; bar 60 KILL
bars  61– 76  (16)  DROP 1B        bar 61 refill, bar 62 SLAM 100.9781 s
bars  77– 84  ( 8)  BREAKDOWN      the deepest hole in the track
--------------------------------------------------------------  84 bars
bars  85–168  (84)  THE SAME 84 BARS AGAIN, +139.0344828 s
bars 169–176  ( 8)  TAIL           decay to digital silence
```

The only block that is not a power of two is the **4-bar build**.

### 4.2 The 84-bar mirror is measured, not asserted

| 4-bar block from | mel corr @ 84 bars | @ 83 | @ 85 | raw-waveform corr @ 84 |
|---|---|---|---|---|
| bar 0 | 0.919 | 0.531 | 0.736 | 0.780 |
| bar 8 | 0.898 | 0.760 | 0.781 | 0.874 |
| bar 16 | 0.956 | 0.750 | 0.777 | 0.825 |
| bar 24 | 0.969 | 0.685 | 0.867 | 0.790 |
| bar 28 | **0.983** | **0.414** | **0.289** | — |
| **bar 32 (the build)** | 0.880 | 0.514 | 0.480 | **0.224** ← genuinely different |
| bar 37 (DROP 1) | 0.902 | 0.225 | 0.070 | 0.721 |
| bar 44 | 0.910 | 0.643 | 0.662 | 0.791 |
| bar 52 | 0.916 | 0.845 | 0.853 | 0.802 |
| bar 61 | 0.759 | 0.402 | 0.398 | 0.603 |
| bar 72 | 0.949 | 0.581 | 0.537 | 0.759 |
| bar 76 | 0.919 | 0.785 | 0.885 | 0.786 |
| **bar 80 (deep breakdown)** | 0.874 | 0.837 | 0.855 | **0.020** ← genuinely different |

A raw-waveform correlation of 0.60–0.87 over four bars of a dense mix means the
**same audio**, layered differently — an unmatched block reads 0.020.

**What this buys the choreographer:** every cue authored for the first half maps
onto the second half by adding **139.0344828 s**. The two blocks that must be
authored twice are the 4-bar build (bars 33–36 vs 117–120) and the deep
breakdown vs the outro (bars 81–84 vs 165–168).

**What it costs:** an identity hazard. Any fingerprint anchor in bars 1–84 has a
near-twin 84 bars later, and the rival score cannot see it because it scans only
±3.5 s. Nothing in the engine confuses them unless the song lock's position
estimate is 139 s out — but a DB match landing on the wrong half would produce a
show that is internally consistent and 139 s wrong. Worth one wire-gate
assertion.

### 4.3 The three devices this track actually uses

**(a) There are NO risers into the drops.** The only uplift ramp in the file is
**136.620 → 140.235 s** (2–8 kHz **+20.1 dB**, 8–16 kHz **+32.1 dB**, peak slope
15.7 dB/s) and it leads into the *melodic return*, not into a drop. Every
approach to a drop is a **descent**: the two bars before DROP 1 fall −27.6 dB in
8–16 kHz and the two before DROP 2 fall −9.9 dB. *Bunker Buster builds by
removing.* A show that plays "riser ⇒ rising laser" into these drops is
contradicting the music.

**(b) The pre-drop device is a VOID — and it is a LOW-END void, not a
blackout.** Across 60.000–61.241 s the 20–150 Hz median is **−70.9 dBFS** while
the broadband RMS still bursts to **−13.9 dBFS at 60.49 s** and −15.0 at 60.90 s:
the top keeps chopping all the way to the slam. Same at 199.034–200.276 s
(median −72.8 dBFS). Under RL-BRIEF the laser void's `lit 0` ends **AT** the slam
(`dur = t_slam − t0`) — here that is 1.241 s (0.75 bar) — but a *full* blackout
across those bars would be the show disagreeing with the music. Kill the
low-driven looks; keep something answering the top chops.

**(c) The in-drop gate closes on BEAT 4, not on the bar line.** One bar in four
inside every drop has its sub gated out, and the gate shuts **one beat early**:
measured at **65.820 s** (20–150 Hz −6.5 → −26.8 dBFS in 30 ms) against a bar
line of 66.2069 s — that is a *gate*, not a decay (a decay on this track takes
150 ms). Gated bars, 1-based: **41/45/49, 65/69/73, 125/129/133, 149/153/157.**
Author to `at.t_s`.

**(d) The grooves breathe on TWO bars.** In both grooves the sub alternates
bar-on / bar-off with an 8 dB swing (bars 17–24 and 101–108). The 2-bar cycle,
not the bar, is the unit a groove look should move on.

---

## 5. THE VOCAL — there is one, songbrain says there isn't, and it plays twice

`songbrain.json` publishes `vibe.vocal_available: false`. That is wrong.

The track carries **exactly two vocal events, and they are the same sample**:

| # | attack | release | annex bar | length |
|---|---|---|---|---|
| 1 | **38.150 s** ± 15 ms | 39.720 s | 24 | 1.570 s |
| 2 | **177.185 s** ± 15 ms | 178.750 s | 108 | 1.565 s |

**177.185 − 38.150 = 139.035 s = 84.0004 bars.** Same placement in the bar to
3 ms.

Evidence:

* htdemucs vocals-stem 10 ms RMS rises −43.7 dBFS (38.100 s) → −27.4 (38.140) →
  −16.6 (38.160). The stem sits **within 1.2 dB of the mix** there, while drums
  are at −48.6 dBFS and bass at −59.6: the shout is alone in the sub hole.
* `pyin`: **53.7 % voiced, f0 median 175.2 Hz with an IQR of 62.8 Hz** — a
  *moving* pitch — spectral flatness 0.0138. Speech-like.
* Mel-spectrogram correlation between the two windows: **0.968**.
* A template match of the bar-24 shout across the whole vocals stem returns
  **0.994 at 38.139 s** and **0.969 at 177.180 s** against a p95 baseline of
  0.608 — **nothing else in the file scores above 0.67**.
* Each phrase releases 4 ms / 9 ms *before* the sub returns on the next bar
  line. It fills exactly one bar.

**And what is NOT a vocal.** Four windows satisfy the a-cappella premise (drums
and bass absent, mix loud): 51.36–54.18, 96.29–100.68, 190.40–193.21 and
197.77–198.59 s. All four are the **pre-drop synth** — `pyin` returns a
dead-stable f0 of **290–296 Hz with an IQR of 17.6–18.1 Hz** over a harmonic
stack at 592/603/614 and 1163/1174 Hz (exact octaves, no formant motion).
`acappella` is therefore **False** for this song: splicing the mix in would
transcribe the pre-drop synth as speech.

---

## 6. FINGERPRINT ANCHORS — and the finding that inverts the Overthinker rule

Every candidate was scored through the **gate-8 room chain** with
`logs/gate/gate8_harness/anchor_room_bench.py`, on the engine's own
`signature` / `sig_score` / `LiveBands` / `AnchorMatcher` code path, on **four
independent realisations**: seed 20260822 @ 25 dB SNR, seed 20260821 @ 25 dB,
seed 7 @ 25 dB, seed 99 @ **22 dB**.

### 6.1 The ladder that ships — 19 rungs, all four rooms

| t (s) | bar | rival | bar | clean | room ×4 | worst margin |
|---|---|---|---|---|---|---|
| **0.8276** | 1 | 0.535 | 0.620 | 0.989 | 0.986 / 0.984 / 0.985 / 0.989 | **+0.364** |
| 1.6552 | 2 | 0.607 | 0.667 | 0.995 | 0.987 / 0.986 / 0.987 / 0.981 | +0.314 |
| 3.3103 | 3 | **0.342** | 0.620 | 0.991 | 0.981 / 0.983 / 0.968 / 0.954 | +0.334 |
| 13.2414 | 9 | 0.720 | 0.780 | 0.990 | 0.923 / 0.916 / 0.915 / 0.939 | +0.135 |
| 26.4828 | 17 | 0.450 | 0.620 | 0.982 | 0.991 / 0.991 / 0.991 / 0.990 | +0.370 |
| 38.0799 | 24 | 0.539 | 0.620 | 0.990 | 0.973 / 0.962 / 0.952 / 0.946 | +0.326 |
| 52.9657 | 33 | 0.399 | 0.620 | 0.985 | 0.940 / 0.935 / 0.933 / 0.928 | +0.308 |
| **59.5857** | 37 | 0.497 | 0.620 | 0.985 | 0.977 / 0.971 / 0.976 / 0.959 | +0.339 |
| 86.0690 | 53 | 0.528 | 0.620 | 0.988 | 0.977 / 0.976 / 0.975 / 0.976 | +0.355 |
| 99.3107 | 61 | 0.809 | 0.869 | 0.985 | 0.907 / 0.928 / 0.917 / 0.898 | +0.029 |
| 125.7931 | 77 | 0.470 | 0.620 | 0.993 | 0.985 / 0.987 / 0.986 / 0.985 | +0.365 |
| 139.0351 | 85 | 0.428 | 0.620 | 0.991 | 0.976 / 0.976 / 0.960 / 0.966 | +0.340 |
| 162.2069 | 99 | 0.471 | 0.620 | 0.995 | 0.977 / 0.984 / 0.978 / 0.977 | +0.357 |
| 177.1143 | 108 | 0.477 | 0.620 | 0.984 | 0.973 / 0.979 / 0.971 / 0.966 | +0.346 |
| 192.0080 | 117 | 0.370 | 0.620 | 0.989 | 0.959 / 0.948 / 0.962 / 0.944 | +0.324 |
| **198.6207** | 121 | 0.722 | 0.782 | 0.989 | 0.958 / 0.937 / 0.961 / 0.929 | +0.147 |
| 225.1034 | 137 | 0.508 | 0.620 | **0.997** | 0.983 / 0.982 / 0.982 / 0.981 | +0.361 |
| 238.3453 | 145 | 0.783 | 0.843 | 0.987 | 0.914 / 0.919 / 0.916 / 0.896 | +0.053 |
| 264.8276 | 161 | 0.415 | 0.620 | 0.995 | **0.992 / 0.992 / 0.991 / 0.992** | **+0.371** |

**Arm time = 0.8276 + `SIG_POST_S` 0.5 + tol 0.060 = 1.388 s.** If the first two
rungs miss on a bad position estimate the third answers at 3.870 s and the
fourth at 13.801 s. The first musical event of any consequence is bar 16 at
24.8276 s, so **even the worst rung arms 11 s early.**

Gaps: 1.65, 9.9, 13.2, 11.6, 14.9, 6.6, 26.5, 13.2, 26.5, 13.2, 23.2, 14.9,
14.9, 6.6, 26.5, 13.2, 26.5 s. **No desert longer than 26.5 s** — one 16-bar
phrase — against the 62 s deserts CHOREO_PROCESS calls a gate blocker.

### 6.2 THE FINDING: on this track, the drop slams are the WORST anchors

| rejected | rival | bar | clean | room ×4 | verdict |
|---|---|---|---|---|---|
| **61.2414 (DROP 1)** | 0.750 | 0.810 | 0.980 | 0.810 / 0.822 / 0.792 / 0.800 | **1 of 4 clears, by 0.000** |
| 61.2669 (its sub crossing) | 0.765 | 0.825 | 0.979 | 0.822 / 0.821 / 0.800 / 0.787 | fails 3 of 4 |
| **200.2758 (DROP 2)** | 0.768 | 0.828 | 0.969 | 0.784 / 0.790 / 0.769 / 0.784 | **fails all four** |
| 200.3013 (its sub crossing) | 0.789 | 0.849 | 0.966 | 0.788 (s1) | fails |
| 199.4483 (inside the void) | 0.605 | 0.665 | 0.897 | 0.525 (s1) | fails badly |

DROP 1 is a **+60.4 dB** low-band step — the biggest single event in the track —
and it is the *worst* anchor measured on it. Two causes, both measured:

1. **The drop body repeats every bar**, so the ±3.5 s rival scan always finds a
   near-twin and the confirm bar is dragged up to 0.81–0.83.
2. **The anchor's own window (−0.4 s … +0.5 s) straddles a low-end void** that a
   microphone chain fills with its own noise floor. 199.4483 s — *inside* the
   void — scores 0.525 against a 0.665 bar, which is CHOREO_PROCESS §1.3's "an
   anchor on near-silence is unusable through a microphone" in one number.

**The Overthinker intuition — "the biggest step is the best anchor" (5.335 s,
+71.78 dB) — is FALSE here.** The replacements are the **starve bars**
59.5857 s and 198.6207 s, 1.66 s before their slams, which clear the bar by
+0.339 and +0.147 at worst. The show still has a full bar of lead time into
each drop.

### 6.3 `confirm_n`

Affordable at 1 **or** 2. Rungs 1, 2 and 3 all sit inside the first 3.4 s and all
three clear on all four realisations, so `confirm_n: 2` costs
3.870 − 1.388 = **2.48 s** of arm time and reaches no cue that a ladder could
have reached anyway (the first authored bar is bar 1, at t = 0).

---

## 7. THE ONSET LANES — 45/45 landmark checks pass

`tools/transcribe_lanes.py --song bunker` (config added alongside `overthinker`,
`popoff` and `angst`; tag `excision_bunker_buster`).

| lane | published | 3/3 | 2/3 | mean agree | median spread | median \|res\| vs 1/16 | off-16 | truly off-grid | rejected |
|---|---|---|---|---|---|---|---|---|---|
| kick | 510 | 330 | 180 | 2.65 | 18.0 ms | 16.2 ms | 20.8 % | 4 (0.8 %) | 554 |
| snare | 593 | 257 | 336 | 2.43 | 2.9 ms | 3.8 ms | 11.5 % | 5 (0.8 %) | 672 |
| wub | 317 | 103 | 214 | 2.33 | 8.7 ms | 13.9 ms | 32.5 % | 4 (1.3 %) | 934 |
| vocal | 95 | 60 | 35 | 2.63 | 6.0 ms | 13.3 ms | 27.4 % | 0 | 52 |
| lead | 907 | 657 | 250 | 2.72 | 3.6 ms | 4.4 ms | 9.9 % | 10 (1.1 %) | 594 |

**Signed residual against the grid:** kick −1.1 ms, snare −0.6, wub +0.7,
vocal +1.6, lead +3.9 ms (n = 510 / 593 / 317 / 95 / 907). Every lane is inside
4 ms of the grid this annex fixed, from a detector that never saw it.

All 19 impact checks answer within ±18 ms (median ≈ −5 ms). Both measured
beat-4 pickups answer. All 8 quiet windows are clear. Both vocal shouts are
carried and the phrase edges land within **15 ms** of the annex's
`speech_start` / `speech_end`. Kick and snare both have modal slot **0** with a
66 % / 64 % on-beat share.

### 7.1 THE WUB LANE IS EMPTY IN ALL FOUR DROPS — a separation failure, not music

htdemucs routes this track's growl to `other` (DROP 1, DROP 2) or splits it
between `drums` and `other` (DROP 1B, DROP 2B) and leaves `bass` **empty**:

| 20–60 Hz median | mix | drums | bass | other |
|---|---|---|---|---|
| intro | −28.1 | −77.3 | **−29.1** | −57.3 |
| melodic | −27.2 | −68.7 | **−28.4** | −55.9 |
| **DROP 1** | **−8.4** | −38.1 | **−70.0** | **−10.2** |
| DROP 1B | −8.7 | **−25.2** | −69.4 | −18.7 |
| **DROP 2** | **−8.9** | −46.7 | **−70.5** | **−10.2** |

The bass stem is **62 dB under the mix in the loudest low end of the track**,
while in the intro and the melodic section — where the bass *is* tonal — it
tracks the mix to within 1 dB. The growl is a broadband, transient-rich noise
source and the model will not call it a bass. Because M2 *and* M3 both read the
bass stem, the wub lane loses its vote and publishes **0** onsets in all four
drops while publishing 100 in the intro and 74 in the melodic section.

**Do not read that as "there is no wobble in the drops."** The substitutes,
both verified in the sheet: the **kick** lane answers every drop at 2.3–6.4
onsets/bar and the **snare** lane at 3.6–6.8. For the wobble *rate* the annex
carries a separate `growl_supplement` block, measured on the **raw mix** with
the same Goertzel estimator and flagged single-method because it is not voted:

| drop | bars with a clear rate | modal rate | growl onsets/bar (M1) |
|---|---|---|---|
| drop 1 | 4 / 15 | 1/4 | 5.00 |
| drop 1 ride | 6 / 7 | 1/4 | 7.86 |
| drop 1B | 4 / 15 | 1/4T | 5.07 |
| drop 2 | 3 / 15 | 1/4 | 4.80 |
| drop 2 ride | 5 / 7 | 1/4 | 8.00 |
| drop 2B | 6 / 15 | 1/4T | 5.13 |

**The drops are not a steady wobble.** Only 3–6 of every 15 drop bars return an
unambiguous rate; the rest are note sequences with no single periodicity —
which is what a modern riddim drop *is*. Where a rate is clear it is 1/4 or
1/4T, i.e. **one growl per beat at 145 BPM = the 72.5 BPM halftime pulse**. Only
the RIDE sections are periodic enough to read (6/7 and 5/7 bars clear, median
rel 1.00). Drive `size_follow` from the **onset** lane, not from a rate.

### 7.2 Off-grid work

Two events are genuinely off the bar grid and **must** be authored to `at.t_s`:

* the build's hard low cut at **58.660 s**, 99 ms *ahead* of the bar-36.5
  half-bar (58.7586 s);
* its 84-bar mirror at **197.700 s**, 93 ms ahead of 197.7931 s.

The in-drop gates (§4.3c) are also off the bar line by design. Otherwise this
master **does not drag**: the largest measured impact drag in the whole track is
**+18.5 ms** (bar 87) and the next is +17.4 ms (bar 45); everything else is
inside ±11 ms.

Section boundaries that carry no transient (bars 9, 16, 17, 53, 77, 87, 93,
99–101, 137, 161, 162, 169) are published **on** the grid bar line at ±25–40 ms.
Their band-level midpoint crossings sit systematically ≈ 0.4 s — **one beat** —
early, because the change is announced by a beat-4 fill. That is music, not
measurement error: a cue on the bar line is correct for the body of the change
and one beat late for the fill.

---

## 8. THE OVERRIDE TABLE — `songbrain.json`, treated as a hypothesis

`training_data/session_20260611_015658_auto-excision-subtronics-bunker-buster-vip/songbrain.json`

| field | artifact | truth | cost if believed |
|---|---|---|---|
| `bpm.global` | 143.55 | **145.000** | 2.9 s (≈ 2 bars) of accumulated error by the end |
| `bpm.sd` / `variable` | 8.725 / `false` | constant to ±0.005 | self-contradictory; `curve_bpm` wanders to 198.77 |
| `grid.grid_confidence` | 1.0 | — | the local-median blind spot, again |
| `grid.n_downbeats` | 172 | **176** | 4 bars |
| `drops[0]` | 24.8337 s | **not a drop** — the 1-bar intro lift (bar 16) | a false drop 36 s early |
| `drops[1]` | 61.2426 s | 61.2414 s | **+1.2 ms — correct** |
| `segments[0]` | "build 1.66–26.49" | the **INTRO**; 8–16 kHz is flat within 2 dB across bars 3–15 | a rising look over a flat section |
| `segments[2..3]` | drop 61.24–97.66, drop 97.66–127.45 | the real edit is 100.9781 s, not 97.66 | 3.3 s |
| `segments[5]` | "breakdown 139.03–165.52" | the **MELODIC RETURN** — the intro material re-run | a "deep" look over the track's prettiest section |
| `segments[11]` | "outro 280.15–291.31" | the outro starts at **264.8276 s** | 12 bars |
| `vibe.vocal_available` | `false` | **two shouts**, 38.150 s and 177.185 s | the entire vocal layer |
| — | *silent* | **bars 85–168 are a re-render of bars 1–84** | the single most useful fact in the file |

Its four *drop times* are the one thing it got right: `drops[1]` is +1.2 ms.

---

## 9. WHAT THIS TRACK GIVES THE DYNAMIC-RANGE DIRECTION — and what it fights

The user's contrast law asks for calm outside the drops and everything inside
them. Measured, drop-class (74 bars) against non-drop (94 bars, tail excluded):

| quantity | drop | non-drop | ratio |
|---|---|---|---|
| broadband RMS | −4.59 dBFS | −8.85 dBFS | **+4.3 dB** |
| 20–150 Hz | −8.02 dBFS | −14.62 dBFS | **+6.6 dB** |
| **all onsets / bar** | 14.58 | 14.29 | **1.02×** |
| kick / bar | 3.69 | 2.52 | 1.46× |
| **snare / bar** | 5.28 | 2.15 | **2.46×** |
| lead / bar | 4.50 | **6.11** | **0.74×** |
| wub / bar | 0.57 | 2.93 | 0.19× (separation artefact) |
| vocal / bar | 0.54 | 0.59 | 0.92× |

**Read that carefully.** The music's own *note density is flat* (1.02×). The
contrast in this track lives in the **low end** (+6.6 dB) and in the **drum
lanes** (snare 2.46×, kick 1.46×), not in the note count. And the **lead lane is
busier outside the drops than inside them** (0.74×) — the intro, the melodic
return and both grooves are carried by a 1/16 hat/arp figure at 6–10 onsets per
bar.

So: **a show that answers notes will be exactly as busy in the intro as in the
drop, and will fail the direction while passing every law.** The contrast has to
be imposed by the show — and the good news is the music will not resist it,
because the density outside the drops belongs to a hat figure a calm look is
entitled to ignore. Drive the drops from **kick + snare** (the only lanes that
escalate), and drive the non-drops from **section-scale events**, not from
notes. There are only 62 landmarks in 291 s; outside the drops there are
**11 section boundaries, 6 sub kills, 2 voids, 2 starves, 1 riser and 2 vocal
shouts** — 24 events across 94 bars. That is the calm show's whole vocabulary,
and it is about **0.26 events per bar** if you answer every one of them.

Two more gifts:

* **44 % of the track is drop-class** (74 of 168 bars, tail excluded), in two
  symmetric halves. The show is a 16-bar intro, a 16-bar groove, a 4-bar build,
  a 39-bar drop complex and an 8-bar breakdown — **twice**.
* **The two deepest holes are 10.3 s and 23.4 s long** (128.710–139.030 s, and
  267.900 s to the end). A 2-bar laser rest is a legitimate section choice under
  the direction; here the music offers a **6-bar** one and an **8-bar** one, and
  the breakdown's only content is a lead line at 5.5 onsets/bar.

---

## 10. FILES

| | |
|---|---|
| annex (normative) | `docs/shows/excision_bunker_buster_timeline.json` |
| this document | `docs/shows/excision_bunker_buster_evidence.md` |
| lane sheet (bar-by-bar step strings) | `docs/shows/excision_bunker_buster_lanes.md` |
| click proof (song −12 dB + one click per onset per lane + bar lines) | `logs/gate/lanes_excision_bunker_buster_click.wav` |
| lane metrics | `logs/gate/lanes_excision_bunker_buster_metrics.json` |
| analysis report | `logs/gate/analysis_excision_bunker_buster_report.md` |
| anchor room bench, 4 realisations | `logs/gate/gate8_harness/bunker_anchor_s{1,2,3,4}.json`, `bunker_anchor_alt*.json` |
| room WAVs | `logs/gate/gate8_harness/room_bunker_s{20260822,20260821,7,99}.wav` |
| tool config | `tools/transcribe_lanes.py` → `SONGS["bunker"]` |
