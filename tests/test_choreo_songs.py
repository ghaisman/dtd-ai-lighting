"""Premade shows: they keep to the limits, start anywhere, and stay in step with the recording.

    python tests/test_choreo_songs.py
"""
import contextlib
import io
import json
import subprocess
import sys
import types
import unittest
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from types import SimpleNamespace

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from choreo import live                                              # noqa: E402
from choreo.check import report                                      # noqa: E402
from choreo.songs.__main__ import draw                               # noqa: E402
from choreo.songs.clock import SongClock, same_song                  # noqa: E402
from choreo.songs.guide import sound                                 # noqa: E402
from choreo.songs.show import SongShow, names                        # noqa: E402
from choreo.songs.tune import DATA, Tune                             # noqa: E402
from listen.hits import HitDetector                                  # noqa: E402
from listen.player import shot_of                                    # noqa: E402
from listen.types import HOP, SR, Grid, Hit, Levels, PlayerInfo, Section, Song      # noqa: E402

TUNES = {p.stem: Tune(p.stem) for p in sorted(DATA.glob("*.json"))}


def play(job):
    """A third of a show in a process of its own: what is wrong with it."""
    name, part = job
    show, n = SongShow(name), 4
    third = show.tune.seconds / n
    with contextlib.redirect_stdout(io.StringIO()):
        r = draw(show, part * third, (part + 1) * third, screen=False)
        bad = [b for b in report(r) if " ms a frame" not in b]
    k = len(r["log"]) // 2
    again = show.draw(r["log"][k][0])
    if (np.abs(again.ceiling * 255 - r["ceiling"][k]) > 1).any() or (np.abs(again.triangle * 255 - r["triangle"][k]) > 1).any():
        bad.append("it isn't the same when started in the middle")
    return bad, sum(x[7] for x in r["log"]) / r["fps"], float(r["ceiling"].mean())


class Shows(unittest.TestCase):
    def test_limits(self):
        jobs = [(n, k) for n in names() for k in range(4)]
        strobe, light = {}, {}
        with ProcessPoolExecutor(3) as ex:
            for (n, k), (bad, s, y) in zip(jobs, ex.map(play, jobs)):
                strobe[n], light[n] = strobe.get(n, 0) + s, light.get(n, 0) + y
                with self.subTest(song=n, part=k):
                    self.assertEqual(bad, [])
        for n, s in strobe.items():
            self.assertLess(s, 0.13 * TUNES[n].seconds, f"{n} strobes too much")
            self.assertGreater(light[n], 2, f"{n} is dark")


def drums(tune, a, b, rng, late=0.0, miss=0.25, extra=0.15, jitter=0.006):
    """What the listeners would report between two places in the song."""
    out = []
    for kind in ("kick", "snare"):
        for t in tune.ear[kind]:
            if a <= t < b and rng.random() > miss:
                out.append(Hit(t + rng.normal(late, jitter), kind, 0.8))
            if a <= t < b and rng.random() < extra:
                out.append(Hit(rng.uniform(a, b), kind, 0.5))
    return sorted(out, key=lambda h: h.t)


class Start(unittest.TestCase):
    def test_nothing_stalls_when_a_song_begins(self):
        """What takes long to prepare is prepared while the shows load. In a process of its own: here everything is warm already."""
        code = ("import time\nfrom choreo.songs.show import SongShow, names\nshows = [SongShow(n) for n in names()]\n"
                "for s in shows:\n    for t in (0.0, 0.1, s.tune.seconds / 2):\n        a = time.process_time()\n"
                "        s.draw(t, ('ceiling', 'triangle', 'movers', 'screen'))\n        k = time.process_time() - a\n        if k > .5: print(s.slug, 'at', round(t), 's takes', round(k, 1), 's')\n")
        run = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, cwd=Path(__file__).resolve().parent.parent, timeout=100)
        self.assertEqual((run.stdout, run.returncode), ("", 0), run.stderr[-500:])


