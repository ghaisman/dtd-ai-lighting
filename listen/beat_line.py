"""Fits a steady beat and a bar to the network's scores.

A beat is a straight line in time: t = phase + k * period. For a fine grid of such
lines `Evidence` keeps a leaky sum of the network's beat score at the moments each
line predicts. Lines that hit every beat and nothing else win; half tempo misses
beats, double tempo collects penalties between them. `Line` follows the winner as one
continuous line that is nudged, never jerked; which beat is the bar's first is a
leaky vote of the downbeat score over the four places in the bar.
"""
from __future__ import annotations

import numpy as np

from .beat_net import FPS
from .types import Grid

FINE = 0.002         # relative spacing of the tempos tried
PERIODS = np.exp(np.arange(np.log(60 / 200), np.log(60 / 60), FINE))
PHASES = 64
USUAL = 60 / 125     # where counting is most natural, for songs that could be counted at two speeds
TASTE = 2.0          # how much that weighs, in score per second one octave away from it
LATE = -0.012        # where the network's peak sits relative to the beat, seconds
BIAS = -3.0          # network score that says neither beat nor no beat
CLIP = 5.0           # the most one frame may say for or against
MEMORY = 3.0         # seconds of evidence the search looks back on
HISTORY = 16 * FPS   # frames kept for fine timing
FIT_MEMORY = 24.0    # beats the fine timing looks back on
BAR_MEMORY = 48.0    # beats of downbeat votes kept
SPREAD = 14.0        # lead in votes that makes one count of the bar e times as likely as another
MARGIN = 1.3         # how much better another line must be to take over
LASTING = 25.0       # total gain (score per second x seconds) another line needs to replace an established one
OCTAVE = 2.5         # times that to count the same song at half or double speed, which looks worse than it is wrong
RELIEF = 5.0         # how fast that is forgotten while this line is the better one
FREE = 8.0           # seconds in which a new line gives way without that; it is established after three times as long
SETTLED = 8          # beats until a new line gets the whole margin
START = 1.0          # score per beat a line needs to be believed
ENOUGH = 1.2         # seconds of evidence needed to judge


def chance(x):
    """Log odds to probability. The odds used below match how often dev clips and song starts
    came out right, and keep noise, pads and random hits under 0.6."""
    return float(1 / (1 + np.exp(-x)))


def taste(period):
    """Score per second a tempo loses for being an unusual way to count."""
    return -TASTE * np.log2(period / USUAL) ** 2


def octave(a, b):
    """Is one period roughly twice the other?"""
    return b > 0 and 0.86 < abs(np.log2(a / b)) < 1.14


