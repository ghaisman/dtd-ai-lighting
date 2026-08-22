# GRiZ x Levity — Pop Off — deep verified timeline (evidence report)

- **Source file:** `music/Levity - Pop Off.wav` — **196.1157 s**, 44 100 Hz stereo 16-bit PCM,
  8 648 704 frames. No metadata beyond a `LIST/INFO ISFT=Lavf61.1.100` chunk.
- **Credit:** the file is named *Levity — Pop Off*; the release is **GRiZ x Levity — "Pop Off"**
  (Ultra Records, 2026-02-11). The GRiZ credit comes from the web, not from the file.
- **Analysed:** 2026-08-21.
- **A `songbrain.json` artifact EXISTS** for this track
  (`training_data/session_20260818_221233_auto-levity-pop-off`). It was used **as a hypothesis
  only** and every one of its numbers was re-derived from the audio. Most of them did not
  survive — §6.
- **Timeline JSON:** `docs/shows/levity_pop_off_timeline.json`
- **Lane annex + sheet:** the same JSON's `"lanes"` key, and `docs/shows/levity_pop_off_lanes.md`

---

## 0. The three things a show designer must not get wrong on this track

1. **DROP 2 is not on a downbeat.** It lands at **43.1556 s = beat 3 of bar 26**, half a bar
   (845 ms) ahead of the bar-27 phrase line. Every other major impact in the track is on a bar
   line to ±1 ms. A cue snapped to the bar fires **845 ms late** — which is exactly the error the
   batch artifact made (it published 43.9786 s).
2. **The phrase clock shifts by 2 bars in the middle of the song.** Sections start on bars
   9 / 17 / 25 (≡ 1 mod 8), then on bars 27 / 35 / 43 / 51 / 67 / 75 / 83 / 91 (≡ 3 mod 8), then
   back to 97 / 105 / 113 (≡ 1 mod 8). A naive 8-bar-from-the-top phrase clock is 2 bars out for
   the whole middle of the track.
3. **The sub is ~29 ms behind the transient at every impact.** Flash to the transient; anything
   driven by the low band lands a frame later. Measured, deterministic, and stated in §1.6.

---

## 1. Beat grid

| field | value |
|---|---|
| BPM | **142.000** ± 0.005 |
| constant? | **yes** |
| beat period | 0.42253521 s |
| meter | **4 beats per bar** (4/4) |
| bar length | 1.69014085 s |
| downbeat0 | **0.0374 s** (bar 1 = beat 1) |
| phrase | 8 bars = 13.52113 s (16-bar super-phrases at the section level) |
| track length in bars | **exactly 116** (bar 1 at 0.0374 s, bar 117 at 196.0937 s) |
| grid confidence | **high** everywhere |
| key (corroboration only) | E minor — web, and in-file f0 |

### 1.1 Three independent tempo measurements

| # | method | result |
|---|---|---|
| 1 | **envelope comb** on the demucs drums onset envelope (hop 128 → 344.5 fps), 140–145 BPM × all phases at 1 ms | 142.000 (45–110 s, peak/mean **14.09**), 141.980 (14–40 s, 11.21), 142.010 (125–190 s, 12.51), 141.995 (14–190 s, 12.44) |
| 2 | **madmom** `DBNDownBeatTrackingProcessor` in the `.venv-mm` sidecar, `beats_per_bar=[4]`, fps 100, 70–200 BPM | 464 beats, 0.04–195.71 s; linear fit **141.9994 BPM**, residual RMS 8.4 ms; 116 downbeats → bar 1.690114 s = 142.0023 BPM |
| 3 | **structural regression** — nine hand-measured impacts over a 158.9 s baseline | **141.9998 ± 0.0004 BPM**, downbeat0 0.037283 s, residual RMS **0.37 ms** |

Method 3 is the tightest measurement in this report and deserves its own table. Each time below
is the 50 % crossing of the **2 ms broadband RMS of the raw waveform** — no STFT, no onset
detector, no tracker:

| impact | measured t (s) | bar | residual to the fitted line |
|---|---|---|---|
| drop 1 | 13.5586 | 9 | +0.17 ms |
| bar 35 fill | 57.5024 | 35 | +0.25 ms |
| bar 39 fill | 64.2632 | 39 | +0.47 ms |
| drop 2b | 84.5442 | 51 | −0.25 ms |
| bar 53 fill | 87.9240 | 53 | −0.73 ms |
| bar 59 fill | 98.0653 | 59 | −0.29 ms |
| bar 61 fill | 101.4458 | 61 | −0.08 ms |
| drop 3 | 162.2915 | 97 | +0.46 ms |
| bar 103 fill | 172.4319 | 103 | 0.00 ms |

Drop 2 is deliberately **not** in the regression set: it is the one impact that does not sit on a
bar line, so including it would have let a half-bar arrangement decision contaminate the tempo
estimate. It was placed afterwards, against the grid the other nine define.

**Maximum residual over 158.9 s: 0.73 ms.** At a fixed 142.000 BPM the nine impacts imply
downbeat0 = 37.5 / 37.6 / 37.8 / 37.2 / 36.7 / 37.1 / 37.3 / 38.0 / 37.5 ms — **sd 0.37 ms**.

### 1.2 Constancy

Holding BPM at 142.000 and re-fitting **only** the phase per 15 s window on the drums onset
envelope:

| window (s) | best phase (s) | window (s) | best phase (s) |
|---|---|---|---|
| 15–30 | 0.0445 | 105–120 | 0.0480 |
| 30–45 | 0.0460 | 120–135 | 0.0490 |
| 45–60 | 0.0455 | 135–150 | 0.0490 |
| 60–75 | 0.0460 | 150–165 | 0.0485 |
| 75–90 | 0.0475 | 165–180 | 0.0460 |
| 90–105 | 0.0465 | 180–195 | 0.0465 |

Total spread 4.5 ms over 180 s, **no monotone trend** (it rises to 0.0490 at 120–150 s and comes
back to 0.0460). Over the 165 s baseline that bounds any drift at ±0.004 BPM; published
conservatively as **±0.005**. (This comb runs on `librosa.onset_strength`, whose peak sits a few
ms after the attack — hence 0.046 s here against 0.0374 s from the raw-waveform regression. The
*drift*, not the offset, is what this table measures.)

### 1.3 Meter — 4 beats per bar

| test | 4-beat | 3-beat |
|---|---|---|
| madmom's 116 downbeats within 50 ms of the bar grid | **100.0 %** (median error 3 ms) | 33.6 % |
| beat_this's 87 downbeats within 50 ms | **75.9 %** (median error 21 ms) | 26.4 % |

Drums-onset autocorrelation over 45–110 s peaks at the 2-beat (0.675), **8-beat (0.712)**,
16-beat (0.695) and 32-beat (0.736) lags; the 4-beat lag is a local dip (0.584). Mel
self-similarity over 13.6–152 s peaks at 1 bar (0.375), 2 bars (0.348) and 4 bars (0.385) and
falls away at 8 and 16 — i.e. **the repeating musical unit is 2 bars**, and the 8/16/32-beat
autocorrelation peaks are its multiples. There is no 3-beat family anywhere.

No web source states a time signature for this track (songbpm lists neither `@levity` nor
`@griz` with it), so 4/4 rests on the measurements above.

### 1.4 The file itself is on the grid

- 33.9 ms of **exact digital silence** at the head (first non-zero sample 0.0339 s, first
  |y| > 3e-4 at 0.0356 s), then a full-band stab whose 50 % crossing is 0.0426 s — **bar 1 +5 ms**.
- The last sample above 3e-4 is at 196.1076 s. **Bar 117 is 196.0937 s** → +14 ms. Broadband
  20 ms RMS goes −28.8 dBFS at 196.050 → −67.3 at 196.100: a hard edit, not a fade.
- The track is therefore **exactly 116 bars long** and both master edits land on bar lines.

### 1.5 Tracker cross-check against the locked grid

| region | madmom↔beat_this | madmom→grid | beat_this→grid | grid covered (mm / bt) |
|---|---|---|---|---|
| whole file | 0.550 | **1.000** | 0.798 | 0.998 / 0.561 |
| drops 13.5–111.6 s | 0.498 | **1.000** | 1.000 | 1.000 / 0.498 |
| breakdown+build 111.6–162.3 s | 0.850 | **1.000** | 0.920 | 1.000 / 0.858 |
| final drop 162.3–190 s | 0.200 | **1.000** | 0.206 | 1.000 / 0.215 |

Median |error| to the grid: madmom **4 / 3 / 5 / 3 ms**; beat_this 23 / 17 / 23 / 61 ms.
madmom's signed median offset is **−0.6 ms** (IQR −4.0 … +2.8 ms).

