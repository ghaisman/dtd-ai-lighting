# -*- coding: utf-8 -*-
"""gen_sheet.py - the human cue sheet, bar by bar, from the plan + the expanded list."""
import json, os, sys, collections, bisect
ROOT = r"C:\Users\gmhai\Downloads\files"
sys.path.insert(0, ROOT)
import logging; logging.disable(logging.CRITICAL)
from show import timecode as tc

HERE = os.path.dirname(os.path.abspath(__file__))
PLAN = json.load(open(os.path.join(HERE, "_build_inzo_overthinker_plan.json"), encoding="utf-8"))
SHOW = os.path.join(ROOT, "docs", "shows", "inzo_overthinker.timecode.json")
OUT = os.path.join(ROOT, "docs", "shows", "inzo_overthinker_show.md")
show = tc.load_show(SHOW, expectations="off")
ev = list(show.expanded)
bar_s, db0, beat = show.bar_s, show.downbeat0_s, show.beat_s
laws = tc.check_laws(show)

def tb(b):
    return db0 + b * bar_s

# per-bar counts
lb = collections.Counter(); ab = collections.Counter(); gb = collections.Counter()
for e in ev:
    if not e.counts:
        continue
    b = int((e.t_s - db0) / bar_s)
    ab[b] += 1
    if e.track == "lasers":
        lb[b] += 1
        if e.source == "gesture":
            gb[b] += 1
# L5 per drop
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
    return dict(bars=nb, laser=len(las) / nb, all=len(evs) / nb, share=100.0 * len(las) / max(1, len(evs)),
                l5=(hit, len(want)), states=len(sts), syms=syms, gest=gest)

L = []
L.append("# INZO - Overthinker · v2.4 cue sheet (laser-forward, note-resolution; fitted to the measured fixture; gate 7; y lowered; DYNAMIC RANGE 2026-08-22)")
L.append("")
L.append("**File:** `docs/shows/inzo_overthinker.timecode.json` (authority **exclusive**, bed regime A at 0.25, lasers pinned arm on + dim 1.0) · **expanded:** `inzo_overthinker.timecode.expanded.json` · **grid:** 90.000 BPM constant, bar 2.6666 s, beat16 166.7 ms, downbeat0 +0.0013 s (annex, verbatim) · **source cues:** %d · **expanded events:** %d (lasers %d)" % (
    len(show.source_cues), len(ev), len([e for e in ev if e.track == "lasers"])))
L.append("")
L.append("This sheet is written **bar by bar**: every bar is a row with what the lasers STATE, which lanes TICK, which GESTURES fire, what the BED does, and WHY. "
         "The tick layer inside the drop rides is derived from the transcribed kick / snare / wub onsets (`inzo_overthinker_timeline.json`, normative): every onset cluster (+-1/32) the gesture layer has not already answered gets ONE laser event placed ON the bass note (or the cluster's latest member) - a bass note moves the aperture (the stab level is the note's own loudness) or SWITCHES THE SHAPE (a pattern chop to one of the drop's wub shapes - the bench-verified T7 primitive, alternating, never the carrier, always inside the statement's extent class, never faster than 1/16), a crack without a bass note chops the gate for 3 frames on alternating heads, punches the pair, or SNAPS a vertex polygon (an uneven cycle, so no lane is a clock), a kick alone punches the pair >= 0.15 (19 bytes) off the statement in force. Each tick DECLARES the lane it answers (`onsets`), so L7b prices it against the music's own histogram. Rests sit in the music's own gaps; same-class shape swaps happen in the light (the verified chop), the cross-class ones (fan <-> line) hide in the longest gaps.")
