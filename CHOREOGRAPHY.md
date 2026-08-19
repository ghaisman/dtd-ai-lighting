# CHOREOGRAPHY — the motion design language (v2)

Authored by the show's lighting designer; the implementation must follow this or
record a deviation in SHOW_ARCHITECTURE.md §11. This supersedes the v1 motion
style in `dmx/mover_programs.py` and the v1 laser cues in `dmx/laser.py`.

Sections 1–6 are the reactive language and remain the base. **§7 is the v3
appendix — the anticipation grammar** the song brain unlocks (R4 rank 1,
SONGBRAIN.md §3): what the room does with sixteen bars' warning. It is purely
additive; with no timeline the show renders exactly §1–§6.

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
rotation ≤ 0.30 except the drop burst (≤ 0.6); COLOR (as amended v4.4, RB2 —
user instruction 2026-08-19, normative like §9's header, superseding the v2
rainbow ban exactly this far): palette fixed color and palette 2-seg remain
the DEFAULT; the segmented banks 8/16/32-seg with FORWARD flow are LICENSED
in the named gradient/chase cues only — `gradient_line`, `mirror_cross`
phrase-B, `drop_burst`'s burst — with ≤ 2 gradient-licensed cues per ring;
rainbow-7 (CH2 90–94) remains drop-hit-only; look changes land on phrase
boundaries with a 1-beat dark gap (the gap makes the new look an *arrival*);
CH1 gate accents only where specified. ONE-MOVING-DIMENSION (v4.4, the
anti-toy guard the license needs): in any gradient-licensed statement, when
the color flows the geometry is parked, and vice versa.

- **ambient_lines** (deep/idle): one horizontal geo line, palette color, flow
  ≤ 12 or static, wave 0.08–0.15 (liquid sky), rotation angle FIXED horizontal,
  y ≈ 0.6. Every 2 phrases: 1-beat dark, re-light at a slightly different size.
  No drift. Stillness.
- **sky_fan** (groove): edge fan held high, palette color, rotation PARKED at a
  small fixed angle (±0.06 — mirroring gives L/R opposition for free), size
  breathes ±8 % with energy over full bars, y drifts 0.55→0.68 across 8 bars.
  Phrase turnaround: 1-beat dark, alternate narrow ↔ wide preset. **No
  continuous spin.**
- **beat_step** (peak; internals replaced v4.4 per RB2 — registry name kept):
  the verified EDGE FAN (byte 51) — the geo 0.50 pose byte is RETIRED as a
  statement carrier (kept only as an extent tag). Steps once per BAR through
  4 mirrored (x, angle) pose marks — (0.50, 0.06) (0.38, 0.10) (0.62, 0.10)
  (0.50, 0.14), instant galvo repositions, mirror opposing; size pops +18 %
  on each beat and decays 0.30 s (a fan pop reads as SPREAD); palette 2-seg
  slow forward flow; steady-on except the LAST bar of each phrase, which
  gates CH1 on the quarter notes (4 clean hits into the turnaround). The
  accent scheduling, halftime divider and whip/stairs/yflip machinery are
  the v2/v4 ones, untouched.
- **build_spin** (lift): begins as sky_fan's look; rotation speed ramps 0→0.30
  and size 0.3→0.9 with build_intensity; wave joins in the final quarter; color
  flow accelerates (forward band); the FINAL beat before the drop goes DARK —
  the gasp before the slam.
- **drop_burst** (impact): hit 0.5 s = white wide GEO fan, size 1.0, max safe
  wave, steady on. Burst = palette 8-seg forward flow, GEO (not anim), opposing
  rotation ≤ 0.6, strobe 8 Hz for the FIRST BAR only, then steady. Tail =
  beat_step behavior with size floored on drop_env.
- **breakdown_dots** (drift added v4.4): dots, tiny (0.15–0.25), palette
  color, static angle; every 4 bars a 2 s glide to a new mirrored x offset,
  the size alternating 0.15 ↔ 0.22 per glide and y drifting a shallow
  8-bar triangle 0.46 → 0.54. Distant stars; must stay nearly still
  (dot_scan is the loud sibling).
- **off**: unchanged.

v4.4 cues (RB2 recipes — user feedback: more scanning dots/fans, the
gradient line, fast fans; every recipe on the existing setters and
field-verified bytes):

