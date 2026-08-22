# -*- coding: utf-8 -*-
"""_build_crankdat_type_shit_sheet.py - the human cue sheet, bar by bar,
from the builder's plan + the expanded event list."""
import json, os, sys, collections, bisect

ROOT = r"C:\Users\gmhai\Downloads\files"
sys.path.insert(0, ROOT)
import logging; logging.disable(logging.CRITICAL)
from show import timecode as tc

HERE = os.path.dirname(os.path.abspath(__file__))
PLAN = json.load(open(os.path.join(HERE, "_build_crankdat_type_shit_plan.json"),
                      encoding="utf-8"))
SHOW = os.path.join(ROOT, "docs", "shows", "crankdat_type_shit.timecode.json")
OUT = os.path.join(ROOT, "docs", "shows", "crankdat_type_shit_show.md")
show = tc.load_show(SHOW, expectations="off")
ev = list(show.expanded)
bar_s, db0, beat = show.bar_s, show.downbeat0_s, show.beat_s
laws = tc.check_laws(show)


def tb(b):
    return db0 + b * bar_s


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

lanes = show.lanes
times = sorted(e.t_s for e in ev
               if e.track == "lasers" and e.kind != "state" and e.counts)
tol = beat / 8.0


def sec_stats(sec):
    evs = [e for e in ev if e.counts and sec.t0 - 1e-9 <= e.t_s < sec.t1 - 1e-9]
    las = [e for e in evs if e.track == "lasers"]
    nb = (sec.t1 - sec.t0) / bar_s
    want = [t for k in ("kick", "snare", "wub") for t in lanes.get(k, [])
            if sec.t0 <= t < sec.t1]
    hit = 0
    for t in want:
        j = bisect.bisect_left(times, t - tol)
        if j < len(times) and abs(times[j] - t) <= tol:
            hit += 1
    sts = [e for e in ev if e.track == "lasers" and e.kind == "state"
           and isinstance(e.value, dict) and sec.t0 <= e.t_s < sec.t1]
    syms = [e.value["symmetry"] for e in sts if e.value.get("symmetry")]
    gest = len({round(e.t_s, 3) for e in las if e.source == "gesture"})
    return dict(bars=nb, laser=len(las) / nb, all=len(evs) / nb,
                share=100.0 * len(las) / max(1, len(evs)),
                l5=(hit, len(want)), states=len(sts), syms=syms, gest=gest)


L = []
L.append("# Crankdat & NGHTMRE - TYPE SH*T (feat. Duke Deuce) - v1.0 cue sheet")
L.append("")
L.append("**File:** `docs/shows/crankdat_type_shit.timecode.json` (authority "
         "**exclusive**, bed regime A at 0.25 with the movers on their 0.10 "
         "bed, lasers pinned `arm on` + `dim 1.0`) - **expanded:** "
         "`crankdat_type_shit.timecode.expanded.json` - **anchors:** "
         "`crankdat_type_shit.timecode.anchors.npz` - **grid:** 87.500 BPM "
         "constant, bar 2.7429 s, sixteenth 171.43 ms, downbeat0 +0.3780 s "
         "(the master is NOT trimmed to its downbeat: 33.6 ms of digital "
         "silence, first audible sample 0.0341 s, a 343 ms 2/16 pickup) - "
         "**source cues:** %d - **expanded events:** %d (lasers %d)"
         % (len(show.source_cues), len(ev),
            len([e for e in ev if e.track == "lasers"])))
L.append("")
L.append("## The direction this show is built around")
L.append("")
L.append("> \"For drops or laser dominated scenes, the movers need to be less "
         "distracting or even off fully... A mix of fully off and ~4 % "
         "silhouette maybe with gobos/prisms. **This also means that the "
         "lasers should be somewhat de-emphasized during other parts of the "
         "show. Think slower movement, calmer, gradients/tunnels/planes or "
         "off sometimes. Then the bright fans, beams, chops and scanning come "
         "during the drops.**\" - the user, 2026-08-22")
