"""The listening desk, on a made-up song of which every sound is known: python tests/test_song_desk.py"""
import json
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ["DESK_CACHE"] = tempfile.mkdtemp()                                # nothing from an earlier run
os.environ["DESK_SONGS"] = os.environ["DESK_CACHE"]

from choreo.room import LEDS, STRIPS, TRI, Heads                             # noqa: E402
from choreo.songs.desk import check, look, loops, show_sounds, story, truth  # noqa: E402
from choreo.songs.desk.song import Song, _stems, find                        # noqa: E402
from choreo.songs.desk.sounds import catalogue                               # noqa: E402

OUT = Path(os.environ["DESK_CACHE"])


class FakeShow:
    """Lights that flash at given times and fade in a tenth of a second, over a dim room."""

    def __init__(self, song, times, late=0.0, base=.02):
        self.module = types.SimpleNamespace()
        self.tune = types.SimpleNamespace(seconds=song.seconds, slug=f"fake{len(times)}-{late}-{base}")
        self.t, self.base = np.sort(np.asarray(times, float)) + late, base

    def draw(self, pos, want=()):
        k = int(np.searchsorted(self.t, pos + 1e-6, "right")) - 1
        v = self.base + (np.exp(-(pos - self.t[k]) / .1) * .8 if k >= 0 else 0)
        return types.SimpleNamespace(ceiling=np.full((STRIPS, LEDS, 3), v, np.float32), triangle=np.full((TRI, 3), v, np.float32), heads=Heads(), strobe=False, screen=None)


class Desk(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.song, cls.true = truth.song()
        cls.drums = [x[0] for x in cls.true if x[1] in ("kick", "snare")]

    def report(self, show):
        self.song.memo = {k: v for k, v in self.song.memo.items() if not k.startswith("seen")}
        return check.against(self.song, show, say=None), check.text(self.song, show, say=None)

    def test_the_catalogue_is_right_where_it_says_something(self):
        r = truth.score_sounds(catalogue(self.song).sounds, self.true)
        self.assertGreater(r["precision"], .93)
        for name in ("kick", "growl", "yoy", "sub"):
            self.assertGreater(r["found"][name], .9, name)
        self.assertLess(r["sounds"], 40)
        said = show_sounds.text(self.song)
        self.assertIn("KICK", said)
        self.assertEqual(len({f.id for f in catalogue(self.song).sounds}), len(catalogue(self.song).sounds))
        json.dumps(show_sounds.data(self.song))

    def test_lasers_are_found_and_nothing_else(self):
        found, there, false = truth.score_glides(catalogue(self.song).glides, self.true)
        self.assertGreaterEqual(found, 3)
        self.assertEqual(false, 0)

    def test_what_is_new_in_a_repeat(self):
        c = loops.compared(self.song)["bars"]
        self.assertEqual([c[i - 1]["new"] for i in (19, 21, 22, 24, 34, 37)], [[]] * 6)     # plain repeats
        up, down = ([g["glide"] for g in c[b - 1]["new"] if "glide" in g] for b in (23, 20))
        self.assertTrue(up and up[0][1] > 3 * up[0][0])
        self.assertTrue(down and down[0][1] < down[0][0] / 3)
        chop = c[17]["new"][0]
        self.assertAlmostEqual(chop["t0"], self.song.time(18, 2), delta=.08)
        self.assertIn("gliding up", loops.text(self.song, 23))

    def test_the_story_tells_of_the_holes_and_turns(self):
        said, h = story.text(self.song), story.heard(self.song)
        for bar in (16, 24, 32):
            self.assertTrue(any(abs(z["t0"] - self.song.time(bar, 4)) < .06 for z in h["holes"]), bar)
        self.assertIn("SURPRISES", said)
        turns = [c["t"] for c in h["contrasts"][:8]]
        for bar in (13, 29):                                                                  # both drops
            self.assertLess(min(abs(t - self.song.time(bar)) for t in turns), .1)
        self.assertGreater(h["energy"][12:22].mean(), h["energy"][:4].mean() + .3)

    def test_lights_on_the_drums_are_seen_as_that(self):
        c, said = self.report(FakeShow(self.song, self.drums))
        self.assertGreater(c["answered"], c["chance"] + .25)
        kick = max((v for v in c["voices"] if v["name"] == "kick"), key=lambda v: v["n"])
        hit = [o["yes"] for o in c["events"] if min(abs(o["t"] - t) for t in self.drums) < .02]
        self.assertGreater(np.mean(hit), .95)
        self.assertLess(abs(kick["ms"]), 25)
        self.assertEqual([o for o in c["reasonless"] if o["size"] > 1], [])

    def test_late_lights_are_called_late(self):
        c, said = self.report(FakeShow(self.song, self.drums, .07))
        kick = max((v for v in c["voices"] if v["name"] == "kick"), key=lambda v: v["n"])
        self.assertAlmostEqual(kick["ms"], 70, delta=20)
        self.assertIn("LATE OR EARLY", said)

    def test_lights_at_random_are_no_answer(self):
        rng = np.random.default_rng(3)
        c, said = self.report(FakeShow(self.song, rng.uniform(1, 68, 110)))
        self.assertLess(abs(c["answered"] - c["chance"]), .12)
        self.assertGreater(len(c["reasonless"]), 10)
        self.assertNotIn("know this song", said)

    def test_a_still_room_is_told_mildly(self):
        c, said = self.report(FakeShow(self.song, []))
        self.assertEqual(c["answered"], 0)
        self.assertIn("STANDS STILL", said)
        self.assertIn("on purpose?", said)

    def test_pictures_and_words_of_any_moment(self):
        for bar, bars in ((13, 2), (1, .5), (38, 8)):
            self.assertGreater(Path(look.picture(self.song, bar, bars, path=OUT / "x.png")).stat().st_size, 10000)
        said = look.text(self.song, 16, 1)
        self.assertIn("HOLE", said)
        self.assertIn("16:4", said)
        loops.picture(self.song, 23, OUT / "l.png")
        loops.picture(self.song, None, OUT / "l.png")
        story.picture(self.song, OUT / "s.png")
        show_sounds.cards(self.song, OUT / "c.png")
        show = FakeShow(self.song, self.drums)
        check.picture(self.song, show, 13, 2, path=OUT / "k.png", say=None)
        check.overview(self.song, show, path=OUT / "k.png", say=None)

    def test_instruments_measured_apart_become_layers(self):
        fine = np.full((400, 32), -20, np.float32)
        d = {"stem": {"drums": {"fine": fine, "level": fine[:, 0]}, "vocals": {"fine": fine - 80, "notes": np.zeros((100, 84))}, "kick": {"level": fine[:, 0]}}}
        self.assertEqual(list(_stems(d)), ["drums"])                                          # the voice is never there, the kick has no picture
        self.assertEqual(_stems({}), {})
        s = Song({"fine": fine, "notes": np.full((100, 84), -20, np.float32)} | d, self.song.clock, {"title": "x"})
        self.assertEqual(s.layers["drums"].sharp.shape, (400, 109))

    def test_a_song_that_is_not_there(self):
        with self.assertRaises(SystemExit) as e:
            find("no such song", "no such song")
        self.assertIn("No learned zip", str(e.exception))


if __name__ == "__main__":
    unittest.main()
