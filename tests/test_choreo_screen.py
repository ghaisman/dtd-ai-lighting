"""The LED screen: the drawing tools, the limits, every design's pictures, the companion of the premade shows, the way out.

    python tests/test_choreo_screen.py
"""
from __future__ import annotations

import contextlib
import io
import itertools
import socket
import sys
import unittest
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import config as cfg                                                 # noqa: E402
from choreo import check, design, live                               # noqa: E402
from choreo import screen as S                                       # noqa: E402
from choreo.render import Pictures, draw                             # noqa: E402
from choreo.room import SCREEN_X, SCREEN_Y                           # noqa: E402
from choreo.screens import companion, output                         # noqa: E402
from choreo.songs.clock import SongClock                             # noqa: E402
from choreo.songs.show import SongShow, names                        # noqa: E402
from listen.types import Grid, Levels, PlayerInfo, Section, Song     # noqa: E402
from test_choreo import song                                         # noqa: E402
from visualizer.receiver import DDPFrame                             # noqa: E402


def play(name):
    """A design's screen over a short song with a drop, and what is wrong with it."""
    tr, bad, seen = song(), [], {}
    with contextlib.redirect_stdout(io.StringIO()):
        r = draw(tr, name, 0, 40, keep=lambda t, p: seen.setdefault(round(t * 40), p), song=("Rising Tides", "Levity"))
        bad += [b for b in check.report(r) if " ms a frame" not in b]
    y, t = r["screen"]["level"], np.array([x[0] for x in r["log"]])
    if y[(t > 33.95) & (t < 34.2)].max() > 0.01:
        bad.append("not dark in the last beat before a known drop")
    if name != "plain" and y[(t > 34.3) & (t < 40)].mean() < 1.5 * y[(t > 17) & (t < 33)].mean():
        bad.append("the drop is no brighter than what comes before")
    if y.mean() > 0.25:
        bad.append(f"too bright: {y.mean():.2f}")
    again = {}
    draw(song(), name, 0, 7, keep=lambda t, p: again.setdefault(round(t * 40), p), song=("Rising Tides", "Levity"))
    if any((again[k] != seen[k]).any() for k in again):
        bad.append("the same song looks different the second time")
    return bad


def go_with(name):
    """The companion over two stretches of a premade show."""
    show, bad = SongShow(name), []
    if getattr(show.module, "SCREEN", False):
        surfaces = ("screen",)
    else:
        surfaces = ("ceiling", "triangle", "screen")
    for a in (0.3, 0.62):
        p, log, white = Pictures(), [], []
        for k in range(200):
            t = show.tune.seconds * a + k / 40
            r = show.draw(t, surfaces)
            p.add(r.screen, t, r.strobe)
            log.append(r.strobe)
            white.append(float(r.screen.min(2).mean()) > 0.7)
            if "ceiling" in surfaces:
                room = max(r.ceiling.max(), r.triangle.max())
                if r.screen.max() > room + 1e-5:
                    bad.append(f"brighter than the room at {t:.1f}")
        y = np.array(p.level)
        if ((check._flashes(y, 40) > 3.5) & (np.convolve(log, np.ones(40), "same") == 0)).any():
            bad.append("flashes")
        if "ceiling" not in surfaces:           # a show with pictures of its own may have a bright moment, but no long white
            run = max((len(list(g)) for w, g in itertools.groupby(white) if w), default=0)
            if run > 13:
                bad.append(f"white for {run / 40:.2f} s")
        elif y.max() > 0.6:
            bad.append(f"too bright {y.max():.2f}")
        if (show.draw(t, ("screen",)).screen != r.screen).any():
            bad.append("it isn't the same when started in the middle")
    return bad


