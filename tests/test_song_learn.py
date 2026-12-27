"""Learning a song by listening once: python tests/test_song_learn.py"""
import subprocess
import sys
import time
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from choreo.songs.learn import Take, read                      # noqa: E402
from choreo.songs.measure import FINE, RATE, load, save        # noqa: E402
from choreo.songs.understand import understand                 # noqa: E402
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
        p = np.where((p > 0) & (p < L), p / L, 0).astype(np.float32)
        sys.stdout.buffer.write((np.stack([p, p / 2], 1) if "stereo" in sys.argv else p).tobytes())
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
        self.assertLess(np.abs(x[i, 0] * 12 - i / SR).max(), 0.35)
        self.assertTrue(np.allclose(x[i, 1] * 2, x[i, 0], atol=1e-3), "left and right")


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
        tune = Tune("pop_off")
        with tempfile.TemporaryDirectory() as d:
            save(f"{d}/a.zip", sound(tune)[45 * SR:85 * SR], {"title": "x"})
            got, clear = understand(load(f"{d}/a.zip"), "x", ["y"])
        self.assertAlmostEqual(got["bpm"], tune.bpm, delta=0.05)
        off = ((got["bar1"] + 45 - tune.bar1) / tune.bar_s) % 1
        self.assertLess(min(off, 1 - off) * tune.bar_s, 0.02)
        self.assertGreater(clear, 0.25)
        self.assertGreater(len(got["lanes"]["kick"]), 20)


def tone(midi, seconds, start=0.0, total=8.0, gain=0.3, harmonics=6):
    """A note in an otherwise silent stretch."""
    t = np.arange(int(seconds * SR)) / SR
    x = sum(np.sin(2 * np.pi * 440 * 2 ** ((midi - 69) / 12) * h * t) / h for h in range(1, harmonics + 1))
    x *= gain * np.minimum(1, np.minimum(t, seconds - t) / 0.005)
    out = np.zeros(int(total * SR), np.float32)
    out[int(start * SR):int(start * SR) + len(x)] = x[:len(out) - int(start * SR)]
    return out


def band():
    """Eight seconds at 120 bpm, the instruments apart: what separate.py would give, and when each of them plays."""
    rng, n = np.random.default_rng(1), 8 * SR
    when = {"kick": np.arange(0, 8, 1.0), "snare": np.arange(0.5, 8, 1.0), "hats": np.arange(0, 8, 0.25), "bass": np.arange(0, 8, 2.0), "vocals": np.array([1.0, 3.0, 5.0]), "other": np.arange(0.25, 8, 1.0)}
    t = np.arange(int(0.2 * SR)) / SR
    shot = {"kick": 0.8 * np.sin(2 * np.pi * (50 * t + 4 * (1 - np.exp(-t * 40)))) * np.exp(-t * 18), "snare": 0.4 * rng.standard_normal(len(t)) * np.exp(-t * 30),
            "hats": 0.1 * np.diff(rng.standard_normal(len(t) + 1)) * np.exp(-t * 90)}
    out = {}
    for name in ("kick", "snare", "hats"):
        y = np.zeros(n + SR, np.float32)
        for a in when[name]:
            y[int(a * SR):int(a * SR) + len(t)] += shot[name]
        out[name] = y[:n]
    out["toms"] = np.zeros(n, np.float32)
    out["bass"] = sum(tone(31 + 5 * (k % 2), 1.0, a) for k, a in enumerate(when["bass"]))
    out["vocals"] = sum(tone(60 + k, 0.6, a, gain=0.2) for k, a in enumerate(when["vocals"]))
    out["other"] = sum(tone(76 + k % 5, 0.2, a, gain=0.15) for k, a in enumerate(when["other"]))
    stems = {k: np.stack([v, v], 1) for k, v in out.items()}
    stems["other"][:, 1] *= 0.2                                # sits on the left
    stems["drums"] = stems["kick"] + stems["snare"] + stems["hats"]
    return stems, when


