# RL-BRIEF — Authoring brief for the laser-forward, note-resolution rebuild of the INZO shows

**Date:** 2026-08-20 · **Status:** NORMATIVE for the choreographers and the engine team · **Scope:** `docs/shows/inzo_overthinker.timecode.json` (90 BPM 4/4 half-time, bar 2.667 s, beat16 = 166.7 ms) and `docs/shows/inzo_angst.timecode.json` (150 BPM 3/4, bar 1.200 s, beat16 = 100 ms), both rebuilt from scratch.

**Inputs (read in full, all three bind):** `RL-lasershow.md` (professional craft), `RL-fixture-envelope.md` (what the 2× ZQ03251 can actually do — GROUND TRUTH; nothing in this brief authors past it), `RL-diagnosis.md` (why the shipped shows are boring, with numbers).

**The user's direction, verbatim and normative:** "choreography for these shows is boring. Should be more dynamic and changing faster during high energy times. Drop is very underwhelming. Use the lasers better. Pin the laser brightness setting to 100% so it can shine through the other lights. Dim movers, ceiling, and tri to 25%. Instead of reusing effects from the show, come up with the choreography from scratch. Every single beat, every note, every moment should be choreographed and dynamic, like a professional laser show. Especially the drop should be coordinated."

**What this brief overturns.** TIMECODE.md §1's craft law — "author ARRIVALS, delegate per-beat texture to the running programs" — and the timecode craft brief's density law ("≤ 5 accents per 8-bar block", "120–180 events per 4-min track") are **repealed** for authored shows. The diagnosis measured what they produced: 0.2 authored events per beat inside the drops, a laser statement held 88 s across two drops, 15 of 18 authored laser gestures rendering nothing, and a hero scheduler dimming the main Angst drop four times. **The new law: the author owns every beat; the generative layer is a bed, not a collaborator.** Under `LOCKED_HARD` nothing the show did not write may change the room.

**How to read the numbers.** Every quantitative rule is given as **FLOOR** (gate fails below it), **TARGET** (what to author to) and, where over-density is itself a fault, **CAP**. "Event" is defined in §5.1. "Bar" means the song's bar: 4 beats / 16 sixteenths at 90 BPM, 3 beats / 12 sixteenths at 150 BPM. The Angst numbers are given separately wherever a 1.2 s bar changes the answer.

**Bench prerequisite (blocking).** `RL-fixture-envelope.md` §0/§8.3: the bench session has never been run. Four pattern bytes are field-verified (`geo 7` line, `geo 158` wide fan, `edge 51` fan, `dots 51` field); the circle, the 16/32-seg colour bytes, CH16 draw, CH12 flip cleanliness, the Y band and which way is UP are guesses. **Choreographers may author everything in §2 marked P today; everything marked B waits for the bench tags; the engine ask (§4) includes the tag gate that enforces this.**

---

## 1. THE NEW CRAFT LAWS

### L1 — Authority: the show owns the clock
From `LOCKED_HARD` to song end, every change of published room state traces to an authored cue. Ring rotation (lasers 40-bar, movers 16-bar, LEDs 24-bar), the hero scheduler, fallback moments, the `ceremony.drop` envelope phases (burst → tail → afterglow), and look-pin overlays are **inert**. The generative Director runs only before lock and after release.
**Test:** rendered timeline diff: unrequested state changes inside the song = **0** (today: 4 heroes + 3 rotations in Angst's main drop alone).

### L2 — Laser-primary
The lasers are the rhythm voice and the geometry voice. Movers, ceiling and triangle are a bed held at the bed level (L12). In builds and drops the lasers carry **≥ 60 %** of all authored events (FLOOR), ≥ 70 % TARGET. The bed answers notes only as the **rhythm echo** (dimmer chase while the lasers hold) or the **low-frequency visualiser** (sub envelope → brightness), never as geometry and never in the same lane the lasers are playing.
**Test:** laser share of expanded events per build/drop section; bed surfaces never carry a lane the lasers carry in the same bar (lane-assignment table, L5).

### L3 — The laser pin is a gate, not a level
CH1 is binary (0 / 235); `dim_lasers` is a 0.05 threshold; **there is no laser dimmer**. "Pin at 100 %" therefore means: `lasers.arm on` and `lasers.dim 1.0` at bar 0, **no `lasers.dim` < 1.0 anywhere in the file**, and every laser darkness authored as a gate event or `lit:false` state. Apparent brightness is authored with the only levers the fixture has: **white** (brightest state) for hits, **small size** (brighter per line) for stabs, **fixed colour over segment banks** for statements.
**Test:** file contains no `lasers.dim` with level < 1.0; on the wire `dim_lasers == 1.0` for the whole song; CH1 ∈ {0, 235}; every frame whose authored state is lit and carries no gate event has CH1 = 235.

### L4 — Density floors by section (laser events per bar; all-surface events per bar; beats touched)

| Section | Laser ev/bar 4/4@90 FLOOR → TARGET (CAP) | Laser ev/bar 3/4@150 FLOOR → TARGET (CAP) | All-surface ev/bar FLOOR | Beats touched (any surface) FLOOR | Laser dark ratio |
|---|---|---|---|---|---|
| Intro / speech / ambient | 0.1 → 0.25 (**0.5**) | 0.1 → 0.2 (**0.4**) | 0.5 | — | lasers dark **≥ 50 %** of the section |
| Groove / verse | 1 → 2 (4) | 0.75 → 1.5 (3) | 2 | 25 % | ≥ 1 laser-dark beat per 8 bars |
| Breakdown | 0.25 → 0.5 (**1**) | 0.2 → 0.4 (**0.8**) | 1 | — | ≥ 1 full laser-dark bar per 16 |
| Build bars −16…−9 | 2 → 3 | 1.5 → 2 | 3 | 40 % | — |
| Build bars −8…−5 | 4 → 5 | 3 → 4 | 5 | 60 % | — |
| Build bars −4…−2 | 6 → 8 | 4 → 6 | 8 | 90 % | — |
| Build bar −1 | 8 → 12 (then the void) | 6 → 8 (then the void) | 10 | 100 % | void ≥ 1/8, ≤ 2 beats |
| **Drop bar 1** | **10 → 12** | **8 → 10** (bar 1 + beat 1 of bar 2) | **16 on ≥ 4 surfaces** | 100 % | 0 (the white hit is the contrast) |
| Drop body | **6 → 8 (12)** | **4 → 6 (9)** | 8 | **90 %** (lasers alone ≥ 75 %) | ≥ 1 laser rest (≥ 1/8 dark) per 2 bars; total dark ≤ 15 % |
| Drop fill bar (8 / 16) | 8 → 12 | 6 → 9 | 10 | 100 % | dark on the last 8th |
| Outro | ≤ 0.1 | ≤ 0.1 | 0.3 | — | ends dark |

Density above the CAP in drops reads as shimmer, not rhythm (RL-lasershow §2, risks) — the cap is a gate failure too.
**Test:** per-section counts on the expanded event list (§5.1), per 8-bar window.

### L5 — Hierarchy: every note is ASSIGNED, not every note is LOUD
Each section declares a lane-assignment table (in the show file header, §4.2) mapping transcribed lanes → laser dimensions: kick → size stab (T1); snare → gate chop (T3); wub LFO → continuous size at the transcribed rate (T2); vocal chop → yflip cut (T6) or colour-split flip (T4); riser → X/Y ramp (G1/G2); hats → **nothing** (a 1-frame tick is below the 50 ms floor). The kick gets the 100 % response; the snare gets the chop; the wub owns the aperture; **hats get silence**.
**Test:** ≥ 90 % of transcribed kick+snare+wub onsets inside drops have a laser event within ± 1/32 (± 83 ms @90, ± 50 ms @150); gate events per bar ≤ snare onsets per bar + authored bursts; no two lanes map to the same dimension in the same section.

### L6 — Three rates, one rig
STATEMENT (shape family, symmetry mode, base colour, height) changes only on phrase boundaries: every 4–8 bars in drops (**hold ≤ 8 bars**), every 8–16 elsewhere (**hold ≤ 16 bars**). GESTURE fires **1 per bar in drops** (on turnarounds and fills; Angst: 1 per 2 bars), 1 per 2–4 bars in grooves, 0 in ambient. TICK follows the lane assignment every transcribed note.
**Test:** longest statement hold; gesture count per bar; statement changes per drop **≥ 4** (FLOOR, OT 8-bar drop) / ≥ 3 (Angst 16-bar) — today 0.

### L7 — Anti-periodicity (the measurable rule)
Evaluated per 8-bar window inside every build and drop, on the laser events of the expanded list:
- **(a) Subdivision distribution.** Histogram of event positions over the bar's sixteenth slots. Normalised Shannon entropy **≥ 0.75** (4/4) / **≥ 0.70** (3/4); no single slot holds **> 25 %** of the window's events; **≥ 8** distinct slots used (4/4) / **≥ 6** (3/4). (Today: 21 of 26 OT drop one-shots on four slots.)
- **(b) Gap histogram — PER LANE, against the music that lane answers** (re-priced 2026-08-20; the merged 1/16 form is arithmetically unsatisfiable with L5 on music at 18.6 onsets/bar — the proof, the measurements and the reason are in §5.4). A lane authored on an onset grid: its modal gap **≤ its source onset lane's own modal share + 10 %** (never below 35 %), with **≥ min(4, the source's distinct-gap count)** values. Every other lane, merged: modal gap **≤ 35 %**, **≥ 4** distinct values, at 1/16 — the original row, which is what a show with no transcription annex runs. And: no two lanes answering DIFFERENT sources may share ≥ 90 % of their instants.
- **(c) Max repeat run.** Bar vectors (the set of (lane, slot, value) in a bar): identical consecutive bars **≤ 2** (AAB, then A′). Identical gesture kind on consecutive turnarounds **≤ 2**. Identical bar-1 impact sequence across drops in a song: **0**.
- **(d) Odd cycle.** Every drop runs at least one lane on a cycle coprime with the bar — 3 or 6 beats inside 4/4, 4 beats inside 3/4 — so the composite repeats only every 12 beats. Test: the lane's step-vector autocorrelation has its first peak at a lag ≠ 1 bar.
- **(e) Subdivision tracking.** Wherever the transcription's wub LFO changes rate (1/4 → 1/8 → 1/16 T), the size lane changes with it within one beat. A constant 1/8 pulse under a 1/16-triplet bass is a gate failure.

