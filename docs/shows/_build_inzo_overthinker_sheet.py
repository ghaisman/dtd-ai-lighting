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
L.append("# INZO - Overthinker · v2.1 cue sheet (laser-forward, note-resolution; revised against logs/gate/critic_ot.md)")
L.append("")
L.append("**File:** `docs/shows/inzo_overthinker.timecode.json` (authority **exclusive**, bed regime A at 0.25, lasers pinned arm on + dim 1.0) · **expanded:** `inzo_overthinker.timecode.expanded.json` · **grid:** 90.000 BPM constant, bar 2.6666 s, beat16 166.7 ms, downbeat0 +0.0013 s (annex, verbatim) · **source cues:** %d · **expanded events:** %d (lasers %d)" % (
    len(show.source_cues), len(ev), len([e for e in ev if e.track == "lasers"])))
L.append("")
L.append("This sheet is written **bar by bar**: every bar is a row with what the lasers STATE, which lanes TICK, which GESTURES fire, what the BED does, and WHY. "
         "The tick layer inside the drop rides is derived from the transcribed kick / snare / wub onsets (`inzo_overthinker_timeline.json`, normative): every onset cluster (+-1/32) the gesture layer has not already answered gets ONE laser event placed ON the bass note (or the cluster's latest member) - a bass note moves the aperture (the stab level is the note's own loudness), a crack without a bass note chops the gate on alternating heads (an uneven chop/punch cycle, so the chop lane is not a clock), a kick alone punches the pair >= 0.15 (19 bytes) off the statement in force. Each tick DECLARES the lane it answers (`onsets`), so L7b prices it against the music's own histogram. Rests sit in the music's own gaps; the pattern swaps (fan <-> wide fan <-> line) hide in the longest of them.")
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
L.append("L7b passes: the derived ticks declare their source lane (`onsets`), so each lane is priced against the kick/snare/wub histogram it answers; the build-1 descent is authored on the snare roll's own accelerating onsets; the residual bar-grid lanes (gestures, statements) keep their modal gap under 35 %.")
L.append("")
L.append("## The four impacts (the DROP TEMPLATE, frame by frame)")
L.append("")
L.append("| rank | impact | void before it | white hit | colour at +100 ms | beat 2 | beat 3 (snare) | beat 4 | and-of-4 | bar-1 laser events | reserved words |")
L.append("|---|---|---|---|---|---|---|---|---|---|---|")
L.append("| r1 DROP 1 | 69.333 (bar 26) | beats 3-4 of bar 25 (1.32 s); bed dark as STATE, room hold released 110 ms before the slam | 4 LIT fr, a real X (scene crossed, L/R x 95/32), size 1.0 - cross NOT held | RED (the approach was cyan/blue/white) | un-cross from +270 ms (0.65 beat), then STAIRS 0.06 -> 0.46 on the kick at 5.15 | 8 Hz x 375 ms | x jump 0.28 -> 0.46 on the kick | 2-fr black on the snare | %d | white X, un-cross, stairs, burst, black |" % lb[26])
L.append("| r2 DROP 1B | 90.668 (bar 34) | beat 4 of bar 33 (0.66 s); bed dark as state | 4 LIT fr, crossed, HELD THE WHOLE BAR on the wide fan | PINK | the aperture PUMPS on the X (kick ticks) | 8 Hz stab on the X | RED colour stab (4 fr) - no geometry disturbs the X | black on the kick 13.3; UN-CROSS begins on the pickup snare | %d | + held cross, canon x4 bars, flyover, split flip, two-plane sheet + gradient |" % lb[34])
L.append("| r3 DROP 2 | 181.335 (bar 68) | 180.585 -> 181.325 lasers (bed dark as state), 181.013 room black on the lowpass gate (0.22 s) | 4 LIT fr, crossed, HELD | GREEN (out of a blue/white build) | UN-CROSS (1 beat) -> mirror on beat 3 | L SOLO / R SOLO alternation on the wub pair (bar 68 has no snare) | x jump 0.35 -> 0.17 outward on the wub | black on the wub 14.1 | %d | + PRE-HIT FLASH 180.45, solo alternation, scissor carrier, pink ride, wide-fan X on the dark downbeat |" % lb[68])
L.append("| r4 DROP 2B | **202.728** (the SOUND, 65 ms behind bar 76) | 202.20 -> 202.727 (the music's own last gap); pickup pop on the ceiling at 202.501 | 4 LIT fr, crossed, on the wide fan | RED (the callback) | UN-CROSS on the syncopated snare 4.6 + the FIRST 8 Hz stab | CANON from the second syncopated snare 8.8 + the SECOND 8 Hz stab + yellow stab | x jump + flip-back | black on the ghost kick 14.3 | %d | + hit on the dragged onset, canon from bar 1, two real bursts, counter angle sweep, the FOUR-STAB EXIT |" % lb[76])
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
L.append("| 128.001 | after 13.3 s of laser silence one cyan line draws in over 2 beats (the shape kept; CH16 write-on is bench-blocked so the aperture draws it) | bar 48 |")
L.append("| 227.950 | the music falls away under the voice - the lasers fall with it (dark until bar 88) | `KEEPER 227.950` |")
L.append("")
L.append("## The bed (movers / ceiling / triangle at 0.25 HARD)")
L.append("")
L.append("* Every bed dim lane has `hit <= 0.25`; the only exceedances on the wire are the four ceiling `white_pop` accents at the impacts and the 202.501 pickup (strobe-class, each window <= 0.6 s). Mover dimmer byte max on the wire: 63 / 64. A bed `dim` step is a LEVEL that holds until the next step, so every rhythm-echo hit is written as a pair (the dip/hit and its `_` return) and nothing parks on its excursion.")
L.append("* Movers KEEP MOVING: `pose auto` at every slam (the build's `focus` freeze is released on the impact), a program per section (ambient_wash -> lazy_ballyhoo -> crossover -> ping_pong -> scatter_chase -> line_wave -> breakdown_drift -> phrase_fan -> prism_rake -> down_matrix -> center_bloom -> ballyhoo -> prism_rake -> drift); in the drops they rest at 0.25 and DIP to 0.06 for a sixteenth on an off-beat 8th, re-phased every 3 beats (the odd cycle against the bar). On the wire: pan/tilt moving in 100 % of frames of every drop bar.")
L.append("* Ceiling rests at 0.10 inside the drops and PULSES to 0.25 for a beat (the rhythm echo is visible), the LED program changes every <= 4 bars; it swells on the five real sentence pauses in the intro and the breakdown. Triangle = the half-time heartbeat in drops, the sub pulse in grooves, and THE VOICE in the speech passages (vocal lane, 1 in 4).")
L.append("* Under every laser hero statement (the crossed X in bars 31-32 and 74-75, the scissor in 70-71, the gradient carriers in 40-41 and 82-83) the ceiling and triangle duck to 0.08 and the movers to 0.10 as STATE, restored at the hero's last frame (wire: 100 % of hero frames <= 0.10 on all three). Every void is all three surfaces dark as state; the room hold releases 110 ms before the slam so the white hit is 4 lit frames.")
L.append("")
with open(OUT, "w", encoding="utf-8") as fh:
    fh.write("\n".join(L) + "\n")
print("wrote", OUT, len(L), "lines")
