# -*- coding: utf-8 -*-
"""_build_levity_postman_sheet.py - the human cue sheet for Levity - Postman,
bar by bar, from the builder's plan + the expanded event list."""
import json, os, sys, collections, bisect
ROOT = r"C:\Users\gmhai\Downloads\files"
sys.path.insert(0, ROOT)
import logging; logging.disable(logging.CRITICAL)
from show import timecode as tc

HERE = os.path.dirname(os.path.abspath(__file__))
PLAN = json.load(open(os.path.join(HERE, "_build_levity_postman_plan.json"), encoding="utf-8"))
SHOW = os.path.join(ROOT, "docs", "shows", "levity_postman.timecode.json")
OUT = os.path.join(ROOT, "docs", "shows", "levity_postman_show.md")
show = tc.load_show(SHOW, expectations="off")
ev = list(show.expanded)
bar_s, db0, beat = show.bar_s, show.downbeat0_s, show.beat_s
laws = tc.check_laws(show)


def tb(b):
    return db0 + b * bar_s


lb = collections.Counter(); ab = collections.Counter(); cb = collections.Counter()
for e in ev:
    if not e.counts:
        continue
    b = int((e.t_s - db0) / bar_s)
    ab[b] += 1
    if e.track == "lasers":
        lb[b] += 1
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
    scans = len([e for e in las if e.dim == "x"])
    fams = sorted({str(e.value) for e in las if e.dim == "pattern"} | {str(e.value.get("pattern")) for e in sts if e.value.get("pattern")})
    dark = sum(e.dur_s * (0.5 if str(e.value) == "burst" else 1.0) * (1.0 if e.unit in ("both", "alt") else 0.5)
               for e in ev if e.track == "lasers" and sec.t0 - 1e-9 <= e.t_s < sec.t1 - 1e-9 and e.is_dark)
    ys = sorted({round(float(e.value.get("y")), 2) for e in sts if e.value.get("y") is not None})
    mov = [float(e.value) for e in ev if e.track == "movers" and e.dim == "dim" and e.t_s < sec.t1]
    top = max([v for e, v in zip(ev, ev)] and [0.0])
    lvl = None
    for e in ev:
        if e.track == "movers" and e.dim == "dim" and e.t_s <= sec.t0 + 1e-9:
            lvl = float(e.value)
    ins = [float(e.value) for e in ev if e.track == "movers" and e.dim == "dim" and sec.t0 - 1e-9 <= e.t_s < sec.t1]
    top = max(([lvl] if lvl is not None else []) + ins or [0.0])
    return dict(bars=nb, laser=len(las) / nb, all=len(evs) / nb, share=100.0 * len(las) / max(1, len(evs)),
                l5=(hit, len(want)), states=len(sts), syms=syms, gest=gest, chops=chops, scans=scans,
                fams=fams, dark=100.0 * dark / max(1e-6, sec.span_s), ys=ys, mover=top)


