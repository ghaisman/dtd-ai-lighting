# -*- coding: utf-8 -*-
"""_build_levity_pop_off_sheet.py - the human cue sheet for GRiZ x Levity - Pop Off, bar by bar, from the builder's plan + the expanded list."""
import json, os, sys, collections, bisect
ROOT = r"C:\Users\gmhai\Downloads\files"
sys.path.insert(0, ROOT)
import logging; logging.disable(logging.CRITICAL)
from show import timecode as tc

HERE = os.path.dirname(os.path.abspath(__file__))
PLAN = json.load(open(os.path.join(HERE, "_build_levity_pop_off_plan.json"), encoding="utf-8"))
SHOW = os.path.join(ROOT, "docs", "shows", "levity_pop_off.timecode.json")
OUT = os.path.join(ROOT, "docs", "shows", "levity_pop_off_show.md")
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
    ys = sorted({round(float(e.value.get("y")), 2) for e in sts if e.value.get("y") is not None})
    return dict(bars=nb, laser=len(las) / nb, all=len(evs) / nb, share=100.0 * len(las) / max(1, len(evs)),
                l5=(hit, len(want)), states=len(sts), syms=syms, gest=gest, chops=chops, fams=fams, dark=100.0 * dark / max(1e-6, sec.span_s), ys=ys)


