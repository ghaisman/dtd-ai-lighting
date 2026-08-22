# Excision, Subtronics - Bunker Buster VIP - the cue sheet

**File:** `docs/shows/excision_bunker_buster.timecode.json` (v1.0,
`authority: exclusive`) - **builder:**
`docs/shows/_build_excision_bunker_buster.py` - **annex:**
`docs/shows/excision_bunker_buster_timeline.json` - **report:**
`logs/gate/author_bunker_report.md`.

145.000 BPM constant, 4/4, downbeat0 0.0000 s, 291.310375 s = **exactly
176 bars**. Bar numbers below are the SHOW's (0-based, bar 0 = the
downbeat); the analyst's annex numbers bars from 1, so annex bar N is
show bar N-1.

## The direction this show was authored under

> "For drops or laser dominated scenes, the movers need to be less
> distracting or even off fully... A mix of fully off and ~4 % silhouette
> maybe with gobos/prisms. **This also means that the lasers should be
> somewhat de-emphasized during other parts of the show. Think slower
> movement, calmer, gradients/tunnels/planes or off sometimes. Then the
> bright fans, beams, chops and scanning come during the drops.**"
> - the user, 2026-08-22

Read as a CONTRAST law. The drops keep everything; the quiet is what was
missing. **Measured: 7.77 laser events per bar inside the drops against
1.30 outside them - a 5.96x contrast ratio** (the law's target is 2.5x),
and on the wire 31.5 laser byte-change events per drop bar against 9.0
per non-drop bar, 3.50x. The lasers are OFF for the first 8 bars, for
both kill bars, for both void bars, for four bars of the breakdown, for
the last 8.3 seconds, and the outro carries ZERO counted laser events.

## The four drops

| rank | drop | slam | family | palette | MOVERS |
|---|---|---|---|---|---|
| r1 | DROP 1 | 61.2414 | THE SHOCKWAVE RINGS - `dashed_circle` / `coarse_dashed_circle` on the growl, `dashed_semicircle` on the crack | bloodmoon (red / pink) | **OFF** (dim 0.0) |
| r2 | DROP 1B | 100.9781 | THE SHRAPNEL - `hourglass` / `diamond`; `thin_plus` | venom (green / cyan) | **0.04 silhouette + `prism_rake`** (pose crown) |
| r3 | DROP 2 | 200.2758 | THE VERTEX FIELD - `pentagon_vertices` / `hexagon_vertices` / `octagon_vertices`; `square_vertices` | inferno (yellow / red) | **OFF** (dim 0.0) |
| r4 | DROP 2B | 240.0008 | THE BUNKER FRAME - `picture_frame` / `four_squares`; `line_of_squares` | candy (pink / yellow) | **0.04 silhouette + `scatter_chase`** (the gobo ring, pose fan) |

Consecutive drops differ, as the direction asks. The two rides inherit
their drop's mover choice, because they are the same drop still playing.

## What the analysis changed about the craft

1. **There are no risers.** The only uplift ramp in the track leads into
   the melodic return, not into a drop; both drops are approached by
   subtraction. So both builds DESCEND - octagon -> pentagon -> triangle,
   and double arch -> arch -> half arch - and nothing rises.
2. **The pre-slam void is a LOW-END void.** Broadband RMS still bursts to
   -13.9 dBFS while 20-150 Hz sits at -70.9, so the starve bars keep a
   thin pair CHOPPING and only the last 1.5 beats are black.
3. **The in-drop sub gate closes on beat 4 of the bar before.** Every
   drop is built on that 4-bar cycle: the beams REST where the sub
   leaves, and the gated bar is where the drop's shape family becomes
   the carrier.
4. **The sub lags the transient by +25.6 ms**, so every hit is authored
   to the kick lane, never to the sub.
5. **Bars 85-168 are a re-render of bars 1-84.** The music plays itself
   twice; the show does not - every mirrored section gets a different
   statement, family, palette and gesture vocabulary.
6. **The wub lane is empty in all four drops** (a demucs separation
   failure the analyst documented). The tick layer answers the KICK and
   the SNARE; the annex's single-method growl supplement is used only to
   decide WHICH voice a cluster is, never to place an instant.
7. **Both drop slams fail the room as anchors.** The ladder ships the
   analyst's 19 room-scored rungs verbatim; the starve bars 1.66 s
   earlier stand in for the slams. Arms at 1.388 s.


## Bar by bar


### intro  (from bar 0, 0:00.00)

| bar | t | STATEMENT | TICKS | GESTURES | MOVERS | BED | WHY |
|---|---|---|---|---|---|---|---|
| 0 | 0:00.00 | DARK - no beam for 8 bars | - | - | - | movers sky + breakdown_drift breathing 0.03-0.12 over 2 bars; ceiling starfield; triangle on one lead note in five | The user's direction, at its strongest: 'lasers off sometimes'. Eight bars of black, then ONE plane that breathes over bars. 0.13 laser events per bar against a cap of 0.5 |
| 1 | 0:01.66 | dark | - | - | - | movers sky + breakdown_drift breathing 0.03-0.12 over 2 bars; ceiling starfield; triangle on one lead note in five | The user's direction, at its strongest: 'lasers off sometimes'. Eight bars of black, then ONE plane that breathes over bars. 0.13 laser events per bar against a cap of 0.5 |
| 2 | 0:03.31 | dark | - | - | - | movers sky + breakdown_drift breathing 0.03-0.12 over 2 bars; ceiling starfield; triangle on one lead note in five | The user's direction, at its strongest: 'lasers off sometimes'. Eight bars of black, then ONE plane that breathes over bars. 0.13 laser events per bar against a cap of 0.5 |
| 3 | 0:04.97 | dark | - | - | - | movers sky + breakdown_drift breathing 0.03-0.12 over 2 bars; ceiling starfield; triangle on one lead note in five | The user's direction, at its strongest: 'lasers off sometimes'. Eight bars of black, then ONE plane that breathes over bars. 0.13 laser events per bar against a cap of 0.5 |
| 4 | 0:06.62 | dark | - | - | - | movers sky + breakdown_drift breathing 0.03-0.12 over 2 bars; ceiling starfield; triangle on one lead note in five | The user's direction, at its strongest: 'lasers off sometimes'. Eight bars of black, then ONE plane that breathes over bars. 0.13 laser events per bar against a cap of 0.5 |
| 5 | 0:08.28 | dark | - | - | - | movers sky + breakdown_drift breathing 0.03-0.12 over 2 bars; ceiling starfield; triangle on one lead note in five | The user's direction, at its strongest: 'lasers off sometimes'. Eight bars of black, then ONE plane that breathes over bars. 0.13 laser events per bar against a cap of 0.5 |
| 6 | 0:09.93 | dark | - | - | - | movers sky + breakdown_drift breathing 0.03-0.12 over 2 bars; ceiling starfield; triangle on one lead note in five | The user's direction, at its strongest: 'lasers off sometimes'. Eight bars of black, then ONE plane that breathes over bars. 0.13 laser events per bar against a cap of 0.5 |
| 7 | 0:11.59 | dark | - | - | - | movers sky + breakdown_drift breathing 0.03-0.12 over 2 bars; ceiling starfield; triangle on one lead note in five | The user's direction, at its strongest: 'lasers off sometimes'. Eight bars of black, then ONE plane that breathes over bars. 0.13 laser events per bar against a cap of 0.5 |
| 8 | 0:13.24 | 13.2414: the blue two_lines PLANE arrives, size 0.28, unison, top of band | - | - | - | movers sky + breakdown_drift breathing 0.03-0.12 over 2 bars; ceiling starfield; triangle on one lead note in five | The user's direction, at its strongest: 'lasers off sometimes'. Eight bars of black, then ONE plane that breathes over bars. 0.13 laser events per bar against a cap of 0.5 |
| 9 | 0:14.90 | the plane held | - | - | - | movers sky + breakdown_drift breathing 0.03-0.12 over 2 bars; ceiling starfield; triangle on one lead note in five | The user's direction, at its strongest: 'lasers off sometimes'. Eight bars of black, then ONE plane that breathes over bars. 0.13 laser events per bar against a cap of 0.5 |
| 10 | 0:16.55 | the plane held | - | - | - | movers sky + breakdown_drift breathing 0.03-0.12 over 2 bars; ceiling starfield; triangle on one lead note in five | The user's direction, at its strongest: 'lasers off sometimes'. Eight bars of black, then ONE plane that breathes over bars. 0.13 laser events per bar against a cap of 0.5 |
| 11 | 0:18.21 | breathes 0.28 -> 0.44 over 2 bars | - | - | - | movers sky + breakdown_drift breathing 0.03-0.12 over 2 bars; ceiling starfield; triangle on one lead note in five | The user's direction, at its strongest: 'lasers off sometimes'. Eight bars of black, then ONE plane that breathes over bars. 0.13 laser events per bar against a cap of 0.5 |
| 12 | 0:19.86 | the plane held | - | - | - | movers sky + breakdown_drift breathing 0.03-0.12 over 2 bars; ceiling starfield; triangle on one lead note in five | the plane holds and contracts on the bar-16 hit - the calm half never answers a note twice |
| 13 | 0:21.52 | the plane held | - | - | - | movers sky + breakdown_drift breathing 0.03-0.12 over 2 bars; ceiling starfield; triangle on one lead note in five | the plane holds and contracts on the bar-16 hit - the calm half never answers a note twice |
| 14 | 0:23.17 | the plane held | - | - | - | movers sky + breakdown_drift breathing 0.03-0.12 over 2 bars; ceiling starfield; triangle on one lead note in five | the plane holds and contracts on the bar-16 hit - the calm half never answers a note twice |
| 15 | 0:24.83 | 24.8276: contracts to 0.24 on the first low hit | - | - | - | movers sky + breakdown_drift breathing 0.03-0.12 over 2 bars; ceiling starfield; triangle on one lead note in five | the plane holds and contracts on the bar-16 hit - the calm half never answers a note twice |

### groove A  (from bar 16, 0:26.48)

| bar | t | STATEMENT | TICKS | GESTURES | MOVERS | BED | WHY |
|---|---|---|---|---|---|---|---|
| 16 | 0:26.48 | 26.4828 THE SUB ARRIVES: the plane goes CYAN, size 0.44, mirror x 0.30 (top of band) | one kick per bar -> a size breath over 0.9 bar | - | - | movers dip chase (3-beat odd cycle) + line_wave; ceiling row_tide pulsing 0.10 -> 0.25; triangle half-time heartbeat | Groove: 1.9 laser events per bar against L17's calm cap of 3.0 and L4's cap of 4.0. One statement, two slow tilts, one wipe and a breath per bar - the room has heard nothing bright yet, which is the whole point of the drops |
| 17 | 0:28.14 | held | one kick per bar -> a size breath over 0.9 bar | - | - | movers dip chase (3-beat odd cycle) + line_wave; ceiling row_tide pulsing 0.10 -> 0.25; triangle half-time heartbeat | Groove: 1.9 laser events per bar against L17's calm cap of 3.0 and L4's cap of 4.0. One statement, two slow tilts, one wipe and a breath per bar - the room has heard nothing bright yet, which is the whole point of the drops |
| 18 | 0:29.79 | held | one kick per bar -> a size breath over 0.9 bar | SLOW ANGLE SWEEP to 0.60 over 1 bar | - | movers dip chase (3-beat odd cycle) + line_wave; ceiling row_tide pulsing 0.10 -> 0.25; triangle half-time heartbeat | Groove: 1.9 laser events per bar against L17's calm cap of 3.0 and L4's cap of 4.0. One statement, two slow tilts, one wipe and a breath per bar - the room has heard nothing bright yet, which is the whole point of the drops |
| 19 | 0:31.45 | held | one kick per bar -> a size breath over 0.9 bar | - | - | movers dip chase (3-beat odd cycle) + line_wave; ceiling row_tide pulsing 0.10 -> 0.25; triangle half-time heartbeat | Groove: 1.9 laser events per bar against L17's calm cap of 3.0 and L4's cap of 4.0. One statement, two slow tilts, one wipe and a breath per bar - the room has heard nothing bright yet, which is the whole point of the drops |
| 20 | 0:33.10 | held | one kick per bar -> a size breath over 0.9 bar | ANGLE SWEEP back to 0.15 over 1 bar | - | movers dip chase (3-beat odd cycle) + line_wave; ceiling row_tide pulsing 0.10 -> 0.25; triangle half-time heartbeat | Groove: 1.9 laser events per bar against L17's calm cap of 3.0 and L4's cap of 4.0. One statement, two slow tilts, one wipe and a breath per bar - the room has heard nothing bright yet, which is the whole point of the drops |
| 21 | 0:34.76 | held | one kick per bar -> a size breath over 0.9 bar | - | - | movers dip chase (3-beat odd cycle) + line_wave; ceiling row_tide pulsing 0.10 -> 0.25; triangle half-time heartbeat | Groove: 1.9 laser events per bar against L17's calm cap of 3.0 and L4's cap of 4.0. One statement, two slow tilts, one wipe and a breath per bar - the room has heard nothing bright yet, which is the whole point of the drops |
| 22 | 0:36.41 | held | one kick per bar -> a size breath over 0.9 bar | WIPE-THROUGH 0.50 over 2 beats | - | movers dip chase (3-beat odd cycle) + line_wave; ceiling row_tide pulsing 0.10 -> 0.25; triangle half-time heartbeat | Groove: 1.9 laser events per bar against L17's calm cap of 3.0 and L4's cap of 4.0. One statement, two slow tilts, one wipe and a breath per bar - the room has heard nothing bright yet, which is the whole point of the drops |

### kill bar  (from bar 23, 0:38.07)

| bar | t | STATEMENT | TICKS | GESTURES | MOVERS | BED | WHY |
|---|---|---|---|---|---|---|---|
| 23 | 0:38.07 | LASERS OUT for the whole bar | - | the rest IS the gesture | - | movers to 0.03; the ceiling white-pops on the transcribed shout (38.159); triangle silent | 'Real darkness: a laser rest of 2+ bars is a legitimate section choice.' The music makes a one-bar hole and puts a shout in it; the light makes the same hole and lets the shout be the event |

### groove A'  (from bar 24, 0:39.72)

| bar | t | STATEMENT | TICKS | GESTURES | MOVERS | BED | WHY |
|---|---|---|---|---|---|---|---|
| 24 | 0:39.72 | 39.7241: seg16 GRADIENT over a 0.20 forward flow, size 0.40 | one kick per bar -> a size breath over 0.85 bar | - | - | movers dip chase + pod_work; ceiling depth_wave; triangle heartbeat | The kick density DOUBLES here and the laser rate does not: the answer to a busier groove is a gradient and a tunnel, not more events. This is the section that buys DROP 1 its size |
| 25 | 0:41.38 | held | one kick per bar -> a size breath over 0.85 bar | - | - | movers dip chase + pod_work; ceiling depth_wave; triangle heartbeat | The kick density DOUBLES here and the laser rate does not: the answer to a busier groove is a gradient and a tunnel, not more events. This is the section that buys DROP 1 its size |
| 26 | 0:43.03 | held | one kick per bar -> a size breath over 0.85 bar | ANGLE SWEEP to 0.45 over a bar | - | movers dip chase + pod_work; ceiling depth_wave; triangle heartbeat | The kick density DOUBLES here and the laser rate does not: the answer to a busier groove is a gradient and a tunnel, not more events. This is the section that buys DROP 1 its size |
| 27 | 0:44.69 | held | one kick per bar -> a size breath over 0.85 bar | - | - | movers dip chase + pod_work; ceiling depth_wave; triangle heartbeat | The kick density DOUBLES here and the laser rate does not: the answer to a busier groove is a gradient and a tunnel, not more events. This is the section that buys DROP 1 its size |
| 28 | 0:46.34 | 46.345: the TUNNEL - segmented_circle at the flat cap, x 0.36 | one kick per bar -> a size breath over 0.85 bar | - | - | movers dip chase + pod_work; ceiling depth_wave; triangle heartbeat | The kick density DOUBLES here and the laser rate does not: the answer to a busier groove is a gradient and a tunnel, not more events. This is the section that buys DROP 1 its size |
| 29 | 0:48.00 | held | one kick per bar -> a size breath over 0.85 bar | - | - | movers dip chase + pod_work; ceiling depth_wave; triangle heartbeat | The kick density DOUBLES here and the laser rate does not: the answer to a busier groove is a gradient and a tunnel, not more events. This is the section that buys DROP 1 its size |
| 30 | 0:49.66 | held | one kick per bar -> a size breath over 0.85 bar | ANGLE SWEEP to 0.20 over a bar | - | movers dip chase + pod_work; ceiling depth_wave; triangle heartbeat | The kick density DOUBLES here and the laser rate does not: the answer to a busier groove is a gradient and a tunnel, not more events. This is the section that buys DROP 1 its size |

### void bar  (from bar 31, 0:51.31)

| bar | t | STATEMENT | TICKS | GESTURES | MOVERS | BED | WHY |
|---|---|---|---|---|---|---|---|
| 31 | 0:51.31 | LASERS OUT | - | - | - | movers 0.02, ceiling 0.06, triangle 0.04 - the whole room goes quiet with the sub | The second full bar of darkness in 30 bars. The build that follows has to arrive out of something |

### build (descending)  (from bar 32, 0:52.97)

| bar | t | STATEMENT | TICKS | GESTURES | MOVERS | BED | WHY |
|---|---|---|---|---|---|---|---|
| 32 | 0:52.97 | 52.9502: OCTAGON (geo 76) at the flat cap 0.50, BLUE, x 0.30 | 1 contraction (0.50 -> 0.42) | - | - | movers 0.08 -> 0.02 over the 4 bars and never rise; ceiling steps down with the filter; triangle 0.12 | THE BUILD DESCENDS. There is no riser anywhere near this drop - the approach is subtraction - so the polygon TIGHTENS instead of a fan opening. 1.5 laser ev/bar in the body against L17's cap of 3.0 |
| 33 | 0:54.62 | held | 1 contraction + 1 x nudge | - | - | movers 0.08 -> 0.02 over the 4 bars and never rise; ceiling steps down with the filter; triangle 0.12 | - |
| 34 | 0:56.28 | PENTAGON at 0.34, x 0.38 | 4 snare-stepped contractions 0.30 -> 0.21 + 2 x converges | - | - | movers 0.08 -> 0.02 over the 4 bars and never rise; ceiling steps down with the filter; triangle 0.12 | the last 2 bars are the APPROACH and are exempt from the calm cap: this is where the show is allowed to accelerate, and it accelerates by SHRINKING |
| 35 | 0:57.93 | TRIANGLE at 0.24, x 0.47 | 8 Hz burst, 4 gate chops on 16ths, 1 contraction, 1 x nudge, black stab on 4 | strobe_burst (2 cycles), black_stab | - | movers 0.08 -> 0.02 over the 4 bars and never rise; ceiling steps down with the filter; triangle 0.12 | octagon -> pentagon -> triangle, 0.50 -> 0.18, and a stutter instead of a lift |

### starve  (from bar 36, 0:59.59)

| bar | t | STATEMENT | TICKS | GESTURES | MOVERS | BED | WHY |
|---|---|---|---|---|---|---|---|
| 36 | 0:59.59 | 59.5857: TWO DASHES, WHITE, 0.30, low (y 0.60), mirror x 0.42 | 4 gate chops on 16ths 0/2/4/6 + one x converge | THE VOID: both heads out 60.621 -> 61.241 (1.5 beats), ending AT the slam | - | all three surfaces dark as STATE for the whole void; the room blackout is released 110 ms before the slam so the white hit is 4 LIT frames | The analyst measured this bar and it is NOT a blackout: the low end is starved, the top keeps chopping. The light does the same - a thin blue pair stuttering over a dead low end - and only the last 1.5 beats are black |

### DROP 1 (r1)  (from bar 37, 1:01.24)

| bar | t | STATEMENT | TICKS | GESTURES | MOVERS | BED | WHY |
|---|---|---|---|---|---|---|---|
| 37 | 1:01.24 | scene CROSSED pink fans behind the void -> WHITE crossed hit 4 LIT frames -> RED at +100 ms -> un-cross at +272 ms -> MIRROR x 0.35 | aperture stab on the beat-2 snare, x punch on the 10th 16th, SHAPE CHOP fan -> dashed_circle on the beat-4 snare (the family announced) | white_hit, color_snap, uncross (0.40 over 0.67 beat), STAIRS 0.35 -> 0.08, 8 Hz burst on the beat-3 snare, yflip cut, black stab - 10 counted laser events in bar 1 | OFF (dim 0.0) for the whole drop | void dark as state -> ceiling WHITE POP + shockwave + 0.25, triangle 0.25, MOVERS OFF; hue ember | THE DROP TEMPLATE bar 1: void -> white X -> colour -> ticks -> geometry on beat 2 -> the snare stab -> the yflip cut -> black. r1's word is the UN-HELD cross. The movers are fully OFF - the user's direction for a laser-dominated scene - so the room's only voice is the beams |
| 38 | 1:02.90 | CARRIER A: fan pair x 0.25 at y 0.70, aperture 0.35 | every unanswered kick/snare cluster: a growl under it -> APERTURE STAB at the note's own loudness (up from 0.35 on the fans, DOWN from 0.50 on the rings) or a SHAPE CHOP to the family; a crack alone -> gate chop on alternating heads, x punch, or a VERTEX SNAP to dashed_semicircle | - / a rest in the music's own gap every 2 bars | OFF (0.0) | ceiling answers beats 1/3 (re-phased every 3 beats: the odd cycle), triangle answers 2/4; the movers are dark | the ride begins - the bass owns the aperture and the crack owns the gate; 8 laser events a bar against L4's cap of 12, against 1.9 in the groove that preceded it |
| 39 | 1:04.55 | held | every unanswered kick/snare cluster: a growl under it -> APERTURE STAB at the note's own loudness (up from 0.35 on the fans, DOWN from 0.50 on the rings) or a SHAPE CHOP to the family; a crack alone -> gate chop on alternating heads, x punch, or a VERTEX SNAP to dashed_semicircle | WIPE-THROUGH 0.6 span (the heads pass through each other) / REST at the sub-gate close 65.820 / a rest in the music's own gap every 2 bars | OFF (0.0) | ceiling answers beats 1/3 (re-phased every 3 beats: the odd cycle), triangle answers 2/4; the movers are dark | - |
| 40 | 1:06.21 | GATED BAR -> CARRIER B: THE SHOCKWAVE RINGS (dashed_circle) at the cap 0.50, top of band, x 0.36 | every unanswered kick/snare cluster: a growl under it -> APERTURE STAB at the note's own loudness (up from 0.35 on the fans, DOWN from 0.50 on the rings) or a SHAPE CHOP to the family; a crack alone -> gate chop on alternating heads, x punch, or a VERTEX SNAP to dashed_semicircle | - / a rest in the music's own gap every 2 bars | OFF (0.0) | ceiling answers beats 1/3 (re-phased every 3 beats: the odd cycle), triangle answers 2/4; the movers are dark | the music's OWN 4-bar cycle: the sub gate closes on beat 4 of the bar before, so the beams REST there and the family takes over the bar the sub is missing from. The rings ARE the drop, not a flicker on a fan |
| 41 | 1:07.86 | held | every unanswered kick/snare cluster: a growl under it -> APERTURE STAB at the note's own loudness (up from 0.35 on the fans, DOWN from 0.50 on the rings) or a SHAPE CHOP to the family; a crack alone -> gate chop on alternating heads, x punch, or a VERTEX SNAP to dashed_semicircle | yflip cut on the snare / a rest in the music's own gap every 2 bars | OFF (0.0) | ceiling answers beats 1/3 (re-phased every 3 beats: the odd cycle), triangle answers 2/4; the movers are dark | - |
| 42 | 1:09.52 | PINK (colour event); FAN PAIR again, x 0.42, y 0.70 | every unanswered kick/snare cluster: a growl under it -> APERTURE STAB at the note's own loudness (up from 0.35 on the fans, DOWN from 0.50 on the rings) or a SHAPE CHOP to the family; a crack alone -> gate chop on alternating heads, x punch, or a VERTEX SNAP to dashed_semicircle | - / a rest in the music's own gap every 2 bars | OFF (0.0) | ceiling answers beats 1/3 (re-phased every 3 beats: the odd cycle), triangle answers 2/4; the movers are dark | - |
| 43 | 1:11.17 | held | every unanswered kick/snare cluster: a growl under it -> APERTURE STAB at the note's own loudness (up from 0.35 on the fans, DOWN from 0.50 on the rings) or a SHAPE CHOP to the family; a crack alone -> gate chop on alternating heads, x punch, or a VERTEX SNAP to dashed_semicircle | REST at the second sub-gate close / a rest in the music's own gap every 2 bars | OFF (0.0) | ceiling answers beats 1/3 (re-phased every 3 beats: the odd cycle), triangle answers 2/4; the movers are dark | - |
| 44 | 1:12.83 | GATED BAR -> CARRIER B': coarse_dashed_circle, x 0.30 | every unanswered kick/snare cluster: a growl under it -> APERTURE STAB at the note's own loudness (up from 0.35 on the fans, DOWN from 0.50 on the rings) or a SHAPE CHOP to the family; a crack alone -> gate chop on alternating heads, x punch, or a VERTEX SNAP to dashed_semicircle | - / a rest in the music's own gap every 2 bars | OFF (0.0) | ceiling answers beats 1/3 (re-phased every 3 beats: the odd cycle), triangle answers 2/4; the movers are dark | - |
| 45 | 1:14.48 | SYMMETRY: UNISON - one ring, double brightness | every unanswered kick/snare cluster: a growl under it -> APERTURE STAB at the note's own loudness (up from 0.35 on the fans, DOWN from 0.50 on the rings) or a SHAPE CHOP to the family; a crack alone -> gate chop on alternating heads, x punch, or a VERTEX SNAP to dashed_semicircle | - / a rest in the music's own gap every 2 bars | OFF (0.0) | ceiling answers beats 1/3 (re-phased every 3 beats: the odd cycle), triangle answers 2/4; the movers are dark | unison is the loudest thing a pair can say without crossing - and it is saved for the middle of the drop |
| 46 | 1:16.14 | MIRROR again, fan pair x 0.28, RED | every unanswered kick/snare cluster: a growl under it -> APERTURE STAB at the note's own loudness (up from 0.35 on the fans, DOWN from 0.50 on the rings) or a SHAPE CHOP to the family; a crack alone -> gate chop on alternating heads, x punch, or a VERTEX SNAP to dashed_semicircle | - / a rest in the music's own gap every 2 bars | OFF (0.0) | ceiling answers beats 1/3 (re-phased every 3 beats: the odd cycle), triangle answers 2/4; the movers are dark | - |
| 47 | 1:17.79 | held | every unanswered kick/snare cluster: a growl under it -> APERTURE STAB at the note's own loudness (up from 0.35 on the fans, DOWN from 0.50 on the rings) or a SHAPE CHOP to the family; a crack alone -> gate chop on alternating heads, x punch, or a VERTEX SNAP to dashed_semicircle | WIPE-THROUGH 0.55 / REST at the third gate close / a rest in the music's own gap every 2 bars | OFF (0.0) | ceiling answers beats 1/3 (re-phased every 3 beats: the odd cycle), triangle answers 2/4; the movers are dark | - |
| 48 | 1:19.45 | HERO: the CROSSED X on the WIDE FAN, y 0.85 / 0.41 | every unanswered kick/snare cluster: a growl under it -> APERTURE STAB at the note's own loudness (up from 0.35 on the fans, DOWN from 0.50 on the rings) or a SHAPE CHOP to the family; a crack alone -> gate chop on alternating heads, x punch, or a VERTEX SNAP to dashed_semicircle | - / a rest in the music's own gap every 2 bars | OFF (0.0) | ceiling answers beats 1/3 (re-phased every 3 beats: the odd cycle), triangle answers 2/4; the movers are dark | crossed is reserved for impacts and hero bars; the wide fan is the largest visible change this fixture has, and it arrives on the third gate close |
| 49 | 1:21.10 | held | every unanswered kick/snare cluster: a growl under it -> APERTURE STAB at the note's own loudness (up from 0.35 on the fans, DOWN from 0.50 on the rings) or a SHAPE CHOP to the family; a crack alone -> gate chop on alternating heads, x punch, or a VERTEX SNAP to dashed_semicircle | 8 Hz burst under the held X / a rest in the music's own gap every 2 bars | OFF (0.0) | ceiling answers beats 1/3 (re-phased every 3 beats: the odd cycle), triangle answers 2/4; the movers are dark | - |
| 50 | 1:22.76 | released to MIRROR x 0.32 for the fill | every unanswered kick/snare cluster: a growl under it -> APERTURE STAB at the note's own loudness (up from 0.35 on the fans, DOWN from 0.50 on the rings) or a SHAPE CHOP to the family; a crack alone -> gate chop on alternating heads, x punch, or a VERTEX SNAP to dashed_semicircle | - / a rest in the music's own gap every 2 bars | OFF (0.0) | ceiling answers beats 1/3 (re-phased every 3 beats: the odd cycle), triangle answers 2/4; the movers are dark | - |
| 51 | 1:24.41 | held | every unanswered kick/snare cluster: a growl under it -> APERTURE STAB at the note's own loudness (up from 0.35 on the fans, DOWN from 0.50 on the rings) or a SHAPE CHOP to the family; a crack alone -> gate chop on alternating heads, x punch, or a VERTEX SNAP to dashed_semicircle | STAIRS 0.10 -> 0.46 (the fill) / a rest in the music's own gap every 2 bars | OFF (0.0) | ceiling answers beats 1/3 (re-phased every 3 beats: the odd cycle), triangle answers 2/4; the movers are dark | the fill: stairs + chops, then the ride |

### DROP 1 RIDE  (from bar 52, 1:26.07)

| bar | t | STATEMENT | TICKS | GESTURES | MOVERS | BED | WHY |
|---|---|---|---|---|---|---|---|
| 52 | 1:26.07 | 86.069: fans narrow to x 0.34, PINK | the WUB LANE publishes here (24 voted onsets), so the bass takes the aperture back by right; the crack keeps the gate | - / a rest every 2 bars | OFF (0.0) - the same choice as DROP 1, because it is the same drop | ceiling/triangle rhythm echo only | The ride is the drop breathing, not a second slam: the same family, a smaller picture, opposed heads and a canon - vocabulary the impact did not spend |
| 53 | 1:27.72 | held | the WUB LANE publishes here (24 voted onsets), so the bass takes the aperture back by right; the crack keeps the gate | - / a rest every 2 bars | OFF (0.0) - the same choice as DROP 1, because it is the same drop | ceiling/triangle rhythm echo only | The ride is the drop breathing, not a second slam: the same family, a smaller picture, opposed heads and a canon - vocabulary the impact did not spend |
| 54 | 1:29.38 | CARRIER: dashed_semicircle at the cap 0.50, top | the WUB LANE publishes here (24 voted onsets), so the bass takes the aperture back by right; the crack keeps the gate | - / a rest every 2 bars | OFF (0.0) - the same choice as DROP 1, because it is the same drop | ceiling/triangle rhythm echo only | The ride is the drop breathing, not a second slam: the same family, a smaller picture, opposed heads and a canon - vocabulary the impact did not spend |
| 55 | 1:31.03 | held | the WUB LANE publishes here (24 voted onsets), so the bass takes the aperture back by right; the crack keeps the gate | CANON, R an eighth late for 2 bars / a rest every 2 bars | OFF (0.0) - the same choice as DROP 1, because it is the same drop | ceiling/triangle rhythm echo only | The ride is the drop breathing, not a second slam: the same family, a smaller picture, opposed heads and a canon - vocabulary the impact did not spend |
| 56 | 1:32.69 | fan pair RED at x 0.26, OPPOSED | the WUB LANE publishes here (24 voted onsets), so the bass takes the aperture back by right; the crack keeps the gate | - / a rest every 2 bars | OFF (0.0) - the same choice as DROP 1, because it is the same drop | ceiling/triangle rhythm echo only | The ride is the drop breathing, not a second slam: the same family, a smaller picture, opposed heads and a canon - vocabulary the impact did not spend |
| 57 | 1:34.34 | held | the WUB LANE publishes here (24 voted onsets), so the bass takes the aperture back by right; the crack keeps the gate | WIPE-THROUGH 0.5 / a rest every 2 bars | OFF (0.0) - the same choice as DROP 1, because it is the same drop | ceiling/triangle rhythm echo only | The ride is the drop breathing, not a second slam: the same family, a smaller picture, opposed heads and a canon - vocabulary the impact did not spend |
| 58 | 1:36.00 | MIRROR x 0.30 into the kill | the WUB LANE publishes here (24 voted onsets), so the bass takes the aperture back by right; the crack keeps the gate | - / a rest every 2 bars | OFF (0.0) - the same choice as DROP 1, because it is the same drop | ceiling/triangle rhythm echo only | The ride is the drop breathing, not a second slam: the same family, a smaller picture, opposed heads and a canon - vocabulary the impact did not spend |

### kill + refill (the 1B approach)  (from bar 59, 1:37.66)

| bar | t | STATEMENT | TICKS | GESTURES | MOVERS | BED | WHY |
|---|---|---|---|---|---|---|---|
| 59 | 1:37.66 | 97.6552: thin CYAN pair, 0.22, low, converged x 0.44 | one contraction on the kick; the beams out for half the bar | - | 0.05 | ceiling 0.10 and stepping; triangle marks the bars | Two bars = all approach, so L17's calm cap does not apply - but the approach still SUBTRACTS, because this track has no risers |
| 60 | 1:39.31 | 99.3107: re-lights CYAN at 0.26 | 6 gate chops on the transcribed snare ROLL, alternating heads, then a contraction to 0.14 | THE VOID: 300 ms of black ending AT the slam | 0.05 -> 0 in the void | dark as state through the void; blackout released 110 ms early | The roll IS the riser on this track. The beams chop it head to head, contract, and then the void takes the last two hits |

### DROP 1B (r2)  (from bar 61, 1:40.97)

| bar | t | STATEMENT | TICKS | GESTURES | MOVERS | BED | WHY |
|---|---|---|---|---|---|---|---|
| 61 | 1:40.97 | scene CROSSED cyan fans -> WHITE crossed hit -> GREEN at +100 ms -> THE CROSS IS HELD to beat 4.4 | 4 aperture stabs, an x punch, and the SHAPE CHOP fan -> HOURGLASS (the family announced) - all on transcribed kicks and snares | white_hit, color_snap, FAN BOUNCE (r2's new word), 8 Hz burst on beat 3, yflip cut on beat 4, LATE un-cross at beat 4.4, black stab - 15 counted laser events in bar 1 against r1's 13 | 0.04 SILHOUETTE under prism_rake, pose crown | void dark -> ceiling white pop + beat_bloom; movers at the silhouette with the PRISM (the mid heads clamp the prism band in the fixture, so a program cannot command a banned one) | Rank 2 escalates by VOCABULARY, not by volume: the held cross, the fan bounce and the late un-cross are all words r1 did not spend, and the movers change from OFF to a prism silhouette so consecutive drops differ - the user's mix, exactly |
| 62 | 1:42.62 | CARRIER A: fan pair x 0.28, y 0.70 | growl -> aperture stab or a SHAPE CHOP to hourglass/diamond; crack -> gate chop, x punch or a SNAP to thin_plus | - / a rest every 2 bars | 0.04 silhouette + prism_rake | ceiling beats 1/3 on a 3-beat odd cycle, triangle 2/4; the mover silhouette breathes 0.04 -> 0.01 | - |
| 63 | 1:44.28 | held | growl -> aperture stab or a SHAPE CHOP to hourglass/diamond; crack -> gate chop, x punch or a SNAP to thin_plus | WIPE-THROUGH 0.6 / REST at the gate close / a rest every 2 bars | 0.04 silhouette + prism_rake | ceiling beats 1/3 on a 3-beat odd cycle, triangle 2/4; the mover silhouette breathes 0.04 -> 0.01 | - |
| 64 | 1:45.93 | GATED -> CARRIER B: HOURGLASS at the cap 0.50, top | growl -> aperture stab or a SHAPE CHOP to hourglass/diamond; crack -> gate chop, x punch or a SNAP to thin_plus | - / a rest every 2 bars | 0.04 silhouette + prism_rake | ceiling beats 1/3 on a 3-beat odd cycle, triangle 2/4; the mover silhouette breathes 0.04 -> 0.01 | the family carries the gated bar again - but a DIFFERENT family, so the second drop of the pair is not the first one repainted |
| 65 | 1:47.59 | held | growl -> aperture stab or a SHAPE CHOP to hourglass/diamond; crack -> gate chop, x punch or a SNAP to thin_plus | - / a rest every 2 bars | 0.04 silhouette + prism_rake | ceiling beats 1/3 on a 3-beat odd cycle, triangle 2/4; the mover silhouette breathes 0.04 -> 0.01 | - |
| 66 | 1:49.24 | COLOUR EVENT: the SEG16 GRADIENT over a 0.28 flow | growl -> aperture stab or a SHAPE CHOP to hourglass/diamond; crack -> gate chop, x punch or a SNAP to thin_plus | - / a rest every 2 bars | 0.04 silhouette + prism_rake | ceiling beats 1/3 on a 3-beat odd cycle, triangle 2/4; the mover silhouette breathes 0.04 -> 0.01 | the seg16 gradient is r2's colour word: the bank moves and the geometry does not |
| 67 | 1:50.90 | held | growl -> aperture stab or a SHAPE CHOP to hourglass/diamond; crack -> gate chop, x punch or a SNAP to thin_plus | REST at the second gate close / a rest every 2 bars | 0.04 silhouette + prism_rake | ceiling beats 1/3 on a 3-beat odd cycle, triangle 2/4; the mover silhouette breathes 0.04 -> 0.01 | - |
| 68 | 1:52.55 | GATED -> CARRIER B': DIAMOND, green | growl -> aperture stab or a SHAPE CHOP to hourglass/diamond; crack -> gate chop, x punch or a SNAP to thin_plus | - / a rest every 2 bars | 0.04 silhouette + prism_rake | ceiling beats 1/3 on a 3-beat odd cycle, triangle 2/4; the mover silhouette breathes 0.04 -> 0.01 | - |
| 69 | 1:54.21 | held | growl -> aperture stab or a SHAPE CHOP to hourglass/diamond; crack -> gate chop, x punch or a SNAP to thin_plus | CANON, 4 bars / a rest every 2 bars | 0.04 silhouette + prism_rake | ceiling beats 1/3 on a 3-beat odd cycle, triangle 2/4; the mover silhouette breathes 0.04 -> 0.01 | canon for four bars - long enough that the room reads two heads answering each other, not one head twice |
| 70 | 1:55.86 | fan pair CYAN x 0.26 under the canon | growl -> aperture stab or a SHAPE CHOP to hourglass/diamond; crack -> gate chop, x punch or a SNAP to thin_plus | - / a rest every 2 bars | 0.04 silhouette + prism_rake | ceiling beats 1/3 on a 3-beat odd cycle, triangle 2/4; the mover silhouette breathes 0.04 -> 0.01 | - |
| 71 | 1:57.52 | held | growl -> aperture stab or a SHAPE CHOP to hourglass/diamond; crack -> gate chop, x punch or a SNAP to thin_plus | REST at the third gate close / a rest every 2 bars | 0.04 silhouette + prism_rake | ceiling beats 1/3 on a 3-beat odd cycle, triangle 2/4; the mover silhouette breathes 0.04 -> 0.01 | - |
| 72 | 1:59.17 | HERO: CROSSED X on the WIDE FAN, y 0.85 / 0.41 | growl -> aperture stab or a SHAPE CHOP to hourglass/diamond; crack -> gate chop, x punch or a SNAP to thin_plus | - / a rest every 2 bars | 0.04 silhouette + prism_rake | ceiling beats 1/3 on a 3-beat odd cycle, triangle 2/4; the mover silhouette breathes 0.04 -> 0.01 | - |
| 73 | 2:00.83 | held | growl -> aperture stab or a SHAPE CHOP to hourglass/diamond; crack -> gate chop, x punch or a SNAP to thin_plus | 8 Hz burst under the X / a rest every 2 bars | 0.04 silhouette + prism_rake | ceiling beats 1/3 on a 3-beat odd cycle, triangle 2/4; the mover silhouette breathes 0.04 -> 0.01 | - |
| 74 | 2:02.48 | MIRROR x 0.32 for the fill | growl -> aperture stab or a SHAPE CHOP to hourglass/diamond; crack -> gate chop, x punch or a SNAP to thin_plus | - / a rest every 2 bars | 0.04 silhouette + prism_rake | ceiling beats 1/3 on a 3-beat odd cycle, triangle 2/4; the mover silhouette breathes 0.04 -> 0.01 | - |
| 75 | 2:04.14 | held | growl -> aperture stab or a SHAPE CHOP to hourglass/diamond; crack -> gate chop, x punch or a SNAP to thin_plus | STAIRS + black stab / a rest every 2 bars | 0.04 silhouette + prism_rake | ceiling beats 1/3 on a 3-beat odd cycle, triangle 2/4; the mover silhouette breathes 0.04 -> 0.01 | - |

### breakdown  (from bar 76, 2:05.79)

| bar | t | STATEMENT | TICKS | GESTURES | MOVERS | BED | WHY |
|---|---|---|---|---|---|---|---|
| 76 | 2:05.79 | LASERS OUT for four bars | - | - | 0.03 + breakdown_drift, pose sky | ceiling embers at 0.06; triangle rises WITH the riser (the lasers deliberately do not) | 0.50 laser events per bar against L17's cap of 1.5, and four whole bars of black. This is the longest rest in the show and it is what buys DROP 2 its size 60 seconds later |
| 77 | 2:07.45 | held | - | - | 0.03 + breakdown_drift, pose sky | ceiling embers at 0.06; triangle rises WITH the riser (the lasers deliberately do not) | 0.50 laser events per bar against L17's cap of 1.5, and four whole bars of black. This is the longest rest in the show and it is what buys DROP 2 its size 60 seconds later |
| 78 | 2:09.10 | held | - | - | 0.03 + breakdown_drift, pose sky | ceiling embers at 0.06; triangle rises WITH the riser (the lasers deliberately do not) | 0.50 laser events per bar against L17's cap of 1.5, and four whole bars of black. This is the longest rest in the show and it is what buys DROP 2 its size 60 seconds later |
| 79 | 2:10.76 | held | - | - | 0.03 + breakdown_drift, pose sky | ceiling embers at 0.06; triangle rises WITH the riser (the lasers deliberately do not) | 0.50 laser events per bar against L17's cap of 1.5, and four whole bars of black. This is the longest rest in the show and it is what buys DROP 2 its size 60 seconds later |
| 80 | 2:12.41 | 132.414: one cyan TUNNEL (two_lines), 0.20, unison, still | - | - | 0.03 + breakdown_drift, pose sky | ceiling embers at 0.06; triangle rises WITH the riser (the lasers deliberately do not) | 0.50 laser events per bar against L17's cap of 1.5, and four whole bars of black. This is the longest rest in the show and it is what buys DROP 2 its size 60 seconds later |
| 81 | 2:14.07 | breathes 0.20 -> 0.34 over 2 bars | - | - | 0.03 + breakdown_drift, pose sky | ceiling embers at 0.06; triangle rises WITH the riser (the lasers deliberately do not) | 0.50 laser events per bar against L17's cap of 1.5, and four whole bars of black. This is the longest rest in the show and it is what buys DROP 2 its size 60 seconds later |
| 82 | 2:15.72 | held | - | SLOW ANGLE SWEEP to 0.35 over a bar | 0.03 + breakdown_drift, pose sky | ceiling embers at 0.06; triangle rises WITH the riser (the lasers deliberately do not) | 0.50 laser events per bar against L17's cap of 1.5, and four whole bars of black. This is the longest rest in the show and it is what buys DROP 2 its size 60 seconds later |
| 83 | 2:17.38 | contracts to 0.16 as the riser starts | - | - | 0.03 + breakdown_drift, pose sky | ceiling embers at 0.06; triangle rises WITH the riser (the lasers deliberately do not) | 0.50 laser events per bar against L17's cap of 1.5, and four whole bars of black. This is the longest rest in the show and it is what buys DROP 2 its size 60 seconds later |

### melodic return  (from bar 84, 2:19.03)

| bar | t | STATEMENT | TICKS | GESTURES | MOVERS | BED | WHY |
|---|---|---|---|---|---|---|---|
| 84 | 2:19.03 | 139.0345: SEG32 GRADIENT tunnel, 0.30, unison, flow 0.22 | - | - | 0.10 bed, drift, pose auto | movers/ceiling breathe over 2 bars; triangle marks the cycle | 0.38 laser events per bar against L17's ambient cap of 1.0. The music has 14 onsets per bar here and the show answers three of them in eight bars - that is the direction |
| 85 | 2:20.69 | held | - | - | 0.10 bed, drift, pose auto | movers/ceiling breathe over 2 bars; triangle marks the cycle | 0.38 laser events per bar against L17's ambient cap of 1.0. The music has 14 onsets per bar here and the show answers three of them in eight bars - that is the direction |
| 86 | 2:22.34 | breathes 0.30 -> 0.46 and back over SIX bars - CH8 never stops moving | - | - | 0.10 bed, drift, pose auto | movers/ceiling breathe over 2 bars; triangle marks the cycle | 0.38 laser events per bar against L17's ambient cap of 1.0. The music has 14 onsets per bar here and the show answers three of them in eight bars - that is the direction |
| 87 | 2:24.00 | held | - | - | 0.10 bed, drift, pose auto | movers/ceiling breathe over 2 bars; triangle marks the cycle | 0.38 laser events per bar against L17's ambient cap of 1.0. The music has 14 onsets per bar here and the show answers three of them in eight bars - that is the direction |
| 88 | 2:25.66 | held | - | SLOW ANGLE SWEEP to 0.55 | 0.10 bed, drift, pose auto | movers/ceiling breathe over 2 bars; triangle marks the cycle | 0.38 laser events per bar against L17's ambient cap of 1.0. The music has 14 onsets per bar here and the show answers three of them in eight bars - that is the direction |
| 89 | 2:27.31 | held | - | - | 0.10 bed, drift, pose auto | movers/ceiling breathe over 2 bars; triangle marks the cycle | 0.38 laser events per bar against L17's ambient cap of 1.0. The music has 14 onsets per bar here and the show answers three of them in eight bars - that is the direction |
| 90 | 2:28.97 | still falling, ~0.34 | - | - | 0.10 bed, drift, pose auto | movers/ceiling breathe over 2 bars; triangle marks the cycle | 0.38 laser events per bar against L17's ambient cap of 1.0. The music has 14 onsets per bar here and the show answers three of them in eight bars - that is the direction |
| 91 | 2:30.62 | held | - | - | 0.10 bed, drift, pose auto | movers/ceiling breathe over 2 bars; triangle marks the cycle | 0.38 laser events per bar against L17's ambient cap of 1.0. The music has 14 onsets per bar here and the show answers three of them in eight bars - that is the direction |

### melodic / lead  (from bar 92, 2:32.28)

| bar | t | STATEMENT | TICKS | GESTURES | MOVERS | BED | WHY |
|---|---|---|---|---|---|---|---|
| 92 | 2:32.28 | 152.276: the RING (ellipse) at 0.44, unison, seg32 | ONE lead note per bar -> a size breath over 0.8 bar | - | 0.10 bed, line_wave | movers/ceiling breathe; triangle on the 2-bar cycle | 1.3 laser events per bar against L17's calm cap of 3.0 - the lead is playing nine notes a bar and the lasers answer one |
| 93 | 2:33.93 | held | ONE lead note per bar -> a size breath over 0.8 bar | - | 0.10 bed, line_wave | movers/ceiling breathe; triangle on the 2-bar cycle | 1.3 laser events per bar against L17's calm cap of 3.0 - the lead is playing nine notes a bar and the lasers answer one |
| 94 | 2:35.59 | held | ONE lead note per bar -> a size breath over 0.8 bar | ANGLE SWEEP to 0.20 | 0.10 bed, line_wave | movers/ceiling breathe; triangle on the 2-bar cycle | 1.3 laser events per bar against L17's calm cap of 3.0 - the lead is playing nine notes a bar and the lasers answer one |
| 95 | 2:37.24 | held | ONE lead note per bar -> a size breath over 0.8 bar | - | 0.10 bed, line_wave | movers/ceiling breathe; triangle on the 2-bar cycle | 1.3 laser events per bar against L17's calm cap of 3.0 - the lead is playing nine notes a bar and the lasers answer one |
| 96 | 2:38.90 | 158.897: CYAN, mirror, x 0.38 | ONE lead note per bar -> a size breath over 0.8 bar | - | 0.10 bed, line_wave | movers/ceiling breathe; triangle on the 2-bar cycle | 1.3 laser events per bar against L17's calm cap of 3.0 - the lead is playing nine notes a bar and the lasers answer one |
| 97 | 2:40.55 | held | ONE lead note per bar -> a size breath over 0.8 bar | ANGLE SWEEP to 0.60 | 0.10 bed, line_wave | movers/ceiling breathe; triangle on the 2-bar cycle | 1.3 laser events per bar against L17's calm cap of 3.0 - the lead is playing nine notes a bar and the lasers answer one |
| 98 | 2:42.21 | held | ONE lead note per bar -> a size breath over 0.8 bar | - | 0.10 bed, line_wave | movers/ceiling breathe; triangle on the 2-bar cycle | 1.3 laser events per bar against L17's calm cap of 3.0 - the lead is playing nine notes a bar and the lasers answer one |

### lift  (from bar 99, 2:43.86)

| bar | t | STATEMENT | TICKS | GESTURES | MOVERS | BED | WHY |
|---|---|---|---|---|---|---|---|
| 99 | 2:43.86 | 163.862: converged BLUE fan pair, 0.30, low | 4 gate chops on the transcribed snares + one contraction | - | 0.10 | ceiling steps up once | A 1-bar build is all approach, so it is allowed to accelerate - and one bar of blue stutter is exactly how much lift this one-bar figure asks for |

### groove B  (from bar 100, 2:45.52)

| bar | t | STATEMENT | TICKS | GESTURES | MOVERS | BED | WHY |
|---|---|---|---|---|---|---|---|
| 100 | 2:45.52 | 165.517: TWO WIDE RECTANGLES (depth), BLUE, 0.46, x 0.34 | one kick per bar -> a size breath | - | 0.10 bed, pod_work | movers dip chase, ceiling row_tide, triangle heartbeat | The music is bit-for-bit the groove from 139 seconds ago. The show is not: groove A was one wide plane breathing, this is two stacked planes tilting. 1.4 laser ev/bar either way |
| 101 | 2:47.17 | held | one kick per bar -> a size breath | - | 0.10 bed, pod_work | movers dip chase, ceiling row_tide, triangle heartbeat | The music is bit-for-bit the groove from 139 seconds ago. The show is not: groove A was one wide plane breathing, this is two stacked planes tilting. 1.4 laser ev/bar either way |
| 102 | 2:48.83 | held | one kick per bar -> a size breath | ANGLE SWEEP to 0.50 | 0.10 bed, pod_work | movers dip chase, ceiling row_tide, triangle heartbeat | The music is bit-for-bit the groove from 139 seconds ago. The show is not: groove A was one wide plane breathing, this is two stacked planes tilting. 1.4 laser ev/bar either way |
| 103 | 2:50.48 | held | one kick per bar -> a size breath | - | 0.10 bed, pod_work | movers dip chase, ceiling row_tide, triangle heartbeat | The music is bit-for-bit the groove from 139 seconds ago. The show is not: groove A was one wide plane breathing, this is two stacked planes tilting. 1.4 laser ev/bar either way |
| 104 | 2:52.14 | held | one kick per bar -> a size breath | - | 0.10 bed, pod_work | movers dip chase, ceiling row_tide, triangle heartbeat | The music is bit-for-bit the groove from 139 seconds ago. The show is not: groove A was one wide plane breathing, this is two stacked planes tilting. 1.4 laser ev/bar either way |
| 105 | 2:53.79 | held | one kick per bar -> a size breath | ANGLE SWEEP to 0.10 | 0.10 bed, pod_work | movers dip chase, ceiling row_tide, triangle heartbeat | The music is bit-for-bit the groove from 139 seconds ago. The show is not: groove A was one wide plane breathing, this is two stacked planes tilting. 1.4 laser ev/bar either way |
| 106 | 2:55.45 | held | one kick per bar -> a size breath | WIPE-THROUGH 0.45 | 0.10 bed, pod_work | movers dip chase, ceiling row_tide, triangle heartbeat | The music is bit-for-bit the groove from 139 seconds ago. The show is not: groove A was one wide plane breathing, this is two stacked planes tilting. 1.4 laser ev/bar either way |

### kill bar 2  (from bar 107, 2:57.10)

| bar | t | STATEMENT | TICKS | GESTURES | MOVERS | BED | WHY |
|---|---|---|---|---|---|---|---|
| 107 | 2:57.10 | LASERS OUT for the whole bar | - | the rest IS the gesture | 0.03 | the ceiling white-pops on the transcribed shout | Second full bar of darkness. Two kill bars, two holes, and the room learns that a hole in this track means a hole in the light |

### groove B'  (from bar 108, 2:58.76)

| bar | t | STATEMENT | TICKS | GESTURES | MOVERS | BED | WHY |
|---|---|---|---|---|---|---|---|
| 108 | 2:58.76 | 178.759: DASHED ELLIPSE + the SEG32 river, 0.44 | one kick per bar -> a size breath | - | 0.10 bed, line_wave | movers dip chase, ceiling depth_wave, triangle heartbeat | The kick density doubles again and the laser rate does not. Nine bars of the loudest half of this track are about to arrive and the room has been quiet for a minute |
| 109 | 3:00.41 | held | one kick per bar -> a size breath | - | 0.10 bed, line_wave | movers dip chase, ceiling depth_wave, triangle heartbeat | The kick density doubles again and the laser rate does not. Nine bars of the loudest half of this track are about to arrive and the room has been quiet for a minute |
| 110 | 3:02.07 | held | one kick per bar -> a size breath | ANGLE SWEEP to 0.40 | 0.10 bed, line_wave | movers dip chase, ceiling depth_wave, triangle heartbeat | The kick density doubles again and the laser rate does not. Nine bars of the loudest half of this track are about to arrive and the room has been quiet for a minute |
| 111 | 3:03.72 | held | one kick per bar -> a size breath | - | 0.10 bed, line_wave | movers dip chase, ceiling depth_wave, triangle heartbeat | The kick density doubles again and the laser rate does not. Nine bars of the loudest half of this track are about to arrive and the room has been quiet for a minute |
| 112 | 3:05.38 | narrows to x 0.40, flow 0.14 | one kick per bar -> a size breath | - | 0.10 bed, line_wave | movers dip chase, ceiling depth_wave, triangle heartbeat | The kick density doubles again and the laser rate does not. Nine bars of the loudest half of this track are about to arrive and the room has been quiet for a minute |
| 113 | 3:07.03 | held | one kick per bar -> a size breath | ANGLE SWEEP to 0.05 | 0.10 bed, line_wave | movers dip chase, ceiling depth_wave, triangle heartbeat | The kick density doubles again and the laser rate does not. Nine bars of the loudest half of this track are about to arrive and the room has been quiet for a minute |
| 114 | 3:08.69 | held | one kick per bar -> a size breath | - | 0.10 bed, line_wave | movers dip chase, ceiling depth_wave, triangle heartbeat | The kick density doubles again and the laser rate does not. Nine bars of the loudest half of this track are about to arrive and the room has been quiet for a minute |

### void bar 2  (from bar 115, 3:10.34)

| bar | t | STATEMENT | TICKS | GESTURES | MOVERS | BED | WHY |
|---|---|---|---|---|---|---|---|
| 115 | 3:10.34 | LASERS OUT | - | - | 0.02 | ceiling 0.06, triangle 0.04 - the whole room goes quiet | The last full bar of darkness before the loud half. Everything after this is either a build or a drop |

### build 2 (descending)  (from bar 116, 3:12.00)

| bar | t | STATEMENT | TICKS | GESTURES | MOVERS | BED | WHY |
|---|---|---|---|---|---|---|---|
| 116 | 3:12.00 | 192.008: DOUBLE ARCH at 0.50, BLUE, x 0.28 | 1 contraction + 1 x nudge | - | 0.08 -> 0.02 | movers and ceiling step down with the filter | The other build in the track, and the other architecture: double arch -> arch -> half arch, 0.50 -> 0.14. 1.5 laser ev/bar in the body, and the approach accelerates by SHRINKING |
| 117 | 3:13.66 | held | 1 contraction | - | 0.08 -> 0.02 | movers and ceiling step down with the filter | The other build in the track, and the other architecture: double arch -> arch -> half arch, 0.50 -> 0.14. 1.5 laser ev/bar in the body, and the approach accelerates by SHRINKING |
| 118 | 3:15.31 | ARCH at 0.30, x 0.40 | 4 snare-stepped contractions + 2 x converges | - | 0.08 -> 0.02 | movers and ceiling step down with the filter | The other build in the track, and the other architecture: double arch -> arch -> half arch, 0.50 -> 0.14. 1.5 laser ev/bar in the body, and the approach accelerates by SHRINKING |
| 119 | 3:16.97 | HALF ARCH at 0.22, x 0.48 | 8 Hz burst, 5 gate chops, 1 contraction, black stab | strobe_burst, black_stab | 0.08 -> 0.02 | movers and ceiling step down with the filter | The other build in the track, and the other architecture: double arch -> arch -> half arch, 0.50 -> 0.14. 1.5 laser ev/bar in the body, and the approach accelerates by SHRINKING |

### starve 2  (from bar 120, 3:18.62)

| bar | t | STATEMENT | TICKS | GESTURES | MOVERS | BED | WHY |
|---|---|---|---|---|---|---|---|
| 120 | 3:18.62 | 198.6207: TWO DASHES, CYAN, 0.28, low, x 0.42 | 5 gate chops on 16ths + one x converge | the r3 PRE-HIT FLASH (2 frames white) then THE VOID 199.655 -> 200.276, ending AT the slam | - | all three surfaces dark as STATE; blackout released 110 ms early | The same low-end void as the first starve - because it is the same music - with the rank-3 word added: a two-frame white flash on the last 16th, which drop 1 never got |

### DROP 2 (r3)  (from bar 121, 3:20.28)

| bar | t | STATEMENT | TICKS | GESTURES | MOVERS | BED | WHY |
|---|---|---|---|---|---|---|---|
| 121 | 3:20.28 | scene CROSSED red fans -> WHITE crossed hit -> YELLOW at +100 ms -> the cross HELD to beat 4.5 | two aperture stabs before the bass, a gate chop, two x punches, the SHAPE CHOP fan -> PENTAGON VERTICES on the beat-3 snare | white_hit, color_snap, FAN BOUNCE on beat 2, 8 Hz burst, yflip cut, un-cross at beat 4.5, black stab on the transcribed kick - 16 counted laser events in bar 1 | OFF (dim 0.0) - back to fully off, so consecutive drops differ | void dark -> ceiling white pop + charge; MOVERS OFF; hue ember | THE SAME AUDIO AS DROP 1, 139 seconds later. A new family (corner POINTS, not dashed rings), a new palette (yellow), the pulse, a later un-cross, a slow angle sweep and a second internal re-entry: rank 3 escalates by vocabulary on music that escalates not at all |
| 122 | 3:21.93 | CARRIER A: fan pair x 0.24, y 0.70 | growl -> aperture stab or a SHAPE CHOP to the vertex sets; crack -> a SNAP to square_vertices, a gate chop or an x punch | - / a rest every 2 bars | OFF (0.0) | ceiling beats 1/3 on the 3-beat odd cycle, triangle 2/4 | - |
| 123 | 3:23.59 | held | growl -> aperture stab or a SHAPE CHOP to the vertex sets; crack -> a SNAP to square_vertices, a gate chop or an x punch | WIPE-THROUGH 0.6 / REST at the gate close / a rest every 2 bars | OFF (0.0) | ceiling beats 1/3 on the 3-beat odd cycle, triangle 2/4 | - |
| 124 | 3:25.24 | GATED -> CARRIER B: PENTAGON VERTICES, cap 0.50 | growl -> aperture stab or a SHAPE CHOP to the vertex sets; crack -> a SNAP to square_vertices, a gate chop or an x punch | - / a rest every 2 bars | OFF (0.0) | ceiling beats 1/3 on the 3-beat odd cycle, triangle 2/4 | - |
| 125 | 3:26.90 | held | growl -> aperture stab or a SHAPE CHOP to the vertex sets; crack -> a SNAP to square_vertices, a gate chop or an x punch | yflip cut / a rest every 2 bars | OFF (0.0) | ceiling beats 1/3 on the 3-beat odd cycle, triangle 2/4 | - |
| 126 | 3:28.55 | COLOUR EVENT: RED, and UNISON | growl -> aperture stab or a SHAPE CHOP to the vertex sets; crack -> a SNAP to square_vertices, a gate chop or an x punch | FAN BOUNCE x4 - the pulse on four consecutive beats / a rest every 2 bars | OFF (0.0) | ceiling beats 1/3 on the 3-beat odd cycle, triangle 2/4 | the pulse on four consecutive beats is the loudest purely-vertical thing this rig can do, and it lands in the middle of the drop where drop 1 put a plain unison |
| 127 | 3:30.21 | held | growl -> aperture stab or a SHAPE CHOP to the vertex sets; crack -> a SNAP to square_vertices, a gate chop or an x punch | REST at the second gate close / a rest every 2 bars | OFF (0.0) | ceiling beats 1/3 on the 3-beat odd cycle, triangle 2/4 | - |
| 128 | 3:31.86 | GATED -> CARRIER B': HEXAGON VERTICES, mirror | growl -> aperture stab or a SHAPE CHOP to the vertex sets; crack -> a SNAP to square_vertices, a gate chop or an x punch | - / a rest every 2 bars | OFF (0.0) | ceiling beats 1/3 on the 3-beat odd cycle, triangle 2/4 | - |
| 129 | 3:33.52 | held | growl -> aperture stab or a SHAPE CHOP to the vertex sets; crack -> a SNAP to square_vertices, a gate chop or an x punch | the re-entry VOID (310 ms) / a rest every 2 bars | OFF (0.0) | ceiling beats 1/3 on the 3-beat odd cycle, triangle 2/4 | - |
| 130 | 3:35.17 | RE-HIT (coloured, 0.66) -> OCTAGON VERTICES | growl -> aperture stab or a SHAPE CHOP to the vertex sets; crack -> a SNAP to square_vertices, a gate chop or an x punch | RE-HIT, coloured at 0.66 / a rest every 2 bars | OFF (0.0) | ceiling beats 1/3 on the 3-beat odd cycle, triangle 2/4 | a second internal re-entry with its own void is a rank-3 reserved word - drop 1 and drop 1B have none |
| 131 | 3:36.83 | held | growl -> aperture stab or a SHAPE CHOP to the vertex sets; crack -> a SNAP to square_vertices, a gate chop or an x punch | REST at the third gate close / a rest every 2 bars | OFF (0.0) | ceiling beats 1/3 on the 3-beat odd cycle, triangle 2/4 | - |
| 132 | 3:38.48 | HERO: CROSSED X on the WIDE FAN, yellow | growl -> aperture stab or a SHAPE CHOP to the vertex sets; crack -> a SNAP to square_vertices, a gate chop or an x punch | - / a rest every 2 bars | OFF (0.0) | ceiling beats 1/3 on the 3-beat odd cycle, triangle 2/4 | - |
| 133 | 3:40.14 | held | growl -> aperture stab or a SHAPE CHOP to the vertex sets; crack -> a SNAP to square_vertices, a gate chop or an x punch | SLOW ANGLE SWEEP inside a drop / a rest every 2 bars | OFF (0.0) | ceiling beats 1/3 on the 3-beat odd cycle, triangle 2/4 | an angle sweep inside a drop, sized at the worst-dev cap so the aperture cannot pump while it turns |
| 134 | 3:41.79 | MIRROR x 0.32 for the fill | growl -> aperture stab or a SHAPE CHOP to the vertex sets; crack -> a SNAP to square_vertices, a gate chop or an x punch | - / a rest every 2 bars | OFF (0.0) | ceiling beats 1/3 on the 3-beat odd cycle, triangle 2/4 | - |
| 135 | 3:43.45 | held | growl -> aperture stab or a SHAPE CHOP to the vertex sets; crack -> a SNAP to square_vertices, a gate chop or an x punch | STAIRS 0.46 -> 0.06 (the reverse fill) / a rest every 2 bars | OFF (0.0) | ceiling beats 1/3 on the 3-beat odd cycle, triangle 2/4 | - |

### DROP 2 RIDE  (from bar 136, 3:45.10)

| bar | t | STATEMENT | TICKS | GESTURES | MOVERS | BED | WHY |
|---|---|---|---|---|---|---|---|
| 136 | 3:45.10 | 225.1034: fans narrow to x 0.36, RED | the wub lane publishes here, so the bass takes the aperture back by right | - / a rest every 2 bars | OFF (0.0), as DROP 2 | ceiling/triangle rhythm echo only | Drop 1's ride ran a canon at an EIGHTH; this one runs it at a QUARTER, which is the same word said more slowly - the escalation is in the vocabulary, not the rate |
| 137 | 3:46.76 | held | the wub lane publishes here, so the bass takes the aperture back by right | CANON at a QUARTER for 3 bars / a rest every 2 bars | OFF (0.0), as DROP 2 | ceiling/triangle rhythm echo only | Drop 1's ride ran a canon at an EIGHTH; this one runs it at a QUARTER, which is the same word said more slowly - the escalation is in the vocabulary, not the rate |
| 138 | 3:48.41 | held | the wub lane publishes here, so the bass takes the aperture back by right | - / a rest every 2 bars | OFF (0.0), as DROP 2 | ceiling/triangle rhythm echo only | Drop 1's ride ran a canon at an EIGHTH; this one runs it at a QUARTER, which is the same word said more slowly - the escalation is in the vocabulary, not the rate |
| 139 | 3:50.07 | CARRIER: SQUARE VERTICES at the cap, yellow | the wub lane publishes here, so the bass takes the aperture back by right | - / a rest every 2 bars | OFF (0.0), as DROP 2 | ceiling/triangle rhythm echo only | Drop 1's ride ran a canon at an EIGHTH; this one runs it at a QUARTER, which is the same word said more slowly - the escalation is in the vocabulary, not the rate |
| 140 | 3:51.72 | held | the wub lane publishes here, so the bass takes the aperture back by right | - / a rest every 2 bars | OFF (0.0), as DROP 2 | ceiling/triangle rhythm echo only | Drop 1's ride ran a canon at an EIGHTH; this one runs it at a QUARTER, which is the same word said more slowly - the escalation is in the vocabulary, not the rate |
| 141 | 3:53.38 | fan pair OPPOSED at x 0.26 | the wub lane publishes here, so the bass takes the aperture back by right | - / a rest every 2 bars | OFF (0.0), as DROP 2 | ceiling/triangle rhythm echo only | Drop 1's ride ran a canon at an EIGHTH; this one runs it at a QUARTER, which is the same word said more slowly - the escalation is in the vocabulary, not the rate |
| 142 | 3:55.03 | held | the wub lane publishes here, so the bass takes the aperture back by right | WIPE-THROUGH 0.5 / a rest every 2 bars | OFF (0.0), as DROP 2 | ceiling/triangle rhythm echo only | Drop 1's ride ran a canon at an EIGHTH; this one runs it at a QUARTER, which is the same word said more slowly - the escalation is in the vocabulary, not the rate |

### kill + refill 2  (from bar 143, 3:56.69)

| bar | t | STATEMENT | TICKS | GESTURES | MOVERS | BED | WHY |
|---|---|---|---|---|---|---|---|
| 143 | 3:56.69 | 236.6897: thin YELLOW line, 0.20, converged x 0.46 | one contraction; the beams out for half the bar | - | 0.05 | ceiling 0.10 and stepping | The mirror of the first kill, with the opposite gesture: that one contracted into the slam, this one opens |
| 144 | 3:58.34 | 238.3453: re-lights PINK at 0.24 | 6 gate chops on the roll (heads reversed) + a swell to 0.34 | THE VOID: 300 ms of black ending AT the slam | 0.05 -> 0 in the void | dark as state through the void | The last approach in the show: the roll opens instead of contracting, so the brightest drop arrives out of a widening picture and then nothing |

### DROP 2B (r4)  (from bar 145, 4:00.00)

| bar | t | STATEMENT | TICKS | GESTURES | MOVERS | BED | WHY |
|---|---|---|---|---|---|---|---|
| 145 | 4:00.00 | scene CROSSED yellow fans -> WHITE crossed hit -> PINK at +100 ms -> the cross HELD through THREE beats | 5 aperture moves, 3 x punches, a gate chop and the SHAPE CHOP fan -> PICTURE FRAME on the beat-3 kick | white_hit, color_snap, the deepest FAN BOUNCE in the show (16.8 bytes), 8 Hz burst, un-cross at BEAT 4, yflip cut, black stab - 19 counted laser events in bar 1 | 0.04 SILHOUETTE under scatter_chase (the GOBO ring: open / dots / lines / break / star), pose fan | void dark -> ceiling white pop + starfield; the mover silhouette walks the gobo ring (the mid heads clamp gobo <= 127 inside the fixture, so a program cannot reach a banned band) | Rank 4: every word the show has, plus three it has not spent - the cross held three beats, the seg32 gradient dragged out of the calm half into the loudest drop, and the four-stab exit. The movers go back to a silhouette, this time with the GOBO ring rather than the prism, so no two consecutive drops share a mover treatment |
| 146 | 4:01.66 | CARRIER A: fan pair x 0.26, y 0.70 | growl -> aperture stab or a SHAPE CHOP to picture_frame / four_squares; crack -> a SNAP to line_of_squares, a gate chop or an x punch | - / a rest every 2 bars | 0.04 silhouette + scatter_chase (gobo ring) | ceiling beats 1/3 on the 3-beat odd cycle, triangle 2/4; the silhouette breathes 0.04 -> 0.01 | - |
| 147 | 4:03.31 | held | growl -> aperture stab or a SHAPE CHOP to picture_frame / four_squares; crack -> a SNAP to line_of_squares, a gate chop or an x punch | WIPE-THROUGH 0.6 / REST at the gate close / a rest every 2 bars | 0.04 silhouette + scatter_chase (gobo ring) | ceiling beats 1/3 on the 3-beat odd cycle, triangle 2/4; the silhouette breathes 0.04 -> 0.01 | - |
| 148 | 4:04.97 | GATED -> CARRIER B: PICTURE FRAME at the cap 0.50 | growl -> aperture stab or a SHAPE CHOP to picture_frame / four_squares; crack -> a SNAP to line_of_squares, a gate chop or an x punch | - / a rest every 2 bars | 0.04 silhouette + scatter_chase (gobo ring) | ceiling beats 1/3 on the 3-beat odd cycle, triangle 2/4; the silhouette breathes 0.04 -> 0.01 | - |
| 149 | 4:06.62 | held | growl -> aperture stab or a SHAPE CHOP to picture_frame / four_squares; crack -> a SNAP to line_of_squares, a gate chop or an x punch | CANON at an eighth, 4 bars / a rest every 2 bars | 0.04 silhouette + scatter_chase (gobo ring) | ceiling beats 1/3 on the 3-beat odd cycle, triangle 2/4; the silhouette breathes 0.04 -> 0.01 | - |
| 150 | 4:08.28 | COLOUR EVENT + CALLBACK: the SEG32 GRADIENT | growl -> aperture stab or a SHAPE CHOP to picture_frame / four_squares; crack -> a SNAP to line_of_squares, a gate chop or an x punch | - / a rest every 2 bars | 0.04 silhouette + scatter_chase (gobo ring) | ceiling beats 1/3 on the 3-beat odd cycle, triangle 2/4; the silhouette breathes 0.04 -> 0.01 | the gradient is a CALLBACK: the calm half of this show was built on seg16 and seg32 rivers, and the loudest drop borrows one for two bars |
| 151 | 4:09.93 | held | growl -> aperture stab or a SHAPE CHOP to picture_frame / four_squares; crack -> a SNAP to line_of_squares, a gate chop or an x punch | REST at the second gate close / a rest every 2 bars | 0.04 silhouette + scatter_chase (gobo ring) | ceiling beats 1/3 on the 3-beat odd cycle, triangle 2/4; the silhouette breathes 0.04 -> 0.01 | - |
| 152 | 4:11.59 | GATED -> CARRIER B': FOUR SQUARES, yellow | growl -> aperture stab or a SHAPE CHOP to picture_frame / four_squares; crack -> a SNAP to line_of_squares, a gate chop or an x punch | - / a rest every 2 bars | 0.04 silhouette + scatter_chase (gobo ring) | ceiling beats 1/3 on the 3-beat odd cycle, triangle 2/4; the silhouette breathes 0.04 -> 0.01 | - |
| 153 | 4:13.24 | held | growl -> aperture stab or a SHAPE CHOP to picture_frame / four_squares; crack -> a SNAP to line_of_squares, a gate chop or an x punch | - / a rest every 2 bars | 0.04 silhouette + scatter_chase (gobo ring) | ceiling beats 1/3 on the 3-beat odd cycle, triangle 2/4; the silhouette breathes 0.04 -> 0.01 | - |
| 154 | 4:14.90 | fan pair PINK x 0.44, UNISON | growl -> aperture stab or a SHAPE CHOP to picture_frame / four_squares; crack -> a SNAP to line_of_squares, a gate chop or an x punch | - / a rest every 2 bars | 0.04 silhouette + scatter_chase (gobo ring) | ceiling beats 1/3 on the 3-beat odd cycle, triangle 2/4; the silhouette breathes 0.04 -> 0.01 | - |
| 155 | 4:16.55 | held | growl -> aperture stab or a SHAPE CHOP to picture_frame / four_squares; crack -> a SNAP to line_of_squares, a gate chop or an x punch | REST at the third gate close / a rest every 2 bars | 0.04 silhouette + scatter_chase (gobo ring) | ceiling beats 1/3 on the 3-beat odd cycle, triangle 2/4; the silhouette breathes 0.04 -> 0.01 | - |
| 156 | 4:18.21 | HERO: CROSSED X on the WIDE FAN, pink | growl -> aperture stab or a SHAPE CHOP to picture_frame / four_squares; crack -> a SNAP to line_of_squares, a gate chop or an x punch | - / a rest every 2 bars | 0.04 silhouette + scatter_chase (gobo ring) | ceiling beats 1/3 on the 3-beat odd cycle, triangle 2/4; the silhouette breathes 0.04 -> 0.01 | - |
| 157 | 4:19.86 | held | growl -> aperture stab or a SHAPE CHOP to picture_frame / four_squares; crack -> a SNAP to line_of_squares, a gate chop or an x punch | FAN BOUNCE x4 under the crossed X / a rest every 2 bars | 0.04 silhouette + scatter_chase (gobo ring) | ceiling beats 1/3 on the 3-beat odd cycle, triangle 2/4; the silhouette breathes 0.04 -> 0.01 | the pulse on four beats under a crossed X, on a FLAT wide fan where extent_apply leaves CH8 completely still - the bounce is pure vertical motion |
| 158 | 4:21.52 | the X holds, aperture 0.41 | growl -> aperture stab or a SHAPE CHOP to picture_frame / four_squares; crack -> a SNAP to line_of_squares, a gate chop or an x punch | - / a rest every 2 bars | 0.04 silhouette + scatter_chase (gobo ring) | ceiling beats 1/3 on the 3-beat odd cycle, triangle 2/4; the silhouette breathes 0.04 -> 0.01 | - |
| 159 | 4:23.17 | held | growl -> aperture stab or a SHAPE CHOP to picture_frame / four_squares; crack -> a SNAP to line_of_squares, a gate chop or an x punch | THE FOUR-STAB EXIT + the last black stab / a rest every 2 bars | 0.04 silhouette + scatter_chase (gobo ring) | ceiling beats 1/3 on the 3-beat odd cycle, triangle 2/4; the silhouette breathes 0.04 -> 0.01 | the four-stab exit contracts the picture on the last four hits, so the outro inherits a small object rather than a cut |

### outro  (from bar 160, 4:24.83)

| bar | t | STATEMENT | TICKS | GESTURES | MOVERS | BED | WHY |
|---|---|---|---|---|---|---|---|
| 160 | 4:24.83 | 264.6407 (inside the last black stab): one BLUE RING, ellipse, unison, dead centre, open at 0.34 | - | - | 0.06 falling to 0.01 | movers breakdown_drift, ceiling afterglow_embers, both decaying | TWO counted laser events in seven bars (0.29/bar against the ambient cap of 0.50) - and the picture never stops moving. v1.0 authored ZERO here and the room got 11.40 s of a byte-identical frame, the longest lit-static run in the show; the direction asks calm sections for SLOW MOVEMENT, and L4's `outro` band (0.10 ev/bar, priced when an outro meant a fade) is what forbade it. Retagged `ambient`, and the contraction the cue sheet always promised is now actually authored |
| 161 | 4:26.48 | closing | - | - | 0.06 falling to 0.01 | movers breakdown_drift, ceiling afterglow_embers, both decaying | TWO counted laser events in seven bars (0.29/bar against the ambient cap of 0.50) - and the picture never stops moving. v1.0 authored ZERO here and the room got 11.40 s of a byte-identical frame, the longest lit-static run in the show; the direction asks calm sections for SLOW MOVEMENT, and L4's `outro` band (0.10 ev/bar, priced when an outro meant a fade) is what forbade it. Retagged `ambient`, and the contraction the cue sheet always promised is now actually authored |
| 162 | 4:28.14 | the ring starts CLOSING - a five-bar contraction 0.34 -> 0.21, ~0.10 bytes of CH8 per frame | - | - | 0.06 falling to 0.01 | movers breakdown_drift, ceiling afterglow_embers, both decaying | TWO counted laser events in seven bars (0.29/bar against the ambient cap of 0.50) - and the picture never stops moving. v1.0 authored ZERO here and the room got 11.40 s of a byte-identical frame, the longest lit-static run in the show; the direction asks calm sections for SLOW MOVEMENT, and L4's `outro` band (0.10 ev/bar, priced when an outro meant a fade) is what forbade it. Retagged `ambient`, and the contraction the cue sheet always promised is now actually authored |
| 163 | 4:29.79 | closing | - | - | 0.06 falling to 0.01 | movers breakdown_drift, ceiling afterglow_embers, both decaying | TWO counted laser events in seven bars (0.29/bar against the ambient cap of 0.50) - and the picture never stops moving. v1.0 authored ZERO here and the room got 11.40 s of a byte-identical frame, the longest lit-static run in the show; the direction asks calm sections for SLOW MOVEMENT, and L4's `outro` band (0.10 ev/bar, priced when an outro meant a fade) is what forbade it. Retagged `ambient`, and the contraction the cue sheet always promised is now actually authored |
| 164 | 4:31.45 | still closing, ~0.27 | - | - | 0.06 falling to 0.01 | movers breakdown_drift, ceiling afterglow_embers, both decaying | TWO counted laser events in seven bars (0.29/bar against the ambient cap of 0.50) - and the picture never stops moving. v1.0 authored ZERO here and the room got 11.40 s of a byte-identical frame, the longest lit-static run in the show; the direction asks calm sections for SLOW MOVEMENT, and L4's `outro` band (0.10 ev/bar, priced when an outro meant a fade) is what forbade it. Retagged `ambient`, and the contraction the cue sheet always promised is now actually authored |
| 165 | 4:33.10 | closing | - | - | 0.06 falling to 0.01 | movers breakdown_drift, ceiling afterglow_embers, both decaying | TWO counted laser events in seven bars (0.29/bar against the ambient cap of 0.50) - and the picture never stops moving. v1.0 authored ZERO here and the room got 11.40 s of a byte-identical frame, the longest lit-static run in the show; the direction asks calm sections for SLOW MOVEMENT, and L4's `outro` band (0.10 ev/bar, priced when an outro meant a fade) is what forbade it. Retagged `ambient`, and the contraction the cue sheet always promised is now actually authored |
| 166 | 4:34.76 | ... past 0.24, and the ring turns CYAN | - | - | 0.06 falling to 0.01 | movers breakdown_drift, ceiling afterglow_embers, both decaying | TWO counted laser events in seven bars (0.29/bar against the ambient cap of 0.50) - and the picture never stops moving. v1.0 authored ZERO here and the room got 11.40 s of a byte-identical frame, the longest lit-static run in the show; the direction asks calm sections for SLOW MOVEMENT, and L4's `outro` band (0.10 ev/bar, priced when an outro meant a fade) is what forbade it. Retagged `ambient`, and the contraction the cue sheet always promised is now actually authored |
| 167 | 4:36.41 | closing | - | - | 0.06 falling to 0.01 | movers breakdown_drift, ceiling afterglow_embers, both decaying | TWO counted laser events in seven bars (0.29/bar against the ambient cap of 0.50) - and the picture never stops moving. v1.0 authored ZERO here and the room got 11.40 s of a byte-identical frame, the longest lit-static run in the show; the direction asks calm sections for SLOW MOVEMENT, and L4's `outro` band (0.10 ev/bar, priced when an outro meant a fade) is what forbade it. Retagged `ambient`, and the contraction the cue sheet always promised is now actually authored |

### tail  (from bar 168, 4:38.07)

| bar | t | STATEMENT | TICKS | GESTURES | MOVERS | BED | WHY |
|---|---|---|---|---|---|---|---|
| 168 | 4:38.07 | held | - | - | 0.05 -> 0 at bar 171 | all three surfaces out at bar 171 | 0.25 laser events per bar. The track decays to digital silence and the room goes with it |
| 169 | 4:39.72 | one last breath - the closed cyan ring swells 0.21 -> 0.32 over 2 bars as the reverb blooms | - | - | 0.05 -> 0 at bar 171 | all three surfaces out at bar 171 | 0.25 laser events per bar. The track decays to digital silence and the room goes with it |
| 170 | 4:41.38 | held | - | - | 0.05 -> 0 at bar 171 | all three surfaces out at bar 171 | 0.25 laser events per bar. The track decays to digital silence and the room goes with it |
| 171 | 4:43.03 | OUT - the show ends dark | - | the final rest, 8.3 s | 0.05 -> 0 at bar 171 | all three surfaces out at bar 171 | 0.25 laser events per bar. The track decays to digital silence and the room goes with it |
| 172 | 4:44.69 | dark | - | - | 0.05 -> 0 at bar 171 | all three surfaces out at bar 171 | 0.25 laser events per bar. The track decays to digital silence and the room goes with it |
| 173 | 4:46.34 | dark | - | - | 0.05 -> 0 at bar 171 | all three surfaces out at bar 171 | 0.25 laser events per bar. The track decays to digital silence and the room goes with it |
| 174 | 4:48.00 | dark | - | - | 0.05 -> 0 at bar 171 | all three surfaces out at bar 171 | 0.25 laser events per bar. The track decays to digital silence and the room goes with it |
| 175 | 4:49.66 | dark | - | - | 0.05 -> 0 at bar 171 | all three surfaces out at bar 171 | 0.25 laser events per bar. The track decays to digital silence and the room goes with it |

---

## The header, verbatim

```json
{
 "song": "Excision, Subtronics - Bunker Buster VIP",
 "source_file": "music/Excision, Subtronics - Bunker Buster VIP.wav",
 "duration_s": 291.310375,
 "profile": "dubstep_bass",
 "authority": "exclusive",
 "bed": {
  "regime": "A",
  "level": 0.25
 },
 "strobe_budget_s": 22.0,
 "laser_palettes": {
  "frost": {
   "c1": "blue",
   "c2": "cyan",
   "bed_hue_deg": 200
  },
  "steel": {
   "c1": "cyan",
   "c2": "blue",
   "bed_hue_deg": 225
  },
  "bloodmoon": {
   "c1": "red",
   "c2": "pink",
   "bed_hue_deg": 20
  },
  "venom": {
   "c1": "green",
   "c2": "cyan",
   "bed_hue_deg": 160
  },
  "inferno": {
   "c1": "yellow",
   "c2": "red",
   "bed_hue_deg": 40
  },
  "candy": {
   "c1": "pink",
   "c2": "yellow",
   "bed_hue_deg": 330
  }
 },
 "lanes_file": "excision_bunker_buster_timeline.json",
 "grid": {
  "_": "Verbatim from the annex bpm block. 145.000 BPM constant, proven five ways (envelope comb razor peak at 145.000; madmom DBN 97.2 % of 677 beats within 50 ms and 97.1 % of its downbeats on OUR bar lines; a 16-impact structural regression with 12 inside +-1 ms; DROP 1 -> DROP 2 = 139.0344 s against 84 bars = 139.034483 s, 0.1 ms of slip over 336 beats; and the file being an integer 176 bars).",
  "bpm": 145.0,
  "downbeat0_s": 0.0,
  "beats_per_bar": 4,
  "constant": true
 }
}
```

## The anchor ladder (the analyst's, verbatim)

| t | rival / bar / worst room margin |
|---|---|
| 0.8276 | BAR 1 BEAT 3, and the show's FIRST RUNG (rival 0.535, confirm bar 0.620, worst room margin +0.364) |
| 1.6552 | BAR 2 DOWNBEAT - the intro crash decaying out (rival 0.607, confirm bar 0.667, worst room margin +0.314) |
| 3.3103 | BAR 3 DOWNBEAT - the 1/16 hat/arp figure enters (13 detected 2-8 kHz onsets in this bar against 0 in bars 1-2) (rival 0.342, confirm bar 0.620, worst room margin +0.334) |
| 13.2414 | BAR 9 DOWNBEAT - the intro's 8-16 kHz layer enters (+7.0 dB, held for 8 bars) (rival 0.720, confirm bar 0.780, worst room margin +0.135) |
| 26.4828 | BAR 17 - THE SUB ARRIVES (rival 0.450, confirm bar 0.620, worst room margin +0.370) |
| 38.0799 | BAR 24 - THE KILL BAR + THE FIRST VOCAL SHOUT (rival 0.539, confirm bar 0.620, worst room margin +0.326) |
| 52.9657 | BAR 33 - THE BUILD'S ENTRY, +42.0 dB in 20-150 Hz out of a one-bar total void (rival 0.399, confirm bar 0.620, worst room margin +0.308) |
| 59.5857 | BAR 37 - THE STARVE, and the DROP-1 PROXY (rival 0.497, confirm bar 0.620, worst room margin +0.339) |
| 86.0690 | BAR 53 - the drop-1 ride texture change (150-450 Hz +4.8 dB, centroid 5382 -> 4824 Hz) (rival 0.528, confirm bar 0.620, worst room margin +0.355) |
| 99.3107 | BAR 61 - the refill bar out of the kill (+13.4 dB 20-150 Hz to only -37.7 dBFS) (rival 0.809, confirm bar 0.869, worst room margin +0.029) |
| 125.7931 | BAR 77 - THE BREAKDOWN (rival 0.470, confirm bar 0.620, worst room margin +0.365) |
| 139.0351 | BAR 85 - THE MELODIC RETURN, and the head of the 84-bar mirror (rival 0.428, confirm bar 0.620, worst room margin +0.340) |
| 162.2069 | BAR 99 - the end of the melodic section (rival 0.471, confirm bar 0.620, worst room margin +0.357) |
| 177.1143 | BAR 108 - THE SECOND KILL BAR + THE SECOND VOCAL SHOUT, the 84-bar mirror of 38.0799 s (rival 0.477, confirm bar 0.620, worst room margin +0.346) |
| 192.0080 | BAR 117 - BUILD 2's ENTRY, the mirror of 52.9657 s (rival 0.370, confirm bar 0.620, worst room margin +0.324) |
| 198.6207 | BAR 121 - THE SECOND STARVE, and the DROP-2 PROXY (rival 0.722, confirm bar 0.782, worst room margin +0.147) |
| 225.1034 | BAR 137 - the drop-2 ride texture change (rival 0.507, confirm bar 0.620, worst room margin +0.361) |
| 238.3453 | BAR 145 - refill 2 (rival 0.783, confirm bar 0.843, worst room margin +0.053) |
| 264.8276 | BAR 161 - THE OUTRO (rival 0.414, confirm bar 0.620, worst room margin +0.371) |
