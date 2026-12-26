"""Sound input on a Mac (input_capture.py), with a pretend sound card.

    python tests/test_input_capture.py
"""
import queue
import sys
import time
import types
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import input_capture as ic                                       # noqa: E402

MIC = {"index": 0, "name": "MacBook Pro Microphone", "max_input_channels": 1, "default_samplerate": 48000.0}
HOLE = {"index": 2, "name": "BlackHole 2ch", "max_input_channels": 2, "default_samplerate": 48000.0}
OUT = {"index": 1, "name": "BlackHole speakers", "max_input_channels": 0, "default_samplerate": 48000.0}


def card(*devices):
    sd = types.ModuleType("sounddevice")
    sd.opened = []

    class Stream:
        def __init__(self, **k):
            self.k = k
            sd.opened.append(self)

        def start(self):
            pass

        def close(self):
            pass

    def query(kind=None):
        return devices[0] if kind else list(devices)
    sd.query_devices, sd.InputStream, sd._terminate, sd._initialize = query, Stream, lambda: None, lambda: None
    sys.modules["sounddevice"] = sd
    return sd


class Capture(unittest.TestCase):
    def test_virtual_card_first_then_microphone(self):
        for devices, want in (((MIC, OUT, HOLE), 2), ((MIC, OUT), 0)):
            sd = card(*devices)
            c = ic.InputCapture(queue.Queue())
            c._open()
            self.assertEqual(sd.opened[-1].k["device"], want)
        sd = card(MIC, OUT, HOLE)
        c = ic.InputCapture(queue.Queue(), source="mic")
        c._open()
        self.assertEqual(sd.opened[-1].k["device"], 0)

    def test_sound_arrives_whole_at_the_right_rate(self):
        sd, q = card(MIC, HOLE), queue.Queue()
        c = ic.InputCapture(q)
        c._open()
        t = np.arange(48000 * 2) / 48000
        x = np.stack([np.sin(2 * np.pi * 1000 * t)] * 2, 1).astype(np.float32)
        for i in range(0, len(x), 512):
            sd.opened[-1].k["callback"](x[i:i + 512], 512, None, None)
        got = np.concatenate([q.get() for _ in range(q.qsize())])
        self.assertAlmostEqual(len(got) / 44100, 2, delta=0.05)
        peak = np.abs(np.fft.rfft(got[:44100])).argmax()
        self.assertAlmostEqual(peak, 1000, delta=1)

    def test_a_dead_input_is_opened_again(self):
        sd, ic.STALL_S = card(MIC, HOLE), 0.2
        c = ic.InputCapture(queue.Queue())
        c.start()
        time.sleep(1.3)
        c.stop()
        self.assertGreaterEqual(len(sd.opened), 2)
        self.assertTrue(c.set_source("mic"))
        self.assertFalse(c.set_source("nonsense"))


if __name__ == "__main__":
    unittest.main()