- **gradient_line** (groove/peak ring member + the deep alternate): ONE
  parked horizontal geo line (byte 7), rotation FIXED 0.0, y 0.62, liquid
  wave 0.08–0.13. COLOR IS THE SHOW: statement A = 16-seg (byte 186) +
  forward flow 0.10 at size 0.55; statement B = 32-seg (byte 232) + flow
  0.14 at size 0.80 (232 never below size 0.7 — sub-resolution wash);
  alternate per 2 phrases behind the 1-beat dark gap, write-on every 2nd
  change. Peak tier: flow 0.30 + a subtle +8 % accent pop. Deep: 16-seg,
  size 0.42, flow 0.06. Liquid sky wearing the rainbow.
- **dot_scan** (groove + peak): the verified dot field (byte 51), palette
  color flow ≤ 16, size 0.40 + 0.15·energy, y 0.60. Groove tier = eased
  2-bar X glides 0.30 ↔ 0.70; peak tier = the SCAN — 8 instant X steps per
  bar (half-beat stairs cadence), mirrored so the two fields converge-scan
  and cross. Stepped tier only while the movers hold + duty allows
  (yields mid-bar by going DARK); per 2 phrases 1-beat dark, size
  alternates 0.40 ↔ 0.52.
- **matrix_pop** (afterglow ring): dots (byte 51), palette FIXED color, y
  0.58, x steps per bar through mirrored marks (0.40, 0.60, 0.50, 0.35);
  size base 0.32 popping to 0.55 on the accent (0.25 s decay) AND yflip
  alternating per accent — the free editorial cut. Halftime divider and
  the last-bar quarter gate inherited from beat_step; NO strobe spend.
- **fan_wipe** (peak ring): held edge fan (byte 51), palette fixed, size
  0.48, angle parked 0.06, y 0.68. On bar-4/bar-8 turnarounds ONE 1-beat
  gesture, alternating: X WIPE (eased sweep 0.2 ↔ 0.8, direction
  alternating, mirror wipes the fans through each other, 1-beat dark exit)
  and FLYOVER (eased y round-trip 0.90 → 0.58 → 0.90 — pure CH14 inside
  the band). Both walk the whip gate (movers held + duty) and cut to the
  dark beat if a mover snaps mid-sweep; the schedule IS the ≤ 2/phrase cap.
- **mirror_cross** (peak ring): edge fan, size 0.55, angle 0.10 parked, y
  0.62, no spin, no strobe. Alternating PHRASE statements behind the dark
  gap: phrase A (geometry moves) — palette fixed, x stepping per half-bar
  through a 4-bar triangle 0.35 → 0.65 → 0.35 (mirror crosses the fans at
  center); phrase B (color moves) — x parked at 0.50, 8-seg (byte 153) +
  forward flow 0.25: the color chase along the crossed blades.

v4.4 ring prescription (Director policy; SHOW_ARCHITECTURE 11.6): PEAK
lasers = (beat_step, fan_wipe, dot_scan, mirror_cross, gradient_line) @ 5
phrases — beat_step falls to 20 % of peak; GROOVE = (ambient_lines,
sky_fan, converge_diverge, dot_scan, gradient_line) @ 5; AFTERGLOW =
(beat_step, matrix_pop, gradient_line) @ 1 — the post-drop exit ROTATES.
DEEP/LIFT/IMPACT/IDLE unchanged; scissor and pillars stay ring-less heroes.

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

---

## 7. Appendix — the v3 anticipation grammar

Sections 1–6 are the **reactive** language: the room hears a thing and answers
it well. This appendix is the **anticipatory** one — what the room does when
SongBrain knows the drop is 16 bars away. Creative authority is R4 rank 1;
mechanism and gates are SONGBRAIN.md §3; the operator's view is SHOW.md §5.

Everything here is additive. `bars_to_drop < 0` or `drop_ceremony == 0` — which
is what an unknown song, a lost lock or a disabled SongLock publishes — leaves
every branch below cold, and sections 1–6 render bit-identical. That is a tested
claim, not a hope (`tests/test_timeline.py` group 4).

### 7.1 The one idea

> **Perceived light energy goes DOWN while the music goes UP.**

