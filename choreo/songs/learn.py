"""Listens to songs once and writes down what a premade show needs to know about them.

    python -m choreo.songs.learn "rising tides" "2-step nassau"     then play these in Spotify, in any order,
                                                                    each from its beginning
    python -m choreo.songs.learn                 the next song that plays, whatever it is
    python -m choreo.songs.learn song.wav        or measure a file
    ... --mix                                    without taking the song apart: quick, but it hears far less

Makes learned/<song>.zip. It holds measurements (see measure.py) and the words that are sung, not the sound.
The first time it fetches what it needs to take songs apart (800 MB). Where that can't be had, it measures the mix.
"""
from __future__ import annotations

import argparse
import multiprocessing
import queue
import re
import signal
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

from listen.types import SR

from .clock import plain

OUT = Path(__file__).resolve().parents[2] / "learned"
EARLY = 5.0             # how far into the song it may be when we notice it
BEFORE = 8.0            # seconds of sound kept while waiting
JUMP = 1.2              # the player is elsewhere than expected by more than this: it was moved
GAP = 0.25              # no sound came for this long: that much silence goes in its place
SILENT = 1e-4
MOSTLY = 0.85           # songs often end before the length Spotify gives: going on after this much of one is its end
CLOSE = 12.0            # and so is a stop or a return to 0:00 this near to it


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:60] or "song"


def _clock(seconds):
    return f"{int(seconds) // 60}:{int(seconds) % 60:02d}"


class Take:
    """Sound and the player's news come in, the song from 0:00 on comes out."""

    def __init__(self, say=print, wanted=()):
        self.say, self.told = say, ""
        self.wanted = wanted            # names of the songs to wait for, none: any
        self.now = None                 # the latest PlayerInfo
        self.blocks, self.end = [], None        # sound, and when the last block came
        self.song = None                # the PlayerInfo it began with
        self.zeros = []                 # where the player's news put 0:00, on our clock
        self.ended = None               # when it ended, if the player said so
        self.start = 0.0                # when the first kept block began

    def tell(self, text):
        if text != self.told:
            self.told = text
            self.say(text)

    def sound(self, x, t):
        """A block that arrived at t."""
        if self.end is None:
            self.start = self.end = t - len(x) / SR
        late = t - len(x) / SR - self.end
        if late > GAP:
            self.blocks.append(np.zeros((int(late * SR), *x.shape[1:]), np.float32))
            self.end += late
        self.blocks.append(x)
        self.end += len(x) / SR
        while self.song is None and self.end - self.start > BEFORE and self.blocks:
            self.start += len(self.blocks.pop(0)) / SR

    def news(self, info):
        """True when the song is over."""
        self.now = info
        same = self.song is not None and (info.title, info.artist) == (self.song.title, self.song.artist)
        if self.song is None:
            if not info.playing or not info.title:
                self.tell(f"Ready. In Spotify, play {self._names()} from the beginning.")
            elif self.wanted and not any(plain(w) in plain(info.artist + info.title) or plain(w) in plain(info.title + info.artist) for w in self.wanted):
                self.tell(f"“{info.title}” is playing. Waiting for {self._names()}.")
            elif info.position < 0 or info.position > EARLY:
                self.tell(f"“{info.title}” is already running. Go back to its beginning, or play another song.")
            else:
                self.song, self.zeros = info, [info.t - info.position]
                self.tell(f"Listening to {info.artist} - {info.title}. Let it play to the end, and keep other sounds off.")
            return False
        length, zero = self.song.duration, info.t - info.position
        at = info.t - float(np.median(self.zeros))
        close = length > 0 and at > max(length - CLOSE, length * MOSTLY)
        if not same:
            if length > 0 and at > length * MOSTLY:
                self.ended = zero if 0 <= info.position < EARLY else info.t
                return True
            return self._again(f"The song was changed after {_clock(at)} of {_clock(length)}.")
        if not info.playing:
            if close:
                self.ended = info.t
                return True
            return self._again("It was paused.")
        if info.position >= 0 and abs(zero - np.median(self.zeros)) > JUMP:
            if close and info.position < EARLY:             # on repeat
                self.ended = zero
                return True
            if close and info.position > at:                # hurrying to the next song
                return False
            return self._again("It was moved.")
        if info.position >= 0:
            self.zeros.append(zero)
        return False

    def _names(self):
        return " or ".join(f"“{w}”" for w in self.wanted) or "the song"

    def tick(self, t):
        """True when the song must be over even without news of it."""
        return self.song is not None and self.song.duration > 0 and t - np.median(self.zeros) > self.song.duration + 0.3

    def _again(self, why):
        self.song = None
        self.tell(why + " Play it once more from the beginning.")
        return False

    def result(self):
        """The sound from 0:00 on: [samples] or [samples, 2]."""
        x = np.concatenate(self.blocks)
        skip = int((float(np.median(self.zeros)) - self.start) * SR)
        x = x[skip:] if skip >= 0 else np.pad(x, ((-skip, 0),) + ((0, 0),) * (x.ndim - 1))
        length = self.song.duration or len(x) / SR
        if self.ended is not None:                          # what follows is another song
            length = min(length, self.ended - float(np.median(self.zeros)))
        return x[:int(length * SR)]