L = []
L.append("# GRiZ x Levity - Pop Off · v1.1.2 cue sheet (laser-forward, note-resolution, from scratch; revised against logs/gate/critic_popoff.md on 2026-08-21; gate 8 2026-08-21)")
L.append("")
L.append("**v1.1.1 (gate 8, logs/timecode_gate8.json):** two mechanical fixes in the builder, measured on the wire - a tall rung's companion size stab now HOLDS at the cap for the whole rung (v1.1 released it while the tall shape was still on screen; the fixture capped every frame, but L14 on the wire read 5 states / 70 unit-frames with the authored size up to 0.35 over the rendered one), and under CANON the ride prices the right unit's 211 ms replay (a tall rung ends CANON_S before the next statement; a tall / spin statement's start is a size instant CANON_S earlier) - 14 cues differ from v1.1 (5 companion envelopes, 2 rungs -> stabs, 2 rung holds shortened, 1 stab -> x punch, 4 x punches flip sign); L14 on every wire frame reads 0 states over 0.05 (max 0.0039); laws READY; L5 744 / 804 (93 %); L15 205 -> 253 -> 299.5 -> 354.5; wire sha 89c6b3ff62f9f91f. Its one open item - through the degraded room chain the first two anchors did not confirm and the show armed on 13.559 at 16.0 s, after the hookA slam (clean audio: 5.7 s) - is the gate-8 blocker, RESOLVED in v1.1.2 above.")
L.append("")
L.append("**v1.1.2 (gate 8 BLOCKER resolved, 2026-08-21):** the hard-lock anchors gain a ROOM LADDER and nothing else - no cue moved, and the expanded event list is byte-identical to v1.1.1 (md5 `467c672183348a638c294b7efbb81c8e`), as are all 47 law rows. (The RENDERED wire is not quite byte-identical: the clean render confirms 13 anchors where it confirmed 9, and their nudges move the grid clock by up to one 40 Hz frame - sha `8fb69118152d1656` against `89c6b3ff62f9f91f`, with 7845 frames, 0 faults, 0 refusals, L14 0 states over 0.05 and L11 dead 0 all unchanged.) v1.1.1 armed a degraded room (the gate-4/5 chain: five RBJ biquads + pink noise at 25 dB SNR) at 16.0 s, 2.5 s AFTER the hookA slam, because its only two early anchors miss their confirm bar in a room and a missed anchor holds the pre-lock chain for SIG_POST_S + TIMECODE_RESEED_WINDOW_S = 4.0 s. The ladder is the five earliest instants that answer at all through a room chain - 7.6423 / 8.4898 / 9.3344 / 10.1907 / 13.1483, each a verified `lead` lane onset promoted additively to a fingerprint landmark in the annex (marked `[Added 2026-08-21 for room lock]`) - and riser_start 11.8835 is retired as an anchor (0.43-0.59 against a 0.620 bar on four independent room realisations). Anchor 0 (5.1129) is untouched: it is the CLEAN seed and clean audio still arms at ~5.7 s. The table below is the measurement.")
L.append("")
L.append("### The hard lock, measured")
L.append("")
L.append("`confirm_n` 1, `tol_ms` 60. The **confirm bar** is the anchor's own precomputed rival + `TIMECODE_CONFIRM_MARGIN` 0.06, clamped into [0.62, 0.90] (`AnchorMatcher.floor_for`). `clean` and `room` are the score the engine's own `confirm()` computes against the analyzer's published band stream; the four room columns are the gate's `room_popoff_full.wav` and three independent re-realisations of the same chain (different pink-noise seeds; the fourth at 22 dB SNR instead of 25). Instrument: `logs/gate/gate8_harness/anchor_room_bench.py`.")
L.append("")
L.append("| # | t (s) | what it is | rival -> bar | clean | room: gate / s2 / s3 / s4 |")
L.append("|---|---|---|---|---|---|")
L.append("| 0 | **5.1129** | `intro_stage2` (annex landmark, bar 4 +5 ms) - **the clean seed** | 0.774 -> 0.835 | **0.902** | 0.209 / 0.225 / 0.221 / 0.088 - misses in every room |")
L.append("| 1 | **7.6423** | intro stab, bar 5 beat 3 (`lead` onset, 3/3, HIGH) - the ladder's first rung | 0.562 -> 0.622 | 0.966 | **0.628** / **0.623** / 0.459 / 0.554 |")
L.append("| 2 | **8.4898** | intro stab, bar 6 (`lead` onset, 3/3, HIGH; the loudest stab of the intro) | 0.491 -> 0.620 | 0.975 | **0.651** / **0.686** / 0.457 / 0.572 |")
L.append("| 3 | **9.3344** | intro stab, bar 6 beat 3 (`lead` onset, 3/3, HIGH) | 0.447 -> 0.620 | 0.984 | **0.700** / **0.742** / **0.747** / **0.745** |")
L.append("| 4 | **10.1907** | intro stab, bar 7 (`lead` onset, 2/3, MED) | 0.558 -> 0.620 | 0.989 | **0.723** / **0.752** / **0.624** / **0.809** |")
L.append("| 5 | **13.1483** | void-1 stab, 410 ms before the slam (`lead` onset, 2/3, MED) | 0.612 -> 0.672 | 0.982 | **0.908** / **0.884** / **0.861** / **0.881** |")
L.append("| 6 | **13.5587** | DROP 1 - the first sub in the track | 0.538 -> 0.620 | 0.986 | **0.965** / **0.966** / **0.961** / **0.952** |")
L.append("| 7-12 | 43.1556 / 84.5441 / 152.15 / 160.7748 / 162.291 / 188.49 | the annex's later fingerprints, unchanged | - | - | - |")
L.append("")
L.append("**Why the ladder is five rungs deep and not one.** Two clocks decide a room arm. (a) The CONFIRM: anchor 0 misses in a room, and a miss holds the chain until `a.t + SIG_POST_S + 3.5 = 9.11 s`, so the first rung that clears its bar arms the show at ~9.1 s. (b) The RE-SEED: the songlock's own position estimate is not always inside `tol_ms` - measured at +15 ms on one real-server boot and **+229 ms** on another - and a belief that far out makes EVERY confirm miss, because when the position runs ahead the anchor's evidence has not even reached the band ring at the instant the confirm is first askable. The only correction is the re-seed, and it cannot answer before the anchor's own `t + 4.0 s`. So a bad-position boot is bounded by the EARLIEST room-capable instant in the file, not by the strongest one - which is why 7.6423 and 8.4898 sit in front of 9.3344. Measured on the real server with the ladder starting at 9.3344: 9.93 / 9.89 on the two good-position boots and **13.21** on the +229 ms one; with the two extra rungs in front, the same bad boot is answered by 8.4898's re-seed at 12.49 instead.")
L.append("")
L.append("**File:** `docs/shows/levity_pop_off.timecode.json` (authority **exclusive**, bed regime A at 0.25 with the movers at 0.10, lasers pinned arm on + dim 1.0) · **expanded:** `levity_pop_off.timecode.expanded.json` · **anchors:** `levity_pop_off.timecode.anchors.npz` · **grid:** 142.000 BPM constant, 4 beats per bar, bar 1.69014 s, beat 422.5 ms, sixteenth 105.6 ms, downbeat0 0.0374 s (the annex's bpm block, verbatim; the track is exactly 116 bars) · **source cues:** %d · **expanded events:** %d (lasers %d) · **bar numbering:** 0-based grid bars (t = 0.0374 + bar x 1.69014); the annex's landmark table is 1-based (annex bar N = this sheet's bar N-1)." % (
    len(show.source_cues), len(ev), len([e for e in ev if e.track == "lasers"])))