L.append("")
L.append("Read as a CONTRAST law. The three drops keep the entire arsenal - "
         "the drop template frame by frame, 10.7 laser events per bar, "
         "per-note CH4/CH5 chops on the transcribed onsets, gate chops, x "
         "punches, wipes at the measured 0.6 span/beat, 8 Hz bursts, the fan "
         "bounce, crossed heroes. Every other section is ONE sustained "
         "statement that moves over BARS - a seg16 gradient flowing through a "
         "`two_lines` TUNNEL in the intro, a dashed-line PLANE pair through "
         "verse A, the picture frame and its arches through the builds, a "
         "seg32 river through verse B - with a real hole in it. And the "
         "places where the music itself stops, the show stops: annex bar 22 "
         "and its twin bar 58 (the only instants in the track with nothing "
         "below 450 Hz) are LASERS OFF for their whole bar, the 1.17 s "
         "pre-DROP-2 starve is lasers off, and the outro is dark for eleven "
         "seconds.")
L.append("")
L.append("| | |")
L.append("|---|---|")


def _row(law, name):
    for r in laws.rows:
        if r.law == law and name in r.name:
            return r
    return None


for law, nm in (("L17", "contrast ratio (floor"),
                ("L17", "non-drop frames with any laser lit"),
                ("L17", "the longest laser rest outside the drops"),
                ("L17", "movers in a drop"),
                ("L5", "transcribed onsets answered"),
                ("L15", "escalation strictly increasing")):
    r = _row(law, nm)
    if r:
        L.append("| **%s %s** | %s |" % (law, r.name, r.detail.replace("|", "/")))
L.append("")
L.append("## Sections and the numbers the laws see")
L.append("")
L.append("| section | kind | bars | laser ev/bar | all ev/bar | laser share |"
         " onsets answered (L5) | statements | symmetry | gesture instants |")
L.append("|---|---|---|---|---|---|---|---|---|---|")
for sec in show.sections:
    s = sec_stats(sec)
    L.append("| %s | %s%s | %.2f | %.2f | %.2f | %.0f %% | %s | %d | %s | %d |"
             % (sec.name, sec.kind, (" r%d" % sec.rank) if sec.rank else "",
                s["bars"], s["laser"], s["all"], s["share"],
                ("%d / %d (%.0f %%)" % (s["l5"][0], s["l5"][1],
                                        100.0 * s["l5"][0] / s["l5"][1]))
                if s["l5"][1] else "-",
                s["states"], " -> ".join(s["syms"]) if s["syms"] else "-",
                s["gest"]))
L.append("")
L.append("**Law verdict (`python -m show.timecode laws`):** %d of %d rows "
         "PASS. %s" % (sum(1 for r in laws.rows if r.ok), len(laws.rows),
                       "Failing: " + "; ".join("%s %s" % (r.law, r.name)
                                               for r in laws.rows
                                               if not r.ok
                                               and r.severity == "error")
                       if any(not r.ok and r.severity == "error"
                              for r in laws.rows)
                       else "**READY - no failing rows.**"))
L.append("")
L.append("## The three impacts (the DROP TEMPLATE, frame by frame)")
L.append("")
def bar1(name):
    sec = [x for x in show.sections if x.name == name][0]
    return len([e for e in ev if e.counts and e.track == "lasers"
                and e.kind != "state"
                and sec.t0 - 1e-9 <= e.t_s < sec.t0 + bar_s])


L.append("| rank | impact | void before it | white hit | colour at +100 ms | "
         "beat 2 | beat 3 | beat 4 | and-of-4 | bar-1 laser events | movers | "
         "reserved words |")
L.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
L.append("| r1 DROP 1 | **68.9360** - the SOUND, 13.4 ms BEFORE bar 26 (this "
         "slam PUSHES) | 0.501 s (bar 24 step 13 -> the slam); the 68.7640 "
         "pickup 16th is answered by a ceiling white pop while the beams are "
         "out | 4 LIT frames, crossed, size 1.0 on the flat wide fan | RED "
         "(everything before it was blue/cyan/white) | un-cross at once, from "
         "+270 ms over 0.67 beat (0.40 span) | 8 Hz gate stab, 375 ms | YFLIP "
         "CUT on the crack | 3-frame BLACK on the pushed sub at 71.6597 | %d |"
         " **dim 0.00 - FULLY OFF** | the un-held cross, the single fan "
         "bounce, THE SLABS |" % bar1("drop1"))
