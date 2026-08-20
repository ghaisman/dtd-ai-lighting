# INZO — Overthinker: timecode cue sheet (hand-authored)

**Show file:** `docs/shows/inzo_overthinker.timecode.json` · **validated** `python -m show.timecode validate` (OK, 120 cues)
**Times source:** `docs/shows/inzo_overthinker_timeline.json` + `_evidence.md` — every instant below traces to a verified landmark or the verified grid.
**Sidecar:** `inzo_overthinker.timecode.anchors.npz` (precomputed 2026-08-20 under SIG_VERSION 2, the v1.1 evidence convention).
**v1.1 revision (2026-08-20, gate blocker 3 + look semantics):** `confirm_n` 3 → 1, six anchors added at verified annex landmarks, and `look: auto` released at DROP 1 and DROP 2. The composition is unchanged — the two new cues are releases, not gestures.

| | |
|---|---|
| source | `music/INZO - Overthinker.wav` (268.0 s) |
| grid | 90.0000 BPM, downbeat0 +0.0013 s, 4/4, **constant** (verified: 1.1 ms phase slip over 112 s) |
| bar length | 2.6666 s · beat 0.6666 s · 8-bar phrase 21.33 s |
| profile | `dubstep_bass` (halftime, wub_follow, 14 s strobe budget, trench 0.12) |
| hard lock | 12 anchors, **1 confirm** (rationale below), ±60 ms |
| cues | **120** across 13 sections |

## The design in one paragraph

Overthinker is a conversation between Alan Watts and a bass drop, and the show is scored
as exactly that: **the three Watts passages are trenches** — near-darkness, dusk, one
element at a time, laser silence broken by exactly one arrival per monologue — and the
**four slams get four different treatments** (WUB white wall → CHASE down-slam →
CANOPY cross → STROBE scatter finale, escalation 0→1→2→3, no arc or hit variant ever
repeated). The whole span from the speech interlude to DROP 2 (bars 43–68, 67 seconds)
is authored as **one continuous inhale**: dims never recover past cruise-minus, the
build-2 trench deepens by hand, the room ducks to near-black *for the final spoken
line*, the authored blackout rides the track's own 0.32 s lowpass gate to the
millisecond, and DROP 2 is the first bright thing in 40 bars. DROP 2B is authored at
**t_s = 202.728 — 65 ms behind its own bar line** — because the slam drags and the cue
plays the sound, not the grid; its ride accents sit on the triplet-16 swing the
evidence file measured (54/103 onsets). Per-beat texture is delegated to the running
programs throughout; every cue below is an *arrival*.

## Anchors (the hard lock)

Twelve anchors, every one a verified `fingerprint_landmark` from the timeline annex. Rivals
below are measured at precompute under SIG_VERSION 2 (the v1.1 analyzer-stamp convention —
they supersede the v1 numbers). `+` marks the six added 2026-08-20 for coverage.

