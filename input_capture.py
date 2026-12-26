"""Sound for computers without WASAPI loopback (a Mac): stands in for soundserver.AudioCapture.

A Mac can't record what it plays by itself. Either install a virtual sound card (BlackHole) and
send the music there as well, or let the built-in microphone listen to the speakers.
  "system"  the virtual sound card if there is one, else the microphone
  "mic"     the default input, also a line-in or an audio interface
"""
from __future__ import annotations

import logging
import queue
import threading
import time

import numpy as np

import config as cfg

log = logging.getLogger("capture")
VIRTUAL = ("blackhole", "loopback", "soundflower", "vb-cable")
STALL_S = 3.0               # no sound data for this long: open the device again


class InputCapture:
    def __init__(self, out_queue, analyzer=None, source="system"):
        self.out_queue, self.analyzer = out_queue, analyzer
        self.source = source if source in ("system", "mic") else "system"
        self._device_name = ""
        self._stream, self._stopped, self._heard = None, False, 0.0
        self._lock = threading.Lock()

    def _find(self, sd):
        if self.source == "system":
            for i, d in enumerate(sd.query_devices()):
                if d["max_input_channels"] > 0 and any(v in d["name"].lower() for v in VIRTUAL):
                    return i, d
            log.warning("No virtual sound card (BlackHole) found: listening through the microphone. Play the music out loud.")
        d = sd.query_devices(kind="input")
        return d["index"], d

    def _open(self):
        import sounddevice as sd
        import soxr
        i, d = self._find(sd)
        rate, channels = int(d["default_samplerate"]), min(2, int(d["max_input_channels"]))
        resample = soxr.ResampleStream(rate, cfg.SAMPLE_RATE, 1, dtype="float32") if rate != cfg.SAMPLE_RATE else None
        rest = np.zeros(0, np.float32)

        def heard(data, frames, when, status):
            nonlocal rest
            self._heard = time.perf_counter()
            x = np.ascontiguousarray(data.mean(1), np.float32)
            rest = np.concatenate([rest, resample.resample_chunk(x) if resample else x])
            while len(rest) >= cfg.HOP_SIZE:
                self._put(rest[:cfg.HOP_SIZE].copy())
                rest = rest[cfg.HOP_SIZE:]

        self._stream = sd.InputStream(device=i, samplerate=rate, channels=channels, dtype="float32",
                                      blocksize=cfg.HOP_SIZE, latency="low", callback=heard)
        self._stream.start()
        self._heard, self._device_name = time.perf_counter(), str(d["name"])
        log.info("Listening to %s (%d Hz)", self._device_name, rate)
        if self.analyzer is not None:
            self.analyzer.device_name, self.analyzer.audio_source = self._device_name, self.source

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

    def _reopen(self):
        with self._lock:
            self._close()
            if self._stopped:
                return
            try:
                import sounddevice as sd
                sd._terminate()                 # the only way to see devices that came or went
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
            if time.perf_counter() - self._heard > STALL_S:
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
