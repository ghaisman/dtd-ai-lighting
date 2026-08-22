# Levity — Postman — deep verified timeline (evidence report)

**Audio** `music/Levity - Postman.wav` — 48 000 Hz, stereo, 16-bit PCM, 9 186 208
frames = **191.37933 s**, md5 `c47a83c4b8b4b592b85436e3b8bf9803`. All analysis
below is on a 44 100 Hz `soxr_hq` mono resample, matching the other two annexes
and `tools/transcribe_lanes.py`.

**Annex** `docs/shows/levity_postman_timeline.json` — 44 landmarks, 22
fingerprint anchors, 13 sections, plus the `lanes` block written by
`tools/transcribe_lanes.py --song postman`.

**Written** 2026-08-22. Everything here is measured in this repository. No
source anywhere publishes a section map, a bar count or a drop timestamp for
this track; the only external numbers used are BPM, key, duration, credits and
release, and one of them is wrong (§6).

---

## 0. The four things a show designer must not get wrong on this track

1. **BOTH DROPS LAND ON BEAT 4, ONE BEAT AHEAD OF THEIR BAR LINE.**
   DROP 1 is `27.1029` (bar 16 beat 4, −2.9 ms) and its downbeat is `27.5196`.
   DROP 2 is `108.2076` (bar 65 beat 4, −1.4 ms) and its downbeat is `108.6229`.
   A slam authored to a bar line fires **413.8 ms late** on the biggest moment
   of the show. This is not sloppy playing: it is a programmed edit, and the
   eight instants of its family fit a straight line with a residual RMS of
   **0.46 ms**.

2. **THE DOWNBEAT IS NOT WHERE THE BIG HITS ARE.** `downbeat0_s = 1.036872`.
   The naive reading — put bar lines on the big sub returns — is wrong by one
   beat, and five independent methods say so (§1.5). The decisive one is the
   drum kit: the verse carries exactly one drum hit per bar, a clap, and it is
   on **beat 3**. Kick on 1, snare on 3, at a felt 72.5 BPM. songbpm publishes
   the same reading from the other side by quoting the half-time tempo as
   73 BPM.

3. **THE SUB IS GATED ON A FOUR-BAR CYCLE, IN TWO FORMS.** Short form: out at
   beat 3 + 1/16, back on **beat 4** of the same bar (0.349 s) — bars 23, 27,
   31, 71, 75, 87, 91. Long form: out at beat 3 + 1/16, straight through beat 4,
   back on **beat 1** of the next bar (0.76–0.78 s) — bars 33, 41, 49, 83, 97,
   105, 109. The short form is a groove device inside a section; the long form
   is how every phrase turnover is marked. The two big holes — the five-beat
   VOID at bar 64–65 and the one-bar KILL at bar 81 — are the same device
   stretched.

4. **THE INTRO HAS NO SUB FOR 14.3 s — AND IS STILL EASY TO LOCK.** `<150 Hz`
   20 ms RMS median is **−39.7 dBFS** across 0.00–14.27 s against −10.5 in
   drop 1. That was the Pop Off failure mode, and it does **not** repeat here:
   the intro carries a sung melody and a light kit at 300–3500 Hz 45–48 dB, and
   **every** candidate anchor from 1.0 s onward confirms through the gate-4/5
   room chain. The predicted arm time on both clean and degraded audio is
   **1.634 s**, on the bar-1 stab at 1.0739 (§4).

---

## 1. Beat grid

```
bpm.value          145.000
fitted_bpm         145.00034      (SE 0.00064)
uncertainty_bpm    0.005          (published conservatively)
constant           true
beats_per_bar      4
beat_period_s      0.41379213
bar_s              1.65516850
downbeat0_s        1.036872       bar N downbeat = 1.036872 + (N-1)*1.65516850
phrase_bars        8
duration_s         191.3793333
```

### 1.1 Three independent tempo measurements

| # | method | result | spread / residual |
|---|---|---|---|
| 1 | **envelope comb** on a superflux onset envelope of the RAW MIX (hop 128 = 344.53 fps), 60–200 BPM at 0.05 then 0.005 BPM, phase at 1 ms | **145.000** BPM (peak/mean 4.84; the 72.50 sub-octave reads 4.91) | five windows: 20–180 s → 145.000, 28–60 → 145.000, 60–108 → 145.015, 108–162 → 145.005, 160–190 → 145.020. **Spread 0.020 BPM** |
| 2 | **madmom** `DBNDownBeatTracking` in the `.venv-mm` sidecar, fps 100, `beats_per_bar=[4]` | at the repo's stock 70–200 BPM it locks the **half-time** octave: 227 beats, 0.8275893 s/beat = **72.4997** BPM = 145.0/2 to 0.0006 BPM. Re-run at 130–170 BPM: 454 beats, 0.413791 s/beat = **145.0007** BPM | resid RMS 11.7 ms; **98.9 %** of 458 grid beats covered within 50 ms, median error **+0.6 ms**, MAD 5.2 ms |
| 3 | **structural regression** over 8 sub-gate edges timed on the RAW WAVEFORM (`<150 Hz` zero-phase Butterworth 20 ms RMS half-rise + 2 ms broadband RMS): 38.6911 / 45.3130 / 51.9330 / 108.2081 / 118.1405 / 124.7605 / 144.6233 / 151.2433, spanning **112.55 s** | `t = 108.20903 + (b−65)·1.6551685` → **145.00034 ± 0.00064** BPM | residual RMS **0.46 ms**, max **0.93 ms** |

The songbrain artifact's **143.55** scores **0.424** on the same comb against
145.000's **2.142**; **142.000** (the Pop Off tempo) scores **0.437**. Neither
has any support at all.

### 1.2 Constancy

Residuals of the eight-impact fit, in time order:
`+0.15 / +0.37 / −0.30 / −0.93 / +0.46 / −0.21 / +0.57 / −0.11 ms` — no trend
over a 112.6 s baseline, which bounds any drift well under ±0.002 BPM.
Published conservatively as ±0.005. The three methods disagree by less than
0.001 BPM over the whole file.

