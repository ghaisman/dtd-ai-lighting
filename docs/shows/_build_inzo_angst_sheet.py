# -*- coding: utf-8 -*-
"""_build_inzo_angst_sheet.py - the human cue sheet for INZO - Angst, bar by bar, from the builder's plan + the expanded list."""
import json, os, sys, collections, bisect
ROOT = r"C:\Users\gmhai\Downloads\files"
sys.path.insert(0, ROOT)
import logging; logging.disable(logging.CRITICAL)
from show import timecode as tc

HERE = os.path.dirname(os.path.abspath(__file__))
PLAN = json.load(open(os.path.join(HERE, "_build_inzo_angst_plan.json"), encoding="utf-8"))
SHOW = os.path.join(ROOT, "docs", "shows", "inzo_angst.timecode.json")
OUT = os.path.join(ROOT, "docs", "shows", "inzo_angst_show.md")
show = tc.load_show(SHOW, expectations="off")
ev = list(show.expanded)
bar_s, db0, beat = show.bar_s, show.downbeat0_s, show.beat_s
laws = tc.check_laws(show)

def tb(b):
    return db0 + b * bar_s

lb = collections.Counter(); ab = collections.Counter(); gb = collections.Counter(); cb = collections.Counter()
for e in ev:
    if not e.counts:
        continue
    b = int((e.t_s - db0) / bar_s)
    ab[b] += 1
    if e.track == "lasers":
        lb[b] += 1
        if e.source == "gesture":
            gb[b] += 1
        if e.dim == "pattern":
            cb[b] += 1
lanes = show.lanes
times = sorted(e.t_s for e in ev if e.track == "lasers" and e.kind != "state" and e.counts)
tol = beat / 8.0

def sec_stats(sec):
    evs = [e for e in ev if e.counts and sec.t0 - 1e-9 <= e.t_s < sec.t1 - 1e-9]
    las = [e for e in evs if e.track == "lasers"]
    nb = (sec.t1 - sec.t0) / bar_s
    want = [t for k in ("kick", "snare", "wub") for t in lanes.get(k, []) if sec.t0 <= t < sec.t1]
    hit = 0
    for t in want:
        j = bisect.bisect_left(times, t - tol)
        if j < len(times) and abs(times[j] - t) <= tol:
            hit += 1
    sts = [e for e in ev if e.track == "lasers" and e.kind == "state" and isinstance(e.value, dict) and sec.t0 <= e.t_s < sec.t1]
    syms = [e.value["symmetry"] for e in sts if e.value.get("symmetry")]
    gest = len({round(e.t_s, 3) for e in las if e.source == "gesture"})
    chops = len([e for e in las if e.dim == "pattern"])
    fams = sorted({str(e.value) for e in las if e.dim == "pattern"} | {str(e.value.get("pattern")) for e in sts if e.value.get("pattern")})
    dark = sum(e.dur_s * (0.5 if str(e.value) == "burst" else 1.0) * (1.0 if e.unit in ("both", "alt") else 0.5)
               for e in ev if e.track == "lasers" and sec.t0 - 1e-9 <= e.t_s < sec.t1 - 1e-9 and e.is_dark)
    return dict(bars=nb, laser=len(las) / nb, all=len(evs) / nb, share=100.0 * len(las) / max(1, len(evs)),
                l5=(hit, len(want)), states=len(sts), syms=syms, gest=gest, chops=chops, fams=fams, dark=100.0 * dark / max(1e-6, sec.span_s))

