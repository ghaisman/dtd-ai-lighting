"""Runs the real lighting software with every output pointed at the visualizer.

    python -m visualizer.show_runner            live: captures this PC's audio
    python -m visualizer.show_runner song.wav   plays a file through it instead
    ... --choreo tide                           with this choreography (see config.CHOREO)
    ... --playing pop_off                       as if Spotify said that this song plays (choreo/songs)
    ... a.wav b.wav a.wav --told                one after the other, as if Spotify said that these play ("Artist - Title.wav"):
                                                 the second time a song comes, the show knows it (know/)
"""
from __future__ import annotations

import socket
import sys
import threading
import time
from pathlib import Path

import config as cfg

from . import receiver as rx

# Before soundserver is imported: nothing may reach the real lights.
cfg.WLED_IP = cfg.TRIANGLE_WLED_IP = cfg.ARTNET_IP = rx.HOST
cfg.ARTNET_PORT = rx.ARTNET_PORT
cfg.DDP_PORT = rx.DDP_PORT
cfg.MATRIX_IP, cfg.MATRIX_PORT = rx.HOST, rx.SCREEN_PORT
cfg.OUTPUT_PROTOCOL = "ddp"
cfg.DASHBOARD_HOST = "127.0.0.1"
cfg.LASER_ARM_ON_START = False


class FileCapture:
    """Drop-in for soundserver.AudioCapture that feeds a file in real time."""

    path = ""                   # or several
    playing = ""
    told = False

    def __init__(self, out_queue, analyzer=None, source="system") -> None:
        import soundfile as sf
        import soxr
        import numpy as np
        songs, self._starts, at = [], [], 0             # (first sample, name, seconds)
        for path in [self.path] if isinstance(self.path, str) else self.path:
            audio, rate = sf.read(path, dtype="float32", always_2d=True)
            mono = audio.mean(axis=1)
            if rate != cfg.SAMPLE_RATE:
                mono = soxr.resample(mono, rate, cfg.SAMPLE_RATE)
            songs.append(mono)
            self._starts.append((at, Path(path).stem, len(mono) / cfg.SAMPLE_RATE))
            at += len(mono)
        self._audio, self.out_queue, self.source = np.concatenate(songs), out_queue, source
        self._device_name, self._stopped = "file", False

    def set_source(self, source: str) -> bool:
        return False

    def start(self) -> None:
        threading.Thread(target=self._feed, daemon=True).start()

    def _feed(self) -> None:
        import queue
        time.sleep(1.5)                        # let every show thread come up
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.sendto(b"start", rx.CONTROL)
        hop, t0 = cfg.HOP_SIZE, time.perf_counter()
        if self.playing:
            from choreo import live
            from choreo.songs.tune import Tune
            from listen.types import PlayerInfo
            tune = Tune(self.playing)
            live.current.ears.player = PlayerInfo(tune.title, tune.artists[0], tune.seconds, 0.2, True, "Spotify", t0)      # as inexact as the real one
        if self.told:
            threading.Thread(target=self._tell, args=(t0,), daemon=True).start()
        for i in range(len(self._audio) // hop):
            due = t0 + (i + 1) * hop / cfg.SAMPLE_RATE   # a hop exists once played
            wait = due - time.perf_counter()
            if wait > 0:
                time.sleep(wait)
            if self._stopped:
                return
            chunk = self._audio[i * hop:(i + 1) * hop].copy()
            try:
                self.out_queue.put_nowait(chunk)
            except queue.Full:
                pass

    def _tell(self, t0) -> None:
        """What Spotify would say, as inexact as the real one."""
        from choreo import live
        from listen.types import PlayerInfo
        while not self._stopped:
            now = time.perf_counter()
            at = (now - t0) * cfg.SAMPLE_RATE
            first, name, seconds = [s for s in self._starts if s[0] <= max(at, 0)][-1]
            artist, _, title = name.rpartition(" - ")
            pos = (at - first) / cfg.SAMPLE_RATE
            live.current.ears._on_player(PlayerInfo(title, artist or "Nobody", seconds, pos + 0.2, pos < seconds, "Spotify", now))
            time.sleep(0.4)

    def stop(self) -> None:
        self._stopped = True


def main() -> int:
    if "--choreo" in sys.argv:
        i = sys.argv.index("--choreo")
        cfg.CHOREO = sys.argv.pop(i + 1)
        sys.argv.pop(i)
    if "--playing" in sys.argv:
        i = sys.argv.index("--playing")
        FileCapture.playing = sys.argv.pop(i + 1)
        sys.argv.pop(i)
    if "--told" in sys.argv:
        FileCapture.told = True
        sys.argv.remove("--told")
    import soundserver

    # There is no WLED web server behind the loopback addresses to probe.
    soundserver.WLEDController._reach_loop = (
        lambda self: setattr(self, "_reachable", True))
    start = soundserver.WLEDController.__init__

    def on_its_own_port(self, *a, **k):
        start(self, *a, **k)
        if self._label == "triangle":
            self._ddp_target = (rx.HOST, rx.TRIANGLE_PORT)
    soundserver.WLEDController.__init__ = on_its_own_port
    from .second import Second
    Second().start()                         # tells the visualizer what plays, and draws the other version for it
    if len(sys.argv) > 1:
        FileCapture.path = sys.argv[1:]
        soundserver.AudioCapture = FileCapture
    return soundserver.main()


if __name__ == "__main__":
    sys.exit(main())