### 1.3 Phase, part 1 — the beat lattice is not in dispute

At a fixed 145.000 BPM the eight structural impacts imply a beat phase (mod the
bar) of `0.6231 / 0.6233 / 0.6227 / 0.6219 / 0.6233 / 0.6226 / 0.6233 /
0.6226 s` — **sd 0.5 ms**. madmom's 454 beats sit at a median **+0.6 ms**
against that lattice (MAD 5.2 ms); beat_this final0 at **+19.2 ms** (MAD 9.0 ms,
64 % coverage — it drops a third of the beats and carries a systematic lag, so
it corroborates the phase and not the beat times).

### 1.4 Phase, part 2 — WHICH beat is the one

**This is the one number on this track that took work, and it is published
against the naive reading of the structural impacts.** Those eight sub-gate
edges and both drops land on a lattice whose obvious reading makes them
downbeats. That reading is wrong. Five independent methods put the downbeat one
beat later:

| method | result |
|---|---|
| **madmom DBN** (130–170 BPM) | **113 of 113** downbeats on the published phase |
| **beat_this final0** | **88 of 98** downbeats on the published phase |
| **chroma-CQT change per beat** (beat-synchronous, cosine) | mean change by phase `0.052 / 0.110 / 0.043 / 0.054` — argmax on the published downbeat; **33 of the top 60** changes there |
| **30–200 Hz bass-spectrum change per beat** | `0.120 / 0.286 / 0.032 / 0.196` — argmax on the published downbeat in **every** section tested separately (15–55, 55–106, 109–145, 145–186 s) |
| **the drum kit** (htdemucs drums stem, per-16th band peaks) | see below — decisive |

**The drum-kit argument.** Averaging drums-stem per-step band peaks over a
32-step (two-bar) frame across drop 2 gives low-dominant events (30–110 Hz) at
**+40.1** and **+47.5 dB** and mid/high-dominant events (200–900 Hz +
2–8 kHz) at **+47.0** and **+47.5 dB**. Read against the published downbeat that
is `KICK-1 / CLAP-3 / KICK-4 / CLAP-7` over eight beats — the half-time
backbeat. Every other phase puts the clap on beat 4 or the kick on beat 2.

**The verse settles it on its own.** Over bars 9–15 the drums stem carries
**exactly one event per bar**: 200–900 Hz **+18.8 dB** and 2–8 kHz **+27.8 dB**
over a −7 dB floor. Its measured position across seven bars is
`0.742 / 0.730 / 0.733 / 0.746 / 0.733 / 0.747 / 0.740` of a bar — **beat 2.96
± 0.01**, i.e. beat 3 with the superflux attack-rise convention's own ~19 ms
lead. A lone backbeat clap on beat 3 over a kick on beat 1 is what this genre
is built on, and it is what songbpm's "half-time 73 BPM" says.

Then the lanes confirmed it from a third direction (§7): at DROP 1 the sub
anticipates on bar 16 beat 4 (`wub 27.0919`) while the **kick lands on bar 17's
downbeat** (`kick 27.5127`, step_db +81.5) — 410 ms apart. A kick carrying one
of the two largest steps in the file, landing exactly on a bar line.

### 1.5 Phase, part 3 — what that means for the show

The track **anticipates**. Its structural low-end events split into two clean
families, both on the grid:

| family | lands on | measured offset | instants |
|---|---|---|---|
| short-gate returns + both drops | **beat 4** | within **1.4 ms** over 8 measurements (broadband edge) | 27.1029, 38.6911, 45.3115, 51.9070, 108.2076, 118.1390, 124.7595, 134.6615, 144.6133, 151.2423 |
| long-gate returns (phrase turnovers) | **beat 1** | +7.6 to +18.5 ms | 54.0013, 67.2422, 80.4926, 136.7602, 159.9325, 173.1729, 179.7939 |

Two returns are genuinely off-grid and must be authored to `at.t_s` (L11):
**130.0155** (bar 78 beat 4 + 66 ms, 21.0 ms off the nearest 1/16) and
**156.5003** (bar 94 beat 4 + 64 ms, 18.9 ms off).

### 1.6 Meter, phrase clock and the two chains

madmom's 113 downbeats land within 50 ms of the 4-beat bar grid **100 %** of the
time. The repeating musical unit is **two bars**: bar 1 of the pair carries a
kick on beat 1 (20–120 Hz frame peak **+40.1 dB**), bar 2 does not (**−3.1 dB**).

Section boundaries land on bars **9 / 17 / 33 / 41 / 49 / 65 / 81 / 97 / 105 /
113** — all `1 mod 8`. The drops do not: drop 2's downbeat is bar **66** and
drop 2B's is bar **82** (`2 mod 8`), because bar 65 is spent entirely on the
void and bar 81 entirely on the kill. **Bars 66 / 82 / 98 form a second,
one-bar-late chain.** A show authored on a naive 8-bar-from-bar-1 clock places
its drop-2 statement one bar early — the same trap Pop Off's annex reported for
that track.

### 1.7 The file is not trimmed to a bar

Sample 0 is already non-zero (no digital-silence head — Pop Off had 33.9 ms of
it). The first audible attack is a **vocal pickup at 0.1974 s, on bar 0 beat 3**,
two beats before bar 1. The music stops on bar 113 (186.4184 s, per-bar
20–120 Hz mean 52.3 → 8.2 dB) and the last sample above 3e-4 is at 190.0572 s.
Bar 116 would land at 191.3839 s, 4.6 ms past the file end. `downbeat0_s` is
therefore **inside** the audio, not at its edge.

### 1.8 The sub lag — a production fact

At every impact the `<150 Hz` half-rise trails the 2 ms broadband half-rise:

| instant | sub lag |
|---|---|
| 108.2076 DROP 2 | **+9.0 ms** |
| 118.1390 / 124.7595 / 151.2423 gate returns | +12.0 / +12.5 / +12.5 ms |
| 179.7939 outro re-entry | +13.5 ms |
| 54.0013 / 67.2422 / 173.1729 phrase entries | +16.5 / +20.0 / +20.0 ms |
| 14.2731 first sub | **+54.9 ms** — the only swell in the set |

