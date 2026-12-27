"""Learns every song that plays, once, and says from then on where in it we are.

Audio comes in from the sound thread (`sound`), news from the music app (`player`), both only noted down there; a thread
of its own does the rest a few times a second: it keeps the sound of the song that plays (in memory, never on disk),
finds the place in songs that are known, and when an unknown one is over hands its sound to another process (work.py).
"""
from __future__ import annotations

import logging
import threading
import time
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from listen.types import SR, PlayerInfo

from .book import ALL, VERSION, Book, Known
from .place import Placer
from .story import Place
from .tape import Tape
from .work import Work

log = logging.getLogger("know")
FROZEN_S = 3.0              # the thread hasn't looked for so long: what it found last no longer counts
STEP_S = 0.3                # how often the thread looks
JUMP_S = 1.2                # the app is elsewhere than expected by more than this: someone moved it
MARGIN_S = 1.0              # around a pause or a jump the app's news and the sound don't agree
LEAST_S = 45.0              # nothing is learned from less
LONGEST_S = 12 * 60.0       # longer things aren't songs, and memory ends somewhere: 64 MB
APP_S = 20.0                # without news for so long, the app is gone
QUIET, QUIET_S = 1e-3, 1.0  # silence this long is the border between two songs, when nobody tells
WAITING = 3                 # songs waiting to be worked on, at most
LATE_S = 0.25               # this thread or the beat tracker behind by more: the computer is short of time ...
REST_S = 3.0                # ... so nothing is worked on for a while,
PATIENT_S = 9.0             # but not for longer than this: then it goes on for a moment, busy or not
ZIPS_S = 30.0               # how often to look for new files
STUCK_S = 25.0              # a song of that name that doesn't fit for so long is another version
SURE = 0.7                  # the song tracker must be this sure


@dataclass
class Track:
    """What is playing, as far as anyone says, and which stretches of it were heard."""
    title: str = ""                         # "": nobody says
    artist: str = ""
    seconds: float = 0.0
    begun: float = 0.0
    zeros: list = field(default_factory=list)       # where the app's news put 0:00 since the last jump, on our clock
    since: float | None = None              # the stretch that is running began then; None: paused
    parts: list = field(default_factory=list)       # finished stretches: (from, to, time of 0:00)
    versions: list = field(default_factory=list)    # songs of that name
    tried: float = 0.0                      # seconds for which the current one didn't fit
    strange: bool = False                   # none of them fits
    known: float = 0.0                      # seconds in which it was known by ear
    done: bool = False                      # nothing is left to learn

    def zero(self):
        return float(np.median(self.zeros)) if self.zeros else self.begun


