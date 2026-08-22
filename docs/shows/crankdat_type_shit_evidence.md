# Crankdat & NGHTMRE — TYPE SH\*T (feat. Duke Deuce) — deep verified timeline (evidence report)

**Audio** `music/Crankdat - Type Shit.wav` — 44 100 Hz, stereo, 16-bit PCM,
9 387 008 frames = **212.8573 s**, peak 1.000 (the master clips to full scale).
**Content key** `59cfcce799407830`, `songbrain/db.npz` row 48, indexed duration
212.857375 s — the song is in the fingerprint index, so `LOCKED_HARD` is
structurally reachable.
**Annex** `docs/shows/crankdat_type_shit_timeline.json` — 91 landmarks, 22
fingerprint anchors, 18 sections, **82 sub events**, plus the `lanes` block.
**Lane sheet** `docs/shows/crankdat_type_shit_lanes.md`.
**Analysed** 2026-08-22.

Everything below is measured off this WAV. Where a published figure and the
audio disagree, the audio wins and the disagreement is stated.

---

## 0. The six things a show designer must not get wrong on this track

1. **87.500 BPM, not 172–175.** madmom's DBN flips octave *inside the file*
   (0.34 s beats over 0–70 s and 120–160 s, 0.69 s beats over 70–120 s and
   160–195 s) and the batch songbrain artifact publishes 172.27 BPM with
   `grid.disputed: true`. Four independent methods return **87.500 ± 0.005**.
   At 87.500 a 1/16 is **171.429 ms**, so a per-note chop clears the engine's
   150 ms floor with 21 ms of margin — more headroom than any other song in
   this repo.

2. **The master is NOT trimmed to its downbeat.** 33.6 ms of digital silence,
   first audible sample 0.0341 s, and **bar 1 at 0.3780 s** — a 343 ms (2/16)
   pickup. Overthinker, Angst and Pop Off all let you assume `downbeat0 ≈ 0`.
   Here that assumption is two sixteenths out for the whole song.

3. **THE RIDDIM SUB IS NOT IN ANY TRANSCRIBED LANE.** The fundamental measured
   by FFT inside all three drops is **37.7–40.4 Hz** (E♭1 = 38.89 Hz). The
   `wub` lane looks at 90–300 Hz on the mix and 45–300 Hz on the bass stem —
   both *above* the note — and the `kick` lane's 30–110 Hz mix band does reach
   it but is out-voted, because that lane's other two methods read the *drums*
   stem where a bass note is not. **Not one of the ten sub void→re-entry pairs
   inside DROP 1 and DROP 3 appears in any lane.** The annex's `sub_events`
   block (82 events, measured on the raw waveform) is the missing lane. §7.3.

4. **DROP 1 pushes 13 ms, DROP 3 drags 39 ms, and their insides are a
   sixteenth apart.** The two drops are the same arrangement (mel correlation
   0.908) played differently: DROP 1's five sub re-entries land within 22 ms
   of their sixteenths, DROP 3's drag **+43 to +81 ms** and sit one sixteenth
   later in the bar. **DROP 1 has a pickup and DROP 3 does not.** §2.1, §3.

5. **The build and break sub pulse is not tempo-synced.** It fits a uniform
   0.3436 s period (87.30 BPM) with a residual RMS of **1.8 ms** against the
   drums' 0.342857 s (87.500) — 28 ms of accumulated slip across a 4-bar
   build, reset at the section line. A `size_follow` authored on the 1/8 grid
   there is a whole DMX frame out by the last bar. §1.7.

6. **The music is BUSIER outside the drops than inside them.** Transcribed
   onsets per bar: drops **23.83**, everything else **26.58** — ratio
   **0.897**. The drop is signalled by *brightness* (8–16 kHz +10 dB) and by
   the half-time feel, **not** by loudness (RMS +1.4 dB) and **not** by low end
   (20–120 Hz is 45.0 dB in DROP 1 against 45.7 dB in verse A). §8.

---

## 1. The grid: 87.500 BPM, constant, downbeat0 = 0.3780 s

```
value           87.500 BPM          beat_period_s   0.68571429
beats_per_bar   4                   bar_s           2.74285714
downbeat0_s     0.3780  (±8 ms)     step16_s        0.171428571
fitted_bpm      87.5015             uncertainty     ±0.005 BPM
phrase          8 bars = 21.9429 s  track length    76 bars + a 1.03-bar tail
```

### 1.1 Four independent tempo measurements

| method | what it is | answer |
|---|---|---|
| **M-A envelope comb** | comb over 80–100 BPM × all phases at 2.9 ms resolution on the RAW-MIX superflux envelope (n_fft 2048, hop 128). No tracker in the path. | **87.50** in five separate windows: 0–213 s (peak/mean **6.29**, runner-up 87.45 at 2.23), 10–60 s (6.74), 70–120 s (6.72), 125–160 s (8.26), 160–205 s (4.32). Refined to 0.01 BPM: 87.50 / 87.50 / 87.48 / 87.49 / 87.48. |
| **M-B 1/16-lattice resultant** | \|E[exp(2πi·t/step)]\| swept over 87.30–87.70 on three separately detected onset sets that share no band and no threshold | peaks at **87.50** for all three at once: mix 0.3080, 20–200 Hz 0.1006, 300–8000 Hz 0.1653. Neighbours 87.42 / 87.58 read 0.028 / 0.022 on the mix set. |
| **M-C structural regression** | 16 hand-measured impacts, each timed on the 2 ms broadband RMS of the raw waveform, spanning **160.2 s** | `t = 0.04538 + n × 0.1714143 s`, residual RMS 9.10 ms ⇒ **87.5073 ± 0.0044 BPM** |
| **M-D drums-stem attack regression** | 1464 half-rise attack times (kick 30–110 Hz, snare 180–450 Hz, crack 2–8 kHz) fitted to a 1/16 lattice | **87.5025 BPM**. Split-half: first 732 → 87.5048, second 732 → 87.5004 |

Autocorrelation of the mix onset envelope (20–200 s) is the fifth witness and
the cleanest picture of the meter — every peak sits on an *even* sixteenth of
the 87.500 grid:

| lag (s) | steps | beats | ac |
|---|---|---|---|
| 0.3425 | 2 | 0.5 | 0.480 |
| 0.6850 | 4 | 1.0 | 0.453 |
| 1.3700 | 8 | 2.0 | 0.430 |
| **2.7429** | **16** | **4.0 (one bar)** | 0.416 |
| **5.4857** | **32** | **8.0 (two bars)** | **0.442 — global max** |

against 0.239 / 0.189 / 0.200 at the *odd* sixteenth lags. The repeating unit
is two bars.

### 1.2 Constancy

Holding BPM at 87.500 and refitting **only** the phase in 15 s windows over
45–195 s:

```
40.3  39.5  40.0  40.4  39.8  40.2  40.7  39.7  39.5  39.0   (ms)
```

1.7 ms total spread, trend −0.037 ms/s ⇒ any drift is bounded at **±0.0033
BPM**. The 15–45 s windows read 45.9–48.5 ms; that is the verse kit's slower
attack, not tempo — the same windows fit the same lattice with the same
residual scatter.

