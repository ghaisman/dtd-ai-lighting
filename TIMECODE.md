# TIMECODE — hand-authored show contract (v2.0.1, 2026-08-20)

> **v2.0.1 — the integrator's open issues, closed.** The strobe budget
> the validator PRICES is now the number the room's meter BILLS (§5b);
> L7b is re-priced per lane against the music each lane answers, with
> the arithmetic that forced it (§5a); the dry render judges an event
> against the statement in force at its own instant; a chop lost inside
> authored darkness, an excursion stepped over at a canon boundary and
> two lanes running one rhythm are all named rows now; `eval_show`'s
> wire metrics scope to the LOCKED_HARD window and report the whole
> render beside it; `authored` is exempt from the resolved-cue hold cap
> because it is the schedule player, not a look.

> **v2.0 (2026-08-20) — THE AUTHORED SHOW OWNS THE CLOCK.** A contract
> change, not a patch. `RL-diagnosis.md` measured what v1.x's craft law
> ("author ARRIVALS, delegate per-beat texture to the running programs";
> "≤ 5 accents per 8-bar block"; "120–180 events per 4-min track")
> actually produced on the two shipped INZO shows:
>
> * **0.2 authored events per beat inside the drops** — 8 authored instants
>   for the 32 beats, 128 sixteenths and ~70 onsets of an 8-bar Overthinker
>   drop, of which 6 rendered.
> * **One laser statement held 88 s across two drops** (a horizontal line
>   pinned at bar 10, released at bar 43 — nobody wrote the release), and a
>   laser image that differed from the previous bar in **13 % of bars**.
> * **15 of 18 authored laser gestures produced no light at all.**
>   `beam_whip` ×4, `triple_pop`, `scissor_arm`, `sheet_drop`, `laser_dark`
>   are names in `MOMENT_BARS` that `dmx/laser.py` never reads. The v1
>   validator checked that the name was in a dictionary.
> * **The generative layer fought the show.** Inside Angst's main drop the
>   hero scheduler dimmed the whole room to 40 % four times (9.4 s of the
>   loudest 35 s), and three ring rotations changed the laser, the movers
>   and the LEDs on clocks nobody authored.
> * **A one-frame glitch at the biggest instant of the show.** At 181.32 s
>   a `look: auto` release authored on the same instant as the slam landed
>   one tick *before* it, and for 10 ms the room published
>   `peak / scatter_chase / scissor / grand_master 0.4`.
>
> v2.0 repeals the density law and answers all five, on the user's own
> direction: *"Every single beat, every note, every moment should be
> choreographed and dynamic, like a professional laser show."*
>
> 1. **§1a — `authority: "exclusive"`.** Under it, from `LOCKED_HARD` to
>    show end, every change of published room state traces to an authored
>    cue. The hero scheduler, the three ring rotations, the fallback moment
>    injector, the ceremony/drop envelope, the palette rotator and the
>    structural look engine are **inert**. `shared` is v1.x, unchanged, and
>    is the default — every shipped show keeps loading and behaving exactly
>    as it did.
> 2. **§1b — the PATTERN cue type.** A note-resolution show is ~950 events.
>    Statements, gestures and off-grid hits stay hand-written JSON (~120
>    entries); the tick layer becomes a bar-length deterministic step
>    sequencer, **expanded at load** into ordinary per-step events, written
>    to `<song>.timecode.expanded.json`. No randomness anywhere.
> 3. **§1c — `lasers.state` / `lasers.gesture`, and the SCHEDULE.** The
>    laser pair gets its own eleven-dimension address space and fifteen
>    gesture macros defined as DATA in `docs/shows/_gestures.json`. The
>    expanded laser list is published on the `ShowFrame` so the DMX thread
>    evaluates it by song position at frame precision.
> 4. **§1d — the 25 % bed and the triangle's own dim.** `triangle.dim`
>    exists at last; `movers`/`ceiling`/`triangle` are held at the bed level
>    for the whole show, with ONE exemption — strobe-class ceiling events.
> 5. **§3 — the ordering fix.** State cues sharing an instant with an
>    impact dispatch one frame AFTER it.
> 6. **§5 — the validator becomes a GATE.** It dry-renders every authored
>    name against a real `ZQ03251Laser`, refuses bench-unverified bytes, and
>    computes every L1–L16 metric on the expanded list with numbers.

> **v1.5 (2026-08-20)** — two amendments, both forced by gate 4's LIVE
> REALISM run against the real server (logs/timecode_gate4.json), which
> returned ready with them recorded as flags rather than fixed.
>
> 1. **§2 — WHICH ANCHOR the engine asks is now part of the contract.** The
>    code asked for "the first anchor still ahead of us", and that made the
>    arm time depend on which side of one instant recognition happened to
>    land: six fresh boots of Overthinker locked at 3.63/4.12/5.38 s and
>    armed at ~6.0 s, or locked at 6.51/6.56/7.40 s and armed at ~27.0 s.
>    A 21-second cliff, from nothing but the 5.335 s anchor being 0.7 s
>    behind the lock instead of 0.7 s ahead — while its audio was still in
>    the band ring, recorded and unasked. §2 now requires the engine to ask
>    the anchor it can still hear.
> 2. **§2 — the operator must be able to see the tracker DISAGREE.** The
>    hard lock's persistence through a song change is correct and stays
>    exactly as specified. Being unable to see it is not: gate 4 watched the
>    tracker name the new song at ~7.4 s while NOW PLAYING published the old
>    one for another 23 s, diagnosable only by comparing two fields of the
>    same payload by eye.

> **v1.4 (2026-08-20)** — one amendment, forced by the last untested gap in
> the chain: every gate, and every version above, verified the hard lock
> DIGITALLY — the library file against a replay of itself. The user plays
> songs through SPEAKERS into a MIC. Measured through a modelled
> speaker→room→mic chain at the ordinary end of realistic (±6 dB tilt, room
> modes to ±8 dB, 15–25 dB SNR, RT60 0.3 s), the v1.3 anchor patch lost up
> to 0.9 of its own score, 19 of 54 anchor confirms fell below their bars,
> and on two anchors a position three seconds WRONG outscored the right one.
> The mechanism is arithmetic: a static transfer function adds the same dB
> offset to every window of the patch, and nothing in v1.3 removed it.
> **§2 now requires invariance to a static per-band gain, and states what
> that costs.** (Recognition — the fingerprinter — was measured over the same
> chain and needed no change: 176/176 correct locks, zero misidentifications.
> logs/gate/roomchain_report.md.)