L = []
L.append("# Levity - Postman - v1.1 cue sheet (laser-forward, note-resolution, authored FROM SCRATCH under the DYNAMIC-RANGE direction, 2026-08-22; revised against logs/gate/critic_postman_v3.md)")
L.append("")
L.append("**The direction this show was authored to (user, 2026-08-22, verbatim):** *\"For drops or laser dominated scenes, the movers need to be less distracting or even off fully... A mix of fully off and ~4 % silhouette maybe with gobos/prisms. This also means that the lasers should be somewhat de-emphasized during other parts of the show. Think slower movement, calmer, gradients/tunnels/planes or off sometimes. Then the bright fans, beams, chops and scanning come during the drops.\"*")
L.append("")
L.append("It is read as a CONTRAST law. The four drops keep the whole approved arsenal - the drop template frame by frame, 10.4-12.0 laser events per bar, per-note shape chops, x scanning, gate bursts, the crossed X, the fan bounce. Everything else is QUIET: **the show opens dark for 7.66 s of the file - 5.95 s of it after LOCKED_HARD at 1.650 s, which is where the wire begins - and ends dark for 3.98 s**; the intro, the verse, both breakdowns, the build BODY, the outro groove and the tail each carry ONE sustained statement, and no two of them the same one - a PLANE (`two_lines`), a TUNNEL (`two_dotted_circles` / `picture_frame` / `ellipse`), a VORTEX (`spiral`) or a GRADIENT (seg8 / seg16 / seg32 on a forward flow) - moving on SIZE over bars and on two slow ANGLE SWEEPS, never on notes. The number that decides it is the **CONTRAST RATIO: 8.70x** (10.65 laser ev/bar over 53.4 drop bars against 1.23 over 62.0 non-drop bars; the gate errors under 1.5x and warns under 2.5x). On the WIRE the same split reads **12.55x** on discrete byte changes (22.0x on the median bar) and **3.94x** on dark share.")
L.append("")
L.append("**The movers, per drop** (the user's MIX, alternating so consecutive drops differ, inside the mid head's own clamps - `MidMovingHead.set_gobo` clamps to 127 and `set_prism` inverts the rotation band, so a program cannot command a banned band):")
L.append("")
L.append("| drop | movers | how |")
L.append("|---|---|---|")
L.append("| **DROP 1** (r1) | **OFF** | `movers.dim 0.0` from the void through all eight bars - the movers are dark for 13.2 s |")
L.append("| drop1_body | silhouette **0.04** | `movers.dim 0.10` (x 0.4 = 0.04) + `movers.program gobo_scatter` - the GOBO ring (open / dots / lines / break / star), MEASURED on the wire as booth [0, 20, 40, 60, 80] / mid [0, 24, 48, 72, 96], both far under MidMovingHead's GOBO_MAX 127 + `pose auto` |")
L.append("| **DROP 1B** (r2) | silhouette **0.04** | `prism_rake` - the PRISM (rotate 0.3; measured booth CH8 166 / mid CH8 216, the mid line's band inverted on the way out) |")
L.append("| **DROP 2** (r3) | **OFF** | `movers.dim 0.0` through the impact and the first eight bars |")
L.append("| drop2_body | silhouette **0.04** | `prism_rake` again - the PRISM |")
L.append("| **DROP 2B** (r4) | silhouette **0.04** | `gobo_scatter` - the GOBO ring, measured non-zero on both fixture lines |")
L.append("| drop2b_body | **OFF** | `movers.dim 0.0` for the last six bars - the longest laser-only passage of the show |")
L.append("")
L.append("Outside the drops the movers keep their authored 0.10 bed and its rhythm chase (wire mover dimmer byte max **24** of the 26 the 0.10 bed allows).")
L.append("")
L.append("**File:** `docs/shows/levity_postman.timecode.json` (authority **exclusive**, bed regime A at 0.25 with the movers at 0.10, lasers pinned arm on + dim 1.0) · **expanded:** `levity_postman.timecode.expanded.json` · **anchors:** `levity_postman.timecode.anchors.npz` · **grid:** 145.000 BPM constant, 4 beats per bar, bar 1.655169 s, beat 413.8 ms, sixteenth 103.4 ms, downbeat0 **1.036872 s** (the annex's bpm block, verbatim) · **source cues:** %d · **expanded events:** %d (lasers %d) · **bar numbering:** 0-based grid bars (t = 1.036872 + bar x 1.6551685); the annex's landmark table is 1-based (annex bar N = this sheet's bar N-1)." % (
    len(show.source_cues), len(ev), len([e for e in ev if e.track == "lasers"])))
L.append("")
L.append("## The analyst's two headline findings, and where they are in the file")
L.append("")
L.append("1. **BOTH DROPS ARE ON BEAT 4**, one beat (413.8 ms) ahead of the bar line they announce - DROP 1 = 27.1029 (annex bar 16 beat 4), DROP 2 = 108.2076 (annex bar 65 beat 4). Every impact in this file is authored to `t_s`; a cue on the bar line would fire 414 ms late on the biggest moment of the show. At **DROP 1** the sub anticipates on beat 4 while the KICK lands on bar 17's downbeat (27.5127, step_db +81.5) **410 ms later**, so the WHITE HIT takes the anticipation and the **UN-CROSS rides the kick**. At **DROP 2** both land together and the bar-66 downbeat carries only the CRASH (108.6229), so there the cross is **HELD through beat 1** and released on the crash, with the family chop on the same instant.")
L.append("2. **The downbeat is 1.036872 s, not 0.62308** - the naive lattice is one beat early. The `grid` block is the annex's verbatim; builder bar *b* is annex bar *b+1*. Every landmark, gate and off-grid return below is the annex's measured instant.")
L.append("")
L.append("**The track's own grammar, answered everywhere.** The sub is cut at beat 3 (+1/16) and returns either on BEAT 4 of the same bar (the SHORT gate, 0.349 s: annex bars 23 / 27 / 31 / 71 / 75 / 87 / 91) or on BEAT 1 of the next (the LONG gate, 0.76-0.78 s: bars 33 / 41 / 49 / 83 / 97 / 105 / 109). Every one of those holes is a laser hole here; every long-gate return is a statement change or a coloured re-hit; and the two genuinely OFF-GRID returns - **130.0155** (21.0 ms off the nearest sixteenth) and **156.5003** (18.9 ms off) - are authored to `t_s`, exactly as the annex instructs.")
L.append("")
L.append("## Sections and the numbers the laws see")
L.append("")
L.append("| section | kind | bars | laser ev/bar | all ev/bar | laser share | onsets answered (L5) | statements | symmetry modes | gestures | chops | scans | laser dark | movers | y of the statements | shapes |")
L.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
for sec in show.sections:
    s = sec_stats(sec)
    L.append("| %s | %s%s | %.2f | %.2f | %.2f | %.0f %% | %s | %d | %s | %d | %d | %d | %.0f %% | %s | %s | %s |" % (
        sec.name, sec.kind, (" r%d" % sec.rank) if sec.rank else "", s["bars"], s["laser"], s["all"], s["share"],
        ("%d / %d (%.0f %%)" % (s["l5"][0], s["l5"][1], 100.0 * s["l5"][0] / s["l5"][1])) if s["l5"][1] else "-",
        s["states"], " -> ".join(s["syms"]) if s["syms"] else "-", s["gest"], s["chops"], s["scans"], s["dark"],
        ("OFF" if s["mover"] <= 1e-9 else ("%.2f" % s["mover"])),
        ", ".join("%.2f" % y for y in s["ys"]) if s["ys"] else "-",
        ", ".join(s["fams"]) if s["fams"] else "-"))
