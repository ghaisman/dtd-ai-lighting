"""Two versions of a premade show: which one a song gets, and the other one beside it for whoever compares.

    python tests/test_choreo_versions.py
"""
from __future__ import annotations

import json
import socket
import sys
import threading
import time
import types
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from choreo import live                                                          # noqa: E402
from choreo.live import AUTO, LEAD                                               # noqa: E402
from choreo.songs.clock import SongClock                                         # noqa: E402
from choreo.songs.show import SongShow                                           # noqa: E402
from choreo.songs.tune import Tune                                               # noqa: E402
from listen.types import Grid, Levels, PlayerInfo, Section, Song                 # noqa: E402
from visualizer import receiver, second                                          # noqa: E402

TUNES = {n: Tune(n) for n in ("pop_off", "postman")}
WINDOW = receiver.load_room()["dmx_window"]


def made_up(slug: str, light: float, head: str) -> SongShow:
    """A show whose ceiling says who draws it and when: red is the show, green the seconds."""
    def scene(q, m, r):
        r.ceiling[..., 0], r.ceiling[..., 1] = light, m.pos % 1
        r.triangle[..., 0], r.heads.dim[:], r.heads.color = light, light, [head] * 12
        if r.screen is not None:
            r.screen[:, 100:200, 0] = light
    s = SongShow.__new__(SongShow)
    s.module = types.SimpleNamespace(ABOUT="", SCENES=[(-9, scene)], SCREEN=True)
    s.tune, s.scenes, s.starts, s.end = TUNES[slug], s.module.SCENES, [-9], 120
    return s


def stage() -> live.Stage:
    """Pop Off, half red today and full red in its first version, at second 30 when it is 100; Postman has one version."""
    ears = SimpleNamespace(recent=[], levels=Levels(0.8, 0.8, 0.8, 0.8, 0.8, False), section=lambda: Section(), grid=lambda: Grid(), song=lambda: Song(),
                           player=PlayerInfo("Pop Off", "Levity", 196.1, 30.0, True, "Spotify", 100.0))
    live.NAMES["plain"] = "plain"
    with mock.patch.object(live, "song_names", lambda: []):
        s = live.Stage(ears)
    s.choose("plain")
    s.effect = "plain"
    s.clock = SongClock({"pop_off": made_up("pop_off", 0.5, "red"), "postman": made_up("postman", 0.25, "blue")})
    s.older = {"pop_off": {"first": ("First version", made_up("pop_off", 1.0, "green"))}, "postman": {}}
    return s


def red(light) -> float:
    return round(float(light[..., 0].max()), 3)