> **v1.3 (2026-08-20)** — one amendment, forced by the first LIVE test while
> all three release gates were green. §2 opens "when songlock's incumbent is
> a timecoded song" and never said how the room DECIDES that. The code's
> answer was a display-name comparison, and the live server publishes the
> songbrain artifact's name (`auto INZO - Overthinker`) rather than the WAV
> stem the show file is authored against — so for Overthinker the answer was
> permanently "no", REFINING was never entered, LOCKED_HARD was structurally
> unreachable, and not one authored cue could fire. Angst, having no
> artifact, worked; the bug bit exactly the STUDIED songs, which is most of
> the library from here on. Every gate harness fed synthetic titles matched
> against show files built from those same titles, so the identity question
> was a tautology in all three. **§2 now states the identity contract, and
> the engine must be able to SAY when it cannot satisfy it.**

> **v1.1 (2026-08-20)** — three amendments, all forced by the section 4 gate
> run against the real WAVs (logs/timecode_gate.json). They change the
> CONTRACT, not just the code, so they are written into the sections they
> belong to and marked `v1.1` inline:
>
> 1. **§1** `look: auto` / `palette: auto` release the pin, like every other
>    track. Before v1.1 a show file could pin a look but never hand it back.
> 2. **§2** the anchor evidence's timestamp convention is now normative (the
>    live analyzer's, not the offline window's), and `confirm_n` is a
>    per-file decision with a stated cost, not a house default of 3.
> 3. **§3** during a drop envelope the structural promotion OVERLAYS an
>    authored look pin and hands it back at the tail: **an authored look
>    states the scene between slams; the slam machinery owns the slam.**

**Status: build contract.** v2.0's normative inputs are
`docs/research/RL-BRIEF.md` (the 16 craft laws, the 28-primitive vocabulary,
the drop template and the engine ask), `docs/research/RL-fixture-envelope.md`
(what the 2× ZQ03251 can actually do — ground truth; nothing is authored
past it), `docs/research/RL-diagnosis.md` (why the shipped shows read as
boring, with numbers — every failure it names is a regression the validator
now makes impossible) and `docs/research/RL-lasershow.md` (the craft).
Annexes: docs/shows/inzo_overthinker_timeline.json +
_evidence.md, docs/shows/inzo_angst_timeline.json + _evidence.md (verified
landmark tables — NORMATIVE; every time in a show file must trace to one), and
the timecode craft brief (analysis workflow result; its authoring laws + density
tables are NORMATIVE for the show designers). User intent: "looks like a person
deliberately pre-programmed this."

## 1. Show file — docs/shows/<song>.timecode.json

{ song, source_file, grid: {bpm, downbeat0_s, constant: true},
  hard_lock: { anchors: [{t, feature_note}] (the timeline's
    fingerprint_landmarks), confirm_n: 3, tol_ms: 60 },
  cues: [ {at: {bar, beat16} | {t_s}, label, track, action, params, dur?} ] }

- `at.bar/beat16` = authored on the verified grid (bar floats allowed);
  `at.t_s` = absolute seconds for OFF-GRID hits (e.g. Overthinker DROP 2B at
  202.728 — the slam drags 65 ms behind bar 76; author to the SOUND, not the
  grid). Loader precomputes every cue to seconds via the grid once.
- `track` ∈ {look, movers, lasers, ceiling, triangle, moment, ceremony,
  room, accent} — cue actions ride EXISTING machinery (set look/program/cue/
  pose/moment/arc/hit-variant/room_dim/strobe grants); `accent` = a one-shot
  scheduled multi-surface hit at the exact instant (the timecode signature:
  syncopated hits reactive systems cannot do).
- **v2.0 — the craft law is REPEALED.** v1 said "author ARRIVALS, delegate
  per-beat texture to the running programs", and the density brief beside it
  said "≤ 5 accents per 8-bar block" and "120–180 events per 4-min track".
  The shows hit those numbers exactly, and `RL-diagnosis.md` measured the
  result: 0.2 authored events per beat inside the drops, one laser statement
  held 88 s across two of them, and a hero scheduler dimming the room to
  40 % at instants nobody wrote. **The new law: the author owns every beat;
  the generative layer is a bed, not a collaborator.** See §1a — under
  `authority: "exclusive"` nothing the show did not write may change the
  room. Under `shared` the v1 law still stands, and every show written to it
  still runs.
- **v1.1 — `auto` releases a pin, on EVERY track that takes a name.**
  `{track: look, action: look, params: {name: auto}}` hands the look back to
  the structural engine; same for `look.palette`, and for the
  `movers.program` / `movers.pose` / `lasers.cue` / `ceiling.program` cues
  that already spelled it that way. A pin with no release is a pin for the
  rest of the song: both v1 INZO files pinned `lift` before a drop and never
  let go, and the room played the whole drop section as the build. Author a
  look for the section it describes, then `auto`.
- All v4 safety/legality laws bind unchanged (budgets, one-fast-voice, dark
  gaps, extent, two-band tilt, gasp gating). Hand authorship changes WHO
  chooses, never what is legal.

## 1a. Authority — who owns the clock (v2.0; RL-BRIEF L1)

Header key, default `"shared"`:

```json
"authority": "exclusive"
```

**`shared`** is the v1.x contract, byte for byte: the show authors arrivals
and the generative Director supplies texture underneath. Every show file
written before v2.0 is `shared` by omission and behaves exactly as it did.

**`exclusive`** means: from `LOCKED_HARD` to show end, **every change of
published room state traces to an authored cue.** The Director stands the
generative layer down for the duration —

| what | where | why it had to go |
|---|---|---|
| the hero scheduler | `_update_heroes` returns before it can arm; a running hero ends | it dimmed the room to 40 % four times inside Angst's main drop, 9.4 s of its loudest 35 s, at instants nobody authored |
| the three ring rotations (lasers 40 bars, movers 16, LEDs 24) | `_publish` freezes the auto cast to whatever the room was wearing at the lock | the peak laser ring is 107 s at 90 BPM — longer than any drop — which is why both halves of each Overthinker drop pair wore the same laser statement, and why "which ring member happened to be on deck" was the only difference between drops |
| the ceremony / drop envelope | `_update_ceremony` returns inert; `ceremony.drop` is a validator ERROR | a 2.6 s envelope governed 2.6 s of a 35-second drop and then handed the room to a ring; it resets the arc block clock on every re-use, and on a `sustain_locked_only` profile it collapses to the v2 tail |
| the fallback moment injector, the plan's own moments, the section-entry palettes | `_update_moments` returns 1.0 | all three fire on a clock the author did not write, and the fallback takes the single moment slot an authored accent needs |
| the palette rotator | `_update_palette` holds | palette is the cheapest large-scale change the rig has, which is exactly why an exclusive show authors every step of it |
| the structural look engine | `_update_look` responds only to a pin | a look change nobody wrote is an unrequested state change, and the rendered timeline diff must be 0 |
| the v1.1 slam overlay | `_tc_slam_overlay` returns False | there is no slam machinery left to hand the look to |