L = []
L.append("# INZO - Angst · v2.3.1 cue sheet (laser-forward, note-resolution, from scratch; DYNAMIC RANGE re-choreography 2026-08-22)")
L.append("")
L.append('**v2.3.1 - THE CRITIC PASS (2026-08-22, logs/gate/revise_angst_v3_report.md; the critique is logs/gate/critic_angst_v3.md, which returned THE DIRECTION LANDED with one engine P0 and four P1s).** Applied, all measured on the wire: **(P1-1)** the `pose sky` pin at 135.767 is gone - a pinned pose outranks the program\'s own aim, so `breakdown_drift` was aiming nothing and the movers were PARKED for all 33 bars of the Watts monologue, the one section where the lasers are (correctly) dark for 15.90 bars; the front heads now move in **98.1 %** of act3 frames and the mid heads in 29.8 % (was 0.8 % / 0.6 %). **(P1-2)** the two RISER fan bounces (38.745 / 39.102) are DELETED - CH14 moved 9 bytes while the co-located aperture words swung CH8 by 59 and 66 in the same frames, so the eye read the aperture; the show now carries ONE clean three-beat bounce statement, the drop pulse at 97.700 / 98.100 / 98.500 where CH8 is parked at 142, and the riser\'s two kicks keep a word in the channel pair the aperture cannot smother - a 28 -> 20 / 28 -> 16 dot count chop. **(P1-3)** the calm size breaths are back at the depth the ROOM reads (buildA 31 bytes, buildB 29 - 12 % of full scale, the same depth as the groove\'s) instead of the +/-0.05-0.08 v2.3 re-priced them to in order to move a harness median; every step is still a 1-byte ramp, and the contrast is published on the DISCRETE-hit proxy, which can tell a ramp from a stab. **(P1-4)** the outro EXHALES: one monotone aperture ramp 0.40 -> 0.21 across the whole lit outro - **47 bytes of CH8, 47 changes, every one 1 byte, a byte every 140 ms**, monotone down, never under the 0.20 hot-beam floor (was CH8 86 with ZERO swing and one wire event in 20.9 s). **(P2-1)** act3\'s two frozen laser frames (9.78 s and 6.05 s) are broken by one slow breath per spoken phrase - the longest identical LIT run in act3 is now **1.18 s**. Structure: the final_line / outro boundary moved to the RELIGHT (184.412), because v2.3\'s 4.8 s hole had put 2.54 bars of black at the head of a section whose note promises a held gradient. Declined with measurements: **P0-1** (the generative drop envelope steals the movers 124.650-135.725 and drop 7\'s silhouette program never reaches the fixtures) is ENGINE - the show already authors the right program at the right instant and the render is byte-identical with or without it; the cue sheet\'s reprise cell now records the WIRE TRUTH beside the authored choice. **P0-2** (the whole 17-bar intro is pre-lock) was measured: the ROOM LADDER was run over 2.0-20.4 s through the gate-8 degraded chain and **nothing survives** - every candidate scores 0.02-0.62 against a confirm bar of 0.62-0.80, the first instant that clears is 20.2 s, i.e. the sub entry the show already anchors, so the intro cannot be reached and the honest contrast is the intro-excluded one. **P2-4** was tried and reverted: deleting the three \'no-op\' `lit:0` voids breaks L8\'s \'void before every impact\' at all three internal re-entries. NEW: the reprise\'s silhouette moves to **`gobo_scatter`**, registered by the engine on 2026-08-22 - the GOBO half of the user\'s *"gobos/prisms"* becomes authorable for the first time, so the four lit mover passes read PRISM / PRISM / PRISM / GOBO instead of one repeated word.')
L.append("**v2.3 - THE DYNAMIC RANGE PASS (2026-08-22, logs/gate/recho_angst_report.md).** The user: *\"For drops or laser dominated scenes, the movers need to be less distracting or even off fully... A mix of fully off and ~4 % silhouette maybe with gobos/prisms. This also means that the lasers should be somewhat de-emphasized during other parts of the show. Think slower movement, calmer, gradients/tunnels/planes or off sometimes. Then the bright fans, beams, chops and scanning come during the drops.\"* Read as a CONTRAST law: **the drops keep everything they had** - the only laser change inside any drop section is three `fan_bounce` gestures in bars 81-82 - and the QUIET around them was rebuilt. **CONTRAST 4.54x -> 8.63x** (drop 6.92 laser ev/bar against 0.80 outside them, was 6.87 / 1.51); non-drop lit share **65.8 % -> 55.4 %** (44.6 s -> 58.1 s of authored room-dark); the wire says the same from the bytes, **2.81x -> 4.09x** (drop-bar byte-change median 22.5 against a song median that fell 8.0 -> 5.5). What changed: the groove is ONE plane breathed over BARS plus a SEG16 gradient the fixture animates, and it ends in TWO BARS of darkness; build A's body fell 3.33 -> 0.67 ev/bar with both Watts lines played with the beams OUT (1.76 and 1.41 bars of room-dark); build B's body fell 8.00 -> 1.60 with a 1.17-bar HOLE in the middle of the build; the tape stop's body fell 10.00 -> 0.00 (the keeper black now owns a whole bar before the tick train starts); the final line's bloom arrives out of a 959 ms void and the outro carries a 2.5-bar hole. Every drop records its MOVER CHOICE in its bed cell: **silhouette 0.04 under `prism_rake` / OFF / silhouette / OFF / silhouette / OFF / silhouette**, so no two consecutive drops read the same, and the wire measures the silhouette at dimmer byte 8-10 of 255 with pan moving in 100 % of frames.")
L.append("")
L.append("**v2.2.1 (gate 8, logs/timecode_gate8.json):** the four re-hits pass frames=2 to the shared `rehit` macro - the Pop Off revision made the macro's colour op hold `frames`, which put the +50 ms 14-frame colour_snap on top of a 4-frame re-hit colour (L5 'no two excursions on one dimension' failed on the tree as handed over); with 2 frames the snap is clear of it and the wire is byte-identical to the gated v2.2 (sha 085f4dea83d94ba9). Measured at gate 8 on the real server: LOCKED_HARD at 21.17 s on the first anchor, 1850 of 1921 cues, PANIC at 82 s dark on the next sample and re-locked at 112.16 s; on the wire every drop section's chops + scans out-vote the carrier (chop-time 29-49 %, scan-time 34-59 %, carrier still 26-42 %), no flat statement above y 0.70, the tape-stop train 62 size steps / 58 swaps / 30 gate edges with 0 lit dips.")
L.append("")
L.append("**File:** `docs/shows/inzo_angst.timecode.json` (authority **exclusive**, bed regime A at 0.25 with the movers at 0.10 outside the drops and 0.04 / 0.00 inside them (v2.3), lasers pinned arm on + dim 1.0) · **expanded:** `inzo_angst.timecode.expanded.json` · **grid:** 150.010 BPM constant, 3 beats per bar, bar 1.19992 s, beat 400 ms, sixteenth 100 ms, downbeat0 0.176 s (annex, verbatim) · **source cues:** %d · **expanded events:** %d (lasers %d) · **bar numbering:** 0-based grid bars (t = 0.176 + bar x 1.19992); the annex's landmark table is 1-based (annex bar N = this sheet's bar N-1)." % (
    len(show.source_cues), len(ev), len([e for e in ev if e.track == "lasers"])))
