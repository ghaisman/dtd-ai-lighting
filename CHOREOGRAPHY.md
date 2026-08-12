# CHOREOGRAPHY — the motion design language (v2)

Authored by the show's lighting designer; the implementation must follow this or
record a deviation in SHOW_ARCHITECTURE.md §11. This supersedes the v1 motion
style in `dmx/mover_programs.py` and the v1 laser cues in `dmx/laser.py`.

**Why v2 exists:** v1 moved the heads *fast and small* — beat-rate sine wiggle
(±0.06–0.16) on top of static per-head spreads. The slew limiter clips fast
commands, so the rig read as buzzing near its pose instead of traveling.
That is the amateur signature. The professional grammar is the inverse:

> **Position moves slow and big, or it moves dark. Intensity, color and strobe
> do the fast dancing. Stillness is a look, not a failure.**

## 1. Hard numbers

- Slew budget: `MH_MAX_SLEW_PER_S = 1.4` arc/s (0.035/frame at 40 fps).
- **Lit motion rule:** any continuously-lit position change is commanded at
  ≤ 0.5 arc/s (≈ ⅓ of budget) so it renders exactly as authored, never clipped.
  Full-arc pan traverse therefore takes ≥ 2 s; typical layers use 4–30 s.
- **Dark-move rule:** anything faster happens with dimmer ≤ 0.05 (and
  `snap = True` for true jumps), taking 0.35–0.5 s, then the light returns.
  A frame may exceed the lit-motion rule ONLY if it is dark or snapping.
- Musical time at ~124 BPM: beat 0.48 s · bar 1.94 s · 8-bar phrase 15.5 s.
- Tilt stays in the crowd-safe band the programs already enforce (`_tilt`).
- Strobe: build's final half-bar and drop burst ONLY (rate ≤ 0.5 as before).

## 2. Pose vocabulary (mirror-symmetric around the line's center; all sized by
`_spread(i, n)` so 12 heads work the day the middle 4 arrive)

| Pose | pan | tilt |
|---|---|---|
| `WALL` | 0.5 ± spread·0.15 | 0.62 |
| `FAN` | 0.5 ± spread·0.85 | 0.58 |
| `FAN_TIGHT` | 0.5 ± spread·0.55 | 0.58 |
| `CROSS` | odd +0.35 / even −0.35 (beams cross) | 0.55 |
| `CROWN` | 0.5 ± spread·0.50 | alternating 0.44 / 0.78 |
| `FOCUS` | converge: 0.5 ∓ spread·0.12 | 0.66 |
| `SKY` | 0.5 ± spread·0.40 | 0.84 |

**Transitions:** *glide* (eased interpolation over ≥ 1 bar, lit) or *dark snap*
(0.35–0.5 s dark, snap, then a **reveal**: unison pop · L→R ripple 30–60 ms/head
· center-out bloom · odd/even alternate). Pose changes land on phrase (groove)
or bar (peak/impact) boundaries; when `beat_reliable` is false, on a 2 s timer.

**Color discipline:** wheel changes are mechanical and visible — change color
only inside dark snaps or on phrase downbeats. Palette color is the base;
`white` is the accent/hit. A two-tone split (odd = palette, even = white at low
dim) is allowed in groove looks.

## 3. Mover programs (same registry names; internals replaced)

- **drift** (idle): WALL; whole-line pan sway ±0.06 at 60 s period; dim
  breathes 0.05–0.12; dark re-pose every ~2 min. Nearly still by design.
- **line_wave** (groove): FAN held; a **dimmer wave** travels L→R once per bar
  (crest 1.0, trough 0.25, width ≈ 2.5 heads); tilt seesaw ±0.14 over 8 bars;
  whole-line pan sway ±0.10 over 4 bars (the whole formation leans together —
  reads huge because every beam agrees). Phrase turnaround: dark snap between
  FAN ↔ FAN_TIGHT + color step.
- **crossover** (groove): CROSS held; per-beat soft odd/even dim flip
  (0.9 / 0.35, ~80 ms ease — melt, not cut); unison tilt drift ±0.08 over
  8 bars; every 4 bars dark-snap the cross direction with an L→R ripple reveal.
- **phrase_fan** (groove): the flower — FOCUS opens to FAN across exactly one
  phrase (eased via phrase_pos); dim rides energy 0.3–0.9; once per bar a white
  runner blip walks outward pair-by-pair; phrase wrap = 0.4 s dark reset +
  palette step.
- **center_bloom** (peak/afterglow): CROWN held; per-beat center→out intensity
  bloom (45 ms/head stagger, 0.8-beat decay); crown inverts by dark snap every
  4 bars; keep the drop_env floor in afterglow.