madmom is genuinely excellent here — unlike on Angst, where it wandered octaves. beat_this
without DBN finds only 327 of 464 beats and carries a systematic **+23 ms** lag; it is used as a
corroborating witness on the **bar phase** only (its downbeats are at 0.06 / 1.74 / 3.44 / 6.80 /
10.20 / 13.58 / 16.96 / 20.32 s against grid bars 1 / 2 / 3 / 5 / 7 / 9 / 11 / 13).

**The grid was not taken from either tracker.** It came from the envelope comb and the
structural regression; both trackers were then scored against it.

### 1.6 The sub lag — a production fact, not an artifact

At every impact the **< 150 Hz** energy reaches its 50 % crossing **+28.9 ms** after the
broadband transient:

| bar | 33 | 51 | 53 | 61 | 83 | 103 | 105 | 111 | 113 | **drop 1** |
|---|---|---|---|---|---|---|---|---|---|---|
| sub lag (ms) | +29.2 | +28.9 | +28.8 | +28.8 | +46.7* | +28.8 | +29.2 | +28.8 | +28.5 | **+9.6** |

\*bar 83 is a section entry, not a single hit. Over the eight single-hit bars the sd is **0.3 ms**.

This is not the analysis. The filter is a 4th-order Butterworth applied with `filtfilt`
(zero-phase) and the RMS window is centred, so neither can add delay. The figure moves with the
**corner frequency** — +44.0 ms at 80 Hz, +34.1 ms at 120 Hz, +28.8 ms at 150 Hz, +26.6 ms at
200 Hz — and with the crossing fraction (+21.1 ms at 10 %, +24.6 at 25 %, +48.3 at 90 %). That is
the signature of a sub note blooming over its first cycles, i.e. the sound itself.

Drop 1 is the exception at +9.6 ms, which fits its character: it is the first sub in the track
and it arrives as a hard slam rather than a bloom.

**For the show:** author flashes and gate chops to the transient (the bar line); author
`size_follow` and anything driven by the low band ~30 ms later, or accept a one-frame lag.

### 1.7 Grid evidence, as published in the JSON

- TEMPO, method 1 (envelope comb, independent of both trackers). A comb search over 140-145 BPM x all phases at 1 ms resolution on the demucs drums onset envelope returns 142.000 BPM (45-110 s, peak/mean 14.09), 141.980 (14-40 s, 11.21), 142.010 (125-190 s, 12.51) and 141.995 (14-190 s, 12.44). Four windows, spread 0.03 BPM.

- TEMPO, method 2 (madmom). 464 beats over 0.04-195.71 s; a straight line through beat index vs time gives 0.4225370 s/beat = 141.9994 BPM with a residual RMS of 8.4 ms. Its 116 downbeats regress to a bar of 1.690114 s = 142.0023 BPM.

- TEMPO, method 3 (structural regression, the tightest). Nine hand-measured impacts - drop 1 (bar 9) and bars 35/39/51/53/59/61/97/103, all timed on the 2 ms broadband RMS of the RAW WAVEFORM - span 158.9 s and fit t = 0.037283 + (bar-1) x 1.690143 with a residual RMS of 0.37 ms and a maximum residual of 0.73 ms. That is 141.9998 BPM with a formal standard error of 0.0004 BPM.

- CONSTANT. Holding BPM at 142.000 and re-fitting only the phase in 15 s windows over 15-195 s gives 0.0445 / 0.0460 / 0.0455 / 0.0460 / 0.0475 / 0.0465 / 0.0480 / 0.0490 / 0.0490 / 0.0485 / 0.0460 / 0.0465 s - a 4.5 ms total spread with no monotone trend. Over the 165 s baseline that bounds any drift at +-0.004 BPM; published conservatively as +-0.005.

- PHASE / DOWNBEAT0. At a fixed 142.000 BPM the nine structural impacts imply downbeat0 = 37.5 / 37.6 / 37.8 / 37.2 / 36.7 / 37.1 / 37.3 / 38.0 / 37.5 ms - sd 0.37 ms. madmom's beats sit at a median 36.8 ms modulo the beat and its downbeats at a median 36.9 ms modulo the bar; superflux snare onsets on the drums stem best-fit a 1/16 lattice at 33.5 ms (sd 5.9 ms, n=361). Published: 0.0374 s.

- METER = 4. madmom's 116 downbeats land within 50 ms of the 4-beat bar grid 100.0 % of the time (median error 3 ms) against 33.6 % for a 3-beat grid; beat_this's 87 downbeats score 75.9 % against the 4-beat grid and 26.4 % against a 3-beat grid. Drums-onset autocorrelation over 45-110 s peaks at the 2-beat (0.675), 8-beat (0.712), 16-beat (0.695) and 32-beat (0.736) lags, and mel self-similarity peaks at 1, 2 and 4 bars (0.375 / 0.348 / 0.385).

- THE FILE ITSELF IS ON THE GRID. It opens with 33.9 ms of exact digital silence and the first audible sample lands on bar 1 (+5 ms); the last sample above 3e-4 is at 196.1076 s against bar 117 at 196.0937 s (+14 ms). The track is exactly 116 bars long.

- WEB. The published tempo is 142 BPM in E minor. Independently, pyin puts the intro synth on a dead-stable 165 Hz (E3 = 164.81, harmonics at 330/495/660/990/1320/1485 Hz) and the drop bass fundamental at 40-60 Hz (E1 = 41.20).

- PHRASE. Every section boundary lies on an 8-bar line, but on TWO chains: bars 9/17/25 and 97/105/113 are congruent to 1 mod 8, while bars 27/35/43/51/67/75/83/91 are congruent to 3 mod 8. The 2-bar shift is introduced by the half-bar-early DROP 2 (impact bar 26.5, section start bar 27) and undone by the 6-bar pre-drop-3 block (kill 91, reprise 93, void 96, drop 97).

- SUB LAG. At every impact the <150 Hz energy reaches its 50 % crossing +28.9 ms after the broadband transient (sd 0.3 ms over nine impacts: 29.2 / 28.9 / 28.8 / 28.8 / 28.8 / 29.2 / 28.8 / 28.5 ms, with drop 1 the sole exception at +9.6 ms). This is a property of the sub sound, not of the analysis: the filter is zero-phase and the window is centred, and the figure moves with the corner frequency (+44 ms at 80 Hz, +26.6 ms at 200 Hz, +21 ms at the 10 % crossing). Author flashes to the transient and sub-driven looks ~30 ms later.


---

## 2. Section map

The whole track in one line: **8 · 16 · 1.5 · 16.5 · 8 · 16 · 8 · 8 · 8 · 2 · 3 · 1 · 15.5 · 1.5 · 3 bars.**

| section | t0 (s) | t1 (s) | bars | RMS | low 20–120 Hz (dB) | air 8–16 kHz (dB) | centroid (Hz) |
|---|---|---|---|---|---|---|---|
| intro (spoken cadence, pad, no sub) | 0.037 | 13.559 | 8.0 | 0.1494 | -7.6 | +12.9 | 2184 |
| hook A / drop 1 (vocal-led) | 13.559 | 40.598 | 16.0 | 0.4041 | +51.1 | +38.3 | 4175 |
| pre-drop starve (sub void + riser) | 40.598 | 43.155 | 1.5 | 0.2265 | +14.0 | +36.6 | 4455 |
| DROP 2 (main, instrumental) | 43.155 | 71.023 | 16.5 | 0.5036 | +51.9 | +43.3 | 4703 |
| mid break (vocal, bass thinned) | 71.023 | 84.544 | 8.0 | 0.3794 | +40.9 | +40.1 | 4173 |
| DROP 2b | 84.544 | 111.593 | 16.0 | 0.4563 | +49.0 | +43.8 | 5108 |
| breakdown (filtered decay) | 111.593 | 125.111 | 8.0 | 0.1906 | +29.5 | +30.3 | 3483 |
| build 1 | 125.111 | 138.629 | 8.0 | 0.2941 | +38.5 | +36.0 | 3687 |
| build 2 / pre-drop plateau | 138.629 | 152.150 | 8.0 | 0.3985 | +48.9 | +40.4 | 4032 |
| filter kill + void | 152.150 | 155.530 | 2.0 | 0.1742 | +33.7 | +21.0 | 2951 |
| reprise (3 bars full power) | 155.530 | 160.610 | 3.0 | 0.4073 | +52.9 | +44.1 | 5193 |
| final void | 160.610 | 162.291 | 1.0 | 0.1781 | +22.5 | +26.3 | 3742 |
| DROP 3 (final) | 162.291 | 188.490 | 15.5 | 0.5050 | +52.6 | +43.1 | 4700 |
| outro | 188.490 | 191.020 | 1.5 | 0.2236 | +13.4 | +37.4 | 4769 |
| tail | 191.020 | 196.108 | 3.0 | 0.0631 | -6.0 | +20.5 | 3434 |