All of it is restored on the very next tick after the lock is lost or the
show ends: **a show that ends must leave the room exactly as generative as
it found it.** `TIMECODE_EXCLUSIVE_ENABLED = False` forces the whole
registry back to `shared` without editing a file — the switch you want at
22:00 if the new path ever misbehaves.

**Test:** `tests/test_timecode.py` group 15 runs the SAME show at both
authorities. Under `exclusive` the look, palette, mover program, laser cue,
LED program, drop phase and hero dim change **zero** times, and every other
published change traces to a dispatch within 60 ms; under `shared` they
move. A result without that control would prove nothing.

## 1b. The PATTERN cue type (v2.0; RL-BRIEF §4.1)

Count first. A note-resolution Overthinker is ~30 statements + ~70 gestures
+ ~450 laser ticks + ~400 bed events ≈ **950 events** — 7–9 thousand lines
of per-event JSON, unreviewable by eye, un-auditable against the
anti-periodicity law, and unfixable in bulk when the bench corrects a byte
or the transcription corrects a lane.

So hand-written per-event JSON stays the right form for **statements,
gestures and every off-grid hit** (~120 entries), and the **tick layer** —
which is by nature a rhythm applied to a lane — is authored as a bar-length
step sequencer, **EXPANDED AT LOAD** into ordinary per-step events. A
pattern of one step is a per-event cue, so nothing is lost by having the
sequencer.

```json
{"at": {"bar": 27, "beat16": 0}, "track": "lasers", "action": "pattern",
 "section": "DROP1", "rank": 3, "params": {
  "len_bars": 2, "repeat": 2, "grid": 16,
  "lanes": {
    "size":  {"unit": "both", "steps": "x..6..x.6..x.6..|x..6..x.6..x.x..",
              "hit": 0.60, "env": [0, 2, 6]},
    "gate":  {"unit": "both", "steps": "........x.......|........x.....x.",
              "ms": 75},
    "color": {"unit": "L", "steps": "a.......b.......|a.......b.......",
              "tokens": {"a": "c1", "b": "c2"}},
    "x":     {"unit": "both", "steps": "................|............0246",
              "range": [0.25, 0.45]}},
  "vary": {"cycle": ["A", "A", "B"],
           "B": {"lanes": {"gate": {"steps": "....x.......x...|........x......."}}},
           "swap_units_every_bars": 4, "cycle_beats": 3}}}
```

* `len_bars` × `repeat` is the window. `grid` is steps per bar — **16 in
  4/4, 12 in a 3-beat bar** — or `{"onsets": "wub", "quantize": 32}`, in
  which case the lane's steps are applied to successive **transcribed
  onsets** from the timeline annex instead of to grid slots. That is what
  makes "every note choreographed" literal, and it lands on the SOUND.
* **Step grammar**, one character per step, `|` and whitespace ignored:
  `.` rest · `x` hit at the lane's `hit` · `1`–`9` hit at
  `base + (hit − base)·n/9` · for `x`/`y`/`angle` lanes `0`–`9`,`a`–`f` =
  16 positions across `range` · `-` **sustain** (extends the previous
  event; it does not make a new one) · `_` forced return to `base` · `s`
  (gate lanes) burst at `hz` for `ms`. A step string that does not fill its
  window is a **load error** — a miscount is a rhythm the author did not
  write.
* **Lanes.** Lasers: `size` (T1), `size_follow` (T2 — reads the annex's
  `wub_lfo` segments and renders one event per extremum, **switching rate
  when the bass does**), `gate` (T3), `color` (T4), `x`/`y`/`angle` (T5,
  G1/G2/G10), `yflip` (T6), `draw` (G9), `pattern` (T7), `lit`. The bed:
  `dim` (the rhythm-echo chase), `pose`, `flash` (a per-surface accent with
  its own `dur_ms`), `program`.
* `unit` ∈ `both` / `L` / `R` / `alt` (alternate per HIT — a canon without
  a second cue), in **room space**: 0 = house left, 1 = house right, and the
  engine converts for the mirrored right unit.
* **`vary` is the only variety mechanism, and it is enumerated.**
  `cycle` selects named sub-patterns per repetition; `swap_units_every_bars`
  rotates the L/R roles; `cycle_beats` re-phases one lane on a cycle
  coprime with the bar (L7d) — and needs `repeat` > 1 to have anything to
  re-phase. **No randomness anywhere:** two loads of the same file produce
  byte-identical expansions, which is the only way a rehearsal means
  anything.

The expansion is written to **`<song>.timecode.expanded.json`** — every step
with its instant, unit, dimension, value and source cue — because the
validator, the gate and a human all have to audit the same list, and a bulk
fix has to be visible as a diff. `python -m show.timecode expand <file>`
writes it on demand.

**Pattern and gesture cues are CONTAINERS.** The loader expands them and
removes them from the dispatch list; the expanded steps are what fire, and
the **missed-cue policy of §3 applies per EVENT** — a jump past a step drops
that step and nothing else. `show.source_cues` keeps the hand-written list,
so the cue sheet still reads as the author wrote it.

## 1c. `lasers.state`, `lasers.gesture`, and the schedule (v2.0)

**`lasers.state`** is the STATEMENT layer: a per-unit base that persists,
re-asserted on seek, released at show end. It re-bases only the dimensions
it NAMES, which is what makes "same fan, new colour" one line.

```json
{"at": {"bar": 27, "beat16": 0}, "track": "lasers", "action": "state",
 "params": {"unit": "both", "lit": true, "pattern": "fan", "color": "c1",
            "size": 0.9, "x": 0.25, "y": 0.65, "angle": 0.0,
            "symmetry": "mirror", "palette": "bloodmoon"}}
```

Domains: `unit` both/L/R · `pattern` ∈ `fan` (`edge 51`), `wide_fan`
(`geo 158`), `line` (`geo 7`), `dots` (`dots 51`) — all four field-verified
— and `cone` (`geo 71`), **bench-gated on `circle_verified`** · `color` ∈
white red blue pink cyan yellow green, `c1`/`c2` (through the header's
`laser_palettes`), `seg2`/`seg8`, and `seg16`/`seg32` bench-gated on
`seg_verified` · `x`, `y` in ROOM space · `angle` in the static band **or**
`"spin": {"v": 0.12, "ccw": false}` · `symmetry` ∈ mirror unison opposed
crossed canon solo_L solo_R · `canon_offset` ∈ 1/8, 1/4, 1/2.

A state cue's identity is `(lasers, state, unit)` — the L and R statements
are two dials, and collapsing them would re-assert only whichever was
written last after a seek.