**Long baseline.** Fitting the phase separately inside DROP 1 (69–90 s,
n = 186 attacks) and DROP 3 (168–189 s, n = 197), **99 s apart**: 40.10 ms and
39.16 ms. **0.94 ms of slip over 99 s ⇒ 87.500 ± 0.0008 BPM.** Constant.

### 1.3 Downbeat0 — the one decision a comb cannot make

The 1/16 lattice origin is over-determined; *which* sixteenth is the bar line
is not. Four estimators of the lattice origin, differing only by each
detector's own attack bias:

| estimator | n | origin |
|---|---|---|
| structural impacts, 2 ms broadband RMS | 16 | 35.5 ms (sd 9.9) |
| the same impacts, >8 kHz 4 ms RMS | 16 | 28.6 ms |
| drums-stem attack LSQ | 1464 | 45.7 ms |
| isolated strong broadband attacks, circular mean (R = 0.90) | 14 | 39.4 ms |

Published lattice origin **0.0351 s**; `downbeat0 = 0.0351 + 2 × 0.171429 =`
**0.3780 s, ±8 ms**.

**Why +2 sixteenths.** Five independent answers, all the same:

* **madmom.** In the regions where its DBN tracked the 87 octave, its 34
  downbeats have a phase of **0.3831 s mod bar** with a circular resultant of
  **0.938** — 2.4 ms from 0.3780. (Over the whole file, where its octave flips,
  the same statistic reads 0.29 and is meaningless.)
* **Crash fold.** 45 crash-class events (>8 kHz, ≥14 dB rise from a 150 ms
  floor) fold onto **step 0 (9 events)** and **step 8 (9 events)** — downbeat
  and mid-bar — then steps 14 / 6 / 12. That is a crash pattern, and it is a
  two-step rotation away from any other choice.
* **Mel novelty.** 8 of 14 checkerboard novelty peaks land on step 2 of the
  *un-shifted* lattice.
* **Kick pattern.** With this origin the drums-stem kick plays steps
  **0, 2, 4, 7, 8, 10, 12** of the drop bar and is silent on 6 and 14 — a
  riddim pattern that leaves the "&" of 2 and of 4 open. Shifted by two
  sixteenths the same data says the kick never plays on beats 1 or 3, which no
  dubstep drop does.
* **The lane tool's own half-time law check**, run blind against the published
  grid: *"kick lane's busiest drop slots are the beats — modal slot 0, top 4
  slots [0, 8, 10, 7], on-beat share 47 %"* and *"snare … modal slot 4, top 4
  [4, 8, 12, 0], 48 %"*. Both PASS.

**The rejected alternative** (lattice step 0 = bar line) is attractive for
exactly one reason: it puts bar 1 within 1 ms of the file's first audible
sample. It is wrong. It puts DROP 1, DROP 2 **and** DROP 3 all at bar + 2/16,
and it makes the kick silent on beats 1 and 3.

### 1.4 The strongest single check on the grid

The independent lane transcription (three detectors, no knowledge of anything
but the `bpm` block) publishes these **signed median residuals against the
1/16 grid** over the whole song:

| lane | n | signed median residual |
|---|---|---|
| snare | 646 | **−2.7 ms** |
| lead | 402 | **−1.4 ms** |
| vocal | 278 | **−1.1 ms** |
| wub | 207 | −3.2 ms |
| kick | 399 | −9.3 ms (the 30–110 Hz superflux reads a slow sub attack early) |

1046 fast-band onsets sitting at −1 to −3 ms is the grid's proof. The kick's
−9.3 ms is a detector bias, not a groove; the annex times impacts on the
broadband waveform and never on the kick lane.

### 1.5 The file's own edits are NOT on the grid

| | |
|---|---|
| first non-zero sample | 0.0336 s |
| first \|y\| > 3e-4 | 0.0341 s |
| **bar 1** | **0.3780 s** — the file starts 343 ms (2/16) *before* its first downbeat |
| last \|y\| > 3e-4 | 208.9264 s = bar 76 + 1.03 bars |
| file end | 212.8573 s (3.93 s of digital silence after the tail) |

### 1.6 The master clips, and what that costs the measurement

`|y|` reaches **1.000** and holds it for tens of milliseconds through every
drop (e.g. 68.945–68.975). Broadband peak levels inside the drops are
limiter-flat and carry no information. **Every impact instant in this annex is
therefore the 50 % crossing of the rise, never a peak**, and where a
broadband crossing is ill-defined (loud material either side) the annex quotes
the `<150 Hz` crossing instead and says so.

### 1.7 The build/break sub pulse runs 0.23 % slow — and it is not the tempo

Fitting the measured sub events (§7.3) to a *uniform* pulse:

| window | n | fitted period | implied BPM | residual RMS |
|---|---|---|---|---|
| build A (47.4–53.0 s) | 12 | **0.34358 s** | 87.317 | **1.8 ms** |
| build B (146.7–154.0 s) | 14 | **0.34366 s** | 87.296 | **1.8 ms** |
| break (91.7–99.0 s) | 15 | **0.34366 s** | 87.295 | **2.0 ms** |
| *the grid's own eighth* | — | *0.342857 s* | *87.500* | — |

A 1.8 ms residual over 12–15 events is a machine, not a player: this is a
free-running LFO at ≈2.910 Hz, not a tempo-synced gate. It slips **+0.7 ms per
pulse ⇒ ≈28 ms across a 4-bar build**, then resets at the section line. The
drums do **not** do it — the crack lane's phase in the same windows is stable
at 39.5–40.7 ms against the 87.500 grid.

**Consequence for the show:** a `size_follow` or wub-locked lane in build A,
build B or the break must be authored to the measured pulse train
(`sub_events`), not to the 1/8 grid.

---

## 2. Section map

Annex bars are 1-based: `t(bar N) = 0.3780 + (N − 1) × 2.74285714`.