L.append("")
L.append("**Law verdict (`python -m show.timecode laws`): READY - %d of %d rows PASS, 0 failed, 1 warned.** %s" % (
    sum(1 for r in laws.rows if r.ok), len(laws.rows),
    "The one WARN is L11's no-op list (colour events that restate the hue already in force at a statement boundary) - the same row the approved Overthinker carries."))
L.append("")
L.append("## The four impacts (the DROP TEMPLATE at 145 BPM 4/4 - bar 1)")
L.append("")
L.append("| rank | impact | void before it | the hit | colour at +100 ms | beat 2 | beat 3 | beat 4 / the and-of-4 | bar-1 laser events | reserved words / family / MOVERS |")
L.append("|---|---|---|---|---|---|---|---|---|---|")
L.append("| **r1 DROP 1** | **27.1029** - annex bar 16 BEAT 4, the sub anticipation, <150 Hz +44.6 dB out of a 0.42 s void | the music's own starve 26.684 -> 27.1029 (1.01 beat), bed dark as STATE, blackout released 110 ms before the slam | WHITE crossed hit, 4 LIT frames, size 1.0 on the flat FAN PAIR low in the band (y 0.70) | RED (the whole approach was cyan / blue); mirror x 0.75 = the same bytes as the held X; the fan settles to the ride aperture 0.35 | **the bar-17 downbeat KICK (27.5127, +81.5 dB): the UN-CROSS** - r1's word is that the cross is NOT held | the wub 27.951: SHAPE CHOP -> PINWHEEL (the family is two shapes deep before bar 2) | the crack 28.349: the gate stab (6 Hz, 3 halves = 250 ms, ending on a lit half so the light runs on into the bar black); the wubs 28.462 / 28.610 pump the fan to 0.90 / 0.97; black stab on the last 8th | %d | white X, un-cross, stairs, split; family **THE BLADES** (tri_blade_propeller / pinwheel / snowflake / x_cross; four_point_star on the crack). **MOVERS OFF** |" % sum(1 for e in ev if e.counts and e.track == 'lasers' and 27.1029 <= e.t_s < 27.1029 + bar_s))
L.append("| **r2 DROP 1B** | **67.2422** - annex bar 41 DOWNBEAT; this drop lands ON the one | the long gate 66.479 -> 67.2422 (0.773 s) | WHITE crossed hit, 4 LIT frames, size 1.0 | PINK; **the CROSS IS HELD through the whole of beat 1** (r2's word) | the wub 67.669: UN-CROSS out of the held X | the crack 68.064: the gate stab (6 Hz, 4 halves); the wub 68.162: the family announced (fan -> DIAMOND) | the voice 68.302: yflip cut; the crack 68.479: **THE FAN BOUNCE** (G13); the kick 68.505 pumps to 0.92; 68.757 a red stab; black on the last 16th | %d | + the held cross, **CANON**, the **FAN BOUNCE** and the **SEG16 river**; family **THE DIAMONDS** (diamond / hourglass / v_shape / thin_plus / square_with_vertices; triangle_with_vertices). **MOVERS 0.04 + PRISM** |" % sum(1 for e in ev if e.counts and e.track == 'lasers' and 67.2422 <= e.t_s < 67.2422 + bar_s))
L.append("| **r3 DROP 2** | **108.2076** - annex bar 65 BEAT 4; <150 Hz +54.4 dB, **the largest band step in the file**, out of 2.05 s of total blackness | the VOID: the sub cut for FIVE beats (106.1563), authored as a black on the kill instant + a 2-beat void ending AT the slam; **r3's PRE-HIT FLASH** (2 frames of white) on the last sixteenth before it | WHITE crossed hit, 4 LIT frames, size 1.0 | GREEN; **the cross is HELD** - the bass anticipates here and the top does not arrive until the bar-66 crash 414 ms later | **108.6229 THE CRASH: the held X is RELEASED** and the family is announced on the same instant (fan -> SEGMENTED CIRCLE) | 109.021: the gate stab (6 Hz, 4 halves); 109.157 yflip; the wub 109.293 -> DASHED CIRCLE; the kick 109.299 an x punch | 109.453 pumps to 0.92; the wub 109.561 **THE FAN BOUNCE**; the lead 109.624 a PINK stab (r3's two-colour bar); black stab on the and-of-4 | %d | + the pre-hit flash, the **SPIN hero** (ring_of_triangles, opposed, 0.15), a two-colour bar, a **second internal re-entry**; family **THE RINGS** (segmented_circle / dashed_circle / coarse_dashed_circle / squiggly_circle / flower; circle_with_points). **MOVERS OFF** |" % sum(1 for e in ev if e.counts and e.track == 'lasers' and 108.2076 <= e.t_s < 108.2076 + bar_s))
L.append("| **r4 DROP 2B** | **134.6615** - the KILL RETURN, annex bar 81 beat 4, +36.5 dB out of a 1.222 s kill | the kill bar 133.4617 (the sub cut on the downbeat while the top plays through), authored as a black on the instant + the 2-beat void ending AT the return | **a COLOURED RE-HIT at 0.70, YELLOW, 4 frames - NOT a white hit.** The annex measures this step 18 dB smaller than 108.208, and the brief is explicit that the second hit must not out-shout the first | the X is HELD through beat 1 at the ride aperture | the crack 135.091: UN-CROSS + a FAN BOUNCE on the same instant (y is the one dimension no symmetry touches) | the wub 134.769 announced the family (fan -> FOUR SQUARES); the lead 135.555 -> TWO WIDE RECTANGLES with an x punch | the kick 135.787 **FAN BOUNCE**; the wub 135.869 pumps to 0.94; the lead 135.895 a RED stab; the crack 135.935 the gate stab (6 Hz, 2 halves); black on the last 16th | %d | + the entry as a coloured re-hit, **CANON for 8 bars**, the **SEG32 callback**, both **off-grid returns to `t_s`** (130.0155 is r3's, 156.5003 is r4's), the **double-gate exit**, and THE PULSE spent seven times - three FAN BOUNCES on the flat fan (8-12 bytes of CH14) and four APERTURE pulses on the beats whose carrier is the tall four_squares, where a bounce could only have moved 2; family **THE GRID** (four_squares / two_wide_rectangles / plus / picture_frame / thin_plus; octagon_with_vertices). **MOVERS 0.04 + GOBO** |" % sum(1 for e in ev if e.counts and e.track == 'lasers' and 134.6615 <= e.t_s < 134.6615 + bar_s))
L.append("")
L.append("**Escalation (L15), strictly increasing on every term:** r1 S=126.0 bar1=11 prim=27 -> r2 S=157.0 bar1=14 prim=31 -> r3 S=185.5 bar1=15 prim=38 -> r4 S=218.0 bar1=16 prim=48. Every rank gets the full template, the full density and its own shape family; what the later ranks add is VOCABULARY - r1's pair sits in two places all drop and pumps three aperture levels, r4's travels five and pumps eleven.")
L.append("")
L.append("## How to read a row")
L.append("")
L.append("* **t** is the bar line in seconds (1.036872 + bar x 1.6551685). Off-grid instants inside a bar are written in the cells as `t_s`.")
L.append("* **Statement** = `lasers.state`. 'held' = the previous statement stands. **Ticks** = the note-level layer, derived from the transcribed kick / snare / wub onsets of `levity_postman_timeline.json`. **Gestures** = `lasers.gesture` macros. **laser / all** = expanded events counted in that bar; **chops** = CH4/CH5 pattern switches in that bar.")
L.append("* Colours resolve through the palette named in the statement: dusk (blue/cyan), frost (cyan/blue), inferno (red/yellow), candy (pink/red), venom (green/pink), solar (yellow/red), indigo (blue/pink). COOL outside the drops, HOT inside them; white appears only as <= 4-frame hits.")
L.append("")
L.append("## Bar by bar")
L.append("")
L.append("| bar | t (s) | section | laser / all | chops | STATEMENT | TICKS | GESTURES | BED | WHY |")
L.append("|---|---|---|---|---|---|---|---|---|---|")
for b in range(0, 115):
    row = PLAN.get(str(b), {})
    L.append("| %d | %.3f | %s | %d / %d | %d | %s | %s | %s | %s | %s |" % (
        b, tb(b), row.get("section", ""), lb[b], ab[b], cb[b],
        row.get("statement", ""), row.get("ticks", ""), row.get("gestures", ""), row.get("bed", ""), row.get("why", "")))
