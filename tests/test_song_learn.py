"""Learning a song by listening once: python tests/test_song_learn.py"""
import subprocess
import sys
import time
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from choreo.songs.learn import Take, read                      # noqa: E402
from choreo.songs.measure import FINE, load, save              # noqa: E402
from listen.types import SR, PlayerInfo                        # noqa: E402

N = 512


class Studio:
    """A player and its sound: every sample's value says where in the song it is."""

    def __init__(self, seconds=20.0):
        self.said, self.take = [], None
        self.take = Take(self.said.append)
        self.seconds, self.t, self.over = seconds, 100.0, False

    def play(self, title, a, b, off=0.0, news=0.5, lost=None, playing=True):
        steps, last = int((b - a) * SR / N), -9.0
        for k in range(steps):
            pos = a + k * N / SR
            x = (pos + np.arange(N) / SR).astype(np.float32) if playing else np.zeros(N, np.float32)
            self.t += N / SR
            if self.t - last > news:
                last = self.t
                p = pos + N / SR if playing else a
                self.over = self.over or self.take.news(PlayerInfo(title, "Someone", self.seconds, p + off + 0.05 * np.sin(k), playing, "Spotify", self.t))
            if not (lost and lost[0] < pos < lost[1]):
                self.take.sound(x, self.t)
            self.over = self.over or self.take.tick(self.t)
            if self.over:
                return


class Taking(unittest.TestCase):
    def check(self, s, off=0.0, holes=False):
        x = s.take.result()
        self.assertTrue(s.over)
        self.assertGreater(len(x) / SR, s.seconds - 0.7)
        i = np.arange(SR, len(x) - SR, 4410)
        good = x[i] > 0 if holes else np.ones(len(i), bool)
        self.assertLess(np.abs(x[i] - i / SR)[good].max(), 0.08 + abs(off))

    def test_from_the_beginning(self):
        s = Studio()
        s.play("Ad", 40, 45)
        s.play("Song", 0, 20)
        s.play("Next", 0, 3)
        self.check(s)
        self.assertTrue(any("already running" in t for t in s.said))

    def test_waits_for_the_song_it_was_asked_for(self):
        s = Studio()
        s.take.wanted = ["the song"]
        s.play("Another", 0, 20)
        self.assertFalse(s.over)
        s.play("The Song (feat. X)", 0, 20)
        s.play("Next", 0, 3)
        self.check(s)

    def test_pause_and_skip_start_over(self):
        for spoil in (lambda s: s.play("Song", 9, 11, playing=False), lambda s: s.play("Song", 15, 17), lambda s: s.play("Else", 30, 33)):
            s = Studio()
            s.play("Song", 0, 9)
            spoil(s)
            self.assertFalse(s.over)
            s.play("Song", 0, 20)
            s.play("Next", 0, 3)
            self.check(s)

    def test_ends_before_the_length_spotify_gives(self):
        """By going on to the next song, by stopping, or on repeat."""
        for then in (lambda s: s.play("Next", 0, 3), lambda s: s.play("Song", 0, 3), lambda s: s.play("Song", 0, 3, playing=False)):
            for short in (3.0, 7.0):
                s = Studio(60.0)
                s.play("Song", 0, 60 - short)
                then(s)
                self.assertTrue(s.over, s.said)
                x = s.take.result()
                self.assertAlmostEqual(len(x) / SR, 60 - short, delta=0.7)
                i = np.arange(SR, len(x) - SR, 4410)
                self.assertLess(np.abs(x[i] - i / SR).max(), 0.1)

    def test_a_skip_in_the_middle_is_not_the_end(self):
        s = Studio(60.0)
        s.play("Song", 0, 30)
        s.play("Next", 0, 3)
        self.assertFalse(s.over)
        self.assertIsNone(s.take.song if s.take.song and s.take.song.title == "Song" else None)

    def test_lost_sound_leaves_a_gap(self):
        s = Studio()
        s.play("Song", 0, 20, lost=(5, 7))
        s.play("Next", 0, 1)
        self.check(s, holes=True)

    def test_ends_without_news(self):
        s = Studio()
        s.play("Song", 0, 21, news=0.5)
        self.check(s)


