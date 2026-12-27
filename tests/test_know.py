"""A song played once is known: learning it, finding the place in it, using what is known, and letting go when it doesn't fit.

    python tests/test_know.py
"""
from __future__ import annotations

import json
import math
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from choreo import live                                                    # noqa: E402
from choreo.music import Heard, Reader                                     # noqa: E402
from choreo.score import Conductor                                         # noqa: E402
from know import hear, trace, work                                         # noqa: E402
from know.book import Book                                                 # noqa: E402
from know.knower import Knower, words                                      # noqa: E402
from know.story import Place, tell                                         # noqa: E402
from know.whole import understand                                          # noqa: E402
from listen.song import SongTracker                                        # noqa: E402
from listen.types import HOP, SR, Grid, Levels, PlayerInfo, Section, Song  # noqa: E402

BPM = 140
BAR = 240 / BPM
DROP = 20 * BAR + 0.5                       # the songs below begin after half a second


def music(seed, seconds=56.0, bpm=BPM):
    """Eight bars of groove, eight without bass and drums, four of build with a silent last beat, then the drop."""
    rng = np.random.default_rng(seed)
    n, bar_s = int(seconds * SR), 240 / bpm
    x, t = np.zeros(n + SR, np.float32), np.arange(int(0.4 * SR)) / SR
    kick = np.sin(2 * np.pi * (48 * t + 6 * (1 - np.exp(-t * 35)))) * np.exp(-t * 9)
    snare = (rng.standard_normal(len(t)) + np.sin(2 * np.pi * 190 * t)) * np.exp(-t * 22)
    hat = np.diff(rng.standard_normal(len(t) + 1)) * np.exp(-t * 70)
    for i in range(int((seconds - 0.5) / bar_s * 8)):                         # eighths
        at, bar, k = int((0.5 + i * bar_s / 8) * SR), i / 8, i % 8
        put = lambda s, v: x.__setitem__(slice(at, at + len(s)), x[at:at + len(s)] + v * s)       # noqa: B023, E731
        full, build = bar < 8 or bar >= 20, 16 <= bar < 20
        if bar >= 19.75 and bar < 20:
            continue
        tones = sum(np.sin(2 * np.pi * f * t) for f in 220 * 2 ** (rng.integers(0, 24, 3) / 12)) * np.exp(-t * 7)
        put(tones, 0.07 if full else 0.1)
        if full:
            if k % 4 == 0:
                put(kick, 0.6)
            if k % 8 == 4:
                put(snare, 0.25)
            put(hat, 0.05)
            f = 55 * 2 ** (int(rng.integers(0, 5)) / 12)
            put(np.tanh(3 * np.sin(2 * np.pi * f * t)) * np.exp(-t * 2.5), 0.32 if bar >= 20 else 0.2)
        if build:
            put(snare, 0.05 + 0.04 * (bar - 16))
    a, b = int((0.5 + 16 * bar_s) * SR), int((0.5 + 19.75 * bar_s) * SR)
    x[a:b] += 0.12 * np.diff(rng.standard_normal(b - a + 1)) * np.linspace(0, 1, b - a) ** 2 if b < n else 0
    return np.clip(0.8 * x[:n], -1, 1).astype(np.float32)


class Ears:
    """Of the listener, what the knower asks for."""

    def __init__(self):
        self.clock, self.songs, self.now = SimpleNamespace(offset=1000.0), None, Song()

    def song(self):
        return self.now

    def relearn(self, told=False):
        pass


class Desk:
    """Plays sound to a knower, faster than it is, with a music app that is as inexact as the real one."""

    def __init__(self, folder):
        self.ears = Ears()
        self.know, self.t = Knower(self.ears, folder), 5.0
        self.seen = []                      # (seconds in the song, Place or None, what the desk says)

    def play(self, x, title="", artist="Ada", start=0.0, end=None, playing=True, app=True, seconds=None):
        news = self.t
        self.seen = []
        for i in range(int(start * SR), min(len(x), int((end or 1e9) * SR)) - HOP, HOP):
            if app and self.t >= news:
                self.know.player(PlayerInfo(title, artist, seconds or len(x) / SR, i / SR + 0.25, playing, "Spotify", self.t + 1000))
                news += 1.0
            self.t += HOP / SR
            self.know.sound(x[i:i + HOP], self.t)
            if i // HOP % 26 == 25:
                self.know.step(self.t + 1000)
                self.seen.append((i / SR + HOP / SR, self.know.place(self.t + 1000), self.know.state()["text"]))
        return self

    def finish(self):
        """Waits until all has been worked on."""
        self.know.step(self.t + 1000)
        until = time.time() + 60
        while (self.know.work or self.know.jobs) and time.time() < until:
            time.sleep(0.05)
            self.know._manage(self.t + 1000)
        return self