A reactive rig can only get brighter into a build, so the drop has nowhere left
to go. Foreknowledge buys the opposite move: strip the room back for sixteen
bars, take the last beat away entirely, and let the slam be the first bright
thing in half a minute. This inversion is the whole point of the song brain,
and it is impossible without it.

### 7.2 The timeline, in the rig's own vocabulary

| Mark | Stage | Movers | Lasers | Ceiling | Triangle |
|---|---|---|---|---|---|
| −16 bars | `trench` | floor line fades out across −16 → −8 (layer one hands the room back to the front line) | — | wave rate halves | — |
| −8 bars | `strip` | front line holds; FAN → FAN_TIGHT | **layer two strips**: one parked static statement, no spin ramp, no wave | — | — |
| −4 bars | `converge` | all twelve glide to FOCUS over the dancefloor (≤ 0.5 arc/s reaches it inside 4 bars — no dark-move needed) | held | booth → back row fill | — |
| −1 bar | `blinks` | room-wide unison blinks on the beats | held | blinks with the room | blinks with the room |
| −1 beat | `gasp` | **dark** | **dark** | **dark** | **dark** |
| 0 | slam | §3's `drop_slam` + crossing canopy, unchanged | `drop_burst`, unchanged | `shockwave` | accent |

Underneath all of it the Director slides `room_dim` from 1.0 toward
`trench_depth / cruise_dim` and folds it into `grand_master`, so the global dim
arrives at every surface through the master it already obeys — no new wiring,
and one number for the whole room. The per-surface rows above are what each
voice does *on top of* that slide.

**The gasp is delivered by `grand_master == 0`**, not by a message. One beat,
every surface, byte-verified dark on all four. (The `moment == "gasp"` branches
in the surfaces are dead code — SHOW_ARCHITECTURE §11.1 deviation 27.)

### 7.3 Ceremony levels

Chosen per drop by the song's plan, then degraded — never promoted — by
confidence, by the genre's `ceremony_cap` and by the novelty budget.

| Level | Stages it runs |
|---|---|
| 0 | none. The drop is §3's reactive hit |
| 1 | `blinks` |
| 2 | `converge` + `blinks` — and the gasp is licensed from here up |
| 3 | + `trench` + `strip` |

Confidence caps it independently: ≥ 0.90 → 3, ≥ 0.75 → 2, ≥ 0.60 → 1, below
0.60 nothing arms. The gasp needs level ≥ 2 **and** conf ≥ 0.90 **and** the
fingerprint re-confirmed at −4 bars **and** a trusted beat grid **and** budget.

Repeated drops in one song alternate their **reveal variant** — unison pop,
L→R ripple, centre-out bloom, front-vs-floor — so the second drop is not a
replay of the first.

### 7.4 Abort — the failure that must look like nothing

Wrong anticipation is worse than late reaction. A trench for a drop that never
lands (bad lock, the DJ cut the phrase, a radio edit against an extended mix)
is the one visible failure this grammar can produce, so the exit is designed
before the entrance:

* the lock is re-confirmed at −4 bars, before the gasp is committed;
* any gate failing means the gesture is **skipped**, never guessed — the blinks
  carry straight into the slam;
* an abort **eases** `room_dim` back to cruise over one bar, monotonic and
  rate-bounded. Never a snap. A snap back to full brightness mid-trench is the
  single most obvious way for this layer to look broken;
* the slam instant is frozen once, at −1.25 beats, so position jitter cannot
  smear t = 0.

### 7.5 Genre modulation

The same choreography, played differently on purpose (`show/profiles.py`;
numbers in SHOW.md §5.5):

* **`motion_scale`** multiplies every glide rate — house runs at 0.5, i.e. all
  of §1's motion floors halve. The ≤ 0.5 arc/s lit ceiling is unchanged; this
  moves the *authored* speed, not the safety cap.
* **`halftime`** (dnb, dubstep) derives every chase and step rate from the half
  tempo: a 174 BPM groove pulses at 87. Double time returns only in fills and
  the final bar.
* **Sustain** — a dnb or dubstep drop is a 16–32 bar SECTION, so the envelope
  holds a plateau (0.75 / 0.80) from the end of the burst to the known section
  end instead of decaying. §3's tail behaviours run after the plateau, not
  instead of it.
* **Soft drop** (house) — the hit is a one-bar bloom to the palette accent plus
  a canopy GLIDE. No white slam, no strobe. The loudest possible statement in
  this genre is restraint.