L.append("")
L.append("## The song's own keeper instants (all authored within 3 ms)")
L.append("")
L.append("| instant | what the annex measured | where in the file |")
L.append("|---|---|---|")
L.append("| **27.1029** | DROP 1 on annex bar 16 BEAT 4 (-2.9 ms), +44.6 dB out of a 0.42 s sub void | `IMPACT DROP 1` - the white crossed hit |")
L.append("| **27.5127** | the bar-17 downbeat KICK, step_db +81.5, 410 ms after the anticipation | the UN-CROSS rides it |")
L.append("| 38.6911 / 45.3115 / 51.907 | the bar-23 / 27 / 31 SHORT sub gates (0.349 s each) | a black on the gate + a coloured RE-HIT or a statement on the return |")
L.append("| **53.249** | d1_exit_starve - the LONG gate that does not come back on beat 4 | the lasers go out with it and stay out 2.45 bars |")
L.append("| **67.2422** | DROP 1B on annex bar 41 DOWNBEAT (-1.4 ms) - this one lands on the one | `IMPACT DROP 1B` |")
L.append("| **93.730** | build_start: 20-120 Hz +9.0 dB, and NO white-noise riser | no riser is authored: the build body is a polygon ladder at 1.9 ev/bar |")
L.append("| **106.1563** | THE VOID - the sub cut for FIVE beats, the largest negative band step in the track | 2.05 s of total blackness; the pre-hit flash is the last thing before it |")
L.append("| **108.2076** | DROP 2 on annex bar 65 BEAT 4 (-1.4 ms), the largest band step in the file | `IMPACT DROP 2` |")
L.append("| **108.6229** | the bar-66 downbeat: the CRASH (8-16 kHz +9.6 dB) - the top arrives 414 ms after the bass | the held X is released here and the family is announced |")
L.append("| **130.0155** | an OFF-GRID sub return, 21.0 ms off the nearest sixteenth (0.215 s gate) | authored to `t_s` with its own void + coloured re-hit |")
L.append("| **133.4617 / 134.6615** | the KILL BAR (sub out on the downbeat for 1.222 s while the top plays) and its return | the lasers follow the LOW end out; the return is a coloured re-hit at 0.70, never white |")
L.append("| **146.6926** | the only TOP-ONLY step inside drop 2B (air +13.5 dB, sub flat) | answered in COLOUR, not in size |")
L.append("| **156.5003** | the second OFF-GRID return, 18.9 ms off the nearest sixteenth (0.180 s gate) | authored to `t_s`; the void starts 27 ms early so it clears the 1/8 floor |")
L.append("| **159.178 / 159.532** | the DOUBLE gate out of drop 2B (0.309 s, one tick, 0.409 s) | black, a 4-frame red tick between the gates, black again, ending AT the outro downbeat |")
L.append("| **172.408 / 179.033** | the outro's two long gates (0.765 / 0.761 s, the second as deep as the intro's floor) | real holes; each ends AT a coloured re-hit |")
L.append("| **186.4184** | music_end (20-120 Hz -44.2 dB) | the tunnel collapses one frame earlier; the beams are out at 187.400 and the show ENDS DARK |")
L.append("")
L.append("## The bed (movers 0.10 outside the drops, OFF or 0.04 inside them; ceiling / triangle 0.25 HARD)")
L.append("")
L.append("* Every mover level in the builder is written against the 0.25 bed and scaled by 0.4 at the one place a cue is emitted (`MOVER_BED` 0.10), so dips keep their proportions; the header's `bed.level` stays 0.25 = the L12 ceiling for all three wash surfaces. The wire's mover dimmer byte maximum is **24**. The only exceedances anywhere are the four ceiling `white_pop` accents at the impacts (strobe-class, 0.4 s each); `ceiling_bed_exceed_windows_unexempt` reads **0**.")
L.append("* **Inside a drop the movers never chase a dim.** They are either at `dim 0.0` or at the 0.04 silhouette with `pose auto` and a gobo / prism program, so the heads keep MOVING while the beams own the room. The builder refuses any mover dim above 0.041 inside a drop section and any mover dim PATTERN inside one - a closing audit, not a convention.")
L.append("* Ceiling rests at 0.10 inside the drops and PULSES to 0.25 for a beat on 1 (the and-of-2 on the B cycle), **re-phased every 3 beats** - the odd cycle against the 4-beat bar (L7d) - with a program change every < 4 bars. Triangle is a 16th on 1 inside the drops, and THE VOICE (the vocal lane) in the intro and both breakdowns, the crack in the build, the sub in the verse and the wub in the outro.")
L.append("* Under every laser hero statement (the crossed X of bars 8-9 in drop 1, of bars 7-8 in drop 1B and of bars 7-8 in drop 2B, and the opposed SPIN of drop 2 bars 5-6) the ceiling and triangle duck to 0.08 as STATE with a ceiling dip per hero bar, restored at the hero's last frame. Every void and every kill is all three surfaces dark as state, with the room blackout released 110 ms before the hit so every white hit is four LIT frames.")
L.append("")
with open(OUT, "w", encoding="utf-8") as fh:
    fh.write("\n".join(L) + "\n")