class Apart(unittest.TestCase):
    """What is measured and understood of instruments by themselves; the networks are not needed for that."""

    @classmethod
    def setUpClass(cls):
        import tempfile
        cls.dir = tempfile.TemporaryDirectory()
        cls.stems, cls.when = band()
        cls.mix = sum(cls.stems[k] for k in ("drums", "bass", "vocals", "other"))
        cls.zip = f"{cls.dir.name}/a.zip"
        save(cls.zip, cls.mix, {"title": "x", "words": [[1.0, 1.5, "secret", 0.9], [3.0, 3.4, "word", 0.8]]}, cls.stems)
        cls.d = load(cls.zip)

    @classmethod
    def tearDownClass(cls):
        cls.dir.cleanup()

    def test_what_is_in_it(self):
        s = self.d["stem"]
        self.assertEqual((self.d["about"]["version"], self.d["about"]["channels"]), (2, 2))
        self.assertEqual(set(s), {"mix", "drums", "bass", "vocals", "other", "kick", "snare", "hats", "toms"})
        self.assertLess(s["toms"]["level"].max(), -90)
        at = lambda name, what, t, rate: float(s[name][what][int(t * rate)])      # noqa: E731
        self.assertAlmostEqual(at("bass", "pitch", 0.5, 100), 31, delta=0.2)
        self.assertAlmostEqual(at("bass", "pitch", 2.5, 100), 36, delta=0.2)
        self.assertAlmostEqual(at("vocals", "pitch", 3.3, 100), 61, delta=0.2)
        self.assertAlmostEqual(at("other", "pitch", 2.35, 100), 78, delta=0.3)
        self.assertLess(at("other", "side", 2.35, 50), -0.8)
        self.assertAlmostEqual(at("bass", "side", 0.5, 50), 0, delta=0.02)
        self.assertGreater(at("snare", "noise", 0.52, 50), 0.7)
        self.assertLess(at("vocals", "noise", 1.3, 50), 0.2)
        self.assertGreater(at("hats", "bright", 0.26, RATE), at("kick", "bright", 0.02, RATE) + 3)

    def test_notes(self):
        got, _ = understand(self.d, "x", ["y"], bpm=120.0, bar1=0.0)
        for lane, stem in (("kick", "kick"), ("snare", "snare"), ("hat", "hats"), ("wub", "bass"), ("vocal", "vocals"), ("lead", "other")):
            t = np.array([t for t, _ in got["lanes"][lane]])
            want = self.when[stem]
            want = want[want > 0]                               # nothing comes before the first sample
            self.assertTrue(all(np.abs(t - w).min() < 0.02 for w in want), (lane, t))
            self.assertLessEqual(len(t), len(want) + 2, (lane, t))
        wub = got["lengths"]["wub"]
        self.assertEqual(len(wub), len(got["lanes"]["wub"]))
        self.assertAlmostEqual(np.median(wub), 1.0, delta=0.06)
        self.assertEqual(len(got["phrases"]), 3)
        self.assertAlmostEqual(got["phrases"][1][0], 3.0, delta=0.1)

    def test_words_stay_out_of_the_repository(self):
        import json
        got, _ = understand(self.d, "x", ["y"], bpm=120.0, bar1=0.0)
        self.assertTrue(np.allclose([t for t, _ in got["lanes"]["word"]], [1.0, 3.0], atol=0.012))
        self.assertEqual(got["lengths"]["word"], [0.5, 0.4])
        self.assertNotIn("secret", json.dumps(got))

    def test_shows_can_read_it(self):
        import json
        from unittest import mock

        from choreo.songs import tune
        got, _ = understand(self.d, "x", ["y"], bpm=120.0, bar1=0.0)
        Path(self.dir.name, "x.json").write_text(json.dumps(got))
        with mock.patch.object(tune, "DATA", Path(self.dir.name)):
            t = tune.Tune("x")
        self.assertGreater(t.at(0.5).level("bassline"), 0.8)
        self.assertLess(t.at(1.5).level("bassline"), 0.1)
        self.assertLess(t.at(1.6).last("snare")[1], 0.12)

    def test_zips_from_before(self):
        """Version 1 had the mix only."""
        with np.load(self.zip) as z:
            old = {k: z[k] for k in z.files if "." not in k}
        old["about"] = np.array('{"title": "x", "seconds": 8.0}')
        with open(f"{self.dir.name}/old.zip", "wb") as f:
            np.savez_compressed(f, **old)
        d = load(f"{self.dir.name}/old.zip")
        self.assertEqual((d["about"]["version"], d["stem"]), (1, {}))
        got, _ = understand(d, "x", ["y"], bpm=120.0, bar1=0.0)
        self.assertEqual(set(got["lanes"]), {"kick", "snare", "wub", "lead", "vocal"})

    def test_a_wobble(self):
        from choreo.songs.measure import shape
        t = np.arange(4 * SR) / SR
        for hz in (4.0, 7.0):
            slow = 0.5 - 0.5 * np.cos(2 * np.pi * hz * t)
            x = sum(np.sin(2 * np.pi * 45 * h * t) / h * (1 if h < 3 else slow) for h in range(1, 30)).astype(np.float32) * 0.3
            s = shape(x, (22, 72, 1))
            self.assertAlmostEqual(float(np.median(s["rate"][50:150])) * 0.1, hz, delta=0.35)
            self.assertGreater(np.median(s["depth"][50:150]) / 255, 0.5)
        s = shape(tone(33, 4.0, total=4.0), (22, 72, 1))
        self.assertLess(np.median(s["depth"][50:150]) / 255, 0.2)