* **`wub_follow`** (dubstep) — the 40–120 Hz envelope and its LFO rate drive
  ceiling brightness, mover dimmer and laser size together during the drop
  sustain. It is the genre's signature and the only place in the show where a
  continuous audio follower drives position-adjacent parameters.
* **`strobe_budget_s`** — per song, per profile, from 10 s (dubstep) to 0 s
  (tech house). The 10 Hz house cap stays structural underneath regardless.

### 7.6 Moments

One-shots layered OVER the running look, phrase-quantised, self-expiring:
`room_wave` (2 bars — one wavefront down the depth axis: triangle → ceiling
rows → front-line crest → floor crest half a bar later → laser pop),
`unison_hit` (a beat), `spotlight` (2 bars), `call_response` (1 bar — front
asks, floor answers, ceiling echoes booth→back), `heartbeat` (2 bars, halftime
dim pulses, pre-breakdown), `laser_statement` (half a bar — every other layer
holds so the laser's dark-gap arrival reads).

Placed by the song's plan at structurally known points: chorus entries, vocal
entries where known, breakdown pre-dims one bar early, outro palette
pre-rotation for the DJ's blend.

### 7.7 Afterglow discipline

During a drop tail: **no new gestures.** No palette rotation, no program
rotation, no moments. The earliest change is the first phrase boundary after
the tail ends. A room that keeps talking through its own aftermath sounds
nervous.

### 7.8 Regression

* `tests/test_timeline.py` — the state machine end to end: stage entry in
  bars, the gasp in wall milliseconds, the abort's ease, budget depletion,
  and v2 identity at `timeline_conf` 0.
* `tests/test_show_sim.py` group 10 — the same six, run from the pre-gig
  script (it delegates, so the two cannot drift apart).
* `tests/test_show_sim.py` group 11 + `tests/test_led_programs.py` — the
  ceiling's own realism gates, including the gasp being the only licensed
  black frame.
* `eval_show.py` — the scoreboard on real songs: how far the hit landed from
  the real slam, whether the gasp happened and lasted a beat, whether look
  changes land on section boundaries, whether the colour stayed in the plan's
  family, and whether the strobe stayed inside its budget.

## 8. v4 — THE WOW PROGRAM (motion license, drop arcs, variety, heroes)

Authored from the v4 research annexes (docs/research/RA-promovers, RB-laser,
RC-droparch, RD-variety — all normative; cite them before deviating). The user
verdict driving v4: "looks good, no wow factor; static between drops; drop dies
after seconds; wants fast sweeps, mover strobes on drops, multiple drop
sequences, a down-tilt zone, busking."

### 8.1 Three-tier motion license (amends §1's lit-motion rule)

| Tier | Lit ceiling | Granted when | Extra requirement |
|---|---|---|---|
| groove | 0.5 arc/s | always (today's rule) | — |
| peak | 0.9 arc/s | look ∈ {peak, impact} or fill bars | travel ≥ 0.3 arc AND line-coherent* |
| impact | 1.15 arc/s (82% of slew — the clamp must NEVER touch authored motion) | drop blocks, licensed sweeps | same |

*Line-coherent = shared motion vector or a phased wave with per-head offsets
≤150 ms and period detune ≤15%. Fast INCOHERENT motion remains the banned
amateur signature. Dark-move rule unchanged for everything failing coherence.
Sim group 8 gains: licensed frames are also never slew-clipped, and share a
motion family.

RC's claim that fast lit sweeps are impossible is ARITHMETICALLY WRONG (1.0–1.15
arc/s < 1.4 budget); both mechanisms ship: true lit rakes (RA rank 2) AND
dimmer-runner sweeps / dark-snap volleys (RC's zero-slew alternatives).

### 8.2 The move catalog (RA ranks 1–22 — build order: 1,4,5,6,8,20 → license
tier + 2,7,9 → Drop Kit → down-tilt → pods; rank 18 gated on MID calibration)

Implement as program blocks/gestures, exactly per the annex recipes: strobe-chase
deck (6 patterns), unison/waved beam rake, fly-out/fly-in around gasps,
teleport popcorn, prism rake, fast+lazy ballyhoo, tilt ripple, crowd dip
(down-tilt), X-morph, beam ladder, pod work, searchlights, unison nod, canopy
breathe, ping-pong sweep, rotor (floor), sequential peel, phrase-end blink
fills, gobo morph, beam stab. Wheel changes only in dark frames (unchanged).

### 8.3 Drop arcs (RC — the "drop dies" fix; corpus: median drop = 16 bars,
p90 = 32, current visual = 11.1 s ≈ 5.7 bars)

