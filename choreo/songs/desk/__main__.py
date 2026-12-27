"""A listening desk: a song that was learned (choreo.songs.learn), for someone who can't hear it.

    python -m choreo.songs.desk story  SONG                       read this first: the song as a listener would tell it, and one page to look at
    python -m choreo.songs.desk look   SONG --bar 49 --bars 2     any moment as a picture [--stem bass], or in words, sixteenth by sixteenth: --text
    python -m choreo.songs.desk sounds SONG [--only A] [--all]    which sounds there are and every place of each; cards to look at [--page 2] [--json FILE]
    python -m choreo.songs.desk loops  SONG [--bar 64]            which bars repeat which, and what is new or missing in the repeat
    python -m choreo.songs.desk check  SONG [SHOW] [--bar 57]     the finished lights against the sound: what is heard and not seen [--from S --to S]
                                                                  SHOW can be a saved version, e.g. first
    python -m choreo.songs.desk truth                             how well all this hears, measured on a made-up song of which everything is known
    python -m choreo.songs.desk list                              the learned songs it can find

SONG: a name as in choreo/songs/data (ignition), words of the title, or the path of a learned zip. SHOW: a name from `python -m choreo.songs list`
(if it isn't the song's own). Pictures go to --out FILE, else to a folder it names. The first look at a song takes up to a minute, then it is quick.
"""
from __future__ import annotations

import argparse
import json
import warnings
from pathlib import Path

import numpy as np

from .song import CACHE, LEARNED, Song


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m choreo.songs.desk", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=("story", "look", "sounds", "loops", "check", "truth", "list"))
    ap.add_argument("song", nargs="?")
    ap.add_argument("show", nargs="?")
    ap.add_argument("--bar", type=float)
    ap.add_argument("--bars", type=float, default=2.0)
    ap.add_argument("--stem", choices=("drums", "bass", "vocals", "other"))
    ap.add_argument("--text", action="store_true")
    ap.add_argument("--step", type=int, default=4, help="look --text: lines per beat (4 = sixteenths, 6 = triplets of them)")
    ap.add_argument("--only", help="sounds: one voice (A) or sound (A2)")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--page", type=int, default=1)
    ap.add_argument("--json", type=Path)
    ap.add_argument("--from", dest="start", type=float, default=0.0)
    ap.add_argument("--to", dest="end", type=float)
    ap.add_argument("--out", type=Path)
    a = ap.parse_args(argv)
    warnings.filterwarnings("ignore", category=RuntimeWarning)          # means of nothing at the very end of a song
    if a.what == "truth":
        from . import truth
        return print(truth.report())
    if a.what == "list":
        found = 0
        for root in LEARNED:
            for f in sorted(root.rglob("*.zip")) if root.is_dir() else ():
                try:
                    with np.load(f) as z:
                        about = json.loads(str(z["about"]))
                except Exception:                                       # some other zip
                    continue
                found += 1
                print(f"{about.get('title', '?')} - {about.get('artist', '')}   {'instruments apart' if about.get('stems') else 'the mix only'}   {f}")
        return print("" if found else f"No learned songs in {', '.join(map(str, LEARNED))}")
    if not a.song:
        ap.error(f"which song? python -m choreo.songs.desk {a.what} SONG")
    song = Song.open(a.song)
    if a.stem and a.stem not in song.layers:
        raise SystemExit(f"{song.title} was learned as {'one mix' if not song.stems else ', '.join(song.stems)}: there is no '{a.stem}'.")
    if a.bar is not None and not 1 <= a.bar < song.bars + 1:
        raise SystemExit(f"{song.title} has bars 1 to {song.bars}.")

    def out(name):
        if a.out:
            a.out.parent.mkdir(parents=True, exist_ok=True)
            return a.out
        to = CACHE / "pictures"
        to.mkdir(parents=True, exist_ok=True)
        return to / f"{song.slug or song.key}-{name}.png"

    if a.what == "look":
        from . import look
        bar = a.bar or 1.0
        if a.text:
            return print(look.text(song, bar, a.bars, a.stem, a.step))
        print("picture:", look.picture(song, bar, a.bars, a.stem, out(f"look-{bar:g}-{a.bars:g}" + (f"-{a.stem}" if a.stem else ""))))
    elif a.what == "sounds":
        from . import show_sounds as s
        print(s.text(song, a.only, 10 ** 6 if a.all else 40))
        got = s.cards(song, out(f"sounds-{a.only or a.page}"), a.only, start=12 * (a.page - 1))
        print("\n" + (f"cards: {got}" if got else "no sounds on that page"))
        if a.json:
            a.json.write_text(json.dumps(s.data(song), ensure_ascii=False), encoding="utf-8")
            print("for programs:", a.json)
    elif a.what == "loops":
        from . import loops
        print(loops.text(song, a.bar))
        print("\npicture:", loops.picture(song, a.bar, out(f"loops{f'-{a.bar:g}' if a.bar else ''}")))
    elif a.what == "story":
        from . import story
        print(story.text(song))
        print("\npicture:", story.picture(song, out("story")))
    else:
        from ..show import SongShow, names
        from . import check
        from ..versions import versions
        old = a.show if a.show in dict(versions(song.slug)) else ""      # a saved version, by its name: "first"
        slug = song.slug if old else a.show or song.slug
        if slug not in names():
            raise SystemExit(f"No show called '{slug}'. There are: {', '.join(names())}")
        show, slug = SongShow(slug, old), f"{slug}-{old}" if old else slug
        if a.bar is not None:                                            # one moment: draw no more than is needed to judge it
            return print("picture:", check.picture(song, show, a.bar, a.bars, a.start, a.end, out(f"check-{slug}-{a.bar:g}")))
        print(check.text(song, show, a.start, a.end))
        print("\npicture:", check.overview(song, show, a.start, a.end, out(f"check-{slug}")), "\nOne moment, sound above and light below: --bar N")


if __name__ == "__main__":
    try:
        main()
    except BrokenPipeError:                                              # somebody only wanted the first lines
        import os
        import sys
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