**`lasers.gesture`** fires one of fifteen macros, every one of them defined
as DATA in **`docs/shows/_gestures.json`** so an author can add the
sixteenth without engine code and the validator can still dry-render all of
them: `wipe_through` `flyover` `stairs` `strobe_burst` `black_stab`
`color_snap` `white_hit` `cross` `uncross` `write_on` `angle_sweep` `solo`
`canon` `freeze` `rehit`. A macro declares which parameters it `reads`; one
it ignores is a **load error**, because a parameter the macro never reads is
a note that never lands. A `kind` that is not in the registry is a load
error too — that is `beam_whip`, refused at the door.

**The schedule.** The expanded laser list is published on the `ShowFrame` as
an immutable `LaserSchedule`, together with `song_pos_s` (the locked
position, every tick, −1 before `LOCKED_HARD`). `dmx/laser.py`'s `authored`
cue evaluates it at `song_pos_s + LASER_SCHEDULE_LEAD_S` **in the 40 Hz DMX
thread** rather than waiting for Director tick dispatch, so steps land at
FRAME precision on the surface's own path and a seek or a late lock
re-asserts the whole statement for free. The consumer contract is exactly:

```
sched.lead_s              seconds to add to song_pos_s before lookup
sched.state_at(t)         the statement in force at t, per unit
sched.active(t)           events whose [t_s, t_s+dur_s) covers t
sched.window(t0, t1)      events with t0 <= t_s < t1, in order
sched.index_at(t)         first index with t_s >= t (bisect cursor)
sched.palettes            name -> {c1, c2, bed_hue_deg}
sched.events              the whole tuple, sorted by t_s
```

Everything is immutable and precomputed. The Director still dispatches every
step as a cue as well — that is the missed-cue policy, and it is what makes
a bed step land — but the laser's bytes come from the schedule.

## 1d. The bed: 25 %, and the one exemption (v2.0; RL-BRIEF L12)

Header:

```json
"bed": {"regime": "A", "level": 0.25}
```

`movers`, `ceiling` and `triangle` rest at `level` for the whole show.
**Regime A** is a hard multiplicative ceiling — the drop slam renders at
25 % too, which is the point: the lasers are the voice. **Regime B** is a
resting level with authored impact excursions; the file is written for both
and the loader keeps the half the header asks for (`"regime": "B"` on a cue
drops it under A, and the reverse). Authoring once for both is what lets the
user change their mind about the impact without a rewrite.

**The triangle finally has a dim.** `triangle.dim` is a state action,
`"triangle"` joins `SHOW_DIM_SURFACES`, `ShowFrame` gains `dim_triangle`,
and `EffectRunner._apply_output_gain` folds it in as
`master × dim_triangle × the operator's TRI slider` — so a show holding the
booth at 25 % and an operator who then pulls TRI to 50 % get 12.5 %, which
is what both of them asked for. It inherits state re-assertion,
release-on-show-end and the busk gate for free. (`DIM_SURFACES` — the
OPERATOR's three faders and BUSKING §1.8's frozen vocabulary — is
deliberately unchanged: a surface in the operator's vocabulary that no
operator control reaches would be a worse lie than two lists.)

**THE STROBE EXEMPTION.** The single exemption to the hard bed is a
**strobe-class** WLED ceiling or triangle event, which flashes full and
falls straight back. It is a CLASS, named in `LED_STROBE_CLASS` /
`config.TIMECODE_STROBE_CLASS` (`strobe_wall`, `white_pop`, `strobe`,
`blinder`, `strobe_burst`, `led_strobe`, `white_hit`, `pre_hit_flash`), and
it is time-capped by `TIMECODE_STROBE_EXEMPT_MAX_S` so a "strobe" held for a
bar cannot become a dim excursion wearing a strobe's name. **The movers have
no exemption at all** — a lit mover at full through a snap move is the
DARK-MOVE rule's problem and `MH_APRON_DIM_MAX` is eye safety.

**The laser pin is a gate, not a level.** CH1 is binary (0/235) and
`dim_lasers` is a 0.05 threshold: `0.5` and `1.0` are byte-identical on the
wire. "Pin at 100 %" therefore means `lasers.arm on` + `lasers.dim 1.0` at
bar 0 and **no `lasers.dim` below 1.0 anywhere in the file** — the validator
refuses one. Every laser darkness is authored as a gate event or `lit:
false`.

## 1e. Per-surface accent lanes (v2.0)

`accent.hit` gains **`dur_ms`**, and the Director publishes
`ShowFrame.accents` — `((surface, name, t0, dur_s), …)` — one lane per
surface. The diagnosis's root cause 7 was one `frame.moment` field held for
`MOMENT_BARS`: a `white_pop` occupied a whole bar although the pop lasts
150 ms, so two accents in one bar could not coexist. With per-surface lanes
a ceiling pop on the "and of 2" and a triangle bump on beat 3 are two
different surfaces answering two different notes. `frame.moment` is still
published underneath for every surface that reads it today, and an accent
with its own `dur_ms` now ends when the author said rather than
`MOMENT_BARS` later.

## 1f. The rest of the header (v2.0)

```json
"laser_palettes": {"bloodmoon": {"c1": "red", "c2": "pink", "bed_hue_deg": 345}},
"lanes_file": "inzo_overthinker_timeline.json",
"lane_map": {"DROP1": {"kick": "size", "snare": "gate", "wub": "size_follow",
                       "vocal": "yflip"}},
"sections": [{"name": "DROP1", "kind": "drop", "from": {"bar": 26},
              "to": {"bar": 34}, "rank": 1}],
"strobe_budget_s": 12.0,
"allow_unverified": false
```

`sections` are the §5 metering buckets — every density floor, every
anti-periodicity window and the escalation score is per section, and a
metric measured against the wrong column of the L4 table is worse than no
metric. `kind` ∈ intro speech ambient groove verse breakdown build drop
drop_body fill outro void; `rank` is the drop rank the reserved-word ladder
and the escalation score key on. Cues may also carry `section`, `rank` and
`regime` individually.

`strobe_budget_s` is the show's own CH1 gate-seconds allowance: **under
exclusive authority the AUTHOR is the budget**, inside the hard ceilings.
Nothing here can raise `LASER_STROBE_MAX_HZ` or the 10 Hz house rule; the
validator prices every authored gate step and burst against the budget so
the room's own meter never has to degrade one. A refused grant degrades to a
size stab, never to nothing, and increments `frame.laser_gate_refused` — a
show the validator priced correctly renders **0**.

`allow_unverified` is the bench-tag escape hatch and is **never set on a
gate run**: `RL-fixture-envelope.md` §0 records that the bench session has
never run, and a note-resolution show authored against a guessed CH5 select
is wrong on every one of thousands of cues.

## 2. Hard lock (the user's recognition contract)