class Choice(unittest.TestCase):
    def setUp(self):
        self.s = stage()
        self.s.draw("ceiling", 100.1)

    def test_from_the_next_frame_on_at_the_same_place(self):
        a = self.s.draw("ceiling", 100.2)
        self.assertEqual(self.s.prefer("first"), "")
        b = self.s.draw("ceiling", 100.2)
        self.assertEqual((red(a), red(b)), (0.5, 1.0))
        self.assertAlmostEqual(float(a[0, 0, 1]), float(b[0, 0, 1]), 5)
        for surface in ("triangle", "screen"):
            self.assertEqual(red(self.s.draw(surface, 100.2)), 1.0, surface)
        self.assertEqual(self.s.draw("movers", 100.2).color[0], "green")
        self.assertEqual(self.s.prefer(), "")                                    # the other of the two
        self.assertEqual(red(self.s.draw("ceiling", 100.21)), 0.5)

    def test_remembered_for_each_song(self):
        self.s.prefer("first")
        self.s.ears.player = PlayerInfo("Postman", "Levity", 0, 10.0, True, "Spotify", 101.0)
        self.assertEqual(red(self.s.draw("ceiling", 101.1)), 0.25)
        self.assertEqual(self.s.state()["premade"]["version"], "")
        self.s.ears.player = PlayerInfo("Pop Off", "Levity", 0, 10.0, True, "Spotify", 102.0)
        self.assertEqual(red(self.s.draw("ceiling", 102.1)), 1.0)

    def test_one_version_is_compared_with_the_design(self):
        self.s.ears.player = PlayerInfo("Postman", "Levity", 0, 10.0, True, "Spotify", 101.0)
        self.s.draw("ceiling", 101.1)
        self.assertEqual(self.s.other("postman"), AUTO)
        self.assertNotEqual(red(self.s.beside("ceiling", 101.1, 0.02)[0]), 0.25)
        self.s.prefer()                                                           # change places
        self.assertEqual((self.s.version("postman"), self.s.other("postman")), (AUTO, ""))
        self.assertFalse(self.s.state()["premade"]["on"])
        self.assertEqual(red(self.s.beside("ceiling", 101.1, 0.02)[0]), 0.25)
        self.s.ears.player = PlayerInfo("Pop Off", "Levity", 0, 10.0, True, "Spotify", 102.0)
        self.assertEqual(red(self.s.draw("ceiling", 102.1)), 0.5, "that was about the other song only")

    def test_the_desk_can_still_leave_it_to_the_design(self):
        self.s.premade(False)
        self.assertEqual((self.s.version("pop_off"), self.s.other("pop_off")), (AUTO, ""))
        self.s.prefer("first")
        self.assertTrue(self.s.own)
        self.s.prefer(AUTO)
        self.s.premade(True)
        self.assertEqual(self.s.version("pop_off"), "")

    def test_three_versions(self):
        s = self.s
        s.older["pop_off"]["second"] = "Second version", made_up("pop_off", 0.75, "blue")
        self.assertEqual([v for v, _ in s.choices("pop_off")], ["first", "second", "", AUTO])
        self.assertEqual(s.other("pop_off"), "second")
        s.prefer(None, "first")
        self.assertEqual((s.version("pop_off"), s.other("pop_off")), ("", "first"))
        s.prefer("second")                                                        # the other one stays
        self.assertEqual((s.version("pop_off"), s.other("pop_off")), ("second", "first"))
        s.prefer(None, "second")                                                  # the right one gets what is left: they change places
        self.assertEqual((s.version("pop_off"), s.other("pop_off")), ("first", "second"))
        s.prefer("", "first")
        self.assertEqual((s.version("pop_off"), s.other("pop_off")), ("", "first"))

    def test_nonsense_is_refused(self):
        self.assertTrue(self.s.prefer("ninth"))
        self.assertTrue(self.s.prefer("", "ninth"))
        self.s.ears.player = None
        self.s.clock.app = None
        self.s.draw("ceiling", 103.0)
        self.assertTrue(self.s.prefer("first"))
        self.assertIsNone(self.s.beside("ceiling", 103.0, 0.02))