class Tools(unittest.TestCase):
    def test_letters(self):
        for text, width in (("POP", 480), ("OVERTHINKER", 500), ("ÀÉ Ñ-2", 300)):
            on = np.flatnonzero((S.fill(S.letters(text, 40, 10, width=width)) > 0.5).any(0))
            self.assertLess(abs(on[0] - (256 + 10 - width / 2)), 15, text)
            self.assertLess(abs(on[-1] - (256 + 10 + width / 2)), 15, text)
        up = np.flatnonzero((S.fill(S.letters("H", 40, 0, 5)) > 0.5).any(1))
        self.assertEqual((up[0], up[-1]), (32 - 5 - 20, 32 - 5 + 19))
        self.assertTrue(S.can_spell("Rising Tides (2-Step)") and not S.can_spell("東京"))
        for text in ("Pop", "2-Step Nassau", "Everything In Its Right Place"):
            self.assertIsNotNone(S.set_name(text))
        for t, h, w, _ in S.set_name("The Less I Know The Better"):
            self.assertGreater(h, 18)
            self.assertLess(w, 512)

    def test_where_things_are(self):
        self.assertLess(S.X[0, 0], 0)
        self.assertTrue((np.sign(S.full(S.X)) == np.sign(SCREEN_X)).all() and (np.sign(S.full(S.Y)) == np.sign(SCREEN_Y)).all())
        x = S.fill(S.box(-100, 20, 40, 10))
        self.assertAlmostEqual(float(x.sum()), 400, delta=8)
        self.assertGreater(x[12, 156], 0.9)
        self.assertGreater(S.slide(x, 50, -30)[42, 206], 0.9)
        self.assertGreater(S.zoom(x, 2)[24 - 32 + 0, 56], -1)
        self.assertGreater(S.sparks(0.1, 60, 1).sum(), 20)
        self.assertEqual(S.sparks(0.9, 60, 1).max(), 0)

    def test_nothing_breaks(self):
        for x in (S.noise(S.X / 40, S.Y / 9, 3.3), S.noise(S.full(S.X) / 40, S.full(S.Y) / 9, 3.3), S.smoke(S.X / 40, S.Y / 9, 1), S.stripes(S.depth(0) * 3), S.stripes(S.depth(3) * 3 + 0.4, 0.3),
                  S.echo(S.stroke(S.disc(0, 0, 9), 2)), S.blur(S.fill(S.disc(0, 0, 9))), S.between(-5, 5), S.bloom(S.fill(S.disc(0, 0, 9)))):
            self.assertEqual(x.shape, (64, 512))
            self.assertTrue(np.isfinite(x).all() and x.min() > -0.01 and x.max() < 1.6)
        a, b = S.noise(S.X / 40, S.Y / 9, 3.3), S.noise(S.full(S.X) / 40, S.full(S.Y) / 9, 3.3)
        self.assertLess(np.abs(a - b).max(), 1e-4)


class Limits(unittest.TestCase):
    def run_guard(self, frame, seconds, strobe=False):
        g = output.Guard()
        return np.array([output.level(g(frame(k / 40), k / 40, strobe)) for k in range(int(seconds * 40))])

    def test_white(self):
        y = self.run_guard(lambda t: S.dark() + 1, 2)
        self.assertGreater(y[8], 0.95)
        self.assertLess(y[20:].max(), 0.2)
        y = self.run_guard(lambda t: S.dark() + 1 if t % 1 < 0.2 else S.dark(), 3)
        self.assertGreater(y[-40:].max(), 0.95, "short flashes are left alone")
        y = self.run_guard(lambda t: S.dark() + (1, 0, 0), 2)
        self.assertGreater(y.min(), 0.95, "colour is not white")

    def test_flashes(self):
        blink = lambda t: S.dark() + (0.8 if t * 7 % 1 < 0.5 else 0)      # noqa: E731
        self.assertLessEqual(check._flashes(self.run_guard(blink, 4), 40).max(), 3)
        self.assertGreaterEqual(check._flashes(self.run_guard(blink, 4, True), 40).max(), 7)
        slow = lambda t: S.dark() + (0.8 if t * 2 % 1 < 0.3 else 0)       # noqa: E731
        self.assertGreater(self.run_guard(slow, 4)[-40:].max(), 0.75)

    def test_out(self):
        """What is sent arrives as it was."""
        rx, got = socket.socket(socket.AF_INET, socket.SOCK_DGRAM), DDPFrame(64 * 512)
        rx.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 1 << 20)
        rx.bind(("127.0.0.1", 0))
        rx.settimeout(2)
        p = output.wire(np.random.default_rng(1).random((64, 512, 3), np.float32), 0.5)
        self.assertLessEqual(p.max(), 128)
        output.send(p, rx.getsockname())
        while not got.feed(rx.recv(65535)):
            pass
        self.assertTrue((np.frombuffer(got.data, np.uint8).reshape(64, 512, 3) == p).all())
        rx.close()


