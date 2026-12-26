"""The desk on the APC mini mk2 (apc/desk.py), played on fake MIDI ports against the real desk and stage.

    python tests/test_apc_desk.py
"""
from __future__ import annotations

import asyncio
import logging
import math
import sys
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import apc.bridge                                                          # noqa: E402
from apc import desk as D                                                  # noqa: E402
from apc import mapping as M                                               # noqa: E402
from apc.ports import FakeClock, FakeMidiPort                              # noqa: E402
from choreo import design, live                                            # noqa: E402
from choreo.colors import PALETTES                                         # noqa: E402
from choreo.desk import HITS, HOLDS, LEVELS, MOODS                         # noqa: E402
from listen.types import Grid, Levels, Section, Song                       # noqa: E402

logging.disable(logging.ERROR)
SHIFT = M.SHIFT_NOTE
SECOND = "MIDIIN2 (APC mini mk2) 2"


def pads(do, value=None, where=""):
    return [n for n, p in D.PADS.items() if (p.do, p.value, p.where) == (do, value, where)]


BUILD, DROP, DARK, WHITE = (pads("hold", "build"), pads("drop"), pads("hold", "dark"), pads("hold", "white"))


def frame():
    return SimpleNamespace(timecode="", mode="auto", mover_override=None, blackout=False, operator_master=1.0, room_dim=1.0, busk_hold=(),
                           beat_reliable=False, timeline_conf=0.0, bpm=0.0, bars_to_drop=-1.0, last_drop_t=0.0, last_beat_t=0, beat_count=0, beat_in_bar=0)


def ears(grid):
    return SimpleNamespace(recent=[], levels=Levels(0.8, 0.8, 0.8, 0.8, 0.8, False), section=lambda: Section(), grid=grid, song=lambda: Song())


class Room:
    """A stage at 120 BPM, the bridge, and a player."""

    def __init__(self, plugged=True):
        self.f, self.g, self.drop_at = frame(), Grid(), None
        self.stage = live.Stage(ears(lambda: self.g), SimpleNamespace(snapshot=lambda: self.f))
        self.stage.choose("plain")
        live.NAMES["plain"] = self.stage.effect = "plain"
        self.clock = FakeClock(100.0)
        self.i, self.o = (FakeMidiPort(plugged, extra_names=[SECOND]) for _ in range(2))
        self.told, self.leds, self.scene = [], {}, 0
        self.b = D.DeskBridge(self.i, self.o, self.dispatch, self.state, clock=self.clock)
        self.run(6)

    def state(self):
        return {"running": True} | self.stage.state()

    def dispatch(self, c):
        self.told.append((c["do"], c["value"], c["on"]))
        if c["do"] == "blackout":
            self.f.blackout = c["on"]
        elif c["do"] == "master":
            self.f.operator_master = c["value"]
        elif c["do"] == "design":
            parts = self.stage.look.parts | (c["value"] if isinstance(c["value"], dict) else dict.fromkeys(design.SURFACES, c["value"]))
            self.stage.choose(",".join(parts.values()))
        elif c["do"] in ("tap", "one"):
            pass
        elif c["type"] == "desk":
            wrong = self.stage.desk.do(c["do"], c["value"], c["on"], "apc")
            return {"ok": not wrong, "error": wrong}
        return {"ok": True}

    def run(self, seconds=0.05):
        for _ in range(round(seconds * 60)):
            now = self.clock.advance(1 / 60)
            k = math.floor(now / 0.5)
            self.g = Grid(k * 0.5, 0.5, k, k % 4, 4, 0.95, 0.95)
            if self.drop_at:
                self.f.bars_to_drop = (self.drop_at - now) / 2 if now < self.drop_at else -1.0
            self.light = self.stage.draw("ceiling", now)
            self.b.tick()
            self.read_lamps()
        return self

    def read_lamps(self):
        """What the device would show: note -> (status, velocity) or ("rgb", r, g, b)."""
        for m in self.o.sent:
            if m[:5] == [0xF0, 0x47, 0x7F, 0x4F, 0x24]:
                self.leds[m[7]] = ("rgb", *(a * 128 + b for a, b in zip(m[9:15:2], m[10:15:2])))
            elif m[0] != 0xF0:
                self.leds[m[1]] = (m[0], m[2])
        self.o.sent.clear()

    def down(self, *notes):
        self.i.inject(*([0x90, n, 127] for n in notes))
        return self.run()

    def up(self, *notes):
        self.i.inject(*([0x80, n, 0] for n in notes))
        return self.run()

    def tap(self, *notes):
        return self.down(*notes).up(*notes)

    def fader(self, i, *raw):
        for v in raw:
            self.i.inject([0xB0, 0x30 + i, v])
            self.run()

    def bright(self, note):
        x = self.leds[note]
        return max(x[1:]) / 255 if x[0] == "rgb" else D.STEPS[x[0] & 15] if x[1] else 0

    def white(self, note):
        return self.leds[note] == (0x96, 3)

    def column(self):
        return sum(self.leds[n][1] for n in range(M.SCENE_LO, M.SCENE_HI + 1))