L.append("")
L.append("**The user's direction for this song (normative):** *\"Angst should be very chop and fast scanning heavy on the drops. Generally laser heavy. Generally move the effects a bit lower down in the y range as well so it doesn't hit the ceiling as much.\"* How the sheet answers it: every FLAT statement (beam fans, lines, dot rows) sits at **y 0.55-0.70** of the calibrated band (CH14 8-32, 0 = down); the top of the band is spent only on hero moments and on TALL shapes that need the height for their extent cap (a round shape's cap is y / 1.986: 0.50 at the top, 0.31 at 0.62 - so the blooms and the spun crosses live at the top, the fans and rows live low). Every pattern CHOP is an **8th (200 ms)**: the bench verified the mid-scan CH4/CH5 switch at 1/16 @ 90 BPM = 167 ms and the engine floor is 6 frames = 150 ms, while a 16th at 150 BPM is 100 ms - so chops go on 8ths and \"fast\" is the DENSITY of distinct events across lanes (chop + gate + size + x + yflip + colour), never a sub-floor chop. SCANNING: x stairs / ladders at the measured **0.6 span/beat**, wipe-throughs (one both-ramp: the heads pass THROUGH each other), radar sweeps of the dot rows (the wheel's 8_dots..28_dots, the line class, flat), the `split` of a unison beam row, ONE angle sweep inside the measured smooth band (0.375-1.5 half-turns/s) and the finale's opposed SPIN at 0.15 (the slowest the bench measured smooth), both at the cap.")
L.append("")
L.append("**v2.2 - what the revision changed (logs/gate/revise_angst_report.md; the critique is logs/gate/critic_angst.md):** the brief's one sentence is now the majority voice on the wire. (1) THE LADDER: in every drop ride a bass note is a RUNG of the family (the shape switches and HOLDS to the next note; the next rung replaces it in one switch, or the carrier returns) and EVERY crack is a SNAP held to the next note (drop 2: the fan collapses to TWO POINTS or opens to the WIDE FAN - flat words, no companion; 2b: the dot count; r3: the squares) - where the 150 ms floor refuses the switch the note falls to a gate chop / an x step / a stab; the bloom's LEAD switches the shape where the music has no kit; the reprise has its own ride. On the wire: 1.8 / 1.6 / 3.0 / 3.4 / 2.9 / 3.0 / 1.9 CH4/CH5 switches per second across the seven drop sections (v2.0: 0.8 / 1.2 / 2.3 / 3.4 / 2.5 / 2.2 / 1.5), chop-time 34 / 33 / 49 / 39 / 40 / 46 / 26 %, and the drop out-chops build B (3.0 vs 3.0; drop2_body 3.4). (2) THE SCAN: every ladder is ONE `stairs_rt` gesture (the 17th macro: an x ramp_return in 16 steps of 50.5 ms = two DMX frames, the whiptest's staircase) that starts AT the statement's x and lands back on it - no start jump, no snap back, no seam; the 3-beat sweeps are chains whose legs start on the instant the last ends; scan-time on the wire 34 / 53 / 39 / 47 / 39 / 47 / 54 % of lit frames (v2.0: 12 / 8 / 22 / 15 / 19 / 27 / 5), a sweep in every bar but the kills'. (3) the 123.768 restore re-lights BOTH heads on the frame (the scene is re-based under MIRROR in the kill's own statement; canon opens on the next downbeat); (4) the beat-2 word of r2 / r3 is an L-only size stab, so the un-cross is seen on both heads; (5) the tall carriers of the second halves sit at Y_HI 0.84 (cap 0.42) - and the honest caveat: a tall shape at its cap always tops out a band above the mark (top = 2y), so the blooms and the finale's crosses are the highest pictures in the show; lowering them further means shrinking them (size = y / 1.986) until the bench measures the real flat half-span of the X / the diamond / the circle; (6) drop 1's scan field is the sparse rows (8 / 12 dots + the line class's dashes), 2b's the dense ones (16-28) with radars in both directions; (7) the 92.800 kill is a blackout and every hero authors its own ducked chase; (8) the re-hits are coloured for a beat (a 16-frame colour_snap), the tick train holds tick to tick, the angle sweep LANDS on the plus, the bodies carry L/R colour splits, the canon bars' cracks and rests go to L; (9) the validator prices the chop note at the bench's 90 BPM (150 ms), not in the song's beats.")
L.append("")
L.append("**How the show is built** (as the approved Overthinker v2.2r): a STATEMENT layer (`lasers.state`: symmetry / pattern / colour / size / height / angle or spin) that changes every 2-4 bars in drops, a GESTURE layer (wipes, stairs, radar sweeps, splits, bursts, solos, black stabs, colour snaps, yflip cuts, the angle sweep, the spin; the brief's Angst rate is ~1 per bar) and a TICK layer derived from the transcribed kick / snare / wub onsets of `inzo_angst_timeline.json` (894 onsets, 12-step bars): every onset cluster (+-1/32 = 50 ms) the gesture layer has not already answered gets ONE laser event ON the sound - a bass note SWITCHES THE SHAPE (an 8th, inside its extent class, never the carrier) or moves the aperture (flat carrier UP, tall carrier DOWN from the cap), a crack SNAPS the drop's crack shape (held to the next note) / chops the gate on alternating heads / punches x, a kick alone punches or WALKS the pair >= 0.12. The LEAD walks the pair in x where it carries the rhythm (the groove, build A, drop 1, the bodies). Each tick DECLARES its lane. Rests sit in the music's own gaps as solos; the cross-class shape changes hide in >= 1 beat of dark; the kills are authored as `lit:false` STATES on the keeper instants (the music's own silence) with a >= 1/8 void ending AT each re-hit.")
L.append("")
L.append("**The lanes report's findings, applied:** the tape-stop 'silence' 112.968-116.568 is a full-scale 16th tick train accelerating 100 -> 41 ms into the slam, authored as the pre-slam build it is (a size staircase + x swaps on every tick, gate chops on the 8ths, the triangle ALONE for the speech 114.974-116.123, the collapse on size / x only, the pre-hit flash, the 1/8 void); kick / snare / lead run ~15 ms EARLY against the grid, so every impact and tick sits on the onset, not the slot; slot 10 of 12 is the off-beat, where the black stabs and pickups go.")
L.append("")
L.append("## How to read a row")
L.append("")
L.append("* **t** is the bar line in seconds (0.176 + bar x 1.19992). Off-grid instants inside a bar are written in the cells as `t_s`.")
L.append("* **Statement** = `lasers.state`. 'held' = the previous statement stands. **Ticks** = the note-level layer. **Gestures** = `lasers.gesture` macros (slot = sixteenth inside the bar, 0-11). **laser / all** = expanded events counted in that bar (lasers / every surface); **chops** = CH4/CH5 pattern switches in that bar.")
L.append("* Colours: `c1`/`c2` resolve through the palette named in the statement: cold (blue/cyan), verdant (green/cyan), trench (blue/cyan), blood (red/pink), inferno (yellow/red), night (blue/seg16). COOL in the approaches, HOT at the drops; white appears only as <= 4-frame hits.")
L.append("")
L.append("## Sections and the numbers the laws see")
L.append("")
L.append("| section | kind | bars | laser ev/bar | all ev/bar | laser share | onsets answered (L5) | statements | symmetry modes | gesture instants | chops | laser dark | shape family |")
L.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
for sec in show.sections:
    s = sec_stats(sec)
    L.append("| %s | %s%s | %.2f | %.2f | %.2f | %.0f %% | %s | %d | %s | %d | %d | %.0f %% | %s |" % (
        sec.name, sec.kind, (" r%d" % sec.rank) if sec.rank else "", s["bars"], s["laser"], s["all"], s["share"],
        ("%d / %d (%.0f %%)" % (s["l5"][0], s["l5"][1], 100.0 * s["l5"][0] / s["l5"][1])) if s["l5"][1] else "-",
        s["states"], " -> ".join(s["syms"]) if s["syms"] else "-", s["gest"], s["chops"], s["dark"], ", ".join(s["fams"]) if s["fams"] else "-"))
