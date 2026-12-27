"""The choreography: every design keeps to the limits, the heads stay out of people's eyes,
and the live stage hands the room over when it should.

    python tests/test_choreo.py
"""
from __future__ import annotations

import contextlib
import io
import math
import sys
import unittest
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from types import SimpleNamespace

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from choreo import check, design, live                                     # noqa: E402
from choreo.music import Heard, Reader                                     # noqa: E402
from choreo.render import draw                                             # noqa: E402
from choreo.room import HEADS, MID, ROOM, Heads, Rig, in_eyes              # noqa: E402
from choreo.score import Conductor                                         # noqa: E402
from choreo.trace import Trace                                             # noqa: E402
from dmx.fixtures import load_moving_heads                                 # noqa: E402
from listen.types import HOP, SR, Grid, Levels, Section, Song              # noqa: E402

HZ = SR / HOP                          # the LED screen has its own tests: test_choreo_screen.py


def song(seconds=64, bpm=140, drop=34.2857, known=True):
    """A made-up trace: groove, breakdown, build, drop, and silence at the end."""
    n = int(seconds * HZ)
    t = (np.arange(n) + 1) / HZ
    p = 60 / bpm
    k = np.floor(t / p)
    tr = Trace.__new__(Trace)
    tr.grid = np.stack([k * p, np.full(n, p), k, k % 4, np.full(n, 4), np.where(t < 2, 0, 0.95), np.where(t < 4, 0.2, 0.95)], 1)
    loud = np.where(t < 16, 0.8, np.where(t < drop, 0.4, 1.0))
    quiet = t > seconds - 4
    tr.levels = np.stack([loud * (~quiet)] * 5 + [quiet], 1)
    kind = np.where(t < 16, 0, np.where(t < 24, 1, np.where(t < drop, 2, np.where(t < drop + 8, 3, 0))))
    tr.section = np.stack([kind, 0 * t, np.clip((t - 24) / 10, 0, 1) * (kind == 2), np.where(t >= drop, drop, -1), 0 * t + 0.9], 1)
    beats = np.arange(0, seconds - 4, p)
    beats = beats[(beats < 16) | (beats > drop - 1e-3)]
    tr.hits = np.array([[int(b * HZ), kk % 2, b, 0.9] for kk, b in enumerate(beats)])
    tr.drops, tr.seconds, tr.next = np.array([drop] if known else []), seconds, 0
    return tr


def play(job):
    """Runs in its own process: a design over the song, and what is wrong with it."""
    name, known = job
    with contextlib.redirect_stdout(io.StringIO()):
        r = draw(song(known=known), name, surfaces=design.SURFACES)
        bad = [b for b in check.report(r) if "ms a frame" not in b]
        light = r["ceiling"].mean((1, 2, 3))
        t = np.array([x[0] for x in r["log"]])
        part = lambda a, b: light[(t > a) & (t < b)].mean()      # noqa: E731
        if part(34.4, 42) < 1.5 * part(18, 24):
            bad.append("the drop is no brighter than the breakdown")
        if part(63, 64) > part(34.4, 42) / 3:
            bad.append("silence is not calm")
        again = draw(song(known=known), name, end=20, surfaces=design.SURFACES)
        if any((r[k][:800] != again[k]).any() for k in ("ceiling", "triangle", "dmx")):
            bad.append("the same song looks different the second time")
    return bad


class Designs(unittest.TestCase):
    def test_all(self):
        jobs = [(n, known) for n in design.names() for known in (True, False)]
        with ProcessPoolExecutor(3) as ex:
            for job, bad in zip(jobs, ex.map(play, jobs)):
                with self.subTest(design=job[0], drop_known=job[1]):
                    self.assertEqual(bad, [])

    def test_turns_differ(self):
        """A long passage without sections must not look the same in every phrase."""
        for name in design.names():
            if name == "plain":
                continue
            tr = song(seconds=100, drop=1e9)
            tr.section[:, 0], tr.section[:, 2] = 0, 0
            tr.levels[:, :5], tr.levels[:, 5] = 0.95, 0
            tr.levels, tr.section = tr.levels[:int(96 * HZ)], tr.section[:int(96 * HZ)]
            tr.grid, tr.seconds = tr.grid[:int(96 * HZ)], 96
            r = draw(tr, name, surfaces=design.SURFACES)
            turn = np.array([x[8] for x in r["log"]])
            looks = []
            for k in sorted(set(turn)):
                i = np.flatnonzero(turn == k)
                if len(i) > 400:
                    c = r["ceiling"][i[80]:i[80] + 280].max(3) / 255.0
                    looks.append((c - c.mean()).reshape(280, 8, 20, 10).mean(3).ravel())
            for a, b in zip(looks, looks[1:]):
                self.assertLess(np.corrcoef(a, b)[0, 1], 0.8, f"{name}: two phrases in a row look alike")