Band figures are STFT band energies (`10·log10 Σ|S|²`, n_fft 4096, hop 50 ms) and are internally
comparable but carry an arbitrary +66 dB-ish offset against dBFS; where an absolute floor
matters this report quotes the zero-phase Butterworth RMS in **dBFS** instead and says so.

**Structural facts worth having in front of you while authoring:**

- **Bars 1–8 have no low end whatsoever.** < 150 Hz 20 ms RMS: median **−64.5 dBFS**, max −30.4,
  across 0.05–13.55 s. Immediately after drop 1 the same measure reads −10.8 dBFS median. A kick-
  or bass-driven look finds *nothing* for the first 13.5 s.
- **Bars 1–8 are a synth, not a voice.** pyin over 4–13 s: f0 = 164–165 Hz, IQR 164–165 Hz, and a
  harmonic stack at 330 / 495 / 660 / 825 / 990 / 1320 / 1485 Hz — E3, held. The demucs vocals
  stem sits 51–65 dB under the mix there and the mix is within **0.2 dB** of the *other* stem
  (htdemucs put the entire intro in "other"). The rap enters at **12.750 s**.
- **The drop-2 body is instrumental.** Bars 27–29 measure vocals-stem 2-bar means of −1.7 / +1.5 /
  −2.7 dB. The only vocal in the first 8 bars of drop 2 is a 0.70 s stab *on* the impact.
- **Bars 43–50 (the "mid break") thin the bass out to nothing.** Bass-stem per-bar means
  45.8 → 37.5 → 27.2 → 11.7 → 36.4 → 4.3 → 5.2 → 6.4 dB, while the drums stem peaks at
  53.9–54.1 dB (the busiest percussion in the track) and the vocal returns. A `size_follow`
  parked on the bass will collapse in bars 48–50; a drum-follow will be at its peak.
- **Bars 71–74 are the floor of the breakdown.** Drums stem −3.0 dB, bass stem −8.2 dB — the
  rhythm section is gone; the vocal carries it.
- **Bars 91–92 are a low-pass slam, not a cut.** 300–4000 Hz falls 11 dB in 20 ms and keeps
  falling, > 6 kHz falls 9 dB, and **< 150 Hz rises 6 dB**. Nowhere else in the track do the bands
  move in opposite directions.
- **Bars 82–88 carry a sustained vocal pad, not a rap line** (f0 385.4 Hz, sd 9.1 Hz — one held
  G4). It is vocal-dominant audio with **no syllable onsets**, so the onset-based vocal lane is
  legitimately empty across 137.45–138.55 s while a voice is audible.

### 2.1 The two phrase chains

| block | bars | length | ≡ mod 8 |
|---|---|---|---|
| intro | 1 → 9 | 8 | 1 |
| hook A / drop 1 | 9 → 25 | 16 | 1 |
| starve | 25 → 26.5 | 1.5 | — |
| **DROP 2** | (impact 26.5) 27 → 43 | 16 | **3** |
| mid break | 43 → 51 | 8 | 3 |
| DROP 2b | 51 → 67 | 16 | 3 |
| breakdown | 67 → 75 | 8 | 3 |
| build 1 | 75 → 83 | 8 | 3 |
| build 2 | 83 → 91 | 8 | 3 |
| kill | 91 → 93 | 2 | 3 |
| reprise | 93 → 96 | 3 | — |
| void | 96 → 97 | 1 | — |
| **DROP 3** | 97 → 113 | 16 | **1** |
| outro + tail | 113 → 117 | 4 | 1 |

The 2-bar shift is introduced by the half-bar-early drop 2 and undone by the 6-bar
kill / reprise / void block (2 + 3 + 1) before drop 3.

---

## 3. Landmark table

`beat` and `bar` are 1-based on the locked grid (beat 1 / bar 1 at 0.0374 s), both the **nearest**
value — the same convention as `inzo_angst_timeline.json`. `Δgrid` is the signed offset from that
bar's downbeat; landmarks whose |Δgrid| is large are published **as measured, never snapped**.