class Evidence:
    def __init__(self):
        self.frames = (PERIODS * FPS / PHASES)[:, None]            # network frames per phase step
        reach = int(1 / self.frames.min()) + 1
        self.near = np.arange(-reach, reach + 2)
        self.rows = np.arange(len(PERIODS))[:, None]
        self.taste = taste(PERIODS)[:, None].astype(np.float32)
        self.reset()

    def reset(self):
        self.sum = np.zeros((len(PERIODS), PHASES), np.float32)
        self.held = 0.0                                            # seconds of evidence in the sum
        self.score = np.full((2, HISTORY), -CLIP, np.float32)      # beat, downbeat; newest last
        self.now = 0.0                                             # time of the newest score

    def frame(self, t, beat, down):
        """Network scores of the frame centred on time t."""
        self.now = t = t - LATE
        self.score[:, :-1] = self.score[:, 1:]
        self.score[:, -1] = beat - BIAS, down - BIAS
        keep = np.exp(-1 / FPS / MEMORY)
        self.sum *= np.float32(keep)
        self.held = self.held * keep + 1 / FPS
        # add the score to every line with a beat within a frame of t, less the further off it is
        at = t / PERIODS % 1 * PHASES
        cell = np.floor(at)[:, None].astype(int) + self.near
        off = np.abs(cell - at[:, None]) * self.frames
        self.sum[self.rows, cell % PHASES] += np.clip(beat - BIAS, -CLIP, CLIP) * np.maximum(0, 1 - off)

    def best(self, near=None):
        """The strongest line: its latest beat, period, and score per second.
        near = (t, period, slack in t, relative slack in period) limits the choice; if that
        leaves none, the score is -inf."""
        s = self.sum + self.taste * self.held
        if near:
            t, period, dt, dp = near
            away = np.abs((t / PERIODS[:, None] - np.arange(PHASES) / PHASES + 0.5) % 1 - 0.5) * PERIODS[:, None]
            s = np.where((away <= dt) & (np.abs(PERIODS[:, None] / period - 1) <= dp), s, -np.inf)
        i, j = np.unravel_index(int(s.argmax()), s.shape)
        p = PERIODS[i]
        score = float(self.sum[i, j]) if s[i, j] > -np.inf else -np.inf
        return (j / PHASES + np.floor(self.now / p - j / PHASES)) * p, p, score / self.held

    def of(self, t, period):
        """Score per second of the line through a beat at t."""
        i = int(np.clip(round(np.log(period / PERIODS[0]) / FINE), 0, len(PERIODS) - 1))
        i = np.arange(max(0, i - 3), min(len(PERIODS), i + 4))
        t += round((self.now - t) / period) * period
        j = np.rint(t / PERIODS[i] % 1 * PHASES).astype(int)
        return float(max(self.sum[i, (j + d) % PHASES].max() for d in (-2, -1, 0, 1, 2))) / max(self.held, 1e-9)

    def at(self, times, row=0, reach=0):
        """Highest score within `reach` frames of each time."""
        k = np.rint((np.asarray(times) - self.now) * FPS).astype(int) + HISTORY - 1
        k = k[:, None] + np.arange(-reach, reach + 1)
        return np.where((k >= 0) & (k < HISTORY), self.score[row, np.clip(k, 0, HISTORY - 1)], -CLIP).max(1)

    def recent(self, t, period):
        """Mean score of a line's last four beats."""
        t += np.floor((self.now - t) / period) * period
        return float(np.clip(self.at(t - np.arange(4) * period), -CLIP, CLIP).mean())