| section | t0 | t1 | bars | first bar | RMS dB | 20–120 Hz | 8–16 kHz | onsets/bar |
|---|---|---|---|---|---|---|---|---|
| intro_hit | 0.3780 | 3.1209 | 1 | 1 | −11.6 | 20.0 | 25.7 | 16.70 |
| intro_drone | 3.1209 | 22.3209 | 7 | 2 | −13.2 | 42.6 | **18.9** | 6.71 |
| intro_fill | 22.3209 | 25.0637 | 1 | 9 | −11.3 | 38.2 | 24.1 | 15.00 |
| **verse_a** | 25.0637 | 47.0066 | 8 | 10 | −7.1 | 45.7 | 27.6 | **39.88** |
| build_a | 47.0066 | 57.9780 | 4 | 18 | −7.7 | 38.8 | 33.9 | 36.75 |
| **kill_void_a** | 57.9780 | 60.7209 | 1 | 22 | −12.1 | **1.0** | 29.7 | **4.00** |
| riser_a | 60.7209 | 68.9494 | 3 | 23 | −8.6 | 26.1 | 30.8 | 33.00 |
| **DROP 1** | 68.9494 | 90.8923 | 8 | 26 | **−5.8** | 45.0 | **37.7** | 25.75 |
| break_mid | 90.8923 | 101.8637 | 4 | 34 | −7.7 | 31.7 | 32.8 | 35.00 |
| **DROP 2** | 101.8637 | 123.8066 | 8 | 38 | **−5.7** | **48.1** | 36.5 | 27.50 |
| verse_b | 123.8066 | 145.7494 | 8 | 46 | −7.9 | 45.9 | 26.6 | 36.38 |
| build_b | 145.7494 | 156.7209 | 4 | 54 | −7.5 | 38.5 | 34.0 | 36.50 |
| **kill_void_b** | 156.7209 | 159.4637 | 1 | 58 | −12.1 | **0.7** | 29.7 | **7.00** |
| riser_b | 159.4637 | 167.6923 | 3 | 59 | −8.6 | 26.1 | 30.9 | 32.67 |
| **DROP 3** | 167.6923 | 189.6351 | 8 | 62 | **−5.7** | 44.4 | **37.4** | **18.25** |
| outro | 189.6351 | 195.1209 | 2 | 70 | −8.0 | 40.7 | 27.9 | 3.50 |
| outro_tail | 195.1209 | 206.0923 | 4 | 72 | −9.2 | **14.2** | 27.8 | 4.75 |
| tail | 206.0923 | 212.8573 | 2.47 | 76 | −19.3 | −76.4 | −74.6 | 0.81 |

**The phrase clock.** Every boundary from bar 10 onward is a multiple of four
bars from bar 10: 10, 18, 22, 26, 34, 38, 46, 54, 58, 62, 70. The intro is
**nine** bars (1–9) because of the one-bar fill at bar 9; from bar 10 the track
never breaks its 4-bar clock. There is no two-chain phrase shift of the kind
Pop Off has.

**Structure at a glance:** intro 9 · verse A 8 · build A 4 · kill+riser 4 ·
**DROP 1 8** · break 4 · **DROP 2 8** · verse B 8 · build B 4 · kill+riser 4 ·
**DROP 3 8** · outro 6 · tail.

**Grid check on the boundaries.** With BPM 87.500 and downbeat0 0.3780 fixed,
the measured attack at seventeen boundaries (2 ms broadband / >8 kHz half-rise,
whichever carries the ≥10 dB rise) lands on the bar line with a median
\|error\| of **0.6 ms** over a 141 s span, with no free parameter left.

### 2.1 The track repeats itself, and the show may not

| pair | mel-band correlation | raw-sample correlation |
|---|---|---|
| DROP 1 (68.949–90.892) vs DROP 3 (167.692–189.635) | **0.908** | 0.522 (per bar 0.38–0.65) |
| kill+riser A (57.978–68.949) vs kill+riser B (156.721–167.692) | **0.985** | 0.722 |
| build A vs build B | — | 0.620 |
| verse A vs verse B | 0.730 | 0.539 |
| DROP 1 vs DROP 2 | 0.599 | — |
| DROP 2 vs DROP 3 | 0.604 | — |

A mel correlation of 0.908 with a sample correlation of 0.522 is a
**re-performance, not a paste** — same arrangement, different take. DROP 2 is
the odd one out (0.60 against both), and it is the one whose entry is a
stutter edit.

**Every difference DROP 3 actually offers** — this is the whole budget L7c and
L15 have to work with:

| | DROP 1 | DROP 3 |
|---|---|---|
| pickup one sixteenth early | **yes**, 68.7640 (bar 25 step 15) | **none** — the riser runs straight in |
| slam vs its bar line | **−13.4 ms (pushes)** | **+38.7 ms (drags)** |
| sub re-entry 1 | bar 26 step 1, −11.9 ms | bar 62 step 1, **+43.3 ms** |
| the beat-3 hit | bar 28 step **8**, +2.4 ms | bar 64 step **9**, **+55.1 ms** |
| out of the 0.63 s starve | bar 30 step **1**, +12.7 ms | bar 66 step **2**, **+65.4 ms** |
| out of the 1.24 s starve | bar 30 step **9**, +16.3 ms | bar 66 step **10**, **+69.0 ms** |
| last re-entry | bar 32 step 6, +21.9 ms | bar 68 step **9**, **+80.7 ms** |
| a second sustained re-entry a bar later | — | **bar 67 (181.4066), 2 s 20–120 Hz +15.0 dB** |
| a bar-32 lift | **85.4066** | — |

**DROP 3 is a sixteenth later in the bar and 40–80 ms behind the grid,
everywhere.** That is the single most useful fact separating the two drops,
and it is invisible to anything that authors on the step grid.

---

## 3. The landmark table

91 landmarks are published in the annex, each with a ±, a confidence and the
measurement that fixed it. The structural ones:

| t (s) | bar.step | name | kind | ± | the number under it |
|---|---|---|---|---|---|
| 0.3780 | 1.00 | track_start | section | 10 | 33.6 ms of digital silence, first audible 0.0341; **the master carries a 2/16 pickup** |
| 2.4351 | 1.12 | intro_stab | impact | 12 | 2 s 20–120 Hz **+32.4 dB**, 150–450 Hz +15.3 — the first low-end event in the file |
| 3.1209 | 2.00 | intro_sub_in | section | 15 | 2 s <150 Hz **+27.6 dB** with 8–16 kHz **−6.7 dB** at the same instant |
| 22.3209 | 9.00 | intro_fill | fill | 25 | kick attacks/bar 0–2 → 4; snare 0 → 3 |
| 25.0637 | 10.00 | verse_a | section | 8 | >8 kHz half-rise 25.0635 (+0.2 ms); crack lane 3 → 16 attacks/bar; snare lane answers −4 ms |
| 46.6646 | 17.14 | sub_kill_a | kill | 10 | bass stem −16.8 → **−55.8 dBFS**; <150 Hz 50 % fall 46.8865 |
| 47.0066 | 18.00 | build_a | build_start | 10 | >8 kHz half-rise 47.0059 (−0.7 ms); snare 14/16/16/16 per bar |
| 55.2371 | 21.00 | build_a_peak | impact | 10 | 2 s 20–120 Hz +9.5 dB — the sub is briefly back for the last build bar |
| **57.9780** | 22.00 | **kill_void_a** | kill | 12 | 2 s 20–120 Hz **−41.7 dB**, 150–450 Hz **−33.3 dB** |
| 58.2570 | 22.02 | void_floor_a | void | 15 | <150 Hz under −30 dBFS for **3.97 s**, median −55.7 dBFS |
| 60.7209 | 23.00 | riser_a | riser | 20 | 2 s 20–120 Hz +11.9 dB, 150–450 Hz +17.5 |
| 63.4637 | 24.00 | riser_a2 | riser | 12 | 2 s 20–120 Hz +16.4 dB; vocal re-enters 63.483 |
| 66.2066 | 25.00 | riser_a3 | riser | 12 | kick 13 / snare 14 attacks in the bar against 7/8 in bar 24 |
| **68.7640** | 25.15 | **drop1_pickup** | impact | 10 | bb −7.2 → −0.8 dBFS, <150 Hz −9.9 → −4.4, >8 kHz −24.1 → −17.7. **DROP 3 has no equivalent** |
| **68.9360** | 26.00 | **DROP 1** | drop | 12 | the 50 % crossing at **bar 26 − 13.4 ms**; bb −13.5 → −0.6, <150 Hz −12.4 → −4.7, >8 kHz −38.7 → −14.8. 2 s: 20–120 Hz **+19.9**, 8–16 kHz **+9.8**, 150–450 Hz −7.3 |
| 69.1090 | 26.01 | drop1_reentry1 | impact | 12 | 0.109 s sub hole closes; <150 Hz −66.2 → −3.6 |
| 75.8090 | 28.08 | drop1_hit2 | impact | 10 | **0.461 s** sub void ends AT it; <150 Hz −44.5 → −2.7, bb −23.5 → −0.7 |
| 80.1050 | 30.01 | drop1_reentry3 | impact | 12 | 0.632 s sub void ends; <150 Hz −44.8 → −3.3 |
| **81.4800** | 30.09 | **drop1_rehit** | impact | 10 | **1.238 s** void bottoming at **−78.1 dBFS**; <150 Hz −78.1 → −4.0, >8 kHz −38.4 → −10.0. Bar 30 step **8** is empty |
| 86.4570 | 32.06 | drop1_reentry5 | impact | 15 | 0.113 s hole; <150 Hz −48.1 → −6.1 |
| 90.8923 | 34.00 | drop1_end | section | 10 | bass stem −7.5 → −24.9 dBFS; snare → 16/bar; 0.64 s <150 Hz hole across the line |
| 96.3780 | 36.00 | break_mid2 | build_start | 15 | 2 s 20–120 Hz +5.3 dB |
| **99.1209** | 37.00 | predrop2_kill | kill | 12 | 2 s 20–120 Hz **−28.7 dB**; **1.17 s** hole (bar 37 st 2 → st 9), median **−62.8 dBFS** — the deepest in the track |
| **101.8637** | 38.00 | **DROP 2** | drop | 15 | 2 s 20–120 Hz **+21.5**, 8–16 kHz **+7.0**. **The entry bar is a stutter edit** — three <150 Hz holes inside bar 38 |
| 103.2200 | 38.08 | drop2_body | impact | 20 | where DROP 2's sub actually holds; <150 Hz −48.4 → −3.4 out of a 0.311 s hole |
| 104.6066 | 39.00 | drop2_bar39 | impact | 12 | 2 s 20–120 Hz +3.3 dB — the sustained body |
| 108.4490 | 40.06 | drop2_reentry | impact | 15 | +71.0 ms — DRAGS; 0.111 s hole; <150 Hz −44.9 → −6.9 |
| 112.8351 | 42.00 | drop2_bar42 | impact | 12 | 2 s 8–16 kHz +4.5 dB; snare lane answers −9 ms; the most room-robust anchor in the file |
| 115.5780 | 43.00 | drop2_bar43 | impact | 12 | the biggest broadband event in DROP 2; snare answers −4 ms |
| 115.8430 | 43.02 | drop2_reentry2 | impact | 15 | −77.9 ms — PUSHES; the 0.308 s hole that straddles bar 43 closes; <150 Hz −73.4 → −3.1 |
| **123.8066** | 46.00 | verse_b | section | **30** | **A FILTER, NOT AN IMPACT**: 2 s 8–16 kHz −11.2 dB, 20–120 Hz only −3.8; nearest transient **+95.9 ms** |
| 134.7780 | 50.00 | verse_b2 | section | 15 | 2 s 8–16 kHz +7.8 dB; a broadband transient sits **36 ms early** |
| 145.7494 | 54.00 | build_b | build_start | 12 | bb half-rise 145.7380 (−11.4 ms), −14.9 → −0.5 dBFS; bass stem −14.1 → −50.7 |
| 153.9780 | 57.00 | build_b_peak | impact | 12 | bb half-rise +9.0 ms; 2 s 20–120 Hz +9.4 dB |
| **156.7209** | 58.00 | **kill_void_b** | kill | 12 | 2 s 20–120 Hz **−41.3 dB**, 150–450 Hz **−33.7 dB** |
| 157.2240 | 58.03 | void_floor_b | void | 15 | <150 Hz under −30 dBFS for **3.97 s**, median −53.6 dBFS |
| 159.4637 | 59.00 | riser_b | riser | 20 | 2 s 20–120 Hz +12.7 dB |
| 162.2066 | 60.00 | riser_b2 | riser | 15 | 2 s 20–120 Hz +15.2 dB; vocal 162.229 → 167.663 |
| 164.9494 | 61.00 | riser_b3 | riser | 15 | <150 Hz −40.2 → −21.8 dBFS over 60 ms; **no pickup follows** |
| **167.7310** | 62.00 | **DROP 3** | drop | 15 | the 50 % crossing at **bar 62 + 38.7 ms**; bb −11.5 → −0.5, <150 Hz −25.1 → −4.9, >8 kHz −34.7 → −17.5. 2 s: 20–120 Hz **+20.4**, 8–16 kHz **+9.7** |
| 167.9070 | 62.01 | drop3_reentry1 | impact | 15 | +43.3 ms; 0.111 s hole; <150 Hz −54.4 → −2.9 |
| **174.7760** | 64.09 | drop3_hit2 | impact | 15 | **+55.1 ms — DRAGS**; 0.460 s void; <150 Hz −45.0 → −2.7. DROP 1's counterpart is a sixteenth earlier |
| 178.6637 | 66.00 | drop3_void | void | 12 | 2 s 20–120 Hz −16.5 dB; two voids (0.630 s and 1.237 s) straddle the bar |
| 179.0720 | 66.02 | drop3_reentry3 | impact | 15 | **+65.4 ms**; <150 Hz −44.2 → −3.4 |
| **180.4470** | 66.10 | **drop3_rehit** | impact | 15 | **+69.0 ms — DRAGS**; 1.237 s void bottoming at **−79.5 dBFS**; <150 Hz −79.5 → −4.1, >8 kHz −39.6 → −10.1 |
| 181.4066 | 67.00 | drop3_bar67 | impact | 12 | 2 s 20–120 Hz **+15.0 dB** — a second sustained re-entry DROP 1 does not have |
| 185.3494 | 68.07 | drop3_late_cut | void | 12 | the sub is **CUT** here, not hit: <150 Hz −29.4 → −40.9 over 60 ms, under −20 dBFS for 0.463 s |
| **185.7730** | 68.09 | drop3_last_reentry | impact | 20 | **+80.7 ms — the largest drag in the track**; <150 Hz −44.8 → −2.9 |
| 188.9490 | 69.12 | drop3_last_kit_hit | impact | 12 | last drum attack in the file: kick 188.9516, snare 188.9502, crack 188.9458 |
| 189.3810 | 69.14½ | drop3_sub_cut | kill | 12 | <150 Hz 50 % fall **−7.2 → −57.5 dBFS**, on a **1/32** |
| 189.6351 | 70.00 | outro | section | 20 | drums stem **−6.7 → −49.2 dBFS**; zero drum attacks after this |
| 192.3780 | 71.00 | outro_2 | section | 25 | 2 s 20–120 Hz −6.1 dB |
| 195.1209 | 72.00 | outro_sub_kill | kill | 15 | <150 Hz 50 % fall −6.3 ms — an edit, on the line; nothing under 150 Hz for 11.4 s after |
| 206.0923 | 76.00 | final_cut | section | 20 | 2 s: 20–120 Hz −42.1, 8–16 kHz −55.9, 450–2000 Hz −20.9 |
| 208.9264 | 77.03 | last_audio | section | 10 | last \|y\| > 3e-4; 3.93 s of silence follows |

