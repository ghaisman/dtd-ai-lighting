"""What the lights know of the songs that have played here.

    python -m know                      all songs, and what is known of them
    python -m know show "ignition"      one song: drops, parts, holes
    python -m know learn song.wav       from a file ("Artist - Title.wav"), or a .zip from choreo.songs.learn
    python -m know forget "ignition"    it will be learned anew when it plays
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

from .book import Book


def clock(s):
    return f"{int(s) // 60}:{s % 60:04.1f}"


def pick(book, text):
    found = [s for s in book.songs.values() if text.lower() in s.name.lower() or text == s.id]
    if not found:
        raise SystemExit(f"No known song is called {text!r}.")
    return found


def learn(book, path):
    from .work import learn as learn_
    if path.suffix == ".zip":
        return learn_(book, {"zip": str(path)})
    import soundfile as sf
    import soxr

    from listen.types import SR
    x, rate = sf.read(path, dtype="float32", always_2d=True)
    x = x.mean(1) if rate == SR else soxr.resample(x.mean(1), rate, SR)
    artist, _, title = path.stem.rpartition(" - ")
    old = book.find(title, artist, len(x) / SR)
    return learn_(book, {"title": title, "artist": artist, "seconds": len(x) / SR, "from": path.name, "id": old[0].id if old else "",
                         "parts": [(0.0, (np.clip(x, -1, 1) * 32767).astype(np.int16))]})


def main():
    ap = argparse.ArgumentParser(prog="python -m know", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", nargs="?", default="list", choices=("list", "show", "learn", "forget"))
    ap.add_argument("song", nargs="*")
    ap.add_argument("--folder", type=Path)
    a = ap.parse_args()
    book = Book(a.folder) if a.folder else Book()
    if a.what == "list":
        for s in sorted(book.songs.values(), key=lambda s: s.name.lower()):
            print(f"{s.name}   {clock(s.seconds)}, {s.bpm:.0f} BPM, drops at {', '.join(clock(d['at']) for d in s.drops) or 'none'}"
                  + ("" if s.full else f"   (heard {s.share:.0%} of it)") + ("" if s.d.get("by_ear") else "   (not yet by ear)"))
        print(f"{len(book.songs)} song{'s' * (len(book.songs) != 1)} in {book.folder}")
        return
    if not a.song:
        raise SystemExit("Which song?")
    for text in a.song:
        if a.what == "learn":
            i = learn(book, Path(text))
            book.read()
            print(f"Learned {book.songs[i].name}: drops at {', '.join(clock(d['at']) for d in book.songs[i].drops) or 'none'}")
        for s in pick(book, text) if a.what in ("show", "forget") else ():
            if a.what == "forget":
                book.forget(s.id)
                print("Forgotten:", s.name)
                continue
            print(f"{s.name}, {clock(s.seconds)}, {s.bpm:.2f} BPM\n{s.path}")
            for d in s.drops:
                print(f"  drop   {clock(d['at'])}   size {d['size']:.0%}, sure {d['sure']:.0%}")
            for t, kind, e in s.parts:
                print(f"  {clock(t)}  {kind:7s} {'#' * round(20 * e)}")
            print("  holes ", *[f"{clock(x)} ({y - x:.1f} s)" for x, y in s.holes])


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="replace")
    main()
