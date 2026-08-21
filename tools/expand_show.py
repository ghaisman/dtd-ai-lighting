"""
tools/expand_show.py — the path RL-BRIEF §4.7 names for the expander.

**T2 owns the expansion.** `show/timecode.py` already implements it
(`expand_show()`, `_expand_onset_lane()`, `_expand_follow()`) and already
exposes it as `python -m show.timecode expand <file>`.  Duplicating any of
that here would give the project two expanders that could disagree, which is
exactly the failure the RL diagnosis is about.  So this file is a THIN CLI
over T2's: it resolves show files by name, calls the one expander, and prints
what it wrote.

    .venv/Scripts/python.exe tools/expand_show.py docs/shows/inzo_overthinker.timecode.json
    .venv/Scripts/python.exe tools/expand_show.py overthinker          # by name
    .venv/Scripts/python.exe tools/expand_show.py --all
    .venv/Scripts/python.exe tools/expand_show.py overthinker --laws   # + the L1-L16 gate

Output goes where T2's expander puts it: `<song>.timecode.expanded.json`,
every step with its t_s, unit, dimension, value and source cue.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

SHOWS = ROOT / "docs" / "shows"


def resolve(token: str):
    """A path, or a fragment matched against docs/shows/*.timecode.json."""
    p = Path(token)
    if p.exists():
        return [p]
    if (ROOT / token).exists():
        return [ROOT / token]
    frag = token.lower().replace(" ", "").replace("-", "").replace("_", "")
    hits = [c for c in sorted(SHOWS.glob("*.timecode.json"))
            if frag in c.name.lower().replace("-", "").replace("_", "")]
    return hits


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("show", nargs="*", help="show file, or a name fragment")
    ap.add_argument("--all", action="store_true",
                    help="every docs/shows/*.timecode.json")
    ap.add_argument("--laws", action="store_true",
                    help="also run T2's L1-L16 gate on each show")
    args = ap.parse_args(argv)

    from show import timecode as tc            # T2's module — the only one

    targets = []
    if args.all:
        targets = sorted(SHOWS.glob("*.timecode.json"))
    for tok in args.show:
        hits = resolve(tok)
        if not hits:
            print("no show file matches %r" % tok)
            return 2
        targets.extend(hits)
    if not targets:
        ap.print_help()
        return 2

    rc = 0
    for path in targets:
        print("== %s" % path)
        rc |= tc.main(["expand", str(path)])
        if args.laws:
            rc |= tc.main(["laws", str(path)])
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
