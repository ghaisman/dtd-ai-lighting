"""The live beat tracker, on made-up drum loops."""
import unittest
from functools import lru_cache

import numpy as np

from listen.beat_net import MODEL, Mel, Net
from listen.beats import BeatTracker
from listen.types import HOP, SR

RNG = np.random.default_rng(1)


def drum(kind):
    n = {"kick": 9000, "snare": 7000, "hat": 2500}[kind]
    t = np.arange(n) / SR
    if kind == "kick":
        return np.sin(2 * np.pi * (45 * t + 6 * (1 - np.exp(-t * 35)))) * np.exp(-t * 14)
    noise = RNG.standard_normal(n)
    if kind == "snare":
        return (0.5 * noise + 0.6 * np.sin(2 * np.pi * 190 * t)) * np.exp(-t * 22) * 0.6
    return np.diff(noise, prepend=0) * np.exp(-t * 70) * 0.2


@lru_cache(None)
def loop(bpm, seconds, start=0.0, root=55.0):
    """Four to the floor with a clap on 2 and 4 and a bass note and chord that change on the bar."""
    x = np.zeros(int(seconds * SR) + 20000, np.float32)
    kick, snare, hat = (drum(k) for k in ("kick", "snare", "hat"))
    p, k = 60 / bpm, 0

    def add(t, y, g=1.0):
        i = int(t * SR)
        x[i:i + len(y)] += g * y[:max(0, len(x) - i)]

    while start + k * p < seconds:
        t = start + k * p
        add(t, kick, 1.2 if k % 4 == 0 else 1.0)
        add(t + p / 2, hat, 1.5)
        add(t + p / 4, hat, 0.7)
        if k % 2:
            add(t, snare)
        if k % 4 == 0:
            f = root * 2 ** ([0, -4, 3, -2][k // 4 % 4] / 12)
            s = np.arange(int(4 * p * SR)) / SR
            add(t, sum(np.sign(np.sin(2 * np.pi * f * m * s)) for m in (1, 2, 3, 4.76)) * 0.06 * np.exp(-s))
        k += 1
    return (x[:int(seconds * SR)] / np.abs(x).max()).astype(np.float32)


def play(tracker, x, t0=0.0, each=None):
    for i in range(len(x) // HOP):
        t = t0 + (i + 1) * HOP / SR
        tracker.push(x[i * HOP:(i + 1) * HOP], t)
        if each:
            each(t, tracker.grid(t))
    return t0 + len(x) // HOP * HOP / SR


def off(g, start, period):
    """How far the grid's next beat is from the true one."""
    return (g.t + g.period - start + period / 2) % period - period / 2


class Beats(unittest.TestCase):
    def assertOn(self, g, start, bpm, ms=30, bar=True):
        p = 60 / bpm
        self.assertLess(abs(g.period / p - 1), 0.01, f"{g.bpm:.1f} instead of {bpm} BPM")
        self.assertLess(abs(off(g, start, p)), ms / 1000)
        if bar:
            self.assertEqual(g.beat_in_bar, round((g.t - start) / p) % 4)

    def test_finds_beat_and_bar(self):
        b = BeatTracker()
        t = play(b, loop(126, 14, 0.3))
        g = b.grid(t)
        self.assertOn(g, 0.3, 126)
        self.assertGreater(g.confidence, 0.6)
        self.assertLessEqual(g.t, t)
        self.assertGreater(g.t + g.period, t)

    def test_index_only_moves_forward(self):
        b, seen = BeatTracker(), []
        t = play(b, np.concatenate([loop(126, 8, 0.3), loop(98, 8, 0.2)]), each=lambda t, g: seen.append(g.index))
        b.reset()
        play(b, loop(126, 3, 0.3), t, each=lambda t, g: seen.append(g.index))
        self.assertGreaterEqual(np.diff(seen).min(), 0)
        self.assertLessEqual(np.diff(seen).max(), 2)

    def test_streaming_equals_batch(self):
        x = loop(126, 4, 0.3)
        whole = Mel().push(x)
        m, parts = Mel(), []
        for i in range(0, len(x), HOP):
            parts += m.push(x[i:i + HOP])
        np.testing.assert_allclose(parts, whole, atol=1e-6)
        # the network one frame at a time, against the published model run on the whole clip at once
        net = Net()
        ref = np.load(MODEL.with_name("beat_live_check.npz"))
        got = np.array([net.step(f) for f in ref["mel"].astype(np.float32)])
        np.testing.assert_allclose(got, ref["scores"], atol=0.02)

    def test_silence(self):
        b = BeatTracker()
        t = play(b, np.zeros(SR * 6, np.float32))
        self.assertEqual(b.grid(t).confidence, 0.0)
        t = play(b, loop(126, 8, 0.3), t)
        self.assertGreater(b.grid(t).confidence, 0.6)
        t = play(b, np.zeros(SR * 6, np.float32), t)
        self.assertLess(b.grid(t).confidence, 0.4)

    def test_noise_is_not_sure(self):
        """Steady pink-ish noise, like a room or a crowd."""
        x = np.cumsum(np.random.default_rng(0).standard_normal(SR * 8))
        x = np.diff(x - np.convolve(x, np.ones(200) / 200, "same"), prepend=0) * 0.2
        b, conf = BeatTracker(), []
        play(b, x.astype(np.float32), each=lambda t, g: conf.append(g.confidence))
        self.assertLess(np.mean(np.array(conf) > 0.6), 0.1)

    def test_level_does_not_matter(self):
        got = []
        for gain in (0.01, 1.0):
            b = BeatTracker()
            t = play(b, loop(126, 8, 0.3) * np.float32(gain))
            got.append(b.grid(t))
        for g in got:
            self.assertAlmostEqual(g.t, got[-1].t, places=2)
            self.assertAlmostEqual(g.period, got[-1].period, places=3)
            self.assertEqual(g.beat_in_bar, got[-1].beat_in_bar)

    def test_reset(self):
        b = BeatTracker()
        t = play(b, loop(126, 8, 0.3))
        before = b.grid(t).index
        b.reset()
        self.assertEqual(b.grid(t).period, 0)
        self.assertEqual(b.grid(t).confidence, 0)
        end = play(b, loop(98, 5, 0.2), t)
        self.assertOn(b.grid(end), t + 0.2, 98, bar=False)
        self.assertGreater(b.grid(end).index, before)

    def test_tempo_switch(self):
        """A hard cut, ten hours into the evening."""
        b = BeatTracker()
        t = play(b, loop(126, 12, 0.3), 36000.0)
        end = play(b, loop(98, 10, 0.2), t)
        self.assertOn(b.grid(end), t + 0.2, 98)

    def test_tap(self):
        """Tapping half as fast, and between the beats, wins over the network and stays."""
        b = BeatTracker()
        p = 2 * 60 / 126
        t = play(b, loop(126, 8, 0.3))
        first = 0.3 + 60 / 126 / 2 + np.ceil(t / p) * p
        jitter = iter([0.01, -0.012, 0.004, -0.006, 0.01])
        taps = [first + k * p + j for k, j in enumerate(jitter)]

        def tap(now, _):
            while taps and now >= taps[0]:
                b.tap(taps.pop(0))
        t = play(b, loop(126, 12, 0.3 - t % (60 / 126) + 60 / 126), t, each=tap)
        g = b.grid(t)
        self.assertEqual(g.source, "tap")
        self.assertLess(abs(g.period / p - 1), 0.02)
        self.assertLess(abs(off(g, first, p)), 0.1)

    def test_tap_that_agrees_keeps_the_bar(self):
        b = BeatTracker()
        t = play(b, loop(126, 8, 0.3))
        before = b.grid(t)
        for k in range(-3, 1):
            b.tap(before.t + k * before.period + 0.02)
        g = b.grid(t)
        self.assertEqual((g.source, g.index, g.beat_in_bar), ("tap", before.index, before.beat_in_bar))
        self.assertLess(abs(g.t - before.t), 0.03)

    def test_tap_ends_with_its_song(self):
        """Tapped against the network, then silence, then the same tempo half a beat off."""
        b, p = BeatTracker(), 60 / 126
        t = play(b, loop(126, 6, 0.3))
        start = b.grid(t).t + p / 2
        for k in range(4):
            b.tap(start + k * p)
        self.assertEqual(b.grid(t).source, "tap")
        t = play(b, np.zeros(SR * 4, np.float32), t)
        self.assertEqual((b.grid(t).source, b.grid(t).confidence), ("", 0.0))
        end = play(b, loop(126, 8, 0.2), t)
        self.assertOn(b.grid(end), t + 0.2, 126)

    def test_told_of_the_next_song(self):
        """The same tempo half a beat off is found much sooner when a player said so."""
        def found(told):
            b, p = BeatTracker(), 60 / 126
            t = play(b, loop(126, 20, 0.3))
            start = b.grid(t).t + 5.5 * p
            if told:
                b.next_song()
            ok = []
            play(b, loop(126, 14, start - t), t, lambda at, g: ok.append((at - t, abs(off(g, start, p)) < 0.03)))
            return max([at for at, good in ok if not good], default=0.0)
        self.assertLess(found(True), 8)
        self.assertLess(found(True), found(False) + 0.1)

    def test_told_in_the_middle_of_a_song(self):
        """News from something else on the PC does no harm."""
        b, bad = BeatTracker(), []
        x = loop(126, 30, 0.3)
        half = len(x) // 2 // HOP * HOP
        t = play(b, x[:half])
        b.next_song()
        play(b, x[half:], t, lambda at, g: bad.append(abs(off(g, 0.3, 60 / 126)) > 0.03))
        self.assertEqual(sum(bad), 0)

    def test_tap_expires(self):
        b, p = BeatTracker(), 60 / 126
        x = loop(126, 6, 0.3)
        t = play(b, x)
        start = b.grid(t).t + p / 2
        for k in range(4):
            b.tap(start + k * p)
        t = play(b, loop(126, 42, 0.3 - t % p + p), t)
        self.assertEqual(b.grid(t).source, "live")
        self.assertOn(b.grid(t), 0.3, 126, bar=False)

    def test_bouncing_button(self):
        b = BeatTracker()
        t = play(b, loop(126, 4, 0.3))
        for k in range(4):
            b.tap(5 + k * 0.6)
            b.tap(5 + k * 0.6 + 0.05)
        self.assertAlmostEqual(b.grid(t).period, 0.6, places=2)

    def test_tap_slower_than_the_search(self):
        b = BeatTracker()
        t = play(b, loop(126, 4, 0.3))
        for k in range(4):
            b.tap(t + k * 1.3)
        self.assertAlmostEqual(b.grid(t + 4).period, 1.3, places=2)

    def test_reset_forgets_everything(self):
        net = Net()
        net.step(np.full(128, np.nan, np.float32))
        net.reset()
        self.assertTrue(np.isfinite(net.step(np.zeros(128, np.float32))).all())

    def test_no_evidence_no_bar(self):
        """Clicks that are all alike say nothing about the bar."""
        x = np.zeros(SR * 8, np.float32)
        for k in range(16):
            x[int(k * SR / 2):][:400] = 0.5 * drum("hat")[:400]
        b = BeatTracker()
        self.assertLess(b.grid(play(b, x)).bar_confidence, 0.9)
        line = b.line
        line.votes[:] = 0
        self.assertEqual(line.grid(8.0).bar_confidence, 0.25)


if __name__ == "__main__":
    unittest.main()