L.append("")
L.append("**What the measured fixture changed (v2.2):** the CH14 band is 12 steps (115-127, 0 = up), so every flyover, sheet lift and descent of v2.1 is gone - X wipes and stairs at the measured 0.6 span/beat, size pumps, shape swaps, solos and yflip cuts carry that motion, and every statement sits at ONE height (the top of the band). The measured extent rule caps any ROTATED or spinning statement hard, so there is no angle sweep anywhere and the one spinning statement (the DROP 2 propeller scissor) is authored at `worst_dev_size_cap(1.0, 1.0)` = 0.50 with its stabs going DOWN - L14 reads 0. The wheel's 85 verified shapes are the palette: ring / spiral / clock under the Watts passages, polygons tightening in build 1, picture frame and arches in build 2, and a distinct chop family per drop (THE TEETH, THE ANGLES, STARS & BLADES, THE CIRCLES) that CARRIES two bars of every drop. seg16 / seg32 carry the gradients, the gate floor is the measured 3 frames. CH16 draw (write-on) is still refused and not authored.")
L.append("")
L.append("**v2.3 (ot_ylower, the user's room note on v2.2r - 'move the effects a bit lower down in the y range so it doesn't hit the ceiling as much'):** the band was re-calibrated to CH14 8-32 (25 steps, 0 = DOWN; it was 115-127 inverted when v2.2 was written), and the FLAT statements - the beam fans, the dashed fans, the lines, the shapes with no height of their own, which are what reached the ceiling at the top - now sit LOWER: the drop ride carriers at **y 0.70** (CH14 25) at the ride aperture **0.35** (the flat cap at that height, so every family chop over them still inherits a size under the cap and NO companion size stab was needed - drop2b sits at L4's 12/bar cap), the builds / grooves / the 1B tail / the exit at **y 0.60** (CH14 22), the flat HERO bars (the crossed X on the wide fan in 31-32 and 74-75, the two-plane gradient hero 40-41, the gradient fans 82-83) at **y 0.85** (CH14 28, aperture 0.41). Every TALL shape - the ellipse blooms, the polygons of build 1, the frame / arches / two_lines of build 2, the saw wheels / rings / stars / circles that CARRY the drops, the propeller scissor, the ring / spiral / clock of the Watts passages - stays at **y 1.0** (CH14 32), where its extent cap (size <= y / 1.986, the conservative flat half-span until the extent step is redone) is 0.50: a tall shape lowered shrinks, and the blooms are not shrunk. The slam bars (bar 1 of every drop: the white X at 1.0, the +100 ms colour snap, the bar-1 family chops) stay at the top as well - they are the hero moments and their chops need the 0.50 cap. 28 statements moved; the other 697 cues and all 1459 other expanded events are byte-identical to v2.2r; on the wire only CH14 and the CH8 of the lowered carriers differ (`logs/gate/ot_ylower_report.md`). Lit frames at the top of the band: 97 % -> 57 %.")
L.append("")
L.append("**Gate 7 (the chop check):** every CH4/CH5 pattern switch on a unit HOLDS at least a 16th (the bench's `chop_min_note`, 1/16 at 90 BPM rounded down to 6 whole frames = 150 ms): a chop's start, its return and a statement's pattern change are each a switch, so the 125 ms polygon snaps, the chops shortened to the next size instant and the back-to-back chops of v2.2r became 167 ms holds or fell back to an aperture stab / gate chop / x punch (84 cues re-priced, 725 cues as before). The validator's L13 row `pattern switches no faster than the bench's chop note` prices it; on the wire the shortest hold is 6 frames and no switch crosses an extent class while rotated. A ride stab never releases onto a spinning or round-capped statement (the 186.639 pickup before the propeller scissor is an x punch now).")
L.append("")
L.append("**The revision (revise_ot_v22, against `logs/gate/critic_ot_v22.md`):** (P0-1) the wipe-through and the un-cross are ONE `both` x ramp each - under MIRROR the engine sends L to house right and R to house left, so the heads pass THROUGH each other on the wire (sign(L-R) flips inside every wipe, no head pinned at the scan-field edge) and the un-cross opens L 0.75 -> 0.35 / R 0.25 -> 0.65 with no bounce and no jump (the statement leaves CROSSED for MIRROR x 0.75 at the +100 ms colour snap, byte-identical to the X); a per-unit x op is now a load error outside `unison` (`split` is the unison macro). (P0-2) the engine's extent rule keys on rotation only, so the SHOW treats every ROUND shape (ellipse, saw wheel, star, polygons, arches, x_cross, the clock ...) as if spinning: `size <= worst_dev_size_cap(y, 1.0)` = 0.50 at the top of the band. The white hits land on the flat WIDE FAN at size 1.0 and the ELLIPSE BLOOM follows at +100 ms at the cap; every ride carrier (flat or round) sits at 0.50, the bass pumps a flat carrier UP to 0.97 and a round one DOWN to 0.26, so every chop inherits a size under the cap; the polygons / frame / arches of the builds sit at 0.50 with the kicks pumping them down. (P1-1) R draws every asymmetric shape at CH10 0 (an explicit room angle on R: under mirror the engine's complement is 127 = 180 deg). (P1-2) the family is the CARRIER for two bars of every drop (saw wheels 28-29, stars 72-73, segmented circles 77-78; the rings 34-37) and the fan is the accent it chops back to. (P1-3) every void ends AT the slam (no lit frame before the white), the exit ladder HOLDS 0.44 / 0.40 / 0.32 / 0.28 to a black on the last 8th, the 200.069 wub is answered before the freeze. (P1-4) DROP 2 bars 72-73 carry the L green / R pink split per 2 beats.")
L.append("")
L.append("**v2.4 (recho_ot, the user's DYNAMIC RANGE direction, 2026-08-22):** *\"For drops or laser dominated scenes, the movers need to be less distracting or even off fully... A mix of fully off and ~4 % silhouette maybe with gobos/prisms. This also means that the lasers should be somewhat de-emphasized during other parts of the show. Think slower movement, calmer, gradients/tunnels/planes or off sometimes. Then the bright fans, beams, chops and scanning come during the drops.\"* Read as a CONTRAST law: **the drops are untouched** - every laser cue inside all four is byte-identical to v2.3 except drop 1's fill bar, which gains the fan bounce - and the QUIET was rewritten. Five onset FOLLOWER lanes (three wub->size, two kick/lead->size) are gone; the calm sections now carry ONE sustained statement, a size breath over BARS (CH8 is the one continuous channel; the measured y ladder forbids the same breath on CH14), and REAL DARKNESS. Body rates: **build1 13.00 -> 2.00** laser ev/bar, **build2 8.33 -> 2.55** (both were louder than the drops they announce, at 9.75 and 11.13), sub_groove 2.25 -> 1.37, return 2.50 -> 1.37, breakdown 1.00 -> 0.56, the tail unchanged at 0.12 (P2-3: v2.4's sheet printed 'tail 0.12 -> 0.24', which was never true - the tail carried one counted event in both versions). Four authored RESTS: sub_groove bars 13-14 (**2.00 bars**), build1 21.87-23 (**1.13**), build2 bar 64 (**1.25**), the tail's opening 245.33-255.99 (**4.00**, a `lasers.state {lit:false}` so the ambient cap of 0.5 ev/bar still holds). The **APPROACH** - the last two bars of every build, exempt by `TIMECODE_BUILD_APPROACH_BARS` - keeps every tick lane it had, so the acceleration is the last two bars and nothing before. **CONTRAST RATIO 2.92x -> 5.86x** on the file (10.56 drop ev/bar against 1.80 non-drop; P2-3: v2.4's sheet printed 5.28x, which was an arithmetic slip - `laws` printed 5.86x on the same file and the expanded file recomputes 5.92x on its own boundary rounding) and **2.23x -> 2.88x** on the wire (byte-change events per bar, drop median 49 against a song-wide median of 17, was 22); non-drop lit **78.2 % -> 64.0 %**, laser-dark share of the armed show **17.4 % -> 26.9 %**.")
L.append("")
L.append("**v2.5 (revise_ot_v3, against `logs/gate/critic_ot_v3.md`, 2026-08-22) - THE CALM IS NOT A STILL PHOTOGRAPH.** The critic passed the contrast law and the drop-integrity check and then measured the other half of the same sentence: **48.2 s - 46 % of every LIT frame outside the drops - held not one authored byte for two seconds or more** (watts_intro 99 %, tail 100 %, breakdown 86 %, outro_speech 70 %), every `seg16`/`seg32` gradient frame in the show was INSIDE a drop, and the four atmosphere sections drew the same picture on both heads at the same galvo position on 99.5-100 % of their frames. The fix had to be free, because **L4's per-section table caps a `speech` / `intro` / `ambient` section at 0.50 LASER EVENTS PER BAR and a `breakdown` at 1.00** - stricter than L17's calm cap and than the direction's own \"<= 1 in speech/ambient\". watts_intro may carry five events over ten bars and two of them are the bar-0 arm and dim pins; the tail may carry four and the rest, the return and the ending are three of them. So: **ONE LONG ENVELOPE per passage** (RL-BRIEF 5.1 prices a sweep as one event, so a `lasers.step` size excursion carries an arbitrarily long authored ramp for a single count) - the intro gets **20.4 seconds** of it (rise across the whole first lit window, hold through the 9.2 s rest, fall across the second, so the rings are biggest as they go dark), the breakdown 8.45 s, the outro 10.55 s whose PEAK lands on the last sentence pause at 242.16, the tail 10.55 s whose peak IS the 263.994 crest; **the SEG-16 gradient** on the statement (a colour bank and a CH3 flow are state keys - free); and **a MIRRORED PAIR** in every calm passage (intro rings L 0.35 / R 0.65, breakdown planes 0.42/0.58, outro clocks 0.42/0.58, tail plane 0.38/0.62) - a symmetry is free too. The show now ENDS on the shape the direction names: the three circles (ring -> spiral -> clock) resolve into **`two_lines`** on the +21 dB swell. Measured on the wire: longest LIT hold **intro 11.5 -> 0.35 s, breakdown 8.0 -> 0.35 s, outro 7.5 -> 0.40 s, tail 10.7 -> 1.12 s**; frozen share of all non-drop lit time **46 % -> 10 %** (and the 10 % is `sub_groove` and `return`, the two the critic named as the model); segment/flow frames in the four atmosphere sections **0 -> 922 / 638 / 850 / 858**; both-units-within-2-bytes **100 -> 1 %, 99.5 -> 14 %, 100 -> 0 %, 100 -> 0 %**. The FAN BOUNCE reaches every drop (r1 x3, r2 x1, r3 x2, r4 x2, each on a transcribed onset so the ride deletes the tick it replaces); the FLOWER carries drop2b bars 81-82 so the finale is not five bars of one fan (fan-family share of drop2b **64 % -> 56 %**, bars 81/82 now flower 72 % / 50 %); and drop1's third bounce no longer climbs out from behind a gate. **CONTRAST RATIO 5.73x** on the file (10.50 drop ev/bar against 1.83 non-drop), 3.51x on wire byte-change events per bar (down from 5.05x, and necessarily so: the fix for FROZEN is continuous slow movement, which costs bytes and not events), **1.50x on lit share**, laser-dark share of the armed show **26.9 %** - all unchanged from v2.4 except the byte-change form.")
L.append("")
L.append("**The movers in the drops (v2.4) - a MIX, chosen so consecutive drops differ, and recorded here:**")
L.append("")
L.append("| drop | rank | movers | level | gobo / prism (MEASURED on the wire) | how it is authored | heads moving |")
L.append("|---|---|---|---|---|---|---|")
L.append("| drop1 | r1 | **OFF** | `dim 0.0` (byte 0) | - | `crossover` + `pose auto` still run behind a dark dimmer | 99.5 % of frames |")
L.append("| drop1b | r2 | **SILHOUETTE** | 0.04 (byte 10 of 255) | **PRISM only** - gobo byte **0** on every head on every frame | `scatter_chase` (a per-head SCATTER; its gobo is `open` - see below) to bar 38, then `prism_rake` for the canon half, both under a dimmer re-scaled so the whole authored chase peaks at 0.04 | 100 % of frames |")
L.append("| drop2 | r3 | **OFF** | `dim 0.0` (byte 0) | - | `down_matrix` + `pose auto` behind a dark dimmer - the biggest slam of the show lands with the wash gone | 100 % |")
L.append("| drop2b | r4 | **SILHOUETTE** | 0.04 (byte 10) | **PRISM only** - gobo byte **0** on every head on every frame | `prism_rake` (`set_prism(True, rotate=0.3)` on every front head) to bar 80, then `scatter_chase` - the mirror of r2 | 100 % of frames |")
L.append("")
L.append("Gobo and prism are not per-channel authorable from a show file - the laser track owns CH-level authoring and the movers own `program` / `pose` / `dim` - so the choice is which PROGRAM runs. **P1-1 (`logs/gate/critic_ot_v3.md`), and it is a correction to what v2.4's sheet said here:** the mover GOBO byte reads **0 on all 12 heads on all 10484 frames**. `scatter_chase` dispatches to `MoverPrograms.g_scatter`, which hard-codes `h.set_gobo(\"open\")` on both lines; the `_GOBO_RING` walk lives only in `g_chase_deck` (reachable from `_render_arc`, which stands down under exclusive authority) and `g_gobo_morph` (reachable only from `gesture_demo`, the bench path). **No show under `authority: exclusive` can currently put a non-open gobo on the wire** - an engine gap, filed against the mover-programs owner in `logs/gate/revise_ot_v3_report.md`. The silhouette passes are therefore PRISM-only and the two halves of each silhouette drop differ by MOTION and prism, not by gobo. The PRISM half is measured and correct: booth CH-PRISM **166** = `int(128 + 0.3*127)`, mid **216** = `int(255 - 0.3*127)` (the inverted mid band), **0 banned-band frames** on any head - mid gobo max 0 (<= 127), mid colour max 120 (<= 139), prism never in the dead 1..99 window.")
L.append("")
L.append("**The FAN BOUNCE (G13), the user's experiment - where it is deployed at v2.5, and what the wire says:**")
L.append("")
L.append("| where | cue | statement | CH14 travel | climb | verdict |")
L.append("|---|---|---|---|---|---|")
L.append("| build1 bar 24 - a build's last bars | `fan_bounce_x4` `to` 0.10 `beats` 0.5 `steps` 5 | the PLANE (`line`, flat, angle 0, y 0.60) | snap **22 -> 10** = **12 bytes**, one frame | 10 -> 22 in **11-12 frames = 1.00-1.09 bytes/frame**, 5 distinct holds (2.2-2.4 frames/step), then flat 15-18 frames to the next beat | **it reads** |")
L.append("| drop1 bar 33 - the fill, a drop ride pulse | `fan_bounce` x3 on beats 1-2-3, `to` 0.20 | the WIDE FAN (flat, y 0.70, ride aperture 0.35) | snap **25 -> 13** = **12 bytes** | 13 -> 25 in **11 frames = 1.09 bytes/frame**, 5 holds | **it reads** |")
L.append("| drop1b bar 41 - the last hero bar (r2) | `fan_bounce` x1 on the downbeat kick, `to` 0.35 | the two-plane SHEET (`line`, flat, y 0.85) | snap **28 -> 16** = 12 bytes | 12 frames, 1.13 B/frame | ONE, not two: a second here lifts r2 to 159.0 and leaves r3 inside 0.4 % of the L15 1.15x rung |")
L.append("| drop2 bar 74 - the hero bar's back half (r3) | `fan_bounce` x2 on the snares at slots 11.12 and 13.75, `to` 0.35 | the CROSSED X on the WIDE FAN (flat, y 0.85) | snap **28 -> 16** = 12 bytes | 12 frames, 1.13 B/frame | y is room space under EVERY symmetry (there is no `sym_pair_y`), so the crossed hero keeps its X while the beat goes vertical |")
L.append("| drop2b bar 83 - the last full bar of the last drop (r4) | `fan_bounce` x2 on beats 1 and 3, `to` 0.35 | the gradient FANS (flat, y 0.85) | snap **28 -> 16** = 12 bytes | 12 frames, 1.13 B/frame | two, not four: drop2b sits AT L4's 12.00 laser/bar cap and its ride refuses to shed another tick without opening a hole |")
L.append("")
L.append("12 bytes is HALF the 24-byte CH14 band, and the ladder's smooth rung starts at 1.0 bytes/frame - so the bounce is only subtle if it is authored small. The engine report's 3-byte 'pulse' variant (`to` 0.45, beats 0.125) would be marginal here; at half the band it is the clearest vertical accent the fixture has. On a FLAT statement `extent_apply` returns the shape untouched, so CH8 does not move with it (L18's extent row passes on both); on a tall or rotated carrier the aperture would pump by the cap ratio, which is why neither bounce is authored over one.")
L.append("")
L.append("## How to read a row")
L.append("")
L.append("* **t** is the bar line in seconds (0.0013 + bar x 2.6665948). Off-grid instants inside a bar are written in the cells as `t_s`.")
L.append("* **Statement** = `lasers.state` (symmetry mode / pattern / colour / size / height / angle or spin). 'held' = the previous statement stands.")
L.append("* **Ticks** = the note-level layer. **Gestures** = `lasers.gesture` macros (b16 = sixteenth inside the bar). **laser / all** = expanded events counted in that bar (lasers / every surface).")
L.append("* Colours: `c1`/`c2` resolve through the palette named in the statement: watts (cyan/blue), frost (blue/cyan), bloodmoon (red/pink), candy (pink/red), venom (green/pink), inferno (red/yellow). COOL in the approaches, HOT at the drops: the build ends blue/white and the slam's snap is the arrival of colour. White appears only as <= 4-frame hits.")
L.append("")
L.append("## Sections and the numbers the laws see")
L.append("")
L.append("| section | kind | bars | laser ev/bar | all ev/bar | laser share | onsets answered (L5) | statements | symmetry changes | gesture instants |")
L.append("|---|---|---|---|---|---|---|---|---|---|")
for sec in show.sections:
    s = sec_stats(sec)
    L.append("| %s | %s%s | %.2f | %.2f | %.2f | %.0f %% | %s | %d | %s | %d |" % (
        sec.name, sec.kind, (" r%d" % sec.rank) if sec.rank else "", s["bars"], s["laser"], s["all"], s["share"],
        ("%d / %d (%.0f %%)" % (s["l5"][0], s["l5"][1], 100.0 * s["l5"][0] / s["l5"][1])) if s["l5"][1] else "-",
        s["states"], " -> ".join(s["syms"]) if s["syms"] else "-", s["gest"]))