When songlock's incumbent is a timecoded song: enter REFINING — at each
authored anchor instant, compare live band-energy signature against the
precomputed expectation from the source file (the anchors were chosen for
unique spectral signatures); a match within tol_ms confirms, a strong miss
re-seeds position search around the fingerprint estimate. After confirm_n
consecutive confirms → **LOCKED_HARD**: timeline_conf pinned high, rival
switching DISABLED, sticky-coast demotion DISABLED, position advances on the
grid clock with only micro phase nudges (≤20 ms) from subsequent anchors;
exit ONLY by manual relock, panic, song end + grace, or total silence >10 s.
Before LOCKED_HARD the generative show runs normally — no cue fires on an
unconfirmed position (a wrong timecode cue is worse than none).

**v1.5 — THE ENGINE ASKS THE ANCHOR IT CAN STILL HEAR.** REFINING begins
whenever the tracker names the song, which may be seconds after an anchor
has already gone past. The band ring holds `TIMECODE_BAND_BUFFER_S` of live
audio, so that anchor's evidence is usually still there — and an anchor
whose evidence is in the ring is an anchor that can be answered. The engine
therefore selects the **oldest anchor it has not yet asked whose whole
confirm scan is still resident in the ring**, and falls back to the first
anchor ahead only when nothing behind it can be answered any more.

What this does NOT change is the whole of its safety:

* **An answer is an answer.** A retrospective confirm runs the same
  `AnchorMatcher.confirm` on the same ring, against the same precomputed
  patch, the same per-anchor bar (recorded rival + `CONFIRM_MARGIN`, clamped)
  and the same v1.2 calibration. It is scored on MORE evidence, not less:
  residency demands the full ±`tol_ms` search plus the patch either side,
  where a live confirm is allowed to run off the ring's leading edge.
  Measured, the two answers are bit-identical — same outcome, same score,
  same offset.
* **`confirm_n` still counts WITNESSES.** An anchor is asked once. Its audio
  lingering in the ring does not make it two, and in particular the anchor a
  re-seed just fitted the position to can never then "confirm" that position.
* **Nothing fires on an unproven position.** Arming still requires
  `confirm_n` consecutive confirms; no bar is lowered anywhere.
* **Ordering is oldest-first.** Several passed anchors can be resident at
  once and they are independent evidence, so the ordinary per-tick path
  walks forward through all of them (10 ms apart). Oldest-first because it
  is the order a punctual lock would have used, because confirming a newer
  anchor first would move the position the older ones are then judged
  against, and because the oldest resident anchor is the one about to fall
  out of the ring.
* **Residency decays, it does not arrive**, so the selection is made at the
  two moments the engine already picks an anchor — entering REFINING, and
  after a re-seed — and there is no per-tick rescan.