| # | t (s) | bar | rival | why this instant is unmistakable |
|---|---|---|---|---|
| 0 | 5.335 | 2 | **0.718** | pad/sub entry out of an a cappella opening: low band +71.8 dB in one frame — largest low-band step in the track by 50 dB. The strongest anchor in either INZO file — it is what `confirm_n: 1` arms on |
| 1+ | 26.667 | 10 | 0.956 | sub-bass groove entry under continuing speech (bass stem +38.6 dB swell into the bar-10 line) — the only groove onset under a voice |
| 2 | 69.335 | 26 | 0.914 | first slam: drums 14.7→40.9 dB and high 17.5→38.7 dB inside one 1.45 ms frame, after a 0.3 s starve |
| 3+ | 90.668 | 34 | 0.844 | DROP 1B's kick-driven slam — the bass patch GONE (31.2→4.8 dB) while the low band holds 34.5: the only slam whose sub is the kick alone |
| 4 | 118.372 | 44.4 | 0.964 | speech with the rhythm section completely absent (drums −72.5 dB, bass −74.0 dB), vocal dominance −0.32 dB |
| 5+ | 138.295 | 51.9 | 0.918 | the interlude's last sustained word, with the +41.9 dB bass re-entry 0.37 s later inside the signature's post-window — the track's only voice-to-bass handover |
| 6+ | 159.997 | 60 | 0.976 | build 2's drum re-entry over an established bass bed — **CONFIRM-ONLY, kept deliberately**: rival is over the 0.97 line, but it is the only verified instant inside 140–170 s and it is what arms a 140 s mid-song start inside 30 s. It can never re-seed (the matcher refuses); re-seed authority around it belongs to anchors 5 and 7 |
| 7+ | 179.850 | 67.4 | **0.646** | the final spoken line OVER the build-2 climax (dominance −0.51 dB, drums at build level) — the most discriminative instant in the file |
| 8 | 181.170 | 67.9 | 0.902 | the 0.32 s hard lowpass gate before DROP 2 — nothing else in the track holds that band split |
| 9 | 202.728 | 76.02 | 0.839 | DROP 2B's dragged slam, 65 ms after its own bar line — the off-grid signature IS the fingerprint |
| 10+ | 227.950 | 85.5 | 0.951 | outro breakdown: the music falls away UNDER the already-speaking voice, mid-bar — the only collapse under sustained speech (tried 226.662 speech-start first; it measured 0.973 and was replaced by this sharper edge) |
| 11 | 250.000 | 93.8 | 0.996 | lowpassed tail's extreme spectral tilt — **AMBIGUOUS by design**: confirms position, never re-seeds it |

Candidates measured and **dropped**: 48.0 (build 1 drum entry, rival 0.989 — deep in the
ambiguous zone, and no target needs it) and 226.662 (0.973, replaced by 227.95). The worst
remaining anchor gap is 26.7→69.3 s; everywhere past DROP 1 a mid-song start meets an anchor
within ≤ 28 s.

### Why `confirm_n: 1` (was 3)

`confirm_n: 3` armed LOCKED_HARD at **118.9 s** on every fresh play — 51 of 118 cues never
fired, including DROP 1 and DROP 1B: the whole first half ran generative, which is exactly
what the room did when Overthinker was played live. The decision, recorded here and in the
show file's `notes`:

- **Anchor 0 is strong enough to carry one confirm.** Its measured rival is 0.718 — the
  strongest in either INZO file. Angst's `confirm_n: 1` was accepted on a 0.845 rival.
- **A confirm is already the second verification, not the first.** REFINING only starts on
  a confident songlock incumbent (`TIMECODE_REFINE_MIN_CONF`), so the fingerprinter has
  independently named the song before any anchor is consulted.
- **The per-anchor rival floor still binds.** Every confirm must clear
  `clamp(rival + margin, 0.86..0.97)` inside ±60 ms of the *believed* position — a wrong
  position does not confirm, it MISSES, and no cue fires before LOCKED_HARD (structural,
  unchanged).
- **v1.1's move threshold protects the flat edge.** 5.335 sits on a pad and is temporally
  flat (±50 ms within 0.002 of score); since the confirm now refuses to move the position on
  a plateau, arming on it cannot drag the lock — later edges (69.335, 179.850) supply the
  micro-nudges.

With `confirm_n: 1` the lock arms at **≈ 5.8 s** on a fresh play (anchor 0 + the 0.5 s
signature tail). Only the 8 cues at t < 5.8 s sit before the arm; seven are state cues that
re-assert at arm, so the sole casualty is the 5.335 `room_wave` one-shot — unreachable on
ANY design, because its instant IS the first anchor's instant.

---

## S0 — The voice alone (0.05 s, bars 0–2) — 5 cues

Watts a cappella: drums −85 dB, bass −82 dB. The first thing the night says is nothing.

