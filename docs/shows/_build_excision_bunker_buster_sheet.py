# -*- coding: utf-8 -*-
"""_build_excision_bunker_buster_sheet.py - writes
docs/shows/excision_bunker_buster_show.md, the bar-by-bar cue sheet with a
WHY column.

The builder (`_build_excision_bunker_buster.py`) writes its own plan as
`_build_excision_bunker_buster_plan.json` while it emits the cues; this
script turns that into the sheet and adds the measured header (the law
verdict, the contrast ratio, the per-drop families and the mover choice
per drop) so the sheet is readable on its own.

    .venv\\Scripts\\python.exe docs\\shows\\_build_excision_bunker_buster.py
    .venv\\Scripts\\python.exe docs\\shows\\_build_excision_bunker_buster_sheet.py
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

PLAN = os.path.join(HERE, "_build_excision_bunker_buster_plan.json")
SHOW = os.path.join(HERE, "excision_bunker_buster.timecode.json")
OUT = os.path.join(HERE, "excision_bunker_buster_show.md")

BAR = 1.6551724138
BARS = json.load(open(PLAN, encoding="utf-8"))
SH = json.load(open(SHOW, encoding="utf-8"))


def esc(v):
    return str(v or "-").replace("|", "/").replace("\n", " ")


def tstr(b):
    t = b * BAR
    return "%d:%05.2f" % (int(t // 60), t % 60)


HEAD = """# Excision, Subtronics - Bunker Buster VIP - the cue sheet

**File:** `docs/shows/excision_bunker_buster.timecode.json` (v1.0,
`authority: exclusive`) - **builder:**
`docs/shows/_build_excision_bunker_buster.py` - **annex:**
`docs/shows/excision_bunker_buster_timeline.json` - **report:**
`logs/gate/author_bunker_report.md`.

145.000 BPM constant, 4/4, downbeat0 0.0000 s, 291.310375 s = **exactly
176 bars**. Bar numbers below are the SHOW's (0-based, bar 0 = the
downbeat); the analyst's annex numbers bars from 1, so annex bar N is
show bar N-1.

## The direction this show was authored under

> "For drops or laser dominated scenes, the movers need to be less
> distracting or even off fully... A mix of fully off and ~4 % silhouette
> maybe with gobos/prisms. **This also means that the lasers should be
> somewhat de-emphasized during other parts of the show. Think slower
> movement, calmer, gradients/tunnels/planes or off sometimes. Then the
> bright fans, beams, chops and scanning come during the drops.**"
> - the user, 2026-08-22

Read as a CONTRAST law. The drops keep everything; the quiet is what was
missing. **Measured: 7.77 laser events per bar inside the drops against
1.30 outside them - a 5.96x contrast ratio** (the law's target is 2.5x),
and on the wire 31.5 laser byte-change events per drop bar against 9.0
per non-drop bar, 3.50x. The lasers are OFF for the first 8 bars, for
both kill bars, for both void bars, for four bars of the breakdown, for
the last 8.3 seconds, and the outro carries ZERO counted laser events.

## The four drops

| rank | drop | slam | family | palette | MOVERS |
|---|---|---|---|---|---|
| r1 | DROP 1 | 61.2414 | THE SHOCKWAVE RINGS - `dashed_circle` / `coarse_dashed_circle` on the growl, `dashed_semicircle` on the crack | bloodmoon (red / pink) | **OFF** (dim 0.0) |
| r2 | DROP 1B | 100.9781 | THE SHRAPNEL - `hourglass` / `diamond`; `thin_plus` | venom (green / cyan) | **0.04 silhouette + `prism_rake`** (pose crown) |
| r3 | DROP 2 | 200.2758 | THE VERTEX FIELD - `pentagon_vertices` / `hexagon_vertices` / `octagon_vertices`; `square_vertices` | inferno (yellow / red) | **OFF** (dim 0.0) |
| r4 | DROP 2B | 240.0008 | THE BUNKER FRAME - `picture_frame` / `four_squares`; `line_of_squares` | candy (pink / yellow) | **0.04 silhouette + `scatter_chase`** (the gobo ring, pose fan) |

Consecutive drops differ, as the direction asks. The two rides inherit
their drop's mover choice, because they are the same drop still playing.

## What the analysis changed about the craft

1. **There are no risers.** The only uplift ramp in the track leads into
   the melodic return, not into a drop; both drops are approached by
   subtraction. So both builds DESCEND - octagon -> pentagon -> triangle,
   and double arch -> arch -> half arch - and nothing rises.
2. **The pre-slam void is a LOW-END void.** Broadband RMS still bursts to
   -13.9 dBFS while 20-150 Hz sits at -70.9, so the starve bars keep a
   thin pair CHOPPING and only the last 1.5 beats are black.
3. **The in-drop sub gate closes on beat 4 of the bar before.** Every
   drop is built on that 4-bar cycle: the beams REST where the sub
   leaves, and the gated bar is where the drop's shape family becomes
   the carrier.
4. **The sub lags the transient by +25.6 ms**, so every hit is authored
   to the kick lane, never to the sub.
5. **Bars 85-168 are a re-render of bars 1-84.** The music plays itself
   twice; the show does not - every mirrored section gets a different
   statement, family, palette and gesture vocabulary.
6. **The wub lane is empty in all four drops** (a demucs separation
   failure the analyst documented). The tick layer answers the KICK and
   the SNARE; the annex's single-method growl supplement is used only to
   decide WHICH voice a cluster is, never to place an instant.
7. **Both drop slams fail the room as anchors.** The ladder ships the
   analyst's 19 room-scored rungs verbatim; the starve bars 1.66 s
   earlier stand in for the slams. Arms at 1.388 s.

"""


def main() -> int:
    rows = []
    rows.append(HEAD)
    last = None
    rows.append("## Bar by bar\n")
    for b in sorted(BARS, key=lambda k: int(k)):
        r = BARS[b]
        sec = esc(r.get("section"))
        if sec != last:
            rows.append("\n### %s  (from bar %s, %s)\n"
                        % (sec, b, tstr(int(b))))
            rows.append("| bar | t | STATEMENT | TICKS | GESTURES | MOVERS | "
                        "BED | WHY |")
            rows.append("|---|---|---|---|---|---|---|---|")
            last = sec
        rows.append("| %s | %s | %s | %s | %s | %s | %s | %s |"
                    % (b, tstr(int(b)), esc(r.get("statement")),
                       esc(r.get("ticks")), esc(r.get("gestures")),
                       esc(r.get("movers")), esc(r.get("bed")),
                       esc(r.get("why"))))
    rows.append("\n---\n")
    rows.append("## The header, verbatim\n")
    rows.append("```json")
    rows.append(json.dumps({k: SH[k] for k in
                            ("song", "source_file", "duration_s", "profile",
                             "authority", "bed", "strobe_budget_s",
                             "laser_palettes", "lanes_file", "grid")},
                           indent=1, ensure_ascii=False))
    rows.append("```\n")
    rows.append("## The anchor ladder (the analyst's, verbatim)\n")
    rows.append("| t | rival / bar / worst room margin |")
    rows.append("|---|---|")
    for a in SH["hard_lock"]["anchors"]:
        rows.append("| %.4f | %s |" % (a["t"], esc(a["feature_note"])))
    rows.append("")
    with open(OUT, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(rows))
    print("wrote", OUT, len(BARS), "bars")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
