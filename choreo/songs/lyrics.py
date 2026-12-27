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


# A group of words must not end on one of these: they belong to what follows.
LEANS = frozenset("""A AN THE MY YOUR HIS HER ITS OUR THEIR THIS THAT AND OR BUT SO IF AS THAN LIKE OF TO IN ON AT BY FOR FROM WITH INTO OVER UNDER
I YOU HE SHE WE THEY I'M YOU'RE HE'S SHE'S IT'S WE'RE THEY'RE I'LL YOU'LL WE'LL I'VE YOU'VE WE'VE I'D YOU'D IS ARE WAS WERE AM BE BEEN DO DOES DON'T DOESN'T
CAN CAN'T COULD WOULD WILL WON'T SHOULD HAS HAVE HAD NOT NO TOO VERY WHEN WHERE WHO WHAT WHY HOW THERE'S THAT'S LET'S GONNA WANNA GOTTA""".split())


class Word(NamedTuple):
    text: str
    start: float
    end: float
    new: bool = False               # a sentence or a part of one begins here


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
        if now and np.mean([w[3] for w in now]) >= LINE_SURE:
            words = tuple(Word(t, a, b, new) for a, b, t, p, new in now if p >= SURE and t)
            if words:
                lines.append(Line(words, words[0].start, words[-1].end))
        now.clear()

    last = ""
    for a, b, text, sure in _raw(tune):
        new = last[-1:] in tuple(".,?!;:") or text[:1].isupper() and not text.startswith(("I'", "I’")) and text.strip(".,?!") != "I"
        last = text
        if len(heard) and sure < 1:
            near = heard[np.abs(heard - a).argmin()]
            a = float(near) if abs(near - a) < SNAP else a
        if now and (a - now[-1][1] > PAUSE or len(now) >= MOST or now[-1][2][-1:] in ".?!"):
            close()
        if now and a <= now[-1][0]:
            a = now[-1][0] + 0.02
        now.append((a, max(b, a + 0.08), text.strip(".,?!…\"").upper(), sure, new))
    close()
    return tuple(lines) if _file(tune).exists() else _missed(lines, heard)


def _missed(lines, heard) -> tuple:
    """Lines that stop in the middle of a sentence, though the same words go on elsewhere in the song: the word that is
    missing is put back, if a syllable was heard where it belongs."""
    every = [w for x in lines for w in x.words]
    texts = [w.text for w in every]
    out = []
    for n, line in enumerate(lines):
        tail = [w.text for w in line.words[-3:]]
        until = lines[n + 1].start if n + 1 < len(lines) else 1e9
        if len(tail) == 3 and tail[-1] in LEANS and len(heard):
            for i in range(len(every) - 3):
                if texts[i:i + 3] != tail or not 0 < every[i + 3].start - every[i + 2].start < 1.5 or every[i + 3].new:
                    continue
                due = line.words[-1].start + every[i + 3].start - every[i + 2].start
                at = float(heard[np.abs(heard - due).argmin()])
                if abs(at - due) < 0.2 and at < until - 0.15:
                    w = Word(every[i + 3].text, at, min(until, at + every[i + 3].end - every[i + 3].start))
                    line = Line(line.words + (w,), line.start, w.end)
                    break
        out.append(line)
    return tuple(out)


def lines(tune) -> tuple:
    """The song's words as Lines, () where they aren't known."""
    try:
        return _lines(tune.slug, tune.saved)
    except Exception:  # noqa: BLE001 - a show goes on without words
        return ()


def groups(line: Line, letters: int = 16, many: int = 4) -> list[Line]:
    """The line in pieces that fit on the screen at once and can be read as a piece: a break falls where a sentence or a
    breath does, no piece ends on a word that leans on the next one if that can be helped, no small word stands alone, and
    each piece stays long enough to be read. letters: how
    many fit, spaces included (a longer word gets a piece of its own)."""
    w = line.words
    best = [(0.0, 0)] + [(1e9, 0)] * len(w)
    for j in range(1, len(w) + 1):
        for i in range(max(0, j - many), j):
            size = len(" ".join(x.text for x in w[i:j]))
            if size > letters and j - i > 1:
                continue
            cost = best[i][0] + 1.0 + 0.6 * (1 - min(1.0, size / letters)) ** 2
            if j < len(w):
                cost += 2.5 * (w[j - 1].text in LEANS and not w[j].new) - 0.8 * min(1.0, max(0.0, w[j].start - w[j - 1].end) / 0.3)
            until = w[j].start if j < len(w) else w[j - 1].end + 0.3
            cost += 4.0 * max(0.0, 0.7 - (until - w[i].start))
            cost += 3.0 * sum(x.new for x in w[i + 1:j])
            cost += 2.0 * (j - i == 1 and w[i].text in LEANS and len(w) > 1)
            if cost < best[j][0]:
                best[j] = cost, i
    out, j = [], len(w)
    while j:
        i = best[j][1]
        out.append(Line(w[i:j], w[i].start, w[j - 1].end))
        j = i
    return out[::-1]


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