class Layout(unittest.TestCase):
    def test_everything_is_there(self):
        has = lambda do: {p.value for p in D.PADS.values() if p.do == do}      # noqa: E731
        self.assertEqual(has("hold"), set(HOLDS))
        self.assertEqual(has("hit"), set(HITS))
        self.assertEqual(has("palette"), set(PALETTES))
        self.assertEqual(has("mood"), {None, *MOODS})
        self.assertEqual({(p.where, p.value) for p in D.PADS.values() if p.do == "design"},
                         {(w, n) for w in ("room", *design.SURFACES) for n in design.names() if n != "plain"})
        self.assertEqual({x for x in D.FADERS if x}, {*LEVELS, "master"})
        for corner, what in ((M.pad_note(0, 0), "build"), (M.pad_note(0, 7), "dark")):
            self.assertEqual(D.PADS[corner].value, what)

    def test_the_printed_map_is_this_one(self):
        self.assertEqual((Path(D.__file__).parent / "desk_map.svg").read_text(encoding="utf-8"), D.picture(),
                         "run: python -m apc.desk map apc/desk_map.svg")


class Playing(unittest.TestCase):
    def test_build_and_drop(self):
        r = Room()
        r.down(BUILD[0]).run(4)
        self.assertEqual(r.stage.score.mood, "build")
        half = r.column()
        self.assertTrue(r.bright(BUILD[0]) > r.bright(BUILD[1]) or half < 4)
        r.down(BUILD[1]).up(BUILD[0]).run(4)                                   # change of finger
        self.assertEqual((r.stage.score.mood, r.stage.music.drops), ("build", 0))
        self.assertGreater(r.column(), half)
        r.up(BUILD[1]).run()
        self.assertEqual((r.stage.score.mood, r.stage.music.drops), ("drop", 1))
        self.assertTrue(r.white(DROP[0]))
        r.run(10).tap(DROP[1])
        self.assertEqual(r.stage.music.drops, 2)

    def test_no_drop_with_shift_or_without_cable(self):
        r = Room()
        r.down(BUILD[0]).run(3).down(SHIFT).up(BUILD[0]).up(SHIFT).run(2)
        self.assertEqual((r.stage.desk.state()["held"], r.stage.music.drops), ([], 0))
        r.down(BUILD[0], WHITE[1]).run(3)
        self.assertEqual(r.stage.desk.state()["held"], ["build", "white"])
        r.i.unplug(), r.o.unplug()
        r.run(1)
        self.assertFalse(r.b.midi_connected)
        self.assertEqual((r.stage.desk.state()["held"], r.stage.music.drops), ([], 0))
        r.i.plug(), r.o.plug()
        r.leds.clear()
        r.run(3)
        self.assertTrue(r.b.midi_connected)
        self.assertEqual(len(r.leds), 64 + 16)
        self.assertEqual((r.stage.desk.state()["held"], r.stage.music.drops), ([], 0))

    def test_several_at_once(self):
        r = Room()
        r.down(BUILD[0]).down(pads("hold", "strobe")[1]).down(DARK[0]).run(1)
        self.assertEqual(set(r.stage.desk.state()["held"]), {"build", "strobe", "dark"})
        self.assertEqual(r.light.max(), 0)
        self.assertTrue(r.white(DARK[0]) and r.white(DARK[1]) and r.white(pads("hold", "strobe")[0]))
        r.up(DARK[0])
        self.assertEqual(set(r.stage.desk.state()["held"]), {"build", "strobe"})
        r.i.inject([0x90, pads("hold", "strobe")[1], 0], [0x80, BUILD[0], 64])           # both ways of letting go
        r.run()
        self.assertEqual((r.stage.desk.state()["held"], r.stage.music.drops), ([], 1))
        self.assertGreater(r.light.max(), 0.3)

    def test_hits_next_and_pins(self):
        r = Room()
        for hit in HITS:
            n = pads("hit", hit)[0]
            r.down(n)
            self.assertTrue(r.white(n), hit)
            r.up(n).run(0.3)
            self.assertEqual(r.told[-1], ("hit", hit, True))
        turn = r.stage.score.turn
        r.tap(pads("next")[0])
        self.assertEqual(r.stage.score.turn, turn + 1)
        toxic, peak, auto = pads("palette", "toxic")[0], pads("mood", "peak")[0], pads("mood")[0]
        self.assertEqual(r.bright(auto), 1)
        r.tap(toxic, peak).run(1)
        self.assertEqual((r.bright(toxic), r.bright(peak)), (1, 1))
        self.assertEqual(r.bright(auto), 0.1)
        self.assertEqual((r.stage.score.mood, r.stage.score.colors.name), ("peak", "toxic"))
        r.tap(toxic, peak)
        self.assertEqual((r.stage.desk.palette, r.stage.desk.mood), (None, None))
        self.assertAlmostEqual(r.bright(toxic), D.AUTO, 1, "still these colours, but by the show's choice")

    def test_designs(self):
        r = Room()
        r.tap(pads("design", "tide", "room")[0]).run(0.2)
        self.assertEqual([r.bright(pads("design", "tide", w)[0]) for w in ("room", *design.SURFACES)], [1] * 4)
        r.tap(pads("design", "orbit", "triangle")[0]).run(0.2)
        self.assertEqual(r.stage.look.parts, {"ceiling": "tide", "triangle": "orbit", "movers": "tide"})
        self.assertEqual([r.bright(pads("design", "tide", w)[0]) for w in ("room", *design.SURFACES)], [0.1, 1, 0.1, 1])

    def test_blackout(self):
        r = Room()
        r.tap(DARK[1])
        self.assertFalse(r.f.blackout)
        r.down(SHIFT)
        self.assertEqual(r.leds[DARK[0]], (0x96, 5), "SHIFT shows where the blackout is")
        r.tap(DARK[1]).up(SHIFT).run(0.2)
        self.assertTrue(r.f.blackout)
        self.assertEqual({r.leds[n] for n in D.PADS if n not in DARK and D.PADS[n].do != "palette"}, {(0x90, 5)})
        n = len(r.told)
        r.tap(DROP[0], BUILD[0], *pads("hit", "flash"))
        self.assertEqual(len(r.told), n, "nothing else does anything")
        r.tap(DARK[0])
        self.assertFalse(r.f.blackout)
        self.assertEqual(r.stage.desk.state()["held"], [])

    def test_buttons_below(self):
        r, t = Room(), M.TRACK_LO
        self.assertEqual([r.leds[t + i][1] for i in (0, 1, 2, 3, 4, 7)], [1, 1, 1, 1, 0, 0])
        r.tap(t + 3)
        self.assertEqual((r.stage.desk.off, r.leds[t + 3]), ({"mid"}, (0x90, 2)))
        r.tap(t + 3)
        self.assertEqual(r.stage.desk.off, set())
        r.tap(t + 5, t + 6, t + 7)
        self.assertEqual([x[0] for x in r.told[-2:]], ["tap", "one"])
        r.stage.desk.do("energy", 0.9)
        r.run()
        self.assertEqual(r.leds[t + 4], (0x90, 1))
        r.tap(t + 4)
        self.assertEqual(r.stage.desk.level["energy"], 0.5)

    def test_a_known_drop_is_counted_down(self):
        r = Room()
        r.drop_at = r.clock.t + 30
        r.run(1)
        self.assertEqual(r.column(), 0)                                        # not within eight bars yet
        seen = []
        for _ in range(29 * 4 - 4):
            r.run(0.25)
            seen.append(r.column())
        falling = [x for i, x in enumerate(seen) if x and (i == 0 or x != seen[i - 1])]
        self.assertEqual(falling[:8], [8, 7, 6, 5, 4, 3, 2, 1])
        self.assertIn(0, seen[-8:])                                            # the last bar flashes
        r.run(1.3)
        self.assertEqual((r.column(), r.stage.music.drops), (0, 1))

    def test_when_the_room_is_not_ours(self):
        """An authored show plays: what would do nothing is dark and does nothing."""
        r = Room()
        r.f.timecode = "HARD"
        r.run(0.2)
        n = len(r.told)
        r.tap(DROP[0], BUILD[0], pads("palette", "toxic")[0])
        self.assertEqual(len(r.told), n)
        self.assertEqual({r.bright(x) for x, p in D.PADS.items() if p.do != "design"}, {0})
        self.assertEqual({r.bright(x) for x, p in D.PADS.items() if p.do == "design"}, {0.1})
        r.b.state_fn = lambda: 1 / 0
        r.run(0.2)
        self.assertEqual({r.bright(x) for x in range(80) if x in r.leds}, {0})