L.append("")
L.append("**Law verdict (`python -m show.timecode laws`):** %d of %d rows PASS. %s" % (
    sum(1 for r in laws.rows if r.ok), len(laws.rows),
    "Failing: " + "; ".join("%s %s" % (r.law, r.name) for r in laws.rows if not r.ok and r.severity == "error") if any(not r.ok and r.severity == "error" for r in laws.rows) else "No failing rows."))
L.append("")
L.append("L7b passes: the derived ticks declare their source lane (`onsets`), so each lane is priced against the kick/snare/wub histogram it answers; the build-1 roll flicker (line <-> dashed_line) is authored on the snare roll's own accelerating onsets; the residual bar-grid lanes (gestures, statements) keep their modal gap under 35 %.")
L.append("")
L.append("## The four impacts (the DROP TEMPLATE, frame by frame)")
L.append("")
L.append("| rank | impact | void before it | white hit | colour at +100 ms | beat 2 | beat 3 (snare) | beat 4 | and-of-4 | bar-1 laser events | reserved words |")
L.append("|---|---|---|---|---|---|---|---|---|---|---|")
L.append("| r1 DROP 1 | 69.333 (bar 26) | beats 3-4 of bar 25 (1.32 s); bed dark as STATE, room hold released 110 ms before the slam | 4 LIT fr, a real X (scene crossed fans, L/R x 95/32), size 1.0 - cross NOT held | RED (the approach was cyan/blue/white) | un-cross from +270 ms (0.65 beat), then STAIRS 0.06 -> 0.46 on the kick at 5.15 | 8 Hz x 375 ms; the first SHAPE CHOP (fan -> saw_wheel) on the wub at 10.1 | YFLIP CUT on the kick (T6, verified) | 3-fr black on the snare | %d | white X, un-cross, stairs, burst, shape chop, yflip cut, black; family THE TEETH |" % lb[26])
L.append("| r2 DROP 1B | 90.668 (bar 34) | beat 4 of bar 33 (0.66 s); bed dark as state | 4 LIT fr, crossed, HELD THE WHOLE BAR on the ELLIPSE BLOOM (two rings) | PINK | the rings PUMP on the X (kick ticks - S5) | 8 Hz stab on the X | RED colour stab (4 fr) - no geometry disturbs the X | black on the kick 13.3; UN-CROSS begins on the pickup snare | %d | + the ellipse at the slam, held cross, canon x4 bars, shape hold (x crosses), split flip, two-plane sheet + seg-16 gradient; family THE ANGLES |" % lb[34])
L.append("| r3 DROP 2 | 181.335 (bar 68) | 180.585 -> 181.325 lasers (bed dark as state), 181.013 room black on the lowpass gate (0.22 s) | 4 LIT fr, crossed, HELD | GREEN (out of a blue/white build) | UN-CROSS (1 beat) -> mirror on beat 3 | L SOLO / R SOLO alternation on the wub pair (bar 68 has no snare); SHAPE CHOP fan -> star at 9.4 | YFLIP CUT on the wub 12.2 | black on the wub 14.1 | %d | + PRE-HIT FLASH 180.45, solo alternation, the PROPELLER scissor at the extent cap, pink ride, wide-fan X on the dark downbeat; family STARS & BLADES |" % lb[68])
L.append("| r4 DROP 2B | **202.728** (the SOUND, 65 ms behind bar 76) | 202.20 -> 202.727 (the music's own last gap); pickup pop on the ceiling at 202.501 | 4 LIT fr, crossed, on the ELLIPSE BLOOM | RED (the callback) | UN-CROSS on the syncopated snare 4.6 + the FIRST 8 Hz stab + a HEXAGON snap under it; SHAPE CHOP ellipse -> segmented_circle on the first wub | CANON from the second syncopated snare 8.8 + the SECOND 8 Hz stab + yellow stab | YFLIP CUT on the snare 13.05, flipped back by the black | black on the ghost kick 14.3 | %d | + hit on the dragged onset, canon from bar 1, two real bursts, seg-32 callback, reverse stairs, the FOUR-STAB EXIT; family THE CIRCLES (4 shapes + 2 polygons) |" % lb[76])
L.append("")
L.append("## Bar by bar")
L.append("")
L.append("| bar | t (s) | section | laser / all | STATEMENT | TICKS | GESTURES | BED | WHY |")
L.append("|---|---|---|---|---|---|---|---|---|")
for b in range(0, 101):
    row = PLAN.get(str(b), {})
    L.append("| %d | %.3f | %s | %d / %d | %s | %s | %s | %s | %s |" % (
        b, tb(b), row.get("section", ""), lb[b], ab[b],
        row.get("statement", ""), row.get("ticks", ""), row.get("gestures", ""), row.get("bed", ""), row.get("why", "")))