| # | t (s) | bar | fires | why |
|---|---|---|---|---|
| 0 | 0.050* | 0 | look → `deep` | floor-line breath only; the voice owns the room from the first word |
| 1 | 0.050* | 0 | palette → `dusk` | the monologue's colour — it returns at every Watts passage; by the outro it *means* him |
| 2 | 0.050* | 0 | movers dim 0.30 | a breath, not a look |
| 3 | 0.050* | 0 | ceiling dim 0.25 | embers |
| 4 | 0.050* | 0 | lasers dim 0.00 | silence from the show's loudest voice is the statement — the drought that makes bar 10 an event |

## S1 — The sub arrives (bar 2 = 5.335 s) — 3 cues

The +71.8 dB low-band step, the largest in the track. One gesture, no more — he is still talking.

| # | t (s) | bar | fires | why |
|---|---|---|---|---|
| 5 | 5.335 | 2 | moment `room_wave` | the sub arrives as one breath down the depth axis: triangle → ceiling → front → floor |
| 6 | 5.335 | 2 | ceiling dim 0.45 | the pad lifts the roof a little |
| 7 | 5.335 | 2 | movers dim 0.40 | wider breath, same stillness |

## S2 — Groove under the speech (bars 10–18) — 6 cues

Sub groove establishes but the voice still leads: groove look at conversation level, and the **first laser light of the night** — one horizontal line, held.

| # | t (s) | bar | fires | why |
|---|---|---|---|---|
| 8 | 26.668 | 10 | look → `groove` | the room starts to move with the sub |
| 9 | 26.668 | 10 | movers dim 0.55 | speech-respecting level — the voice still leads |
| 10 | 26.668 | 10 | ceiling dim 0.55 | joins the groove |
| 11 | 26.668 | 10 | lasers cue `ambient_lines` | first laser light: one line, liquid sky — a statement precisely because of the 27 s drought before it |
| 12 | 26.668 | 10 | lasers dim 0.35 | a line, not a show |
| 13 | 47.001 | 17.10 | accent `white_pop` → ceiling | the drums' first hits are the 46.99 s pickup (verified) — the ceiling winks *before* the section line, because the music does |

## S3 — Build 1 (bars 18–26) — 9 cues

Hand-run ceremony at level 2: converge at −4, the room **starves with the bass** at the crest. No gasp — drop 1 withholds so drop 2 can exceed it.

| # | t (s) | bar | fires | why |
|---|---|---|---|---|
| 14 | 48.001 | 18 | look → `lift` | build_rise + build_spin + charge: the rise is the effect, no fast pan anywhere |
| 15 | 48.001 | 18 | palette → `bloodmoon` | the drop colour announced 8 bars early — foreshadowing is a colour decision |
| 16 | 48.001 | 18 | movers dim 0.70 | headroom kept for the slam |
| 17 | 48.001 | 18 | ceiling dim 0.50 | ditto |
| 18 | 57.335 | 21.08 | accent `white_pop` → triangle | phrase-turn blink — the small voice answers the riser |
| 19 | 58.668 | 22 | movers pose `focus` | −4 bars: all twelve converge over the dancefloor (≤0.5 arc/s reaches it inside 4 bars) |
| 20 | 58.668 | 22 | ceiling dim 0.40 | the inversion begins: light down while the music climbs |
| 21 | 64.001 | 24 | movers dim 0.55 | −2 bars, deeper |
| 22 | 66.668 | 25 | ceiling dim 0.30 | the verified crest (riser up, **bass out** at 65.9 s) — the room starves with the low band |

## S4 — DROP 1: WUB arc (bar 26 = 69.335 s, verified ±8 ms) — 13 cues

White wall, unison pop, escalation 0 — the first slam deliberately holds cards back
(no floor strobe, no gasp). The wub-follower drives mover dim + laser size + ceiling
together through the sustain; the authored accents live on the wub **off-beats** the
grid-follower can never choose. v1.1: the `lift` pin from build 1 is **released on the
downbeat** — the slam machinery owns the slam and the engine owns the drop body; an
unreleased pin would snap the room back to `build_rise` the instant the burst ends.