class Clock(unittest.TestCase):
    def test_titles(self):
        def ok(slug, title, artist, seconds):
            return same_song(TUNES[slug], title, artist, seconds)
        self.assertTrue(ok("pop_off", "Pop Off", "GRiZ, Levity", 196))
        self.assertTrue(ok("type_shit", "TYPE SH*T (feat. Duke Deuce)", "Crankdat", 212.8))
        self.assertTrue(ok("bunker_buster", "Bunker Buster - VIP", "Excision", 291))
        self.assertFalse(ok("bunker_buster", "Bunker Buster", "Excision", 240))
        self.assertFalse(ok("pop_off", "Pop Off (Extended)", "GRiZ, Levity", 260))
        self.assertFalse(ok("angst", "Angst", "Rammstein", 220))

    def test_finds_the_place_from_the_drums(self):
        """The app is off by up to a quarter of a second, as it usually is: then the drums may never settle on a wrong place. Every
        second time it is off by up to half a second: where all beats sound alike the one next to it is then nearer, that happens."""
        off = []
        for slug, tune in TUNES.items():
            rng = np.random.default_rng(sum(map(ord, slug)))           # its own dice: another song in the folder changes nothing for this one
            busy = [a for a in np.arange(10, tune.seconds - 30, 7) if min(len(drums(tune, a, a + 12, rng, miss=0, extra=0)), 60) >= 40]
            for i, a in enumerate(busy[:: max(1, len(busy) // 8)]):
                much = 0.5 if i % 2 else 0.25
                wrong = rng.uniform(-much, much)
                c = SongClock({slug: SimpleNamespace(tune=tune)})
                c.player(PlayerInfo(tune.title, tune.artists[0], tune.seconds, a + wrong, True, "Spotify", 1000.0))
                hits = drums(tune, a, a + 14, rng)
                for k in range(140):
                    now = 1000 + k / 10
                    c.hear([Hit(h.t - a + 1000, h.kind, h.strength) for h in hits if now - 0.1 <= h.t - a + 1000 < now])
                    got = c.where(now)
                off.append((slug, round(a), abs(got[1] - (a + now - 1000)), c.known, much))
        good = [o for o in off if o[2] < 0.03]
        print(f"{len(good)} of {len(off)} places found to 30 ms;", [o for o in off if o[2] >= 0.03])
        self.assertGreater(len(good), 0.8 * len(off))
        sure = {m: [o for o in off if o[3] and o[4] == m] for m in (0.25, 0.5)}
        self.assertEqual([o for o in sure[0.25] if o[2] >= 0.03], [], "sure and wrong")
        self.assertLessEqual(len([o for o in sure[0.5] if o[2] >= 0.03]), 0.1 * len(sure[0.5]), "sure and wrong too often")

    def test_through_the_real_ears(self):
        """The stand-in soundtrack through the real drum detector, with Spotify 0.3 s off."""
        tune = TUNES["postman"]
        x, ears, c = sound(tune), HitDetector(), SongClock({"postman": SimpleNamespace(tune=tune)})
        a = 30.0
        c.player(PlayerInfo("Postman", "Levity", 191, a + 0.3, True, "Spotify", 0.0))
        for k in range(int(12 * SR / HOP)):
            t = (k + 1) * HOP / SR
            i = int(a * SR) + k * HOP
            c.hear(ears.push(x[i:i + HOP], t))
            got = c.where(t)
        self.assertTrue(c.known)
        self.assertLess(abs(got[1] - (a + t)), 0.03)

    def test_a_song_that_bends_its_tempo(self):
        t = TUNES["rising_tides"]
        for bar, at in ((1, 1.593), (89, 149.28), (105, 175.962), (107, 179.318), (109, 182.675)):
            self.assertAlmostEqual(t.time(bar), at, delta=0.004)
            self.assertAlmostEqual(t.at(at).bar, bar, delta=0.003)
        beats = [t.at(x).beat for x in np.arange(0, t.seconds, 0.05)]
        self.assertGreater(min(np.diff(beats)), 0)
        self.assertLess(t.at(157).bpm, 137)
        self.assertGreater(t.at(173).bpm, 150)

    def test_pause_seek_and_other_songs(self):
        c = SongClock({k: SimpleNamespace(tune=t) for k, t in TUNES.items()})
        say = lambda title, artist, pos, t, on=True: c.player(PlayerInfo(title, artist, 0, pos, on, "Spotify", t))      # noqa: E731
        say("Pop Off", "GRiZ, Levity", 10, 100)
        self.assertEqual(c.where(101.0), ("pop_off", 11.0))
        say("Pop Off", "GRiZ, Levity", 11.5, 101.5, False)
        self.assertIsNone(c.where(102))
        c.off, c.known = 0.2, True
        say("Pop Off", "GRiZ, Levity", 90, 103)
        self.assertEqual((c.where(103.0), c.known), (("pop_off", 90.0), False))
        say("Something Else", "Someone", 1, 104)
        self.assertIsNone(c.where(104))
        heard = Song("locked", "k", "Levity - Postman", 50.0, 1.0, 0.9, t=104.0)
        self.assertEqual(c.where(105.0, heard), ("postman", 51.0))

    def test_what_spotify_says_on_a_mac(self):
        s = shot_of("Pop Off\tLevity\t196115\t12,5\tplaying\n")
        self.assertEqual((s.title, s.artist, s.playing, s.duration, s.position), ("Pop Off", "Levity", True, 196.115, 12.5))
        self.assertIsNone(shot_of("-\n"))


class Lyrics(unittest.TestCase):
    def test_words_from_the_owners_recording(self):
        import tempfile
        from unittest import mock

        from choreo.songs import lyrics
        tune = Tune("pop_off")
        with tempfile.TemporaryDirectory() as d, mock.patch.object(lyrics, "LEARNED", Path(d)):
            lyrics._lines.cache_clear()
            self.assertIsNone(tune.at(20.0).line(), "no recording, no words")
            words = [[20.0, 20.3, "la", 0.9], [20.4, 20.7, "li", 0.9], [20.8, 21.0, "lu.", 0.9], [21.1, 21.3, "mumble", 0.2], [25.0, 25.4, "end", 0.95]]
            with open(Path(d, "x.zip"), "wb") as f:
                np.savez(f, about=np.array(json.dumps({"title": "Pop Off", "artist": "GRiZ", "duration": 193, "words": words})))
            lyrics._lines.cache_clear()
            self.assertEqual([x.text for x in lyrics.lines(tune)], ["LA LI LU", "END"])
            self.assertEqual(tune.at(20.9).line().text, "LA LI LU")
            self.assertIsNone(tune.at(23.0).line())
            text = "we are la la. Going to the river of gold".split()
            line = lyrics.Line(tuple(lyrics.Word(w.upper().strip("."), k * 0.4, k * 0.4 + 0.3, w[0].isupper()) for k, w in enumerate(text)), 0.0, 3.5)
            got = [g.text for g in lyrics.groups(line, 14)]
            self.assertEqual(" ".join(got), line.text)
            self.assertTrue(any(g.startswith("GOING") for g in got), got)
            self.assertFalse(any(g.split()[-1] in ("TO", "THE", "OF") for g in got), got)
            Path(d, "pop_off-words.txt").write_text("# corrected\n20.0 0.3 ah\n\n20.4 0.3 oh\n", encoding="utf-8")
            lyrics._lines.cache_clear()
            self.assertEqual([x.text for x in lyrics.lines(tune)], ["AH OH"])
        lyrics._lines.cache_clear()


class Versions(unittest.TestCase):
    def test_saving_and_restoring_gives_the_same_file(self):
        from choreo.songs.versions import HERE, _back, _files, _moved
        for n in names():
            for f in _files(HERE, n):
                text = f.read_text(encoding="utf-8")
                self.assertEqual(_back(_moved(text, "first")), text, f.name)

    def test_the_first_versions_still_play(self):
        from choreo.songs.versions import versions
        for n in ("pop_off", "ignition", "rising_tides"):
            self.assertEqual(versions(n)[0], ("first", "First version"))
            r = SongShow(n, "first").draw(60.0, ("ceiling", "triangle", "movers", "screen"))
            self.assertGreater(r.ceiling.max() + r.screen.max(), 0.01)


class Live(unittest.TestCase):
    def test_takes_over_and_gives_back(self):
        red = types.SimpleNamespace(ABOUT="", SCENES=[(-9, lambda q, m, r: (r.ceiling.__setitem__(..., (1, 0, 0)), r.heads.dim.__setitem__(slice(None), 1)))])
        show = SongShow.__new__(SongShow)
        show.module, show.tune, show.scenes, show.starts, show.end = red, TUNES["pop_off"], red.SCENES, [-9], 120
        ears = SimpleNamespace(recent=[], levels=Levels(0.8, 0.8, 0.8, 0.8, 0.8, False), section=lambda: Section(), grid=lambda: Grid(), song=lambda: Song(), player=None)
        s = live.Stage(ears)
        s.choose("plain")
        s.clock = SongClock({"pop_off": show})
        pure = lambda x: bool((x[..., 0] == 1).all() and x[..., 1:].max() == 0)      # noqa: E731
        self.assertFalse(pure(s.draw("ceiling", 100.0)))
        ears.player = PlayerInfo("Pop Off", "Levity", 196.1, 30.0, True, "Spotify", 100.0)
        self.assertTrue(pure(s.draw("ceiling", 100.1)))
        self.assertEqual(s.draw("movers", 100.1).dim.min(), 1)
        self.assertEqual(s.state()["premade"]["title"], "Pop Off")
        s.desk.do("off", "ceiling", True)
        self.assertEqual(s.draw("ceiling", 100.2).max(), 0)
        s.desk.do("off", "ceiling", False)
        s.own = False
        self.assertFalse(pure(s.draw("ceiling", 100.3)))
        s.own = True
        s.desk.do("drop")
        self.assertFalse(pure(s.draw("ceiling", 100.4)), "a drop by hand is seen")
        for k in range(100):
            x = s.draw("ceiling", 100.5 + k / 10)
        self.assertTrue(pure(x))
        ears.player = PlayerInfo("Else", "Else", 100, 1.0, True, "Spotify", 111.0)
        self.assertFalse(pure(s.draw("ceiling", 111.1)))


if __name__ == "__main__":
    unittest.main()
