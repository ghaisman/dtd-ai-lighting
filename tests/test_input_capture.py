"""Sound input on a Mac (input_capture.py), with a pretend sound card.

    python tests/test_input_capture.py
"""
import queue
import subprocess
import sys
import tempfile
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


SAYS = """
import sys, time, math, array
what = {what!r}
if what == "sine":
    for k in range(50):
        sys.stdout.buffer.write(array.array("f", [math.sin(2 * math.pi * 1000 * (k * 960 + i) / 48000) for i in range(960)]).tobytes()); sys.stdout.flush()
    time.sleep(30)
print("again" in sys.argv, file=open({log!r}, "a"))
sys.exit(what)
"""

# What mac_audio.py uses of macOS, pretended
PRETEND = {
    "objc": "class options: pass\n",
    "Foundation": "class NSObject:\n    @classmethod\n    def alloc(c): return c()\n    def init(self): return self\n",
    "CoreMedia": "import array\nCMTimeMake = lambda a, b: (a, b)\nCMSampleBufferGetDataBuffer = lambda b: b\nCMBlockBufferGetDataLength = len\n"
                 "CMBlockBufferCopyDataBytes = lambda b, at, n, _: (0, b[at:at + n])\nCMSampleBufferGetNumSamples = lambda b: len(b) // 4\n",
    "ScreenCaptureKit": """
import array, os, threading
def call(f, *a):
    # as strict as the real thing: the right number of arguments, and nothing returned
    try:
        fine = f.__code__.co_argcount - hasattr(f, "__self__") == len(a) and not f.__code__.co_flags & 4 and f(*a) is None
    except BaseException:
        fine = False
    if not fine: os.abort()
SCStreamOutputTypeScreen, SCStreamOutputTypeAudio = 0, 1
class Thing:
    def __init__(self): self.outs, self.set = [], {}
    @classmethod
    def alloc(c): return c()
    def init(self): return self
    def __getattr__(self, name):
        if name.startswith("set"): return lambda v: self.set.__setitem__(name, v)
        raise AttributeError(name)
class SCShareableContent:
    @staticmethod
    def getShareableContentWithCompletionHandler_(f): threading.Thread(target=call, args=(f, SCShareableContent, None)).start()
    @staticmethod
    def displays(): return ["display"]
class SCContentFilter(Thing):
    def initWithDisplay_excludingApplications_exceptingWindows_(self, d, a, w): return self
class SCStreamConfiguration(Thing): pass
class SCStream(Thing):
    def initWithFilter_configuration_delegate_(self, f, c, d): self.c = c.set; return self
    def addStreamOutput_type_sampleHandlerQueue_error_(self, o, kind, q, e): self.outs.append((o, kind)); return True, None
    def startCaptureWithCompletionHandler_(self, f):
        assert self.c["setCapturesAudio_"] and self.c["setSampleRate_"] == 48000 and self.c["setChannelCount_"] in (1, 2) and len(self.outs) == 2
        def go():
            call(f, None)
            for k in range(4): call(self.outs[0][0].stream_didOutputSampleBuffer_ofType_, self, array.array("f", [k / 4] * 960).tobytes(), k % 2)
        threading.Thread(target=go).start()
""",
}


