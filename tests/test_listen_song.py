"""listen/song.py on made-up songs: python -m unittest tests.test_listen_song"""
import sys
import tempfile
import threading
import unittest
from pathlib import Path

import numpy as np
import soundfile as sf
import soxr

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from listen.song import SongTracker  # noqa: E402
from listen.song_titles import Titles  # noqa: E402
from listen.types import HOP, SR, PlayerInfo  # noqa: E402
from songbrain import build_db  # noqa: E402

NAMES = ["Ada - First", "Ada - Second (Bob Remix)", "Cleo, Dan - Third", "Eve - Fourth", "Fay - Fifth", "Gus - Sixth"]


def music(seed, seconds=60):
    """Notes that change every eighth, over drums; no bar repeats another."""
    rng, n = np.random.default_rng(seed), int(seconds * SR)
    x, step = np.zeros(n + SR, np.float32), 60 / (118 + 3 * seed) / 2
    t = np.arange(int(0.45 * SR)) / SR
    kick = np.sin(2 * np.pi * (50 * t + 8 * (1 - np.exp(-t * 30)))) * np.exp(-t * 14)
    for i in range(int(seconds / step)):
        at = int(i * step * SR)
        for f in 110 * 2 ** (rng.integers(0, 50, 4) / 12):
            tone = sum(np.sin(2 * np.pi * f * h * t) / h for h in (1, 2, 3))
            x[at:at + len(t)] += 0.08 * tone * np.exp(-t * rng.uniform(4, 12))
        x[at:at + 2000] += 0.1 * rng.standard_normal(2000) * np.linspace(1, 0, 2000)
        if i % 2 == 0:
            x[at:at + len(t)] += 0.4 * kick
    return x[:n].astype(np.float32)