- New ShowFrame fields (frozen defaults): `drop_bar:-1, drop_section_bars:-1,
  drop_block:-1, drop_fill:0, drop_arc:'', drop_escalation:0`.
- Block clock inside burst+sustain: IMPACT (bar 0, byte-identical hit/burst) →
  RIDE (bars 1–7/block) → FILL (last bar: double-time acknowledgment, may spend
  strobe budget) → SWITCH (one-bar arrival: dark snap to new pose family +
  rotated reveal + accent step + laser statement change) → RESOLVE (tail).
  Boundaries from beat grid when trusted, 8×-bar wall timer otherwise (switches
  soften to lit glides when untrusted).
- FIVE ARCS: A CHASE (rakes + dimmer-runners + volleys), B STROBE (frozen wall,
  chase deck rotates per block, strobe_wall licensed in fills), C CANOPY/DEPTH
  (canopy X alternates, apron washes on fills — gated on calibration),
  D WUB (dubstep grind + wub-following), E SOFT (house bloom, zero strobe, lit
  glides). Vibe defaults per annex; plan may override per drop.
- ESCALATION per showplan: never same arc twice consecutively; drop 1 withholds
  (no floor strobe/strobe_wall) so drop 2 exceeds it; last drop gets the
  "everything" final cell; escalation raises chase density/sweep tier/floor
  participation within budgets.
- AUTO-EXTEND: locked = artifact section end (exists); big_room GAINS
  sustain_level 0.7 (data contradicts its v2 shape); unlocked = loudness-HOLD
  (sustain while loud ≥ 0.45, grace 1.5 s, collapse rule unchanged, cap 48
  bars) + heuristic promotion: non-sustain profiles re-enter sustain at 0.6 if
  loud ≥ 0.55 when the tail would end.
- BIG DROP (manual): dashboard button + APC pad + POST /show/bigdrop. During
  sustain/tail: +16 bars, escalation+1, immediate SWITCH. Outside: full drop
  path, arc = next in cycle, open-ended under loudness-hold. Debounce 2 s.
  Never buys refused strobe; never arms a gasp.
- SECOND WIND: next planned drop within 32 bars ⇒ afterglow hands to PEAK
  (floor +0.1, palette held), never sinks to groove. Trench may begin FROM
  sustain (the strip-down is the exit ramp).
- RE-SLAM: high-confidence slam ≥8 bars into sustain re-enters IMPACT with
  escalation+1; SongLock song-switch mid-sustain = SWITCH arrival, not tail.

### 8.4 Steady-state variety (RD — measured targets are gates, not vibes)

R1 sustain ride ≥90% any-head-moving (from 8.6%) + budget spend ≥70%;
R2 seam discipline: peak enter ≥0.70/exit ≤0.58 hysteresis, min program run
1 phrase, median run ≥15 s, plan re-fires during drop_env>0.3 become 1-bar
re-hit accents; R3 texture layer (±0.05 arc pan drift @20–40 s + tilt breathe)
on every dead-air program ⇒ ≥95% any-head-moving while lit; R4 per-8-bar fills
everywhere + Director moment fallback (fired ≥ planned); R5 WIRE THE CASTING
(_SongModel reads cast/opening_look; rings ∩ cast; adjacent songs share ≤1
groove program); R6 decouple rings (mover 2 / led 3 / laser 5 phrases; peak
laser gets a 2-cue ring); R7 energy-adaptive floors (dim floor 0.22+0.35·loud,
motion_scale ≥0.7 in peak); R8 breakdown presence (floor breath amplitude up,
ember flare per bar, booth stays dark).

### 8.5 Laser moments (RB — 11 moments M1–M11, 3 heroes, coordination law)