Plus **36 speech landmarks** (18 measured vocal-dominant phrase edges, §7.2).

### 3.1 Off-grid placements, in full

| instant | placement | drag | how to author |
|---|---|---|---|
| 123.8066 (verse B) | on the bar line | the *audio* has no transient; nearest is **+95.9 ms**, mel novelty **+0.40 s** | author to the bar line and cross-fade. Do **not** chase the late transient |
| 134.7780 (verse B2) | on the bar line | broadband transient **36 ms early**, air on the line | author to the bar line |
| 189.3810 (sub cut) | **1/32**, between steps 14 and 15 of bar 69 | +3.0 ms off the 1/32 | `at.t_s`. A broadband click rides the cut (2 ms RMS −17.6 → −1.6 dBFS with 30–110 Hz already gone) — a hard-mute artefact, not a hit, and **no lane answers it** |
| 68.7640 | bar 25 step 15 (odd sixteenth) | −14.0 ms | an explicit pickup event 171 ms before the slam |
| 185.3494 | bar 68 step 7 (odd sixteenth) | −44.4 ms | the sub *cut*, not a hit |
| 46.6646 / 145.7494 | bar N step 14 | on the lattice | the sub kills are an 8th *before* the build's bar line |
| **all 10 DROP-3 / DROP-1 sub re-entries** | steps 1/8/9/10 | **−12 to +81 ms** | `at.t_s` (L11). 54 of the 82 published sub events (66 %) are more than 25 ms off their step |

---

## 4. Fingerprint anchors — 22 rungs, scored through a room

`crankdat_type_shit_timeline.json.fingerprint_landmarks`. Each was scored with
**the engine's own code path** (`show.timecode` `signature` / `sig_score` /
`band_frames_from_wav` / `analyzer_published_bands` / `LiveBands` /
`AnchorMatcher.confirm`) on the clean file and on **four room realisations** of
the gate-4/5 chain (five RBJ biquads + shaped pink noise):

```
seed 20260820 @ 25 dB SNR   logs/gate/gate8_harness/room_cts_s1.wav
seed 20260821 @ 25 dB SNR   room_cts_s2.wav
seed 7        @ 25 dB SNR   room_cts_s3.wav
seed 99       @ 22 dB SNR   room_cts_s4.wav
```