| t (s) | beat | bar | Δgrid (ms) | landmark | kind | conf | precision | evidence |
|---|---|---|---|---|---|---|---|---|
| **0.0374** | 1 | 1 | +0.0 | `track_start` | section | high | ±10 ms | file opens with 33.9 ms of EXACT DIGITAL SILENCE: first non-zero sample 0.0339 s, first \|y\|>3e-4 at 0.0356 s; broadband 2 ms RMS -24.0 dBFS at 0.020 s -> -11.2 at 0.055 s: the first full-band stab; the first audible instant lands on BAR 1 of the locked grid to +5 ms - the master was trimmed to the downbeat; NO energy below 150 Hz: <150 Hz 20 ms RMS median -64.5 dBFS over 0.05-13.55 s |
| **5.1129** | 13 | 4 | +5.1 | `intro_stage2` | build_start | med | ±40 ms | broadband 2 ms RMS half-rise at 5.1129 s = bar 4 downbeat +5.1 ms; mix 300-3500 Hz -23.4 -> -10.6 dBFS; the E3 stab pattern doubles in density; air 8-16 kHz per-bar mean 13.4 dB (bar 4) against 5.7 (bar 2), STFT band ref; NOT a vocal entry. pyin over 4-13 s returns f0 = 164-165 Hz with an IQR of 164-165 Hz, and the spectrum is a clean harmonic stack at 330/495/660/825/990/1320/1485 Hz on a 165 Hz (E3) fundamental. A synth, not speech; the demucs vocals stem sits 51-65 dB under the mix here and the mix is within 0.2 dB of the 'other' stem |
| **6.7980** | 17 | 5 | +0.0 | `intro_stage3` | build_start | med | ±60 ms | bar 5 downbeat; 2 s low-band 20-120 Hz step +12.25 dB measured at 6.800 s (STFT band ref); the TRUE sub is still absent: <150 Hz zero-phase Butterworth 20 ms RMS reads -57 dBFS here; centroid 1992 -> 1629 Hz; mid-point of the 8-bar intro |
| **11.8835** | 29 | 8 | +15.1 | `riser_start` | fill | high | ±30 ms | air 8-16 kHz per-bar mean 21.9 dB (bar 7) -> 35.0 dB (bar 8), STFT band ref; frame values 25.0 @11.40 -> 27.9 @11.85 -> 30.0 @12.00 -> 31.8 @12.60 -> 39.9 @12.75; broadband 20 ms RMS step -21.6 -> -11.6 dBFS with the steepest 20 ms rise at 11.8835 s = bar 8 downbeat +15.1 ms; one bar of noise riser into DROP 1 |
| **12.7500** | 31 | 9 | -808.5 | `vocal_in` | speech_start | high | ±60 ms | demucs vocals stem 300-3500 Hz crosses the gate at 12.750 s and holds to 28.100 s - 15.35 s, the longest continuous vocal in the track; stem-vs-mix dominance reaches 0.0 dB (the voice IS the mix in that band); stem peak 49.6 dB (STFT band ref); pyin on the vocals stem, 12.7-13.6 s: f0 median 205 Hz, sd 15 Hz, 3.8-semitone 10-90 spread - a male rap cadence, against the intro's dead-stable 165 Hz synth; enters 0.81 s (1.9 beats) BEFORE drop 1 - a vocal pickup, published as measured |
| **13.5587** | 33 | 9 | +0.2 | `drop1` | drop | high | ±20 ms | RAW WAVEFORM, no STFT in the path: \|y\| per 1 ms window runs 0.41-0.75 through 13.510-13.554 and then 1.0000 (full scale) from 13.5579 s onward; broadband 2 ms RMS -15.1 dBFS @13.55 -> -1.0 @13.57 (+14.1 dB in 20 ms); half-rise 13.5587 = BAR 9 downbeat -0.0 ms; THE FIRST SUB IN THE TRACK. <150 Hz 20 ms RMS median over 0.05-13.55 s is -64.5 dBFS (max -30.4); over 13.6-40.5 s it is -10.8 dBFS (max -1.9). A +54 dB regime change with nothing at all before it; 2 s low-band 20-120 Hz step +50.63 dB and 2 s RMS step +7.43 dB - the largest positive low-band step in the file; mel-checkerboard novelty peak 0.269 at 13.500 s; sub attack lag here is only +9.6 ms (the <150 Hz 50 % crossing) against a +28.9 ms median at every other impact |
| **27.0800** | 65 | 17 | +0.3 | `hookA_p2` | section | med | ±60 ms | bar 17 downbeat: demucs bass stem 2-bar mean 9.9 dB (bar 16) -> 49.9 (bar 17) - the sub line restarts; <150 Hz 20 ms RMS dips to -23.3 dBFS at 27.080 then recovers to -5.4 by 27.140; lowmid 120-400 Hz per-bar 49.7 -> 37.5 dB; the vocal withdraws from here and is gone by 28.100 s (bars 18-19 carry vocals-stem 2-bar means of -7.7 / -6.8 dB against a 45.8 / 43.8 dB 'other' stem) |
| **28.1000** | 67 | 18 | -669.8 | `vocal_out_1` | speech_end | high | ±80 ms | vocals-stem gate releases at 28.100 s after a 15.35 s phrase; the tool's independent onset-derived phrase for the same line ends at 28.099 s - 1 ms; bar 17.60 - NOT bar aligned, published as measured |
| **32.7500** | 78 | 20 | +599.9 | `vocal_in_2` | speech_start | high | ±60 ms | vocals-stem gate re-opens 32.750 s and holds to 40.500 s (7.75 s), peak 50.2 dB, dominance -0.0 dB; the tool's independent onset-derived phrase for the same line is 32.685-40.022 s; bar 20.36 - a pickup into bar 21 |
| **33.8395** | 81 | 21 | -0.7 | `hookA_p3` | section | med | ±80 ms | bar 21 downbeat; drums stem 2-bar mean 38.5 (bars 19-20) -> 50.2 (bars 21-22); mel-novelty peak 0.117 at 33.850 s; the steepest 20 ms broadband rise in the bar is at 33.7368 s (-103 ms, an anticipation), so the boundary is set by the 8-bar phrase chain, not by a transient |
| **40.5977** | 97 | 25 | -3.1 | `starve_start` | breakdown | high | ±30 ms | bar 25 downbeat. >6 kHz 4 ms RMS steps -50.9 dBFS @40.560 -> -18.3 @40.605 (+32.6 dB in 45 ms) as a white-noise riser takes over; <150 Hz 20 ms RMS momentarily voids to -40.3 dBFS exactly at 40.605 (bar 25.002); the last sub note then rings 40.635-40.770 and is gone by 40.860 (-54.1 dBFS); 2 s low-band step -34.63 dB at 40.900 s and 2 s RMS step -5.02 dB - the largest negative RMS step before 152 s; the void runs 1.5 bars: <150 Hz median -54.6 dBFS over 40.900-43.155 s |
| **43.1500** | 103 | 27 | -831.1 | `vocal_stab_drop2` | speech_start | med | ±80 ms | a 0.70 s vocal stab sits ON the drop: vocals stem gated 43.150-43.850 s, peak 43.3 dB, dominance -2.7 dB; the only vocal inside the first 8 bars of DROP 2 (bars 27/28/29 measure vocals-stem 2-bar means of -1.7 / 1.5 / -2.7 dB) |
| **43.1556** | 103 | 27 | -825.5 | `drop2` | drop | high | ±15 ms | THE HEADLINE FINDING: DROP 2 IS NOT ON A DOWNBEAT. It lands on BEAT 3 of bar 26 - half a bar (845 ms) EARLY against the bar-27 phrase line - and then drags a further +19.6 ms behind that half-bar; RAW WAVEFORM: \|y\| per 1 ms runs 0.34-0.53 through 43.125-43.150, then 0.5252 @43.1509, 0.6368 @43.1519, 0.6688 @43.1529, 0.9587 @43.1559, 1.0000 @43.1579; broadband 2 ms RMS -16.0 dBFS -> -2.2 (+13.8 dB); half-rise 43.1556; <150 Hz 20 ms RMS -33.5 dBFS @43.1339 -> -19.9 @43.1419 -> -16.6 @43.1459 -> -6.6 @43.1818: here the sub LEADS the broadband slam by ~14 ms, where it lags by ~29 ms at every other impact; low 20-120 Hz (STFT ref) 11.5 dB @43.100 -> 44.9 @43.150 -> 55.0 @43.200, and holds 55 dB unbroken to 44.0 s; 2 s low step +46.40 dB, 2 s RMS step +7.83 dB; mel-novelty peak 0.448 at 43.100 s - the largest in the first 150 s; the songbrain batch artifact puts this drop at 43.9786 s, whic... |
| **54.1217** | 129 | 33 | -0.2 | `drop2_fill_b33` | fill | high | ±30 ms | bar 33 downbeat -0.2 ms. broadband 2 ms RMS -43.5 dBFS -> -2.4 - a 41 dB step out of a near-total one-beat kill; low 20-120 Hz (STFT ref) 48.1 -> 58.1 dB across the boundary; mel-novelty 0.138 at 53.300 s |
| **57.5117** | 137 | 35 | +9.5 | `drop2_fill_b35` | fill | high | ±40 ms | bar 35 downbeat +9.5 ms measured broadband, +28.9 ms measured on the <150 Hz 50 % crossing; 2 s low-band step +13.18 dB at 57.550 s after -13.63 dB at 56.600 s |
| **64.2723** | 153 | 39 | +9.5 | `drop2_fill_b39` | fill | high | ±40 ms | bar 39 downbeat +9.6 ms; 2 s low-band step +14.25 dB at 64.300 s after -14.80 dB at 63.400 s; the same 4-bar kill/return figure as bars 35 and 43 |
| **71.0233** | 169 | 43 | -0.0 | `mid_break` | section | high | ±60 ms | bar 43 downbeat. <150 Hz 20 ms RMS -12.9 dBFS @70.98 -> -23.8 @71.00 -> -29.8 @71.04 -> -5.8 @71.10: a one-beat sub gap on the boundary; 2 s RMS step -2.41 dB at 72.450 s; per-bar RMS -6.8 dB (bar 42) -> -8.9 (bar 43) -> -10.0 (bar 44); the vocal returns for 8 bars: vocals-stem 2-bar means 22.6 (bars 41-42) -> 35.8 (43-44) -> 37.0 (45-46) -> 38.0 (49-50); the bass line thins across the section: bass-stem per-bar means 45.8 (43) -> 37.5 (44) -> 27.2 (45) -> 11.7 (46) -> 36.4 (47) -> 4.3 (48) -> 5.2 (49) -> 6.4 (50) dB. A bass-follow effect will find almost nothing in bars 48-50 |
| **77.7839** | 185 | 47 | +0.0 | `mid_fill_b47` | fill | high | ±30 ms | bar 47 downbeat -0.5 ms; broadband 2 ms RMS -17.1 dBFS -> -3.6; the drums stem peaks here at a 53.9-54.1 dB per-bar mean, the busiest percussion in the track; 2 s low step +15.90 dB at 77.450 s |
| **84.5441** | 201 | 51 | -0.3 | `drop2b` | drop | high | ±20 ms | bar 51 downbeat -0.3 ms. Preceded by a 145 ms TOTAL sub void: <150 Hz 20 ms RMS -38.2 dBFS @84.400 -> -65.6 @84.500 -> -66.6 @84.520 -> -54.7 @84.540, and then the slam; broadband 2 ms RMS -15.4 dBFS @84.540 -> -5.5 @84.550 -> -3.8 @84.560 -> -2.2 @84.590; <150 Hz -39.0 @84.550 -> -11.9 @84.570 -> -5.5 @84.580 -> -3.1 @84.600: the sub is +29 ms behind the transient, the track's standard figure; 2 s low-band step +27.76 dB and 2 s RMS step +3.40 dB at 84.600 s; low 20-120 Hz (STFT ref) per-bar 27.3 dB (bar 50) -> 56.7 (bar 51); songbrain does not list this drop at all |
| **87.9245** | 209 | 53 | -0.2 | `drop2b_fill_b53` | fill | high | ±30 ms | bar 53 downbeat -0.2 ms; 2 s low step +17.16 dB at 87.950 s after -18.90 dB at 86.950 s; mel-novelty peak 0.311 at 87.150 s (the kill) - the 3rd largest before 150 s |
| **98.0749** | 233 | 59 | +9.3 | `drop2b_fill_b59` | fill | high | ±40 ms | bar 59 downbeat +9.4 ms; 2 s low step +16.02 dB at 98.100 s after -16.64 dB at 96.150 s |
| **101.4456** | 241 | 61 | -0.3 | `drop2b_fill_b61` | fill | high | ±30 ms | bar 61 downbeat -0.3 ms; 2 s low step +19.00 dB at 101.500 s after -17.39 dB at 100.100 s; 2 s RMS step +2.93 dB; songbrain lists a DROP here (101.4364 s). It is a 2-bar kill-and-return fill inside DROP 2b, not a drop: the surrounding low band never leaves the 45-56 dB range and the 2 s RMS step is +2.93 dB against +7.43 / +7.83 / +9.78 dB at the three real drops |
| **111.5929** | 265 | 67 | +6.2 | `breakdown_start` | breakdown | med | ±120 ms | bar 67 downbeat. This is a FILTER TRANSITION, not a transient, and the resolution is honestly +-120 ms; per-bar RMS -7.2 dB (bar 65) -> -8.9 (66) -> -12.2 (67) -> -15.4 (68); 2 s RMS step -4.13 dB at 112.350 s; air 8-16 kHz per-bar 44.5 dB (66) -> 39.4 (67) -> 30.9 (68) -> 28.2 (69); centroid 5277 -> 4679 -> 3599 -> 3223 Hz; low 20-120 Hz (STFT ref) then decays MONOTONICALLY for 5 s: 48.8 @111.8 -> 45.2 @113.0 -> 40.9 @114.0 -> 36.6 @115.0 -> 30.1 @116.0 -> 25.1 @117.0; songbrain puts this boundary at 113.30 s, 1.71 s (one bar) late |
| **118.3541** | 281 | 71 | +6.8 | `breakdown_floor` | section | low | ±300 ms | bar 71. The bottom of the breakdown: per-bar low 20-120 Hz (STFT ref) 15.8 dB (bar 71) and 17.6 (bar 72) against 46.7 at bar 67; drums stem 2-bar mean -3.0 dB and bass stem -8.2 dB - the rhythm section is GONE for four bars; no transient arbitrates this: the <150 Hz envelope drifts between -30 and -45 dBFS across 118.2-118.6 s with no edge. LOW confidence; the boundary is set by the 8-bar chain |
| **125.1206** | 297 | 75 | +12.8 | `build1_start` | build_start | high | ±40 ms | bar 75 downbeat +12.7 ms. broadband 2 ms RMS -12.6 dBFS -> -4.2; <150 Hz -25.1 -> -5.6 dBFS across +-0.3 s; 2 s low-band step +17.98 dB and 2 s RMS step +3.61 dB at 125.100 s; mel-novelty peak 0.182 at 125.100 s; low 20-120 Hz (STFT ref) 22.9 dB @125.000 -> 44.8 @125.200 -> 48.2 @125.400 |
| **131.8758** | 313 | 79 | +7.4 | `build1_stage2` | build_start | med | ±60 ms | bar 79 downbeat +7.4 ms; 2 s low step +14.04 dB at 131.750 s; drums stem per-bar 25.0 dB (bar 78) -> 40.4 (bar 79) |
| **137.4500** | 326 | 82 | +511.2 | `build2_vocal_pad` | speech_start | med | ±100 ms | bars 82-88 carry a SUSTAINED vocal pad, not a rap line: pyin on the demucs vocals stem over 137.45-138.55 s returns f0 = 385.4 Hz with a standard deviation of 9.1 Hz and an IQR of 374-392 Hz - one held G4 (392.0 Hz); vocals-stem 300-3500 Hz level 44.1 dB peak with a dominance of -3.7 dB, so it IS vocal-dominant audio; what it is not is syllabic. The onset-based vocal lane transcribes ZERO onsets across 137.450-138.550 s, and the two measurements are both right about different things; the same texture returns at 142.200-142.800 s and again at 144.8-148.1 s (f0 188 Hz there, 8-22 dB under the mix). The rap line resumes at 148.200 s at f0 268 Hz; for the show: a vocal-triggered look will go quiet across bars 82-88 even though a voice is audible |
| **138.6285** | 329 | 83 | -0.4 | `build2_start` | build_start | high | ±30 ms | bar 83 downbeat -0.5 ms. The full band re-enters and holds for 8 bars: bass stem per-bar 2.7 dB (bar 78) / 5.7 (81) -> 46.3 (83); drums stem 25.0 -> 51.5 dB; per-bar RMS -10.6 (81) -> -9.4 (82) -> -8.1 (83); lowmid 120-400 Hz 47.2 -> 52.8 dB (STFT ref); this is the pre-drop plateau, NOT a drop: its 2 s RMS step is +1.72 dB |
| **152.1500** | 361 | 91 | -0.1 | `filter_kill` | fill | high | ±20 ms | bar 91 downbeat +0.4 ms. A LOW-PASS SLAM, not a cut: 300-4000 Hz 4 ms RMS -16.3 dBFS @152.140 -> -18.8 @152.150 -> -27.9 @152.160 (and on to -31 dB), >6 kHz -23.9 -> -28.8 -> -33.1, WHILE <150 Hz RISES -13.0 -> -8.8 -> -6.6 dBFS; mel-checkerboard novelty GLOBAL MAXIMUM 1.000 at 152.200 s; 2 s RMS step -10.23 dB at 152.500 s - the largest negative RMS step in the file; per-bar mid 400-2000 Hz (STFT ref) 50.0 (bar 90) -> 26.6 (bar 91), air 44.4 -> 18.2, centroid 4716 -> 2699 Hz; the 3.90 s vocal phrase that runs 148.200-152.100 s ENDS 50 ms before this instant - one 50 ms frame. The vocals-stem energy before 148.2 s (24-40 dB from 144.8 s) is NOT vocal-dominant: it sits 8-22 dB under the mix and pyin reads it as a near-stable 188 Hz texture with no syllable onsets, so it is published as bed, not speech |
| **153.8404** | 365 | 92 | +0.2 | `kill_vox_only` | section | med | ±100 ms | bar 92 downbeat. The filtered bed collapses and only the voice is left: per-bar 'other' stem 14.5 dB (bar 91) -> 10.0 (bar 92) while the vocals stem goes 23.3 -> 48.8 dB (STFT ref); per-bar low 20-120 Hz 46.3 -> 21.0 dB; drums stem 32.9 -> 8.8 dB; vocals-stem phrase 153.150-155.650 s, peak 50.0 dB, dominance 0.0 dB |
| **155.5304** | 369 | 93 | +0.0 | `reprise_slam` | drop | high | ±25 ms | bar 93 downbeat -1 ms, measured on the >6 kHz band where it is unmistakable: 4 ms RMS -28.6 dBFS @155.510 -> -9.4 @155.530 -> -25.0 @155.540 - a cymbal crash exactly on the line; the SUB arrives 26 ms later: <150 Hz 20 ms RMS -27.3 dBFS @155.550 -> -9.8 @155.560 -> -7.4 @155.570 -> -5.9 @155.590; 2 s RMS step +10.77 dB at 154.950 s - the LARGEST positive RMS step in the file; 2 s low step +32.48 dB at 155.400 s; mel-novelty peak 0.649 at 155.500 s; per-section low 20-120 Hz (STFT ref) 33.7 dB (kill) -> 52.9 (reprise); 3 bars of full power (bars 93-95), then the final void. songbrain does not list this at all |
| **160.6100** | 381 | 96 | +9.2 | `final_void` | fill | high | ±30 ms | bar 96 downbeat +12 ms. Measured on the HIGH band: >6 kHz 4 ms RMS -18.9 dBFS @160.600 -> -38.2 @160.610 -> -51.9 @160.620 -> -66.6 @160.650 -> -78.6 @160.700. -60 dB in 100 ms; 300-4000 Hz -16.1 -> -26.8 -> -30.7 -> -57.2 dBFS over the same 100 ms; the sub tail rings on to 160.750 s and is then gone; 2 s low step -25.81 dB and 2 s RMS step -7.36 dB at 160.200-160.300 s; mel-novelty peak 0.744 at 160.600 s; ONE BAR of engineered void before the final drop: <150 Hz median -44.8 dBFS over 160.85-162.29 s |
| **160.7748** | 381 | 96 | +174.0 | `void_gap` | fill | high | ±10 ms | THE ONLY NEAR-SILENCE BETWEEN 13.6 s AND 188.5 s. Broadband 20 ms RMS stays below -35 dBFS from 160.7748 to 160.8203 s (46 ms) with a floor of -54.9 dBFS; two shorter dips follow inside the same void: 160.9827-160.9929 (10 ms, -37.4 dBFS) and 161.3566-161.3935 (37 ms, -44.8 dBFS). An exhaustive search of 13.6-188.5 s finds no other window below -35 dBFS; bar 96.103 - deliberately NOT snapped; this is an edit inside the void, not a grid event |
| **160.8500** | 382 | 96 | +249.2 | `vocal_in_void` | speech_start | high | ±60 ms | vocals stem gated 160.850-162.150 s, peak 48.7 dB, dominance 0.0 dB - a 1.30 s vocal alone in the void; it ENDS 141 ms before DROP 3 (bar 96.917 against bar 97.000) |
| **162.2910** | 385 | 97 | +0.1 | `drop3` | drop | high | ±15 ms | FULL SCALE EXACTLY ON BAR 97 (-0.5 ms), out of a one-bar void. RAW WAVEFORM: \|y\| per 1 ms runs 0.36-0.92 through 162.283-162.290 and then hits 1.0000 at 162.29095 s and again at 162.2919 / 162.2959 / 162.2969 / 162.3009 / 162.3019 / 162.3039 s; broadband 20 ms RMS -14.2 dBFS -> -2.8; the <150 Hz 50 % crossing is at 162.3233 (+32 ms, the standard sub lag); low 20-120 Hz fine curve (hop 1.45 ms, STFT ref) 12.4 dB @162.306 -> 33.9 @162.316 -> 45.5 @162.326 -> 49.5 @162.347; 2 s low step +29.26 dB and 2 s RMS step +9.73 dB at 162.350 s; DROP 3 is the highest-energy SECTION in the track (2 s RMS 0.5050 against 0.5036 for drop 2 and 0.4563 for drop 2b) but NOT the loudest instant: the master is limited to a near-flat short-term ceiling and the global maximum 20 ms RMS is -1.27 dBFS at 23.72 s, inside hook A. Peak 20 ms RMS in the first 300 ms of each impact: drop 1 -1.55, drop 2b -2.52, dro... |
| **172.4322** | 409 | 103 | +0.4 | `drop3_fill_b103` | fill | high | ±30 ms | bar 103 downbeat +0.5 ms; 2 s low step +11.61 dB at 172.700 s after -12.80 dB at 171.450 s |
| **175.8122** | 417 | 105 | +0.2 | `drop3_fill_b105` | fill | high | ±30 ms | bar 105 downbeat +0.2 ms; 2 s RMS step +3.00 dB at 176.300 s; per-bar low 20-120 Hz (STFT ref) 46.8 (bar 104) -> 56.1 (bar 105) |
| **185.9541** | 441 | 111 | +1.2 | `drop3_fill_b111` | fill | high | ±30 ms | bar 111 downbeat +1.2 ms; <150 Hz 20 ms RMS -16.0 dBFS @185.80 -> -3.5 @185.99; 2 s low step +11.56 dB at 186.250 s; the last full-band re-entry of the track |
| **188.1500** | 446 | 112 | +507.0 | `outro_vocal` | speech_start | high | ±60 ms | vocals stem gated 188.150-194.900 s - 6.75 s, the second-longest vocal in the track, with a 650 ms breath at 191.65-192.30 s; peak 47.8 dB, dominance -0.0 dB. The tool's independent onset-derived phrase is 188.264-195.117 s; pyin on the stem over 188.1-191.75 s: f0 median 203 Hz, sd 16 Hz, 3.5-semitone spread - the same voice as the hook |
| **188.4900** | 447 | 113 | -843.2 | `outro_cut` | section | high | ±25 ms | bar 112.5 - beat 3 of bar 112, +7 ms. THE SUB IS KILLED WHILE THE TOP KEEPS PLAYING: <150 Hz 5 ms RMS -8.7 dBFS @188.480 -> -15.0 @188.490 -> -26.5 @188.500 -> -36.7 @188.530 -> -50.1 @188.600, while broadband holds -5 dB until 188.550 and 300-4000 Hz does not move until 188.55; 2 s low step -40.92 dB and 2 s RMS step -7.53 dB at 188.550-188.650 s (largest negative low-band step in the file); mel-novelty peak 0.473 at 188.550 s; mirrors DROP 2: the track's two half-bar events are its entry (bar 26.5) and its exit (bar 112.5) |
| **189.3328** | 449 | 113 | -0.4 | `last_hit` | fill | high | ±25 ms | bar 113 downbeat -0.4 ms - ONE more full-scale hit after the sub kill: <150 Hz 20 ms RMS -20.3 dBFS -> -4.1; low 20-120 Hz (STFT ref) 2.5 dB @189.20 -> 60.2 @189.40; nothing below 150 Hz survives it: <150 Hz median -61.9 dBFS over 189.700-196.108 s |
| **191.0280** | 453 | 114 | +4.7 | `tail_start` | outro | low | ±300 ms | bar 114. No edge - a decay. Broadband 20 ms RMS -20 dBFS at 191.0 s, -27 at 193.2 s, -30 at 195.4 s; per-bar RMS -14.6 (bar 113) -> -20.0 (114) -> -25.9 (115) -> -29.3 (116); the voice keeps going to 195.150 s over the decay. LOW confidence; the boundary is set by the bar grid |
| **196.1076** | 465 | 117 | +13.9 | `file_end` | outro | high | ±15 ms | last sample with \|y\|>3e-4 at 196.1076 s; broadband 20 ms RMS -28.8 dBFS at 196.050 s -> -67.3 at 196.100 s - a hard edit, not a fade; BAR 117 of the locked grid is 196.0937 s. The file starts on bar 1 and ends on bar 117: the track is EXACTLY 116 bars long, and both edits land within 14 ms of a bar line; file length 196.1157 s (8 648 704 frames at 44 100 Hz) |