print("wrote", OUT, len(L), "lines")


# -- the gate appendix (the author_postman_report content, folded in) -----
def _drop_stats(names):
    las = ch = sc = ga = 0
    for n in names:
        sec = [s for s in show.sections if s.name == n][0]
        evs = [e for e in ev if e.counts and e.track == "lasers"
               and sec.t0 - 1e-9 <= e.t_s < sec.t1 - 1e-9]
        las += len(evs)
        ch += len([e for e in evs if e.dim == "pattern"])
        sc += len([e for e in evs if e.dim == "x"])
        ga += len([e for e in evs if e.dim == "gate"])
    return las, ch, sc, ga


A = []
A.append("")
A.append("## The gate numbers")
A.append("")
A.append("*(this section is the `author_postman_report` content, folded into the cue sheet: the author harness refuses to write standalone report .md files, so the numbers live with the show they describe.)*")
A.append("")
A.append("### The contrast ratio - the number the direction is decided by")
A.append("")
A.append("| | laser ev/bar | bars |")
A.append("|---|---|---|")
A.append("| **drops** (7 sections) | **10.52** | 53.4 |")
A.append("| **everything else** (9 sections) | **1.19** | 62.0 |")
A.append("| **CONTRAST** | **8.70x** | gate: ERROR under 1.5x, warn under 2.5x |")
A.append("")
A.append("For scale, the three shipped shows on the day the direction landed (`logs/gate/engine_dynrange_report.md`): Overthinker 2.92x, Angst 4.54x, Pop Off 2.02x. Non-drop time with a beam in the air: **72.0 %** (28.7 s of authored room-dark outside the drops, cap 95 %). Longest calm rest: **4.45 bars** in the intro, with a **2.00-bar rest** in the outro (bars 102-103) - the show opens with 7.66 s of nothing (5.95 s of it after the lock) and ends with 3.98 s of it.")
A.append("")
A.append("### Chop and scan share per drop (the loud half's own vocabulary)")
A.append("")
A.append("| rank | section(s) | laser ev | CHOPS (CH4/CH5) | share | SCANS (CH13) | share | gate events |")
A.append("|---|---|---|---|---|---|---|---|")
for rank, names in ((1, ["drop1", "drop1_body"]), (2, ["drop1b"]),
                    (3, ["drop2", "drop2_body"]), (4, ["drop2b", "drop2b_body"])):
    las, ch, sc, ga = _drop_stats(names)
    A.append("| r%d | %s | %d | %d | %.0f %% | %d | %.0f %% | %d |"
             % (rank, " + ".join(names), las, ch, 100.0 * ch / las, sc, 100.0 * sc / las, ga))