| # | t (s) | bar | fires | why |
|---|---|---|---|---|
| 23 | 69.335 | 26 | movers pose `auto` | release the converge — the slam owns the pose |
| 24 | 69.335 | 26 | movers dim 1.00 | full for the hit |
| 25 | 69.335 | 26 | ceiling dim 1.00 | full for the hit |
| 26 | 69.335 | 26 | lasers dim 1.00 | drop bar 1 is the sanctioned pile-on |
| 27 | 69.335 | 26 | look → `auto` | **v1.1 release**: hands the look back so the slam promotes to `impact` and the tail lands in `afterglow`, not back in `build_rise` — the pin was a statement about the build, not the drop |
| 28 | 69.335 | 26 | **ceremony.drop** arc=`wub` hit=`wall` reveal=`unison_pop` esc=0 | DROP 1 — rides `_fire_slam`, so envelope/arc/budgets behave exactly as auto mode |
| 29 | 73.001 | 27.06 | accent `white_pop` → ceiling, white | wub off-beat: the and-of-2 a reactive system never lands |
| 30 | 77.001 | 28.14 | accent flash → movers | and-of-4 mover flash |
| 31 | 79.001 | 29.10 | accent `unison_hit` → movers+ceiling, white | syncopated room hit on the and-of-3 |
| 32 | 81.001 | 30.06 | accent `white_pop` → ceiling | the ceiling answers, second phrase |
| 33 | 85.001 | 31.14 | accent `beam_whip` → lasers | the room's only sub-second position gesture, spent on the phrase turn |
| 35 | 86.290* | 32.06 | moment `spotlight` (2 bars) | verified vocal break — bass strips to −63 dB under the voice; one soft light for it |
| 34 | 89.335 | 33.08 | accent `fan_wipe` → lasers | flyover into the switch |

## S5 — DROP 1B: CHASE arc (bar 34 = 90.668 s, verified ON the bar +0.1 ms) — 9 cues

The bass patch is **gone** — the kick carries the sub (bass stem 31.2→4.8 dB, low band
holds 34.5). So the light **travels** instead of slamming: down-slam hit into
dimmer-runner chase, new colour. A different look, not a repeat.

| # | t (s) | bar | fires | why |
|---|---|---|---|---|
| 36 | 90.668 | 34 | **ceremony.drop** arc=`chase` hit=`down` reveal=`bloom_center` esc=1 | the kick-driven variant: runners and volleys read as the kick, not the wall |
| 37 | 90.668 | 34 | palette → `voltage` | the variant announces itself in colour, inside the hit's own snap |
| 38 | 94.335 | 35.06 | accent `white_pop` → ceiling, white | off-beat pop rides the kick pattern |
| 39 | 100.335 | 37.10 | accent `unison_hit` → movers+ceiling, white | and-of-3 room hit |
| 40 | 102.335 | 38.06 | accent flash → movers | the movers answer |
| 41 | 106.335 | 39.14 | accent `beam_whip` → lasers | whip into the phrase turn |
| 42 | 106.668 | 40 | moment `triple_pop` | laser triple opens the last phrase of the drop |
| 43 | 110.668 | 41.08 | accent `white_pop` → triangle | the small voice gets one word in |
| 44 | 113.335 | 42.08 | accent `fan_wipe` → lasers | the drop lets go a bar before the music does (bars 42–43 are the 1-bar tail) |

## S6 — Breakdown + Watts interlude (bar 43 / 118.372 s) — 10 cues

**The centerpiece.** The speech IS the trench. Lasers go completely dark for 13 seconds —
then the ONE arrival: a gradient line blooms mid-monologue and holds unchanged.
1–3 events/min; the emptiness is what makes everything else land.