class Faders(unittest.TestCase):
    def level(self, r, name="ceiling"):
        return r.stage.desk.level[name]

    def test_in_hand_it_is_the_fader(self):
        r = Room()
        r.fader(0, 127, 100, 64)
        self.assertAlmostEqual(self.level(r), 64 / 127, 3)
        self.assertEqual(r.column(), 5)                                        # the column shows it
        r.run(2)
        self.assertEqual(r.column(), 0)
        r.fader(0, 0)
        self.assertEqual(self.level(r), 0)

    def test_left_at_zero_while_the_level_is_full(self):
        r = Room()
        r.fader(0, 0, 1, 0, 2, 0)                                              # brushed
        self.assertGreater(self.level(r), 0.9)
        r.fader(0, *range(0, 70, 5))
        self.assertGreater(self.level(r), 0.9)
        was = self.level(r)
        for v in range(60, -1, -5):                                            # and pulled down: it goes at once, without a jump
            r.fader(0, v)
            self.assertLess(self.level(r), was)
            self.assertLess(was - self.level(r), 0.17)
            was = self.level(r)
        self.assertEqual(was, 0)
        r.fader(0, 30)
        self.assertAlmostEqual(self.level(r), 30 / 127, 3)

    def test_changed_on_the_dashboard(self):
        r = Room()
        r.fader(1, 127, 90)
        r.stage.desk.do("triangle", 0.2)
        r.run(1)
        r.fader(1, 92)
        self.assertTrue(0.2 < self.level(r, "triangle") < 0.25)
        r.fader(1, 110, 127, 60)
        self.assertAlmostEqual(self.level(r, "triangle"), 60 / 127, 3)

    def test_the_device_says_where_they_are(self):
        r = Room()
        r.i.inject([0xF0, 0x47, 0x7F, 0x4F, 0x61, 0, 4, *[0] * 8, 127, 0xF7])
        r.fader(0, 1)
        self.assertEqual(self.level(r), 1)
        r.fader(8, 64)
        self.assertAlmostEqual(r.f.operator_master, 64 / 127, 3)

    def test_master_stays_in_hand_though_the_state_is_late(self):
        r = Room()
        late = [1.0] * 6
        r.b.state_fn = lambda: r.state() | {"master": late[-6]}
        for v in range(127, 20, -3):
            r.i.inject([0xB0, 0x38, v])
            r.run(1 / 60)
            late.append(round(r.f.operator_master, 3))
        r.run(0.1)
        self.assertAlmostEqual(r.f.operator_master, 22 / 127, 3)

    def test_middle_of_the_energy(self):
        r = Room()
        r.fader(4, 64, 66, 60)
        self.assertEqual(self.level(r, "energy"), 0.5)
        r.fader(4, 100, 127)
        self.assertEqual(self.level(r, "energy"), 1)
        r.fader(4, 62)
        self.assertEqual(self.level(r, "energy"), 0.5)

    def test_never_a_jump(self):
        rng = np.random.default_rng(0)
        for _ in range(2000):
            level, was = rng.random(2)
            for now in np.clip(was + np.cumsum(rng.normal(0, 0.03, 30)), 0, 1):
                new = D.follow(level, was, now)
                self.assertLessEqual(abs(new - level), D.REACH * abs(now - was) + 2 * D.NEAR + 1e-9)
                self.assertGreaterEqual((new - level) * (now - was), -1e-9 if abs(level - was) > D.NEAR else -1)
                level, was = new, now
            for now in np.linspace(was, 0.0, 9)[1:].tolist() + np.linspace(0, 1, 9)[1:].tolist():
                level, was = D.follow(level, was, now), now
            self.assertAlmostEqual(level, 1)