Instrument: `logs/gate/gate8_harness/anchor_room_bench.py` (the Pop Off gate-8
blocker's own tool). Raw results:
`logs/gate/gate8_harness/anchor_cts_s{1,2,3,4}.json`.

| t (s) | bar | rival | confirm bar | clean | room s1 / s2 / s3 / s4 | worst room margin |
|---|---|---|---|---|---|---|
| **2.4351** | 1.12 | 0.594 | 0.653 | 0.984 | 0.884 / 0.899 / 0.861 / **0.823** | **+0.169** |
| 3.1209 | 2 | 0.403 | 0.620 | 0.957 | 0.958 / 0.958 / 0.957 / 0.957 | +0.337 |
| 5.8638 | 3 | **0.329** | 0.620 | 0.976 | 0.942 / 0.938 / 0.943 / 0.889 | +0.269 |
| 11.3494 | 5 | 0.606 | 0.666 | 0.997 | 0.929 / 0.942 / 0.970 / 0.901 | +0.234 |
| 16.8351 | 7 | 0.537 | 0.620 | 0.996 | 0.975 / 0.978 / 0.976 / 0.922 | +0.302 |
| 25.0637 | 10 | 0.536 | 0.620 | 0.996 | 0.964 / 0.949 / 0.951 / 0.936 | +0.316 |
| 33.2923 | 13 | 0.426 | 0.620 | 0.995 | 0.984 / 0.982 / 0.980 / 0.981 | +0.359 |
| 46.6646 | 17.14 | 0.566 | 0.626 | 0.975 | 0.970 / 0.969 / 0.969 / 0.970 | +0.343 |
| 58.2570 | 22.02 | 0.400 | 0.620 | 0.989 | 0.857 / 0.855 / 0.864 / **0.804** | **+0.184** |
| 68.9494 | 26 | 0.541 | 0.620 | 0.992 | 0.983 / 0.982 / 0.982 / 0.981 | +0.361 |
| 81.2924 | 30.08 | 0.638 | 0.698 | 0.992 | 0.954 / 0.949 / 0.938 / 0.916 | +0.218 |
| 90.8935 | 34 | 0.439 | 0.620 | 0.984 | 0.888 / 0.921 / 0.892 / 0.848 | +0.228 |
| 101.8642 | 38 | **0.654** | 0.714 | 0.987 | 0.946 / 0.948 / 0.945 / 0.939 | +0.225 |
| **112.8356** | 42 | 0.571 | 0.631 | 0.995 | **0.992 / 0.991 / 0.991 / 0.990** | +0.359 |
| 123.9025 | 46 (+96 ms) | 0.475 | 0.620 | 0.997 | 0.979 / 0.981 / 0.968 / 0.975 | +0.348 |
| 134.7787 | 50 | 0.509 | 0.620 | 0.977 | 0.964 / 0.965 / 0.962 / 0.959 | +0.339 |
| 145.7487 | 54 | 0.411 | 0.620 | 0.962 | 0.964 / 0.966 / 0.965 / 0.966 | +0.344 |
| 156.7209 | 58 | **0.362** | 0.620 | 0.994 | 0.838 / 0.861 / 0.867 / **0.755** | **+0.135** |
| 167.6925 | 62 | 0.578 | 0.638 | 0.992 | 0.982 / 0.982 / 0.980 / 0.981 | +0.342 |
| 180.0356 | 66.08 | 0.642 | 0.702 | 0.989 | 0.942 / 0.948 / 0.933 / 0.917 | +0.215 |
| 195.1209 | 72 | 0.461 | 0.620 | **0.999** | 0.987 / 0.981 / 0.950 / 0.965 | +0.330 |
| 206.0923 | 76 | 0.599 | 0.658 | 0.998 | 0.967 / 0.967 / 0.987 / 0.979 | +0.308 |

**Every one of the 22 confirms through every one of the four room chains.**
Worst margin anywhere: **+0.135** (156.7209 at 22 dB SNR).

Note that the anchors at 68.9494 / 81.2924 / 167.6925 / 180.0356 are scored at
the *bar-grid* instants, not at the sub crossings of §3 — an anchor is a
spectral signature over a ±3.5 s neighbourhood, so a 40 ms difference in where
it is centred does not move its score, and keeping them on the grid keeps them
independent of the drag measurement.

### 4.1 The arm time

`SIG_POST_S = 0.5`, `tol_ms = 60`, so the Director's model gives

```
arm = 2.4351 + 0.5 + 0.060 = 2.995 s
```

— **22.1 s before the first section change** (25.0637) and **66.0 s before
DROP 1**. This is the opposite of the Pop Off blocker: Pop Off's intro had no
low end at all and nothing could answer before ~7.6 s, so it armed at 16.0 s
through a room, *after* its own first slam. This track carries a 39 Hz sub
drone from 3.12 s and a broadband stab at 2.44 s, and every candidate scored
ROOM-OK on the first pass.

### 4.2 Anchor deserts

Largest gaps: 25.1 → 33.3 (8.2 s), 46.7 → 58.3 (11.6 s), 68.9 → 81.3 (12.3 s),
101.9 → 112.8 (11.0 s), 167.7 → 180.0 (12.3 s), 180.0 → 195.1 (**15.1 s**).
None exceeds 15.1 s and none straddles a drop entry. `confirm_n: 1` is
recommended; at `confirm_n: 3` the first three rungs (2.44 / 3.12 / 5.86) are
all inside the first 6 s, so even 3 witnesses arm before 6.5 s — this file does
not have Overthinker's `confirm_n` problem.

### 4.3 Publish skew

`measure_skew` returns **flat** (unmeasurable) for 21 of the 22 anchors. The
one exception is **3.1209 at +25.0 ms**, inside the 40 ms cap and therefore
kept.

### 4.4 Instants deliberately NOT shipped as anchors

| t | rival | why not |
|---|---|---|
| 19.5780 | 0.786 | confirm bar rises to 0.846 — the intro drone is self-similar bar to bar |
| 22.4214 | 0.832 | confirm bar 0.892; the fill resembles its neighbours |
| 55.2371 | 0.827 | confirm bar 0.886; the last build bar resembles the three before it |
| 8.6066 | 0.607 | room 0.746 at seed 1, the weakest early rung; 5.8638 and 11.3494 cover the window better |
| 63.4643 / 99.1213 / 115.5790 / 162.2070 | 0.655–0.697 | usable but redundant — each sits inside 6 s of a shipped rung |

---

## 5. Web cross-check, and where the audio overruled it

| field | published | measured | verdict |
|---|---|---|---|
| artist / title | **Crankdat & NGHTMRE — "TYPE SH\*T" (feat. Duke Deuce)**, Create Music Group, 2025-06-06 (Beatport release 5083147 / track 20501709; MusicBrainz 6f88151e-07a9-4a03-a410-9acbfdb8c96b; relentlessbeats.com; official visualizer on YouTube) | the local file is `Crankdat - Type Shit.wav` and carries neither co-credit | **web adds the credits.** Do not confuse this with Future / Metro Boomin / Travis Scott / Playboi Carti — "Type Shit" (2024, 145 BPM), which is what every BPM aggregator returns for the bare title |
| tempo | **87 BPM** (Beatport) | **87.500 ± 0.005** | **agrees to the nearest integer, and 87.000 is unusable**: it would slip 8.6 sixteenths (1.47 s) over the file, which the phase residuals reject by more than 30 σ |
| key | **E♭ minor** (Beatport) | drop sub fundamental **37.7–40.4 Hz** (E♭1 = 38.89), intro drone 39.0 Hz | agrees, and here it is load-bearing: that fundamental is what falls outside the wub lane's bands (§7.3) |
| length | **3:32** | 212.857 s = 3:32.86; last audible sample 208.926 s = 3:28.93 | **same master** |
| genre | dubstep / riddim | half-time feel at 87.500; madmom flips octave inside the file | agrees, and it is *why* the octave is contested |
| drop timestamps / structure | **nothing published anywhere** | 3 drops, 18 sections, 91 landmarks, 82 sub events | **every landmark here is measured; nothing is borrowed** |
| samples | none listed (WhoSampled, Genius) | 106.4 s of vocal-dominant audio, 18 phrases | the vocal is Duke Deuce's own performance — a **rap** lane, not a speech lane |

---

## 6. The songbrain artifact — hypothesis, tested, rejected

`training_data/session_20260818_220719_auto-crankdat-type-shit/songbrain.json`
exists. It was read, every number was re-derived from the audio, and **nothing
from it was carried into the annex**.

| its claim | the measurement | verdict |
|---|---|---|
| `bpm.global 172.27`, `sd 3.816` | 87.500 ± 0.005 by four methods | **WRONG**, and it says so itself: `grid.disputed true`, `grid_confidence 0.0`, `beat_reliable false`, `bpm_octave_confidence 0.55`, `octave_ratio 1.9239`. Even halved (86.14) it is 1.4 BPM out |
| `grid.n_beats 443 / n_downbeats 111`, `gap_rate 0.3439` | 76 bars = 304 beats at 87.500 | its beat count is the 174 octave with 34 % gaps |
| drop #1 `t 25.0543`, score 0.9755, "medium" | 25.0637 is the **verse A** entry — a rap verse, 3.2 dB RMS and 10.1 dB of 8–16 kHz under DROP 1, with the vocal already running from 24.874 | **9 ms accurate, and mislabelled.** The classic "the analyzer found the loud bit" failure |
| drop #2 `t 82.663`, score 1.4083, "high" | bar 30.5 of DROP 1 — **13.7 s inside a drop that started at 68.9360** | **WRONG** |
| drop #3 `t 101.8543`, score 1.9535, "high" | DROP 2 at 101.8637 | **RIGHT, 9 ms early.** One of four |
| drop #4 `t 181.4059`, score 1.3888, "high" | bar 67 of DROP 3 — **13.7 s inside a drop that started at 167.7310** | **WRONG** |
| — | **DROP 1 at 68.9360**, the biggest single step in the track (2 s 20–120 Hz +19.9 dB *and* 8–16 kHz +9.8 dB out of a riser) | **ABSENT from its drop list entirely** |
| segment `62.09–124.83 "drop"` | 62.7 s long; swallows riser A, DROP 1, the break **and** DROP 2 | **WRONG** — three sections and two boundaries lost |
| segment `162.21–195.49 "verse_high"` | DROP 3 (167.692–189.635) plus the outro | **WRONG label** on the loudest section in the track |
| `vibe.vocal_available: false` | **106.4 s** of vocal-dominant audio (50.0 % of the file), 18 phrases, a credited rapper | **WRONG**, and it is the same blind spot that hid Overthinker's entire speech layer |
| `duration_s 212.86`, `song_key 59cfcce799407830` | 212.8573 s, key matches `db.npz` row 48 | **RIGHT** — the only fields carried forward, and they came from the file, not the analyzer |

**Score: 2 of 12 fields usable, and the two are the ones it copied off the
file.**

---

## 7. The lane annex — an independent second pass over the same audio

`tools/transcribe_lanes.py --song cts` (config `"cts"` added 2026-08-22, the
way `angst` and `popoff` were). Grid read verbatim from `bpm`, never
re-estimated. Products:

* `docs/shows/crankdat_type_shit_timeline.json["lanes"]` (normative)
* `docs/shows/crankdat_type_shit_lanes.md` — bar-by-bar 16-step strings
* `logs/gate/lanes_cts_click.wav` — the audition proof
* `logs/gate/lanes_cts_metrics.json`

### 7.1 What it published

| lane | published | 3/3 high | 2/3 med | mean agree | median inter-method spread | signed median residual | off16 | truly off-grid | rejected |
|---|---|---|---|---|---|---|---|---|---|
| kick | 399 | 279 | 120 | 2.70 | 11.6 ms | −9.3 ms | 84 (21.1 %) | 24 (6.0 %) | 382 |
| snare | 646 | 267 | 379 | 2.41 | 2.9 ms | −2.7 ms | 29 (4.5 %) | 9 (1.4 %) | 102 |
| wub | 207 | 87 | 120 | 2.42 | 9.7 ms | −3.2 ms | 126 (60.9 %) | 62 (30.0 %) | **645** |
| vocal | 278 | 157 | 121 | 2.56 | 8.8 ms | −1.1 ms | 86 (30.9 %) | 69 (24.8 %) | 141 |
| lead | 402 | 135 | 267 | 2.34 | 0.0 ms | −1.4 ms | 71 (17.7 %) | 25 (6.2 %) | 396 |

**1932 published onsets**, zero at "low" confidence (all three methods were
available everywhere).

### 7.2 Landmark cross-checks: 31 of 32 PASS

All 8 impacts answered inside their published tolerance (worst −9 ms against
±25 ms). The DROP 1 pickup answered at +8 ms. All six required vocal windows
carry onsets. All seven required kick/wub windows fire. All five verified quiet
windows are clear. All 36 speech landmarks covered, worst phrase-edge error
**0.000 s**. Both half-time law checks pass (kick modal slot 0; snare modal
slot 4).

**The one deliberate FAIL, and why it stays failing:**

> `pre-DROP-2 starve, <150 Hz median −62.8 dBFS — kick/wub empty over
> 99.541–100.512 s → 1 onset(s): [('kick', 100.476, 'high', 46.1)]`

The lane published a 3/3-agreement kick at **100.4756 s** inside a verified sub
void. On the raw waveform the 30–110 Hz zero-phase Butterworth 10 ms RMS reads
**−74 dBFS** there against **−8.4 dBFS** inside DROP 1 — **66 dB down**. There
is no kick. It is the stutter edit's own hard-gate discontinuity: a step in the
waveform puts energy in **every bin** of a 2048-point STFT frame, so all three
methods — which are all STFT-based — share the artefact. **The annex wins.**
The check is left failing so the disagreement stays visible.

Two more low-band onsets are artefacts of the same kind and they matter more,
because they are the two the `max_pair` ranking puts *first*: **kick+wub at
81.2785 and 81.6268**, both inside DROP 1's 1.24 s engineered sub void, where
the raw 30–110 Hz RMS reads −55 dBFS. `max_pair` is therefore **omitted from
this song's config on purpose** — asserting a rank there would certify an
artefact — and the omission is documented in the config.

### 7.3 The finding that changes how this show must be authored

**The riddim sub is not in any lane, and it is a band edge, not a bug.**

| | |
|---|---|
| sub fundamental (FFT, all three drops) | **37.7 / 40.4 Hz**, peak at 37.7 (E♭1 = 38.89 Hz); intro drone 39.0 Hz |
| `wub` lane bands | mix **90–300 Hz**, stem **45–300 Hz** — both above the note |
| `kick` lane bands | M1 mix **30–110 Hz** (reaches it), M2/M3 **drums stem** (a bass note is not there) |
| result | a sub-only event gets **one vote of three** and is rejected: wub 207 published against **645 rejected**, 60.9 % of survivors off16 |

**Not one of the ten sub void→re-entry pairs inside DROP 1 and DROP 3 appears
in any lane.** The annex therefore publishes a measured replacement:

```
timeline.json["sub_events"]   82 events
  t         50 % crossing of the <150 Hz 20 ms RMS rise, s
  bar,step  annex bar (1-based) and sixteenth
  res_ms    t minus that step  -- 54 of 82 (66 %) are over 25 ms: author to at.t_s
  void_s    how long <150 Hz sat under -20 dBFS before it
  floor_dB  the deepest <150 Hz inside that void
  peak_dB   the <150 Hz peak in the 100 ms after
```

Per section: intro_hit 1 · build_a **16** · riser_a 3 · **drop1 6** ·
break_mid **20** · **drop2 2** · verse_a 4 · verse_b 3 · build_b **16** ·
riser_b 2 · **drop3 8** · outro 1 · everything else 0. The builds and the break
are where the sub *pulses*; the drops are where it *holds* and the events are
the voids.

**How to use it.** Author the drops' aperture pumps, re-hits and voids against
`sub_events`; use the `kick` / `snare` / `lead` lanes for the kit and the top.
L5's "kick + snare + wub onsets answered" should be priced as **kick + snare +
sub_events** on this track.

### 7.4 A second, smaller limitation: the wub lane is also stem-blind in DROP 2 and 3

htdemucs does not route this track's bass consistently:

| section | bass stem (median 150 ms) | other stem | wub onsets |
|---|---|---|---|
| DROP 1 | **−9.9 dBFS** | −13.1 | 68 (8.5/bar) |
| DROP 2 | **−50.1 dBFS** | −11.3 | 31 (3.9/bar) |
| DROP 3 | **−58.2 dBFS** | −7.1 | **0** |

Per bar, the bass is in `other` for bars 38–43 and 62–69. The *same* superflux
detector on the RAW MIX at 90–300 Hz — no separation in the path — finds
**107 / 80 / 97** raw peaks in the three drops (13.4 / 10.0 / 12.1 per bar), and
the `other` stem at 45–300 Hz finds 34 / 50 / 75. **DROP 3's published 18.25
onsets/bar against DROP 1's 25.75 is missing lanes, not quieter music.**

*Not fixed here, deliberately.* The fix would be a `bass_carrier` splice
analogous to the existing a cappella splice, but in DROP 3 the `other` stem
sits **1–3 dB under the mix** — splicing it in would turn `wub` into a
mix-onset lane. A lane that lies about what it is, is worse than an empty one.
**Owner: the lane-tool owner.**

### 7.5 The groove, from the transcription

Drop-section 16th-slot histograms (`lanes.groove_map_drops`):

```
kick   0:24  2:8   7:17  8:22  10:19          (6 and 14 empty)
snare  0:22  2:18  4:24  6:13  7:17  8:23  10:22  12:23  14:15
```

The **step-7 sixteenth** is this track's signature: both drum lanes load it
(17 events each) while steps 6 and 14 stay open in the kick. It is the one
place a per-note chop can syncopate without inventing anything.

Kick median residual by slot: −12.3 / −12.6 / −13.6 / −13.7 / −14.1 ms on slots
0 / 2 / 7 / 8 / 10 — a flat detector systematic, not a swing.

### 7.6 The wub LFO

`lanes.wub_lfo` publishes 12 segments; only two are inside a drop and both are
in DROP 1 — **bar 25 → 1/8 (rel 0.991, margin 1.45, high)** and **bar 31 →
1/8 (rel 1.001, margin 1.22, high)**. There are **no segments in DROP 3** (the
stem problem of §7.4). A `size_follow` in DROP 3 must fall back to
`grid: {"onsets": ...}` against `sub_events`. And in build A / build B / the
break it must follow the **measured 0.3436 s pulse**, not 1/8 (§1.7).

### 7.7 A cappella windows: none used, and why

The splice's premise (drums *and* bass 25 dB under the mix *and* the vocals
stem 12 dB under it *and* the mix loud) is satisfied by nine windows here and
**none of them is a bare voice**: 58.26–63.04 and 157.01–161.78 are the two
**noise risers** inside the sub voids, and seven short windows inside DROP 3
are vocal-**chop** moments where the `lead` lane already carries the note.
Splicing would transcribe two risers as speech. `"acappella": False`.