def hear(wanted=(), clock=time.perf_counter):
    """(sound, about) of each of the wanted songs as they play, or of the next song."""
    from listen.player import PlayerWatcher
    if sys.platform == "win32":
        from soundserver import AudioCapture
    else:
        from input_capture import InputCapture as AudioCapture
    sound, news = queue.Queue(maxsize=4000), queue.Queue()
    # two channels where they can be had: what is wide and what sits in the middle helps to take a song apart
    capture = AudioCapture(sound) if sys.platform == "win32" else AudioCapture(sound, channels=2)
    player = PlayerWatcher(news.put)
    if not player.start():
        raise SystemExit("This computer can't tell what Spotify plays. Measure a file: python -m choreo.songs.learn song.wav")
    capture.start()
    wanted, last = list(wanted), None
    try:
        while True:
            take = Take(wanted=wanted)
            if last is not None and last.now is not None:       # what ended one song often began the next
                take.start, take.end, take.blocks = last.end - sum(map(len, last.blocks[-400:])) / SR, last.end, last.blocks[-400:]
                take.news(last.now)
            last = take
            _listen(take, sound, news, clock)
            s = take.song
            yield take.result(), {"title": s.title, "artist": s.artist, "duration": s.duration, "from": "listening"}
            wanted = [w for w in wanted if plain(w) not in plain(s.artist + s.title) and plain(w) not in plain(s.title + s.artist)]
            if not wanted:
                return
    finally:
        capture.stop()
        player.stop()


def _listen(take, sound, news, clock):
    shown, began = 0, clock()
    while True:
        try:
            take.sound(sound.get(timeout=0.1), clock())
        except queue.Empty:
            pass
        while not news.empty():
            if take.news(news.get()):
                return
        if take.tick(clock()):
            return
        if take.now is None and clock() - began > 4:
            take.tell(f"Ready. Open the Spotify app and play {take._names()} from the beginning.")
        if take.song is None:
            shown = 0
            continue
        at = int(clock() - np.median(take.zeros))
        if at // 15 > shown:
            shown = at // 15
            level = max((float(np.abs(b).max()) for b in take.blocks[-80:]), default=0)
            print(f"  {_clock(at)} of {_clock(take.song.duration)}" + ("   but there is no sound!" if level < SILENT else ""))


def read(path):
    import soundfile as sf
    try:
        x, rate = sf.read(path, dtype="float32", always_2d=True)
    except sf.LibsndfileError:                                      # .m4a: Macs can turn it into something readable
        wav = OUT / "converted.wav"
        subprocess.run(["afconvert", "-f", "WAVE", "-d", "LEI16", str(path), str(wav)], check=True)
        x, rate = sf.read(wav, dtype="float32", always_2d=True)
        wav.unlink()
    x = x[:, :2] if x.shape[1] > 1 else x[:, 0]
    if rate != SR:
        import soxr
        x = soxr.resample(x, rate, SR)
    return x, {"title": Path(path).stem, "artist": "", "duration": len(x) / SR, "from": "file"}


# ── measuring ─────────────────────────────────────────────────────────────

def study(x, about, path, leave_out=(), told=None):
    """Measures it and writes the zip, again after every step: whatever happens later, that much is kept.
    `told` hears the name of each step as it begins: "mix", "apart", "drums", "words"."""
    from . import measure, separate, words
    told = told or (lambda step: None)
    say = lambda text: print(text, flush=True)      # noqa: E731
    told("mix")
    n = measure.Notes(x, about)
    n.write(path)

    def step(name, do):
        if name in leave_out:
            return None
        told(name)
        try:
            return do()
        except Exception as e:  # noqa: BLE001 - what is measured so far is worth more
            say(f"  This step didn't work and is left out: {WHAT[name]} ({type(e).__name__}: {e})")
            return None

    def apart():
        stems = separate.separate(x if x.ndim == 2 else np.stack([x, x], 1), say)
        for name in measure.STEMS:
            n.stem(name, stems[name])
        n.write(path)
        return stems["drums"].copy(), stems["vocals"].copy()        # let go of the rest

    def drums():
        for name, y in separate.split_drums(kept[0], say).items():
            n.stem(name, y)
        n.write(path)

    def sung():
        n.about["words"] = words.sung(kept[1], x, say)
        n.write(path)
        say(f"  heard {len(n.about['words'])} words")
    kept = step("apart", apart)
    if kept is not None:
        step("drums", drums)
        step("words", sung)