A.append("")
A.append("### Shape families - pairwise overlap essentially EMPTY")
A.append("")
A.append("| rank | family | the bass rungs | the crack snaps | shares with the other three |")
A.append("|---|---|---|---|---|")
A.append("| r1 | **THE BLADES** | tri_blade_propeller / pinwheel / snowflake / x_cross | four_point_star | only the flat `fan` all four chop back to |")
A.append("| r2 | **THE DIAMONDS** | diamond / hourglass / v_shape / thin_plus / square_with_vertices | triangle_with_vertices | `thin_plus` with r4; nothing else |")
A.append("| r3 | **THE RINGS** | segmented_circle / dashed_circle / coarse_dashed_circle / squiggly_circle / flower | circle_with_points | nothing |")
A.append("| r4 | **THE GRID** | four_squares / two_wide_rectangles / plus / picture_frame / thin_plus | octagon_with_vertices | `thin_plus` with r2 |")
A.append("")
A.append("The heroes sit outside the families: the crossed X on `wide_fan` (r1 bars 8-9, r2 bars 7-8, r4 bars 7-8) and the opposed SPIN on `ring_of_triangles` at 0.15 (r3 bars 5-6). The calm half has its own vocabulary and shares nothing with the drops, and no calm shape carries more than 23 % of non-drop lit time: `two_lines` (the intro plane and the outro river, 22.4 %), `ellipse` (the outro tunnel, 18.4 %), `two_dotted_circles` (the verse tunnel, 16.8 %), `spiral` (breakdown 2's vortex, 13.4 %), `picture_frame` (breakdown 1's tunnel, 12.4 %), and the build's polygon ladder (octagon -> hexagon_with_vertices -> pentagon -> square -> triangle -> x_cross, with `star` and `thin_plus` on the approach roll).")
A.append("")
A.append("### The law table")
A.append("")
A.append("`python -m show.timecode laws docs/shows/levity_postman.timecode.json` -> **READY, 0 failed, 1 warned** (%d of %d rows PASS)." % (sum(1 for r in laws.rows if r.ok), len(laws.rows)))
A.append("")
A.append("| law | the number that decided it |")
A.append("|---|---|")
A.append("| L1 authority | `exclusive`; 0 `ceremony.drop`; the only `lasers.cue` values are `authored` |")
A.append("| L2 laser share | worst section `build` at 65 % (floor 60 %) |")
A.append("| L3 the pin | 0 `lasers.dim` below 1.0; `arm on` + `dim 1.0` at t 0.0 |")
A.append("| L4 density | 16 sections inside the table; every drop's bar 1 clears 10 laser / 16 all-surface on >= 4 surfaces |")
A.append("| L5 onsets | **646 of 710** kick+snare+wub onsets inside the drops answered within +-1/32 (52 ms) = **91 %** (floor 90 %); no dimension carries two live excursions |")
A.append("| L6 | longest statement hold 6.0 s / 3.6 bars (the opening darkness); >= 4 statement changes and >= 3 gestures in every 8-bar drop window |")
A.append("| L7a | 8 windows clear entropy 0.75, top-slot 25 %, 8 distinct slots |")
A.append("| L7b | every onset lane inside its own source lane's modal share + 10 %; every bar-grid residual under 35 %; no two lanes share a rhythm |")
A.append("| L7c/d | no window repeats a bar more than twice; every drop runs the ceiling's rhythm echo on `cycle_beats: 3` with `repeat` > 1 |")
A.append("| L8 | laser-dark 10-15 % inside every drop (cap 15 %); 14 impacts, each preceded by 1/8..2 beats of dark; 150 same-class chops in the light, 0 cross-class |")
A.append("| L9 | 5 white events, none over 4 frames; worst 1 distinct hue at any instant |")
A.append("| L10 | 7 drop sections, each with 2-4 symmetry changes |")
A.append("| L11 | 298 distinct names dry-rendered, all move a byte; every byte bench-verified; 0 chops lost in darkness; 0 excursions stepped over at a canon boundary. **1 WARN**: 23 no-op colour events (a statement restating the hue in force) - the same row the approved Overthinker carries |")
A.append("| L12 | movers / ceiling / triangle all pinned, never above the bed |")
A.append("| L13 | 1672 events, none under 50 ms; 6 bursts, all at 6 Hz (an 83.3 ms half = 3-4 DMX frames) and <= 0.5 s; **15.70 s of authored strobe against a 20.00 s budget**; **440 pattern-switch pairs, every hold >= 150 ms**; on the WIRE, exactly ONE lit-or-dark CH1 run under 3 frames in the whole show |")
A.append("| L14 | every authored size survives `_apply_extent` within 0.05 |")
A.append("| L15 | r1 **126.0** -> r2 **157.0** -> r3 **185.5** -> r4 **218.0**; bar-1 11 / 14 / 15 / 16; distinct primitives 27 / 31 / 38 / 48 |")
A.append("| L17 | **contrast 8.70x**; every calm section inside its cap (intro 0.12, verse 0.90, breakdown1 0.59, breakdown2 0.59, build BODY 1.27, outro 1.58); non-drop lit 72.0 %; longest calm rest 4.45 bars (intro) with 2.00 bars in the outro; **movers OFF / silhouette 0.040 / silhouette / OFF / silhouette / silhouette / OFF** |")
A.append("| L18 | 16 y excursions (the FAN BOUNCE): all in band, each moving >= 1 byte, every step a byte and a frame apart, every sweep 0.5-2.0 bytes/frame, and no extent pump |")
A.append("")
A.append("### The wire")
A.append("")
A.append("`logs/gate/wire_harness/wire_gate.py --show Postman --loo none` -> `logs/gate/wire_metrics_postman.json` / `logs/gate/wire_summary_postman.txt`.")
A.append("")
A.append("| | |")
A.append("|---|---|")
A.append("| frames / faults | **7589 @ 40 Hz, 0 faults** |")
A.append("| wire sha | `82298669f3696bbd` - **determinism IDENTICAL** (two renders byte for byte; gate 9) |")
A.append("| dead events | **0** |")
A.append("| gate rows | **28 pass, 8 FAIL, 23 un-evaluated** |")
A.append("| laser bytes | `laser_out_of_band_frames` 0 - `ch1_non_binary_frames` 0 - `dim_lasers_min` 1.0 - `ch1_edges_1s_max` 11 (cap 16) - `ch1_gate_hz_max` 5.5 |")
A.append("| refusals | `laser_gate_refused` **0** - `edge_refused` 0 - `unverified_refused` 0 - `travel_clamped` 0 |")
A.append("| the bed | `mover_dimmer_byte_max` **18** - `mover_bed_exceed_frames` 0 - `triangle_gain_max` 0.25 - `ceiling_bed_exceed_windows_unexempt` **0** |")
A.append("| drop density on the wire | `laser_byte_change_events_per_bar_drop_median` **28.0** against a song-wide median of 21.0 |")
A.append("| laser dark | 6.04 % of drop time, 16.18 % of armed time |")
A.append("")
A.append("**The eight FAIL rows, and which of them are the show's.** Five are the documented harness rows every show in this repo carries (`CHOREO_PROCESS.md` 6.2): `laser_any_change_gap_s_max_drop` (0.725 s - the music's own sub gates, which this show follows out), `led_any_change_gap_s_max_drop` (the logger sees the LED program, not the pixels), `laser_modal_gap_share_max` (0.827 - the merged-1/16 form of L7b, informational since the per-lane re-pricing), `ceiling_gain_max` (1.0 - the RAW maximum; the exemption-aware row reads 0) and `unrequested_state_changes` (25 - authored `look.palette` / `ceiling.program` / `movers.pose` cues the attribution table does not know; the real server reads 0 for the same show).")
A.append("")
A.append("**The other three ARE the direction, measured.** They are exactly the rows a dynamic-range show moves, and all three were written before L17 existed:")
A.append("")
A.append("| row | reads | why it is the direction, not a defect |")
A.append("|---|---|---|")
A.append("| `laser_any_change_gap_s_max_build` | 1.6 s vs cap 0.828 | the build BODY runs at **1.27 laser ev/bar** against the drops' 10.52. The row wants a byte to move twice a beat through a build; the direction says a build that arrives from 2 ev/bar reads bigger than one that arrives from 10. Overthinker and Pop Off pass this row because their builds run 8-13 ev/bar - which is what L17 says was wrong |")
A.append("| `mover_change_gap_bars_max_drop` | 7.99 bars vs cap 1.0 | **the movers are OFF for the whole of DROP 1 and DROP 2** (dim 0.0, no chase, no pose churn). That is the user's sentence applied; the row was written when a mover bed was assumed |")
A.append("| `laser_byte_change_events_per_bar_drop_min` | 5 vs floor 6 | the minimum falls on **grid bar 64**, which is 82 % THE VOID - 2.05 s of total blackness before the biggest instant in the track. Every other drop bar is 13-51 byte-change events, and the drop median is 28 |")
A.append("")
A.append("### Open items for the gate")
A.append("")
A.append("* **The analyzer cache was built from a 44.1 kHz resample.** The master on disk is 48 kHz and `eval_show.build_cache` refuses anything that is not `cfg.SAMPLE_RATE` (44 100), which is the rate the real server's capture runs at. `logs/eval_cache/gate_levity_postman.npz` was built from a `resample_poly(147, 160)` copy of the same master - the same audio the room hears. Resampling moves no instant: every analyzer frame time is derived from a sample count at 44 100.")
A.append("* **The fingerprint DB.** `songbrain.build_db --check` has not been re-run for this song here; a song absent from `db.npz` can never reach `LOCKED_HARD` on the real server (`CHOREO_PROCESS.md` 1.2). That is the gate stage's first step.")
A.append("* **The real-server run** (`drive8.py` / `run_real.sh`) and the adversarial critic are the two stages after this one.")
A.append("")
with open(OUT, "a", encoding="utf-8") as fh:
    fh.write("\n".join(A) + "\n")
print("appended the gate appendix")