Implement per annex recipes as cues/branches: SHEET LIFT (ceremony ≥2 builds),
BEAM WHIP (the room's only sub-second position gesture — lasers own it),
SCISSOR PHRASE (hero, 1-per-4 peak phrases; §4's rotation ban amended:
continuous ≤0.15 licensed for designated hero phrases only), TRIPLE POP,
CONE BLOOM (dubstep sustain voice), WRITE-ON arrivals, CROSS SLAM (drop
variant), CONVERGE/DIVERGE sky sweep (groove motion floor), BEAM STAIRS
(fills only), DUELING PILLARS (≤1/night), YFLIP jump cut. COORDINATION LAW:
lasers support by default (≤30% duty); lead in exactly 4 places (3 heroes +
dubstep sustain); ONE FAST VOICE at any instant (whips require movers held;
mover snaps forbid simultaneous laser statement changes; sole pile-on = drop
burst bar 1); speed assignment by physics (<2 s = lasers, >2 s = movers);
EXTENT RULE: size ceiling as f(|rotate_angle−horizontal|) enforced structurally
(a rotated large pattern must never dip below the Y floor) — bench list in the
annex feeds LASER_PATTERN_TAGS.

### 8.6 Down-tilt APRON zone (user-requested; SHIPS FEATURE-FLAGGED OFF)

Pan-dependent tilt floor `tilt_floor(pan)` + APRON pose (front line washes the
floor strip before the booth). Structural in finalize(): in-zone dimmer ≤0.4,
strobe=0, prism off, dwell ≤2 bars auto-lift. NEW config MH_APRON_* recorded by
a dmx_calibrate `tdown` flow — the user calibrates TOMORROW; until the real
values land, APRON is unavailable and arc tables skip it. Lasers are NEVER
part of down-tilt grammar. Crowd dip priced ≤3/night.

### 8.7 Regression additions

Sim: drop-arc group (switch-ups on 8-bar boundaries ±½ frame at 124+174 BPM,
fills exactly the last bar, CHASE lit frames never clipped, whole-arc strobe
seconds ≤ budget, drop_arc=='' byte-identical to today, RESOLVE always fires
under lock-loss at every block boundary, re-slam cases); one-fast-voice
invariant; extent rule across cues×phases; license-tier coherence checks.
eval_show: sustain coverage ≥0.9 locked / ≥0.6 unlocked; switch-up count =
floor(bars/8)−1; every RD target above as a scored column.

## 9. v4.2 — THE BINARY GRAMMAR (user feedback 2026-08-18, normative)

User verdict on v4.1: better, but drops need MORE STROBE (the WLED strips can
strobe very brightly), more VARIATION (hit is always the same white-gobo fan
sweep-out; ride is always alternate-brightness beams), and a new intensity
flavor: fixtures cycling fully ON/OFF — binary cuts, not full-vs-dim. Two
requested signature effects. Goal remains a Levity-grade bass show.

### 9.1 Binary intensity mode
A HARD-CUT intensity grammar (0 ↔ 1, no easing) joins the analog one as a
deliberate flavor — used by the gestures below and as a peak-energy variant of
crossover's odd/even flip (hard cut replaces the 0.35/0.9 melt when
energy > 0.75). NOT global: texture layers/breathing stay analog. Per-head
gate rate stays ≤ 10 Hz structural, always wall-clock.

### 9.2 scatter_chase — the user's favorite (new program + drop block)
Movers CONTINUOUSLY MOVING while binary alternate-flashing between heads —
beams thrown in all directions. Base motion: per-head ellipses (ballyhoo
family, phases scattered, detune ≤ 15%); flash pattern: 1–2 heads lit at a
time walking the line (L→R, R→L, blue-noise), or odd/even hard flips.
Tiers: groove (slow travel 0.10–0.2 arc/s, per-beat walk), peak (0.5–0.9
arc/s, 8th-note walk), drop block (impact license 1.15, 8th–16th walk;
per-head rate stays ≤ 10 Hz). Register in MOVER_PROGRAMS + groove/peak rings
+ Drop Kit deck. Floor line joins a half-beat late (echo law).

### 9.3 down_matrix — heads down, cycling on/off (new program + drop block)
All heads tilt to the LOW end of the calibrated window (tilt 0.02–0.12 —
"beams into the crowd airspace"; this is inside the user-calibrated safe band,
NOT the APRON floor-wash), pan spread FAN_TIGHT, position static or drifting
≤ 0.05 arc/s. Heads cycle fully ON/OFF: patterns rotate per 4 bars — blue-noise
random (no repeat till all fired), L→R / R→L runs, odd/even, center-out,
pairs. Rate: per-beat in groove/peak, 8ths in drop blocks. Color: palette or
white per the block's one-dimension rule. DOWN_ZONE_DIM_CAP (default 0.85)
caps dimmer while tilt < 0.15. Registered in peak ring + Drop Kit deck +
a slow breakdown variant (per-bar cycling at dim 0.4).