def play(tracker, x, t0=0.0, news=()):
    """Feeds x; returns [(t, Song)]. `news`: PlayerInfo, handed over at their time."""
    out, news = [], sorted(news, key=lambda i: i.t)
    for i in range(len(x) // HOP):
        t = t0 + (i + 1) * HOP / SR
        while news and news[0].t <= t:
            tracker.player(news.pop(0))
        tracker.push(x[i * HOP:(i + 1) * HOP], t)
        out.append((t, tracker.song))
    return out


def clip(x, a, s):
    return x[int(a * SR):int((a + s) * SR)]


class Tracking(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.TemporaryDirectory()
        cls.x = [music(i) for i in range(7)]            # number 5 is not in the library
        cls.x[6][25 * SR:50 * SR] = cls.x[6][:25 * SR]
        for name, x in zip(NAMES, cls.x[:5] + cls.x[6:]):
            sf.write(Path(cls.dir.name) / f"{name}.wav", x, SR)
        cls.db = Path(cls.dir.name) / "db.npz"
        build_db.build(cls.dir.name, cls.db, workers=1, progress=lambda *_: None)

    @classmethod
    def tearDownClass(cls):
        cls.dir.cleanup()

    def setUp(self):
        self.tracker = SongTracker(self.db)

    def check(self, heard, name, since, offset, rate=1.0):
        """From `since` on it says song `name` at position offset + rate * t."""
        for t, s in heard:
            if t >= since:
                self.assertTrue(s.title.startswith(name), f"{t:.2f}: {s}")
                self.assertAlmostEqual(s.at(t), offset + rate * t, delta=0.02)

    def silent(self, heard, a, b):
        self.assertEqual({s.key for t, s in heard if a < t <= b}, {""})

    def test_locks_with_exact_position(self):
        heard = play(self.tracker, clip(self.x[0], 20, 10))
        self.check(heard, "Ada - First", 2.5, 20)
        s = heard[-1][1]
        self.assertEqual((s.status, s.source), ("locked", "audio"))
        self.assertAlmostEqual(s.at(10.0), 30.0, delta=0.005)
        self.assertGreater(s.confirmed_t, 9)

    def test_pitched(self):
        x = soxr.resample(clip(self.x[2], 10, 15), SR * 1.045, SR)
        self.check(play(self.tracker, x), "Cleo", 4, 10, 1.045)

    def test_unknown_song(self):
        self.silent(play(self.tracker, clip(self.x[5], 5, 40)), 0, 40)

    def test_cut_to_unknown_lets_go(self):
        x = np.concatenate([clip(self.x[0], 20, 10), clip(self.x[5], 20, 10)])
        self.silent(play(self.tracker, x), 12, 20)

    def test_cut_and_seek(self):
        x = np.concatenate([clip(self.x[0], 5, 8), clip(self.x[1], 30, 8), clip(self.x[1], 10, 8)])
        heard = play(self.tracker, x)
        self.check([h for h in heard if h[0] <= 8], "Ada - First", 3, 5)
        self.check([h for h in heard if h[0] <= 16], "Ada - Second", 11, 22)
        self.check(heard, "Ada - Second", 19, -6)

    def test_pause_and_resume(self):
        x = np.concatenate([clip(self.x[3], 10, 8), np.zeros(5 * SR, np.float32), clip(self.x[3], 18, 6)])
        heard = play(self.tracker, x)
        self.silent(heard, 10, 13)
        self.check(heard, "Eve", 14.5, 5)

    def test_low_pass_is_missing_evidence_only(self):
        from scipy.signal import butter, sosfilt
        x = clip(self.x[4], 5, 30).copy()
        x[10 * SR:20 * SR] = sosfilt(butter(6, 250, fs=SR, output="sos"), x[10 * SR:20 * SR])
        self.check(play(self.tracker, x), "Fay", 3, 5)

    def test_player_speeds_it_up(self):
        x = np.concatenate([clip(self.x[0], 20, 8), clip(self.x[2], 0, 5)])
        heard = play(self.tracker, x, news=[PlayerInfo("Third", "Cleo", 60, 0.9, True, "Spotify", 8.8)])
        self.check(heard, "Cleo", 9.4, -8)
        self.assertEqual(heard[-1][1].source, "both")

    def test_audio_overrules_the_player(self):
        wrong = [PlayerInfo("Fourth", "Eve", 60, 20.0, True, "Spotify", t) for t in (0.5, 5.5)]
        self.check(play(self.tracker, clip(self.x[0], 20, 10), news=wrong), "Ada - First", 2.5, 20)
        self.silent(play(self.tracker, clip(self.x[5], 20, 10), 10.0, wrong), 12, 20)

    def test_unrelated_news_changes_nothing(self):
        x = clip(self.x[1], 5, 20)
        alone = [s for _, s in play(SongTracker(self.db), x)]
        video = [PlayerInfo("Some Video", "Chan", 600, t, True, "chrome", t) for t in (0.5, 5.5, 10.5, 15.5)]
        self.assertEqual([s for _, s in play(self.tracker, x, news=video)], alone)

    def test_old_news_is_forgotten(self):
        news = [PlayerInfo("Second", "Ada", 60, 5.5, True, "Spotify", 0.5)]
        heard = play(self.tracker, clip(self.x[1], 5, 20), news=news)
        self.assertEqual({s.source for t, s in heard if 3 < t < 15}, {"both"})
        self.assertEqual({s.source for t, s in heard if t > 16}, {"audio"})

    def test_the_same_music_twice(self):
        """Song 6 repeats its first 25 s: it must not jump, and must know when it cannot know."""
        for t, s in play(SongTracker(self.db), self.x[6]):
            if 2 < t < 58:
                self.assertAlmostEqual(s.at(t), t, delta=0.05, msg=f"at {t:.1f}")
        heard = play(self.tracker, clip(self.x[6], 30, 28))
        self.assertLess(min(s.confidence for _, s in heard if s.key), 0.6)
        self.assertGreater(heard[-1][1].confidence, 0.9)
        self.check(heard[-20:], "Gus", 0, 30)

    def test_relock_from_another_thread(self):
        play(self.tracker, clip(self.x[0], 20, 5))
        self.assertTrue(self.tracker.song.key)
        th = threading.Thread(target=self.tracker.relock)
        th.start()
        th.join()
        heard = play(self.tracker, clip(self.x[0], 25, 5), 5.0)
        self.assertEqual(heard[0][1].key, "")
        self.check(heard, "Ada - First", 7.5, 20)

    def test_starting_late_in_the_stream(self):
        self.check(play(self.tracker, clip(self.x[1], 20, 5), 5000.0), "Ada - Second", 5002.5, 20 - 5000)


class Title(unittest.TestCase):
    FILES = ["Daft Punk - One More Time.wav", "Daft Punk - One More Time (Extended Mix).wav",
             "Beyoncé, JAY-Z - Crazy In Love.wav", "Robin S - Show Me Love (StoneBridge Remix).wav",
             "INZO - Angst.wav", "Rammstein - Angst.wav", "ABBA - Dancing Queen.wav"]

    def find(self, *a):
        return [self.FILES[i] for i in Titles(self.FILES, [200.0] * len(self.FILES)).find(*a)]

    def test_versions(self):
        plain, extended = self.FILES[:2]
        self.assertEqual(self.find("One More Time", "Daft Punk"), [plain, extended])
        self.assertEqual(self.find("One More Time - Radio Edit", "Daft Punk"), [plain, extended])
        self.assertEqual(self.find("One More Time - Extended Mix", "Daft Punk"), [extended, plain])

    def test_browser_and_spotify_spelling(self):
        self.assertEqual(self.find("Crazy in Love (feat. Jay-Z)", "Beyonce"), [self.FILES[2]])
        self.assertEqual(self.find("Robin S – Show Me Love (StoneBridge Remix) [Official Video]", "Champion"),
                         [self.FILES[3]])
        self.assertEqual(self.find("Dancing Queen (Official Lyric Video)", "AbbaVEVO"), [self.FILES[6]])

    def test_other_artist_or_nothing(self):
        self.assertEqual(self.find("Angst", "INZO"), [self.FILES[4]])
        self.assertEqual(self.find("Dancing Queen", "Someone Else"), [])
        self.assertEqual(self.find("", ""), [])


if __name__ == "__main__":
    unittest.main()