class Beside(unittest.TestCase):
    def test_the_real_room_does_not_notice(self):
        """Every frame of the lamps is the same with and without somebody who compares."""
        def run(compare):
            s, out = stage(), []
            for k in range(60):
                t = 100.1 + k / 60
                for surface in ("ceiling", "triangle", "movers", "screen"):
                    x = s.draw(surface, t)
                    out.append(x.dim.tobytes() if surface == "movers" else x.tobytes())
                    if compare:
                        s.beside(surface, t, 1 / 60)
                if k == 30:
                    s.prefer("first")
                if k in (20, 40):
                    s.desk.do("hold", "freeze", k == 20)
            return out, s.strobe, s.may, dict(s.drawn)
        self.assertEqual(run(False), run(True))

    def test_the_hand_on_the_desk_counts_in_both(self):
        s = stage()
        s.draw("ceiling", 100.1)
        s.desk.do("ceiling", 0.5)
        self.assertEqual((red(s.draw("ceiling", 100.2)), red(s.beside("ceiling", 100.2, 0.02)[0])), (0.125, 0.25))
        s.desk.do("hold", "dark", True)
        self.assertEqual(s.beside("ceiling", 100.2, 0.02)[0].max(), 0)

    def test_the_line(self):
        """The second room goes to the visualizer while it asks, and stops when it doesn't."""
        self.assertRaises(ValueError, second.Second, ("192.168.1.5", 4048))
        line, rows, stop = receiver.Line(1600 * 3 + 1014 * 3 + WINDOW["count"]), receiver.DDPFrame(512 * 64), threading.Event()
        a, b = (socket.socket(socket.AF_INET, socket.SOCK_DGRAM) for _ in range(2))
        for x in (a, b):
            x.bind(("127.0.0.1", 0))
            x.settimeout(0.2)
        s = stage()
        s.ears.player = PlayerInfo("Pop Off", "Levity", 196.1, 30.0, True, "Spotify", time.perf_counter())
        s.draw("ceiling", time.perf_counter())
        two = second.Second(a.getsockname(), b.getsockname())
        two.stage = lambda: s
        threads = [
            threading.Thread(target=line.loop, args=(a, stop), daemon=True),
            threading.Thread(target=receiver.Receiver._loop, args=(SimpleNamespace(_stop=stop), b, rows.feed), daemon=True), two]
        try:
            for x in threads:
                x.start()
            time.sleep(0.4)
            told = line.state()
            self.assertEqual((told["song"], told["version"], told["other"], told["why"]), ("pop_off", "", "first", ""))
            self.assertEqual((line.count, rows.count), (0, 0), "nobody asked yet")
            line.say({"watch": True})
            time.sleep(0.5)
            self.assertGreater(line.count, 10)
            self.assertGreater(rows.count, 8)
            lights = line.lights()
            self.assertEqual((lights[0], lights[4800]), (255, 255))
            self.assertEqual(np.frombuffer(rows.data, np.uint8).reshape(64, 512, 3)[5, 150].tolist(), [round(255 * live.cfg.MATRIX_BRIGHTNESS), 0, 0])
            head = receiver.load_room()["movers"][0]
            self.assertGreater(lights[4800 + 3042 + head["address"] - WINDOW["first"] + 5], 0, "a colour on its wheel")
            line.say({"version": None})
            time.sleep(0.15)
            self.assertEqual((s.version("pop_off"), line.state()["version"], line.lights()[0]), ("first", "first", 128))
            time.sleep(second.WATCHED_S)
            n = line.count
            time.sleep(0.2)
            self.assertEqual(line.count, n, "nobody compares any more")
        finally:
            two.stop()
            stop.set()
            for x in threads:
                x.join(1)
            for x in (a, b, two.sock):
                x.close()

    def test_only_the_visualizer_can_ask_for_it(self):
        text = "".join((ROOT / f).read_text(encoding="utf-8") for f in ("soundserver.py", "dmx/show.py", "choreo/screens/output.py"))
        self.assertNotIn("beside(", text)
        self.assertNotIn("visualizer.second", text)


class Songs(unittest.TestCase):
    def test_every_kept_version_is_there_from_the_start(self):
        with mock.patch.object(live, "song_names", lambda: ["ignition"]):
            s = live.Stage(SimpleNamespace(recent=[], player=None))
        s.look = live.design.Look("plain")
        self.assertIn("first", s.older["ignition"])
        self.assertEqual(s.choices("ignition")[-2:], [("", "Today's"), (AUTO, "Automatic")])
        json.dumps(s.choices("ignition"))
        s.song, s.song_t = ("ignition", 60.0), 10.0
        s.effect = "plain"
        live.NAMES["plain"] = "plain"
        want = SongShow("ignition", "first").draw(60 + LEAD["ceiling"], ("ceiling",)).ceiling
        self.assertLess(float(np.abs(s.beside("ceiling", 10.0, 0.02)[0] - want).max()), 1e-6)



class Broken(unittest.TestCase):
    def test_a_song_whose_show_is_broken_gets_its_older_version(self):
        from unittest import mock

        from choreo import live
        real = live.SongShow

        def fails(slug, version=""):
            if slug == "ignition" and not version:
                raise SyntaxError("half written")
            return real(slug, version)
        with mock.patch.object(live, "SongShow", fails), self.assertLogs("choreo", "WARNING"):
            shows = live._shows()
        self.assertEqual(shows["ignition"].version, "first")
        self.assertEqual(shows["pop_off"].version, "")


if __name__ == "__main__":
    unittest.main()