**Drop precision statement.** All five impacts are declared at ±15–25 ms because all five were
timed on the **raw waveform**: drop 1 goes to full scale at 13.5579 s and stays there, drop 2's
|y| per 1 ms window steps 0.34–0.53 → 0.9587 → 1.0000 across 6 ms at 43.1509–43.1579 s, and
drop 3 hits full scale at 162.29095 s. No swell in this track needed a ±100 ms declaration the
way Angst's drop 1 did. The two `low`-confidence landmarks (`breakdown_floor`, `tail_start`) are
gradual and say so — ±300 ms, boundary set by the bar grid.

---

## 4. Fingerprint landmarks (position-refinement locks)

Eight spectrally unambiguous instants covering 0.04 s → 188.5 s — the head, all three drops, the
mid-song void, the mid-song filter kill, and the exit.

**[Added 2026-08-21 for room lock]** Three more, promoted from the verified `lead` onset lane with their own
measured spectral evidence, because the eight above leave a 13.5 s hole at the head that a
speaker->room->mic chain cannot see through: the intro's top five analyzer bands sit UNDER a
25 dB-SNR room's own noise floor (8 of 16 bands over 6 dB band SNR at 5.113 s, 11 at 11.8835, 15 at
13.1483, 16 at 13.5587). Measured with `logs/gate/gate8_harness/anchor_room_bench.py` on four
independent room realisations; the confirm bar is the anchor's own source rival + 0.06, clamped into
[0.62, 0.90].