class Pictures_(unittest.TestCase):
    def test_designs(self):
        jobs = [n for n in design.names()]
        with ProcessPoolExecutor(3) as ex:
            for n, bad in zip(jobs, ex.map(play, jobs)):
                with self.subTest(design=n):
                    self.assertEqual(bad, [])

    def test_premade(self):
        jobs = names()
        with ProcessPoolExecutor(3) as ex:
            for n, bad in zip(jobs, ex.map(go_with, jobs)):
                with self.subTest(song=n):
                    self.assertEqual(bad, [])

    def test_companion_shows_the_room(self):
        dark = np.zeros((8, 200, 3), np.float32), np.zeros((1014, 3), np.float32)
        for k in range(len(companion.GLASS)):
            self.assertEqual(companion.companion(*dark, k).max(), 0)
            left = dark[0].copy()
            left[:, 100:] = 1, 0, 0                          # the DJ's right is the crowd's left
            x = companion.companion(left, dark[1], k)
            self.assertGreater(x[:, :250].sum(), 20 * x[:, 262:].sum() + 1, companion.GLASS[k].__name__)
            self.assertEqual(x[..., 1:].max(), 0)

    def test_titles(self):
        for a, b in (("Pop Off (feat. Somebody)", "Pop Off"), ("Strobe - Remastered 2016", "Strobe"), ("Bunker Buster - VIP", "Bunker Buster - VIP"), ("One More Time", "One More Time"), ("Go (Original Mix)", "Go")):
            self.assertEqual(design.clean(a), b)


class Live(unittest.TestCase):
    def setUp(self):
        self.f = SimpleNamespace(timecode="", mode="auto", mover_override=None, blackout=False, operator_master=1.0, room_dim=1.0, busk_hold=(), beat_reliable=False,
                                 timeline_conf=0.0, bpm=0.0, bars_to_drop=-1.0, last_drop_t=0.0, last_beat_t=0, beat_count=0, beat_in_bar=0)
        grid = lambda: Grid(int(self.now * 2) / 2, 0.5, int(self.now * 2), int(self.now * 2) % 4, 4, 0.95, 0.95)      # noqa: E731
        self.ears = SimpleNamespace(recent=[], levels=Levels(0.8, 0.8, 0.8, 0.8, 0.8, False), section=lambda: Section(), grid=grid, song=lambda: Song(), player=None)
        self.stage = live.Stage(self.ears, SimpleNamespace(snapshot=lambda: self.f))
        self.stage.clock = SongClock({"pop_off": SongShow("pop_off")})
        live.NAMES["forge"] = "forge"
        self.stage.choose("forge")
        self.stage.effect, self.now = "forge", 100.0

    def look(self, seconds):
        out = []
        for _ in range(int(seconds * 40)):
            self.now += 0.025
            for k in ("ceiling", "triangle"):
                self.stage.draw(k, self.now)
            out.append(self.stage.picture(self.now))
        return np.array(out)

    def test_who_has_it(self):
        s = self.stage
        s.desk.do("mood", "peak")
        self.look(3)
        x = self.look(4)
        self.assertEqual((x.dtype, x.shape[1:]), (np.uint8, (64, 512, 3)))
        full = x.mean()
        self.assertGreater(full, 1)
        self.assertLessEqual(x.max(), int(255 * cfg.MATRIX_BRIGHTNESS + 1))
        s.desk.do("screen", 0.5)
        self.assertLess(self.look(4).mean(), 0.6 * full)
        s.desk.do("screen", 1)
        s.desk.do("off", "screen", True)
        self.assertEqual(self.look(0.2).max(), 0)
        s.desk.do("off", "screen", False)
        self.f.blackout = True
        self.assertEqual(self.look(0.2).max(), 0)
        self.f.blackout = False
        s.effect = "something old"
        self.assertEqual(self.look(0.2).max(), 0)
        s.effect = "forge"
        self.ears.player = PlayerInfo("Pop Off", "Levity", 196.1, 60.0, True, "Spotify", self.now)
        x = self.look(1)
        self.assertEqual(s.state()["premade"]["title"], "Pop Off")
        self.assertGreater(x.max(), 20)
        self.assertEqual(s.named, "", "a premade show introduces itself")

    def test_no_name_unless_asked_for(self):
        self.ears.player = PlayerInfo("Some Song", "Someone", 200, 3.0, True, "Spotify", self.now)
        for _ in range(10):
            self.look(1)
            self.assertIsNone(self.stage.look.screen.card)

    def test_the_name_is_shown_once(self):
        with mock.patch.object(cfg, "SCREEN_TITLES", True, create=True):
            self._name_once()

    def _name_once(self):
        s = self.stage
        self.ears.player = PlayerInfo("Some Song (feat. X)", "Someone", 200, 3.0, True, "Spotify", self.now)
        cards = []
        for _ in range(12):
            self.look(1)
            cards.append(s.look.screen.card is not None)
        self.assertGreater(sum(cards[:9]), 5)
        self.look(5)
        self.assertIsNone(s.look.screen.card)
        self.ears.player = PlayerInfo("Another", "Someone", 200, 90.0, True, "Spotify", self.now)      # we came late: say nothing
        self.look(4)
        self.assertIsNone(s.look.screen.card)


if __name__ == "__main__":
    unittest.main()