class Mac(unittest.TestCase):
    """What the Mac plays, through a program of its own."""

    def run_child(self, what, seconds):
        self.dir = tempfile.mkdtemp()
        f, self.log = Path(self.dir) / "child.py", str(Path(self.dir) / "log")
        f.write_text(SAYS.format(what=what, log=self.log))
        ic.PLAYED, ic.ASK_AGAIN_S = [sys.executable, str(f)], 0.2
        c = ic.InputCapture(queue.Queue())
        c.start()
        time.sleep(seconds)
        return c

    def test_its_sound_arrives(self):
        c = self.run_child("sine", 1.5)
        child = c._child
        got = np.concatenate([c.out_queue.get() for _ in range(c.out_queue.qsize())])
        c.stop()
        self.assertAlmostEqual(len(got) / 44100, 1, delta=0.05)
        self.assertAlmostEqual(np.abs(np.fft.rfft(got[:22050])).argmax() * 2, 1000, delta=3)
        self.assertEqual(c._device_name, "what this Mac plays")
        child.wait(2)

    def test_no_permission_yet(self):
        sd = card(MIC)
        c = self.run_child(3, 1.5)
        c.stop()
        self.assertEqual(sd.opened, [], "it must wait, not switch to the microphone")
        said = Path(self.log).read_text().split()
        self.assertGreaterEqual(len(said), 2)
        self.assertEqual(said[:2], ["False", "True"], "explained once, not every time")
        self.assertIn("permission", c._device_name)

    def test_an_old_mac_uses_the_microphone(self):
        sd = card(MIC)
        c = self.run_child(4, 0.8)
        c.stop()
        self.assertEqual(sd.opened[-1].k["device"], 0)

    def test_a_mac_where_it_keeps_crashing(self):
        sd = card(MIC)
        c = self.run_child(-6, 4)
        c.stop()
        self.assertEqual(sd.opened[-1].k["device"], 0)

    def test_the_program_itself(self):
        d = Path(tempfile.mkdtemp())
        for name, code in PRETEND.items():
            (d / f"{name}.py").write_text(code)
        root = str(Path(ic.__file__).parent)
        p = subprocess.Popen([sys.executable, "-c", f"import sys; sys.path[:0] = [{str(d)!r}, {root!r}]; import mac_audio\n"
                              "out = sys.stdout.buffer; mac_audio.listen(lambda b: (out.write(b), out.flush()))"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        x = np.frombuffer(p.stdout.read(960 * 4 * 2), np.float32)
        p.kill()
        self.assertEqual(sorted(set(x.tolist())), [0.25, 0.75], "sound only, not the picture")
        p = subprocess.Popen([sys.executable, "-c", f"import sys; sys.path[:0] = [{str(d)!r}, {root!r}]; import mac_audio\n"
                              "out = sys.stdout.buffer; mac_audio.listen(lambda b: (out.write(b), out.flush()), 2)"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        x = np.frombuffer(p.stdout.read(960 * 8 * 2), np.float32)
        p.kill()
        self.assertEqual(sorted(set(x.tolist())), [0.25, 0.75], "one channel though two were asked for: twice the same")
        two = np.r_[np.full(960, 0.2), np.full(960, 0.4)].astype(np.float32)
        self.assertTrue(np.allclose(np.frombuffer(ic.mac_audio.mono(two.tobytes(), 960), np.float32), 0.3))

    def test_two_channels(self):
        """However macOS lays them out: left before right, sample by sample, or only one."""
        noise = np.convolve(np.random.default_rng(0).standard_normal((2, 970)).ravel(), np.ones(12) / 12, "same").reshape(2, -1)[:, 5:965]
        for right in (noise[1], noise[0], noise[0] * 0.5, noise[0] * 0):
            x = np.stack([noise[0], right]).astype(np.float32)
            for raw in (x, x.T):
                got = np.frombuffer(ic.mac_audio.stereo(np.ascontiguousarray(raw).tobytes(), 960, [0]), np.float32).reshape(-1, 2)
                self.assertTrue(np.array_equal(got, x.T))
        got = np.frombuffer(ic.mac_audio.stereo(x[0].tobytes(), 960, [0]), np.float32).reshape(-1, 2)
        self.assertTrue(np.array_equal(got, np.stack([x[0], x[0]], 1)))


class Capture(unittest.TestCase):
    def setUp(self):
        self.able = ic.InputCapture.__init__

        def unable(c, *a, **k):
            self.able(c, *a, **k)
            c._unable = True
        ic.InputCapture.__init__ = unable

    def tearDown(self):
        ic.InputCapture.__init__ = self.able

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

    def test_two_channels_when_asked(self):
        for device, want in ((HOLE, 0.5), (MIC, 1.0)):
            sd, q = card(device), queue.Queue()
            c = ic.InputCapture(q, channels=2)
            c._open()
            x = np.sin(np.arange(48000) / 10)[:, None] * np.array([1.0, 0.5])[:device["max_input_channels"]]
            sd.opened[-1].k["callback"](x.astype(np.float32), len(x), None, None)
            got = np.concatenate([q.get() for _ in range(q.qsize())])
            self.assertEqual(got.shape[1], 2)
            self.assertTrue(np.allclose(got[2000:, 1], got[2000:, 0] * want, atol=2e-3))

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