| t (s) | why it is unique |
|---|---|
| **0.0374** | TRACK START ON THE DOWNBEAT. 33.9 ms of exact digital silence (first non-zero sample 0.0339 s), then a full-band stab with no low end at all: broadband 2 ms RMS -24.0 -> -11.2 dBFS across 0.020-0.055 s while <150 Hz stays under -60 dBFS. The only place in the file where a loud broadband onset carries zero sub. |
| **9.3344** | INTRO STAB ON BAR 6 BEAT 3 — the earliest instant a microphone chain can still identify. **[Added 2026-08-21 for room lock]**; verified `lead` lane onset (step 88, agree 3/3 M1+M2+M3, conf HIGH, z 10.22, db 40.8, step_db +9.5, +1.2 ms off the 1/12 subdivision). Broadband 20 ms RMS -19.2 -> -12.7 dBFS across the attack; over the 190 ms either side 300-3500 Hz -48.9 -> -41.4 dBFS (+7.5 dB) and 8-16 kHz -101.9 -> -84.6 (+17.2 dB), while <150 Hz stays at -76 dBFS. Room-chain confirm 0.700 / 0.742 / 0.747 / 0.745 against a 0.620 bar (source rival 0.447); clean 0.984. |
| **10.1907** | INTRO STAB ON BAR 7, 0.856 s later. **[Added 2026-08-21 for room lock]**; verified `lead` lane onset (step 96, agree 2/3 M2+M3, conf MED, z 4.92, db 38.8, step_db +7.9, +12.5 ms off the downbeat). Broadband -19.4 -> -15.6 dBFS; <150 Hz +7.4 dB and 8-16 kHz -93.4 -> -79.5 (+13.9 dB); 10 of 16 analyzer bands clear 6 dB band SNR through the room chain. Room-chain confirm 0.723 / 0.752 / 0.624 / 0.809 against 0.620 (rival 0.558); clean 0.989. |
| **13.1483** | VOID-1 STAB, 410 ms BEFORE THE FIRST SLAM. **[Added 2026-08-21 for room lock]**; verified `lead` lane onset (step 124, agree 2/3 M1+M3, conf MED, z 6.90, db 38.0, step_db +2.2). The riser has filled the spectrum: 15 of 16 analyzer bands clear 6 dB band SNR through the room chain. The most room-robust instant in the first 13.5 s — confirm 0.908 / 0.884 / 0.861 / 0.881 against a 0.672 bar (rival 0.612, well under the 0.84 ambiguity flag); clean 0.982. |
| **13.5587** | FIRST SUB IN THE TRACK. <150 Hz 20 ms RMS has a median of -64.5 dBFS (max -30.4) across the whole 0.05-13.55 s intro and a median of -10.8 dBFS immediately after. The transition happens inside 20 ms (broadband 2 ms RMS -15.1 -> -1.0 dBFS) and the raw waveform goes to full scale at 13.5579 s and stays there. A +54 dB low-band regime change with 13.5 s of nothing before it occurs exactly once. |
| **43.1556** | HALF-BAR DROP OUT OF A 1.5-BAR SUB VOID. Preceded by <150 Hz at a -54.6 dBFS median for 2.26 s, then \|y\| per 1 ms goes 0.34-0.53 -> 0.9587 -> 1.0000 inside 6 ms. It is the ONLY major impact in the track that is not on a bar line - it sits on beat 3 of bar 26 - and the void-then-half-bar-slam pair happens nowhere else. |
| **84.5441** | 145 ms TOTAL SUB VOID INTO A SLAM. <150 Hz 20 ms RMS reads -38.2 dBFS at 84.400, -65.6 at 84.500 and -66.6 at 84.520 - the deepest low-band floor anywhere between 13.6 s and 188.5 s - and 40 ms later the same measure is at -5.5 dBFS. A -66 dB notch exactly 145 ms wide immediately before a full-scale hit is unique in the file. |
| **152.1500** | LOW-PASS SLAM, mel-novelty GLOBAL MAXIMUM 1.000. 300-4000 Hz falls -16.3 -> -27.9 dBFS and >6 kHz -23.9 -> -33.1 dBFS inside 20 ms WHILE <150 Hz RISES -13.0 -> -6.6 dBFS. Everywhere else in the track the bands move together; this is the only instant where the top collapses and the bottom gains at the same time. |
| **160.7748** | THE ONLY NEAR-SILENCE BETWEEN 13.6 s AND 188.5 s. Broadband 20 ms RMS stays below -35 dBFS for 46 ms (160.7748-160.8203) with a floor of -54.9 dBFS. An exhaustive search of 13.6-188.5 s returns exactly three windows below -35 dBFS and all three are inside this one bar of void (the others are 10 ms at 160.98 and 37 ms at 161.36). |
| **162.2910** | FULL SCALE EXACTLY ON BAR 97. The raw waveform reaches full scale at 162.29095 s at the end of a one-bar void whose <150 Hz median is -44.8 dBFS; broadband 20 ms RMS -14.2 -> -2.8 dBFS. Void-into-full-scale on a bar line with a 1.30 s solo vocal ending 141 ms earlier is a combination that occurs once. |
| **188.4900** | SUB KILL WHILE THE TOP PLAYS ON, at bar 112.5. <150 Hz 5 ms RMS -8.7 -> -15.0 -> -26.5 -> -36.7 dBFS across 50 ms while broadband holds -5 dB for another 60 ms and 300-4000 Hz does not move until 188.55. The 2 s low-band step is -40.92 dB, the largest negative low-band step in the file. Followed 843 ms later by one isolated full-scale hit on bar 113. |