L.append("| r2 DROP 2 | **101.8600** (the snare 4 ms under bar 38) | 0.410 s, "
         "out of the deepest hole in the track | 4 LIT frames, crossed, size "
         "1.0 | GREEN, and **the cross is HELD for the whole of beat 1** | "
         "the un-cross finally comes, one full beat | the carrier lands at "
         "103.2200 where the annex measured the sub actually holding, on a "
         "FAN BOUNCE | YFLIP CUT + a 4-frame cyan stab | 3-frame BLACK | %d | "
         "**dim 0.04 - a moving SILHOUETTE on `prism_rake`** | + the held "
         "cross, CANON for two bars, the L/R colour split, FAN BOUNCE x4, the "
         "seg-16 gradient hero, THE BLADES |" % bar1("drop2"))
L.append("| r3 DROP 3 | **167.7310** - the SOUND, 38.7 ms BEHIND bar 62 (this "
         "slam DRAGS; 52 ms of difference from DROP 1 in the opposite "
         "direction, and there is no pickup here at all) | 0.503 s, preceded "
         "by the **PRE-HIT FLASH** (2 white frames on the last 8th) | 4 LIT "
         "frames, crossed, size 1.0 | PINK, cross HELD | un-cross, then SOLO "
         "L | 8 Hz stab + FAN BOUNCE + the family chop | SOLO R + a 4-frame "
         "red stab + YFLIP CUT | 3-frame BLACK | %d | **dim 0.00 for bars "
         "1-4, then 0.04 on `gobo_scatter` (the GOBO ring)** | + the pre-hit "
         "flash, SOLO ALTERNATION in bar 1, a third internal re-entry, the "
         "seg-32 gradient hero, FAN BOUNCE x4, THE RINGS |" % bar1("drop3"))
L.append("")
L.append("## Bar by bar")
L.append("")
L.append("| bar | t (s) | section | laser / all | STATEMENT | TICKS | "
         "GESTURES | BED | WHY |")
L.append("|---|---|---|---|---|---|---|---|---|")
for b in range(0, 78):
    row = PLAN.get(str(b), {})
    L.append("| %d | %.3f | %s | %d / %d | %s | %s | %s | %s | %s |"
             % (b, tb(b), row.get("section", ""), lb[b], ab[b],
                row.get("statement", ""), row.get("ticks", ""),
                row.get("gestures", ""), row.get("bed", ""),
                row.get("why", "")))
L.append("")
L.append("## The song's own keeper instants (authored to the measured time)")
L.append("")
L.append("| instant | what the annex measured | how the show answers it |")
L.append("|---|---|---|")
for t, what, how in (
    (2.4351, "the first low-end event in a file whose first 2.4 s carry none "
             "(+32.4 dB of 20-120 Hz)",
     "the ceiling answers it while the lasers are still dark - the show "
     "cannot lock before 2.995 s"),
    (3.1209, "the Eb sub drone enters: <150 Hz +27.6 dB while 8-16 kHz falls "
             "6.7 dB", "the two_lines TUNNEL and the seg-16 gradient - the "
             "show's first picture"),
    (46.6646, "the first sub kill, an 8th before bar 18",
     "inside the 0.742 s hiding window into build A"),
    (57.9780, "annex bar 22 - nothing below 450 Hz for a whole bar",
     "LASERS OFF for the whole bar, bed dark"),
    (68.7640, "the pickup 16th, one sixteenth before the slam (DROP 1 has it, "
              "DROP 3 does not)",
     "a ceiling white pop inside the void"),
    (68.9360, "DROP 1's slam, 13.4 ms BEFORE bar 26 - it PUSHES",
     "the white crossed hit, authored to the crossing, not the bar line"),
    (75.8090, "the biggest single event inside DROP 1's body, out of a 0.461 "
              "s sub void", "0.376 s of void -> a coloured re-hit at 0.46"),
    (81.4800, "the biggest re-entry in DROP 1, out of 1.238 s of sub silence "
              "(floor -78.1 dBFS)",
     "0.688 s of void -> a coloured re-hit at 0.66"),
    (99.5410, "the pre-DROP-2 starve: <150 Hz median -62.8 dBFS for 1.17 s - "
              "the deepest hole in the track", "LASERS OFF for all of it"),
    (100.727, "the three stutter sub stabs that follow it (100.727 / 101.068 "
              "/ 101.412)",
     "two aperture stabs and a 4-frame white flash, one per measured "
     "crossing"),
    (101.8600, "DROP 2", "the white crossed hit on the snare onset"),
    (103.2200, "the instant DROP 2's sub actually holds (bar 38 step 8)",
     "the carrier lands half a bar early, on a fan bounce"),
    (112.8351, "the largest air-band rise in the file: >8 kHz +53.4 dB out of "
               "-63.4 dBFS",
     "the canon ends, the seg-16 GRADIENT arrives at the hero height, a "
     "4-frame white stab, and the fan bounce x4"),
    (156.7209, "annex bar 58 - the twin of bar 22 (mel corr 0.985)",
     "LASERS OFF again, but the triangle keeps one ember: the two holes are "
     "not the same hole"),
    (167.7310, "DROP 3's slam, 38.7 ms BEHIND bar 62 - it DRAGS",
     "the white crossed hit, authored to the crossing"),
    (180.4470, "the biggest re-entry in DROP 3, out of 1.237 s of sub silence",
     "0.397 s of void -> a coloured re-hit at 0.68"),
    (181.4066, "the second sustained re-entry, which DROP 1 does not have",
     "its own 0.357 s void and its own re-hit at 0.60"),
    (185.7730, "the last re-entry of the track and the largest drag in it "
               "(+80.7 ms)", "0.383 s of void -> a re-hit at 0.66"),
    (188.9490, "the LAST kit hit of the track", "a 4-frame white stab"),
    (189.3810, "the sub cut on the 1/32 (the only 1/32 event the annex "
               "publishes)", "a 3-frame black stab"),
    (189.6351, "the drums stop dead on the bar line (-6.7 -> -49.2 dBFS)",
     "the lasers fall with them and stay out for eleven seconds"),
    (206.0923, "the final cut: -42.1 dB / -55.9 dB / -20.9 dB in 2 s",
     "the lasers cut ON it; the show ends dark"),
):
    L.append("| %.4f | %s | %s |" % (t, what, how))