---

## 8. The dynamic-range brief, priced against this track

The user's direction is a **contrast law**: drops keep everything, everything
else gets calm. On this track the *music* works against a naive
onset-following show, and the numbers say so:

| | drops (24 bars) | everything else (51 bars, tail excluded) | ratio |
|---|---|---|---|
| transcribed onsets / bar | **23.83** | **26.58** | **0.897** |
| 8–16 kHz | 36.5–37.7 dB | 18.9–34.0 dB | **+10 dB in the drops** |
| 20–120 Hz | 44.4–48.1 dB | 45.7 dB (verse A) | **≈ 0 dB** |
| RMS | −5.8 dB | −7.1 to −7.9 dB | +1.4 to +2.2 dB |
| spectral centroid | 4744–5013 Hz | 3173–3300 Hz | +1500 Hz |
| beats touched | 97.0 % | 92–97 % (verses/builds), 56–60 % (intro/outro) | — |

**Read the top row again.** Answer every onset and the show is *busier in the
verses than in the drops*. The contrast the user wants has to be **authored**;
this track will not give it to you for free.

What the track *does* give you:

* **Real darkness is licensed and measured.** `kill_void_a` (bar 22,
  57.978–60.721) and `kill_void_b` (bar 58, 156.721–159.464) each carry
  **nothing below 450 Hz for a full bar** (<150 Hz median −55.7 / −53.6 dBFS,
  450–2000 Hz down only 1.4 dB). `outro_tail` (bars 72–75) has **no low end for
  11.4 s**. `intro_drone` (bars 2–8) is the darkest section in the track
  (8–16 kHz **18.9 dB**, 9–19 dB under everything else) with **0–2 drum attacks
  per bar** and **zero sub events**. Those are the passages where "lasers off
  entirely" costs nothing.