class Drops(unittest.TestCase):
    def test_the_bass_coming_back_is_never_missed(self):
        """A drop nobody recognised: eight beats without bass, then all of it at once."""
        r, c, before = Reader(), Conductor(), None
        look = design.Look("forge")
        for k in range(40 * 40):
            t = (k + 1) / 40
            i = math.floor(t / 0.5)
            bass = 0.05 if 16 <= t < 20 else 0.9
            m = r.read(t, Heard(Grid(i * 0.5, 0.5, i, i % 4, 4, 0.95, 0.95), Levels(bass, 0.6, 0.6, 0.7, 0.6, False), Section("breakdown" if 17 < t < 23 else "steady")))
            s = c.read(m)
            light = look.draw("ceiling", m, s).mean()
            if abs(t - 19.9) < 0.01:
                before = s.turn, s.colors.name, light
            if abs(t - 20.15) < 0.01:
                self.assertEqual((s.mood, s.turn), ("peak", before[0] + 1))
                self.assertNotEqual(s.colors.name, before[1])
                self.assertGreater(light, 3 * before[2])
            self.assertFalse(s.strobe)
            if t < 19.9 or t > 21:
                self.assertGreater(s.landed, 1)

    def test_a_known_drop_lands_cleanly(self):
        """From dark straight into the drop, also when it is noticed a few frames late: one new
        phrase, and the colours chosen in the dark stay."""
        for late in (0, 1, 4):
            r, c, seen = Reader(), Conductor(), []
            for k in range(int(40 * 40)):
                t = (k + 1) / 40
                i = math.floor(t / 0.5)
                hit = t >= 32 + late / 40
                s = c.read(r.read(t, Heard(Grid(i * 0.5, 0.5, i, i % 4, 4, 0.95, 0.95), Levels(0.8, 0.8, 0.8, 0.8, 0.8, False),
                                           Section(drop_t=32.0 if hit else -1.0), (), (32 - t) / 0.5 if t < 32 else math.inf)))
                if t > 31.5:
                    seen.append((s.mood, s.turn, s.colors.name, s.hush > 0.9))
            order = [x for x, y in zip(seen, [None, *seen]) if x != y and x[0] != "build"]
            self.assertEqual({x[0] for x in order}, {"drop"}, late)
            self.assertEqual({x[2] for x in seen if x[3]}, {order[0][2]})
            self.assertEqual(order[0][1], seen[0][1] + 1)