| # | t (s) | bar | fires | why |
|---|---|---|---|---|
| 45 | 114.668 | 43 | look → `deep` | everything falls away with the verified −20 dB low-band collapse; floor line alone |
| 46 | 114.668 | 43 | palette → `dusk` | the monologue's colour, second time — recognition, not repetition |
| 47 | 114.668 | 43 | lasers cue `off` | total laser silence — the show's loudest voice yields the floor entirely |
| 48 | 114.668 | 43 | movers dim 0.35 | a murmur |
| 49 | 114.668 | 43 | ceiling dim 0.25 | embers |
| 50 | 118.372* | 44.06 | movers dim 0.20 | Watts re-enters (drums −72 dB, bass −74 dB) — the room recedes further, to the sound not the bar |
| 51 | 118.372* | 44.06 | ceiling dim 0.12 | near-dark: the voice is the light |
| 52 | 128.001 | 48 | lasers cue `gradient_line` | **THE arrival** — after 13 s of silence one line blooms mid-monologue, timed to the heart of the passage, then holds unchanged. The Prydz move |
| 53 | 128.001 | 48 | lasers dim 0.45 | deep tier: liquid sky, not a show |
| 54 | 136.001 | 51 | moment `heartbeat` (2 bars) | the final dominant phrases land at 135.8/136.8 s — the room's pulse returns before the music does |

## S7 — Music returns (bars 52–60) — 9 cues

Groove again, but **held back**: dims never pass 0.55. Bars 43–68 read as one 67-second
inhale — the trench never fully lifts after the speech.

| # | t (s) | bar | fires | why |
|---|---|---|---|---|
| 55 | 138.668 | 52 | look → `groove` | bass re-enters (+41.9 dB step) 0.37 s after the speech hands over |
| 56 | 138.668 | 52 | palette → `ember` | warmth after the dusk |
| 57 | 138.668 | 52 | lasers cue `auto` | hand the lasers back to the groove ring — variety belongs to the machinery between arrivals |
| 58 | 138.668 | 52 | movers dim 0.55 | cruise-minus: the inhale has begun |
| 59 | 138.668 | 52 | ceiling dim 0.45 | ditto |
| 60 | 144.001 | 54 | moment `call_response` | front asks, floor answers — the room talks to itself again |
| 61 | 149.335 | 56 | moment `fan_wipe` | laser flyover on the phrase turn |
| 62 | 156.001 | 58.08 | accent `white_pop` → ceiling | the per-8-bar fill |
| 63 | 159.668 | 59.14 | accent flash → movers | the and-of-4 into build 2 |

## S8 — Build 2 + the crux (bars 60–68) — 20 cues

Full level-3 ceremony by hand — and then the thing no other track does: the last spoken
line at 179.850, a 0.32 s lowpass gate at 181.013, and the biggest slam in the track.
The room ducks to near-black **for the voice**, the authored blackout rides the gate
exactly, and DROP 2 is the first bright thing in half a minute.