class Device(unittest.TestCase):
    def test_messages(self):
        """Never a burst, and few in the long run, also in the busiest moments."""
        r = Room(plugged=False)
        r.i.plug(), r.o.plug()
        r.drop_at = r.clock.t + 20
        counts, sent = [], []
        r.read_lamps = lambda: (counts.append(len(r.o.sent)), sent.extend(r.o.sent), r.o.sent.clear())
        r.run(4)
        self.assertEqual(sent[:2], [D.SYSEX_INTRO, [0xF0, 0x47, 0x7F, 0x4F, 0x62, 0, 1, 0, 0xF7]])
        self.assertLessEqual(max(counts), D.BURST + 2)
        counts.clear()
        r.run(10)
        self.assertLess(sum(counts) / 10, 40)
        counts.clear()
        r.down(BUILD[0], SHIFT, pads("hold", "strobe")[0])
        for v in range(100):
            r.i.inject(*([0xB0, 0x30 + i, v] for i in range(9)))
            r.run(1 / 60)
        self.assertLess(sum(counts) / (len(counts) / 60), 120)
        told = [x for x in r.told if x[0] == "hold" and x[2]]
        self.assertGreater(len(told), 2 * 1.5 / 0.25)

    def test_the_second_port_is_left_alone(self):
        self.assertEqual(Room().i.opened_name, "APC mini mk2 1")

    def test_leaves_the_device_dark(self):
        r = Room()
        r.b.leds.all_dark(range(64))
        r.read_lamps()
        self.assertEqual({r.bright(n) if n < 64 else r.leds[n][1] for n in r.leds}, {0})


