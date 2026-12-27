"""What is known: a folder with two small files for each song.

    known/<artist-title>-<id>.json      to read, and to correct by hand: drops, parts, holes, where bar 1 is
    known/<artist-title>-<id>.npz       what was measured, for finding the place in the song and for learning more of it

To correct a song, change the .json and write "corrected": true into it; then nothing overwrites it. To forget one,
delete both files, or use the desk, or `python -m know forget "title"`.
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import time
from pathlib import Path

import numpy as np

from choreo.songs.measure import FLOOR
from choreo.songs.tune import Time
from listen.song_titles import _artist, _split, _title

from . import trace

log = logging.getLogger("know")
FOLDER = Path(__file__).resolve().parents[1] / "known"
VERSION = 1                 # of how songs are understood: raise it, and all that were understood in an older way are gone through again
SAME_S = 1.5                # two songs of one name are one song if their lengths differ by less
ALL = 0.96                  # part of a song that makes it fully known: beginnings and ends get lost
BY_HAND = ("drops", "parts", "holes", "walls", "beats", "counts", "bpm", "bars", "end")


def key(title, artist, seconds):
    """A short name that stays the same for the same song."""
    return hashlib.sha1(f"{title}|{artist}|{round(seconds)}".lower().encode()).hexdigest()[:8]


def words(title, artist=""):
    """(artist words, title words, words that tell versions apart) -> for comparing."""
    a, t = _split(title)
    core, extra = _title(t if a else title)
    return _artist(f"{a} {artist}"), core, extra


class Known:
    """One song, and answers about any moment in it. Seconds in the song everywhere."""

    def __init__(self, d: dict, path: Path):
        self.d, self.path, self.id = d, path, d["id"]
        self.title, self.artist, self.seconds = d["title"], d["artist"], d["seconds"]
        self.words = words(self.title, self.artist)
        self.heard = d.get("heard") or [[0.0, self.seconds]]
        self.share = sum(b - a for a, b in self.heard) / max(1.0, self.seconds)
        self.drops = sorted(d.get("drops", []), key=lambda x: x["at"])
        self.parts, self.holes, self.end = d.get("parts", []), d.get("holes", []), d.get("end", self.seconds)
        self.bpm = float(d.get("bpm") or 0)
        pts = d.get("beats") or []
        self.grid = Time(pts[0][0], 60 / self.bpm, pts) if self.bpm > 0 and len(pts) >= 2 else None
        self.counts = d.get("counts") or [[0, 0]]
        self.energy = d.get("energy", [])
        self._finder = None

    @property
    def name(self):
        return f"{self.artist} - {self.title}" if self.artist else self.title

    @property
    def full(self):
        return self.share >= ALL

    def knows(self, at):
        return any(a <= at < b for a, b in self.heard)

    # ── time ──────────────────────────────────────────────────────────
    def beat(self, at) -> float:
        return self.grid.beat(at) if self.grid else at / 0.5

    def at(self, beat) -> float:
        return self.grid.pos(beat) if self.grid else beat * 0.5

    def in_bar(self, k: int) -> int:
        """Which beat of its bar beat number k is, 0 = the one."""
        first = next((f for b, f in reversed(self.counts) if b <= k), self.counts[0][1])
        return (k - first) % 4

    # ── finding the place ─────────────────────────────────────────────
    def finder(self):
        if self._finder is None:
            with np.load(self.path.with_suffix(".npz")) as z:
                self._finder = trace.Finder(trace.of({k: z[k].astype(np.float32) * 0.4 + FLOOR for k in ("fine", "kick")}), self.heard)
        return self._finder

    def rest(self):
        """The song is over: its measurements can leave memory."""
        self._finder = None

    def raw(self):
        with np.load(self.path.with_suffix(".npz")) as z:
            return {k: z[k] for k in z.files}


class Book:
    def __init__(self, folder=FOLDER):
        self.folder, self.songs, self.seen = Path(folder), {}, {}
        self.read()

    def read(self):
        """Takes in files that are new or were changed, and drops those that are gone."""
        files = {p: p.stat().st_mtime for p in self.folder.glob("*.json")} if self.folder.is_dir() else {}
        for p, when in files.items():
            if self.seen.get(p) != when:
                self.seen[p] = when
                try:
                    k = Known(json.loads(p.read_text(encoding="utf-8")), p)
                    if not p.with_suffix(".npz").exists():
                        raise ValueError("its .npz is missing")
                    self.songs[k.id] = k
                except Exception as e:  # noqa: BLE001 - one broken file, perhaps edited by hand, must not cost the others
                    self.songs = {i: s for i, s in self.songs.items() if s.path != p}
                    log.warning("%s can't be used: %s", p.name, e)
        for p in set(self.seen) - set(files):
            del self.seen[p]
            self.songs = {i: s for i, s in self.songs.items() if s.path != p}

    def find(self, title, artist="", seconds=0.0) -> list[Known]:
        """The songs a music app could mean, best first: several where one name was heard in several versions."""
        if not title:
            return []
        who, core, extra = words(title, artist)
        out = []
        for s in self.songs.values():
            who2, core2, extra2 = s.words
            if not core or core != core2 or extra != extra2 or who and who2 and not who & who2:
                continue
            if seconds > 0 and abs(seconds - s.seconds) > SAME_S:
                continue
            out.append(s)
        return sorted(out, key=lambda s: (-s.full, -s.share))

    def forget(self, i) -> bool:
        s = self.songs.pop(i, None)
        if s is None:
            return False
        self.seen.pop(s.path, None)
        for p in (s.path.with_suffix(".npz"), s.path):
            p.unlink(missing_ok=True)
        return True

    # ── writing, in the process that learns ───────────────────────────
    def write(self, i, about, raw, understood):
        """Saves a song. about: title, artist, seconds, from."""
        self.folder.mkdir(parents=True, exist_ok=True)
        old = self.songs.get(i)
        name = old.path if old else self.folder / f"{_slug(about['artist'] + ' ' + about['title'])}-{i}.json"
        d = {"id": i, "title": about["title"], "artist": about["artist"], "seconds": round(float(about["seconds"]), 3), "from": about.get("from", ""),
             "learned": time.strftime("%Y-%m-%d"), "version": VERSION, "corrected": False,
             "by_ear": len(raw["peaks_t"]) > 0, "heard": [[round(float(a), 2), round(float(b), 2)] for a, b in raw["heard"]]}
        d |= {k: v for k, v in understood.items() if k != "seconds"}
        if old and old.d.get("corrected"):
            d |= {k: old.d[k] for k in (*BY_HAND, "energy") if k in old.d} | {"corrected": True}
        d["note"] = "Seconds in the song. You may correct what is here: then write \"corrected\": true, and it stays as you leave it."
        _save(name.with_suffix(".npz"), lambda f: np.savez_compressed(f, **raw))
        _save(name, lambda f: f.write(_text(d).encode()))
        return name


def _slug(text):
    from choreo.songs.learn import slug
    return slug(text)


def _save(path, write):
    """Whole or not at all."""
    part = path.with_name(path.name + ".part")
    with open(part, "wb") as f:
        write(f)
    os.replace(part, path)


def _text(d):
    """JSON for people: a line for each thing, and for each drop and part."""
    one = lambda v: json.dumps(v, ensure_ascii=False)        # noqa: E731
    lines = []
    for k, v in d.items():
        if k in ("drops", "parts") and v:
            lines.append(f' {one(k)}: [\n  ' + ",\n  ".join(one(x) for x in v) + "\n ]")
        else:
            lines.append(f" {one(k)}: {one(v)}")
    return "{\n" + ",\n".join(lines) + "\n}\n"