---

## 5. Web cross-check and reconciliation

1. The track is credited GRiZ x Levity - 'Pop Off', Ultra Records, released 2026-02-11 (edm.com, relentlessbeats.com, and the official visualizer on YouTube). The local file is named 'Levity - Pop Off.wav' and carries no metadata beyond an ISFT=Lavf61.1.100 LIST chunk, so the GRiZ credit comes from the web, not from the file.

2. Published tempo/key: 142 BPM, E minor (the same figures are given for the 'Pop Off Extended Mix'). MEASURED: 141.9998 +- 0.0004 BPM by structural regression, 142.000 by envelope comb, 141.9994 by madmom regression. Key corroborated independently in-file: pyin puts the intro synth fundamental at 164-165 Hz (E3 = 164.81) with harmonics at 330/495/660/990/1320/1485 Hz, and the drop bass fundamental at 40-41 Hz (E1 = 41.20). AGREES on both fields.

3. edm.com: 'opens with a sharp hip-hop cadence underscored by stabbing low-end growls before escalating into a vibrant, tension-packed buildup. When the drop hits, it swings wide with funk-laced bass and colorful grooves.' MEASURED: the vocal cadence starts at 12.750 s and the 'stabbing low-end growls' start at 13.5587 s (drop 1). PARTIAL DISAGREEMENT: the first 13.56 s carry NO low end at all (<150 Hz median -64.5 dBFS) - what the copy calls the opening is bars 9-24, not bars 1-8.

4. relentlessbeats.com: 'opens with a rhythmic flow over low to the floor bass before throwing listeners into a hard-hitting drop'. Same partial disagreement about where the bass starts; the 'hard-hitting drop' is DROP 2 at 43.1556 s.

5. songbpm.com/@levity and songbpm.com/@griz do not list this track (both artist pages paginate and neither reachable page includes it), so no independent time-signature statement was obtainable. The 4/4 reading rests on madmom (100.0 % of its downbeats on the 4-beat bar grid vs 33.6 % on a 3-beat grid) and on autocorrelation, not on the web.

6. NO timestamped cue sheet, tracklist breakdown or timestamped comment thread was reachable for this track. Every time in this file was measured from the audio.

7. songbrain batch artifact (training_data/session_20260818_221233_auto-levity-pop-off) - HYPOTHESIS, TESTED, LARGELY REJECTED. Its BPM 143.55 is 1.55 BPM fast (it self-reports grid.disputed=true, bpm_octave_confidence=0.378); at 143.55 the grid slips a full beat by 38.7 s and 5.07 beats by the end of the track. Of its 6 drops: 13.5605 s is right (+2 ms); 43.9786 s is WRONG by +823 ms - it snapped DROP 2 up to the next downbeat, bar 27, instead of the measured bar 26.5; 162.2843 s is right (-7 ms); 64.2612 s and 101.4364 s are 2-bar kill-and-return FILLS inside a drop, not drops (2 s RMS steps +1.15 and +2.93 dB against +7.43 / +7.83 / +9.78 dB at the three real drops); 179.1884 s is nothing at all (2 s RMS step +0.83 dB). It MISSED drop 2b at 84.5441 s and the reprise slam at 155.5304 s, which carries the largest positive RMS step in the whole file (+10.77 dB). Its 6 segments also put the breakdown boundary 1.71 s (one bar) late at 113.30 s and give the final drop as 155.53-191.03, fusing the reprise, the void and the drop into one block.


**Disagreements.** Two, both minor and both stated above: the press copy puts "low-end growls"
and "low to the floor bass" in the *opening*, and the first 13.56 s have no low end at all
(< 150 Hz median −64.5 dBFS); and no reachable source states a time signature, so 4/4 is
measured rather than corroborated. Nothing contradicts the measured 142.000 BPM or the E-minor key.

---

## 6. The songbrain artifact — hypothesis, tested

`training_data/session_20260818_221233_auto-levity-pop-off/songbrain.json` was read **first**, as
a hypothesis, and then tested item by item against the audio.

| its claim | this analysis | verdict |
|---|---|---|
| `bpm.global = 143.55`, `bpm.variable = false` | 141.9998 ± 0.0004 | **WRONG by 1.55 BPM.** At 143.55 the grid slips a full beat by 38.7 s and 5.07 beats by the end. The artifact flags itself: `grid.disputed = true`, `grid.bpm_octave_confidence = 0.378`, `grid.octave_ratio = 1.0504` |
| `grid.beats_per_bar = 4`, 464 beats, 116 downbeats | 4/4, 464 beats, 116 bars | **agrees** — and its *counts* are exactly right even though its tempo is not |
| drop `13.5605` | 13.5587 | agrees, +1.8 ms |
| drop `43.9786` | **43.1556** | **WRONG by +823 ms.** It snapped drop 2 up to bar 27 instead of the measured bar 26.5. This is the single most damaging error in the artifact |
| drop `64.2612` | a 2-bar kill-and-return **fill** at bar 39 | **not a drop.** 2 s RMS step +1.15 dB against +7.43 / +7.83 / +9.78 dB at the three real drops |
| drop `101.4364` | a 2-bar kill-and-return **fill** at bar 61 | **not a drop.** 2 s RMS step +2.93 dB |
| drop `162.2843` | 162.2910 | agrees, −6.7 ms |
| drop `179.1884`, confidence "medium" | nothing | **not an event.** 2 s RMS step +0.83 dB; bar 107 there is an ordinary 2-bar fill |
| — | drop 2b at **84.5441** | **MISSED** (2 s low-band step +27.8 dB) |
| — | reprise slam at **155.5304** | **MISSED** — and it carries the **largest positive RMS step in the whole file, +10.77 dB** |
| segment `113.30` = breakdown start | 111.593 | 1.71 s (one bar) late |
| segment `155.53–191.03` = "drop" | reprise 155.53–160.61, void 160.61–162.29, drop 3 162.29–188.49 | fuses three sections into one block |
| `vibe.vocal_available = false`, `vocal_frac = null` | the vocal is dominant for **83.6 s, 43 % of the track**, 32 phrases | **wrong**, and materially so for a vocal-led track |

