"""One learned song, ready to be looked at: its grid, its layers (the mix, and the instruments where they were
measured apart) and a picture of the sound that is sharp both in time and in pitch.

Bars and beats are counted as in tune.Tune.time(bar, beat): the first beat of a bar is 1, "53:3.25" is
bar 53, beat 3 and a sixteenth, T.time(53, 3.25).
"""
from __future__ import annotations

import hashlib
import json
import os
import pickle
import re
import zipfile
from functools import cached_property
from pathlib import Path

import numpy as np

from ..measure import EDGES, FINE, NOTES, load
from ..tune import DATA, Time, Tune

RATE = 44100 / FINE                                         # looks per second of everything here
MIDS = EDGES[1:-1]                                          # Hz of the 32 bands
ROWS = np.arange(24, 133)                                   # the sharp picture: MIDI notes, C1 (33 Hz) to C10 (16.7 kHz)
HZ = 440 * 2 ** ((ROWS - 69) / 12)
RANGES = (("sub", 0, 90), ("bass", 90, 300), ("mid", 300, 2000), ("high", 2000, 7000), ("air", 7000, 2e4))      # as Now.level
STEMS = ("drums", "bass", "vocals", "other")
VERSION = 15
CACHE = Path(os.environ.get("DESK_CACHE") or Path.home() / ".cache" / "dtd-desk")
LEARNED = [Path(p) for p in os.environ.get("DESK_SONGS", "").split(os.pathsep) if p] + [Path(__file__).resolve().parents[3] / "learned", Path.home() / ".claude" / "uploads"]
_NAMES = ("C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B")


def note(midi) -> str:
    return f"{_NAMES[int(round(midi)) % 12]}{int(round(midi)) // 12 - 1}"


def hz(f) -> str:
    return f"{f / 1000:.1f} kHz" if f >= 1000 else f"{f:.0f} Hz"


def db(p):
    return 10 * np.log10(np.asarray(p) + 1e-10)


def power(x):
    return 10 ** (np.asarray(x) / 10)


