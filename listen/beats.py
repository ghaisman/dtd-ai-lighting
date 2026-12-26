"""The live beat and bar: a neural beat detector (beat_net) read by a steady line (beat_line).

After a cut to another song the network keeps hearing the old beat for a while: its
memory is several seconds long. So whenever the sound changes character, or beats it
was sure of fade, a second copy starts from nothing just after the change and gives
a second opinion. It takes over only if the line being followed makes no sense to it
and it hears another tempo; a breakdown or a drop in the same song therefore rarely
costs more than a little CPU.
"""
from __future__ import annotations

from collections import deque
from dataclasses import replace

import numpy as np

from .beat_line import LASTING, START, Evidence, Line, octave
from .beat_net import FPS, N, STEP, Mel, Net
from .types import SR, Grid

NEW, OLD = FPS, 2 * FPS   # the last second is compared with the two before it
CHANGE = 0.6              # how different (rms over bands, in log units, loudness aside) counts as a change
FADED = 4.0               # beats scoring less than this on average are fading
LOOK_BACK = 3 * FPS       # frames searched for the moment of change
TRIAL = 5.0               # seconds the second opinion may take
CONVINCED = 1.6           # seconds of evidence it needs
OVERRULE = 3.0            # how much stronger its own line must be than the followed one
CERTAIN = 4.0             # score per beat that line must have
SAME = 0.04               # tempos closer than this are no proof of another song
MOST = 3                  # network steps in one push, which bounds how long a push can take
PAUSE = FPS // 2          # frames of silence that are a pause and not a gap between notes
NOTHING = -9.0            # the network's score where there is surely no beat
TAP_LASTS = 25.0          # seconds a tap counts
TOLD = 1.0                # after hearing of a new song, seconds until the second opinion starts
EXPECTED = 10.0           # and until it is believed no more easily than usual


class Ear:
    """The network and what it has heard."""

    def __init__(self):
        self.net, self.ev = Net(), Evidence()

    def reset(self):
        self.net.reset()
        self.ev.reset()

    def hear(self, t, mel):
        self.ev.frame(t, *self.net.step(mel))


class BeatTracker:
    def __init__(self):
        self.ear, self.second = Ear(), Ear()
        self.line = Line()
        self.reset()

    def reset(self):
        """Another song started: forget the old one."""
        self.mel = Mel()
        self.ear.reset()
        self.line.reset()
        self.past = deque(maxlen=NEW + OLD + LOOK_BACK)       # (time, frame, how much changed there)
        self.todo = None                                      # what the second ear has yet to hear; None = not listening
        self.began = -99.0                                    # when it started
        self.told = None                                      # when we heard that another song starts
        self.heard = 0.0                                      # audio time
        self.silent = False
        self.taps = []
        self.steady = False                                   # beats were clear, so fading would mean something

    def push(self, x, t):
        if self.line.tapped and t > self.taps[-1] + TAP_LASTS:
            self.line.tapped = self.line.pinned = False
        self.heard = t
        frames = self.mel.push(x)
        end = t - (len(self.mel.buf) - N // 2) / SR           # centre of the next frame still to come
        for i, m in enumerate(frames):
            at = end - (len(frames) - i) * STEP / SR
            if self.mel.hush > PAUSE:
                self.silence(at)
                continue
            if self.silent:
                self.silent = False
                self.ear.reset()
                self.past.clear()
            self.past.append([at, m, 0.0])
            self.ear.hear(at, m)
            self.line.follow(self.ear.ev)
            if self.todo is not None:
                self.todo.append((at, m))
            if self.told is not None and at > self.told + EXPECTED:
                self.told = None
            if self.changed(at) or self.told is not None and self.began < self.told and at > self.told + TOLD:
                self.ask_again(at)
        if self.todo is not None:
            for _ in range(min(len(self.todo), MOST - len(frames))):
                self.second.hear(*self.todo.popleft())
            self.compare(t)

    def next_song(self):
        """Another song starts about now, a player says. The old beat stands until there is
        a better one, but it no longer has to be much better."""
        self.told = self.heard
        self.line.doubt(self.heard)

    def silence(self, now):
        """Nothing plays: no beats, and what comes next starts fresh."""
        self.silent, self.todo = True, None
        self.ear.ev.frame(now, NOTHING, NOTHING)
        self.line.follow(self.ear.ev)
        if self.mel.hush > 3 * FPS:
            self.line.reset()

    def changed(self, now):
        """Notes how much the sound changed a second ago. True if it is time for a second opinion."""
        if len(self.past) < NEW + OLD:
            return False
        mels = np.array([p[1] for p in list(self.past)[-NEW - OLD:]])
        d = mels[OLD:].mean(0) - mels[:OLD].mean(0)
        self.past[-NEW - 1][2] = float(d.std())
        if now < self.began + 4:
            return False
        peak = [p[2] for p in list(self.past)[-NEW - 6:-NEW]]
        faded = self.steady and self.line.fit < FADED
        self.steady = self.line.fit > FADED + (0.0 if self.steady else 0.7)
        return faded or (peak[0] > CHANGE and peak[0] == max(peak))

    def ask_again(self, now):
        """Start the second ear at the biggest change of the last seconds."""
        self.began = now
        recent = list(self.past)[-NEW - LOOK_BACK:]
        start = max(range(len(recent)), key=lambda i: recent[i][2])
        self.todo = deque((at, m) for at, m, _ in recent[start:])
        self.second.reset()

    def compare(self, t):
        if self.todo:
            return
        beat, period = self.second.ev.best()[:2]
        if self.second.ev.held > CONVINCED and self.line.gain(self.second.ev, OVERRULE, CERTAIN):
            if self.told is not None or self.is_new_song(period):
                self.line.adopt(self.second.ev, beat, period)
                self.ear, self.second = self.second, self.ear
                self.todo = self.told = None
            elif not octave(period, self.line.period):        # enough if the first ear comes to agree
                self.line.contrary = max(self.line.contrary, LASTING)
        if t > self.began + TRIAL:
            self.todo = None

    def is_new_song(self, period):
        """The second ear has heard too little to tell the beat from the off-beat, or from twice
        or half of it, so only another tempo counts. Taps are a person's, and off by more."""
        old = self.line.period
        return not octave(period, old) and abs(period - old) > (0.1 if self.line.pinned else SAME) * old

    def tap(self, t):
        """A person taps the beat. From the third tap on it counts, and if it corrects the
        tracker, nothing the network hears in this song overrules it for a while."""
        if self.taps and t - self.taps[-1] < 0.2:
            return                                            # the button bounced
        if self.taps and t - self.taps[-1] > 2.5:
            self.taps = []
        self.taps = self.taps[-11:] + [t]
        if len(self.taps) < 3:
            return
        gaps = np.diff(self.taps)
        beat = np.r_[0, np.cumsum(np.rint(gaps / np.median(gaps)))]
        period, start = np.polyfit(beat, self.taps, 1)
        near, ev = start + beat[-1] * period, self.ear.ev
        # fingers are a little off: take what the network hears there, if anything
        if ev.held:
            heard = ev.best((near, period, 0.08, 0.06))
            if heard[2] * heard[1] > START:
                near, period = heard[:2]
        if not self.line.same(near, period):
            self.line.adopt(ev, near, period)
            self.line.pinned = True
        self.line.tapped = True

    def grid(self, t) -> Grid:
        g = self.line.grid(t)
        if self.line.tapped:                  # worth less with time unless the network hears it too
            floor = 0.0 if self.silent else 0.9 * 0.98 ** (t - self.taps[-1])
            return replace(g, source="tap", confidence=max(g.confidence, floor))
        return g