Score: **2 of 6 drops right, 2 invented, 2 real drops missed, the tempo wrong, the vocal
declared absent.** Nothing from it was carried into the timeline.

The requirement that every landmark be established by ≥ 2 agreeing methods was met as follows:

- **Grid:** envelope comb + madmom regression + structural regression + autocorrelation/meter
  test + mel self-similarity + the file's own head/tail edits + web BPM — seven.
- **Drops / kills / voids:** raw-waveform |y| **and** 2 ms broadband RMS **and** < 150 Hz
  zero-phase RMS **and** 2 s band/RMS step detection **and** mel-checkerboard novelty **and**
  phrase-grid position. Every `high` landmark carries at least three; they are listed per
  landmark in §3.
- **Speech:** demucs vocals-stem 300–3500 Hz gate with a mix-relative dominance floor **and**
  pyin f0 tracking (which is what separated the E3 synth intro and the G4 vocal pad from the
  actual rap) **and**, independently, the onset-derived vocal lane of `tools/transcribe_lanes.py`
  — §7.
- Landmarks where only one method fired, or where two disagreed, are labelled **low** confidence
  with the disagreement stated (`breakdown_floor`, `tail_start`).

---

## 7. The lane annex — an independent second pass over the same audio

`tools/transcribe_lanes.py --song popoff` was run against this timeline. It re-detects every
onset from scratch with three detectors (band superflux on the raw mix, band superflux on the
htdemucs stem, madmom's `CNNOnsetProcessor` on the stem) and publishes an onset only when ≥ 2 of
the 3 agree inside 40 ms. It then **cross-checks itself against this annex** — 29 checks, all
passing.

**1 788 published onsets over 116 bars**, none of them a single detector's word (`low` = 0 in
every lane). 1 787 of them fall inside the section map; the odd one out is the lead lane's very
first onset at **0.0348 s**, 2.6 ms *before* `downbeat0`, which is an independent corroboration
of the head edit landing on bar 1 (the annex puts `track_start` at 0.0374 s ±10 ms).

| lane | published | 3/3 high | 2/3 med | mean agree | 3/3 % | median inter-method spread | median &#124;res&#124; vs 1/16 | off the 1/16 step | truly off-grid | rejected |
|---|---|---|---|---|---|---|---|---|---|---|
| **kick** | 251 | 169 | 82 | 2.67 | 67.3 | 20.3 ms | 13.3 ms | 26 (10.4 %) | 9 (3.6 %) | 435 |
| **snare** | 526 | 166 | 360 | 2.32 | 31.6 | 2.9 ms | 5.4 ms | 29 (5.5 %) | 1 (0.2 %) | 261 |
| **wub** | 407 | 159 | 248 | 2.39 | 39.1 | 12.0 ms | 13.5 ms | 112 (27.5 %) | 9 (2.2 %) | 466 |
| **vocal** | 219 | 124 | 95 | 2.57 | 56.6 | 4.9 ms | 9.9 ms | 50 (22.8 %) | 4 (1.8 %) | 109 |
| **lead** | 385 | 231 | 154 | 2.60 | 60.0 | 4.2 ms | 4.4 ms | 46 (11.9 %) | 7 (1.8 %) | 375 |

| section | bars | kick/bar | snare/bar | wub/bar | vocal/bar | lead/bar | onsets |
|---|---|---|---|---|---|---|---|
| intro | 8.0 | 0.12 | 0.12 | 0.12 | 0.50 | 2.00 | 23 |
| hookA | 16.0 | 3.06 | 6.19 | 7.12 | 4.81 | 5.38 | 425 |
| starve | 1.5 | 0.66 | 3.31 | 0.66 | 0.66 | 5.96 | 17 |
| drop2 | 16.5 | 1.88 | 5.88 | 4.18 | 1.21 | 3.15 | 269 |
| mid_break | 8.0 | 5.50 | 7.87 | 1.75 | 2.75 | 4.12 | 176 |
| drop2b | 16.0 | 1.19 | 4.44 | 3.56 | 1.81 | 3.69 | 235 |
| breakdown | 8.0 | 0.00 | 0.00 | 1.25 | 1.00 | 0.75 | 24 |
| build1 | 8.0 | 1.75 | 4.75 | 0.63 | 0.50 | 2.00 | 77 |
| build2 | 8.0 | 4.75 | 10.50 | 6.75 | 1.25 | 3.63 | 215 |
| kill | 2.0 | 0.50 | 0.50 | 0.50 | 2.50 | 0.50 | 9 |
| reprise | 3.0 | 7.67 | 3.67 | 4.67 | 0.00 | 1.67 | 53 |
| void | 1.0 | 1.00 | 2.00 | 0.00 | 5.00 | 2.00 | 10 |
| drop3 | 15.5 | 1.81 | 3.42 | 4.32 | 1.16 | 4.13 | 230 |
| outro | 1.5 | 0.67 | 0.67 | 0.00 | 4.67 | 2.67 | 13 |
| tail | 3.0 | 0.00 | 0.00 | 0.00 | 3.00 | 0.67 | 11 |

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
| drop 1 - first sub in the track (13.559 s) is the largest kick+wub agreement in the file, measured as the annex measures it (2 s step) | PASS | 2 s STEP (the annex's own scale): rank 1 of 145 pairs, top 5 [(128.5, 13.546), (118.7, 14.179), (105.4, 162.305), (103.6, 155.548), (97.3, 131.855)] \|\| 500 ms step: rank 6, top 5 [(138.3, 155.548), (133.1, 172.42), (131.3, 185.94), (127.7, 64.25), (126.6, 20.309)] \|\| absolute PEAK: rank 140, top 5 [(105.6, 62.137), (105.5, 66.374), (105.4, 89.182), (105.1, 102.702), (103.5, 56.221)] |
| every verified speech landmark is covered by a measured vocal-dominant phrase | PASS | all 52 covered by 30 phrases (87.3 s of vocal-dominant audio) |
| measured phrase edges land on the annex's speech_start / speech_end landmarks | PASS | worst edge error 1.211 s; [('speech_start', 12.75, 0.084), ('speech_end', 28.1, 0.001), ('speech_start', 32.75, 0.065), ('speech_end', 40.5, 0.478), ('speech_start', 43.2, 0.069), ('speech_end', 43.75, 0.101), ('speech_start', 50.05, 0.052), ('speech_end', 50.95, 0.011), ('speech_start', 52.15, 1.211), ('speech_end', 57.3, 0.045), ('speech_start', 58.85, 0.018), ('speech_end', 59.35, 0.041), ('spe |
| kick lane's busiest drop slots are the beats | PASS | modal slot 0; top 4 slots [0, 12, 4, 6]; on-beat share 72 % |
| snare lane's busiest drop slots are the beats | PASS | modal slot 8; top 4 slots [8, 0, 12, 4]; on-beat share 55 % |

Reproduce:

```
.venv\Scripts\python.exe tools\transcribe_lanes.py --song popoff
```

Artefacts: the annex (`docs/shows/levity_pop_off_timeline.json` → `"lanes"`, additive — every
pre-existing key is byte-identical), the lane sheet
(`docs/shows/levity_pop_off_lanes.md`, 16-step strings, bar by bar),
the audition proof (`logs/gate/lanes_popoff_click.wav`, 196.1157 s, song at −12 dB plus one click
per onset per lane and a bar-line reference) and the machine-readable metrics
(`logs/gate/lanes_popoff_metrics.json`).

---

## 8. Reproduction

```
# madmom (sidecar) — beats and downbeats
.venv-mm/Scripts/python.exe songbrain/madmom_worker.py jobs.json
#   jobs.json = [{"audio": ".../Levity - Pop Off.wav", "out": ".../mm_popoff.json"}]
#   NOTE: write the JSON with forward slashes — backslash paths are invalid JSON escapes.

# beat_this (corroborating tracker)
.venv/Scripts/python.exe -c "from beat_this.inference import Audio2Beats; ..."   # dbn=False

# stems
.venv/Scripts/python.exe -> demucs htdemucs, 4 stems, CPU, 77 s
#   cached at logs/cache/stems/popoff/{drums,bass,vocals,other}.npy

# features / grid / structure / landmarks   (scratchpad scripts)
feat.py  grid.py  grid2.py  meter.py  meter2.py  phase.py  phase2.py  bars.py  bars1.py
sections.py  edges.py  zoom.py  z2.py  raw.py  samp.py  onset.py  lm2.py  lm3.py
lag.py  lag2.py  offgrid.py  groove.py  fit.py  phrase.py  speech.py  vox.py  vcheck.py
introspec.py  acap.py  xcheck.py  bt.py  final.py  emit.py

# lanes
.venv/Scripts/python.exe tools/transcribe_lanes.py --song popoff
```