class Program(unittest.TestCase):
    """Through soundserver: its lifespan starts the bridge, a press on the device reaches the stage."""

    def test_end_to_end(self):
        import soundserver as ss
        f = frame()
        director = SimpleNamespace(snapshot=lambda: f, set_master=lambda v: setattr(f, "operator_master", v),
                                   panic=lambda: setattr(f, "blackout", True), resume=lambda: setattr(f, "blackout", False))
        wled, effects, taps = SimpleNamespace(reachable=lambda: True), {}, []
        now = [Grid()]
        name = live.start(ears(lambda: now[0]), director, effects)
        self.addCleanup(setattr, live, "current", None)
        runner = SimpleNamespace(name="", current_name=lambda: runner.name)

        def set_effect(n):
            if n not in effects:
                return False
            runner.name = n
            effects[n](wled, ss.cfg).on_enter()
            return True
        runner.set_effect = set_effect
        set_effect(name)
        app = ss.make_app(SimpleNamespace(snapshot=lambda: SimpleNamespace(device_name="")), runner, wled,
                          SimpleNamespace(register_tap=lambda: taps.append(1)), SimpleNamespace(source="system"), None, None, director, None)
        i, o = FakeMidiPort(extra_names=[SECOND]), FakeMidiPort(extra_names=[SECOND])

        async def show():
            async with app.router.lifespan_context(app):
                async def play(*msgs, seconds=0.15):
                    i.inject(*msgs)
                    end = time.perf_counter() + seconds
                    while (t := time.perf_counter()) < end:
                        k = math.floor(t / 0.5)
                        now[0] = Grid(k * 0.5, 0.5, k, k % 4, 4, 0.95, 0.95)
                        live.current.draw("ceiling", t)
                        await asyncio.sleep(0.01)
                    return app.state.desk_state()
                s = await play(seconds=0.5)
                self.assertTrue(s["apc"] and s["on"])
                s = await play([0x90, BUILD[0], 127], seconds=1)
                self.assertEqual(s["held"], ["build"])
                s = await play([0x80, BUILD[0], 0])
                self.assertEqual((s["held"], s["drops"]), ([], 1))
                s = await play([0x90, pads("design", "tide", "ceiling")[0], 127], seconds=0.4)
                self.assertEqual((s["designs"]["ceiling"], s["on"]), ("tide", True))
                s = await play([0x90, SHIFT, 127], [0x90, DARK[0], 127], [0x80, DARK[0], 0], [0x80, SHIFT, 0], [0x90, M.TRACK_LO + 5, 127])
                self.assertEqual((s["blackout"], taps), (True, [1]))
                s = await play([0x90, DARK[0], 127], [0x80, DARK[0], 0], [0xB0, 0x38, 127], [0xB0, 0x38, 100])
                self.assertEqual((s["blackout"], s["held"]), (False, []))
                await play([0xB0, 0x38, 64])
                self.assertAlmostEqual(f.operator_master, 64 / 127, 3)
                i.unplug(), o.unplug()
                s = await play(seconds=0.3)
                self.assertFalse(s["apc"])
        with mock.patch.object(apc.bridge, "make_ports", lambda: (i, o)):
            asyncio.run(show())


if __name__ == "__main__":
    unittest.main()