* **The onset floor is already there in the quiet sections.** intro_drone 6.71
  onsets/bar, kill_void_a 4.00, outro 3.50, outro_tail 4.75, tail 0.81 —
  56–60 % beats touched. A ≤ 1 laser-event/bar policy is *musically* supported
  in 19.5 bars of the 76.
* **The busy sections are busy in the TOP, not the bottom.** Verses A and B run
  36–40 onsets/bar with 8–16 kHz at 26.6–27.6 dB — 10 dB under the drops. A
  calm sustained statement with slow parameter motion is not fighting anything
  there.
* **Every build has a snare roll to accelerate into.** Build A and build B both
  run **16 snare attacks/bar** for their last three bars, with 8–16 kHz
  climbing 32.2 → 35.6 dB — the licensed place for the last-1-2-bars
  acceleration the brief allows.
* **Ten void→slam pairs, all measured, all ending AT the impact.** DROP 1:
  0.109 / 0.461 / 0.632 / **1.238** / 0.113 s. DROP 3: 0.111 / 0.460 / 0.630 /
  **1.237** / 0.463 s. L8's "a void of 1/8–2 beats ENDING on every impact" is
  not an invention here — the record already does it, five times per drop, and
  the two 1.24 s holes bottom out at −78 dBFS.

A worked budget consistent with the direction and with L4 (drop body 6–12
laser ev/bar):

```
drops                         24 bars @ 9   ev/bar = 216
grooves/builds/breaks/risers  34 bars @ 2.5        =  85   (last 1-2 bars of each build accelerate)
intro/voids/outro/tail        19.5 bars @ 0.5      =  10
                                        -------------------
CONTRAST RATIO   9.00 / 1.78  =  5.06
```

against the *music's* own 0.897. Report the achieved ratio per show; anything
under ~3 has not answered the direction.

---

## 9. Reproduction

```bash
# madmom (sidecar) — beats and downbeats
#   jobs.json = [{"audio": ".../music/Crankdat - Type Shit.wav", "out": ".../mm_mix.json"}]
#   NOTE: write the JSON with forward slashes — backslash paths are invalid JSON escapes.
.venv-mm/Scripts/python.exe songbrain/madmom_worker.py jobs.json

# stems (cached at logs/cache/stems/cts/{drums,bass,vocals,other}.npy)
.venv/Scripts/python.exe -c "import sys; sys.path.insert(0,'tools'); \
  from pathlib import Path; import transcribe_lanes as T; \
  T.separate(Path('music/Crankdat - Type Shit.wav'), Path('logs/cache/stems/cts'))"

# grid / structure / landmarks / sub events   (scratchpad scripts)
#   envelope comb, 1/16-lattice resultant, structural + drums-stem regressions,
#   2 ms broadband / 20 ms <150 Hz / 4 ms >8 kHz raw-waveform RMS 50 % crossings,
#   2 s band steps, mel novelty, mel + raw-sample section correlation.

# room chain + anchors
.venv/Scripts/python.exe logs/gate/gate8_harness/room_make_seed.py \
    "music/Crankdat - Type Shit.wav" logs/gate/gate8_harness/room_cts_s1.wav 213 25 20260820
.venv/Scripts/python.exe logs/gate/gate8_harness/anchor_room_bench.py \
    --clean "music/Crankdat - Type Shit.wav" \
    --room  logs/gate/gate8_harness/room_cts_s1.wav \
    --t 2.4351 --t 3.1209 ... --json logs/gate/gate8_harness/anchor_cts_s1.json

# lanes
.venv/Scripts/python.exe tools/transcribe_lanes.py --song cts
```

**Listen to `logs/gate/lanes_cts_click.wav` before authoring anything.** It is
the song at −12 dB with one click per onset per lane and a bar-line reference;
it is the one stage where a human ear is the gate. The three things to listen
for on this track: (a) the bar line landing where you expect it given the
343 ms pickup; (b) **the drops' sub hits having no click on them at all** —
that is §7.3, and it is the single most important thing to hear before
authoring; (c) DROP 3's clicks sitting a sixteenth later than DROP 1's.