L.append("")
L.append("## Keepers (verbatim, within 10 ms)")
L.append("")
L.append("| instant | what | where in the file |")
L.append("|---|---|---|")
L.append("| 179.850 | the beams narrow for the last spoken line (size 0.24, blue); movers 0.12 / ceiling 0.08 / triangle 0 | `KEEPER 179.850` cues |")
L.append("| 181.013 | the room goes black on the 0.32 s lowpass gate (`room.hold blackout`, 0.30 s); the lasers are already out from 180.585 | `KEEPER 181.013` |")
L.append("| 181.335 | DROP 2 white crossed hit, on the sound | `IMPACT DROP 2` |")
L.append("| 202.501 | the pickup 16th - a ceiling white pop while the beams are out | `KEEPER 202.501` |")
L.append("| 202.728 | DROP 2B - the dragged slam, white crossed hit authored to the onset, not bar 76 | `KEEPER 202.728` |")
L.append("| 128.001 | after 13.3 s of laser silence one cyan line draws in over 2 beats (the shape kept; CH16 write-on is still refused so the aperture draws it) | bar 48 |")
L.append("| 227.950 | the music falls away under the voice - the lasers fall with it (dark until bar 88) | `KEEPER 227.950` |")
L.append("")
L.append("## The bed (movers / ceiling / triangle at 0.25 HARD)")
L.append("")
L.append("* Every bed dim lane has `hit <= 0.25`; the only exceedances on the wire are the four ceiling `white_pop` accents at the impacts and the 202.501 pickup (strobe-class, each window <= 0.6 s). Mover dimmer byte max on the wire: 63 / 64. A bed `dim` step is a LEVEL that holds until the next step, so every rhythm-echo hit is written as a pair (the dip/hit and its `_` return) and nothing parks on its excursion.")
L.append("* Movers KEEP MOVING: `pose auto` at every slam (the build's `focus` freeze is released on the impact), a program per section (ambient_wash -> lazy_ballyhoo -> crossover -> ping_pong -> scatter_chase -> line_wave -> breakdown_drift -> phrase_fan -> prism_rake -> down_matrix -> center_bloom -> ballyhoo -> prism_rake -> drift); in the drops they rest at 0.25 and DIP to 0.06 for a sixteenth on an off-beat 8th, re-phased every 3 beats (the odd cycle against the bar). On the wire: pan/tilt moving in 100 % of frames of every drop bar.")
L.append("* Ceiling rests at 0.10 inside the drops and PULSES to 0.25 for a beat (the rhythm echo is visible), the LED program changes every <= 4 bars; it swells on the five real sentence pauses in the intro and the breakdown. Triangle = the half-time heartbeat in drops, the sub pulse in grooves, and THE VOICE in the speech passages (vocal lane, 1 in 4).")
L.append("* Under every laser hero statement (the crossed X in bars 31-32 and 74-75, the propeller scissor in 70-71, the gradient carriers in 40-41 and 82-83) the ceiling and triangle duck to 0.08 and the movers to 0.10 as STATE, restored at the hero's last frame (wire: 100 % of hero frames <= 0.10 on all three). Every void is all three surfaces dark as state; the room hold releases 110 ms before the slam so the white hit is 4 lit frames.")
L.append("")
with open(OUT, "w", encoding="utf-8") as fh:
    fh.write("\n".join(L) + "\n")
print("wrote", OUT, len(L), "lines")