### L8 — Space is a note
Darkness is authored with the same weight as hits, and it is counted:
- **VOID** (every surface dark) before every impact and re-entry: **≥ 1/8, ≤ 2 beats**, or exactly the music's own gap when it has one (Overthinker 181.013–181.335 s; the Angst void bar 76.971).
- **BLACK STAB** (lasers 2–3 frames dark) on the last 8th before every re-entry (bar 8 / 16 of a drop) and on the "and of 4" of drop bar 1.
- **LASER REST** (lasers dark ≥ 1/8 while the bed holds) **≥ 1 per 2 bars** in drops.
- Breakdowns: ≥ 1 full laser-dark bar per 16. Intro/speech: lasers dark ≥ 50 %. Outro ends dark.
- Every CH4/CH5 (pattern) change sits inside a gate-dark window of **≥ 1 beat** until the bench pattern-switch glitch test passes, **≥ 2 frames** after it.
- **CAP:** total laser-dark time inside a drop **≤ 15 %** (rest is punctuation, not absence).
**Test:** each item counted per section on the expanded list and confirmed on the wire (CH1 = 0 on both units; bed dimmer bytes = 0 for the void).

### L9 — Two colours, and white is an accent
At most **two distinct hues** across both units at any instant (a segment bank counts as one gradient; at most one gradient bank live at a time, drop body/fill only). White appears only as a hit or stab of **≤ 4 frames** (the impact white is 4 frames). Colour snaps land on phrase boundaries (per 4–8 bars); per-beat colour changes are licensed only in build bar −1 and in the drop's L/R split-flip lane (per 2 beats). The palette's laser colours are the CH2 fixed colours — White/Red/Blue/Pink/Cyan/Yellow/Green — nothing else exists.
**Test:** distinct CH2 hue count per frame pair ≤ 2; white run length ≤ 4 frames; CH2 change count per bar.

### L10 — Symmetry is a statement variable
Mode (mirror / unison / opposed / crossed / canon / solo) changes on phrase boundaries only — **2–4 changes per drop** — except CANON and SOLO, which are per-beat by definition. CROSSED is reserved for impacts and hero bars. **Both heads never perform different gestures in the same beat** (canon and colour split are the sanctioned asymmetries).
**Test:** symmetry-change count per drop ∈ [2, 4]; no frame where L and R carry two different active gesture kinds.

### L11 — Every event must land
Hits are authored to the **sound**, not the grid, whenever the onset is off-grid by > 20 ms (`at.t_s`, the 202.728 s rule generalised). Every expanded event must produce **≥ 1 byte change** on the wire within lead ± 1 frame. A name with no renderer is a validator **error**, not a warning — no more `beam_whip`.
**Test:** wire-level: every expanded laser event matched to a byte delta on the addressed unit(s); unmatched events = 0.

### L12 — The bed: 25 %, analogous, slower, quieter under heroes
Movers, ceiling and triangle rest at **0.25** for the whole show. Bed hue = laser hue **± 30°** (analogous, darker), never the same hue (beams vanish into it), never the complement at equal saturation. The bed goes to **≤ 0.10** during laser hero statements (cross hold, scissor, sheet lift). Movers change pose **≤ 1 per 8 bars** and breathe (≤ 0.5 arc/s authored); they never answer notes. The bed's only excursion above 0.25 is the impact, and only under Regime B (§3.7).
**Test (Regime A):** max mover dimmer byte ≤ 64, ceiling/triangle output gain ≤ 0.25 on every frame. **Test (Regime B):** exceedances only inside authored excursion windows, ≤ 2 beats per impact, ≤ 1 bar per song-level stop.

### L13 — Timing floors (from the envelope, binding)
Minimum event **2 frames / 50 ms**; authoring grid **1/16** at both tempos; chop limit **1/32** at 90 BPM, **1/8 for CH1 gating at 150 BPM** (a 16th gate at 150 is 10 Hz, the hard ceiling — use size chops instead); **never 1/64**. All CH1 modulation goes through `strobe()` / `gate_pulse()` (§4.4) at **≤ 8 Hz**; bursts **≤ 0.5 s**, **≤ 2 per bar**; every gate event walks `_strobe_grant`. Continuous X travel **≤ 0.4 span per beat** until `whiptest` passes.
**Test:** CH1 edge count over any sliding 1 s window ≤ 16 on the wire; no expanded event shorter than 2 frames; no gate step at 1/16 in Angst.

### L14 — Extent-aware authoring
A rotated fan (dev > 0.12) is authored for its **worst** dev in the move; the line (`geo 7`) is never rotated; pattern chops stay inside one extent class; continuous spin is sized for dev = 1.0. Rendered size ≥ 0.08 always; anything under 0.20 must move (no parked hot beam).
**Test:** validator renders each authored state through `_apply_extent` and fails if |authored − rendered size| > 0.05 (a silent cap is an authoring error); wire: no unit with size byte < 51 and CH13/CH14 unchanged for > 1 beat.

### L15 — Escalation by vocabulary, never by withholding the rig
Every drop gets the full template (§3). Later drops exceed earlier ones by adding reserved words (§3.5), by bar-1 event count, and by distinct primitives — never by starving drop 1 (the diagnosis: "escalation by subtraction made the first drop of each song a non-event").
**Test:** §5.6 escalation score strictly increasing per song; bar-1 event count strictly increasing; bar-1 sequence hashes distinct.

### L16 — From scratch, with the six keepers
No registry cue name (`ambient_lines`, `dot_scan`, `mirror_cross`, `gradient_line`, `scissor`, `drop_burst`, …) appears in the new files; the only legal `lasers.cue` values are `off` and `authored`. `ceremony.drop` is not used; the slam is an authored sequence. Kept verbatim from the diagnosis §6: the Overthinker crux (179.850 → 181.013 → 181.335), the 202.728 dragged slam + 202.501 pickup, the Angst tape-stop (112.968–116.568), the Angst void bar (76.971), the Angst kill doublets (92.800, 105.769, 122.568, 132.167) and the 175.860 filter re-open. The two songs must not share a bar-1 sequence, a build recipe or a breakdown statement.
**Test:** name whitelist; cross-song hash of bar-1 sequences and build lane tables distinct; the six keeper instants present within ± 10 ms.

---

## 2. THE LASER VOCABULARY — 2× ZQ03251, composed from primitives

The old registry cues are not available to the choreographers. They compose from the primitives below, which are exactly the envelope's buildable list (RL-fixture-envelope §5, P1–P15) re-sorted by musical role. **Status:** P = works today on verified bytes · B = blocked on the bench session · N = needs new engine code (all N items are in §4).

### 2.1 The address space — what one laser "state" is
Per unit, eleven dimensions. Three tiers matter:

| Tier | Dimensions (channel) | Can land on a note? |
|---|---|---|
| **Instant** (next DMX frame, no slew) | lit/gate (CH1) · colour (CH2) · pattern (CH4/5) · size (CH8) · x (CH13) · y (CH14) · angle 0–127 band (CH10) · yflip position (CH12) · draw manual bands (CH16) | **YES** — these are the only dimensions the tick and gesture layers may use |
| **Texture** (free-running internal generators, phase cannot be reset) | colour flow (CH3) · continuous spin (CH10 128–220) · wave (CH15) · auto-draw (CH16 128+) | **NO** — statement-layer only; they ramp, they never hit |
| **Forbidden** | CH6/7 dynamics · CH9 auto-scale · CH11 x-flip · CH12/13/14 auto bands · CH4 ≥ 192 | never written; regression-gated |