class OnAMac(unittest.TestCase):
    """The whole of it, with a fake osascript and a fake mac_audio.py in place of macOS."""

    def test_hears_a_song(self):
        import os
        import tempfile
        from unittest import mock

        import input_capture
        from choreo.songs import learn
        from listen import player
        with tempfile.TemporaryDirectory() as d:
            clock = f"import sys, time\nt0 = {time.time()} + 1.5\nL = 12.0\n"
            Path(d, "osascript").write_text(f"#!{sys.executable}\n" + clock + """
while True:
    p = time.time() - t0
    line = "-" if p < 0 else f"2-step\\tGRiZ\\t{int(L * 1000)}\\t{str(round(p, 2)).replace('.', ',')}\\tplaying" if p < L else f"Next\\tElse\\t6000\\t{p - L:.2f}\\tplaying" if p < L + 6 else "-"
    print(line, file=sys.stderr, flush=True)
    time.sleep(0.4)
""")
            os.chmod(Path(d, "osascript"), 0o755)
            sound = Path(d, "sound.py")
            sound.write_text(clock + """
import numpy as np
n, first = 0, time.time()
while True:
    want = int((time.time() - first) * 48000)
    if want > n:
        p = first - t0 + np.arange(n, want) / 48000
        sys.stdout.buffer.write((np.where((p > 0) & (p < L), p / L, 0)).astype(np.float32).tobytes())
        sys.stdout.buffer.flush()
        n = want
    time.sleep(0.02)
""")
            with mock.patch.dict(os.environ, PATH=d + os.pathsep + os.environ["PATH"]), \
                    mock.patch.object(input_capture, "PLAYED", [sys.executable, str(sound)]), \
                    mock.patch.object(player.PlayerWatcher.__init__, "__defaults__", (time.perf_counter, player._open_mac)):
                [(x, about), (y, next_)] = learn.hear(["griz 2 step", "Next"])
                time.sleep(1.2)
            left = subprocess.run(["ps", "-eo", "args"], capture_output=True, text=True).stdout
            self.assertNotIn(d, left, "something is still running")
        self.assertEqual((about["title"], about["artist"], about["duration"]), ("2-step", "GRiZ", 12.0))
        self.assertGreater(len(x) / SR, 11.3)
        self.assertEqual(next_["title"], "Next")
        self.assertAlmostEqual(len(y) / SR, 6, delta=0.8)
        i = np.arange(SR, len(x) - SR, 4410)
        self.assertLess(np.abs(x[i] * 12 - i / SR).max(), 0.35)


class Measuring(unittest.TestCase):
    def test_file(self):
        import tempfile

        import soundfile as sf
        with tempfile.TemporaryDirectory() as d:
            rate, t = 48000, np.arange(48000 * 6) / 48000
            click = np.exp(-(t % 0.5) * 60) * np.sin(2 * np.pi * 55 * t) * 0.5
            sf.write(f"{d}/a.wav", np.stack([click, click], 1), rate)
            x, about = read(f"{d}/a.wav")
            save(f"{d}/a.zip", x, about)
            m = load(f"{d}/a.zip")
        self.assertAlmostEqual(m["about"]["seconds"], 6, places=2)
        low = m["kick"][:, 0]
        self.assertEqual(len(low), len(m["fine"]))
        jumps = np.flatnonzero((low[4:] - low[:-4] > 12) & (low[4:] > low.max() - 12)) * FINE / SR
        self.assertTrue(all(min(abs(jumps - b)) < 0.03 for b in np.arange(0.5, 5.5, 0.5)))

    def test_grid_from_the_measurements(self):
        import tempfile

        from choreo.songs.guide import sound
        from choreo.songs.tune import Tune
        from choreo.songs.understand import understand
        tune = Tune("pop_off")
        with tempfile.TemporaryDirectory() as d:
            save(f"{d}/a.zip", sound(tune)[45 * SR:85 * SR], {"title": "x"})
            got, clear = understand(load(f"{d}/a.zip"), "x", ["y"])
        self.assertAlmostEqual(got["bpm"], tune.bpm, delta=0.05)
        off = ((got["bar1"] + 45 - tune.bar1) / tune.bar_s) % 1
        self.assertLess(min(off, 1 - off) * tune.bar_s, 0.02)
        self.assertGreater(clear, 0.25)
        self.assertGreater(len(got["lanes"]["kick"]), 20)


if __name__ == "__main__":
    unittest.main()