L.append("")
L.append("## The bed")
L.append("")
L.append("* **Movers per drop, the user's mix:** DROP 1 `dim 0.00` - fully "
         "off for all eight bars, the beams alone. DROP 2 `dim 0.04` - a "
         "moving silhouette on `prism_rake` (the PRISM program; "
         "`MidMovingHead.set_prism` inverts the band and `finalize()` "
         "re-clamps it, so a show cannot command a mid head into a banned "
         "band). DROP 3 `dim 0.00` for bars 1-4 and then `dim 0.04` on "
         "`gobo_scatter` - the GOBO ring open/dots/lines/break/star, stepped "
         "every two bars and adopted per head only on a frame that head is "
         "already dark, over `scatter_chase`'s own travel and walking flash, "
         "clamped to gobo <= 127 by `MidMovingHead.set_gobo` and again in "
         "`blit()`. v1.0 named `scatter_chase` here, which writes "
         "`set_gobo(\"open\")` and `set_prism(False)` on every head every "
         "frame - the wire carried gobo byte 0, so the documented gobo pass "
         "was a second plain OFF (critic_typeshit_v3 P0-2). On this wire the "
         "gobo byte reads 0 / 20 / 24 across DROP 3's second half. No two "
         "drops put the movers in the same place.")
L.append("* Outside the drops the movers keep their authored **0.10** bed "
         "(written against 0.25 and scaled at the one place a cue is emitted, "
         "so every dip keeps its proportion) with an off-beat dip chase "
         "re-phased every 3 beats. The ceiling and triangle rest at 0.25 "
         "HARD; the only exceedances on the wire are the three `white_pop` "
         "ceiling accents at the impacts and the 68.7640 pickup, each under "
         "0.6 s and strobe-class exempt.")
L.append("* Under every laser hero statement (the crossed X in bars 30-31, "
         "the gradient hero in 41-42, the seg-32 hero in 67-68) the ceiling "
         "and triangle duck to 0.08 as STATE and are restored at the hero's "
         "last frame. Every void is all three surfaces dark as state plus a "
         "room blackout released 110 ms before the slam, so the white hit is "
         "four LIT frames.")
L.append("")
with open(OUT, "w", encoding="utf-8") as fh:
    fh.write("\n".join(L) + "\n")
print("wrote", OUT, len(L), "lines")