The reach is **the ring's own span, less the patch's lead and the confirm's
tolerance** (only the ring's TRAILING edge limits it), read from
`LiveBands.span` and never assumed: `TIMECODE_BAND_BUFFER_S` sizes the ring
in ROWS (buffer × the Director's tick rate), and the analyzer publishes
slower than the Director ticks, so 10 s at 100 Hz is 1000 rows holding ~11.6 s
of an 86 Hz feed — a reach of ~11.1 s past an anchor, not 9.5.
Measured on the annexes through the real Director:
Overthinker arms within 20 ms of ANY lock landing between its 5.335 s anchor
and ~16.4 s — where before, anything past 5.835 s waited until 27.0 s — and
Angst is bit-identical for every lock before its 20.575 s anchor (armed
21.13 s, score 0.9965, in all of them) and gains the same reach after it.
`TIMECODE_RETRO_CONFIRM = False` restores the old rule exactly.

**v1.5 — WHEN THE TRACKER DISAGREES, SAY SO.** Under LOCKED_HARD the room
keeps conducting the authored show even after the stream has moved on —
that is §2 working, and it does not change. But the engine knows it is
happening, and must publish it: when the underlying tracker has confidently
named a DIFFERENT song (above `TIMECODE_REFINE_MIN_CONF`, i.e. a song the
engine would have armed on had the room been free) for longer than
`TIMECODE_DISAGREE_S`, `timecode_state()` publishes a `tracker_disagrees`
advisory carrying both sides of the disagreement — the tracker's title,
`song_id`, confidence and how long, against the show the room is
conducting — plus the operator's remedy, which is RE-SEARCH.

It is **not** a WHY-NOT and must not be published as one: a WHY-NOT means
"the authored show is not driving the room", and guarantee 4 records none
while REFINING or HARD. This is the opposite situation — the show IS driving
the room, correctly — so it is its own key, and the lock is never exited
automatically. The duration is measured on the tick thread, so the number
published is one the engine actually observed rather than one a slow poll
inferred.

**v1.3 — IDENTITY. "A timecoded song" is decided by CONTENT, not by name.**
A show file's identity is the fingerprint DB's **content key** for its
`source_file`, resolved automatically at registry load
(`show.timecode.resolve_song_keys`, matching the show's source basename
against `songbrain/db.npz`'s own `files` list) and compared against the live
`song_id`, which IS that key (`SongLockThread._publish`:
`song_id = db.key_of(sid)`). A show file MAY author `song_key` to override
the resolution; it never needs to. Display names are a FALLBACK ladder
underneath it, in this order, and `show.timecode.resolve_show` is the single
spelling of the whole ladder:

1. **content key** — hash against hash, immune to every display name in the
   chain;
2. **exact normalised name** — the v1 rule, for a WAV that is not indexed;
3. **tolerant name** — one normalised name an ANCHORED prefix or suffix of
   the other, both ≥ `TIMECODE_TITLE_MIN_CHARS` (8). Decoration is added at
   the ends (`auto <name>`, `<name> (radio edit)`); a truncation is not, so
   `Overthink` must not arm the Overthinker show.

**Ambiguity is refused at every rung.** A name that would fit two registered
shows takes NEITHER, and says so. A wrong show is worse than no show.

**v1.3 — the engine must be able to say WHY NOT.** When songlock's incumbent
is LOCKED/DRIFTING/HOLDING above the REFINING confidence floor and no show
file claims it, the Director records a **WHY-NOT** — the live title, the
live `song_id`, and every registered show's near-miss — once per song, and
publishes it through `timecode_state()`. The v1 code returned silently on
that path, so the only symptom of the live failure was an ABSENCE, and an
absence reproduces on no harness and shows on no dashboard. A recognition
contract the room cannot report on is not verifiable, and this one now is.

**v1.4 — the evidence must survive THE ROOM.** The recognition contract is
not a digital one. The songs come out of SPEAKERS and go into a MIC, so
between the library file and the analyzer sit a non-flat transfer function
(speaker response + room modes + mic coloration), the room's noise floor and
its reverb. v1–v1.3 were all verified library-file-against-itself and were
silent about all three.

The anchor patch is therefore **invariant to any static per-band gain**, not
merely to a per-frame one. Each of the patch's five windows is a spectral
shape with its own mean over BANDS removed (that is the AGC, and was always
the contract); v1.4 removes a second mean, over the patch's own five windows
— the anchor's **local spectrum** — so a transfer function, which adds the
same dB offset vector to every window, cancels on both sides before the
cosine. Proved as algebra, not as a tolerance: with the dB floor clear of
the audio's own range the residual is float noise (< 1e-9).

Consequences that are part of the contract:

* the score scale MOVED. The absolute spectral shape of the anchor's
  neighbourhood is no longer in the comparison — it is exactly what the room
  corrupts — so true hits and rivals both fall, and the confirm bar's floor,
  ceiling and margin (`TIMECODE_ANCHOR_CONFIRM`, `_MAX`, `CONFIRM_MARGIN`,
  `RESEED_MARGIN`, `ANCHOR_WEAK_RIVAL`) are re-derived from the MEASURED
  rival population, never carried across a `SIG_VERSION` bump. A sidecar
  built under an older version is refused, as always.
* the calibration's resolvability floor (`TIMECODE_CAL_MIN_SLOPE`) is no
  longer pinned to `TIMECODE_CONFIRM_MOVE_MIN`. They answer different
  questions — one is an offline measurement on a noiseless file, the other
  is a live decision — and the v1.4 curve is steep enough that sharing a
  number leaves real skews uncalibrated.
* an anchor authored on **near-silence** is not usable through a microphone
  and no feature can make it so: the analyzer publishes uint8, and a bar
  whose loudest band is single digits carries the room's noise floor, not
  the music. `python -m show.timecode anchors` prints each anchor's rival
  and calibration; a show designer choosing between two candidate instants
  should prefer the louder one.

**v1.1 — the evidence's timestamp convention is NORMATIVE.** Both halves of
the anchor comparison must name a band frame's instant the way
`AudioAnalyzer._process` does: it takes `now` when the HOP_SIZE chunk has
finished arriving and then FFTs the FFT_CHUNK samples ENDING at that
instant, so **a frame's time is the time its window ends**. The offline
sampler indexes `band_frames_from_wav` frame j (which spans
`[j*HOP, j*HOP+NFFT)`) at `j/frame_rate + FFT_CHUNK/SAMPLE_RATE`
(`show.timecode.LIVE_FRAME_LAG_S`, 92.9 ms at 4096/44.1k). v1 indexed it at
the window's START, and every authored cue landed 80-90 ms late on both
shows; the confirm scan only searches ±tol_ms, so the true alignment sat
outside the search window and, through a real speaker→mic chain, the lock
never armed at all. The convention is part of the sidecar cache key, and
`SIG_VERSION` refuses every sidecar built under an older one.
Room latency (speaker→mic→capture) is deliberately NOT modelled: it is a
constant on both the fingerprint's position estimate and the band ring —
they are the same microphone — so it cancels in a comparison that only ever
measures live-against-position.

**v1.1 — a confirm moves the position only over a peak worth moving for.**
Both samplers quantise to the analyzer's 11.6 ms frame grid, so the top of a
confirm scan is a plateau; an anchor over a slow passage can be flat to
0.002 of score across the whole ±tol window. Taking its argmax applies
measurement noise as a correction and drags the next anchor's search with
it. The winner must beat *staying put* by `TIMECODE_CONFIRM_MOVE_MIN`, or
the offset is zero. Same doctrine as the re-seed's two bars: refusing to
move is cheaper than moving to the wrong place.

**v1.1 — `confirm_n` is a per-file decision with a stated cost.** The hard
lock cannot arm before the `confirm_n`-th anchor has been heard, and every
cue before that instant is generative on EVERY play — not an edge case, the
normal case. 3 is only a sane default when the first three anchors sit early
and close together; Overthinker's sit at 5.3 / 69.3 / 118.4 s, so
`confirm_n: 3` left 51 of 118 cues (43 %, including both first-half drops)
unreachable, while Angst's `confirm_n: 1` locks at 21.1 s and misses 9 of
102. Either lower `confirm_n` or author an early anchor PAIR a few seconds
apart so the confirms are cheap. `python -m show.timecode validate` prices
this and warns above 10 % of the cue list.

## 3. Playback

TimecodePlayer (Director-side): on LOCKED_HARD with a show file loaded, the
authored cue list conducts; generative machinery renders under it (delegated
sections). Missed-cue policy: on a position jump (late lock/nudge), fire
nothing retroactively; resume at the next cue ≥ position; state-type cues
(look/program) are re-asserted from the latest one ≤ position so mid-song
locks land in the right scene. All cues also dispatchable for bench preview
(/show/timecode/{song}/preview/{t}).

**v2.0 — the release-order fix. An impact is the FIRST thing that happens
at its own instant.** The diagnosis found the counter-example at the biggest
instant of the Overthinker show: a `look: auto` release authored on the same
instant as the 181.335 slam landed one tick BEFORE it, and for 10 ms the
room published `peak / scatter_chase / scissor / grand_master 0.4` — a
glitch frame at the moment everything was building toward. Angst's 78.171
did the same. So the loader now defers every STATE cue (and every `auto`
release, which is a state cue) within `TIMECODE_IMPACT_WINDOW_S` of an
impact-class one-shot by exactly one DMX frame: long enough that the
impact's own frame is published alone, short enough that the scene the
author wrote for the drop is standing by the second frame. Impact-class =
`ceremony.drop`, the `white_hit` / `rehit` / `cross` gestures, or any cue
tagged `"impact": true`. The deferral is derived at load, printed in the cue
sheet, and `Cue.due_s` is where the player reads it.

**v2.0 — the missed-cue policy applies per EXPANDED EVENT.** A pattern is
not one cue that either fires or does not: each of its steps is dispatched
individually, so a position jump drops the steps it passed and nothing else,
and a seek re-asserts the statement without replaying the ticks.

**v1.1 — the slam overlay. An authored look states the scene BETWEEN slams;
the slam machinery owns the slam.** While a drop envelope is live under
LOCKED_HARD, the structural promotion (`impact` on hit/burst, `peak` on
sustain) OVERLAYS a forced look; at the TAIL — the instant the engine would
ask for `afterglow` — the authored pin is handed straight back. Without this
a pinned look silenced the envelope: on the real WAVs every authored
`ceremony.drop` rendered as `mover=build_rise / led=charge /
laser=build_spin`, `drop_slam` / `drop_burst` / `shockwave` never appeared in
either four-minute render, and an `arc: strobe` finale put 0.00 s of strobe
on the wire while the room's meter still billed the licensed windows to
zero. The overlay is reachable ONLY under an active hard lock: with no show
conducting, a look pin short-circuits exactly as it always did, and a
non-timecoded session stays byte-identical with the show registry attached
or empty (§4's hash). It is the slam only — palette pins are never
overlaid, and neither is any other pinned dial.

## 4. Verification (v1.x, unchanged)

Render BOTH shows end-to-end against the actual WAVs through the real
analyzer+Director+surfaces (eval_show sweep machinery): every cue fires within
±1 frame of its authored instant; anchor confirms happen at the authored
times; a deliberately mis-seeded position (±3 s) is corrected by anchors
before any cue fires; LOCKED_HARD survives synthetic famines and rival
injections; suites all green. The show reads on paper: a human-readable
docs/shows/<song>_show.md cue sheet generated alongside each json.

**v1.3 — a gate that feeds itself its own strings proves nothing about
identity.** Every §2 arm check must use the strings THIS DISK will actually
produce: the real registry, the real `songbrain/db.npz` content keys, the
real `training_data/session_*/songbrain.json` display name, and a view built
by the real `SongLockThread._publish` — never a friendly title invented by
the harness and matched against a show file built from that same title. That
tautology is what let a structurally unreachable hard lock pass three gates.
`tests/test_timecode.py` group 11 is that gate, and it asserts up front that
the v1 exact-name rule still REJECTS the live title, so the regression it
guards cannot quietly stop being reproducible.

## 5. The law gate (v2.0; RL-BRIEF §1 L1–L16, §4.8, §5)

**The v1 validator checked that a name was in a dictionary.** That is root
cause 3 of the diagnosis, and it cost 15 of 18 authored laser gestures. From
v2.0 `validate_file` returns a **verdict**: `python -m show.timecode laws
<file>` prints PASS/FAIL per law with the number that decided it, and a
failed row is an **error** for an `exclusive` show (the author asked to own
the clock, so the author owns the floors too) and a warning for a `shared`
one, where the generative layer is still supplying texture the law's
densities were never meant to price.

Rows carry a SCOPE. **list** is computed here from the expansion; **render**
needs `dmx.laser`; **wire** needs the full render through the real Director
and `DMXShow` with the byte logger — that is `eval_show`'s gate, and those
rows are reported as informational so a designer can see which promises this
validator is not the one keeping.

| law | what it measures here |
|---|---|
| **L1** | no `ceremony.drop` under exclusive; the only legal `lasers.cue` values are `off` and `authored` |
| **L2** | laser share of build/drop events ≥ 60 % |
| **L3** | no `lasers.dim` < 1.0; `arm on` + `dim 1.0` authored |
| **L4** | laser ev/bar and all-surface ev/bar against the per-section FLOOR/CAP table, beats touched, and **the impact bar** (≥ 10 laser / ≥ 16 all-surface on ≥ 4 surfaces in 4/4) |
| **L5** | one lane per dimension per section; transcribed kick+snare+wub onsets answered within ±1/32; no two excursions live on one dimension at once |
| **L6** | longest statement hold (≤ 8 bars in a drop, ≤ 16 elsewhere); statement changes per drop; gestures per 8-bar drop window |
| **L7a–d** | normalised sixteenth-slot entropy, max single-slot share, distinct slots; **the gap histogram PER LANE against the music that lane answers** (§5a); no two lanes running one rhythm; identical consecutive bar vectors; and an odd-cycle lane per drop |
| **L8** | laser-dark share inside a drop; rests per 2 bars; a void of 1/8–2 beats before every impact; CH4/CH5 changes hidden in the dark |
| **L9** | white ≤ 4 frames; at most two hues across both units at any instant |
| **L10** | symmetry changes per drop ∈ [2, 4] |
| **L11** | **the dry render** — every authored name moves ≥ 1 byte on a real `ZQ03251Laser` **against the statement in force at its own instant**; every bench-unverified byte refused; every laser accent names a moment the laser layer actually consumes; and three warning rows — events that merely restate what is already on the wire, a chop or re-light lost inside authored darkness, and an excursion stepped over at a canon boundary |
| **L12** | the bed rests at the authored level; every wash surface has an authored dim |
| **L13** | the 2-frame / 50 ms floor; no sustained 1/16 gate at a 3-beat bar; bursts ≤ 2 per bar and ≤ 0.5 s; **the authored strobe budget — the same number the room's meter bills** (§5b); no burst above the ceiling; **(gate 7) no two CH4/CH5 pattern instants on one unit closer than the bench's `chop_min_note`** — a chop's start, its return and a statement's pattern change each count, the note rounded down to whole DMX frames (1/16 at 90 BPM → 150 ms = 6 frames), coincident instants are one switch |
| **L14** | `_apply_extent` — a silent extent cap is an AUTHORING error: the fan the author drew is not the fan the room gets |
| **L15** | the escalation score strictly increasing per drop rank, bar-1 count increasing, distinct primitives increasing, bar-1 sequence hashes distinct |
| **L16** | the six keeper instants present within ±10 ms |

Two definitions decide most of the numbers, and both are RL-BRIEF §5.1's:
**a sweep counts as ONE event** (its interpolation frames still render and
still have to hit the wire, but pricing a wipe-through as eight events would
make one gesture look like a bar of sixteenths, blow the L4 cap and flatten
the gap histogram onto one value), and **a follow lane counts one event per
extremum**. Darkness is likewise counted physically: a gate BURST is 50 %
duty, so it is dark for half its length, and one unit dark while the other
plays is half the room's darkness.

Everything else the v1 validator warned about — off-grid authoring, the
annex cross-check, `confirm_n` coverage, anchor ambiguity and the per-anchor
skew — is unchanged and still reported.

## 5a. L7b, re-priced (v2.0.1; engine_integration.json open issue 2)

**L7b as written and L5 are arithmetically unsatisfiable together on music
that carries 18.6 onsets per bar.** The integrator proved it rather than
asserting it, and the proof is the reason this row changed:

> the MINIMUM point cover of Overthinker's DROP 2 onsets is 74 points over
> 8 bars (9.11/bar) for 100 % coverage, and its own gap histogram is
> `{1: 48, 2: 15, 3: 6, 4: 3, 6: 1}` — a **66 % modal gap**. That is a
> LOWER BOUND for any event set that answers this music: the onsets cluster
> a sixteenth apart, so anything landing on them inherits the distribution.
> With integer gaps ≥ 1 and mean gap *m* sixteenths, p(gap = 1) ≥ 2 − *m*;
> the density L5 needs (~11/bar) puts *m* ≈ 1.37, forcing p(gap = 1) ≥ 0.63.
> A 35 % cap therefore implies ≤ 9.7 distinct laser instants per bar, which
> is below what L5 needs. Measured: the best periodic configuration inside
> the L4 cap reaches 92.6 % onset coverage at a 74 % modal gap; the best
> that clears 35 % reaches 67.8 % — 22 points under the L5 floor.

**L5 is the point of the rebuild** ("every single beat, every note"), so the
CAP was what was wrong. The merged 1/16 row was measuring the MUSIC's
density. What L7 exists to catch is periodicity the music does **not** have
— a generator's metronome — and that is measured per LANE:

* a lane authored on an onset grid (`grid: {onsets: "wub"}`) is measured on
  **its own** instants, at **its own** quantise, against **that onset
  lane's** histogram inside the same window. Its modal gap may exceed the
  source's by at most `TIMECODE_LAW_GAP_EXCESS` (10 %), never below the old
  35 % floor, and it may not carry fewer distinct gap values than its
  source. *A size lane following the wubs is allowed to mirror the wub
  rhythm — that is the lane doing its job. What it may not do is be more
  regular than the bass.*
* every other lane — bar-grid patterns, gestures, hand-authored steps — is
  merged and measured **exactly as before**: 35 % modal, ≥ 4 distinct
  values, at 1/16. A show with no transcription annex therefore runs the
  v1.x law verbatim, and a metronome lane still fails it.
* **L7b2** adds the tell the merged row could never see, because it merged
  exactly the lanes that would have shown it: two lanes whose instants are
  the same rhythm (Jaccard ≥ `TIMECODE_LAW_LANE_ECHO`) while answering
  different sources. Two lanes following the SAME onset lane are exempt.
* the old merged number is still **printed**, as an informational row with
  the reason it is not gated.

**L7a (entropy / slot spread) and L7c (identical bar vectors, repeat runs)
are untouched and remain the anti-generator guards**, together with L7b2.

## 5b. The strobe budget is ONE number (v2.0.1; open issue 1)

v2.0 priced the authored gate layer against `strobe_budget_s` in the header
and then metered it against a different number entirely: the Director's room
meter read the genre profile's 8 s and kept billing the **generative**
licensed windows — the drop envelope's hit/burst, the halftime plateau, the
arc FILL bars, the build-end `lift` term, the `tl_level`/`bars_to_drop` term
— while an `exclusive` show was conducting and that whole layer was inert.
Measured on the integration probe: `_strobe_used` climbed ≈ 1 s per second
through the drops, hit the budget five seconds into DROP 2, pinned
`strobe_budget_left` at 0.0, and **55 of 61 authored gate steps** were
refused and degraded to size stabs — on a show priced at 6.74 s against
12.00 s.

Under `exclusive` authority the meter is now the price:

* the budget **is** `Director.strobe_budget_for()` — the show header's
  number, hard-capped at `TIMECODE_STROBE_BUDGET_MAX`;
* the spend is each authored gate step's own `dur_s`, billed **once**, on
  dispatch — exactly `sum(e.dur_s for gate events)`, which is what L13
  prices — plus any strobe-class carrier the show or the operator HOLDS
  (`room.hold strobe`), which L13 now prices too;
* **no generative window is billed**, because the layer that would render
  it is standing down. `shared` authority and every auto show take the v1.x
  path unchanged, byte for byte;
* **no one-bar reserve.** The reserve exists so the generative surfaces'
  soft stop can finish the bar the budget dies in; withholding a bar of an
  author's own number would refuse the last steps of a show the validator
  passed.

So "`gate_s ≤ budget`" in the validator and "this show renders 0 refusals"
in the room are the same statement, and a show over the line still degrades
exactly as specified.

**None of this touches a ceiling.** `LASER_STROBE_MAX_HZ`, the 10 Hz CH1
house rule inside `blit()`, `gate_pulse()`'s 2-frame floor and 500 ms cap,
the ≤ 2 bursts/bar rule and the WLED strobe caps all live in the fixtures
and bind byte-for-byte whatever the budget says. The budget prices how much
of a rate a show may spend; it can never raise one. `test_laser_authored`'s
110 000-frame fuzz and group 19's own edge probe both re-assert it.

**One counter, not two.** `frame.laser_gate_refused` publishes
`dmx.laser_authored.STATS` — the layer that actually renders the size stab —
whenever that layer is running, and the Director's dispatch-time count
otherwise. `timecode_state()` carries both, named for what they are:
`gate_refused` (rendered) and `gate_refused_dispatch`.

## 6. Verification (v2.0)

`tests/test_timecode.py` groups 13–18, against the real loader, the real
`ZQ03251Laser` and the real Director on an injected clock:

* **13** the step grammar one character at a time; the expansion's
  DETERMINISM; `vary.cycle` / `cycle_beats`; onset lanes read from the
  annex; `size_follow` changing RATE with the transcribed bass; the expanded
  file; and the rule that a container never dispatches itself.
* **14** all fifteen macros expand to real events; `beam_whip` is refused at
  LOAD; a parameter the macro ignores is refused; and the `LaserSchedule`
  answers `window` / `active` / `state_at` / `index_at` with its own lead
  and palette.
* **15** L1, with a CONTROL: the SAME show at `shared` must still let the
  rings move, or the `exclusive` zero proves nothing.
* **16** the triangle's dim end to end (Director → ShowFrame →
  EffectRunner), the movers held HARD, the strobe exemption firing and
  capped, and two accents on two surfaces coexisting.
* **17** the reference show clears every computable law; then eleven
  deliberately broken variants — one per regression the diagnosis named —
  each caught by its own law. Ends on the shipped v1.x shows: they must
  still LOAD, and the gate must still NAME their measured faults (the 9
  laser dims below 1.0, the 36-bar statement hold, the dead `beam_whip`).
* **18** end to end: expand → validate → the real Director → the schedule,
  every expanded event within one frame of its authored instant, and the
  state cues at an impact dispatching AFTER it.
* **19** (v2.0.1) the METER: the budget is the header's, the spend is
  exactly what L13 prices, a licensed GENERATIVE window bills 0.0 s under
  `exclusive` and `dt` under `shared` (the control), a show over budget
  still degrades and one inside it renders 0 refusals, the published
  counter is the RENDERING layer's, the CH1 gate ceiling still binds with
  an enormous budget published, L7b is the per-lane row and a metronome
  lane still fails it, the dry render sees the statement in force (an
  `angle` step under a `spin` is caught), a chop inside authored darkness
  and an excursion inside a canon jump are both named with their instants,
  and `cross` finally reads the `frames` it declares.

Group 17's tail asserts the gate still names the diagnosis's regressions on
a **frozen v1.x fixture the test writes itself** rather than on
`docs/shows/`, which the choreographers own: a green engine must not report
a red suite because an authored v2.0 show landed in that directory.

**A `shared` show file written before v2.0 loads and behaves identically.**
Whatever is in `docs/shows/` must still load through `load_registry` with
zero errors — group 17 asserts that and nothing more about those files.
Byte identity for the AUTO (non-timecoded) room is asserted separately by
`logs/gate/wire_harness/auto_identity.py`, which still reproduces the three
hashes in the T4 report on this tree.
