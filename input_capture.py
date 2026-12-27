"""Sound for computers without WASAPI loopback (a Mac): stands in for soundserver.AudioCapture.

  "system"  what the Mac plays, on speakers or headphones (mac_audio.py, macOS 13 and newer). Where that
            isn't possible: a virtual sound card (BlackHole) if there is one, else the microphone
  "mic"     the default input, also a line-in or an audio interface

The show hears one channel, blocks of [HOP_SIZE]. With channels=2 the blocks are [HOP_SIZE, 2]: for learning songs.
"""
from __future__ import annotations

import logging
import queue
import subprocess
import sys
import threading
import time
from pathlib import Path

import numpy as np

import config as cfg
import mac_audio

log = logging.getLogger("capture")
VIRTUAL = ("blackhole", "loopback", "soundflower", "vb-cable")
PLAYED = [sys.executable, str(Path(__file__).with_name("mac_audio.py"))]
PLAYS = "what this Mac plays"
ASK_AGAIN_S = 5.0           # while macOS says no
STALL_S = 3.0               # no sound data for this long: open the device again


class InputCapture:
    def __init__(self, out_queue, analyzer=None, source="system", channels=1):
        self.channels = channels
        self.out_queue, self.analyzer = out_queue, analyzer
        self.source = source if source in ("system", "mic") else "system"
        self._device_name = ""
        self._stream, self._stopped, self._heard = None, False, 0.0
        self._crashes = 0
        self._refused = False                           # and has said how to allow it
        self._child, self._unable = None, False         # mac_audio.py running, and whether it can't on this Mac
        self._lock = threading.Lock()

    def _find(self, sd):
        if self.source == "system":
            for i, d in enumerate(sd.query_devices()):
                if d["max_input_channels"] > 0 and any(v in d["name"].lower() for v in VIRTUAL):
                    return i, d
            log.warning("No virtual sound card (BlackHole) found: listening through the microphone. Play the music out loud.")
        d = sd.query_devices(kind="input")
        return d["index"], d

    def _blocks(self, rate):
        """A function that takes sound of any length at this rate and passes it on in blocks."""
        import soxr
        resample = soxr.ResampleStream(rate, cfg.SAMPLE_RATE, self.channels, dtype="float32") if rate != cfg.SAMPLE_RATE else None
        rest = np.zeros((0, 2) if self.channels == 2 else 0, np.float32)

        def take(x):
            nonlocal rest
            self._heard = time.perf_counter()
            x = np.ascontiguousarray(x, np.float32)
            rest = np.concatenate([rest, resample.resample_chunk(x) if resample else x])
            while len(rest) >= cfg.HOP_SIZE:
                self._put(rest[:cfg.HOP_SIZE].copy())
                rest = rest[cfg.HOP_SIZE:]
        return take

    def _name(self, name):
        self._device_name = name
        if self.analyzer is not None:
            self.analyzer.device_name, self.analyzer.audio_source = name, self.source

    def _open(self):
        if self.source == "system" and not self._unable:
            self._child = subprocess.Popen(PLAYED + ["again"] * self._refused + ["stereo"] * (self.channels == 2), stdout=subprocess.PIPE)
            threading.Thread(target=self._read, args=(self._child,), daemon=True, name="MacSound").start()
        else:
            self._open_input()

    def _read(self, child):
        """Passes on what mac_audio.py hears, and decides what to do when it ends."""
        take, odd, whole = self._blocks(mac_audio.RATE), b"", 4 * self.channels
        while data := child.stdout.read1(65536):
            if self._device_name != PLAYS:
                self._name(PLAYS)
                log.info("Listening to %s", PLAYS)
            data = odd + data
            n = len(data) // whole * whole
            odd = data[n:]
            x = np.frombuffer(data[:n], np.float32)
            take(x.reshape(-1, 2) if self.channels == 2 else x)
        code = child.wait()
        if self._stopped or child is not self._child:
            return
        if code == mac_audio.NO_SUPPORT:
            self._unable = True
        elif code == mac_audio.NOT_ALLOWED:
            self._refused = True
            self._name("waiting for permission to hear this Mac")
            time.sleep(ASK_AGAIN_S)
        else:
            self._crashes = 0 if self._device_name == PLAYS else self._crashes + 1
            if self._crashes >= 3:
                log.error("Can't hear what this Mac plays. Please send what `python mac_audio.py test` says.")
                self._unable = True
            else:
                log.error("The sound of this Mac stopped (%s), starting it again.", code)
                self._name("")
                time.sleep(1)
        if child is self._child:
            self._reopen()

    def _open_input(self):
        import sounddevice as sd
        i, d = self._find(sd)
        rate, channels = int(d["default_samplerate"]), min(2, int(d["max_input_channels"]))
        take = self._blocks(rate)

        def heard(data, frames, when, status):
            take(data.mean(1) if self.channels == 1 else data[:, [0, -1]])

        self._stream = sd.InputStream(device=i, samplerate=rate, channels=channels, dtype="float32",
                                      blocksize=cfg.HOP_SIZE, latency="low", callback=heard)
        self._stream.start()
        self._heard = time.perf_counter()
        self._name(str(d["name"]))
        log.info("Listening to %s (%d Hz)", self._device_name, rate)

    def _put(self, x):
        try:
            self.out_queue.put_nowait(x)
        except queue.Full:                      # stay live: drop the oldest
            try:
                self.out_queue.get_nowait()
                self.out_queue.put_nowait(x)
            except (queue.Empty, queue.Full):
                pass

    def _close(self):
        try:
            if self._stream is not None:
                self._stream.close()
        except Exception as e:  # noqa: BLE001 - it is going away anyway
            log.debug("closing: %s", e)
        self._stream = None
        child, self._child = self._child, None
        if child is not None and child.poll() is None:
            child.kill()

    def _reopen(self):
        with self._lock:
            self._close()
            if self._stopped:
                return
            try:
                if self.source == "mic" or self._unable:
                    import sounddevice as sd
                    sd._terminate()             # the only way to see devices that came or went
                    sd._initialize()
                self._open()
            except Exception as e:  # noqa: BLE001 - tried again by the watch
                log.error("Can't open the sound input (%s), trying again.", e)
                self._heard = time.perf_counter()

    def start(self):
        with self._lock:
            self._open()
        threading.Thread(target=self._watch, daemon=True, name="CaptureWatch").start()

    def _watch(self):
        while not self._stopped:
            time.sleep(0.5)
            if self._child is None and time.perf_counter() - self._heard > STALL_S:
                self._reopen()

    def set_source(self, source):
        if source not in ("system", "mic"):
            return False
        if source != self.source:
            self.source = source
            self._reopen()
        return True

    def stop(self):
        self._stopped = True
        with self._lock:
            self._close()