### 9.4 Strobe-forward drops
- LED ceiling: strobe_wall PROMOTED into impact hit + burst for arcs A/B
  (full-brightness white/accent alternating rows, ≤ 10 Hz, wall-clock); the
  ceiling is the room's brightest strobe surface — use it as such on drops.
- LED strobe spend is metered separately from lamps: LED_STROBE_WEIGHT
  (default 0.5) — ceiling strobe-seconds bill the room budget at half cost.
- Mover strobe budgets rise: dubstep 10→14 s, big_room 8→11 s, dnb 6→9 s
  (config; house 10 Hz cap and structural caps unchanged).
- Burst bar 1 stays the sanctioned pile-on; blocks may now schedule ONE
  full-room strobe bar (movers+ceiling+laser gate) per 16 bars within budget.

### 9.5 Drop-hit variants (kills "always the same")
The hit rotates through ≥ 4 variants via the reveal ring, per drop:
H1 white wall snap (current); H2 DOWN SLAM — snap to down_matrix pose,
all-ON binary, peel up over the first bar; H3 SCATTER HIT — snap to
blue-noise scattered aims, unison flash-on, then scatter_chase; H4 CROSS
slam (existing pose). Hits vary texture too: gobo on/off and white vs
palette-accent alternate per the one-dimension rule. The arc's block deck
must NOT open every drop with the same block family two drops in a row
(extend the never-same-arc rule down one level to the opening block).

### 9.6 Dynamic ride-out
Tail (RESOLVE) gains variants cycled with the hit variant: T1 unison pulse
decay (current); T2 walking flash-out — the binary walk slows 8ths→quarters→
bars as drop_env decays, last head fades analog; T3 down_matrix decelerating;
T4 scatter_chase with travel slowing to lazy tier. Ride blocks (sustain)
must draw from ≥ 3 gesture families across any 4 consecutive blocks
(sequencer-enforced) so no ride is a single texture.

### 9.7 Regression
Sim additions: binary gestures' per-head gate ≤ 10 Hz at 124+174 BPM;
down_matrix tilt within [0.02, 0.15]+cap and dim ≤ DOWN_ZONE_DIM_CAP in-zone;
scatter_chase lit-motion tier compliance while flashing (motion license
applies to the MOVING heads even when unlit between flashes — dark-move
exemption applies only to snap frames); hit-variant ring rotates (4 drops =
≥ 3 distinct hits); ride diversity rule; LED strobe weight billing.
eval_show: hit-variant distinctness column; ride gesture-family count.

## 10. v4.3 — APRON IN THE SHOW + build_rise integrity (2026-08-19)

APRON is calibrated and available but the auto show never deploys it — fix by
deployment, not by waiting: (1) crowd-dip joins the peak moment-fallback
rotation (priced ≤3/night as before) AND ceremony convergence at level ≥2
alternates FOCUS ↔ apron-dip on the reveal ring; (2) arc C (canopy/depth) fills
use apron washes NOW (the gate that kept them stubbed is dead); ensure arc C
actually enters rotation (add to big_room/house secondary cycles); (3) hit
variant H2 (down-slam) deepens to the true apron zone when available; (4) a
breakdown apron-searchlight variant (one head slowly washing the front floor,
30 s period, ≤0.4 dim). Eval: an "apron appearances per set" column; target
≥1 per 30 min at night_arc ≥0.5.

build_rise freeze (user report): diagnose with the flight-recorder lead
(logs/dmx_flight.json shows a watchdog restart on 'sweep' 2026-08-18 23:47, no
exception — possibly a second mode) AND the wedge hypothesis: build_rise holds
its glide when build_intensity stalls/flaps (structure heuristic), reading as
frozen. Whatever the cause: build_rise gains a liveness floor (the texture
layer + nod must run throughout builds — a build may never render < 95%
any-head-moving), and the fix is regression-locked at 124+174 BPM with
build_intensity flap patterns.