L.append("")
L.append("**The user's direction (normative, given on Angst and applied here):** *\"very chop and fast scanning heavy on the drops. Generally laser heavy. Generally move the effects a bit lower down in the y range as well so it doesn't hit the ceiling as much.\"* How the sheet answers it: every FLAT statement (beam fans, lines, dot rows) sits at **y 0.55-0.70** of the calibrated band (CH14 8-32, 0 = down): the slam fans slam at size 1.0 LOW (y 0.70, flat = no cap), the ride carriers sit at y 0.70 at the aperture 0.35 (the cap at that height, so every chop to a tall shape inherits a safe size with no companion stab), the builds / the break / the lines / the exits at y 0.62, the intro and the kill at 0.55; the top 15 % is spent only on hero bars (the crossed X on the wide fan, the crossed dot rows, the seg16 river, the seg32 X - all at y 0.85 at the aperture 0.41) and on TALL shapes that need the height for their cap (cap = y / 1.986 until the extent step is redone: the double-arch bloom, the wide rectangle / two-rectangle stack, the arch, the dotted circle, the spun arch and the spun circle-with-points, the breakdown's dashed circle - all at y 1.0 at 0.50). CHOPS: the bench verified the mid-scan CH4/CH5 switch at 1/16 @ 90 BPM = 167 ms and the engine floor is 6 frames = 150 ms; a 16th at 142 BPM is 105.6 ms, so every pattern chop is an **8th (211 ms)** or a **CHOP CHAIN** (each shape held to the next bass note = one switch: per-note shape switching on the 1/8 bass of the reprise and of drop 3's bass island), and 'fast' is the DENSITY of distinct events across lanes (chop + gate + size + x + yflip + colour: 10-15 laser events per bar in the drops, 30 wire byte-change events per bar median). SCANNING: x stairs / ladders at the measured **0.6 span/beat** (one beat from 0.08 to 0.68 on the rolls, the snare-16th ladders of bars 88-89, the lead-8th ladders of hook A and the starve, the lead-arpeggio ladder of drop 3), wipe-throughs (one both-ramp: the heads pass THROUGH each other), the unison dot-row RADAR sweeps of drop 2 (the row flies house left to right in a beat and blinks back), the `split` of the unison rectangle stack, and the two opposed SPINS at 0.15 (the spun arch, the spun circle with points) at the worst-dev cap. Y is texture: nothing in this file is a Y gesture.")
L.append("")
L.append("**v1.1 (revise_popoff) in one paragraph:** the bass's default voice in every ride is the RUNG (the chop chain: the shape switches on the note and HOLDS to the next bass note - one switch per note, no return, no clearance; a note inside a held tall rung is answered on the aperture DOWN from the cap), the crack SNAPS to the family's snare shape on its own onsets, the kicks WALK the pair (an x step of 15 / 30 bytes held to the next kick - never an 80 ms punch), every `stairs` is a ROUND TRIP from the carrier's own x (one ramp_return: no lit jump in, no lit snap out) and a sweep (round-trip stairs / wipe-through / radar / split) sits in three of every four drop bars; the tall CARRIERS (the wide rectangle, the stack, the arch, the dotted circle, the breakdown circle) sit at Y_TALL 0.85 (cap 0.42) with only the r3 bloom's bar 1 and the two spins at the top; no lit-changing instant sits inside a canon window (drop 2 leaves canon for unison ON the kill, 2b's cut with the filter is a lit:false STATE that lands on both heads, the reprise's canon ends on the bar-94 downbeat so the last black, the pre-hit flash and the void reach both heads, drop 3's canon enters on beat 2 of bar 97 behind a static 211 ms); the ride bed never runs through a hero; the held X grows with the rank (r2 0.62 / reprise 0.66 / r4 0.70) and the beat-2.5 word is a one-head SIZE stab, not a solo under the un-cross ramp. Measured on the wire (logs/gate/revise_popoff_report.md): chop-time 39-57 % of the lit frames in the four drop bodies (v1.0: 21-27 %), scan-time 16-34 % (7-12 %), a sweep in 56-88 % of the drop bars, every white hit four frames on BOTH heads.")
L.append("")
L.append("**How the show is built** (as the approved Overthinker v2.2r): a STATEMENT layer (`lasers.state`: symmetry / pattern / colour / size / height / angle or spin) that changes every 2-4 bars in drops, a GESTURE layer (wipes, stairs, radar sweeps, splits, bursts, solos, black stabs, colour snaps, yflip cuts, the spins; 27-56 gesture instants per drop) and a TICK layer derived from the transcribed kick / snare / wub onsets of `levity_pop_off_timeline.json` (1788 onsets, 16-step bars): every onset cluster (+-1/32 = 53 ms) the gesture layer has not already answered gets ONE laser event ON the sound - a bass note SWITCHES THE SHAPE (an 8th, inside its extent class, never the carrier) or moves the aperture (flat carrier UP to 0.97, tall carrier DOWN from the cap), a crack chops the gate on alternating heads / SNAPS the drop's snare shape / punches x, a kick alone punches the pair >= 0.15 (under unison: a pan). The LEAD walks the pair in x where it carries the rhythm and flashes the other hue where it carries the melody; the VOICE cuts the picture (yflip, CH12 verified) in hook A, the break and drop 3. Each tick DECLARES its lane. Rests sit in the music's own gaps as half-beat solos; the cross-class shape changes hide in >= 1 beat of dark (the voids, the 124.68 / 138.20 dark beats); every same-class switch is the bench-verified chop, in the light.")
L.append("")
L.append("**The analyst's three findings, applied:** (1) DROP 2 is NOT on a bar line - it lands on beat 3 of annex bar 26 (43.1556, show bar 25 slot 8, 845 ms before the bar line a grid cue would fire on): the scene, the void, the white hit, the colour snap, the held cross, the un-cross and the ride's bed are all authored from the SOUND, and the template's gate stab lands on the first bar line after the slam (43.981); (2) the 8-bar phrase clock shifts by 2 bars mid-song, so every phrase boundary here is the annex's own landmark (hookA_p2 27.08 / hookA_p3 33.84 / the fills at 54.10, 57.50, 64.25, 87.91, 98.05, 101.43, 104.82, 108.19, 172.42, 175.79, 182.58, 185.94), never an 8-from-the-top count; (3) the sub trails the broadband transient by +28.9 ms at every impact, so the white hits, the gate chops and the x punches sit on the kick / snare and the aperture stabs and shape chops on the wub.")
L.append("")
L.append("## How to read a row")
L.append("")
L.append("* **t** is the bar line in seconds (0.0374 + bar x 1.69014). Off-grid instants inside a bar are written in the cells as `t_s`.")
L.append("* **Statement** = `lasers.state`. 'held' = the previous statement stands. **Ticks** = the note-level layer. **Gestures** = `lasers.gesture` macros (slot = sixteenth inside the bar, 0-15). **laser / all** = expanded events counted in that bar (lasers / every surface); **chops** = CH4/CH5 pattern switches in that bar.")
L.append("* Colours: `c1`/`c2` resolve through the palette named in the statement: ice (blue/cyan), candy (pink/cyan), frost (blue/cyan), acid (green/yellow), hot (red/pink), inferno (yellow/red). COOL in the approaches, HOT at the drops; white appears only as <= 4-frame hits (the wire's longest white run is 4 frames).")
L.append("")
L.append("## Sections and the numbers the laws see")
L.append("")
L.append("| section | kind | bars | laser ev/bar | all ev/bar | laser share | onsets answered (L5) | statements | symmetry modes | gesture instants | chops | laser dark | y of the statements | shape family |")
L.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
for sec in show.sections:
    s = sec_stats(sec)
    L.append("| %s | %s%s | %.2f | %.2f | %.2f | %.0f %% | %s | %d | %s | %d | %d | %.0f %% | %s | %s |" % (
        sec.name, sec.kind, (" r%d" % sec.rank) if sec.rank else "", s["bars"], s["laser"], s["all"], s["share"],
        ("%d / %d (%.0f %%)" % (s["l5"][0], s["l5"][1], 100.0 * s["l5"][0] / s["l5"][1])) if s["l5"][1] else "-",
        s["states"], " -> ".join(s["syms"]) if s["syms"] else "-", s["gest"], s["chops"], s["dark"],
        ", ".join("%.2f" % y for y in s["ys"]) if s["ys"] else "-", ", ".join(s["fams"]) if s["fams"] else "-"))
