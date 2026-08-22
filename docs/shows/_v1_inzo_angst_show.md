# INZO — Angst — timecode cue sheet

Hand-authored show for `docs/shows/inzo_angst.timecode.json` (TIMECODE.md
v1.1; validated: `python -m show.timecode validate` — OK, 101 cues; anchors
precomputed and cached under SIG_VERSION 2). Every instant traces to
`docs/shows/inzo_angst_timeline.json` (the verified landmark table) or to the
verified constant grid.

| | |
|---|---|
| source | `music/INZO - Angst.wav` (202.246 s, 44.1 kHz) |
| grid | **150.010 BPM, 3 beats/bar** (3/4 felt as 6/8), downbeat0 0.1760 s, bar 1.19992 s — constant (±3 ms drift over 75 s) |
| bar numbering | `bar` below is the show file's 0-based grid bar (t = 0.176 + bar × 1.19992). The annex's landmark table is 1-based: **annex bar N = show bar N−1** |
| the off-beat | the meter's verified pickup is the bar's **6th eighth = beat16 10** (envelope-fold mean 3.86, second only to the downbeat). The pickup anchors the motif — but the drop accents are **transcribed bar by bar** from the WAV's low/mid spectral-flux onsets: the wub line swings, so triplet-16 slots (beat16 k+1.333 / k+2.667) and plain 16ths appear where, and only where, the track hits them. Accent rows below carry the measured onset residual |
| looks (v1.1) | a pin states a scene, then hands back: `lift` is released to **auto at each slam** (bars 33 and 65; the finale's look has been the engine's since 65), so the slam machinery owns hit/burst/sustain and every tail lands in afterglow, never back in build_rise |
| hard lock | 6 anchors (the annex's fingerprint landmarks, verbatim), **confirm_n 1**, ±60 ms |
| profile | big_room |
| cues | **101** (`*` = authored OFF-GRID to the measured sound, never snapped) |

**Why confirm_n 1:** Angst has exactly one fingerprint before the main drop
(the 20.575 sub entry — the annex's "spectrally unambiguous" low-band-only
edge, measured rival 0.845 under the SIG_VERSION 2 sidecar). confirm_n 3
would arm LOCKED_HARD at ~106 s and silently skip drop 1, the void bar and
the drop-2 slam on every fresh play. REFINING is already gated on a confident
songlock incumbent, and the per-anchor rival floor still binds — this is a
deliberate, recorded deviation from the schema example's 3.

## Anchors

Rivals re-measured by the SIG_VERSION 2 precompute (v1.1 timestamp
convention).

| # | t (s) | rival | why it is unique |
|---|---|---|---|
| 0 | 20.575 | 0.845 | SUB ENTRY — the only low-band-only edge in the file (−34.3 → −10.0 dB in one 50 ms frame under a steady mid band) |
| 1 | 78.171 | 0.812 | DROP-2 SLAM — +48 dB out of the engineered one-bar sub void; the void-then-slam pair occurs nowhere else |
| 2 | 105.769 | 0.486 | 1-BAR KILL DOUBLET — off/on at exactly one-bar spacing at full level |
| 3 | 113.500 | 0.851 | FULL-STOP FLOOR — the only near-silence between 20 s and 190 s |
| 4 | 141.787 | 0.981 | MONOLOGUE OVER A DARK BED — flagged AMBIGUOUS by the precompute (the act-3 bed is self-similar): it confirms position, never re-seeds it. Exactly the job it is placed here to do |
| 5 | 175.860 | 0.944 | FILTER RE-OPEN — the track's mel-novelty global maximum |

---

## 1 · Intro (pad swell, beatless, pre-grid) — 1.654 → 20.575 · 6 cues

The pad has no pulse yet; everything here is authored to the measured
first-audible-sample landmark. Patience is the look.

| # | t (s) | bar | fires | why |
|---|---|---|---|---|
| 0 | 1.654* | — | look **deep** | intro_start (measured +70.7 dB step): the room wakes with the pad, sparse and breathing |
| 1 | 1.654* | — | palette **dusk** | "slow and dreamy" — warm dusk for the beatless swell |
| 2 | 1.654* | — | lasers **ambient_lines** | one horizontal liquid line materialises in the haze — the first visible thing in the room |
| 3 | 1.654* | — | ceiling **starfield** | a still sky under the pad |
| 4 | 1.654* | — | triangle **spotlight** ×4 bars | the booth identity breathes awake with the music |
| 5 | 15.775 | 13 | moment **room_wave** | one slow wave down the depth axis as the pad crests — the intro's only gesture |

## 2 · Build A (sub entry + Watts line 1) — 20.575 → 39.773 · 11 cues

| # | t (s) | bar | fires | why |
|---|---|---|---|---|
| 6 | 20.575 | 17 | look **groove** | SUB ENTRY (anchor 0; on the bar to +3 ms): the bass arrives, the room starts to move |
| 7 | 20.575 | 17 | lasers **dot_scan** | the still line becomes scanning dots — motion answers the bass |
| 8 | 20.575 | 17 | ceiling **depth_wave** | a low-band-only edge → the room breathes front-to-back |
| 9 | 25.174 | 20.10 | accent: floor-line flash | the 6/8 pickup (verified 6th-eighth) — the floor line answers the bass pulse |
| 10 | 29.974 | 24.10 | accent: floor-line flash | pickup INTO build stage 2, 200 ms before its arrival |
| 11 | 30.174 | 25 | moment **room_wave** | build_stage2 (+13 dB low step, mel-novelty peak): the wave crosses the room |
| 12 | 31.300* | 25.11 | moment **spotlight** | WATTS line 1a ("All that you see out in front of you…") — a pickup 74 ms before the bar, authored to the voice; the 2-bar spotlight self-expires with the 2.11 s phrase |
| 13 | 36.711* | 30.05 | moment **call_response** ×2 | line 1b is the answering clause — front asks, floor answers |
| 14 | 14–16 | 38.500* | 31.11 | look **lift** + lasers auto + ceiling auto | riser_start (measured, 73 ms ahead of the bar): the noise sweep takes over exactly as the speech ends; build_rise/build_spin own the final bar, all pins released so the drop machinery is free |

## 3 · Drop 1 — the BLOOM — 39.773 → 58.972 · 12 cues

A swell, not a slam (±100 ms, no transient — placed by the unbroken 16-bar
phrase chain). **No gasp, no blackout: the music never stops breathing here.**
Chase arc, centre-out reveal, escalation 0 — drop 1 withholds so drop 2 can
exceed it. This drop has **no drum kit** (drums stem ≈ −2 dB throughout):
every accent below is a **transcription of the wub bass line** (low/mid
spectral-flux onsets vs the grid). The line swings — triplet-16 slots are
real here — and no two bars hit the same slot; beat16 10 appears only where
the track actually lands it (bars 37, 40).

| # | t (s) | bar | fires | why |
|---|---|---|---|---|
| 17 | 39.773 | 33 | look **auto** | v1.1: the riser's `lift` pin ends AT the slam — the engine owns the drop's look, so the tail lands in afterglow, not build_rise (this release is also what takes build_spin off the 40 % cap) |
| 18 | 39.773 | 33 | palette **ocean** | the bloom is cool water, not fire — lands inside the hit's own snap |
| 19 | 39.773 | 33 | **ceremony.drop** arc=chase, hit=wall, reveal=bloom_center, esc 0 | DROP 1 on the bar-34 phrase line: soft centre-out entry, dimmer-runners and rakes carry it |
| 20 | 41.240 | 34.02.67 | accent: floor flash | the wub's swung answer — 2nd **triplet-16** of beat 1, measured −16 ms; the light IS the rhythm section here |
| 21 | 42.673 | 35.05 | accent: laser **triple_pop** | bass stab on the **e-of-2 16th** (measured −6 ms) |
| 22 | 45.573 | 37.10 | accent: **white_pop** (movers+ceiling, palette) | the verified 6/8 pickup — the track hits it HERE (measured −18 ms) |
| 23 | 49.173 | 40.10 | accent: **white_pop** (white) | block-1 FILL pickup into the 8-bar switch (measured −7 ms) |
| 24 | 49.373 | 41 | lasers **mirror_cross** | block-2 statement: crossed blades, geometry then colour-chase — the drop's second half belongs to the lasers |
| 25 | 52.673 | 43.09 | accent: floor flash | 16th after beat 3 (measured −18 ms) — the block's 2nd-loudest low hit |
| 26 | 53.106 | 44.01.33 | accent: laser **triple_pop** | THE stab: swung **triplet-16** off the downbeat (measured +19 ms) — the loudest hit in the block |
| 27 | 55.272 | 45.11 | accent: **white_pop** (movers+ceiling, palette) | last-16th pickup (measured +3 ms) |
| 28 | 58.439 | 48.06.67 | accent: **unison_hit** all, white | the bass's last word, swung and-of-2 (measured +3 ms) — one white hit, then the floor drops away |

## 4 · Breakdown / Build B — the trench — 58.972 → 78.171 · 11 cues

Filtered breakdown (the air keeps RISING while the sub is cut). The whole
section is the anticipation inversion: the room strips DOWN for 16 bars while
the music climbs, so the slam is the first bright thing in half a minute.

| # | t (s) | bar | fires | why |
|---|---|---|---|---|
| 29 | 58.972 | 49 | look **deep** | breakdown1 (on the bar to +12 ms): emptiness is the tension |
| 30 | 58.972 | 49 | palette **aurora** | the air opens while the sub is gone |
| 31 | 58.972 | 49 | lasers **ambient_lines** | back to the single liquid line — bookend of the intro |
| 32 | 58.972 | 49 | triangle **heartbeat** ×2 | the pulse under the empty room |
| 33 | 68.571 | 57 | look **lift** | −8 bars: the long converge starts; build_rise glides FAN→FOCUS over the dancefloor |
| 34 | 68.571 | 57 | lasers **auto** | build_spin owns the climb (ramp, wave, accelerating flow) |
| 35 | 73.371 | 61 | moment **sheet_drop** ×2 | −4 bars: the laser SHEET LIFT — the ceremony-grade build moment |
| 36 | 75.771 | 63.00 | accent: **white_pop** white | −1 bar, blink 1 — room-wide unison blinks on all three beats |
| 37 | 76.171 | 63.04 | accent: **white_pop** white | blink 2 |
| 38 | 76.571 | 63.08 | accent: **white_pop** white | blink 3 — the last light before the void |
| 39 | 76.971 | 64 | **room hold blackout, 1.15 s** | **THE VOID BAR**: the track engineers one full bar of sub silence (−33 dB step) before the slam — the room does exactly what the music does. A gasp held 3× longer than auto mode could license, because a human verified the void is exactly 1.200 s. Released 50 ms early so the slam lands OUT of black |

## 5 · Drop 2 MAIN — 78.171 → 112.968 · 22 cues

THE hit of the song: +48 dB out of the void, located to ±30 ms, on the bar to
+0.2 ms. Canopy arc (crossing-canopy X over the dancefloor), down-slam hit,
L→R ripple reveal, escalation 1. The accents are transcribed from the WAV:
this drop **swings on the triplet of beat 3** (beat16 9.333 / 10.667 recur in
the onsets) and lands the straight pickup only on its fill bars.

| # | t (s) | bar | fires | why |
|---|---|---|---|---|
| 40 | 78.171 | 65 | look **auto** | v1.1: the build's `lift` pin ends AT the slam — engine look from here to the act-2 close (the finale needs no release of its own) |
| 41 | 78.171 | 65 | palette **voltage** | colour change inside the slam's own snap |
| 42 | 78.171 | 65 | **ceremony.drop** arc=canopy, hit=down, reveal=ripple_lr, esc 1 | DROP 2 MAIN — the first bright thing in half a minute; drop_burst leads bar 1 |
| 43 | 81.504 | 67.09.33 | accent: floor flash | the drop SWINGS: 2nd **triplet** of beat 3 (measured +7 ms) — the floor answers |
| 44 | 84.037 | 69.10.67 | accent: laser **triple_pop** | swung pickup, 3rd **triplet** of beat 3 (measured −1 ms) |
| 45 | 86.070 | 71.07 | accent: **white_pop** (palette) | 16th before beat 3 (measured −3 ms) |
| 46 | 87.570 | 72.10 | accent: **unison_hit** white | block-1 FILL pickup into the switch — the mid-band 4-6-8-10 ladder ends here (measured +1 ms) |
| 47 | 87.770 | 73.00 | accent: floor flash | block-2 SWITCH downbeat — the floor line answers the arrival |
| 48 | 89.237 | 74.02.67 | accent: floor flash | swung 16th off beat 1 (measured −2 ms) |
| 49 | 92.370 | 76.10 | accent: laser **beam_whip** | the room's only sub-second position gesture, on the pickup — the loudest off-beat in the drop (measured −4 ms) |
| 50 | 92.800* | 77.02 | **room hold blackout, 0.55 s** | drop2_kill_fill (measured, +230 ms off the bar — authored to the SOUND): a 1.4-beat kill, the room punches black with it and is back before the 93.4 restore |
| 51 | 94.703 | 78.09.33 | accent: floor flash | pickup after the kill, swung (measured +14 ms) |
| 52 | 97.170 | 80.10 | accent: **white_pop** (palette) | pickup INTO the re-slam — the block's strongest low pickup (measured −14 ms) |
| 53 | 97.370 | 81.00 | accent: **unison_hit** white | drop2_phrase2 — exactly 16 bars after the slam; the music dips 2 beats and re-slams, one white hit on the re-entry |
| 54 | 99.503 | 82.09.33 | accent: floor flash | swung pickup, 2nd triplet of beat 3 (measured −2 ms) |
| 55 | 101.969 | 84.10 | accent: **white_pop** (palette) | off-beat pop — here the track lands the STRAIGHT pickup (measured −22 ms) |
| 56 | 105.636 | 87.10.67 | accent: laser **triple_pop** | the last breath before the bar kill, SWUNG — the drop's strongest mid onset (measured +15 ms, 133 ms out) |
| 57 | 105.769 | 88 | **room hold blackout, 1.15 s** | **ONE-BAR KILL** (fingerprint anchor 2): the music goes to zero for exactly 1.200 s at full level — the room goes with it. A full-room dark bar, mid-way through the loudest section |
| 58 | 106.969 | 89.00 | accent: **unison_hit** white | the restore lands EXACTLY one bar later, on the bar — white unison slam with it |
| 59 | 109.169 | 90.10 | accent: floor flash | pickup (measured +12 ms — this bar does hit the straight 6/8 pickup) |
| 60 | 110.869 | 92.03 | accent: floor flash | 16th before beat 2 — the tail's strongest low hit (measured −14 ms) |
| 61 | 112.868 | 93.11 | accent: **white_pop** white | the LAST pop — the real pickup 16th before the tape-stop (measured −17 ms): a final breath |

## 6 · THE TAPE-STOP — 112.968 → 116.568 · 6 cues

The file's largest negative step (low −49 dB, RMS −21 dB), floor held
113.4–114.4 — the only near-silence in the body of the track, with speech
inside the gap. **The signature moment: the room holds its breath with the
record.** Total black → one small light for the voice → total black → SLAM.

| # | t (s) | bar | fires | why |
|---|---|---|---|---|
| 62 | 112.968 | 94 | movers **dim 0** | cut to black ON the tape-stop's own bar line |
| 63 | 112.968 | 94 | ceiling **dim 0** | — |
| 64 | 112.968 | 94 | lasers **off** | two full seconds of true darkness and near-silence; anchor 3 (113.5) confirms position inside it |
| 65 | 114.968 | 95.08 | triangle **spotlight** ×1 bar | the speech in the gap (measured 114.974 = grid beat 287 to 6 ms): the booth triangle ALONE answers the voice, self-expiring ~0.4 s before the restart so the room is black again for the last beat |
| 66 | 116.468 | 96.11 | movers **dim 1** | restored 100 ms before the slam, in the dark — the hit renders full-bright from frame 1 |
| 67 | 116.468 | 96.11 | ceiling **dim 1** | — |

## 7 · Restart slam + reprise — 116.568 → 134.400 · 18 cues

The largest POSITIVE step in the file (low +50 dB, RMS +16 dB; on the bar to
+2 ms) — the FINAL drop of the song. Strobe arc, everything-cell: scatter
hit, front-vs-floor spatial reveal, escalation 2, finale. No look release is
needed here: the look has been the engine's since the bar-65 release, so
under v1.1 the strobe arc puts real strobe on the wire (v1 rendered 0.00 s of
it under a pinned look).

| # | t (s) | bar | fires | why |
|---|---|---|---|---|
| 68 | 116.568 | 97 | lasers **auto** | pin released the same instant — drop_burst leads bar 1 |
| 69 | 116.568 | 97 | **ceremony.drop** arc=strobe, hit=scatter, reveal=front_vs_floor, esc 2, **finale** | RESTART SLAM: the everything-cell — frozen strobe wall, chase deck, spatial front-vs-floor strobe |
| 70 | 118.768 | 98.10 | accent: floor flash | the reprise's first real pickup (measured −27 ms — rushed the way the track rushes it) |
| 71 | 120.668 | 100.05 | accent: **white_pop** (palette) | e-of-2 16th (measured −8 ms) |
| 72 | 122.435 | 101.10.67 | accent: floor flash | pickup INTO the kill, SWUNG (measured +16 ms) — flash, then black |
| 73 | 122.568 | 102 | **room hold blackout, 1.15 s** | **ONE-BAR KILL** (on the bar to +6 ms): dark bar number two |
| 74 | 123.768 | 103.00 | accent: **unison_hit** white | restore exactly one bar later, on the bar |
| 75 | 126.168 | 105 | moment **scissor_arm** ×2 | block-2 hero: the scissor — the reprise's one licensed hero phrase, on the arc's own switch bar |
| 76 | 128.267 | 106.09 | accent: **white_pop** (movers+ceiling only) | under the scissor: the reprise's LOUDEST low hit (measured −0 ms) — one fast voice: the lasers are not touched |
| 77 | 130.834 | 108.10.67 | accent: floor flash | swung pickup (measured −13 ms) |
| 78 | 131.067 | 109.01 | movers **dim 0.35** | **two-stage kill, stage 1**: the shallow 5-beat dip at 131.1 (−22 dB) — the room sinks with it |
| 79 | 131.067 | 109.01 | ceiling **dim 0.4** | — |
| 80 | 132.167 | 110 | **room hold blackout, 0.96 s** | **stage 2** (the sharpest single-frame low-band fall in the track, on the bar to +5 ms): full black. Held 0.96 s, not a bar — because the re-entry is early |
| 81 | 133.180* | 110.10 | movers **dim 1** | the music re-enters **185 ms BEFORE its own bar line** (measured, published as anticipated) |
| 82 | 133.180* | 110.10 | ceiling **dim 1** | — |
| 83 | 133.180* | 110.10 | accent: **unison_hit** white | **the off-grid showpiece**: the room hits WITH the early sound, not with the grid. No reactive system fires early on purpose |
| 84 | 134.400* | 111.10 | look **deep** | act2_close (measured, 165 ms early): the low-pass closes, the reprise ends — the authored look returns after 56 s in the engine's hands |
| 85 | 134.400* | 111.10 | lasers **off** | silence from the show's loudest voice IS the statement — 20 s of laser darkness begins |

## 8 · Act 3 — the Watts monologue — 135.767 → 175.364 · 5 cues

The emotional centerpiece. Heavily low-passed bed (air 32.9 → 7.5 dB),
percussion gone after ~164 s, and the act-3 audible pulse sits off the grid —
**nothing here follows a beat.** Near-darkness, floor-solo breathing
(deep look), one gesture per sentence boundary, one laser arrival. The
emptiness is what makes the ending land.

| # | t (s) | bar | fires | why |
|---|---|---|---|---|
| 86 | 135.767 | 113 | palette **ember** | act-3 start (the 16-bar phrase line): coals in the dark |
| 87 | 141.787* | 118.00 | moment **spotlight** ×5 | monologue p1 (anchor 4: loud speech over a dark bed occurs nowhere else): a single spotlight finds the voice and self-expires with the 6.09 s sentence |
| 88 | 149.293* | 124.03 | moment **heartbeat** ×3 | p2: the room breathes with the sentence, halftime |
| 89 | 154.924* | 128.11 | lasers **ambient_lines** | p3 — the LONGEST speech in the track (10.97 s), the pivot: **THE laser arrival** — one liquid line returns out of 20 s of darkness, timed to the sentence, then holds unchanged |
| 90 | 168.101* | 139.11 | moment **call_response** ×2 | p4, the last small line: front asks, floor answers, softly |

## 9 · Outro — final line, filter re-open, the button — 175.364 → 202.246 · 10 cues

| # | t (s) | bar | fires | why |
|---|---|---|---|---|
| 91 | 174.164 | 145 | movers **dim 0** | outro_phrase_turn (exactly 32 bars after act 3 began): strip to ONE element — only the laser line and the triangle remain, so the final line starts in near-total darkness |
| 92 | 174.164 | 145 | ceiling **dim 0** | — |
| 93 | 175.860* | 146.05 | movers **dim 1** | **FILTER RE-OPEN** — the track's mel-novelty GLOBAL MAXIMUM, simultaneous with the loudest vocal ("No amount of anxiety makes any difference to anything that's going to happen"). The room re-opens WITH the filter |
| 94 | 175.860* | 146.05 | ceiling **dim 1** | — |
| 95 | 175.860* | 146.05 | lasers **gradient_line** | the single line blooms into flowing colour — colour IS the show, exactly as the spectrum re-opens |
| 96 | 175.860* | 146.05 | palette **aurora** | the breakdown sky's colour, resolved — the anxiety line answered in light |
| 97 | 175.860* | 146.05 | moment **room_wave** ×2 | one wave down the depth axis — the room exhales |
| 98 | 191.050* | 159.00 | **room hold blackout, 1.11 s** | **THE BUTTON**: music_end is a −15.9 dB cut in 100 ms, measured 87 ms after the bar — black ON the cut, authored to the sound |
| 99 | 192.163 | 160 | look **idle** | the blackout releases exactly here: the room breathes out with the reverb tail |
| 100 | 192.163 | 160 | lasers **off** | the show hands the room back as generative as it found it |

---

## Design laws observed

- **Arrivals only** — per-beat texture is delegated to the running programs;
  every cue is a look/statement change, a ceremony, a dark bar, or an exact hit.
- **Syncopation is transcribed, not guessed** — every drop accent is placed
  on a measured low/mid spectral-flux onset of the WAV and its label carries
  the residual (all ≤ 27 ms, most ≤ 16 ms). The wub line swings: triplet-16
  slots (beat16 k+1.333 / k+2.667) carry ten of the drop accents, plain
  16ths (5 / 7 / 9 / 11 / 3) seven more, and the verified beat16-10 pickup
  appears only in the bars that actually land it (37, 40, 72, 76, 80, 84,
  90, 98). No two consecutive accents repeat a position, and the gaps run
  0–3 bars — a transcription, not a period. The four off-grid hits (92.800,
  133.180, and the speech/button instants) are authored to measured sound,
  ±30–80 ms landmarks.
- **Pins release (v1.1)** — a look pin states a scene, then hands back:
  `lift` is released to auto at both slams (bars 33 and 65), so the slam
  machinery owns hit/burst/sustain, every tail lands in afterglow (never
  build_rise), and build_spin's laser share comes off the 40 % cap. The
  authored look returns at the act-2 close (134.400).
- **Drop escalation** — bloom (chase, esc 0, withholds) → void+slam (canopy,
  esc 1) → restart (strobe, esc 2, finale). Three distinct arcs, three
  distinct hit variants (wall / down / scatter), three distinct reveals.
- **Dark bars** — the engineered void and all three mid-drop kills are
  full-room blackout holds sized to the measured gaps (1.15 s / 0.55 s /
  1.15 s / 0.96 s), each released ~50 ms before the measured restore.
- **Speech doctrine** — both early Watts lines and the whole monologue get
  near-darkness, single elements, sentence-boundary gestures only; the act-3
  laser silence (134.4 → 154.9) is what makes the one arrival land.
- **One fast voice** — the scissor hero's bar keeps mover accents off the
  lasers; laser statement changes ride section boundaries.
- **Strobe budget** — only the finale drop runs the strobe arc; drops 1–2
  spend none of it, and no `room.strobe_rate` is authored, so the live BIG
  DROP pad still means something.

## Validator notes (all expected)

- 26 OFF-GRID warnings — every one is a deliberate authored-to-the-sound cue
  tracing to a verified landmark (intro_start, speech starts, riser, kill
  fill, anticipated re-entry, act2 close, novelty max, music end).
- Anchor 4 (141.787) flagged AMBIGUOUS (rival 0.981 under the v1.1 sidecar):
  it confirms position but never re-seeds — exactly the job it has in the
  anchor chain.
- confirm_n 1 deviation recorded in the show file's `notes` and above; the
  v1.1 COVERAGE check prices it at 9 of 101 cues (the intro and build A),
  under the 10 % warning line.
- Anchor sidecar rebuilt under SIG_VERSION 2 (the live analyzer's
  window-END timestamp convention); all fractional-beat16 accents are
  ON-GRID cues and need no landmark trace.