class Knower:
    def __init__(self, listener, folder=None, zips=None, learn=True):
        """listener: listen.service.Listener, or something that has its clock, song(), beats."""
        self.ears, self.learns = listener, learn
        self.book = Book(folder) if folder else Book()
        self.zips = Path(zips) if zips else None
        self.sounds, self.news = deque(maxlen=int(60 * SR / 512)), deque(maxlen=100)
        self.lock = threading.RLock()
        self.tape, self.placer, self.track, self.app = Tape(), Placer(), None, None
        self.jobs, self.work = [], None
        self.quiet, self.loud = 0.0, 0.0            # seconds of silence just now; when the last sound after silence began
        self.rest_until = self.rest_from = self.looked = self.failed = self.alive = 0.0
        self.tried = set()
        self.fresh = False                          # the song tracker doesn't know the newest songs yet
        self.off = 0.0                              # listener's time + off = time.perf_counter()
        self.late = 0.0
        self.halt = threading.Event()
        self.thread = threading.Thread(target=self._run, daemon=True, name="know")
        self.found, self.said = None, {}            # what place() and state() answer
        self.comes_next = None                      # (title, artist): see next_song

    # ── from other threads ────────────────────────────────────────────
    def sound(self, x, t):
        """A block, float32, that ended at the listener's time t."""
        self.sounds.append(((np.clip(x, -1, 1) * 32767).astype(np.int16), t))

    def player(self, info: PlayerInfo):
        """info.t is time.perf_counter()."""
        self.news.append(info)

    def next_song(self, title: str, artist: str = ""):
        """A place for whoever knows what comes after this song (Spotify's queue, say). Nobody does yet, and nothing uses it."""
        self.comes_next = title, artist

    def place(self, now: float) -> Place | None:
        """Which known song plays, and where in it at that moment (time.perf_counter())."""
        p = self.found                          # the lights ask this all the time and mustn't wait for the thread
        if p is None or time.perf_counter() - self.alive > FROZEN_S:
            return None
        song, at, t, rate, exact = p
        at += rate * (now - t)
        return Place(song, at, rate, exact) if song.knows(at) else None

    def _find(self) -> tuple | None:
        p, tr = self.placer, self.track
        if p.placed:
            return p.song, p.at, p.t + self.off, p.rate, True
        if tr and len(tr.versions) == 1 and not tr.strange and tr.since is not None and tr.zeros and tr.tried < 8:
            return tr.versions[0], 0.0, tr.zero() + self.off, 1.0, False
        return None

    def forget(self, i: str = "") -> str:
        """Forgets a song, or the one that plays. Returns what is wrong, "" if nothing is."""
        with self.lock:
            song = self.book.songs.get(i) if i else self._current()
            if song is None:
                return "no known song is playing" if not i else "no such song"
            if self.placer.song is song:
                self.placer.follow(None)
            self.book.forget(song.id)
            if self.track:
                self.track.versions = [v for v in self.track.versions if v is not song]
                self.track.done = True                          # not again right now
            self.fresh = True
            self.found = None
        log.info("Forgotten: %s", song.name)
        return ""

    def state(self) -> dict:
        """For the desk: in a few words, what is known. A few tenths of a second old."""
        return self.said

    def _say(self, now) -> dict:
        tr, p, song = self.track, self.placer, self._current()
        out = {"songs": len(self.book.songs), "working": self.work is not None, "id": song.id if song else "", "text": "", "placed": p.placed,
               "title": song.name if song else f"{tr.artist} - {tr.title}" if tr and tr.title and tr.artist and tr.since is not None else ""}
        if song:
            out["text"] = "Known song, finding the place in it"
            if p.placed:
                at = p.where(now - self.off)
                out["text"] = words(song, at) if song.knows(at) else "Learning the rest of this song"
        elif self.learns and tr and tr.since is not None and not tr.done and not self.quiet > QUIET_S:
            out["text"] = "Learning this song" if tr.title else "Learning, by ear"
        elif self.work is not None:
            out["text"] = "Going through the last song"
        return out

    def _current(self) -> Known | None:
        tr = self.track
        if self.placer.placed:
            return self.placer.song
        return tr.versions[0] if tr and tr.versions and not tr.strange and tr.since is not None and tr.tried < 8 else None

    # ── the thread ────────────────────────────────────────────────────
    def start(self):
        self.thread.start()

    def stop(self):
        self.halt.set()
        if self.work is not None:
            self.work.stop()

    def _run(self):
        due = time.perf_counter()
        while not self.halt.wait(max(0.0, due - time.perf_counter())):
            now = time.perf_counter()
            self.late = now - due
            due = max(due + STEP_S, now + 0.05)
            try:
                self.step(now)
            except Exception:  # noqa: BLE001 - the show goes on without it
                if now > self.failed + 30:
                    self.failed = now
                    log.exception("Learning songs: something went wrong.")

    def step(self, now):
        """Once every STEP_S."""
        self.alive = time.perf_counter()
        while self.sounds:
            x, t = self.sounds.popleft()
            self.tape.add(x, t)
            loud = np.abs(x[::4]).max(initial=0) > QUIET * 32767
            if loud and self.quiet > QUIET_S:
                self.loud = t - len(x) / SR
            self.quiet = 0.0 if loud else self.quiet + len(x) / SR
        self.off = self.ears.clock.offset or 0.0
        t = self.tape.end
        if t is None:
            return
        self.tape.listen()
        with self.lock:
            while self.news:
                self._news(self.news.popleft())
            if self.app and now - self.app.t > APP_S:
                self.app = None
            told = self.app is not None and self.app.playing and bool(self.app.title)
            if not told:
                self._by_ear(t)
            self._follow(t, now, told)
            tr = self.track
            keep = t - 12
            if tr and self.learns and not tr.done:
                keep = min([keep, *([tr.since] if tr.since is not None else []), *(a for a, _, _ in tr.parts)])
                if t - keep > LONGEST_S:
                    tr.done, tr.parts, keep = True, [], t - 12
            self.tape.cut(keep)
            self.found, self.said = self._find(), self._say(now)
        self._manage(now)

    # what the music app says
    def _news(self, info):
        old, self.app = self.app, info
        t = info.t - self.off
        tr = self.track
        if not info.title:
            return self._over(t)
        if tr is None or (tr.title, tr.artist, round(tr.seconds)) != (info.title, info.artist, round(info.duration)):
            if not info.playing and tr is not None and not tr.title:
                return                                              # an app that is paused while something else plays
            begun = t - info.position if info.position >= 0 else t
            self._over(min(t, begun) if begun > t - 10 else t)
            self.track = tr = Track(info.title, info.artist, info.duration, begun)
            self._name(tr)
            if not (info.artist and 40 < info.duration < LONGEST_S - 10):
                tr.done = True                                      # an advertisement, a mix, a talk
            self.placer.drop()
        if not info.playing:
            if tr.since is not None:
                self._cut(t - MARGIN_S)
                self.placer.drop()
            return
        zero = t - info.position if info.position >= 0 else None
        if tr.since is None:
            tr.zeros = [zero] if zero is not None else []
            tr.since = max(t - 0.3, tr.begun) if tr.parts or t - tr.begun > 10 else max(tr.begun, self.tape.start or 0.0)
        elif zero is not None and tr.zeros and abs(zero - tr.zero()) > JUMP_S:
            if old is not None and self._full(tr) and info.position < 5:
                return self._again(tr, zero)
            self._cut(t - MARGIN_S)
            tr.zeros, tr.since = [zero], t + 0.2
            self.placer.drop()
        elif zero is not None:
            tr.zeros = (tr.zeros + [zero])[-60:]

    def _again(self, tr, zero):
        """On repeat."""
        self._over(zero)
        self.track = new = Track(tr.title, tr.artist, tr.seconds, zero, [zero], zero)
        self._name(new)
        new.done = not new.versions                                 # it is being worked on right now
        self.placer.drop()

    def _name(self, tr):
        tr.versions = self.book.find(tr.title, tr.artist, tr.seconds) if tr.title else []

    # what the silences say, when no app does
    def _by_ear(self, t):
        tr = self.track
        if tr is not None and tr.title:
            if self.app is not None and self.quiet < QUIET_S and t - self.loud > 5 and tr.since is None:
                self._over(t)                                       # it is paused, and yet there is music: from somewhere else
            elif self.app is None:
                self._over(t)
            return
        if self.quiet == 0 and t - self.loud > 8 and self.book.songs and getattr(self.ears, "songs", self) is None:
            self.ears.relearn()                                     # nobody recognises songs by ear yet
        if self.quiet > QUIET_S:
            if tr is not None:
                self._over(t - self.quiet)
        elif tr is None:
            self.track = Track(begun=self.loud, zeros=[self.loud], since=max(self.loud, self.tape.start or 0.0))
        elif t - tr.begun > LONGEST_S:
            tr.done = True                                          # a mix: no telling where a song begins

    # keeping what was heard
    def _cut(self, t):
        tr = self.track
        if tr.since is not None and t - tr.since > 10:
            tr.parts.append((tr.since, t, tr.zero()))
        tr.since = None

    def _full(self, tr):
        parts = tr.parts + ([(tr.since, self.tape.end, tr.zero())] if tr.since is not None else [])
        return tr.seconds > 0 and sum(b - a for a, b, _ in parts) > ALL * tr.seconds - 1

    def _over(self, t):
        """The song is over, or it was changed: hand over what there is to learn."""
        tr, self.track = self.track, None
        self.placer.drop()
        if tr is None:
            return
        self.track = tr
        if tr.since is not None:
            self._cut(t)
        self.track = None
        self.placer.follow(None)
        if tr.done or not self.learns or not tr.parts:
            return
        if not tr.title:
            whole = t - tr.begun
            if whole < 60 or whole > LONGEST_S or tr.known > 0.3 * whole:
                return
            tr.seconds = whole
        parts, heard = [], 0.0
        for a, b, zero in tr.parts:
            b = min(b, zero + tr.seconds)
            a = max(a, zero)
            if b - a < 10:
                continue
            x, begun = self.tape.get(a, b)
            if len(x) and np.abs(x[::64].astype(int)).max() > 100:
                parts.append((begun - zero, x))
                heard += len(x) / SR
        old = None if tr.strange or not tr.versions else tr.versions[0]
        if old and old.full and old.d.get("by_ear", True):
            return
        if heard < LEAST_S or old and not self._more(old, parts):
            return
        if old and old.full and heard < ALL * tr.seconds - 2:
            return                                                  # only its sound marks are missing: from one piece
        name = tr.title or time.strftime("Unknown song, %d %B %H:%M")
        log.info("Heard %d of %d seconds of %s; learning it.", heard, tr.seconds, name)
        self.jobs.append({"title": name, "artist": tr.artist, "seconds": tr.seconds, "from": self.app.app if tr.title and self.app else "by ear",
                          "id": tr.versions[0].id if tr.versions else "", "parts": parts})
        del self.jobs[:-WAITING]

    @staticmethod
    def _more(old, parts):
        """Is there anything new in it?"""
        if old.full:
            return True
        new = sum(sum(not old.knows(at + s) for s in range(int(len(x) / SR))) for at, x in parts)
        return new > 8

    # following
    def _follow(self, t, now, told):
        tr, p = self.track, self.placer
        if tr is None or tr.since is None:
            return
        if told and tr.title:
            if not tr.versions or tr.strange:
                return
            if p.song not in tr.versions:
                p.follow(tr.versions[0])
            guess = (lambda x, z=tr.zero(): x - z) if tr.zeros else None
            if p.step(self.tape, tr.since, guess):
                tr.tried = 0.0
                if p.song is not tr.versions[0]:
                    tr.versions.sort(key=lambda v: v is not p.song)
                if p.song.full and p.song.d.get("by_ear", True):
                    tr.done = True
            elif self.quiet == 0 and t - tr.since > 4:
                tr.tried += STEP_S
                if len(tr.versions) > 1 and tr.tried % 3 < STEP_S:          # another version of that name?
                    p.follow(tr.versions[(tr.versions.index(p.song) + 1) % len(tr.versions)])
                if tr.tried > STUCK_S:
                    log.info("%s sounds different from the one that is known: learning it as another version.", tr.title)
                    tr.strange = True
            return
        song = self.ears.song()
        known = self._heard_as(song) if song.key and song.confidence >= SURE else None
        if known is None:
            if not p.placed or song.key and self._heard_as(song) is not p.song:
                p.drop()
            elif not p.step(self.tape, tr.since, None, p.rate, by_ear=True):
                p.drop()
            return
        tr.known += STEP_S
        if p.song is not known:
            p.follow(known)
        guess = lambda x: song.at(x + self.off)          # noqa: E731
        if p.placed and abs(p.where(t) - guess(t)) > 0.15:
            p.drop()                                                # it was moved: the tracker follows by itself
        p.step(self.tape, tr.since, guess, song.rate, near=0.05, reach=0.3, by_ear=True, proven=song.status == "locked")

    def _heard_as(self, song):
        """Which of our songs the song tracker means."""
        if song.key.startswith("known:"):
            return self.book.songs.get(song.key[6:])
        found = self.book.find(song.title.rsplit(".", 1)[0] if song.title[-4:-3] == "." else song.title)
        return found[0] if found else None

    # working
    def _manage(self, now):
        if now - self.rest_from > PATIENT_S + REST_S:
            self.rest_from = now                                    # this rest, or whatever has passed since the last one, is over
        if (self.late > LATE_S or self._behind()) and now - self.rest_from < PATIENT_S:
            self.rest_until = min(now + REST_S, self.rest_from + PATIENT_S)
        if self.work is not None:
            self.work.rest(now < self.rest_until)
        elif self.jobs and now > self.rest_until:
            self.work = Work(self.book.folder, self.jobs.pop(0), self._learned)
        elif now > self.looked + ZIPS_S:
            self.looked = now
            with self.lock:
                self.book.read()                                    # someone may have corrected a file
                self._refresh()
                job = self._old_work() if self.learns else None
            if job:
                self.work = Work(self.book.folder, job, self._learned)
        if self.fresh and hasattr(self.ears, "relearn"):
            self.fresh = False
            self.ears.relearn(self.app is not None and self.app.playing)

    def _behind(self):
        q = getattr(getattr(self.ears, "beats", None), "_q", None)
        return q is not None and q.qsize() * 512 / SR > 2 * LATE_S

    def _old_work(self):
        """When there is nothing else to do: a song measured with `python -m choreo.songs.learn` that isn't known yet, or one
        that was understood by an older version of this program. Each is tried once, whatever comes of it."""
        used = {s.d.get("from") for s in self.book.songs.values()} | self.tried
        for z in sorted(self.zips.glob("*.zip")) if self.zips is not None and self.zips.is_dir() else ():
            if z.name not in used:
                self.tried.add(z.name)
                return {"zip": str(z)}
        for s in self.book.songs.values():
            if s.d.get("version", 0) < VERSION and s.id not in self.tried:
                self.tried.add(s.id)
                return {"again": s.id}
        return None

    def _learned(self, i):
        """From the thread that waited for the process."""
        with self.lock:
            self.work = None
            if not i:
                return
            self.book.read()
            self.fresh = True
            song = self.book.songs.get(i)
            if song:
                log.info("Learned: %s, %d drops%s", song.name, len(song.drops), "" if song.full else f", {song.share:.0%} of it")
            self._refresh()

    def _refresh(self):
        """The song that plays may be among what is new."""
        tr = self.track
        if tr and tr.title and not tr.strange:
            now = self.placer.song
            self._name(tr)
            if now is not None and now not in tr.versions and not self.placer.placed:
                self.placer.follow(None)


def words(song, at) -> str:
    """"Known: 3 drops, next in 12 bars" """
    n = len(song.drops)
    if not n:
        return "Known: a song without a drop"
    drops = f"{n} drop" + "s" * (n > 1)
    coming = [i for i, d in enumerate(song.drops) if d["at"] > at]
    if not coming:
        return f"Known: {drops}, " + ("it is behind us" if n == 1 else "all behind us")
    bars = (song.beat(song.drops[coming[0]]["at"]) - song.beat(at)) / 4
    what = "" if n == 1 else "the last " if coming[0] == n - 1 else "next "
    return f"Known: {drops}, {what}in {bars:.0f} bars" if bars >= 1.5 else f"Known: {drops}, {what}now" if n > 1 else f"Known: {drops}, now"