L.append("")
L.append("**Law verdict (`python -m show.timecode laws`):** %d of %d rows PASS. %s" % (
    sum(1 for r in laws.rows if r.ok), len(laws.rows),
    "Failing: " + "; ".join("%s %s" % (r.law, r.name) for r in laws.rows if not r.ok and r.severity == "error") if any(not r.ok and r.severity == "error" for r in laws.rows) else "No failing rows (the one WARN is L11's no-op list: the voids' `lit 0` inside the keepers' `lit:false`, the re-lights under the impacts' own `lit 1.0`, the sweeps' first frames - all by construction)."))
L.append("")
L.append("**Why each ranked drop is its 8-bar impact PHRASE:** RL-BRIEF's template is written for bars 1-8 and L15's escalation score sums gestures and primitives over a section, so a 16-bar or 29-bar section would out-score a shorter later drop by length alone. Each ranked section is the phrase the template describes (bars 1-8 of the drop); the rest of every drop is metered as `drop_body` under the same L4 / L6 / L7 / L8 / L10 rows.")
L.append("")
L.append("## The three impacts (the DROP TEMPLATE at 150 BPM, 3/4 - bar 1 + beat 1 of bar 2)")
L.append("")
L.append("| rank | impact | void before it | white hit | colour at +100 ms | beat 2 | beat 3 | the off-beat (slot 10) | bar 2 beat 1 | bar-1 laser events | reserved words / family |")
L.append("|---|---|---|---|---|---|---|---|---|---|---|")
L.append("| r1 DROP 1 | 39.773 (bar 33) - the BLOOM, a swell placed by the 16-bar chain | beat 3 of bar 32 (39.363 -> 39.773, a beat + a frame); bed dark as STATE, blackout released 110 ms before the slam | 4 LIT fr, crossed (L/R x 0.75/0.25), size 1.0 on the flat WIDE FAN at y 0.70 - the cross is NOT held | GREEN + the DOTTED-CIRCLE BLOOM at the top (0.50 = the cap) | UN-CROSS from +200 ms (0.40 over one beat); the quiet kicks pump the rings DOWN | the lead flashes CYAN; the wub at 40.501 is the first SHAPE CHOP (dotted_circle -> finer_dotted_circle) | 3-fr black stab | 6 Hz burst, 200 ms, on the sustaining sub | %d | white X, un-cross, the dots-group bloom, colour split (2 beats in 6); family THE DOTTED CIRCLES |" % lb[33])
L.append("| r2 DROP 2 MAIN | 78.171 (bar 65), +48 dB out of the keeper void | KEEPER 76.971 `lit:false` on the void bar + a 2-beat void ending AT the slam; bed dark as state | 4 LIT fr, crossed, size 1.0 on the LOW fan pair (y 0.62) | RED; the X HELD through the whole of beat 1 (the r2 word); the kick at 78.33 swells it to 0.95 | UN-CROSS (0.40 over a beat, BOTH heads lit and seen opening) + the L-only T1 stab (L 0.95 for 150 ms while R holds: the Angst recipe's beat-2 word); the first rung (fan -> dashed_line_fan) | R SOLO + YFLIP CUT (R flips; L is dark) | 3-fr black stab at 10.2; the second rung (-> two_dashed_line_fans) on the last 16th | 6 Hz burst on the snare 79.354 | %d | + the held cross, canon (bars 9-12), the unison beam row's 3-beat sweep + two splits to the walls, the L/R split per 2 beats, the crack's TWO-POINTS / WIDE-FAN snaps; family THE BEAM LADDER |" % lb[65])
L.append("| r3 RESTART | 116.568 (bar 97) - the largest step in the file, out of the tick train | pre-hit flash (white, 2 fr) on the last tick 116.312 -> void 116.365 -> 116.568 (the 1/8 floor: the 41-44 ms ticks inside it are below anything the rig articulates) | 4 LIT fr, crossed, size 1.0 on the flat wide fan at y 0.66 | YELLOW + the X-CROSS at the top (0.50); the X HELD through beat 1; the wub contracts it + a RED stab | UN-CROSS (both heads lit) + the L-only T1 stab (L 0.34 for 150 ms); the first rung (x_cross -> PLUS: a cross that rotates 45 degrees by shape) | R SOLO + RED stab + YFLIP CUT; the second rung (-> thin_plus) | 3-fr black stab; the third rung (-> four_point_star) on the thin plus's return | 6 Hz burst | %d | + the pre-hit flash, three rungs in bar 1, the opposed SPIN hero, the angle sweep, canon + the rotating square, the two-colour fill, the second internal re-entry with its own void, the early re-hit on the hero X; family THE CROSSES |" % lb[97])
L.append("")
L.append("## Bar by bar")
L.append("")
L.append("| bar | t (s) | section | laser / all | chops | STATEMENT | TICKS | GESTURES | BED | WHY |")
L.append("|---|---|---|---|---|---|---|---|---|---|")
for b in range(0, 169):
    row = PLAN.get(str(b), {})
    L.append("| %d | %.3f | %s | %d / %d | %d | %s | %s | %s | %s | %s |" % (
        b, tb(b), row.get("section", ""), lb[b], ab[b], cb[b],
        row.get("statement", ""), row.get("ticks", ""), row.get("gestures", ""), row.get("bed", ""), row.get("why", "")))
