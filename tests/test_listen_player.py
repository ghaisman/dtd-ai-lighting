"""listen/player.py without Windows: python -m unittest tests.test_listen_player"""
import sys
import threading
import unittest
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from listen.player import PlayerWatcher, Reports, Shot, choose  # noqa: E402

A = Shot("Spotify.exe", "One", "Band", True, 200.0, 10.0, 1000.0)


class Reported(unittest.TestCase):
    def setUp(self):
        self.r = Reports()

    def test_position_is_brought_up_to_now(self):
        i = self.r.look(A, 1003.0, 50.0)
        self.assertEqual((i.title, i.playing, i.t), ("One", True, 50.0))
        self.assertAlmostEqual(i.position, 13.0)

    def test_quiet_while_nothing_changes_then_repeats(self):
        self.r.look(A, 1000.0, 0.0)
        news = [w for w in range(1, 48) if self.r.look(A, 1000 + w / 4, w / 4)]
        self.assertEqual(news, [20, 40])

    def test_seek(self):
        self.r.look(A, 1000.0, 0.0)
        i = self.r.look(replace(A, position=90.0, updated=1001.0), 1001.2, 1.2)
        self.assertAlmostEqual(i.position, 90.2)

    def test_a_routine_update_is_no_news(self):
        self.r.look(A, 1000.0, 0.0)
        self.assertIsNone(self.r.look(replace(A, position=11.05, updated=1001.0), 1001.2, 1.2))

    def test_pause_and_resume_without_a_new_timeline(self):
        self.r.look(A, 1000.0, 0.0)
        i = self.r.look(replace(A, playing=False), 1004.0, 4.0)
        self.assertFalse(i.playing)
        self.assertAlmostEqual(i.position, 14.0)
        self.assertIsNone(self.r.look(replace(A, playing=False), 1064.0, 64.0))
        i = self.r.look(A, 1064.25, 64.25)
        self.assertTrue(i.playing)
        self.assertAlmostEqual(i.position, 14.0, delta=0.3)

    def test_next_track_with_the_old_timeline(self):
        self.r.look(A, 1000.0, 0.0)
        self.r.look(A, 1004.0, 4.0)
        b = replace(A, title="Two", duration=180.0)
        self.assertEqual(self.r.look(b, 1004.25, 4.25).position, -1.0)
        i = self.r.look(replace(b, position=0.4, updated=1004.4), 1004.5, 4.5)
        self.assertAlmostEqual(i.position, 0.5)

    def test_next_track_whose_timeline_came_first(self):
        self.r.look(A, 1000.0, 0.0)
        self.r.look(replace(A, position=0.0, updated=1050.0), 1050.1, 50.1)
        i = self.r.look(replace(A, title="Two", position=0.0, updated=1050.0), 1050.35, 50.35)
        self.assertAlmostEqual(i.position, 0.35)

    def test_an_app_that_leaves_the_time_empty(self):
        i = self.r.look(replace(A, updated=-11644473600.0), 1003.0, 0.0)
        self.assertAlmostEqual(i.position, 10.0)

    def test_app_closed(self):
        self.assertIsNone(self.r.look(None, 999.0, 0.0))
        self.r.look(A, 1000.0, 0.0)
        i = self.r.look(None, 1001.0, 1.0)
        self.assertEqual((i.title, i.playing, i.position), ("", False, -1.0))
        self.assertIsNone(self.r.look(None, 1002.0, 2.0))


class Chosen(unittest.TestCase):
    def test_choose(self):
        self.assertIsNone(choose([]))
        self.assertIsNone(choose([(False, False)]))
        self.assertEqual(choose([(False, True), (True, False)]), 1)
        self.assertEqual(choose([(True, False), (True, True)]), 1)
        self.assertEqual(choose([(False, False), (False, True)]), 1)


class Threaded(unittest.TestCase):
    def test_survives_errors_and_reopens(self):
        opened, got, done = [], [], threading.Event()

        async def open_():
            opened.append(1)

            async def read():
                if len(opened) == 1:
                    raise OSError("session closed")
                return A
            return read

        def callback(info):
            got.append(info)
            done.set()

        p = PlayerWatcher(callback, clock=lambda: 7.0, open_=open_)
        self.assertTrue(p.start())
        self.assertTrue(done.wait(10))
        p.stop()
        p.join(5)
        self.assertFalse(p.is_alive())
        self.assertEqual((len(opened), got[0].title, got[0].t), (2, "One", 7.0))

    @unittest.skipIf(sys.platform == "win32", "Windows has it")
    def test_elsewhere_it_does_nothing(self):
        self.assertFalse(PlayerWatcher(print).start())


if __name__ == "__main__":
    unittest.main()