WHAT = {"mix": "measuring the mix", "apart": "taking the song apart", "drums": "taking the drums apart", "words": "listening for words"}


def _child(pipe, *a):
    signal.signal(signal.SIGINT, signal.SIG_IGN)            # Ctrl+C is for the one who waits
    study(*a, told=pipe.send)


def keep(x, about, leave_out=()):
    """study() in a process of its own, where even a crash costs no more than a step. The sound stays here meanwhile."""
    path = OUT / f"{slug(about['title'])}.zip"
    leave_out, tries = set(leave_out), 0
    while True:
        here, there = multiprocessing.Pipe(False)
        p = multiprocessing.get_context("spawn").Process(target=_child, args=(there, x, about, path, tuple(leave_out)), daemon=True)
        p.start()
        there.close()
        at = "mix"
        try:
            while True:
                at = here.recv()
        except EOFError:
            pass
        except KeyboardInterrupt:
            p.kill()
            print("\nStopped." + (" What was measured until now is kept." if at != "mix" else ""))
            return path if at != "mix" else None
        p.join()
        if p.exitcode == 0:
            return path
        if at == "words":                               # the last step: everything else is written already
            print("  Listening for words ended all of a sudden. They are left out, everything else is there.")
            return path
        tries += 1
        print(f"  {WHAT[at][0].upper() + WHAT[at][1:]} ended all of a sudden (code {p.exitcode}; often there is too little memory: quit other apps).")
        if at == "mix" and tries > 1:
            study(x, about, path, ("apart",))
            return path
        again = at == "mix" or at == "apart" and tries == 1         # memory may be free by now
        leave_out |= set() if again else {at}
        print("  Trying again" + ("." if again else " without it.") + " The recording is still there.")


def prepare():
    """Fetches what later steps need, before anybody plays a song. Returns the steps to leave out."""
    from . import separate, words
    without = []
    print("Looking for the tools that take songs apart ...")
    for step, get in (("apart", lambda: separate.fetch(separate.SONG)), ("drums", lambda: separate.fetch(separate.DRUMS)), ("words", words.ready)):
        try:
            if get() is False:
                without.append(step)
        except Exception as e:  # noqa: BLE001 - no internet, no room: the mix can still be measured
            print(f"  Can't get what is needed for {WHAT[step]} ({type(e).__name__}). Going on without; it is tried again next time.")
            without.append(step)
    return without


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", nargs="*")
    ap.add_argument("--mix", action="store_true")
    a = ap.parse_args()
    OUT.mkdir(exist_ok=True)
    without = ["apart"] if a.mix else prepare()
    files = [w for w in a.what if Path(w).is_file()]
    songs = (read(f) for f in files) if files else hear(a.what)
    takes = []
    try:
        for x, about in songs:
            if float(np.abs(x).max(initial=0)) < SILENT:
                print(f"“{about['title']}”: there was no sound. On a Mac, try: python mac_audio.py test")
                continue
            print(f"Got “{about['title']}”, {_clock(len(x) / SR)}." + ("" if x.ndim == 2 else " (one channel)"))
            takes.append((x, about))                # measured when all are in: it keeps the whole computer busy
    except KeyboardInterrupt:
        print("\nNo more listening.")
    if not takes:
        raise SystemExit("Nothing to measure.")
    if not a.mix and "apart" not in without:
        print("Now it is taken apart and measured, which takes a few minutes for each song. The music can stop; keep the lid open.")
    else:
        print("Measuring, half a minute...")
    paths = []
    while takes:
        x, about = takes.pop(0)
        if len(takes) or paths:
            print(f"“{about['title']}”:")
        paths.append(keep(x, about, without))
    paths = [p for p in paths if p]
    if not paths:
        return
    print("Done:", *paths, sep="\n  ")
    if sys.platform == "darwin":
        subprocess.run(["open", "-R", *map(str, paths)], check=False)      # shows them in the Finder


if __name__ == "__main__":
    main()