L.append("")
L.append("## Keepers (verbatim, within 10 ms)")
L.append("")
L.append("| instant | what | where in the file |")
L.append("|---|---|---|")
L.append("| 76.971 | THE VOID BAR: the lasers go `lit:false` on the keeper instant (the music's own one-bar gap); the 2-beat void ends AT the 78.171 slam | `KEEPER 76.971` |")
L.append("| 92.800 | the drop-2 kill fill (measured, +230 ms off the bar): `lit:false` with the music, the hero X on the wide fan is what the restore reveals at 93.35 | `KEEPER 92.800` |")
L.append("| 105.769 / 106.969 | the one-bar kill doublet (anchor 2): `lit:false` on the kill, the scene re-based in the dark, a 1/8 void, then a coloured RE-HIT exactly one bar later | `KEEPER 105.769`, `KEEPER 106.969` |")
L.append("| 112.968 | THE TAPE-STOP: black on the stop's own bar line; the tick train is authored from 113.752 | `KEEPER 112.968` |")
L.append("| 114.974 / 116.123 | the speech in the gap: the booth triangle ALONE (movers and ceiling stay dark) | `KEEPER 114.974`, `KEEPER 116.123` |")
L.append("| 116.568 | THE RESTART SLAM: white crossed hit on the bar line (annex: on the bar to +2 ms) | `IMPACT - THE RESTART SLAM` |")
L.append("| 122.568 / 123.768 | the reprise's kill doublet: `lit:false` on the kill, a 1/8 void, a RE-HIT (yellow on the new red carrier, at the cap) exactly one bar later | `KEEPER 122.568`, `KEEPER 123.768` |")
L.append("| 132.167 / 133.180 | the two-stage kill (stage 1 at 131.067) -> the EARLY re-entry 187 ms before its bar line: the RE-HIT on the hero X lands WITH the sound, not the grid | `KEEPER 132.167`, `KEEPER 133.180` |")
L.append("| 175.860 | the filter re-open on the final line (the mel-novelty global maximum): the line blooms into the seg16 gradient; movers + ceiling re-open with it | `KEEPER 175.860` |")
L.append("| 191.050 | the button: black on the music's cut (measured 87 ms after the bar) | `THE BUTTON` |")
L.append("")
L.append("## The bed (movers at 0.10, ceiling / triangle at 0.25 HARD)")
L.append("")
L.append("* Every mover level in the builder is written against the 0.25 bed and scaled by 0.4 at the one place a cue is emitted (MOVER_BED = 0.10), so dips and swells keep their proportions; the header's `bed.level` stays 0.25 = the L12 ceiling for all three wash surfaces. A bed `dim` step is a LEVEL that holds, so every rhythm-echo hit is written as a pair (the dip/hit and its `_` return) and nothing parks. The only exceedances are the three ceiling `white_pop` accents at the impacts (strobe-class, <= 0.4 s each).")
L.append("* Movers KEEP MOVING: `pose auto` at every slam, a program per section (ambient_wash -> lazy_ballyhoo -> crossover -> center_bloom -> ping_pong -> scatter_chase -> breakdown_drift -> prism_rake -> down_matrix -> scatter_chase -> line_wave -> ballyhoo -> prism_rake -> scatter_chase -> drop_ride -> center_bloom -> drop_slam -> breakdown_drift -> drift); in the drops they rest at the bed and DIP for a sixteenth on an off-beat 8th every other bar, re-phased every 4 beats (the odd cycle against the 3-beat bar, L7d). The bed is thin on purpose: the lasers keep >= 60 % of every build / drop section's events (L2).")
L.append("* Ceiling rests at 0.10 inside the drops and PULSES to 0.25 for a beat every 4 bars; it carries the filtered snare in the trench (a pulse on every other crack) and breathes out on each monologue sentence's END. Triangle = a 16th on 1 every other bar in the drops, the sub pulse in the groove, THE VOICE in the speech passages (vocal lane, 1 in 4 syllables), and ALONE for the speech inside the tape stop.")
L.append("* Under every laser hero statement (the crossed rings 45-48, the hero X 93.35-94.946, the seg16 river 85-86, the spun crosses 101-102, the early re-entry's X) the ceiling and triangle duck to 0.08-0.10 and the movers to 0.10 x scale as STATE, restored at the hero's last frame. Every void and every kill is all three surfaces dark as state; the room blackout holds release 110 ms before the slams so every white hit is 4 lit frames.")
L.append("")
with open(OUT, "w", encoding="utf-8") as fh:
    fh.write("\n".join(L) + "\n")
print("wrote", OUT, len(L), "lines")