| # | t (s) | bar | fires | why |
|---|---|---|---|---|
| 64 | 160.001 | 60 | look → `lift` | drums re-enter — the last 8 bars of the inhale |
| 65 | 160.001 | 60 | palette → `bloodmoon` | same blood as build 1: the room remembers what this colour precedes |
| 66 | 160.001 | 60 | movers dim 0.70 | up for the rise |
| 67 | 165.335 | 62 | moment `sheet_drop` (2 bars) | the sheet lift — ceremony ≥2's slow reveal |
| 68 | 165.335 | 62 | ceiling dim 0.35 | the trench slide, authored |
| 69 | 170.668 | 64 | movers pose `focus` | −4 bars: all twelve converge over the dancefloor |
| 70 | 170.668 | 64 | ceiling dim 0.25 | deeper |
| 71 | 176.001 | 66 | movers dim 0.50 | −2 bars: light down while the music climbs |
| 72 | 176.001 | 66 | lasers dim 0.50 | the spin ramp reads through a veil |
| 73 | 178.668 | 67 | accent `unison_hit` → movers+ceiling, white | the bass is gated OFF on this exact downbeat (verified) — one white hit as the floor vanishes |
| 74 | 179.850* | 67.07 | movers dim 0.12 | **the final spoken line** — the room holds its breath for the voice |
| 75 | 179.850* | 67.07 | ceiling dim 0.08 | almost nothing |
| 76 | 179.850* | 67.07 | lasers dim 0.00 | nothing competes with the last line |
| 77 | 181.013* | 67.14 | room hold `blackout` 0.31 s | **the gate**: the authored blackout rides the track's own 0.32 s lowpass gate (181.020–181.322) — deterministic dark, released 7 ms before the slam |
| 78 | 181.335 | 68 | movers pose `auto` | release the converge for the slam |
| 79 | 181.335 | 68 | movers dim 1.00 | full |
| 80 | 181.335 | 68 | ceiling dim 1.00 | full |
| 81 | 181.335 | 68 | lasers dim 1.00 | full |
| 82 | 181.335 | 68 | look → `auto` | **v1.1 release**: the canopy body and the tail's `afterglow` belong to the engine — without this the room snaps back to `build_rise` after the biggest burst of the night |
| 83 | 181.335 | 68 | **ceremony.drop** arc=`canopy` hit=`cross` reveal=`ripple_lr` esc=2 gasp | DROP 2 — strongest onset in the track (68 dB high-band jump): crossing canopy, first bright thing in 40 bars |

## S9 — DROP 2A: CANOPY/DEPTH (bars 68–76) — 7 cues

Beams cross overhead, apron washes ride the arc-C fills, one crowd dip. The room
finally uses its depth axis at full size.

| # | t (s) | bar | fires | why |
|---|---|---|---|---|
| 84 | 185.001 | 69.06 | accent `white_pop` → ceiling, white | off-beat pop under the canopy |
| 85 | 186.668 | 70 | moment `crowd_dip` (2 bars) | the front line dives to the apron and back — priced ≤3/night, spent here |
| 86 | 191.001 | 71.10 | accent `unison_hit` → movers+ceiling, white | and-of-3 room hit |
| 87 | 197.001 | 73.14 | accent `beam_whip` → lasers | whip into the phrase turn |
| 88 | 198.335 | 74.06 | accent `white_pop` → ceiling | the ceiling answers |
| 89 | 200.477* | 75.03 | moment `laser_dark` (1 bar) | verified vocal break — bass collapses to −62 dB; the lasers bow out for the voice |
| 90 | 202.501 | 75.15 | accent `white_pop` → triangle | **the verified pickup 16th** (202.4954 s, residual −0.4 ms): the wink before the drag |

## S10 — DROP 2B: the dragged slam (t_s = 202.728) — 8 cues

**The show's thesis statement.** The slam lands 65 ms AFTER bar 76 — real, not a grid
error (the pickup sits exactly on the preceding 16th). The cue is authored at
`t_s = 202.728`; a cue on the bar would fire visibly early. Strobe-arc finale at
escalation 3 — the everything cell. The whole section swings on a triplet-16 grid
(54/103 onsets, measured), so the ride accents sit on the triplet.

| # | t (s) | bar | fires | why |
|---|---|---|---|---|
| 91 | 202.728* | 76.00.4 | **ceremony.drop** arc=`strobe` hit=`scatter` reveal=`front_vs_floor` esc=3 finale | the slam that drags — the light lands with the SOUND, 65 ms off the grid, which is the whole point of timecode |
| 92 | 202.728* | 76.00.4 | palette → `toxic` | the finale's colour steps inside the slam's own snap |
| 93 | 205.779 | 77.02.7 | accent `unison_hit` → movers+ceiling, white | the swung 2nd-triplet the straight grid never touches |
| 94 | 209.112 | 78.06.7 | accent `white_pop` → ceiling | triplet off-beat — the ceiling rides the swing |
| 95 | 212.001 | 79.08 | accent `white_pop` → ceiling | beat-3 pop: the straight beat inside the swing, for contrast |
| 96 | 217.779 | 81.10.7 | accent `beam_whip` → lasers | whip on the triplet and-of-3 |
| 97 | 218.668 | 82 | moment `scissor_arm` (2 bars) | the night's one scissor hero phrase, spent on the finale |
| 98 | 226.335 | 84.14 | accent flash → movers, white | last flash out — the and-of-4 before the voice returns |