class Line:
    def __init__(self):
        self.index = self.given = 0           # number of the beat at t, and of the last one told
        self.reset()

    def reset(self):
        self.index = self.given + 1
        self.t = self.period = 0.0            # latest beat that has been heard out; period 0 = no beat
        self.first = 0                        # number of some downbeat, modulo 4
        self.votes = np.zeros(4)              # downbeat evidence by index % 4
        self.fit = 0.0                        # how well the last beats were heard, -CLIP..CLIP
        self.clear = 0.0                      # the same without the ceiling: about 4 for noise, 10 for a plain beat
        self.beats = 0                        # beats since this line was adopted
        self.since = 0.0                      # time this line was adopted
        self.contrary = 0.0                   # gain of another line over this one, summed up
        self.tapped = self.pinned = False     # a person tapped it; and against what the network heard

    def grid(self, t):
        if not self.period:
            return Grid(index=self.index)
        k = int(np.floor((t - self.t) / self.period + 1e-6))
        # a beat already given out that a nudge moved a little into the future stays given out
        if self.index + k == self.given - 1 and (t - self.t) / self.period - k > 0.75:
            k += 1
        self.given = self.index + k
        return Grid(t=self.t + k * self.period, period=self.period, index=self.index + k,
                    beat_in_bar=(self.index + k - self.first) % 4, source="live",
                    confidence=chance(0.7 * self.clear + 0.25 * np.log1p(min(self.beats, 32)) - 3.9),
                    bar_confidence=float(1 / np.exp((self.votes - self.votes[self.first]) / SPREAD).sum()))

    def doubt(self, now):
        """Treat this line as one just found."""
        self.beats, self.since, self.tapped, self.pinned = 0, now, False, False

    def same(self, t, period):
        """Is this the line already followed? A new line is held to it more strictly."""
        slack = 1.0 if self.beats >= SETTLED else 0.4
        return bool(self.period) and abs(period / self.period - 1) < 0.02 * slack and \
            abs((t - self.t) / self.period % 1 - 0.5) > 0.5 - 0.1 * slack

    def follow(self, ev):
        """Take in the newest frame of evidence."""
        while self.period and ev.now > self.t + 1.15 * self.period:
            self.advance(ev)
        if not self.pinned:
            gain = self.gain(ev, 1 + (MARGIN - 1) * min(1, self.beats / SETTLED))
            self.contrary = max(0.0, self.contrary + (gain or -RELIEF) / FPS)
            t, period = ev.best()[:2]
            need = LASTING * (OCTAVE if octave(period, self.period) else 1)
            if gain and self.contrary >= need * np.clip((ev.now - self.since - FREE) / FREE / 2, 0, 1):
                self.adopt(ev, t, period)

    def gain(self, ev, margin, least=START):
        """How much stronger the strongest line is than this one, in score per second; 0 = no reason to change."""
        t, p, score = ev.best()
        if ev.held < ENOUGH or score * p < least or self.same(t, p):
            return 0.0
        if not self.period:
            return score
        if ev.recent(t, p) < max(START, ev.recent(self.t, self.period)):
            return 0.0
        return max(0.0, score + taste(p) - taste(self.period) - margin * max(0.0, ev.of(self.t, self.period)))

    def adopt(self, ev, t, period):
        """Follow another line, and count its bar from what has been heard so far."""
        self.tapped = self.pinned = False
        self.put(ev.now, t, period)
        back = np.arange(int(min(HISTORY / FPS, ev.held * 2) / period))[::-1]
        self.votes[:] = 0
        for k, d in zip(back, ev.at(t - back * period, 1, 1)):
            self.vote(self.index - k, d)
        self.first = int(self.votes.argmax())
        self.fit = self.clear = ev.recent(t, period)
        self.refine(ev)

    def put(self, now, t, period):
        """Continue on the line through a beat at t; the beat count only goes up."""
        t += np.floor((now - t) / period) * period
        old = self.grid(now)
        near = old.period and abs((t - old.t) / period - round((t - old.t) / period)) < 0.25
        self.index = old.index + (round((t - old.t) / period) if near else 1)
        self.t, self.period, self.contrary = t, period, 0.0
        if not near:
            self.beats, self.since = 0, now

    def vote(self, index, down):
        self.votes *= 1 - 1 / BAR_MEMORY
        self.votes[index % 4] += down

    def advance(self, ev):
        """The next beat has been heard: count it, vote, and nudge the line."""
        self.t += self.period
        self.index += 1
        self.beats += 1
        b, d = (float(ev.at([self.t], row, 1)[0]) for row in (0, 1))
        self.fit += (np.clip(b, -CLIP, CLIP) - self.fit) / 4
        self.clear += (max(b, -CLIP) - self.clear) / 6
        self.vote(self.index, d)
        if self.votes.max() > self.votes[self.first] + 2:
            self.first = int(self.votes.argmax())
        self.refine(ev)

    def refine(self, ev):
        """Weighted straight-line fit through the score peaks near the last beats."""
        k = -np.arange(int((HISTORY - 5) / FPS / self.period))
        f = (self.t + k * self.period - ev.now) * FPS + HISTORY - 1
        c = np.rint(f).astype(int)
        ok = (c >= 3) & (c < HISTORY - 3)
        k, f, c = k[ok], f[ok], c[ok]
        near = ev.score[0][c[:, None] + np.arange(-2, 3)]
        w = np.clip(near.max(1), 0, CLIP) * np.exp(k / FIT_MEMORY)
        if (w > 0).sum() < 3:
            return
        c = c + near.argmax(1) - 2
        l, y, r = (ev.score[0][c + d] for d in (-1, 0, 1))
        bend = np.minimum(l - 2 * y + r, -1e-3)
        e = (c + np.clip((l - r) / 2 / bend, -0.5, 0.5) - f) / FPS      # seconds each peak is later than the line
        A = np.stack([np.ones(len(k)), k], 1)
        pull = np.diag([5.0, 150.0])                               # keeps a thin fit near the old line
        a, b = np.linalg.solve((A * w[:, None]).T @ A + pull, (A * w[:, None]).T @ e)
        limit = 0.005 if self.beats >= SETTLED else 0.02
        self.t += a
        self.period *= 1 + np.clip(b / self.period, -limit, limit)