def dies(pipe, x, about, path, leave_out):
    """In place of learn._child: the system ends it while the song is taken apart, or in the last step."""
    pipe.send("mix")
    Path(path).write_text("the mix")
    for step in ("apart", "drums", "words"):
        if step not in leave_out:
            pipe.send(step)
            if step == about["at"]:
                import os
                os._exit(9)
            Path(path).write_text(Path(path).read_text() + " " + step)


class NothingIsLost(unittest.TestCase):
    def test_a_crash_costs_one_step(self):
        import tempfile
        from unittest import mock

        from choreo.songs import learn
        with tempfile.TemporaryDirectory() as d, mock.patch.object(learn, "OUT", Path(d)), mock.patch.object(learn, "_child", dies), mock.patch("builtins.print"):
            for at, left in (("drums", "the mix apart words"), ("words", "the mix apart drums"), ("apart", "the mix drums words")):
                p = learn.keep(np.zeros(9, np.float32), {"title": "x", "at": at})
                self.assertEqual(p.read_text(), left)

    def test_a_step_that_fails(self):
        import tempfile
        from unittest import mock

        from choreo.songs import learn, separate, words
        x = tone(40, 2.0, total=3.0)

        def no(*a):
            raise OSError("no internet")
        whole = lambda y, say: {k: y * (0.25) for k in separate.STEMS}      # noqa: E731
        with tempfile.TemporaryDirectory() as d, mock.patch("builtins.print"):
            for apart, stems in ((no, set()), (whole, set(separate.STEMS))):
                with mock.patch.object(separate, "separate", apart), mock.patch.object(separate, "split_drums", no), mock.patch.object(words, "sung", no):
                    learn.study(x, {"title": "x"}, f"{d}/x.zip")
                self.assertEqual(set(load(f"{d}/x.zip")["about"]["stems"]), stems)

    def test_pieces_make_the_whole(self):
        from choreo.songs.separate import _in_pieces
        x = np.random.default_rng(0).standard_normal((5000, 2)).astype(np.float32)
        for n in (300, 1000, 1001, 5000):
            y = _in_pieces(x[:n], 1000, lambda p: np.stack([p * 0.25, p * 0.75]), 2, lambda t: None, "")
            self.assertTrue(np.allclose(y[0], x[:n] * 0.25, atol=1e-5) and np.allclose(y.sum(0), x[:n], atol=1e-5))
        for bad in (lambda p: np.stack([p * np.nan] * 2), lambda p: np.stack([p * 0.1] * 2)):
            with self.assertRaises(ArithmeticError):
                _in_pieces(x, 1000, bad, 2, lambda t: None, "")

    def test_fetching(self):
        import functools
        import hashlib
        import http.server
        import tempfile
        import threading

        from choreo.songs.separate import fetch
        with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as to:
            Path(d, "net.onnx").write_bytes(b"x" * 1000)
            quiet = type("Q", (http.server.SimpleHTTPRequestHandler,), {"log_message": lambda *a: None})
            web = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(quiet, directory=d))
            threading.Thread(target=web.serve_forever, daemon=True).start()
            url = f"http://127.0.0.1:{web.server_port}/net.onnx"
            with self.assertRaises(OSError):
                fetch((url, 1000, "0" * 64), print, Path(to))
            self.assertEqual(list(Path(to).iterdir()), [], "nothing half finished stays")
            p = fetch((url, 1000, hashlib.sha256(b"x" * 1000).hexdigest()), print, Path(to))
            web.shutdown()
            web.server_close()
            self.assertEqual(fetch((url, 1000, ""), print, Path(to)), p)            # from the cache now
            self.assertEqual(p.read_bytes(), b"x" * 1000)


class Words(unittest.TestCase):
    def test_only_where_a_voice_stands_out(self):
        from choreo.songs.words import places, sung
        mix = tone(50, 8.0, gain=0.3)
        self.assertEqual(sung(mix * 0.01, mix), [], "a leak is not a voice, and nobody is asked")
        got = places(tone(60, 1.5, 2.0, gain=0.2) + tone(62, 1.0, 5.0, gain=0.2), mix)
        self.assertTrue(np.allclose(got, [(1.75, 3.75), (4.75, 6.25)], atol=0.06), got)


if __name__ == "__main__":
    unittest.main()