class Safety(unittest.TestCase):
    def test_heads(self):
        rng, rig, fixtures = np.random.default_rng(1), Rig(), load_moving_heads()
        rows, may = [], []
        for k in range(2000):
            if k % 40 == 0:
                h = Heads()
                h.az, h.dip = rng.uniform(-400, 400, HEADS), rng.uniform(-40, 130, HEADS)
                h.dim, h.strobe = np.full(HEADS, 5.0), np.ones(HEADS)
                h.color = [["red", "magenta", "white"][i] for i in rng.integers(0, 3, HEADS)]
                h.floor = rng.random(8) < 0.2
                if k % 120 == 0:
                    h.az[3], h.dim[4] = np.nan, np.nan
            ok = (k // 100) % 2 == 0
            rig.apply(h, fixtures, ok, 0.025)
            buf = {0: bytearray(512)}
            for f in fixtures:
                f.finalize(0.025)
                f.blit(buf)
            rows.append(np.frombuffer(bytes(buf[0][299:443]), np.uint8))
            may.append(ok)
        pan, tilt, dim, strobe = check.heads_of(np.array(rows))
        self.assertEqual(strobe[~np.array(may)].max(), 0)
        self.assertGreater((dim > 0.3).mean(), 0.1)
        forward = np.array([m["forward_pan"] for m in ROOM["movers"]]) * 540
        at = np.stack([pan[0] - forward, tilt[0]])
        for i in range(2000):
            step = np.array([[ROOM["profiles"]["mid11"]["max_pan_deg_s"]], [ROOM["profiles"]["mid11"]["max_tilt_deg_s"]]]) * 0.025
            at = at + np.clip(np.stack([pan[i] - forward, tilt[i]]) - at, -step, step)      # as the head really turns
            lit = (dim[i] > 0.02) & (at[1] < 58)
            seen = in_eyes(*at)
            self.assertFalse((lit & seen)[MID].any(), f"frame {i}: {np.round(at[:, MID], 1)} lit {lit[MID]} wire {pan[i, MID] - forward[MID]} {tilt[i, MID]}")

    def test_nonsense_from_a_design(self):
        look = design.Look("plain")
        look.ceiling = SimpleNamespace(draw=lambda m, s: np.full((8, 200, 3), np.nan))
        m, s = Reader().m, Conductor().s
        self.assertEqual(look.draw("ceiling", m, s).max(), 0)


class Clock(unittest.TestCase):
    def test_beat_runs_smoothly_and_forward(self):
        r, rng, last = Reader(), np.random.default_rng(0), None
        for k in range(8000):
            t = (k + 1) / 100
            p = 0.5 if t < 40 else 0.43
            i = math.floor(t / p)
            jitter = rng.normal(0, 0.004)
            g = Grid(i * p + jitter, p, i, (i + (1 if t > 60 else 0)) % 4, 4, 0.9 if t > 2 else 0.1, 0.9)
            m = r.read(t, Heard(g, Levels(silent=False)))
            if last and t > 3:
                self.assertGreaterEqual(m.beat, last[0])
                self.assertGreaterEqual(m.bar, last[1])
                self.assertLess(m.beat - last[0], 0.05)
            last = m.beat, m.bar
            if 10 < t < 39 or 50 < t < 60 or t > 70:
                off = (m.beat - t / p + 0.5) % 1 - 0.5
                self.assertLess(abs(off), 0.05)
                one = (m.bar * 4 - (t / p + (1 if t > 60 else 0)) + 2) % 4 - 2
                self.assertLess(abs(one), 0.05, f"bar line at {t}")


    def test_bars_never_wait(self):
        """Also not when the "one" is first found, or when 70 BPM is counted as 140."""
        for bpm, one in ((140, 1), (140, 3), (70, 1), (124, 0)):
            r, p, bars = Reader(), 60 / bpm, []
            for k in range(1500):
                t = (k + 1) / 100
                i = math.floor(t / p)
                g = Grid(i * p, p, i, (i - one) % 4, 4, 0.9 if t > 1 else 0, 0.9 if t > 5 else 0)
                bars.append(r.read(t, Heard(g, Levels(silent=False))).bar)
            step = np.diff(bars[110:])
            self.assertGreater(step.min(), 0.0025)
            self.assertAlmostEqual((bars[-1] - bars[-201]) * 4, 2 * (bpm if bpm > 78 else 140) / 60, 1)


class Live(unittest.TestCase):
    def setUp(self):
        self.f = SimpleNamespace(timecode="", mode="auto", mover_override=None, blackout=False, operator_master=0.5, room_dim=0.2, busk_hold=(),
                                 beat_reliable=False, timeline_conf=0.0, bpm=0.0, bars_to_drop=-1.0, last_drop_t=0.0, last_beat_t=0, beat_count=0, beat_in_bar=0)
        self.ears = SimpleNamespace(recent=[], levels=Levels(0.8, 0.8, 0.8, 0.8, 0.8, False), section=lambda: Section(), grid=lambda: self.g, song=lambda: Song(), player=None)
        self.g = Grid()
        self.stage = live.Stage(self.ears, SimpleNamespace(snapshot=lambda: self.f))
        self.stage.choose("plain")
        live.NAMES["plain"] = "plain"
        self.stage.effect = "plain"

    def run_for(self, a, b, step=0.01):
        for k in range(int((b - a) / step)):
            now = a + k * step
            i = math.floor(now / 0.5)
            self.g = Grid(i * 0.5, 0.5, i, i % 4, 4, 0.95, 0.95)
            if self.at:
                self.f.bars_to_drop = (self.at - now) / 2 if now < self.at else -1.0
            self.stage.draw("ceiling", now)
            yield now

    def test_a_known_drop_lands_once_and_on_time(self):
        self.at = 120.0
        when = []
        for now in self.run_for(100, 130):
            if now > 122.5:
                self.f.last_drop_t = 122.4          # the old detector hears it late
            if self.stage.music.drops > len(when):
                when.append(now)
        self.assertEqual(len(when), 1)
        self.assertLess(abs(when[0] - 120), 0.03)

    def test_drop_button(self):
        self.at = None
        for now in self.run_for(100, 110):
            if now > 105:
                self.f.last_drop_t = 105.0
        self.assertEqual(self.stage.music.drops, 1)

    def test_desk(self):
        """Everything a person can ask for, seen in the light that is sent."""
        s, d = self.stage, self.stage.desk
        self.at = None
        clock = [100.0]

        def light(seconds=0.05, keep=()):
            for now in self.run_for(clock[0], clock[0] + seconds):
                for k in keep:
                    d.do("hold", k, True, "me")
            clock[0] += seconds
            return {k: s.draw(k, now) for k in ("ceiling", "triangle", "movers")}
        light(6)
        full = light(0.5)["ceiling"].mean()
        self.assertGreater(full, 0.02)
        d.do("ceiling", 0.5)
        x = light(0.5)
        self.assertLess(x["ceiling"].mean(), 0.5 * full)
        self.assertGreater(x["triangle"].mean(), 0.01)
        d.do("ceiling", 1)
        d.do("off", "mid", True)
        self.assertEqual(light()["movers"].dim[MID].max(), 0)
        d.do("off", "mid", False)
        self.assertEqual(light(0.1, ["dark"])["ceiling"].max(), 0)
        self.assertGreater(light(1.0)["ceiling"].max(), 0, "a hold nobody repeats lets go")
        self.assertGreater(light(0.1, ["white"])["ceiling"].min(), 0.5)
        x = light(0.1, ["only_heads"])
        self.assertEqual((x["ceiling"].max(), x["triangle"].max()), (0, 0))
        light(1)
        ons = np.array([light(0.01, ["strobe_fast"])["ceiling"].max() > 0.5 for _ in range(200)])
        self.assertTrue(8 <= np.diff(ons.astype(int)).clip(0).sum() <= 20)       # in two seconds
        light(1)
        for hit in live.HITS:
            d.do("hit", hit)
            x = light(0.12)
            self.assertGreater(max(x["ceiling"].max(), x["triangle"].max(), x["movers"].dim.max()), 0.3, hit)
            light(2)
        d.do("palette", "toxic")
        light(2)
        self.assertEqual(s.score.colors.name, "toxic")
        turn = s.score.turn
        d.do("next")
        light()
        self.assertEqual((s.score.turn, s.score.colors.name), (turn + 1, "toxic"))
        d.do("mood", "calm")
        light(1)
        self.assertEqual(s.score.mood, "calm")
        for bad in (("palette", "x"), ("mood", "x"), ("hold", "x"), ("hit", "x"), ("off", "x"), ("ceiling", "x"), ("ceiling", float("nan")), ("x", 1)):
            self.assertTrue(d.do(*bad))

    def test_building_by_hand(self):
        s, d = self.stage, self.stage.desk
        self.at = None
        for now in self.run_for(100, 110):
            if now > 104:
                d.do("hold", "build", True, "me")
        self.assertEqual((s.score.mood, s.music.drops), ("build", 0))
        self.assertGreater(s.score.tension, 0.2)
        d.do("hold", "build", False, "me")
        for now in self.run_for(110, 110.1):
            pass
        self.assertEqual((s.score.mood, s.music.drops), ("drop", 1))
        for now in self.run_for(110.1, 140):
            if now < 135:
                d.do("hold", "build", True, "me")
                if now > 110.5:
                    self.assertEqual(s.score.mood, "build", "also while the last drop still rolls")
        self.assertEqual(s.music.drops, 1, "a lost connection is no drop")

    def test_state_can_be_sent(self):
        import json
        self.at = 130.0
        self.ears.song = lambda: Song(key="k", title="t", position=1.0, t=100.0)
        self.f.last_drop_t = 0.0
        for now in self.run_for(100, 104):
            self.stage.draw("triangle", now)
            self.stage.draw("movers", now)
        x = json.loads(json.dumps(self.stage.state()))
        self.assertEqual(len(__import__("base64").b64decode(x["picture"]["leds"])), 720)
        self.assertEqual(len(x["picture"]["heads"]), 12)
        self.assertIsNotNone(x["to_drop"])

    def test_who_leads(self):
        s, heads = self.stage, load_moving_heads()
        self.assertTrue(s.leads("plain") and s.move(heads, 1.0))
        self.assertFalse(s.leads("show"))
        for name, value in (("timecode", "HARD"), ("mode", "manual"), ("mover_override", "ambient_wash"), ("blackout", True)):
            old = getattr(self.f, name)
            setattr(self.f, name, value)
            self.assertFalse(s.move(heads, 1.1), name)
            setattr(self.f, name, old)
        self.assertEqual(s.master(self.f), 0.5)
        self.f.busk_hold = ("blackout",)
        self.assertAlmostEqual(s.master(self.f), 0.1)


if __name__ == "__main__":
    unittest.main()