Both units are addressed in **room space** (0 = house left, 1 = house right) — the engine converts for the mirrored right unit (§4.4). Y: 0 = the bottom of the safe band, 1 = the top; which end of CH14 is physically UP is unknown until `ycal`, so authors write high/low in normalised Y and the engine maps.

### 2.2 TICK primitives (per note; 2-frame floor)

| ID | Primitive | Channel / envelope P# | Status | Min | Musical use | Change rate | Two-head form | Authoring notes |
|---|---|---|---|---|---|---|---|---|
| **T1** | **Aperture stab** — size drops (or pops) and recovers | CH8 / P2 | **P** | 2 fr | THE kick primitive; also bass stabs, tom hits | per 16th OK at both tempos; unlimited rate, no budget | unison = one breath; `alt` = call-and-response | Envelope `[attack, hold, release]` in frames, e.g. `[0,2,6]`; depth 0.3–0.5 of base size; down-stab on a held large fan, up-pop on a held small one. **The workhorse** — 255 steps, no glitch, no rate ceiling. Extent can lower a pop; author for worst dev. |
| **T2** | **Wub follow** — size tracks the bass LFO | CH8 / P2 | **P** | — | dubstep wobble, the aperture "talks" | rate = the transcribed LFO rate (1/4, 1/8, 1/16, triplets); must switch when the bass does (L7e) | unison, or L leads R by one step | Amplitude ± 0.25 around base; the size lane is **owned** by T2 while active — gestures then use x/y/colour (L5). |
| **T3** | **Gate chop** — beam off for 2–3 frames, or a 6–8 Hz burst | CH1 / P3 | **P** | 2 fr dark | THE snare primitive; roll tops | ≤ 8 Hz sustained; @150 BPM 8ths only (L13) | unison for hits; alternate L/R at 4 Hz reads as 8 Hz ping-pong | Always through `strobe()` / `gate_pulse()`; all other channels hold through the dark so the pattern returns identically — free and instant. Budget-metered; a refused grant degrades to a T1 stab, never to nothing. |
| **T4** | **Colour stab / split flip** — instant hue change | CH2 / P4 | **P** | 2 fr | white stab on accents (≤ 4 frames); L/R split flip every 1/2/4 beats (Garcia's alternation menu) | per 2 beats in drop bars 5–8; per beat only in build bar −1 | L = c1 / R = c2, swapping — the cleanest two-head colour statement | CH2 jumps, never fades. Crossing from a fixed colour into a segment bank changes colour *count*, not hue — a bigger word, use sparingly. |
| **T5** | **X step** — instant reposition | CH13 / P5 | **P** | 2 fr | arpeggio lanes as an 8-step ladder ("beam stairs"); syncopated nudges | per 16th OK | mirror = converge/diverge for free; unison = pan | Steps, not sweeps; a sweep is G1. |
| **T6** | **Yflip cut** — instant horizontal mirror of the held pattern | CH12 0 ↔ 127 / P10 | **B** (cleanliness unverified) | 2 fr | vocal chops; zero-motion editorial cuts on a beat | ≤ 1 per beat | alternate L/R | The cheapest "something changed" there is, once `yfliptest` passes. |
| **T7** | **Pattern chop** — swap the drawn shape on a note | CH4/5 / P1 | **B** (4 selects verified; mid-scan glitch unmeasured) | 2 fr (+ dark window, L8) | the defining note-resolution primitive once the wheel is mapped: fan ↔ wide fan on alternate bars, line ↔ fan on the snare | per beat after the bench; per phrase before | unison | Chop **inside one extent class only** (fanlike ↔ fanlike) or park the rotation flat first; otherwise size and height jump in the same frame. |

### 2.3 GESTURE primitives (1–2 beats; 1 per bar in drops)

| ID | Gesture | Built from | Status | Duration | Use | Two-head form | Notes |
|---|---|---|---|---|---|---|---|
| **G1** | **Wipe-through** | CH13 sweep per frame (P6) | **P** (span-capped) | 1 beat | bar-4/8 turnarounds, riser tops | mirror: L and R travel toward and **through** each other, crossing at centre on the half-beat | ≤ 0.4 span per beat until `whiptest`; full width takes ≥ 1 bar. |
| **G2** | **Flyover / sheet lift** | CH14 round trip (P7) | **P** (felt range **B**) | 1–2 beats | pre-drop lift, hook entries; the descending "false ceiling" in builds (over 4–16 bars) | unison (Y is not mirrored) | Only 58 bytes of travel inside the guessed band; the felt size of every flyover is decided by `ycal`. |
| **G3** | **Stairs** | 8 × T5 across ≤ 1 bar | **P** | ≤ 1 bar | fills (bar 8/16), hat/arp lanes | mirror converge-scan | The honest substitute for a per-beam chase (impossible on this fixture). |
| **G4** | **Strobe burst** | T3 at 6–8 Hz | **P** | 0.25–0.5 s | snare rolls, build bar −1 beats 1–2, drop bar 1 beat 3, fill bars | unison | ≤ 2 per bar; ≤ 1–1.5 s of gate time per drop fits the grant. |
| **G5** | **Black stab** | T3, 2 frames – 1 beat | **P** | 50 ms – 1 beat | the "and of 4", the last 8th before a re-entry, any rest | both = rest; one dark = accent (needs N/P13) | Free. |
| **G6** | **Colour snap** | T4 on both units | **P** | instant | downbeats, section boundaries, impact + 100 ms | unison | Per 4/8 bars. |
| **G7** | **White hit** | T4 white + size 1.0 | **P** | 4 frames | **impact only** (1 per drop) | unison, crossed | "The slam is an accent, not a colour." White for 4 frames, then colour. |
| **G8** | **Cross slam / un-cross** | CH13 jump to crossed (L 0.75 / R 0.25 room-space), then sweep out | **P** | jump + 1 beat | the pair's biggest word — reads as VOLUME; impacts and hero bars only | crossed | Fans stay **flat** (angle 0, dev ≤ 0.12) so the extent rule is exempt; the cross is made with position, never rotation. |
| **G9** | **Write-on / erase** | CH16 manual band 2–63 over 2 beats (P11) | **B** | 2 beats | arrivals, chorus entries, every 2nd statement change | unison | Band 2 (64–127) and rotation interaction unmeasured. |
| **G10** | **Angle sweep** | CH10 0–127 band per frame (P8) | **P** | ≥ 1 bar per half-turn | the only phase-lockable rotation: a fan that *arrives* vertical on the downbeat | mirror = counter-sweep | Size must be authored for worst dev or the fan pumps. |
| **G11** | **Solo** | one unit dark (P13) | **N** | ≤ 1 per 2 bars, or a whole stripped section | accent, stereo pan of a synth | — | Needs per-unit addressing (§4.4). |
| **G12** | **Canon** | R repeats L after 1/8 or 1 beat (P13) | **N** | per beat / per bar | syncopated drums, vocal chops — the two-head signature | — | Needs per-unit addressing + a `canon_offset`. |

### 2.4 STATEMENT primitives (4–16 bars; change behind a dark window when CH4/5 changes)

| ID | Statement | Bytes | Status | Musical home | Notes |
|---|---|---|---|---|---|
| **S1** | **Fan pair** | `edge 51`, flat, x 0.25/0.75 (width) | **P** | groove carrier, drop carrier A | Widest cheap "big". |
| **S2** | **Wide fan** | `geo 158` | **P** | drop carrier A′, build | Alternate with S1 per 8 bars (T7 once benched). |
| **S3** | **Sheet / line** | `geo 7` at height y; never rotated | **P** (height **B**) | breakdown, atmosphere, build compression (descends over the last 8–16 bars) | Two heights (y 0.4 / 0.8) = depth; alternate width (S1) and depth (S3) per 8 bars in a ride. |
| **S4** | **Dot field** | `dots 51`, drift via T5 steps (8/bar) | **P** | breakdowns, "distant" texture; stepped scan at peak | Never parked: hot-beam rule. |
| **S5** | **Cone / tunnel** | `geo 71` (**GUESS**) | **B** | plateau carrier B, euphoric sections; size pumps on kick | Unavailable until `circle` is benched. |
| **S6** | **Scissor** | opposed spin ≤ 0.15 (P9) | **P** | the between-drops hero; ≤ 1 phrase per 4 | Texture, not a hit; size for dev = 1.0; bed to ≤ 0.10. |
| **S7** | **Liquid** | S3 + wave gear 1–3 | **P** | intro / outro / speech | Near-static; wave 0.08–0.15. |
| **S8** | **Gradient** | seg-8 (`153`, verified) + flow 0.25–0.30 | **P** (seg-16/32 **B**) | drop body/fill only, one bank at a time | Flow direction opposite L/R reads as two rivers. |
| **S9** | **Symmetry mode** | mirror / unison / opposed / crossed / canon / solo | mirror, opposed, crossed **P**; unison, canon, solo **N** | a statement variable (L10) | |

### 2.5 Composition grammar
1. **State + excursions.** A unit's output each frame = its current STATEMENT state + the active TICK/GESTURE excursions on top. Excursions return to the state when they end; a statement change re-bases everything.
2. **One dimension per lane; ≤ 2 continuous dimensions moving per unit per frame.** Overlapping excursions on the *same* dimension are a validator error. Instant dimensions (gate, colour, yflip) do not count as "moving".
3. **Tick and gesture never share a dimension** (RL-lasershow §2.3 rule 9): if T2 owns size, the bar's gesture is G1/G2/G3 (position) or G6 (colour).
4. **Pattern changes hide in the dark** (L8).
5. **Per-section default stacks** (the starting point; vary from here):

| Section | Statement | Gesture | Tick | Symmetry | Bed |
|---|---|---|---|---|---|
| Intro / speech | dark → S7 writes on (G9 when benched, else a 1-beat dark then lit) | none | none (wave only) | mirror | 0.25, silhouette mover behind the booth 0.15–0.25 |
| Groove / verse | S1 at size 0.45 | G1 or G3 per 2–4 bars | kick → T1 small | mirror | 0.25, rhythm-echo chase on the ceiling |
| Build | S1 → S3 descending (G2 over the last 8 bars) | per bar → per beat in bar −1 (G4 rate doubling) | kick → T1; snare → T3 from bar −2 | mirror → converging | 0.25 → 0.10 by bar −2; silhouette cut at the void |
| Drop | carriers A/B/C rotating per 4–8 bars (§3) | 1 per bar on turnarounds | T1 kick, T3 snare, T2 wub | mirror → split → unison/canon → opposed | 0.25 (A) / 0.25 with impact excursion (B); ≤ 0.10 under heroes |
| Breakdown | S3 or S4 | ≤ 1 per 8 | none | mirror | 0.25, sub → ceiling brightness |
| Outro | S7 | none | none | mirror | fades with the music, ends dark |

### 2.6 Left/right interplay grammar
- **Default is MIRROR** (one object, twice the width). Every symmetric look costs one set of writes.
- **Room-space addressing:** authors write L and R in room coordinates; the engine handles the mirrored unit's inversion (§4.4). The trap in the envelope §6.3 (`right.pos(0.20)` lands at x ≈ 0.80) is not the author's problem.
- **The six modes** and when they change: L10.
- **Recipes (RL-lasershow §5):** Overthinker (half-time): kick on 1 → L opens (T1 up-pop); snare on 3 → R chops (T3, needs N); "and of 4" → both black (G5). Angst (3 beats, strong beat 1): beat 1 → both; beat 2 → L only; beat 3 → R only; rotate which unit gets beat 2 every 4 bars.
- **What reads big with two heads:** the full-width sheet at the ceiling; the crossed X; the wipe through each other; the unison white hit; and — above all — contrast after 8 laser-dark bars.
- **Never:** both heads on different gestures in one beat; a pair of sheets at two different heights *by accident* (bench Y calibration to one ceiling line first).

### 2.7 Not authorable (do not write)
Brightness ramps or fades · beam count as a parameter · per-beam chases · colour crossfades · phase-locked spin/flow/wave/auto-draw · anything under 50 ms or at 1/64 · CH1 gating above 8 Hz on any path · sustained 16th gate chops at 150 BPM · graphics/text · output below the Y band · CH13/14 auto-move, CH11/12 flip-speed · anim groups, CH6/7, CH9 · a large rotated pattern low in the band · independent per-unit **arm** or **dim** (both are single scalars; per-unit darkness is a gate event, §4.4).

---

## 3. THE DROP TEMPLATE — frame by frame

Frame = 25 ms. **90 BPM 4/4:** beat 26.7 frames, sixteenth 6.7 frames, bar 106.7 frames. **150 BPM 3/4:** beat 16 frames, sixteenth 4 frames, bar 48 frames. `t` is measured from the impact instant, which is authored to the **onset** (`at.t_s`) when it is off-grid (Overthinker 2B: 202.728 s).

Drops and ranks per song (L15): **Overthinker** r1 = D1 (bar 26, 69.335 s), r2 = D1B (bar 34, 90.668 s), r3 = D2 (bar 68, 181.335 s), r4 = D2B (202.728 s, off-grid). **Angst** r1 = D1 (39.773 s, bass-led, no kit, 16 bars), r2 = D2 main (78.171 s, 29 bars, with the re-slam at 97.37 and the kills at 92.80 / 105.77), r3 = Restart (116.568 s, 15 bars). Internal re-entries (bar 9 / 17 of a long drop) use §3.4, not a new impact.

### 3.1 The approach — the last 4 bars (bars −4 … −1)
Principle: **subtract**. Few beams, one colour, slow motion, the room physically smaller, then nothing.

| Bar | Lasers | Bed (both regimes unless noted) | Laser ev/bar |
|---|---|---|---|
| **−4** | Statement collapses to ONE mirrored S1 pair, single colour (the palette's coolest), size 0.8, y high. Tick: kick → T1 on quarters. Gesture: none (the subtraction is the gesture). | Movers hold the converge pose, breathing; ceiling bed hue, 0.25 → 0.15 over the bar; triangle sub-follow. | 6 |
| **−3** | Pair converges x 0.25/0.75 → 0.35/0.65 over the bar (G1 slow); colour desaturates one step toward white; T1 on quarters; y begins to descend (G2, 1.0 → 0.6). | Ceiling 0.15 → 0.10. | 6–7 |
| **−2** | Colour → white. T3 gate stabs on **8ths** (3 Hz @90; 3.75 Hz @150); size 0.8 → 0.5 over the bar; y 0.6 → 0.3. | Movers freeze (one-fast-voice: the lasers are the fast voice); ceiling holds 0.10. | 8 |
| **−1** | **@90:** beats 1–2 → G4 16th burst = `strobe(6.0)` for 1.33 s; size 0.5 → 0.3; then **beats 3–4 = VOID** (or the music's own gap: OT bar 67 gates at 181.013, so the void is 181.013 → 181.335). **@150:** beat 1 → G4 8th burst `strobe(5.0)` + T1 16th size chops; beat 2 → black stab then re-light at size 0.3; **beat 3 = VOID** (Angst: the authored void bar 76.971 stays, 1.15 s). **Rank ≥ 3 only:** a 2-frame white pre-hit flash on the last 16th before the void, then black. | **VOID is everything**: movers dimmer 0 (pose pre-set dark under the DARK-MOVE rule, so the impact pose needs no lit travel), ceiling 0, triangle 0, silhouette cut. | 8–12 then 0 |

### 3.2 The impact — bar 1 at 90 BPM 4/4 (Overthinker)

| t | beat16 | frames | LASERS (both units, room space) | BED — Regime A (hard ceiling 0.25) | BED — Regime B (0.25 rest, impact excursion) |
|---|---|---|---|---|---|
| −333 … 0 | bar −1 b16 12–15 | — | VOID: CH1 0 | all dark | all dark |
| **0** | **0** | **f0–f3 (100 ms)** | **WHITE HIT (G7+G8):** CH1 235 · CH2 white (5) · `edge 51` · size 1.0 · **crossed** L x 0.75 / R x 0.25 · y 0.65 · angle 0 · wave 0 · flow 0 · draw 0 | movers: canopy pose, ALL ON, white, dimmer **0.25**; ceiling white wall at gain 0.25; triangle white at 0.25 — the 0 → 0.25 step out of the void IS the bed's hit | movers dimmer **1.0** white all-on; ceiling white wall gain **1.0**; triangle **1.0** — held **2 beats** (b16 0–7), the one sanctioned pile-on |
| 100 | 1 (f4) | f4 | **COLOUR SNAP (G6)** → palette c1 (fixed colour). Cross held (r1: un-cross starts at beat 2; r ≥ 2: cross held the whole of beat 1 — same instant, the reserved word is the *hold*, see §3.5). | ceiling → bed hue (c1 ± 30°), still 0.25 | same, at 1.0 |
| 333 | 2 | f13 | **TICK begins:** first kick/wub T1 (1.0 → 0.6, env [0,2,6]); T2 wub-follow takes over size at the transcribed rate | ceiling rhythm-echo chase (odd/even) starts at bed level | chase at 1.0 |
| 667 | 4 (beat 2) | f27 | **UN-CROSS (G8):** x 0.75 → 0.35 (L) / 0.25 → 0.65 (R) over one beat — 0.40 span, at the `whiptest` cap; widen to 0.25/0.75 after the bench | movers hold pose, dim | movers ramp 1.0 → 0.25 across b16 4–7 |
| 1000 | 6 | f40 | T1/T2 tick (per transcription) | — | — |
| **1333** | **8 (beat 3 — the SNARE)** | f53 | **GATE STAB (G4):** `strobe(6.0)` for 250 ms on the held fans, size held | ceiling 2-frame white bump at 0.25; triangle bump | all surfaces back at 0.25 from b16 8 on |
| 1667 | 10 | f67 | T1/T2 tick (+ T4 split flip at TARGET density) | — | — |
| 2000 | 12 (beat 4) | f80 | **YFLIP CUT (T6)** on both — or, until `yfliptest` passes, an X jump (T5) L/R swap | — | — |
| 2333 | 14 ("and of 4") | f93 | **BLACK STAB (G5):** 3 frames dark | ceiling rest 3 frames | — |
| 2667 | bar 2 b16 0 | f107 | **RE-OPEN:** carrier A lands (S1 parallel, c1, size 0.9), kick T1 | — | — |

Bar-1 laser events: white hit, colour snap, 3–4 ticks, un-cross, snare stab, yflip, black stab = **10–11** (FLOOR 10, TARGET 12 with the 4th tick and a T4 split flip on b16 10). Bed events: mover pose+colour, ceiling wall, ceiling hue, chase start, snare bump, triangle hit = 6 → **≥ 16 on 4 surfaces**.

### 3.3 The impact — bar 1 at 150 BPM 3/4 (Angst; beat-1 accent, per-position onset means [7.13, 2.42, 2.79])

| t | beat16 | frames | LASERS | BED A | BED B |
|---|---|---|---|---|---|
| −400 … 0 | bar −1 beat 3 | — | VOID | dark | dark |
| **0** | 0 | f0–f3 | **WHITE HIT crossed** (as above) | 0.25 step out of the void | 1.0 for **1 bar** (b16 0–11) |
| 100 | 1 | f4 | **COLOUR SNAP** → c1 | bed hue | bed hue at 1.0 |
| 200 | 2 | f8 | T1 (bass) both | chase starts | — |
| 400 | 4 (beat 2) | f16 | **UN-CROSS** over one beat (0.40 span = 3.2 bytes/frame, smooth); **L-only** T1 stab (G11, N — both until then) | — | movers ramp down across beat 3 |
| 800 | 8 (beat 3) | f32 | **R-only** T1 stab; **YFLIP CUT** (or T5 swap) | ceiling bump | — |
| 1150 | 11 (last 16th) | f46 | **BLACK STAB** 2 frames | — | — |
| **1200** | **bar 2 b16 0 (beat 1)** | f48 | **GATE STAB** `strobe(6.0)` 250 ms — the accent is on beat 1, so the stab goes here, the reverse of half-time; carrier A re-opens under it | triangle bump | back at 0.25 |

Events in bar 1 + beat 1 of bar 2: **8–10** (FLOOR 8). Angst's bar is 1.2 s; do not pack more — it reads as shimmer (L4 CAP).

### 3.4 Bars 2–4, 5–8, and the 16-bar ride

| Bars (4/4; Angst in brackets) | Statement | Gesture | Tick lanes | Symmetry | Laser ev/bar | Bed A | Bed B |
|---|---|---|---|---|---|---|---|
| **2–4** [2–6] | **Carrier A:** S1 parallel fans, c1, size 0.9 | bar 4 [6]: **G1 wipe-through** crossing at centre on the half-beat | T1 kick · T3 snare (2-frame chop) · T2 wub at the transcribed LFO rate | mirror | 6–8 [4–6] | rhythm-echo chase on the ceiling; movers breathe the canopy; triangle = sub envelope | same (no excursions) |
| **5–8** [7–12] | Carrier A + **L/R colour split** (L c1 / R c2) **flipping every 2 beats** (T4; per-unit, N) | bar 6 [9]: T6 yflip on the vocal chop; **bar 8 [12] = FILL:** G3 stairs over beats 1–3, G4 burst on beat 4 first half, **G5 dark on the last 8th** | same; the kick lane moves to **brightness-by-size** (small = bright) for the fill | mirror, colours opposed | 6–8; fill bar 8–12 [6–9] | chase freezes during the fill (one-fast-voice) | same |
| **9 (re-entry)** [13] | **VOID 1 beat → RE-HIT** at size 0.7, **coloured not white** — the second hit must not out-shout the first | — | — | mirror | 4 | bed 0 for the void, then 0.25 | bed 0 → 0.25 (no second pile-on) |
| **9–12** [13–18] | **Carrier B:** S5 twin cones (when benched) else S3 sheets at two heights alternating per bar (depth) | bar 12 [18]: G2 flyover | kick → cone size pump | unison | 5–7 [4–5] | ceiling to 0.15 under the depth statement | same |
| **13–16** [19–24] | Carrier B, **CANON:** R answers L one 8th late on every snare (G12, N) | bar 16 [24]: G4 burst + G5 black last 8th | same | canon | 5–7 | — | — |
| **17–24** [25–29+] | **Carrier C:** S6 scissor (≤ 0.15) — the between-drops wow | bars 20/24: T6 cuts on vocal chops | kick → **gate only** (the scissor owns size) | opposed | 4–6 | **bed ≤ 0.10** (hero) | ≤ 0.10 |
| **25–32** | **Carrier A′:** S1 at half size + S8 gradient flow 0.25 — the callback | bar 28: G1 wipe; bar 32: 4 quarter T3 stabs then black | wub → T2 | mirror | 5–7 | 0.25 | 0.25 |

"Change SOMETHING every 2 bars, the STATEMENT every 4–8, EVERYTHING (symmetry included) every 16, and give every internal re-entry its own void + re-hit." Any 8-bar window of a drop with < 3 gestures or 0 statement changes fails L6.

**Speech/vocal breaks inside a drop** (Overthinker 86.29 s, 200.48 s): lasers **freeze** — hold the shape, no tick, no gestures — for the break; resume with a re-hit (§3.4 row "9"). The diagnosis's `laser_dark` at 200.48 that rendered nothing becomes a real freeze.

### 3.5 Escalation — reserved words per rank (L15)
A rank may use everything in its row and the rows above it, nothing below. Each rank must also exceed the previous on bar-1 event count (+ ≥ 1), distinct primitives used (+ ≥ 1) and the §5.6 score (× ≥ 1.15).

| Rank | Unlocks | Typical bar-1 count |
|---|---|---|
| r1 | white hit (4 fr, cross **not held** — un-cross begins on beat 2), colour snap, T1/T2/T3 ticks, yflip, black stab, G1/G3 gestures, carriers A and B, 1 colour split | 10 (8 Angst) |
| r2 | + **cross held for the whole of beat 1** (un-cross on beat 2 still, but no tick disturbs the X during beat 1), canon carrier, G2 flyover, S8 gradient, colour split per 2 beats, bed excursion 2 beats (B) | 11 (9) |
| r3 | + **pre-hit flash** (2 frames white on the last 16th before the void), scissor carrier, two-colour-per-bar fill, second internal re-entry with its own void | 12 (10) |
| r4 (OT 2B) | + hit authored to the dragged onset, canon for 8 bars, the four-stab exit | 12 + pickup |

**Angst r1 caveat:** D1 is bass-led with no kit. RL-lasershow proposes the stripped variant (one head, thin fan, bed 0.10); the diagnosis forbids escalation by subtraction. **This brief's ruling:** D1 gets the full impact (white, cross, colour) and a ride whose tick lane is honestly the bass (T2 only, one colour, carriers A then B) — the rig is never withheld, the *vocabulary* is what D2 adds. Flagged as open question Q4.

### 3.6 Exit
- **Music cuts** (OT bar 43; Angst 112.968 full stop): lasers cut to black **on the downbeat**, hold ≥ 2 beats black, then one S7 line fades in (size from 0.2 up, not a dimmer). Keep the Angst tape-stop verbatim.
- **Music decays:** size shrinks over the last 2 bars to a line, colour steps to the breakdown hue, then a 1-beat dark gap into the breakdown statement.
- **Hands to speech:** freeze (above), then the speech stack.
- Bed: follows the lasers out (void) or holds 0.25 under a decay; never brighter than the lasers' last state.

### 3.7 The two bed regimes in one table (the user is deciding; author so either works)

| | **Regime A — hard ceiling** (exists today: `movers.dim 0.25`, `ceiling.dim 0.25`, triangle dim via §4.6) | **Regime B — resting level with authored impact excursions** (needs only the triangle dim; no floor code) |
|---|---|---|
| Bed during the approach | 0.25 → 0.10 → void | same |
| Impact frame | bed steps 0 → 0.25, all-on white: the contrast is the void, the lasers carry the slam | bed steps 0 → **1.0** white for 2 beats (90) / 1 bar (150), then 0.25; the lasers still carry the slam, the bed piles on once |
| Ride | 0.25; ≤ 0.10 under heroes; chase/visualiser within that | same |
| Internal re-entries | 0 → 0.25 | 0 → 0.25 (no second pile-on — "the second hit must not out-shout the first") |
| Song-level stop / restart (Angst 116.568) | 0 → 0.25 | 0 → 1.0 for ≤ 1 bar allowed (r3 word) |
| Authoring | `dim` state cues at bar 0 only | `dim` state cues at 0.25 at bar 0, plus paired `dim 1.0` / `dim 0.25` cues around each impact; validator enforces the excursion budget (L12) |
| Which to pick | "the lasers are the voice all night, drops included" | "keep the room quiet between the moments, don't soften the moments" |

Both regimes leave the lasers identical. Under A the first 100 ms of a drop is white lasers on a 25 % white room; under B it is white lasers on a 100 % white room for 2 beats. Write the show for A, tag each impact's bed excursion cues `"regime": "B"` so the loader includes or drops them (§4.2).

---

## 4. THE ENGINE ASK

### 4.1 Representation: is per-event JSON the right form?
Count first. Overthinker at TARGET density: ~30 statements + ~70 gestures + ~450 laser ticks + ~400 bed events ≈ **950 events**; Angst ≈ 800. At the current 7–9 lines per cue that is 7–9 k lines of JSON per show, unreviewable by eye, un-auditable against L7, and unfixable in bulk when the bench corrects a byte or the transcription corrects a lane. Hand-written per-event JSON is the right form for **statements, gestures and every off-grid hit** (≈ 120 entries) and the wrong form for the **tick layer**, which is by nature a rhythm applied to a lane. **Verdict: add a PATTERN (step-sequencer) cue type, expanded at load time into ordinary per-step events**, deterministic (no randomness — variety is authored through enumerated cycles), with the expanded list written to disk so the validator, the gate and a human can read exactly what will fire. A pattern of one step is a per-event cue, so nothing is lost.

### 4.2 Show-file additions (TIMECODE.md §1)
Header:
```json
"authority": "exclusive",
"bed": {"regime": "A", "level": 0.25},
"laser_palettes": {"bloodmoon": {"c1": "red", "c2": "pink", "bed_hue_deg": 345}},
"lanes_file": "inzo_overthinker_timeline.json",
"lane_map": {"DROP1": {"kick": "size", "snare": "gate", "wub": "size_follow", "vocal": "yflip"}}
```
`authority` = L1 (generative layer inert under LOCKED_HARD). `bed` = L12 (the loader drops cues tagged `"regime": "B"` when the header says A). `laser_palettes` maps palette names to CH2 fixed colours and the bed hue. `lanes_file` names the transcribed onset lanes (§4.7). `lane_map` is the per-section assignment table (L5); the validator checks patterns against it.

Every cue keeps `at` (`{bar, beat16}` or `{t_s}`), `label`, `track`, `action`, `params`; new optional `regime`, `section` (for §5 bucketing) and `rank` (drop rank for §5.6).

### 4.3 New `lasers` actions
Existing `cue` / `dim` / `arm` remain (legacy shows). New:

**`lasers.state`** (state cue, re-asserted on seek, released at show end):
```json
{"at": {"bar": 27, "beat16": 0}, "track": "lasers", "action": "state", "params": {
  "unit": "both",
  "lit": true,
  "pattern": "fan",
  "color": "c1",
  "flow": 0.0,
  "size": 0.9,
  "x": 0.25, "y": 0.65,
  "angle": 0.0,
  "yflip": 0, "wave": 0.0, "draw": 0,
  "symmetry": "mirror",
  "canon_offset": "1/8"
}}
```
Field domains: `unit` ∈ both / L / R · `pattern` ∈ fan (`edge 51`), wide_fan (`geo 158`), line (`geo 7`), dots (`dots 51`), cone (`geo 71`, B), or any verified `LASER_PATTERN_TAGS` name · `color` ∈ white red blue pink cyan yellow green, c1 c2 (palette), seg2 seg8, seg16/seg32 (B) · `flow` → `_flow_forward` (0 = static) · `x`, `y` in ROOM space (R converted by the engine) · `angle` in the static band, **or** `"spin": {"v": 0.12, "ccw": false}` (≤ 0.30; ≤ 0.15 for scissor) · `symmetry` ∈ mirror unison opposed crossed canon solo_L solo_R · `canon_offset` ∈ 1/8, 1/4, 1/2 (canon only).

**`lasers.pattern`** (expands at load):
```json
{"at": {"bar": 27, "beat16": 0}, "track": "lasers", "action": "pattern", "params": {
  "len_bars": 2, "repeat": 2,
  "grid": 16,
  "lanes": {
    "size":  {"unit": "both", "steps": "x..6..x.6..x.6..|x..6..x.6..x.x..", "hit": 0.60, "env": [0, 2, 6]},
    "gate":  {"unit": "both", "steps": "........x.......|........x.....x.", "kind": "chop", "ms": 75},
    "color": {"unit": "L", "steps": "a.......b.......|a.......b.......", "tokens": {"a": "c1", "b": "c2"}, "mirror_unit_inverse": true},
    "x":     {"unit": "both", "steps": "................|............0246", "range": [0.25, 0.45], "kind": "step"}
  },
  "vary": {"cycle": ["A", "A", "B"],
           "B": {"lanes": {"gate": {"steps": "....x.......x...|........x......."}}},
           "swap_units_every_bars": 4, "cycle_beats": 3}
}}
```
- `len_bars` × `repeat` = the window (bars 27–30 here). `grid` = steps per bar (16 in 4/4, 12 in 3/4), **or** `{"onsets": "wub", "quantize": 32}` — the lane's steps are then applied to successive transcribed onsets in the window instead of grid slots.
- **Step-string grammar:** one character per step, `|` ignored. `.` rest · `x` hit at `hit` · `1`–`9` hit at `base + (hit − base)·n/9` · for `x`/`y`/`angle` lanes `0`–`9`,`a`–`f` = 16 positions across `range` · `-` sustain the previous value · `_` forced return to base · `s` (gate lane) burst at `hz` for `ms`.
- **Lane kinds:** `size` (T1; `env` = [attack, hold, release] frames) · `size_follow` (T2; `"follow": {"lane": "wub_lfo", "amp": 0.25}` reads the timeline's LFO segments `{t0, t1, rate}` and renders a triangle wave at that rate, phase-locked to the grid) · `gate` (T3 via `gate_pulse`/`strobe`, grant-metered) · `color` (T4) · `x`/`y` (T5 `step`, or G1/G2 `sweep` with `beats`) · `angle` (G10) · `yflip` (T6) · `draw` (G9) · `pattern` (T7; bench-tag gated).
- `unit` ∈ both / L / R / `alt` (alternate per hit = canon). `vary.cycle` selects named sub-patterns per repetition, deterministically; `swap_units_every_bars` rotates L/R roles; `cycle_beats` re-phases one lane on an odd cycle (L7d). **No randomness anywhere.**

**`lasers.gesture`** (one-shot macro, each defined in code as a pattern expansion, each covered by a renders-bytes test):
```json
{"at": {"bar": 30, "beat16": 12}, "track": "lasers", "action": "gesture",
 "params": {"kind": "wipe_through", "beats": 1, "span": 0.4}}
```
Kinds: `wipe_through`, `flyover`, `stairs`, `strobe_burst {hz, ms}`, `black_stab {frames}`, `color_snap {color}`, `white_hit {frames: 4, crossed: true}`, `cross`, `uncross {beats, span}`, `write_on {beats}`, `angle_sweep {to, bars}`, `solo {unit, beats}`, `canon {offset, bars}`, `freeze {beats}`, `rehit {size, color}`.

### 4.4 `dmx/laser.py` — the `authored` cue and the safety closures
1. **`AuthoredLaserCue`** (registry name `authored`), selected by `lasers.cue authored` at bar 0. It holds per-unit base state (from `lasers.state`) and the expanded step schedule; each DMX frame it evaluates the schedule at `frame.song_pos_s + LASER_SCHEDULE_LEAD_S` (new config; default the R1-measured path, 0.075 s, replacing the guessed 0.052 for this path) and composes base + active excursions through the **existing setters**, so extent, band clamps, speed caps and `blit()` re-assertion apply unchanged. Evaluating by song position in the 40 Hz thread (not by Director tick dispatch) makes steps land at frame precision and makes seek / late-lock re-assertion free.
2. **`ShowFrame.song_pos_s`** — the player publishes the locked position every tick (grid clock + micro nudges; `None` before `LOCKED_HARD`).
3. **Per-unit addressing:** `_lr(ctx)` from the envelope §6.3 plus room-space conversion: for a unit with `mirror=True`, `x_setter = 1 − x_room`, angle likewise; Y untouched. Legacy cues keep `mirror=True` semantics; the new cue is the only caller of the room-space path. Per-unit **darkness** is `gate_pulse` on one unit; per-unit arm/dim stay single scalars (not needed).
4. **Close gap G1:** an edge-rate limiter in `on()` / `blit()` (≤ 8 Hz config, 10 Hz hard on every path); new `gate_pulse(ms, now)` = a rate-limited, grant-metered dark window of N frames. **Close gap G2:** re-clamp CH12 (< 128), CH13 (< 128) and CH6 (≤ 1) at `blit()`.
5. **Grant degradation:** a gate step refused by `_strobe_grant` renders as a T1 size stab and increments `frame.laser_gate_refused` (the gate counts it; the validator pre-computes the per-bar gate budget so the count is 0 on a valid show).
6. **Bench-tag gate:** `pattern`/`color` names resolve only through `LASER_PATTERN_TAGS` / the colour table with `*_verified: True`; unverified names are a validator error unless the show header sets `"allow_unverified": true` (never for a gate run).
7. **Extent preview:** `preview_state(params) -> rendered params` so the validator can compute L14.

### 4.5 `show/director.py` — authority and lanes
1. `authority: "exclusive"`: at `LOCKED_HARD` for such a show, `_update_heroes` returns early, ring casting returns the pinned overrides, fallback moments are not published, `_tc_drop`/afterglow are never entered, `look.auto` overlays do not apply. Restored on unlock / show end (`timecode_release_pins`).
2. **Per-surface accent lanes:** replace the single `frame.moment` slot for authored shows with `frame.accents: tuple[(surface, name, t0, dur_s)]`; `accent.hit` gains `dur_ms`; two accents in one bar on two surfaces coexist.
3. **Ordering fix:** state cues and releases at the same instant as an impact dispatch **after** the impact's first frame (the diagnosis's one-tick glitch at 181.32 and 78.17).
4. Strobe budget: expose `strobe_budget_for(song)` to the validator.

### 4.6 The dim mechanism (the user's 25 %)
- **Regime A (ships today):** `movers.dim 0.25` + `ceiling.dim 0.25` state cues at bar 0 (envelope §7.2); survives drops by construction (§7.3).
- **Triangle dim, new (envelope §7.4, ~15 lines):** add `"dim"` to `TRACK_ACTIONS["triangle"]`, `"triangle"` to `DIM_SURFACES`, `ShowFrame.dim_triangle`, and `_apply_output_gain(master × dim_triangle × self._triangle_dim)` — the operator slider stays as a second multiplier.
- **Regime B:** no floor code. The show authors `dim 1.0` / `dim 0.25` pairs around impacts (tagged `regime:"B"`); the validator enforces the budget (≤ 2 beats per impact, ≤ 1 bar per song-level stop, resting level = `bed.level` everywhere else). A true movers-only floor (`finalize(floor, dark_eps)` with the DARK-MOVE exemption and under `MH_APRON_DIM_MAX`) is a scoped follow-up **only if** the user later wants 25 % → 100 % relative dynamics preserved inside the bed; the ceiling/triangle pixel floor is rejected (it greys every black pixel).
- **Laser pin:** `lasers.arm on`, `lasers.dim 1.0`, `lasers.cue authored` at bar 0; validator rejects any `lasers.dim < 1.0` in an authored show.

### 4.7 Timeline lanes and tooling
- `docs/shows/<song>_timeline.json` gains `"lanes": {"kick": [t…], "snare": [t…], "wub": [t…], "wub_lfo": [{"t0","t1","rate":"1/8"}], "vocal": [t…], "lead": [t…]}`; NORMATIVE like the landmarks.
- `tools/transcribe_lanes.py`: per-band spectral-flux onset draft from the WAV (the diagnosis's `scratchpad/rl/timeline_probe.py` detector, promoted), LFO-rate segmentation from the sub-band envelope autocorrelation, written for hand correction.
- `tools/expand_show.py`: loader expansion → `<song>.timecode.expanded.json` (every step with t_s, unit, dimension, value, source cue) + the §5 metrics report.
- `laser_test.py` bench additions (envelope §8.3): full CH5 sweep per group with tagging; pattern-switch glitch test at 1/16, 1/8, 1/4; CH1 legibility at 2/3/4 frames; CH13/14/10 stepping visibility; `ycal`, `yfliptest`, `circle`, `segtest`, `drawtest`, `loss`.

### 4.8 Validator (`tests/test_timecode_shows.py` and the loader)
Errors: unknown gesture/pattern/colour name or unverified byte; `lasers.dim < 1.0`; any registry cue name other than `off`/`authored`; `ceremony.drop` present; same-dimension overlap; > 2 moving dimensions per unit; gate step < 2 frames or at 1/16 @150; gate budget overrun; extent mismatch > 0.05; pins crossing an impact without release; bed excursions outside budget; CH4/5 change outside a dark window; L4 floors/caps, L7 thresholds, L8 counts, L9 colour count, L10 symmetry counts, L15 escalation, L16 keepers — all computed on the expanded list. The diagnosis's root cause #3 ("only checks the name is in the dictionary") is closed by a dry-render test: every gesture kind and every lane kind must change ≥ 1 byte on a `ZQ03251Laser` instance.

### 4.9 Gate (`eval_show.py`)
Replace `SurfaceRig`'s laser path with a **wire logger**: record both units' 16 bytes, the mover dimmer bytes, and the ceiling/triangle output gains per DMX frame from the real `DMXShow` (resolving the override exactly as `_resolve_cue` does). All §5 wire metrics come from that log.

### 4.10 Build order
(1) bench session + tags → (2) `lasers.state`/`gesture`/`pattern` + `authored` cue + room-space L/R + G1/G2 closures → (3) `authority: exclusive` + accent lanes + ordering fix → (4) triangle dim → (5) lanes tooling + expander + validator → (6) wire-logging gate. Choreographers can author against §2 "P" primitives on the grid from step (2); onset-grid patterns need (5).

---

## 5. THE VERIFICATION SPEC

### 5.1 Definitions
- **Event (authored):** one entry in the expanded list — a statement change, a gesture, or a pattern step. A continuous follow lane (T2) counts one event per extremum. A sweep counts as one event.
- **Laser wire state:** the 32 bytes (2 × 16) sent in a frame. **Statement state:** (CH2, CH4, CH5, symmetry, size quantised to 0.1, y quantised to 0.1). **Any-change gap:** longest run of frames with identical wire state.
- **Beat touched:** a beat with ≥ 1 event on the named surface(s) inside it.
- **Section buckets:** from the show file's `section` tags, cross-checked against the timeline landmarks.
- **Procedure:** (1) static validation (§4.8); (2) expansion + list metrics; (3) full render through the real Director + DMXShow, `LOCKED_HARD`, against the cached analyzer sweep, with the wire logger; (4) wire metrics; (5) safety; (6) escalation; (7) JSON report with pass/fail per row. **READY requires every FLOOR/CAP row to pass.**

### 5.2 Density and coverage (per section, both lists)

| Metric | FLOOR / CAP | Today (diagnosis) |
|---|---|---|
| Laser events per bar, drop body | ≥ 6 / ≤ 12 (4/4) · ≥ 4 / ≤ 9 (3/4) | 0.17 song-wide; 1 event in 17 bars of OT D1 |
| Laser events in impact bar 1 | ≥ 10 (4/4) · ≥ 8 (3/4, bar 1 + beat 1) | 0–1 |
| All-surface events in impact bar 1 | ≥ 16 on ≥ 4 surfaces | 2 |
| Authored instants per 8-bar drop | ≥ 55 (all surfaces) | 8 |
| Beats touched in drops | ≥ 90 % any surface, ≥ 75 % lasers | 25 % |
| Transcribed kick+snare+wub onsets answered within ± 1/32 | ≥ 90 % | — |
| Laser share of build/drop events | ≥ 60 % | — |
| Build density ramp | each 4-bar block ≥ 1.5× the previous; bar −1 ≥ 8 | flat |
| Breakdown / speech laser ev/bar | ≤ 1 / ≤ 0.5 (CAP) | — |
| Gestures per 8-bar drop window | ≥ 3 | — |
| Statement changes per drop | ≥ 4 (OT) / ≥ 3 (Angst) | 0 |
| Colour events per drop | ≥ 2; ≥ 1 per 4 bars | 0 |

### 5.3 Distinct-state duration and static stretches (wire)

| Metric | FLOOR/CAP |
|---|---|
| Laser any-change gap inside a drop | ≤ 1 beat (667 ms / 400 ms) |
| Laser any-change gap inside a build (last 16 bars) | ≤ 2 beats |
| Laser statement hold inside a drop | ≤ 8 bars |
| Laser statement hold anywhere | ≤ 16 bars (speech/intro exempt while dark) |
| Bars whose laser statement differs from the previous bar, drops | ≥ 80 % (TARGET 95 %) — today 13 % song-wide |
| Bars whose laser wire state differs from the previous bar, song-wide | ≥ 50 % |
| Mover wire-state change gap inside a drop | ≤ 1 bar (the chase); pose hold ≤ 8 bars |
| LED program hold inside a drop | ≤ 4 bars; any-change gap ≤ 1 beat |
| Palette / laser colour hold inside a drop | ≤ 8 bars |
| Longest identical laser image across a drop pair (OT D1+D1B, D2+D2B) | no statement shared between the two halves for > 4 bars |

### 5.4 Anti-periodicity (per 8-bar build/drop window, laser events)

| Metric | FLOOR/CAP |
|---|---|
| Normalised slot entropy (16 slots 4/4; 12 slots 3/4) | ≥ 0.75 / ≥ 0.70 |
| Max single-slot share | ≤ 25 % |
| Distinct slots used | ≥ 8 (4/4) / ≥ 6 (3/4) |
| Modal inter-event gap share, **per lane** (re-priced — see below) | onset-derived lane: ≤ its own source onset lane's modal share **+ 10 %** (never below 35 %), and ≥ min(4, the source's own distinct-gap count) · every other lane, merged: ≤ 35 %; ≥ 4 distinct gap values |
| Two lanes running one rhythm (instant-set Jaccard) while answering different sources | < 90 % |
| Identical consecutive bar vectors | ≤ 2 |
| Identical gesture kind on consecutive turnarounds | ≤ 2 |
| Odd-cycle lane present per drop | ≥ 1 (autocorrelation first peak ≠ 1 bar) |
| Size-lane rate tracks each transcribed LFO-rate change within 1 beat | 100 % of changes |
| Same bar-1 sequence hash across drops (per song, and across the two songs) | 0 |

**Why the gap row is priced per lane (2026-08-20, engine_integration.json
open issue 2).** As originally written — inter-event gaps on the MERGED
laser timeline, quantised to 1/16, modal gap ≤ 35 % — this row and **L5**
(≥ 90 % of transcribed kick+snare+wub onsets answered within ±1/32) are
**arithmetically unsatisfiable together** on music at Overthinker's drop
density of 18.6 onsets/bar. The integrator's proof:

> the minimum point cover of DROP 2's own onsets is 74 points over 8 bars
> (9.11/bar) for 100 % coverage, with gap histogram
> `{1: 48, 2: 15, 3: 6, 4: 3, 6: 1}` → a **66 % modal gap**. That is a
> lower bound for any event set that answers this music: the onsets
> themselves cluster a sixteenth apart, so anything landing on them
> inherits the distribution. With integer gaps ≥ 1 and mean gap *m*
> sixteenths, p(gap = 1) ≥ 2 − *m*; §5.2's own drop floor of 6 laser
> events/bar puts *m* ≤ 2.67 and the density L5 needs (~11/bar) puts
> *m* ≈ 1.37, forcing p(gap = 1) ≥ 0.63. A 35 % cap therefore implies
> ≤ 9.7 distinct laser instants per bar — below what L5 needs with periodic
> step strings. Measured on the probe: the best periodic configuration
> inside the §5.2 cap reaches **92.6 %** onset coverage at a **74 %** modal
> gap; the best that clears 35 % reaches **67.8 %**, twenty-two points
> under the L5 floor.

**L5 is the point of the rebuild** — "every single beat, every note" is the
user's own direction — so the CAP is what was mis-priced: on onset-derived
music the merged 1/16 row was measuring the MUSIC's density, not the show's
periodicity. Re-priced, this row measures what it was written for —
**periodicity the music does not have**:

* a lane authored on an onset grid is measured on its OWN instants, at its
  OWN quantise, against the histogram of the onset lane it answers. A size
  lane following the wubs may mirror the wub rhythm; what it may not do is
  be more regular than the bass.
* every other lane is merged and measured exactly as before, so a show with
  no transcription annex runs the original row verbatim and a metronome
  lane still fails.
* the tell the merged row could never see — because it merged exactly the
  lanes that would have shown it — becomes its own row: identical rhythm
  across lanes answering different sources.
* the entropy/slot rows and the identical-bar-vector / repeat-run rows are
  **unchanged**, and remain the anti-generator guards.
* the old merged number is still reported, as an informational row carrying
  the reason it is not gated.

### 5.5 Laser change rate, pin and colour

| Metric | FLOOR/CAP |
|---|---|
| `dim_lasers` on every frame | = 1.0 |
| `lasers.dim < 1.0` cues in file | 0 |
| CH1 on lit frames without a gate event | = 235 |
| Laser byte-change events per bar, drop body (wire) | ≥ 6 |
| Distinct CH2 hues across both units per frame | ≤ 2 |
| White run length (CH2 = 5) | ≤ 4 frames |
| CH2 changes per bar outside build bar −1 / split lane | ≤ 1 |
| Symmetry-mode changes per drop | 2–4 |
| Every expanded laser event matched to a wire byte delta within lead ± 1 frame | 100 % (unmatched = 0) |
| `laser_gate_refused` count | 0 |

### 5.6 Per-drop escalation
Score per drop: `S = 1.0·(bar-1 laser events) + 2.0·(distinct primitive IDs used) + 1.0·(peak laser ev/bar) + 3.0·(reserved words used) + 0.5·(colour events)`. Requirements: `S(r+1) ≥ 1.15·S(r)`; bar-1 laser events strictly increasing; distinct primitives strictly increasing; bar-1 hashes distinct; reserved words never used below their rank (§3.5); each impact has a void ≥ 1/8 with every surface at 0 and a white hit of 4 frames at size 1.0; each internal re-entry has a void ≥ 1 beat and a coloured re-hit ≤ 0.7.

### 5.7 Space, bed and safety

| Metric | FLOOR/CAP |
|---|---|
| Void before each impact (all surfaces 0) | ≥ 1/8, ≤ 2 beats, or = the music's gap ± 20 ms |
| Black stab on the last 8th before each re-entry | present |
| Laser rests per 2 bars in drops | ≥ 1; total laser-dark in a drop ≤ 15 % |
| Laser dark share: intro/speech ≥ 50 %; breakdown ≥ 1 full bar per 16; outro ends dark | as stated |
| CH4/5 change outside a CH1-dark window ≥ 1 beat (pre-bench) / ≥ 2 frames (post) | 0 |
| Regime A: max mover dimmer byte; ceiling/triangle gain | ≤ 64; ≤ 0.25 on every frame |
| Regime B: frames above 0.25 outside authored excursion windows; excursion length | 0; ≤ 2 beats per impact, ≤ 1 bar per stop |
| Bed ≤ 0.10 while a hero statement (cross hold / scissor / sheet lift) is active | 100 % |
| Unrequested generative state changes under LOCKED_HARD | 0 |
| CH1 edges in any sliding 1 s window (either unit, any path) | ≤ 16 |
| Gate bursts per bar; burst length | ≤ 2; ≤ 0.5 s |
| CH14 ∈ [Y_MIN, Y_MAX]; CH11 = 0; CH4 < 192; CH6 ≤ 1; CH9 = 0; speed bytes ≤ 220 | every frame |
| Rendered size ≥ 0.08; no size < 0.20 with static CH13/CH14 for > 1 beat | every frame |
| Events shorter than 2 frames; any 1/64 | 0 |
| Keeper instants (L16) present within ± 10 ms | all (OT: crux, dragged slam + pickup; Angst: tape-stop, void bar, kill doublets, filter re-open) |
| Registry cue names other than `off`/`authored`; `ceremony.drop` | 0 |

---

## 6. OPEN QUESTIONS (decisions required before or during authoring)
- **Q1 Bed regime:** A (hard ceiling) or B (resting level with impact excursions)? Authoring proceeds under A with B-tagged cues either way; the choice changes only the impact's bed.
- **Q2 Bench session:** when? Everything marked B (cones, pattern chops, yflip, write-on, seg-16/32, the true Y range and UP direction) is blocked; a note-resolution show authored against guessed bytes is wrong on every cue.
- **Q3 Pattern-switch glitch:** until measured, pattern changes hide behind a 1-beat dark; if the clones tear mid-scan, T7 is a statement-only primitive and the dark window stays.
- **Q4 Angst D1:** full template with a bass-only ride (this brief) vs RL-lasershow's stripped single-head variant. Both are defensible; the user called the drops underwhelming, so this brief keeps the rig.
- **Q5 Bed authorship depth:** the user said "every single beat"; this brief gives the bed the rhythm-echo and the visualiser lanes at 25 %, not note-level geometry (movers cannot slew to notes). Confirm that the bed stays a bed.
- **Q6 Strobe budget per song:** the template spends ~1–1.5 s of gate time per drop plus build stabs; confirm the operator STROBE-RATE and profile caps allow it, or the validator will force degradations to size stabs.
- **Q7 `LASER_SCHEDULE_LEAD_S`:** the measured +72–78 ms path vs the configured 52 ms accent lead — re-measure once the `authored` cue exists.
- **Q8 Haze:** the brief assumes haze (not fog) is running; without it, none of the geometry reads and the bed level should drop further.
