"""The words of a song and when each is sung, for shows that set them in motion on the LED screen.

They come from the owner's own recording (learned/<song>.zip, see learn.py) and stay on that computer: nothing
in this repository says what is sung, and shows must not write it down either. Where there are no words, a show
gets none and has to look right without them.

    python -m choreo.songs.lyrics pop_off       writes learned/pop_off-words.txt to correct what was misheard:
                                                one word a line, "seconds length word"; delete a line to hide a word
"""
from __future__ import annotations

import sys
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple

import numpy as np

LEARNED = Path(__file__).resolve().parents[2] / "learned"
SURE = 0.35             # less sure words aren't shown ...
LINE_SURE = 0.6         # ... and no lines that were mostly guessed
PAUSE = 0.55            # seconds without a word that end a line
MOST = 7                # words in a line
SNAP = 0.13             # a word begins at the syllable heard this near


class Word(NamedTuple):
    text: str
    start: float
    end: float


class Line(NamedTuple):
    words: tuple
    start: float
    end: float

    @property
    def text(self) -> str:
        return " ".join(w.text for w in self.words)


def _zip_of(tune) -> Path | None:
    """The newest learned file of this song."""
    import json

    from .clock import same_song
    found = []
    for f in LEARNED.glob("*.zip"):
        try:
            with np.load(f) as z:
                about = json.loads(str(z["about"]))
        except Exception:  # noqa: BLE001 - not one of ours
            continue
        if about.get("words") and same_song(tune, about.get("title", ""), about.get("artist", ""), about.get("duration", 0)):
            found.append((f.stat().st_mtime, f, about["words"]))
    return max(found, key=lambda x: x[0])[1:] if found else None


def _file(tune) -> Path:
    return LEARNED / f"{tune.slug}-words.txt"


def _raw(tune) -> list:
    """[(start, end, text, sure)]: as corrected by hand, else as heard."""
    if _file(tune).exists():
        out = []
        for row in _file(tune).read_text(encoding="utf-8").splitlines():
            p = row.split(maxsplit=2)
            try:
                out.append((float(p[0]), float(p[0]) + float(p[1]), p[2].strip(), 1.0))
            except (IndexError, ValueError):
                continue                                    # a comment, or an empty line
        return sorted(out)
    found = _zip_of(tune)
    return [(float(a), float(b), str(t).strip(), float(p)) for a, b, t, p in found[1]] if found else []


@lru_cache(32)
def _lines(slug: str, saved: str) -> tuple:
    from .tune import Tune
    tune = Tune(slug, saved)
    heard = tune.lanes.get("vocal", np.zeros((2, 0)))[0]
    lines, now = [], []

    def close():
        if now and np.mean([p for *_, p in now]) >= LINE_SURE:
            words = tuple(Word(t, a, b) for a, b, t, p in now if p >= SURE and t)
            if words:
                lines.append(Line(words, words[0].start, words[-1].end))
        now.clear()

    for a, b, text, sure in _raw(tune):
        if len(heard) and sure < 1:
            near = heard[np.abs(heard - a).argmin()]
            a = float(near) if abs(near - a) < SNAP else a
        if now and (a - now[-1][1] > PAUSE or len(now) >= MOST or now[-1][2][-1:] in ".?!"):
            close()
        if now and a <= now[-1][0]:
            a = now[-1][0] + 0.02
        now.append((a, max(b, a + 0.08), text.strip(".,?!…\"").upper(), sure))
    close()
    return tuple(lines)


def lines(tune) -> tuple:
    """The song's words as Lines, () where they aren't known."""
    try:
        return _lines(tune.slug, tune.saved)
    except Exception:  # noqa: BLE001 - a show goes on without words
        return ()


def line_at(tune, pos: float, after: float = 0.4):
    """The Line that is being sung, up to `after` seconds past its end (less if the next begins), or None."""
    found = None
    for x in lines(tune):
        if x.start > pos:
            break
        found = x
    return found if found and pos < found.end + after else None


def main():
    from .tune import Tune
    tune = Tune(sys.argv[1])
    to = _file(tune)
    if to.exists():
        return print("Already there, change it as you like:", to)
    words = _raw(tune)
    if not words:
        return print(f"No words are known for {tune.title}. Learn the song first: python -m choreo.songs.learn \"{tune.title}\"")
    to.write_text("# seconds  length  word. Correct what was misheard; delete a line to hide a word.\n" +
                  "".join(f"{a:8.2f} {b - a:5.2f}  {t}\n" for a, b, t, p in words), encoding="utf-8")
    print("Written:", to, "\nChange it in any text editor. It counts from the next start of the program.")


if __name__ == "__main__":
    main()