class Learning(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        cls.folder = Path(cls.dir.name) / "known"
        cls.x, cls.other = music(1), music(2, bpm=128)
        d = Desk(cls.folder)
        cls.first = d.play(cls.x, "First").seen
        d.play(cls.other, "Other", end=4.0).finish()            # the first one is over
        cls.desk = d

    @classmethod
    def tearDownClass(cls):
        cls.dir.cleanup()

    def known(self):
        return self.desk.know.book.find("First", "Ada", 56.0)[0]

    def test_once_is_enough(self):
        self.assertTrue(all(p is None for _, p, _ in self.first))
        self.assertIn("Learning this song", [s for _, _, s in self.first])
        k = self.known()
        self.assertTrue(k.full)
        self.assertAlmostEqual(k.bpm, BPM, delta=0.1)
        # the app said 0.25 s too much, and the song's seconds are the app's
        self.assertEqual([round(d["at"] - 0.25 - DROP, 1) for d in k.drops], [0.0], k.drops)
        self.assertLess(abs(k.drops[0]["at"] - 0.25 - DROP), 0.02)
        self.assertAlmostEqual(k.beat(DROP + 0.25), round(k.beat(DROP + 0.25)), delta=0.05)
        self.assertEqual(k.in_bar(round(k.beat(DROP + 0.25))), 0)
        self.assertTrue([h for h in k.holes if abs(h[1] - 0.25 - DROP) < 0.05 and 0.2 < h[1] - h[0] < 0.7], k.holes)
        kinds = [p[1] for p in k.parts]
        self.assertIn("build", kinds)
        self.assertEqual(max(k.parts, key=lambda p: p[2])[1], "drop")

    def test_sound_is_not_kept(self):
        size = sum(f.stat().st_size for f in self.folder.iterdir())
        self.assertLess(size, 1.2e6)
        with np.load(self.known().path.with_suffix(".npz")) as z:
            self.assertEqual(sorted(z.files), ["beat", "fine", "gain", "heard", "kick", "peaks_k", "peaks_t"])

    def test_the_second_time(self):
        d = Desk(self.folder)
        seen = d.play(self.x, "First").seen
        exact = [(at, p) for at, p, _ in seen if p and p.exact]
        self.assertLess(exact[0][0], 5.0)
        self.assertLess(max(abs(p.at - at - 0.25) for at, p in exact), 0.004)
        self.assertGreater(len(exact), 0.9 * len(seen))
        self.assertTrue(any(p and not p.exact for at, p, _ in seen if at < 3), "roughly known from the start")
        self.assertRegex(seen[60][2], r"^Known: 1 drop, in \d+ bars$")
        self.assertRegex(seen[-10][2], "behind us")
        d.play(self.other, "Other", end=3).finish()
        self.assertEqual(len(d.know.book.songs), 1, "it isn't learned twice")

    def test_moved_paused_and_changed(self):
        d = Desk(self.folder)
        d.play(self.x, "First", end=12)
        self.assertTrue(d.seen[-1][1].exact)
        d.play(self.x, "First", start=25, end=33)                       # someone moved it
        self.assertFalse([1 for at, p, _ in d.seen if p and abs(p.at - at - 0.25) > 0.6 and at > 26.3], "no longer where it was")
        self.assertLess(abs(d.seen[-1][1].at - d.seen[-1][0] - 0.25), 0.004)
        d.play(np.zeros(3 * SR, np.float32), "First", playing=False, seconds=56.0)
        self.assertIsNone(d.know.place(d.t + 1000))
        # an app that says the old song goes on, but the sound is another: let go
        d.play(self.x, "First", end=10)
        d.play(self.other, "First", start=10, end=20)
        wrong = [at for at, p, _ in d.seen if p and p.exact]
        self.assertLess(max(wrong, default=10), 13.6)

    def test_another_version(self):
        folder = Path(self.dir.name) / "versions"
        d = Desk(folder)
        d.play(self.x, "Twice").play(self.x, "Next", end=2).finish()
        d.play(self.other, "Twice").play(self.x, "Next", end=2).finish()
        self.assertEqual(len(d.know.book.find("Twice", "Ada", 56.0)), 2)
        d.play(self.other, "Twice", end=20)
        self.assertTrue(d.seen[-1][1] and d.seen[-1][1].exact)

    def test_corrected_by_hand_and_forgotten(self):
        book = Book(self.folder)
        k = book.find("First", "Ada")[0]
        self.assertEqual(book.find("First (Bob Remix)", "Ada", 56.0), [])
        self.assertEqual(book.find("First", "Ada", 80.0), [])
        folder = Path(self.dir.name) / "hand"
        folder.mkdir()
        for p in (k.path, k.path.with_suffix(".npz")):
            (folder / p.name).write_bytes(p.read_bytes())
        d = json.loads(k.path.read_text())
        d["drops"], d["corrected"] = [{"at": 12.5, "size": 1.0, "sure": 1.0}], True
        (folder / k.path.name).write_text(json.dumps(d))
        (folder / "broken.json").write_text("{")
        book = Book(folder)
        self.assertEqual([x["at"] for x in book.songs[k.id].drops], [12.5])
        book.write(k.id, book.songs[k.id].d, book.songs[k.id].raw(), {"drops": [], "bpm": 1})
        book.read()
        self.assertEqual([x["at"] for x in book.songs[k.id].drops], [12.5])
        self.assertTrue(book.forget(k.id))
        self.assertEqual([p.name for p in folder.iterdir()], ["broken.json"])

    def test_by_ear(self):
        """No app, a little faster: the song tracker says which song, the sound where."""
        t = SongTracker("", str(self.folder))
        y = np.interp(np.arange(int(len(self.x) / 1.03)) * 1.03, np.arange(len(self.x)), self.x).astype(np.float32)
        d = Desk(self.folder)
        off = []
        for i in range(0, int(24 * SR), HOP):
            d.t += HOP / SR
            t.push(y[i:i + HOP], d.t)
            d.know.sound(y[i:i + HOP], d.t)
            if i // HOP % 26 == 25:
                s = t.song
                d.ears.now = Song(s.status, s.key, s.title, s.position, s.rate, s.confidence, s.confirmed_t, s.source, s.t + 1000) if s.key else s
                d.know.step(d.t + 1000)
                p = d.know.place(d.t + 1000)
                if p:
                    off.append(p.at - 0.25 - (i + HOP) / SR * 1.03)
        self.assertGreater(len(off), 20)
        self.assertLess(np.abs(off).max(), 0.02)
        nothing = SongTracker("", str(Path(self.dir.name) / "empty"))
        nothing.push(y[:HOP], 0.1)
        self.assertEqual(nothing.song.key, "")

    def test_in_pieces(self):
        """Half of it now, the rest another day, each with the app off by something else."""
        book = Book(Path(self.dir.name) / "pieces")
        sound = (self.x * 32767).astype(np.int16)
        job = {"title": "P", "artist": "A", "seconds": 56.0, "from": "", "id": "", "parts": [(0.0, sound[:30 * SR])]}
        i = work.learn(book, job)
        book.read()
        self.assertFalse(book.songs[i].full)
        self.assertEqual(book.songs[i].drops, [], "what wasn't heard isn't made up")
        self.assertEqual(work.learn(book, job | {"id": i, "parts": [(20.4, sound[20 * SR:])]}), i)
        book.read()
        k = book.songs[i]
        self.assertTrue(k.full)
        self.assertEqual(len(k.drops), 1)
        self.assertLess(abs(k.drops[0]["at"] - DROP), 0.02, "the second part was put right by the first")


class Using(unittest.TestCase):
    """A song that is known, without its sound."""

    def song(self):
        from know.book import Known
        return Known({"id": "k", "title": "T", "artist": "A", "seconds": 60.0, "heard": [[0, 60]], "bpm": 120.0, "beats": [[1.0, 0], [59.0, 116]], "counts": [[0, 0]],
                      "drops": [{"at": 17.0, "size": 0.6}, {"at": 41.0, "size": 1.0}], "holes": [[33.0, 33.4]], "end": 57.0, "energy": [60] * 29,
                      "parts": [[0.0, "intro", 0.4], [9.0, "build", 0.5], [17.0, "drop", 0.8], [25.0, "groove", 0.6], [33.0, "build", 0.5], [41.0, "drop", 1.0], [49.0, "outro", 0.4]]}, Path("k.json"))

    def run_(self, a, b, exact=lambda t: True, rate=1.0, fps=50):
        """{seconds in the song: (music, score)}"""
        k, reader, conductor, out = self.song(), Reader(), Conductor(seed=3), {}
        for i in range(int((b - a) * fps)):
            at, now = a + i / fps, 100 + i / fps / rate
            h = Heard(Grid(now - 0.2, 0.5, int(now * 2), 1, 4, 0.5, 0.5, "live"), Levels(0.5, 0.5, 0.5, 0.5, 0.5, False), Section())
            if exact(at) is not None:
                h = tell(Place(k, at, rate, exact(at)), now, h)
            m = reader.read(now, h)
            s = conductor.read(m)
            out[round(at, 3)] = SimpleNamespace(m=m.ahead(0, 0.02), mood=s.mood, hush=s.hush, colors=s.colors.name, drops=m.drops, level=s.level, strobe=s.strobe)
        return out

    def test_the_whole_song_is_ahead(self):
        r = self.run_(4, 57)
        self.assertEqual([t for t in r if r[t].drops != r.get(round(t - 0.02, 3), r[t]).drops], [17.0, 41.0])
        self.assertEqual((r[12.0].mood, r[17.1].mood, r[30.0].mood, r[37.0].mood, r[41.1].mood), ("build", "drop", "groove", "build", "drop"))
        self.assertAlmostEqual(r[12.0].m.to_drop, 10, delta=0.05)
        self.assertAlmostEqual(r[30.0].m.bar % 1, 0.5, delta=0.02)          # bar 1 begins at 1.0
        self.assertEqual((r[16.9].hush, r[17.02].hush), (1.0, 0.0))
        self.assertEqual((r[32.9].hush, r[33.1].hush, r[33.44].hush), (0.0, 1.0, 0.0))
        self.assertFalse(r[30.0].m.story.last and r[10.0].m.story.last)
        self.assertTrue(r[30.0].m.story.last)
        first, second = {r[t].colors for t in (17.1, 24.0)}, {r[t].colors for t in (41.1, 48.0)}
        self.assertFalse(first & second, "each drop has its own colours")
        self.assertGreater(r[44.0].level, r[20.0].level + 0.05, "the biggest is the brightest")
        self.assertLess(r[56.8].level, 0.2)

    def test_any_number_of_drops(self):
        from choreo.music import Story
        for n in range(14):
            c = Conductor(seed=n)
            c._prepare(Story(id="x" * n, drops=n, sizes=tuple(0.3 + 0.05 * (i * 5 % 14) for i in range(n))))
            plan = c.plan[1]
            self.assertEqual(len(plan), n)
            self.assertTrue(all(a != b for a, b in plan))
            self.assertTrue(all(x[0] != y[0] for x, y in zip(plan, plan[1:])), "two drops in a row look different")

    def test_faster(self):
        r = self.run_(30, 48, rate=1.05)
        self.assertAlmostEqual(r[35.0].m.bpm, 126, delta=0.2)
        self.assertEqual([t for t in r if r[t].drops], [t for t in r if t >= 41.0])

    def test_roughly_and_not_any_more(self):
        r = self.run_(4, 30, exact=lambda t: False)
        self.assertEqual(r[29.0].drops, 0, "a drop isn't fired on a guess")
        self.assertTrue(math.isinf(r[16.0].m.to_drop) and r[10.0].m.to_drop < 15)
        r = self.run_(30, 45, exact=lambda t: True if t < 37 else None)
        self.assertTrue(math.isinf(r[37.2].m.to_drop))
        self.assertEqual((r[41.1].drops, r[41.1].hush), (0, 0.0))

    def test_words(self):
        k = self.song()
        self.assertEqual([words(k, t) for t in (5, 16.9, 25, 45)], ["Known: 2 drops, next in 6 bars", "Known: 2 drops, next now", "Known: 2 drops, the last in 8 bars", "Known: 2 drops, all behind us"])

    def test_on_the_stage(self):
        k, now = self.song(), [500.0]
        place = [None]
        ears = SimpleNamespace(recent=[], levels=Levels(0.5, 0.5, 0.5, 0.5, 0.5, False), player=None, grid=Grid, section=Section, song=Song)
        know = SimpleNamespace(place=lambda t: Place(k, place[0] + t - 500, 1.0, True) if place[0] is not None else None,
                               state=lambda: {"text": "Known", "id": "k", "songs": 1, "title": "A - T"})
        stage = live.Stage(ears, None, know)
        stage.choose("forge")
        place[0] = 32.0
        bright = {}
        for i in range(100):
            now[0] = 500 + i / 50
            bright[round(32 + i / 50, 2)] = float(stage.draw("ceiling", now[0]).mean())
        self.assertEqual(max(v for t, v in bright.items() if 33.02 < t < 33.34), 0.0)
        self.assertGreater(max(v for t, v in bright.items() if 33.4 < t < 34), 0.0)
        self.assertEqual(stage._knows()["text"], "Known")


class Parts(unittest.TestCase):
    def test_place(self):
        x, y = music(3, 30), music(4, 30, bpm=128)
        f = trace.Finder(trace.unpack(trace.pack(trace.look(x))))
        a = int(12.345 * SR)
        noise = 0.002 * np.random.default_rng(0).standard_normal(8 * SR).astype(np.float32)
        at, fit, _ = f.place(trace.look(0.3 * x[a:a + 8 * SR] + noise), 13.0, 1.5)
        self.assertLess(abs(at - 12.345), 0.002)
        self.assertGreater(fit, 0.5)
        got = f.place(trace.look(y[a:a + 8 * SR]), 12.345, 1.5)
        self.assertLess(got[1] if got else 0, 0.4)
        self.assertIsNone(f.place(np.full((500, trace.BANDS), -90, np.float32), 12.0, 1.5), "silence fits nowhere")

    def test_worker_rests_and_ends(self):
        done, folder = threading.Event(), tempfile.mkdtemp()
        w = work.Work(folder, {"title": "A", "artist": "B", "seconds": 50.0, "from": "", "id": "", "parts": [(0.0, (music(5, 50) * 32767).astype(np.int16))]}, lambda i: done.set())
        time.sleep(1.0)
        w.rest(True)
        w.stop()
        self.assertTrue(done.wait(5), "whoever waits is told, whatever happened")

    def test_unheard_is_no_silence(self):
        raw = hear.blank(60)
        raw["fine"][:6000], raw["kick"][:6000], raw["heard"] = 150, 150, np.array([[0, 29.9]])
        d = hear.whole(raw)
        self.assertLess(np.ptp(d["fine"][100:].mean(1)), 1.0)
        self.assertEqual(understand(d)["drops"], [])



class WhenItBreaks(unittest.TestCase):
    """The lights go on, whatever happens to what is known."""

    def stage(self, know):
        from types import SimpleNamespace

        from choreo import live
        from listen.types import Grid, Levels, Section, Song
        ears = SimpleNamespace(recent=[], levels=Levels(0.8, 0.8, 0.8, 0.8, 0.8, False), section=lambda: Section(), grid=lambda: Grid(), song=lambda: Song(), player=None)
        stage = live.Stage(ears, None, know)
        stage.choose("plain")
        return stage

    def test_an_error_leaves_the_show_hearing_live(self):
        from types import SimpleNamespace
        asked = []

        def place(now):
            asked.append(now)
            raise RuntimeError("broken")
        s = self.stage(SimpleNamespace(place=place, state=lambda: None))
        with self.assertLogs("choreo", "ERROR"):
            for k in range(5):
                self.assertEqual(s.draw("ceiling", 100 + k / 40).shape, (8, 200, 3))
        self.assertEqual(len(asked), 1)
        self.assertIsNone(s.state()["know"])

    def test_nonsense_that_is_known_doesnt_stop_it_either(self):
        from types import SimpleNamespace
        s = self.stage(SimpleNamespace(place=lambda now: SimpleNamespace(song=None, at=float("nan"), rate=0.0, exact=True), state=lambda: None))
        with self.assertLogs("choreo", "ERROR"):
            self.assertEqual(s.draw("triangle", 100.0).shape, (1014, 3))

    def test_a_frozen_thread_is_not_believed(self):
        import time
        from types import SimpleNamespace

        from know import knower
        k = knower.Knower.__new__(knower.Knower)
        k.found, k.alive = (SimpleNamespace(knows=lambda at: True), 10.0, time.perf_counter(), 1.0, True), time.perf_counter()
        self.assertIsNotNone(k.place(time.perf_counter()))
        k.alive -= knower.FROZEN_S + 1
        self.assertIsNone(k.place(time.perf_counter()))


if __name__ == "__main__":
    unittest.main()