def smooth(x, n):
    """Moving average over n looks, along time, ends repeated."""
    n = max(1, int(n))
    if n == 1:
        return np.asarray(x, np.float32)
    c = np.cumsum(np.pad(np.asarray(x, np.float64), [(n // 2 + 1, n - n // 2 - 1)] + [(0, 0)] * (np.ndim(x) - 1), mode="edge"), 0)
    return ((c[n:] - c[:-n]) / n).astype(np.float32)


class Layer:
    """One thing that was measured: the mix, or one instrument of it (its fine spectrum at least)."""

    def __init__(self, name, d):
        self.name, self.extra = name, {k: v for k, v in d.items() if k not in ("fine", "notes", "kick")}
        self.raw = np.asarray(d["fine"], np.float32)
        self.notes = np.asarray(d["notes"], np.float32) if "notes" in d else None          # drums have none
        k = d.get("kick", d.get("level"))                                                 # something quick about the bass
        self.quick = None if k is None else np.asarray(k, np.float32).reshape(len(k), -1)[:, 0]

    @cached_property
    def top(self):
        return float(self.fine.max())

    @cached_property
    def fine(self):
        """Loudness of the 32 bands in dB. The bass is measured with long looks (93 ms); where there is a quick measure of it
        that gives back the edges: a hole of 30 ms is a hole."""
        f = np.maximum(self.raw, -100)
        if self.quick is None:
            return f
        k = np.pad(self.quick, (0, max(0, len(f) - len(self.quick))), mode="edge")[:len(f)]
        w = np.hanning(21)
        edge = np.clip(k - db(np.convolve(power(k), w / w.sum(), "same")), -15, 6)
        return f + edge[:, None] * np.clip((200 - MIDS) / 60, 0, 1).astype(np.float32)

    @cached_property
    def sharp(self):
        """(looks, 109 notes) dB: time from the quick bands, pitch from the slow note picture."""
        at = np.interp(np.log2(HZ), np.log2(MIDS), np.arange(len(MIDS)))
        i = np.minimum(at.astype(int), len(MIDS) - 2)
        u = (at - i).astype(np.float32)
        s = self.fine[:, i] * (1 - u) + self.fine[:, i + 1] * u
        if self.notes is None:
            return s
        p, k = power(self.notes), np.array([.3, .8, 1, .8, .3]) / 3.2
        wide = np.pad(p, ((0, 0), (2, 2)), mode="edge")
        detail = np.clip(self.notes - db(sum(w * wide[:, j:j + p.shape[1]] for j, w in enumerate(k))), -12, 8).astype(np.float32)
        x = np.arange(len(s)) / RATE * 50                    # the note picture has 50 looks a second
        a = np.clip(x.astype(int), 0, len(detail) - 2)
        v = np.clip(x - a, 0, 1).astype(np.float32)[:, None]
        s[:, :len(NOTES)] += detail[a] * (1 - v) + detail[a + 1] * v
        return s

    def level(self, lo=0.0, hi=2e4):
        """dB of a range of the spectrum over time."""
        m = (MIDS >= lo) & (MIDS < hi)
        return db(power(self.fine[:, m]).sum(1)).astype(np.float32)

    @cached_property
    def loud(self):
        """dB as an ear weighs it: little of the sub, more of 2 to 5 kHz."""
        ear = np.interp(np.log2(MIDS), np.log2([30, 60, 120, 1000, 2500, 5000, 12000]), [-9, -4, -1, 0, 3, 3, -2])
        return db(power(self.fine + ear).sum(1)).astype(np.float32)


class Song:
    """`Song.open("ignition")`: a name from choreo/songs/data, words of a title, or a path to a learned zip."""

    def __init__(self, d, clock, about, slug=None, tune=None, key="", beats=4):
        self.d, self.clock, self.about, self.slug, self.tune, self.key, self.beats = d, clock, about, slug, tune, key, beats
        self.memo = {}
        self.title = about.get("title") or slug or "?"
        self.layers = {"mix": Layer("mix", d)} | {k: Layer(k, v) for k, v in _stems(d).items()}
        self.seconds = len(self.mix.raw) / RATE

    @property
    def mix(self):
        return self.layers["mix"]

    @property
    def stems(self):
        return {k: v for k, v in self.layers.items() if k != "mix"}

    @property
    def drums(self):
        """{kick, snare, hats, toms: loudness over time}, where the drums were taken apart too."""
        return {k: v["level"] for k, v in (self.d.get("stem") or {}).items() if k in ("kick", "snare", "hats", "toms") and "level" in v}

    @property
    def words(self):
        """[(start, end, word)]: what is sung or shouted, as far as it was understood. For you, not for the repository."""
        return [(float(w[0]), float(w[1]), str(w[2])) for w in self.about.get("words") or []]

    @property
    def apart(self):
        """The layers to look for sounds in: the instruments if we have them, else the mix."""
        return self.stems or {"mix": self.mix}

    @cached_property
    def bars(self):
        """Whole number of the last bar that begins in the song."""
        return int(self.clock.beat(self.seconds - 0.3) // self.beats) + 1

    def time(self, bar, beat=1.0):
        return self.clock.pos((bar - 1) * self.beats + beat - 1)

    def place(self, t, step=4):
        """"53:3.25" for a time, to a step of so many parts of a beat (12: triplets too)."""
        b = round(self.clock.beat(t) * step) / step
        beat = round(b % self.beats + 1, 2)
        return f"{int(b // self.beats) + 1}:{beat:g}"

    def when(self, t, step=4):
        return f"{self.place(t, step)} ({t:.2f} s)"

    def beat_s(self, t):
        b = self.clock.beat(t)
        return self.clock.pos(b + 0.5) - self.clock.pos(b - 0.5)

    def cached(self, name, make):
        """make() once per recording; kept outside the repository."""
        if name not in self.memo:
            self.memo[name] = self._stored(name, make) if self.key else make()
        return self.memo[name]

    def _stored(self, name, make):
        grid = hashlib.sha1(repr([self.clock.pos(b) for b in (0, 100, 200, 400)]).encode()).hexdigest()[:6]
        f = CACHE / f"{self.key}-{grid}-{name}-v{VERSION}.pickle"
        try:
            return pickle.loads(f.read_bytes())
        except Exception:                                    # not there, or half written, or from another version
            pass
        out = make()
        try:
            f.parent.mkdir(parents=True, exist_ok=True)
            tmp = f.with_suffix(f".{os.getpid()}")
            tmp.write_bytes(pickle.dumps(out))
            tmp.replace(f)
        except OSError:
            pass
        return out

    @classmethod
    def open(cls, name: str) -> "Song":
        slug, path = None, Path(name)
        if (DATA / f"{name}.json").exists():
            slug = name
        if path.suffix != ".zip":
            path = find(name, json.loads((DATA / f"{slug}.json").read_text(encoding="utf-8"))["title"] if slug else name)
        d = load(path)
        about = d["about"]
        if slug is None:                                     # known already under its title?
            slug = next((f.stem for f in sorted(DATA.glob("*.json")) if _key(json.loads(f.read_text(encoding="utf-8"))["title"]) == _key(about.get("title", ""))), None)
        key = hashlib.sha1(path.read_bytes()).hexdigest()[:12]
        if slug:
            tune = Tune(slug)
            return cls(d, tune.clock, about, slug, tune, key, tune.beats)
        s = cls(d, Time(0, 0.5), about, None, None, key)     # no data file yet: find the grid here
        bpm, first = s.cached("grid", lambda: _grid(d))
        s.clock = Time(first, 60 / bpm)
        return s


def _grid(d):
    from ..understand import bar, grid
    bpm, beat0 = grid(d)
    return bpm, float(bar(d, bpm, beat0)[0])


def _key(title):
    return re.sub(r"[^a-z0-9]+", "", re.sub(r"\(.*?\)|\bfeat\b.*", "", title.lower()))


def find(name, title) -> Path:
    """The learned zip of a song; the newest measurement if there are several."""
    good, seen = [], []
    for root in LEARNED:
        for f in sorted(root.rglob("*.zip")) if root.is_dir() else ():
            try:
                with np.load(f) as z:
                    if not {"about", "fine", "notes"} <= set(z.files):
                        continue
                    about = json.loads(str(z["about"]))
            except (OSError, ValueError, KeyError, zipfile.BadZipFile):
                continue
            seen.append(about.get("title") or f.stem)
            if _key(title) and (_key(title) in _key(about.get("title", "")) or _key(title) in _key(f.stem)):
                good.append((int(about.get("version", 1)), f.stat().st_mtime, f))
    if not good:
        raise SystemExit(f"No learned zip for '{name}'. There are: {', '.join(sorted(set(seen))) or 'none'}. Give the path of the zip instead, or set DESK_SONGS to its folder.")
    return max(good)[2]


def _stems(d):
    """{name: arrays} of the instruments that were measured apart and are really there."""
    got = {k: v for k, v in (d.get("stem") or {}).items() if k in STEMS and "fine" in v}
    top = max((float(np.max(v["fine"])) for v in got.values()), default=0)
    return {k: got[k] for k in STEMS if k in got and np.quantile(got[k]["fine"].max(1), .98) > top - 40}