## S11 — Outro speech (227.950 s, bars 85–92) — 8 cues

The voice enters at bar 85 **over the still-riding tail — deliberately unacknowledged**
(the track does it, so the room lets it happen). The music falls away *under* him at
227.95 and the room falls **with the music, not the voice** — mid-bar, to the sound.
Third dusk. Third laser silence. Then the liquid sky returns where it began.

| # | t (s) | bar | fires | why |
|---|---|---|---|---|
| 99 | 227.950* | 85.08 | look → `deep` | the verified mid-bar collapse — the room falls with the low band |
| 100 | 227.950* | 85.08 | palette → `dusk` | third time: by now the room's word for Watts |
| 101 | 227.950* | 85.08 | movers dim 0.30 | a murmur |
| 102 | 227.950* | 85.08 | ceiling dim 0.20 | embers |
| 103 | 227.950* | 85.08 | lasers dim 0.00 | the third silence |
| 104 | 234.668 | 88 | lasers cue `ambient_lines` | the liquid sky returns — the same line that opened the night, closing the frame |
| 105 | 234.668 | 88 | lasers dim 0.35 | held low under the last thoughts |
| 106 | 240.001 | 90 | moment `spotlight` (2 bars) | one soft swell as the monologue closes (dominance −0.21 dB at 239.6 s) |

## S12 — Lowpassed tail + the button (bars 92–100.5) — 13 cues

The monologue ends at 245.306 — **22 ms before the bar-92 line, i.e. exactly on the
bar** — and the show marks it by changing on that bar. Mono for the lowpass; the
ceiling leans in with the measured 21 dB swell; at the crest the filter opens and dusk
comes back one last time. Then strip in reverse order of arrival, and the held image
dies into one beat of dark.

| # | t (s) | bar | fires | why |
|---|---|---|---|---|
| 107 | 245.335 | 92 | look → `afterglow` | the monologue's last word lands the section |
| 108 | 245.335 | 92 | palette → `mono` | the lowpass, in colour — the only heavily lowpassed passage gets the only grayscale palette |
| 109 | 245.335 | 92 | movers dim 0.25 | nearly out |
| 110 | 245.335 | 92 | ceiling dim 0.30 | low |
| 111 | 245.335 | 92 | lasers cue `gradient_line` | one line, deep tier — the held image forms |
| 112 | 245.335 | 92 | lasers dim 0.30 | a whisper |
| 113 | 256.001 | 96 | ceiling dim 0.45 | the measured swell begins (low +21 dB over 8 s) — the ceiling leans in with it |
| 114 | 261.335 | 98 | ceiling dim 0.60 | the swell keeps coming |
| 115 | 264.001 | 99 | moment `room_wave` (2 bars) | the verified crest — the filter opens; one last breath down the depth axis |
| 116 | 264.001 | 99 | palette → `dusk` | the monologue's colour closes the record |
| 117 | 266.668 | 100 | movers dim 0.00 | strip in reverse order of arrival |
| 118 | 266.668 | 100 | lasers dim 0.00 | the held image is ceiling embers + triangle |
| 119 | 267.335 | 100.04 | room hold `blackout` 0.65 s | **the button**: the image dies into one beat of dark before the file ends at 268.0 |