Author flashes to the **broadband** instant; the numbers in `landmarks` are the
sub edge with the broadband edge quoted in the evidence text.

---

## 2. Section map

Boundaries are the measured IMPACTS, not the bar lines they announce (the same
convention Pop Off's annex uses).

| # | section | t0 | t1 | bars | rms dB | 20–120 Hz dB | 8–16 kHz dB | sub median dBFS |
|---|---|---|---|---|---|---|---|---|
| 1 | intro (soul vocal + kit, **no sub**) | 0.0000 | 14.2731 | 8 | 47.63 | 28.54 | 27.68 | −39.7 |
| 2 | verse / groove (sub enters) | 14.2731 | 27.1029 | 8 | 48.89 | 42.06 | 29.09 | −23.1 |
| 3 | **DROP 1 / hook A** | 27.1029 | 54.0013 | 16 | 57.55 | 55.11 | 40.15 | −10.5 |
| 4 | breakdown 1 (vocal-led, top stripped) | 54.0013 | 67.2422 | 8 | 52.93 | 47.88 | 31.40 | −17.6 |
| 5 | **DROP 1B** (darker) | 67.2422 | 80.4926 | 8 | 56.72 | 53.89 | 36.20 | −12.3 |
| 6 | breakdown 2 | 80.4926 | 93.7300 | 8 | 49.72 | 43.93 | 28.27 | −22.9 |
| 7 | build (density, **no riser**) | 93.7300 | 106.1563 | 8 | 51.05 | 44.03 | 30.78 | −22.7 |
| 8 | **VOID** (5-beat sub kill) | 106.1563 | 108.2076 | 1 | 49.84 | **6.72** | 32.05 | **−65.7** |
| 9 | **DROP 2** (main) | 108.2076 | 133.4617 | 15 | 57.90 | 55.43 | 40.73 | −10.2 |
| 10 | **KILL bar** (sub out, top plays) | 133.4617 | 134.6615 | 1 | 54.53 | **23.26** | 36.76 | −46.2 |
| 11 | **DROP 2B** | 134.6615 | 159.9325 | 15 | 57.68 | 55.00 | 40.86 | −10.2 |
| 12 | outro groove (half-time, air down) | 159.9325 | 186.4184 | 16 | 55.36 | 53.66 | 35.82 | −12.2 |
| 13 | tail (release + fade) | 186.4184 | 191.3793 | 3 | 39.39 | 3.40 | 24.52 | −240.0 |

**How the sections were found.** (a) Per-bar band means on the locked grid —
the boundaries are visible as one-bar steps of 6–11 dB in the 20–120 Hz mean and
8–9 dB in the 8–16 kHz mean. (b) Beat-synchronous mel checkerboard novelty over
a cosine SSM at 16- and 32-beat kernels: peaks at **27.519** (normalised
**1.00**, the strongest boundary in the file), 55.244, 80.899, **108.209**,
161.175 and 174.416. (c) The `<150 Hz` gap table (§3.1), which locates every
kill to the millisecond.

**Two things a designer will want and which the section table alone hides:**

* **The build (bars 57–64) has no riser.** Per-bar 8–16 kHz over those eight
  bars is `28.5 / 26.6 / 28.4 / 24.9 / 28.0 / 31.0 / 31.6 / 29.3` — a lift of
  about 3 dB across the last four bars and nothing that sweeps. This track
  builds by density. An authored white-noise riser answers something the music
  does not do.
* **The "quiet" sections are not quiet in the SNARE lane.** breakdown 1 runs
  **11.13 snare onsets/bar** and the outro **10.56**, against 5.9–6.6 in the
  drops (§7.4). Snare density is *not* the energy proxy on this track; the
  20–120 Hz mean and the air band are.

---

## 3. Landmark table

44 landmarks, each with `t`, `bar`, `beat`, `kind`, `confidence`,
`precision_ms`, `grid_offset_ms` and measured `evidence`. The full text is in
the JSON; the structural spine:

| t | bar.beat | name | the number under it |
|---|---|---|---|
| 0.0000 | — | file_start | sample 0 non-zero; 2 ms RMS −51.3 dBFS at 0.010 s |
| 0.1974 | 0.3 | vocal_pickup_in | 2 ms RMS −51.3 → −24.5 → −17.7 dBFS across 0.010–0.309 s; pyin 132 voiced frames, median f0 312.5 Hz |
| 1.0739 | 1.1 | bar1_stab | `<150 Hz` +10.9 dB, mid +3.3, hi +5.2, air +4.8 |
| 4.3421 | 3.1 | intro_stab_bar3 | mid +5.4 dB with the sub FLAT (+1.5) |
| 7.6580 | 5.1 | intro_stab_bar5 | 20 ms RMS −19.0 → −12.6 dBFS; `<150 Hz` +10.8, mid +7.9 |
| 10.3706 | 6.3+47 ms | intro_fill_bar7 | 3.5–8 kHz +8.3 dB, sub FLAT |
| 12.2079 | 7.4 | intro_turn_bar8 | 150–300 Hz +8.2, mid +8.7, sub still absent |
| **14.2731** | **9.1** | **sub_entry** | `<150 Hz` +19.5 dB; ends a **14.263 s** sub void |
| 26.6840 | 16.3 | drop1_starve | sub floor −69.9 dBFS for 0.424 s |
| **27.1029** | **16.4** | **DROP 1** | `<150 Hz` −7.3 → +37.3 = **+44.6 dB**; per-bar air +10.7 dB |
| 27.5196 | 17.1 | drop1_downbeat | mel novelty **1.00**; the kick lands here |
| 38.6911 / 45.3115 / 51.9070 | 23.4 / 27.4 / 31.4 | d1_gate1–3 | +44.5 / +42.2 / +37.7 dB out of 0.349 s gates |
| 53.2490 | 32.3 | d1_exit_starve | long gate, 0.763 s, floor −50.9 dBFS |
| 54.0013 | 33.1 | breakdown1 | `<150 Hz` +26.8 dB; per-bar air −9.1 dB at bar 34 |
| 66.4790 | 40.3 | drop1b_starve | long gate, 0.773 s |
| 67.2422 | 41.1 | **DROP 1B** | `<150 Hz` +24.5, lomid +11.7, mid +5.9, air +6.1 |
| 79.7190 | 48.3 | bd2_starve | long gate, 0.758 s |
| 80.4926 | 49.1 | breakdown2 | `<150 Hz` +17.7 with hi −4.5 and air −4.6 |
| 93.7300 | 57.1 | build_start | per-bar 20–120 Hz **+9.0 dB**, the largest outside a drop |
| **106.1563** | **64.3** | **VOID** | `<150 Hz` 30.5 → −4.4 = **−34.9 dB**, the largest negative step in the file; floor −81.5 dBFS for 2.080 s; mid simultaneously **+6.2 dB** |
| **108.2076** | **65.4** | **DROP 2** | `<150 Hz` −7.1 → +47.2 = **+54.4 dB**, the largest band step in the file |
| 108.6229 | 66.1 | drop2_downbeat | the CRASH: 8–16 kHz 42.3 dB at 108.635 |
| 117.8013 / 118.1390 | 71.3 / 71.4 | d2 gate 1 | −28.7 dB out, **+44.9 dB** back |
| 124.7595 | 75.4 | d2 gate 2 | +43.7 dB |
| **130.0155** | 78.4 **+66 ms** | d2 gate 3 | **off-grid** — author to `t_s` |
| 133.4617 | 81.1 | **KILL bar** | sub cut ON the downbeat for 1.222 s; mid +5.4 and hi +7.2 across the same instant |
| 134.6615 | 81.4 | kill_return | +36.5 dB — **18 dB smaller in step terms than 108.2076** |
| 136.7602 | 83.1 | d2b_phrase_in | long gate, +35.6 dB |
| 144.6133 | 87.4 | d2b_gate2_in | +45.8 dB |
| 146.6926 | 89.1 | d2b_top_lift | hi **+10.4**, air **+13.5** dB with the sub FLAT (−1.4) |
| 151.2423 | 91.4 | d2b_gate3_in | +45.4 dB |
| **156.5003** | 94.4 **+64 ms** | d2b_gate4_in | **off-grid** — author to `t_s` |
| 159.1780 | 96.3 | outro_starve | a **double** gate: 0.309 s, one tick on beat 4, then 0.409 s |
| 159.9325 | 97.1 | **outro** | +24.8 dB; section air falls 40.9 → 35.8 dB |
| 172.4080 / 173.1729 | 104.3 / 105.1 | outro turnover | long gate 0.778 s, then +26.4 dB |
| 179.0330 / 179.7939 | 108.3 / 109.1 | last re-entry | floor **−63.7 dBFS**, then `<150 Hz` 1.8 → 48.2 = **+46.5 dB** |
| 185.3503 | 112.2+178 ms | last_hit | the final low-band event |
| 186.4184 | 113.1 | music_end | per-bar 20–120 Hz 52.3 → 8.2 dB |
| 191.3793 | — | file_end | 9 186 208 frames |

### 3.1 The `<150 Hz` gap table (the whole rhythmic argument, in one place)

Zero-phase 4th-order Butterworth, 20 ms RMS at a 5 ms hop, 65 ms median smooth,
threshold −30 dBFS, runs longer than 140 ms:

| t0 → t1 | length | floor dBFS | starts | ends |
|---|---|---|---|---|
| 0.010 → 14.273 | **14.263 s** | −63.7 | file start | bar 9 **beat 1** |
| 26.684 → 27.108 | 0.424 | −69.9 | bar 16 beat 3 | bar 16 **beat 4** (DROP 1) |
| 38.353 → 38.702 | 0.349 | −57.9 | bar 23 beat 3+ | bar 23 **beat 4** |
| 44.973 → 45.322 | 0.349 | −55.1 | bar 27 beat 3+ | bar 27 **beat 4** |
| 50.036 → 50.181 | 0.145 | −49.0 | bar 30 mid | bar 30 mid |
| 50.381 → 50.560 | 0.180 | −46.1 | bar 30 beat 4+ | bar 30 beat 4+ |
| 51.593 → 51.942 | 0.349 | −48.4 | bar 31 beat 3+ | bar 31 **beat 4** |
| 53.249 → 54.012 | **0.763** | −50.9 | bar 32 beat 3+ | bar 33 **beat 1** |
| 66.479 → 67.252 | **0.773** | −36.9 | bar 40 beat 3+ | bar 41 **beat 1** |
| 79.719 → 80.477 | **0.758** | −37.1 | bar 48 beat 3+ | bar 49 **beat 1** |
| **106.139 → 108.219** | **2.080** | **−81.5** | bar 64 **beat 3** | bar 65 **beat 4** (DROP 2) |
| 117.802 → 118.151 | 0.349 | −58.6 | bar 71 beat 3+ | bar 71 **beat 4** |
| 124.422 → 124.771 | 0.349 | −59.4 | bar 75 beat 3+ | bar 75 **beat 4** |
| 129.795 → 130.010 | 0.215 | −47.7 | bar 78 beat 4+ | **off-grid** |
| **133.477 → 134.699** | **1.222** | −53.0 | bar 81 **beat 1** | bar 81 **beat 4** |
| 136.106 → 136.250 | 0.145 | −48.8 | bar 82 mid | bar 82 mid |
| 136.455 → 136.769 | 0.314 | −48.4 | bar 82 beat 4+ | bar 83 **beat 1** |
| 144.282 → 144.631 | 0.349 | −56.3 | bar 87 beat 3+ | bar 87 **beat 4** |
| 150.902 → 151.251 | 0.349 | −58.0 | bar 91 beat 3+ | bar 91 **beat 4** |
| 156.315 → 156.494 | 0.180 | −45.9 | bar 94 beat 4+ | **off-grid** |
| 159.178 → 159.488 | 0.309 | −42.1 | bar 96 beat 3+ | bar 96 beat 3.9 |
| 159.532 → 159.942 | 0.409 | −42.8 | bar 96 beat 4 | bar 97 **beat 1** |
| 172.408 → 173.186 | **0.778** | −38.1 | bar 104 beat 3+ | bar 105 **beat 1** |
| 179.033 → 179.806 | **0.773** | −63.7 | bar 108 beat 3+ | bar 109 **beat 1** |
| 185.653 → 191.360 | 5.707 | −240.0 | bar 112 beat 3+ | file end |

Every one of these is a **void the show can end on the slam** (L8): the hole is
in the low end only, and the top plays straight through both big ones (mid
**+6.2 dB** into the void, **+5.4 dB** into the kill).

---

## 4. Fingerprint landmarks — the room ladder

**22 anchors**, every one scored through the engine's own code path
(`show.timecode.signature` / `sig_score` / `LiveBands` / `AnchorMatcher`) on the
CLEAN master and on **four** independent realisations of the gate-4/5 room
chain, using `logs/gate/gate8_harness/anchor_room_bench.py`:

```
room_postman_s20260821.wav   seed 20260821, SNR 25 dB
room_postman_s7.wav          seed 7,        SNR 25 dB
room_postman_s99.wav         seed 99,       SNR 22 dB
room_postman_s1.wav          seed 1,        SNR 25 dB
```

| t | rival | confirm bar | clean | room (4 seeds) | worst room margin |
|---|---|---|---|---|---|
| 1.0739 | 0.442 | 0.620 | 0.984 | 0.924 / 0.921 / 0.910 / 0.911 | **+0.290** |
| 4.3421 | 0.432 | 0.620 | 0.996 | 0.802 / 0.801 / 0.778 / 0.838 | +0.158 |
| 7.6580 | **0.295** | 0.620 | 0.988 | 0.827 / 0.827 / 0.799 / 0.827 | +0.179 |
| 10.3706 | 0.467 | 0.620 | 0.990 | 0.917 / 0.944 / 0.890 / 0.901 | +0.270 |
| 12.2079 | **0.346** | 0.620 | 0.986 | 0.963 / 0.914 / 0.892 / 0.929 | +0.272 |
| 14.2731 | 0.530 | 0.620 | **0.998** | 0.941 / 0.903 / 0.911 / 0.927 | +0.283 |
| 27.1029 | 0.542 | 0.620 | 0.996 | 0.893 / 0.900 / 0.817 / 0.927 | +0.197 |
| 38.6911 | 0.452 | 0.620 | 0.987 | 0.989 / 0.974 / 0.973 / 0.980 | +0.353 |
| 45.3115 | 0.456 | 0.620 | 0.990 | 0.975 / 0.984 / 0.977 / 0.976 | +0.355 |
| 54.0013 | 0.667 | **0.727** | 0.994 | 0.985 / 0.992 / 0.988 / 0.992 | +0.258 |
| 67.2422 | 0.595 | 0.655 | 0.988 | 0.969 / 0.947 / 0.963 / 0.968 | +0.292 |
| 80.4926 | 0.507 | 0.620 | 0.957 | 0.955 / 0.978 / 0.941 / 0.961 | +0.321 |
| 93.7300 | 0.475 | 0.620 | 0.985 | 0.948 / 0.949 / 0.937 / 0.951 | +0.317 |
| 106.1563 | 0.481 | 0.620 | 0.997 | 0.915 / 0.917 / 0.865 / 0.899 | +0.245 |
| 108.2076 | 0.511 | 0.620 | 0.988 | 0.949 / 0.935 / 0.929 / 0.950 | +0.309 |
| 118.1390 | 0.468 | 0.620 | 0.991 | 0.978 / 0.984 / 0.978 / 0.977 | +0.357 |
| 134.6615 | 0.584 | 0.644 | 0.990 | 0.980 / 0.966 / 0.967 / 0.975 | +0.322 |
| 146.6926 | 0.550 | 0.620 | 0.992 | 0.939 / 0.941 (2 seeds) | +0.319 |
| 151.2423 | 0.432 | 0.620 | 0.992 | 0.972 / 0.962 (2 seeds) | +0.342 |
| 159.9325 | 0.604 | 0.664 | 0.986 | 0.990 / 0.990 / 0.988 / 0.990 | +0.324 |
| 173.1729 | 0.609 | 0.669 | 0.979 | 0.963 / 0.963 / 0.950 / 0.973 | +0.281 |
| 179.7939 | 0.602 | 0.662 | 0.993 | 0.979 / 0.976 / 0.971 / 0.972 | +0.309 |

**Every anchor confirms on every realisation. Worst room margin in the whole
ladder is +0.158.** Predicted arm (`arm = t + SIG_POST_S + tol`, with
`SIG_POST_S = 0.5` and `tol_ms = 60`) on **both** clean and room audio:
**1.634 s** on the 1.0739 anchor — 12.6 s before the first sub and 25.5 s before
the first drop.

**Why this track is not Pop Off.** Pop Off armed at **16.0 s** through a
microphone chain — *after* its own first slam — because its intro had no low end
AND its top five analyzer bands sat under a room's noise floor. Postman's intro
has no low end either, but it is a loud, harmonically rich vocal-plus-kit
texture: a blind 0.25 s sweep of 1.0–14.0 s (53 candidates) found **every single
one** confirming through the room, with margins of **+0.031 to +0.354**. There
is no anchor desert anywhere in the file; the largest gap in the shipped ladder
is **13.2 s** (93.73 → 106.16).

**Candidates measured and REJECTED, with the reason:**

| t | why dropped |
|---|---|
| 2.6929 | rival 0.624 → bar 0.684, and room score **0.666** on seed 99 (margin **−0.018**) — it fails on one of four realisations |
| 185.3503 | rival **0.841** inside the ±3.5 s re-seed window → confirm bar clamped to **0.900**; margin +0.076 even though it scores 0.98 |
| 186.4160 | clean **0.857**, room 0.682 / 0.709 — the music has already stopped; margin +0.062 |
| 133.4617 | rival 0.733 → bar 0.793. It confirms (0.978–0.991) but 134.6615 is 1.2 s later with a rival of 0.584, so the pair is redundant and the weaker rival wins |

`confirm_n` is a choreographer's decision, not this annex's — but the cost is
tiny here: the first three anchors sit at 1.07 / 4.34 / 7.66 s, so even
`confirm_n: 3` arms at **8.22 s**, still 6 s before the first sub and 19 s
before drop 1.

---

## 5. Duration and master identity

| field | published | measured | verdict |
|---|---|---|---|
| duration | 3:11 (songbpm, from Spotify) | **191.3793 s = 3:11.4** | AGREES — this is the radio master, not the Extended Mix |
| BPM | 145, 4 beats per bar, half-time 73 | **145.00034 ± 0.00064**, 4/4, felt 72.5 | AGREES on all three |
| key | **B, major** | **B♭ minor** | **DISAGREES — audio wins**, see §6 |
| release | 2025-02-05, Ultra Records | — | credit taken from the web; the file has no useful metadata |

---

## 6. Web cross-check and reconciliation

* **Credit / label / date.** Levity — "Postman", released **2025-02-05** on
  **Ultra Records** (Apple Music: "℗ 2025 Ultra Records, LLC under exclusive
  license from Levity Music, LLC"; edm.com, *"Return to Sender: Listen to
  Levity's Soulful Dubstep Banger, Postman"*). Unlike Pop Off there is no hidden
  collaborator — the local filename is right.
* **Tempo.** songbpm (from Spotify) publishes **145 BPM**, **4 beats per bar**,
  and gives the half-time reading explicitly as **73 BPM**. All three agree with
  the measurement, and the half-time figure is an independent corroboration of
  the meter argued in §1.4.
* **Key — the one field that is wrong.** songbpm/Spotify publish **B major**.
  The chroma profile over 28–160 s ranks
  `A# 1.00 · F 0.80 · F# 0.60 · A 0.57 · D# 0.56 · E 0.52 · C 0.47 · B 0.47 ·
  C# 0.46 · G# 0.46 · D 0.45 · G 0.43` — the **top seven are exactly the B♭
  natural-minor scale** (B♭ C D♭ E♭ F G♭ A♭), and F (0.80, second-ranked) is not
  in B major at all. The drop's bass stem is a pair of lines at **56.5–59.2 Hz**
  (B♭1 = 58.27) and **43.1 Hz** (F1 = 43.65) — tonic and dominant. Published
  key is a semitone up and the wrong mode. Nothing in this annex depends on the
  key; it is recorded because Spotify's audio-features block is the *same source*
  that supplied the BPM, and a field of it is wrong.
* **Structure.** **No source anywhere publishes drop timestamps, a section map
  or a bar count.** edm.com describes the track only in prose ("opens with a
  smooth, honeyed croon", "Motown charm"), consistent with the measured intro
  (a sung melody, pyin median f0 312.5 Hz, no sub for 14.3 s) but fixing no
  time. Every instant here is measured.
* **Samples.** WhoSampled lists Postman only on the *sampled-by* side
  (Stephani B & Zepplar — "Mr. Postman", 2025). No source sample is credited
  anywhere; the postal title is a theme, not a documented interpolation of
  Elvis Presley's "Return to Sender" or The Marvelettes' "Please Mr. Postman".
  The vocal is treated as original material — it sits on the demucs vocals stem
  at a mix-relative dominance of **−3.6 to −15.1 dB** everywhere it exists, so
  the lane transcription needs **no a cappella carrier**.

---

## 7. The songbrain artifact — hypothesis, tested

`training_data/session_20260813_212823_auto-levity-postman/songbrain.json`
EXISTS and was treated as a **hypothesis only**. Override table:

| field | artifact | measured | verdict |
|---|---|---|---|
| `bpm.global` | 143.55 (sd 1.757) | **145.00034 ± 0.00064** | **REJECTED**. The envelope comb scores 143.55 at **0.424** against 145.000's **2.142**. The artifact does not claim otherwise: `grid_confidence 0.0`, `bpm_octave_confidence 0.38`, `disputed true`, `beat_reliable false`, `gap_rate 0.311` |
| `grid.n_beats / n_downbeats` | 345 / 86 over 191.4 s | **458 beats, 115 bars** | REJECTED — 345 beats over 191.4 s is 108 BPM of *tracked* beats; it locked neither octave cleanly |
| `drops[0] 27.5156` | drop | **drop 1's DOWNBEAT** (bar 17, +4 ms) — the sub actually anticipates at **27.1029** | half right, and the half it gets wrong is 414 ms of laser timing |
| `drops[1] 67.245` | drop | **DROP 1B** (bar 41, +3 ms) | RIGHT |
| `drops[2] 108.205` | drop | **DROP 2** (bar 65 beat 4, −3 ms) | RIGHT |
| `drops[3] 137.9962` | drop, "high" confidence | mid-bar at bar **83.7**, no measurable step, `slam_db 8.9` against 36.9 for the real drop 2 | **WRONG** — a hit authored here fires into the middle of a bar |
| `drops[4] 159.939` | drop, score 0.857, lead 5.74 s | the **OUTRO boundary** (bar 97, +7 ms) — a section change and a *de-escalation* (air −5.1 dB, hi −6.8 dB) | **WRONG KIND**. A slam here escalates into the quietest 16 bars of the second half |
| `segments` (8) | 1.06–27.52 "build"; 57.32–106.57 "breakdown"; three separate "verse" blocks 161.6–186.44 | 8-bar intro + 8-bar verse; an 8-bar breakdown *plus* an 8-bar build separated by a **+9.0 dB** per-bar low step at bar 57; **one** uninterrupted 16-bar outro | REJECTED. It also has **no segment at all** for the 1-bar void at bar 65 or the 1-bar kill at bar 81 — the two most authorable holes in the track |
| `vibe.vocal_available` | **false** | the vocal is present and mix-dominant for **135.5 s of 191** (30 measured phrases) | REJECTED |
| `duration_s 191.38` | | 191.37933 | AGREES |

Nothing from the artifact was carried into this annex.

---

## 8. The lane annex — an independent second pass over the same audio

`tools/transcribe_lanes.py --song postman` → `lanes` block (normative),
`docs/shows/levity_postman_lanes.md`, `logs/gate/lanes_postman_click.wav`
(44.1 kHz stereo, 03:11.379), `logs/gate/lanes_postman_metrics.json`.

### 8.1 Per-lane agreement

| lane | published | 3/3 | 2/3 | 1-strong | mean agree | median inter-method spread | median &#124;res&#124; vs 1/16 | off16 | truly off-grid | rejected |
|---|---|---|---|---|---|---|---|---|---|---|
| kick | 190 | 110 | 80 | 0 | 2.58 | **15.6 ms** | 19.0 ms | 66 (34.7 %) | 0 | 437 |
| snare | 702 | 393 | 309 | 0 | 2.56 | **2.9 ms** | 20.0 ms | 334 (47.6 %) | 0 | 254 |
| wub | 349 | 157 | 192 | 0 | 2.45 | 11.8 ms | 15.1 ms | 102 (29.2 %) | 3 (0.9 %) | 465 |
| vocal | 282 | 181 | 101 | 0 | 2.64 | 4.1 ms | 23.3 ms | 134 (47.5 %) | 8 (2.8 %) | 200 |
| lead | 361 | 168 | 193 | 0 | 2.46 | 10.8 ms | 16.7 ms | 138 (38.2 %) | 8 (2.2 %) | 497 |

**Signed median residual vs the 1/16 grid:** kick **−1.9 ms**, snare −5.7,
wub +4.9, vocal −3.5, lead −4.4. The music sits within 6 ms of the annex's grid
in every lane — an independent confirmation of the grid itself, since the lane
tool never re-estimates it.

### 8.2 Landmark cross-checks — **46 / 46 PASS**

7 impacts, 1 pickup, 17 quiet windows, 8 required vocal windows, 8 required
low-end windows, the max-pair ranking, 2 speech-phrase checks and 2 half-time
groove checks. Highlights:

* every impact answered within **−11 to +23 ms** by a published lane onset;
* all 17 verified sub gaps transcribe **empty**, with the returning event's own
  attack (6–17 ms) inside the declared 120–200 ms lead allowance;
* **DROP 2 ranks 1 of 133** kick+wub pairs on the 2 s step scale (142.9 dB
  against 109.5 for the runner-up, the kill return at 134.684);
* `kick` modal drop slot **12** (beat 4), top four slots `[12, 8, 0, 7]`,
  on-beat share 59 %; `snare` modal slot **8** (beat 3), top four `[8, 12, 0, 4]`,
  on-beat share 47 %. That is the half-time backbeat, arrived at by onset
  counting rather than by the band profiling of §1.4.

### 8.3 The one gate the annex overruled

`dominance_relax (167.300, 169.500, −35 dB)`. The outro's last long note: the
vocals stem's 300–3500 Hz band holds **13–25 dB** (gate 7.4 dB) and sits **+24
to +38 dB above the mix in that band** across 167.4–169.2 s, and pyin finds
**141 voiced frames, median f0 336.8 Hz**. What falls away is the *broadband*
150 ms dominance the lane's gate measures (−15 to −32 dB), because the note is a
quiet sustained tail under a loud outro groove. The gate is structurally blind
to a held note; the annex, measured band-limited and with an f0 tracker, is not.

### 8.4 Density per section — what L4 is priced against

| section | bars | onsets/bar | beats touched | kick/bar | snare/bar | wub/bar |
|---|---|---|---|---|---|---|
| intro | 8.6 | 4.52 | 62.9 % | **0.00** | **0.00** | **0.00** |
| verse | 7.8 | 6.84 | 71.9 % | **0.00** | 0.90 | 1.55 |
| **drop1** | 16.3 | 18.09 | 98.5 % | 3.02 | 6.21 | 3.02 |
| breakdown1 | 8.0 | 22.63 | 97.0 % | 0.38 | **11.13** | 4.13 |
| **drop1b** | 8.0 | 23.75 | 97.0 % | 2.25 | 10.50 | 5.00 |
| breakdown2 | 8.0 | **9.37** | 81.8 % | 0.75 | 1.00 | 1.75 |
| build | 7.5 | 17.98 | 93.8 % | 1.07 | 6.92 | 2.13 |
| void | 1.2 | **4.84** | 80.0 % | 0.81 | 0.81 | **0.00** |
| **drop2** | 15.3 | 18.03 | 96.8 % | 2.29 | 5.90 | 4.33 |
| kill | 0.7 | 6.83 | 50.0 % | **0.00** | **0.00** | **0.00** |
| **drop2b** | 15.3 | 17.95 | 96.8 % | 2.75 | 6.62 | 3.21 |
| outro | 16.0 | 22.12 | 98.5 % | 1.75 | **10.56** | 4.37 |
| tail | 3.0 | **1.00** | 23.1 % | 0.00 | 0.00 | 0.00 |

**Read this before pricing the contrast ratio.** The onset totals do **not**
separate the drops from the rest of this track — breakdown 1 (22.6/bar) and the
outro (22.1/bar) are *busier* than either drop (18.0/bar), because both are
carried by a dense hat/perc layer in the snare lane. What separates them is
**energy and low end**: 20–120 Hz section means 55.4/55.0 dB in the drops
against 47.9 (breakdown 1) and 53.7 (outro), and 8–16 kHz 40.7/40.9 against 31.4
and 35.8. The genuinely sparse windows the dynamic-range direction wants are
**intro** (0 low-end onsets, 4.5/bar), **verse** (6.8/bar), **breakdown 2**
(9.4/bar, 1.0 snare/bar), **void** (0 wub, 4.8/bar) and **tail** (1.0/bar).

### 8.5 The wub LFO

18 published segments, and **every one of them reads `1/4`** — the bass LFO is a
quarter-note pulse throughout, from bar 16 to bar 110, at `rel` 0.41–0.94 and
`margin` 1.24–4.21. There is no rate escalation to follow; a `size_follow` lane
that changes rate between drops would be inventing something the bass does not
do. What *does* change is the wub onset density: 3.02/bar (drop 1) → 4.33
(drop 2) → 3.21 (drop 2B) → 4.37 (outro).

---

## 9. What this measures for the DYNAMIC-RANGE direction

### 9.1 Onset density is the WRONG energy proxy on this track

Breakdown 1 (22.63 onsets/bar) and the outro (22.12) are **busier** than either
drop (18.0), because both carry a dense hat/perc layer the snare lane correctly
transcribes (11.13 and 10.56 snare/bar against 5.9–6.6 in the drops). A contrast
ratio computed from onsets/bar will read the breakdowns as the loudest part of
the song. The honest proxies are:

| proxy | drops | breakdown 1 | outro | intro | verse | breakdown 2 |
|---|---|---|---|---|---|---|
| 20–120 Hz section mean | **55.1–55.4 dB** | 47.9 | 53.7 | 28.5 | 42.1 | 43.9 |
| 8–16 kHz section mean | **40.2–40.9 dB** | 31.4 | 35.8 | 27.7 | 29.1 | 28.3 |
| `<150 Hz` 20 ms RMS median | **−10.2 dBFS** | −17.6 | −12.2 | **−39.7** | −23.1 | −22.9 |
| **kick** onsets/bar | 2.25–3.02 | **0.38** | 1.75 | **0.00** | **0.00** | 0.75 |

The **kick lane** and the **8–16 kHz band** track energy on this track. The
`snare` lane is a texture lane, not an intensity lane.

### 9.2 Where the real quiet is — ~57 s of 191 (30 %)

| window | bars | length | what the music is doing |
|---|---|---|---|
| **intro** 0.000 – 14.273 | 1–8 | 13.2 s | no sub at all; **0** kick, **0** snare, **0** wub onsets; 32 vocal + 7 lead. A gradient / plane / long hold, and whole bars of laser-off are defensible |
| **verse** 14.273 – 27.103 | 9–16 | 12.8 s | one clap per bar (0.90/bar), **0** kick, 1.55 wub/bar |
| **breakdown 2** 80.493 – 93.730 | 49–56 | 13.2 s | 1.00 snare/bar, 0.75 kick/bar, air 28.3 dB — the quietest 8 bars of the second half |
| **VOID** 106.156 – 108.208 | 64–65 | 2.05 s | **0** wub; `<150 Hz` floor −81.5 dBFS. Genuine darkness that reads |
| **KILL** 133.462 – 134.662 | 81 | 1.20 s | **0** kick / snare / wub; sub cut ON the downbeat |
| **tail** 186.418 – 191.379 | 113–115 | 5.0 s | 1.00 onsets/bar, 23 % of beats touched |

Both engineered holes land **exactly on** the two biggest slams — the L8 "void
ending AT the impact" is handed to the show for free.

### 9.3 The instants worth authoring to the sound

| t | what |
|---|---|
| **27.1029 / 27.5196** | DROP 1's sub (beat 4) and its kick (the downbeat) — 414 ms apart, both real |
| **108.2076 / 108.6229** | DROP 2's sub (beat 4) and its crash (the downbeat) |
| **106.1563** | the void start — largest negative step in the file (−34.9 dB) |
| **133.4617** | the kill start, ON bar 81's downbeat, with the mid band at its loudest of the whole drop |
| **134.6615** | the kill return — **18 dB smaller in step terms** than 108.2076, which is exactly the template's "coloured re-hit at ≤ 0.7" |
| **146.6926** | a **top-only** lift inside drop 2B (hi +10.4, air +13.5, sub flat) — the one change in 25 s of otherwise identical bars |
| **179.7939** | the last big re-entry (+46.5 dB) |
| **130.0155 / 156.5003** | the two off-grid returns — author to `at.t_s` |
| **186.4184 / 190.0572** | music end / last audible sample |

### 9.4 Two structural gifts, and one trap

* **Gift 1** — the four-bar sub gate gives the drops a built-in 0.349 s hole
  every four bars, always ending on a beat. Free voids, on the grid.
* **Gift 2** — drop 1 and drop 2 want *different* attacks: drop 1's sub and kick
  are 414 ms apart, drop 2's are coincident with the crash 414 ms later. That is
  L15 escalation material the music supplies.
* **Trap** — there is **no riser** anywhere (§2) and **no wub-rate escalation**
  (§8.5, all 18 LFO segments read `1/4`). Both are things this genre usually
  supplies and this track does not. Authoring either invents music.

---

## 10. Reproduction

```
# madmom (sidecar) — beats and downbeats
.venv-mm\Scripts\python.exe songbrain\madmom_worker.py jobs.json
#   jobs.json = [{"audio": ".../Levity - Postman.wav", "out": ".../mm_postman.json"}]
#   NOTE: write the JSON with forward slashes — backslash paths are invalid JSON escapes.
#   Re-run at min_bpm 130 / max_bpm 170 to get the FAST octave (the stock
#   70-200 window locks 72.5 BPM on this track).

# beat_this (corroborating tracker, phase only)
.venv\Scripts\python.exe -c "from beat_this.inference import Audio2Beats; ..."

# stems
.venv\Scripts\python.exe -c "import tools.transcribe_lanes as T; T.separate(...)"
#   cached at logs/cache/stems/postman/{drums,bass,vocals,other}.npy

# grid / structure / landmarks   (scratchpad scripts, method described above)
#   envelope comb, 8-impact regression, band-step detection, mel novelty,
#   beat-phase tests, drums-stem 16/32-step band profiling

# anchors through the room chain
.venv\Scripts\python.exe logs\gate\gate8_harness\room_make_seed.py ^
    "music\Levity - Postman.wav" logs\gate\gate8_harness\room_postman_s7.wav 192 25 7
.venv\Scripts\python.exe logs\gate\gate8_harness\anchor_room_bench.py ^
    --clean "music\Levity - Postman.wav" ^
    --room  logs\gate\gate8_harness\room_postman_s7.wav ^
    --t 1.0739 --t 4.3421 ... --json out.json

# lanes
.venv\Scripts\python.exe tools\transcribe_lanes.py --song postman
```