L.append("")
L.append("**Law verdict (`python -m show.timecode laws`):** %d of %d rows PASS. %s" % (
    sum(1 for r in laws.rows if r.ok), len(laws.rows),
    "Failing: " + "; ".join("%s %s" % (r.law, r.name) for r in laws.rows if not r.ok and r.severity == "error") if any(not r.ok and r.severity == "error" for r in laws.rows) else "No failing rows (the one WARN is L11's no-op list: the re-lights under the impacts' own `lit 1.0`, the un-cross and wipe ramps' first frames, the R angle pin - all by construction, the same row the approved Overthinker carries)."))
L.append("")
L.append("**Why each ranked drop is its whole section here:** Pop Off's drops are 16-bar sections each with a 4-bar hero phrase, and every one of the four keeps its rank's full template; L15's escalation holds over the whole sections (v1.1: r1 204 -> r2 255 -> r3 297.5 -> r4 355.5 with strictly more bar-1 events and more primitives each time). The reprise slam (155.5304, the largest RMS step in the file) is metered as a 3-bar FILL: the full impact template, green (drop 2's colour - a reprise is a callback), the chop chain on the 1/8 bass and the 16-kick roll, into the final void.")
L.append("")
L.append("## The five impacts (the DROP TEMPLATE at 142 BPM, 4/4 - bar 1)")
L.append("")
L.append("| rank | impact | void before it | white hit | colour at +100 ms | beat 2 | beat 3 | beat 4 / the and-of-4 | bar-1 laser events | reserved words / family |")
L.append("|---|---|---|---|---|---|---|---|---|---|")
L.append("| r1 HOOK A / DROP 1 | 13.5587 (bar 8) - the FIRST SUB in the track, +54 dB out of 13.5 s of nothing | beat 4 of bar 7 (13.136 -> 13.5587, one beat); bed dark as STATE, blackout released 110 ms before the slam | 4 LIT fr, crossed (L/R x 0.75/0.25), size 1.0 on the flat FAN PAIR LOW at y 0.70 - the cross is NOT held | PINK (the intro was blue / cyan / white); mirror x 0.75 = the same bytes | UN-CROSS from +150 ms (0.40 over one beat) - bar 1's only x word (v1.1: the stairs that threw the pair to 0.06 one frame after the ramp landed are gone) | SHAPE CHOP fan -> WIDE RECTANGLE on the wub 14.393 (THE BOXES announced) + the 8 Hz burst on the snare 14.396 | YFLIP CUT on the kick 14.811; 3-fr black stab on the pickup snare 15.102 | %d | white X, un-cross, stairs, the vocal's yflip lane; family THE BOXES (wide_rectangle / line_of_squares / four_squares / picture_frame / two_wide_rectangles; square_with_vertices / square_vertices on the crack) |" % lb[8])
L.append("| r2 DROP 2 MAIN | 43.1556 - BEAT 3 of bar 25, half a bar early, out of a 1.5-bar sub void (the analyst's headline) | 42.32 -> 43.1556 (0.84 s, just under 2 beats) ending AT the slam; bed dark as state | 4 LIT fr, crossed, size 1.0 on the crossed DOT ROW (16_dots, the line class - flat, LOW at y 0.70) | GREEN (the starve was blue / cyan / white); the X HELD through the whole of beat 1 (the r2 word) at 0.62 | UN-CROSS (0.40 over a beat) from 43.578; RUNG -> 28_DOTS on the wub 43.363 under the held X, HELD to the next bass note (a chain of two); yellow stab on the lead; R SOLO on the and-of-2 of bar 26 (after the bar-line burst) | the bar-26 downbeat (43.981) gets the 8 Hz burst; yflip on the vocal stab 'pop off' (43.793); SHAPE CHOP -> 8_DOTS (44.426) | x punches on the snare 44.611 / the kick 45.114, YFLIP on the snare 44.82, black stab 45.241 | %d | + the held cross, the dot COUNT as the note, canon (bars 30-33), the L/R split, the one-beat kill + coloured RE-HIT (53.76 / 54.102), the unison RADAR rows (bars 34-37), the crossed rows hero; family THE DOT FIELD (8 / 12 / 16 / 20 / 24 / 28 dots; short_line / line_with_endpoints / dashed_line on the crack) |" % (lb[25] + lb[26]))
L.append("| r3 DROP 2b | 84.5441 (bar 50) - out of the 145 ms TOTAL sub void (the deepest low-band floor in the track) | pre-hit flash (white, 2 fr) at 84.037 -> void 84.117 -> 84.5441 (one beat: the 145 ms notch widened to the hiding-window floor) | 4 LIT fr, crossed, size 1.0 on the flat fan pair LOW at y 0.70 | RED + THE DOUBLE-ARCH BLOOM at the top of the band at its cap 0.50, crossed and HELD through the 2-bar hole the music leaves after the slam | YFLIP CUT held to beat 3.5, R SOLO (2.5), the wubs 84.689 / 84.785 contract the arches DOWN from the cap | 8 Hz burst on the grid beat (the music rests in the hole); SHAPE CHOP double_arch -> ARCH + contraction + pink flash on the wub 85.812 | black stab on the and-of-4; bar 2: pink stab on the lead, 6 Hz burst on the one snare, yflip x2 on the voice; the UN-CROSS waits for the bar-52 fill (87.908) the groove returns on | %d | + the pre-hit flash, the held bloom, the spun ARCH hero (opposed 0.15), the second internal re-entry (97.83 / 98.052) out of the dip, canon + the SEG16 river, the four-cut exit ladder; family THE ARCS (arch / double_arch / half_arch / dashed_semicircle / semicircle_with_endpoints / dashed_quarter_circle; quarter_circle_with_endpoints / dotted_semicircle on the crack) |" % lb[50])
L.append("| fill REPRISE | 155.5304 (bar 92) - the largest positive 2 s RMS step in the file (+10.77 dB), out of the voice-only bar | kill_vox_only 153.84 black on the instant + the 2-beat void ending AT the slam | 4 LIT fr, crossed, size 1.0 on the flat fan pair LOW at y 0.70 | GREEN (drop 2's colour: a reprise is a callback); the X held through beat 1 at the slam fan's 0.66 | UN-CROSS (0.40 over a beat); SHAPE CHOP fan -> TRI-BLADE PROPELLER on the first wub (THE BLADES announced; its companion stab to the cap for 8 frames); an L-ONLY aperture stab on 2.5 (the bar is empty after the slam - the rig plays the 8ths the music leaves out; the brief's one-head word, not a solo under the ramp) | R SOLO 0.52 beat on beat 3 (the bar's rest); gate chop L on 10.5 | YFLIP CUT; gate chop R (slot 13); black stab (and-of-4); yellow stab (slot 15) | %d | the full template as a FILL: bar 2 the CHOP CHAIN on the 1/8 bass under canon (pinwheel / x_cross / thin_plus / propeller, each held to the next note), bar 3 the 16-kick roll on alternating gate chops + x punches + stabs under stairs both ways, the pre-hit flash and the black on the roll's last kick; family THE BLADES |" % lb[92])
L.append("| r4 DROP 3 | 162.291 (bar 96) - full scale EXACTLY on annex bar 97, out of the one-bar void (the only near-silence in the track at 160.775 inside it) | final_void 160.61 black on the instant + the 2-beat void ending AT the slam; the triangle alone follows the solo vocal | 4 LIT fr, crossed, size 1.0 on the flat fan pair LOW at y 0.70 | YELLOW (the kill and the reprise were blue / green); the X HELD through beat 1 at 0.70 - the biggest held X of the show | SHAPE CHOP fan -> DOTTED TRIANGLE on the first wub (THE DOTTED POLYGONS announced; its companion stab to the cap); red stab (1.5); the SEG32 flash under the held X (slot 3); UN-CROSS; an R-ONLY aperture stab (2.5) | 8 Hz burst + red stab on the snare / lead 163.13; the wub 163.204 pumps the fan; the breath on slot 11 | YFLIP + x punch on the kick 163.573; SHAPE CHOP -> DOTTED SQUARE + a pump on the wub 163.663; red stab on the lead; black stab on slot 15 | %d | + canon for 8 bars (r4), the dotted-circle carrier + split, the lead-ARPEGGIO x ladder, the spun CIRCLE WITH POINTS hero, the SEG32 X with the CHOP CHAIN on the bass island, the four-stab exit, black WITH the sub kill (188.49), the coloured re-hit on the last hit (189.333), dark; family THE DOTTED POLYGONS (dotted_triangle / finer_dotted_triangle / dotted_square / dotted_circle / finer_dotted_circle / two_dotted_circles / circle_with_points; triangle / square / pentagon / hexagon / octagon VERTICES on the crack) |" % lb[96])
L.append("")
L.append("## Bar by bar")
L.append("")
L.append("| bar | t (s) | section | laser / all | chops | STATEMENT | TICKS | GESTURES | BED | WHY |")
L.append("|---|---|---|---|---|---|---|---|---|---|")
for b in range(0, 117):
    row = PLAN.get(str(b), {})
    L.append("| %d | %.3f | %s | %d / %d | %d | %s | %s | %s | %s | %s |" % (
        b, tb(b), row.get("section", ""), lb[b], ab[b], cb[b],
        row.get("statement", ""), row.get("ticks", ""), row.get("gestures", ""), row.get("bed", ""), row.get("why", "")))