- **build_rise** (lift): glide FAN→FOCUS across build_intensity 0→0.5, then
  unison tilt rise 0.55→0.85 with the swell; final bar (`beat_reliable`):
  4 clean unison blinks on the beats; final half-bar only: strobe. No fast pan
  anywhere — the rise IS the effect.
- **drop_slam** (impact): hit = snap to wide FAN, white, full, prism, then
  **hold perfectly still** — stillness sells the hit. Burst = strobe chase
  odd/even, position frozen except ONE dark snap to CROSS at the bar turn.
  Tail = unison per-beat pulses decaying with drop_env while tilt melts
  0.52→0.62. (Replaces v1's beat-rate width pumping.)
- **breakdown_drift**: sparse — center pair lit (0.3, breathing) crossfading to
  the outer pair every 8 bars over 4 s; position glides ±0.05 at 30 s; all
  other heads dark. Emptiness is the tension.

**Legacy scene pass (dmx/scenes.py, manual cue list):** `DropStrobe` currently
sweeps pan at 6 Hz and tilt at 4 Hz — physically impossible at the slew limit;
freeze it on wide FAN + strobe + prism (the overlay should read as one frozen
wall of light). `Sweep`'s Lissajous slows to ≥ 8 s periods with amplitude ≥ 0.6.
Other scenes stay as the user's known manual looks.

## 4. Laser cues (same registry names; internals replaced)

Professional laser grammar for these units: **one clean statement, held; single
palette color; geometry only; darkness as punctuation.**

Hard rules: graphics groups `geo` / `edge` / `dots` ONLY (the `anim1`/`anim2`
clipart groups are banned from cues); never CH6 built-in dynamics; continuous
rotation ≤ 0.30 except the drop burst (≤ 0.6); color = palette fixed color or
palette 2-seg — rainbow-7 exists ONLY inside the 0.5 s drop hit; look changes
land on phrase boundaries with a 1-beat dark gap (the gap makes the new look an
*arrival*); CH1 gate accents only where specified.

- **ambient_lines** (deep/idle): one horizontal geo line, palette color, flow
  ≤ 12 or static, wave 0.08–0.15 (liquid sky), rotation angle FIXED horizontal,
  y ≈ 0.6. Every 2 phrases: 1-beat dark, re-light at a slightly different size.
  No drift. Stillness.
- **sky_fan** (groove): edge fan held high, palette color, rotation PARKED at a
  small fixed angle (±0.06 — mirroring gives L/R opposition for free), size
  breathes ±8 % with energy over full bars, y drifts 0.55→0.68 across 8 bars.
  Phrase turnaround: 1-beat dark, alternate narrow ↔ wide preset. **No
  continuous spin.**
- **beat_step** (peak): geo pattern; rotation angle steps once per BAR (8 poses
  per phrase); size pops +12 % on each beat and decays; palette 2-seg slow
  forward flow; steady-on except the LAST bar of each phrase, which gates CH1
  on the quarter notes (4 clean hits into the turnaround).
- **build_spin** (lift): begins as sky_fan's look; rotation speed ramps 0→0.30
  and size 0.3→0.9 with build_intensity; wave joins in the final quarter; color
  flow accelerates (forward band); the FINAL beat before the drop goes DARK —
  the gasp before the slam.
- **drop_burst** (impact): hit 0.5 s = white wide GEO fan, size 1.0, max safe
  wave, steady on. Burst = palette 8-seg forward flow, GEO (not anim), opposing
  rotation ≤ 0.6, strobe 8 Hz for the FIRST BAR only, then steady. Tail =
  beat_step behavior with size floored on drop_env.
- **breakdown_dots**: dots, tiny (0.15–0.25), palette color, static angle,
  y 0.5; every 4 bars a 2 s glide to a new mirrored x offset. Distant stars.
- **off**: unchanged.

## 5. Regression (added to tests/test_show_sim.py as group 8 "motion realism")

For each groove-family program (drift, line_wave, crossover, phrase_fan,
center_bloom, breakdown_drift) over ≥ 30 simulated seconds of steady state:
1. ≥ 98 % of lit frames (dimmer > 0.05, no snap) command per-frame pan/tilt
   deltas within the slew budget — i.e. authored motion is never clipped;
2. every over-budget frame is dark or snapping (the dark-move rule);
3. cumulative |Δpan| of the outer heads meets a per-program travel floor
   (line_wave/phrase_fan ≥ 1.2 arc over 30 s; drift/breakdown_drift are exempt
   — near-stillness is their design).
For every laser cue in every phase: the CH4 byte stays < 192 (no anim groups)
and CH6 stays ≤ 1 (no built-in dynamics).

## 6. The second line — 4 middle heads over the dancefloor (v2.1)

Rig fact (user, 2026-08-11): the middle 4 hang as a second line parallel to the
booth line, deeper in the room, mid1 leftmost from the DJ's view. That gives the
room a DEPTH AXIS. The booth line is the **front voice**; the floor line is the
**answer voice**. Front leads, floor answers — never two soloists.

Zone access: programs resolve `front = ctx.zone("booth") or ctx.heads` and
`floor = ctx.zone("middle")` (empty list when the mid heads are unpatched —
every layer below must degrade to a no-op on an empty floor list). The floor
line is 4 heads symmetric about its center pair; reuse `_spread(i, n)` per zone.

New gestures (all obey §1's lit-motion / dark-move rules):

- **Echo** — floor repeats the front's intensity gesture one half-bar later at
  0.7 brightness. Call-and-response, not unison.
- **Depth chase** — a dimmer pulse travels booth → floor (front crest first,
  floor crest half a bar later). The room breathes front-to-back.
- **Counter-pose** — front wide ⇒ floor narrow, and vice versa; floor pose
  changes ride the same dark-snap, one bar AFTER the front's snap.
- **Crossing canopy** — front line tilts toward the floor, floor line tilts
  toward the booth: beams cross overhead in an X tunnel over the dancefloor.
  The signature big-room pose — reserved for peak and impact so it stays special.
- **Floor solo** — breakdown belongs to the floor line; the front goes dark.

Per-program floor layers (front-voice choreography from §3 is unchanged):

| Program | Floor line behavior |
|---|---|
| drift | WALL echo of the front's breathing, 0.6 brightness, phase-offset |
| line_wave | the per-bar dimmer wave CONTINUES past head 8 into the floor line (one wavefront crossing the whole room); floor holds FAN_TIGHT |
| crossover | counter-cross: floor snaps its X opposite the front's, one bar later; odd/even melt runs swapped |
| phrase_fan | breathing room: floor CLOSES as the front opens (counter-pose over the phrase), echo dim at 0.7 |
| center_bloom | the per-beat bloom radiates front-center → front-edges → floor line (stagger extended ~120 ms into the floor) |
| build_rise | both lines converge on a point above the dancefloor center (floor tilts toward the booth), rise together, floor 10% behind; the final-bar unison blinks are ALL heads |
| drop_slam | hit = crossing canopy, all white, still. burst = the strobe chase alternates FRONT LINE vs FLOOR LINE (spatial strobe). tail = per-beat depth chases decaying with drop_env |
| breakdown_drift | floor solo: front dark; floor center pair breathes, crossfading to its outer pair every 8 bars |

Manual scenes (dmx/scenes.py): the middle-zone branches that existed pre-v2
stay functional but are secondary; do not redesign them beyond what §3 already
did. The auto programs are the show.

### Engineering notes (fixture class per SHOW_ARCHITECTURE §0.2)

`MidMovingHead` exposes the SAME public API as `MovingHead` (set_pan/set_tilt/
set_dimmer/set_strobe/set_color/set_gobo/set_prism/reset_defaults/finalize/
blit/snap) so every program works unchanged. Structural pins at blit: CH10 → 0
(auto mode), CH11 → 0 (reset); color clamped ≤ 139, gobo ≤ 127; prism rotation
byte mapping INVERTED (128 = fastest) so the shared API's 0..1 slow→fast holds;
CH9 focus written every frame from `MID_FOCUS_DEFAULT`; 8-bit pan/tilt against
its own `MID_PAN/TILT_MIN/MAX` arc; same slew discipline (1.4 arc/s budget).
`MID_COLORS`/`MID_GOBOS` ship as labeled guesses (white=0 open assumed) until a
dmx_calibrate session tags the real wheels — dmx_calibrate must grow a
fixture-profile switch (8-bit moves, focus command, 0–139 color range).

### Regression additions (group 9)

With a 12-head patch: CH10 ≤ 59 and CH11 == 0 on every frame across every
program × phase (including raw pokes of 255 — blit pins win); color byte ≤ 139
and gobo ≤ 127 always; prism byte in {0, 100–127, 128–255} with rotate(0..1)
mapping monotonically fast→slow bytes; slew respected on the floor line; every
program renders with floor present AND with floor empty (8-head patch still
green — the entire existing suite must pass both patched and unpatched).