`*` = authored OFF-GRID (`at.t_s`) — the cue is written to the SOUND, not the bar line.
All 20 off-grid cues trace to verified landmarks (validator-checked).

---

## Density audit (craft brief: ~120–180 events / 4-min track, caps not targets)

| section | span | cues | rate | brief's law |
|---|---|---|---|---|
| S0–S1 monologue + sub | 0–26.7 s | 8 | arrival clusters only | intro 1 arrival/phrase ✓ |
| S2 groove under speech | 26.7–48 s | 6 | ~1.7/phrase | groove 1–2/phrase + fill ✓ |
| S3 build 1 | 48–69.3 s | 9 | ceremony marks | build 10–14 (level-2: 9) ✓ |
| S4–S5 drop 1 A+B | 69.3–114.7 s | 22 | 4–5 accents/8-bar block (+1 look release) | drop 12–20/16 bars ✓ |
| S6 breakdown + speech | 114.7–138.7 s | 10 | 5 at the boundary, then 5 in 24 s | speech ≤3/min after the boundary cluster ✓ |
| S7 return | 138.7–160 s | 9 | 1–2 arrivals/phrase + fills ✓ |
| S8 build 2 + crux | 160–181.3 s | 20 | full level-3 ceremony + the crux cluster (+1 look release) ✓ |
| S9–S10 drop 2 A+B | 181.3–227.9 s | 15 | ≤5 accents/block, triplet-transcribed ✓ |
| S11 outro speech | 227.9–245.3 s | 8 | boundary cluster + 2 gestures in 17 s ✓ |
| S12 tail + button | 245.3–268 s | 13 | strip + swell + button ✓ |
| **total** | 268 s | **120** | | |

## What is deliberately NOT here

- **No cue at bar 85 (226.662)** where the outro speech enters — the voice arrives over
  the still-riding tail and the room does not flinch; the fall comes 1.3 s later *with
  the music*. The omission is the gesture.
- **No blinks authored in the final build bars** — `build_rise` owns the final-bar
  unison blinks and the final-half-bar strobe; authoring them twice would double-fire.
- **No strobe_rate / speed cues, no strobe_wall** — ≥20 % of the strobe budget stays
  unauthored so the live BIG DROP pad still means something.
- **No APRON pose** (only the priced `crowd_dip` moment) — the arc-C fill machinery
  deploys apron washes itself.
- **Per-beat texture everywhere** — delegated to the cast programs; every cue above is
  an arrival, per the craft law.

## Validator notes (current build)

- `validate` OK, 120 cues, no COVERAGE warning: with `confirm_n: 1` the arm point is
  5.835 s and only 8 of 120 cues (6.7%) sit before it — under the validator's 10% bar,
  and 7 of the 8 are state cues that re-assert at arm.
- All 20 off-grid cues report "authored to the sound" and trace to verified landmarks
  (the two v1.1 look releases are on-grid).
- Anchor 6 (159.997 s) is flagged AMBIGUOUS (rival 0.976): kept deliberately as
  CONFIRM-ONLY — see the anchor table. Anchor 11 (250.0 s) is AMBIGUOUS by design
  (rival 0.996): it confirms the position in the tail but will never re-seed one.
- Expectations sidecar rebuilt under SIG_VERSION 2 (the v1.1 analyzer-stamp
  convention); re-run `python -m show.timecode precompute
  docs/shows/inzo_overthinker.timecode.json` if the WAV or the anchor list ever changes.
- `tests/test_timecode.py` ALL GREEN (10 groups incl. group 9 on the real WAV: all 12
  anchors align on zero, confirm at their authored instants, and the discriminative
  ones re-seed a deliberate 2.5 s error).

> **Note for maintainers:** this sheet is hand-annotated (the "why" column and section
> essays are the designer's). `python -m show.timecode cuesheet --write` regenerates a
> bare mechanical sheet at this same path and would overwrite the annotations — use
> `cuesheet` without `--write` to compare against the file instead.