L.append("")
L.append("## Keepers (the annex's instants, verbatim, within 10 ms)")
L.append("")
L.append("| instant | what | where in the file |")
L.append("|---|---|---|")
L.append("| 13.5587 | DROP 1 / the first sub: the white crossed hit on the low fan pair | `IMPACT DROP 1` |")
L.append("| 43.1556 | DROP 2 on beat 3 of bar 26: the white crossed hit on the low dot row; the void ends AT it; the bar-26 line (43.981) carries the burst | `IMPACT DROP 2` |")
L.append("| 53.76 / 54.102 | the one-beat kill before bar 33 and the internal re-entry: the canon ENDS on the kill (unison), `lit 0` on both heads for the music's own 342 ms gap with the bed dark on every surface, a coloured RE-HIT (green, 0.80) on both heads | `THE ONE-BEAT KILL`, `RE-HIT (54.102` |")
L.append("| 84.5441 | DROP 2b out of the 145 ms sub void: pre-hit flash 84.037, void 84.117, the white hit on the instant, the double-arch bloom at +100 ms | `IMPACT DROP 2b` |")
L.append("| 97.83 / 98.052 | the dip's last 8th and the second internal re-entry: the beams out with the bed at 0, the spin stopped in the dark, a coloured RE-HIT (pink, at the cap 0.50) | `the dip's last 8th`, `RE-HIT (98.052` |")
L.append("| 111.593 | breakdown_start: the lasers cut WITH the filter on the bar line (a lit:false STATE - shared under canon, so both heads cut on the instant) and stay out 6.8 s | `EXIT: the filter closes` |")
L.append("| 118.354 | breakdown_floor: the arrival - one blue coarse dashed circle, thin, liquid, drawn in by the aperture | `THE ARRIVAL (118.354` |")
L.append("| 152.15 | filter_kill - the LOW-PASS SLAM (mel-novelty global maximum): the beams sink to y 0.55 and narrow to 0.24, blue, with a white stab on the transient | `filter_kill (152.15` |")
L.append("| 153.8404 | kill_vox_only: black on the instant, the bed dark as state, the 2-beat void ending AT the reprise | `kill_vox_only (153.84` |")
L.append("| 155.5304 | THE REPRISE SLAM: the white crossed hit on the instant, green at +100 ms | `REPRISE SLAM (155.5304` |")
L.append("| 160.61 / 160.7748 | final_void: the roll's black (160.406) and the pre-hit flash (160.535) on both heads under MIRROR, then black on the instant; the 46 ms near-silence sits inside the dark; the triangle alone follows the solo vocal; no gate pulse is armed inside the blackout, so the drop-3 white is four frames on both heads | `final_void (160.61` |")
L.append("| 162.291 | DROP 3 on bar 97: the white crossed hit on the instant | `IMPACT DROP 3` |")
L.append("| 188.49 | outro_cut - the sub killed while the top plays on: the lasers go BLACK with the sub for the music's own 2-beat gap | `THE FOUR-STAB EXIT 4/4 = outro_cut` |")
L.append("| 189.3328 | the last full-scale hit: the yellow RE-HIT on the red X, four frames, then the show ends dark at 189.389 | `THE LAST HIT (189.333` |")
L.append("")
L.append("## The bed (movers at 0.10, ceiling / triangle at 0.25 HARD)")
L.append("")
L.append("* Every mover level in the builder is written against the 0.25 bed and scaled by 0.4 at the one place a cue is emitted (MOVER_BED = 0.10), so dips and swells keep their proportions; the header's `bed.level` stays 0.25 = the L12 ceiling for all three wash surfaces (the wire's mover dimmer byte maximum is 25). A bed `dim` step is a LEVEL that holds, so every rhythm-echo hit is written as a pair (the dip / hit and its `_` return) and nothing parks. The only exceedances are the five ceiling `white_pop` accents at the impacts and the one on the last hit (strobe-class, <= 0.4 s each).")
L.append("* Movers KEEP MOVING: `pose auto` at every slam, a program per section (ambient_wash -> crossover -> ping_pong -> scatter_chase -> prism_rake -> line_wave -> down_matrix -> scatter_chase -> crossover -> center_bloom -> scatter_chase -> ballyhoo -> breakdown_drift -> phrase_fan -> crossover -> breakdown_drift -> ping_pong -> ballyhoo -> ping_pong -> scatter_chase -> ballyhoo -> breakdown_drift; v1.1 leads each slam with a program whose first frame is nearer the bed level - r2 prism_rake byte 21, r3 crossover 17-25, the reprise ping_pong 16, r4 ballyhoo 22, v1.0's down_matrix / center_bloom opened at 10 / 3); in the drops they rest at the bed and DIP for a sixteenth on an off-beat 8th once a bar, re-phased every 3 beats (the odd cycle against the 4-beat bar, L7d). The bed is thin on purpose: the lasers keep >= 60 % of every build / drop / fill section's events (L2; drop2b and build2 sit at 61 %, the reprise at 60 %).")
L.append("* Ceiling rests at 0.10 inside the drops and PULSES to 0.25 for a beat on 1 every other bar (the and-of-2 on the B cycle), with a program change every < 4 bars (the wire gate's cap); it carries the snare quarters the lasers thin out on in the mid break, the riser programs in the builds, and breathes on the phrase ends of the breakdown. Triangle = a 16th on 1 every other bar in the drops, the E3 stab in the intro, the backbeat in build 1, the sub pulse in build 2, THE VOICE in the break / the breakdown / the outro (vocal lane), and ALONE for the solo vocal inside the final void.")
L.append("* Under every laser hero statement (the crossed X 33.84-40.6, the crossed rows 64.25-71.0, the spun arches 94.69-97.83, the seg16 river 104.8-108.2, the spun circle 179.2-182.6, the seg32 X 182.6-185.9) the ceiling and triangle duck to 0.08 and the movers to 0.10 x scale as STATE, with a ceiling dip per hero bar so the echo keeps breathing, restored at the hero's last frame - and the ride bed STOPS before every hero (v1.1: the wire reads ceiling <= 0.10 on every hero frame; v1.0's ride pulse ran through the two spins). Every void and every kill is all three surfaces dark as state; the room blackout holds release 110 ms before the slams so every white hit is 4 lit frames.")
L.append("")
with open(OUT, "w", encoding="utf-8") as fh:
    fh.write("\n".join(L) + "\n")
print("wrote", OUT, len(L), "lines")
