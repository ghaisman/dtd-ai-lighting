"""
soundserver.py — WLED custom audio-reactive server.

Run on Windows. Captures system audio via WASAPI loopback, runs FFT + aubio
beat detection, fires WLED V2 UDP audio-sync packets at 50 fps, and (when a
Python effect is selected) also drives WLED segments via the JSON HTTP API.

Usage:
    python soundserver.py
Then open http://localhost:8765 for the dashboard.
"""
from __future__ import annotations

import asyncio
import json
import logging
import math
import mimetypes
import queue
import re
import socket
import struct
import sys
import threading
import time
import dataclasses
from collections import deque
from contextlib import asynccontextmanager
from dataclasses import asdict
from pathlib import Path
from typing import Optional

import numpy as np
import requests
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

import config as cfg
from beatclock import BeatClock
from structure import AttackGate, StructureTracker
from choreo import live as choreo_live
from effects import EFFECTS, AudioState

# Heavy imports done lazily so the module can at least be imported on Linux
# for testing (PyAudioWPatch is Windows-only; aubio is C-extension).
try:
    import pyaudiowpatch as pyaudio
except ImportError:
    pyaudio = None  # capture will refuse to start

try:
    import aubio
except ImportError:
    aubio = None

try:
    import soxr  # streaming resampler — capture devices usually run 48 kHz
except ImportError:
    soxr = None

# ──────────────────────────────────────────────────────────────────────
# Logging
# ──────────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=getattr(logging, cfg.LOG_LEVEL.upper(), logging.INFO),
    format="%(asctime)s %(levelname)-7s %(name)s | %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("soundserver")


# ──────────────────────────────────────────────────────────────────────
# WLED V2 UDP packet (44 bytes, little-endian, no padding)
# ──────────────────────────────────────────────────────────────────────
V2_HEADER = b"00002\x00"  # 6 bytes: "00002" + null terminator
V2_STRUCT = struct.Struct("<6s2Bff BB 16B 2B ff")
assert V2_STRUCT.size == 44, f"packet size {V2_STRUCT.size} != 44"


def _clip_gain(v, default: float = 1.0) -> float:
    """0..1 gain from anything a frame field could hold. A bad value must
    never darken (or blow up) the room: it falls back to unity."""
    try:
        f = float(v)
    except (TypeError, ValueError):
        return default
    if f != f:                      # NaN
        return default
    return 0.0 if f < 0.0 else 1.0 if f > 1.0 else f


def build_v2_packet(state: AudioState) -> bytes:
    bands = state.fft_bands
    if bands.shape[0] != 16:
        bands = np.resize(bands.astype(np.uint8), 16)
    return V2_STRUCT.pack(
        V2_HEADER,
        0, 0,                                      # pressure[2]
        float(state.sample_raw),
        float(state.sample_smth),
        1 if state.sample_peak else 0,
        int(state.frame_counter) & 0xFF,
        *(int(b) & 0xFF for b in bands),
        0, 0,                                      # gap2[2]
        float(state.fft_magnitude),
        float(state.fft_major_peak),
    )


# ──────────────────────────────────────────────────────────────────────
# Frequency-band edges (log scale 40 Hz → 20 kHz, 16 bands)
# ──────────────────────────────────────────────────────────────────────
BAND_EDGES = np.logspace(np.log10(40), np.log10(20000), cfg.FFT_BANDS + 1)

# How long the trained drop head's confidence keeps ripening after a fire
# (see AudioAnalyzer._process). Not a tuning knob — it only has to outlast the
# longest profile burst (4.0 s, dnb), which is the window the Director can still
# act on. Held-out band separation is the same at 1 s and at 4 s.
DROP_CONF_WINDOW_S = 4.0


# ──────────────────────────────────────────────────────────────────────
# Shared state container with a lock for atomic snapshot reads
# ──────────────────────────────────────────────────────────────────────
class SharedState:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._state = AudioState()
        self._listeners: list[asyncio.Queue] = []
        self._listeners_lock = threading.Lock()

    def replace(self, new_state: AudioState) -> None:
        with self._lock:
            self._state = new_state
        # Push to async listeners without blocking.
        with self._listeners_lock:
            for q in self._listeners:
                try:
                    q.put_nowait(new_state)
                except asyncio.QueueFull:
                    pass

    def snapshot(self) -> AudioState:
        with self._lock:
            return self._state.snapshot()

    def add_listener(self, q: asyncio.Queue) -> None:
        with self._listeners_lock:
            self._listeners.append(q)

    def remove_listener(self, q: asyncio.Queue) -> None:
        with self._listeners_lock:
            if q in self._listeners:
                self._listeners.remove(q)


# ──────────────────────────────────────────────────────────────────────
# Audio capture (PyAudioWPatch WASAPI loopback)
# ──────────────────────────────────────────────────────────────────────
class AudioCapture:
    """
    Captures audio from one of two WASAPI sources and pushes mono float32
    chunks of HOP_SIZE samples into `out_queue`:
      • "system" — default-speaker loopback (hears whatever this machine is
                   playing)
      • "mic"    — default microphone input (hears the room — use when
                   someone else is playing music)

    Source can be switched at runtime via set_source(); the watchdog thread
    handles WASAPI hot-plug events (USB DAC connect, headphones jacked in)
    and silent-stream recovery.
    """

    def __init__(self,
                 out_queue: "queue.Queue[np.ndarray]",
                 analyzer: Optional["AudioAnalyzer"] = None,
                 source: str = "system") -> None:
        self.out_queue = out_queue
        self.analyzer = analyzer
        self.source = source if source in ("system", "mic") else "system"
        self._p: Optional["pyaudio.PyAudio"] = None
        self._stream = None
        self._channels = 2
        # WASAPI loopback runs at the DEVICE's rate (usually 48 kHz), but the
        # whole pipeline — features, trained model, BeatClock timing — assumes
        # cfg.SAMPLE_RATE. Feeding 48k audio into a 44.1k pipeline warps every
        # frequency ~8.8% and the frame clock with it, which quietly wrecks
        # live NN detection while offline eval (true 44.1k WAVs) looks fine.
        # When rates differ we stream-resample in the callback.
        self._resampler = None
        self._resample_buf = np.zeros(0, dtype=np.float32)
        self._stopped = False
        self._device_name = ""
        self._device_index: Optional[int] = None
        self._last_callback_t = 0.0
        self._lock = threading.Lock()
        self._watchdog: Optional[threading.Thread] = None

    def _find_device(self):
        """Pick the right WASAPI device for the current source mode."""
        assert self._p is not None
        wasapi_info = self._p.get_host_api_info_by_type(pyaudio.paWASAPI)
        if self.source == "mic":
            return self._p.get_device_info_by_index(
                wasapi_info["defaultInputDevice"]
            )
        # System audio = loopback of the default output.
        default_speakers = self._p.get_device_info_by_index(
            wasapi_info["defaultOutputDevice"]
        )
        if default_speakers.get("isLoopbackDevice"):
            return default_speakers
        # Find the loopback partner of the default output.
        for loopback in self._p.get_loopback_device_info_generator():
            if default_speakers["name"] in loopback["name"]:
                return loopback
        # Last resort: return what we have and let PyAudio decide.
        return default_speakers

    def _current_default_name(self) -> str:
        """Default device name for the *current source mode* (no stream open).

        The watchdog uses this to detect hot-plug events: in system mode we
        watch the default output, in mic mode we watch the default input,
        so e.g. plugging in headphones won't bounce a mic stream.
        """
        if self._p is None:
            return ""
        try:
            wasapi_info = self._p.get_host_api_info_by_type(pyaudio.paWASAPI)
            key = ("defaultInputDevice" if self.source == "mic"
                   else "defaultOutputDevice")
            dev = self._p.get_device_info_by_index(wasapi_info[key])
            return str(dev.get("name", ""))
        except Exception as e:
            log.debug("Default device lookup failed: %s", e)
            return ""

    def _open_stream(self) -> None:
        """(Re)open the WASAPI stream against the current source's device."""
        assert self._p is not None
        dev = self._find_device()
        self._channels = int(dev["maxInputChannels"]) or 2
        rate = int(dev["defaultSampleRate"]) or cfg.SAMPLE_RATE
        self._device_name = str(dev.get("name", ""))
        self._device_index = int(dev.get("index", -1))

        log.info(
            "Audio source=%s device=%s (channels=%d, rate=%d Hz, loopback=%s)",
            self.source, self._device_name, self._channels, rate,
            dev.get("isLoopbackDevice"),
        )
        if rate != cfg.SAMPLE_RATE:
            if soxr is None:
                log.error(
                    "Device rate %d Hz != %d Hz and soxr is not installed — "
                    "analysis will be frequency-warped ~%.1f%%! "
                    "Run: pip install soxr",
                    rate, cfg.SAMPLE_RATE,
                    abs(rate / cfg.SAMPLE_RATE - 1) * 100,
                )
                self._resampler = None
            else:
                self._resampler = soxr.ResampleStream(
                    rate, cfg.SAMPLE_RATE, 1, dtype="float32")
                self._resample_buf = np.zeros(0, dtype=np.float32)
                log.info("Streaming resample %d Hz -> %d Hz (soxr).",
                         rate, cfg.SAMPLE_RATE)
        else:
            self._resampler = None

        self._stream = self._p.open(
            format=pyaudio.paFloat32,
            channels=self._channels,
            rate=rate,
            input=True,
            frames_per_buffer=cfg.HOP_SIZE,
            input_device_index=dev["index"],
            stream_callback=self._callback,
        )
        self._stream.start_stream()
        self._last_callback_t = time.perf_counter()

        # Tell the analyzer who/what we're listening to.
        if self.analyzer is not None:
            self.analyzer.device_name = self._device_name
            self.analyzer.audio_source = self.source

    def set_source(self, source: str) -> bool:
        """Switch between 'system' and 'mic' at runtime. Returns True on accept."""
        if source not in ("system", "mic"):
            log.warning("set_source: invalid source %r", source)
            return False
        if source == self.source:
            return True
        log.info("Switching audio source: %s → %s", self.source, source)
        # _reopen acquires _lock; assign source outside it.
        self.source = source
        self._reopen(f"source switched to {source}")
        return True

    def start(self) -> None:
        if pyaudio is None:
            raise RuntimeError(
                "pyaudiowpatch not installed — required for Windows audio loopback. "
                "Run: pip install pyaudiowpatch"
            )
        self._p = pyaudio.PyAudio()
        with self._lock:
            self._open_stream()
        # Watchdog: handles USB hot-plug / default-device switches.
        self._watchdog = threading.Thread(
            target=self._watchdog_loop, daemon=True, name="AudioWatchdog",
        )
        self._watchdog.start()

    def _callback(self, in_data, frame_count, time_info, status):
        if self._stopped:
            return (None, pyaudio.paComplete)
        if status:
            log.debug("PyAudio status flag: %s", status)
        self._last_callback_t = time.perf_counter()
        # in_data is interleaved float32. Downmix to mono.
        samples = np.frombuffer(in_data, dtype=np.float32)
        if self._channels > 1:
            samples = samples.reshape(-1, self._channels).mean(axis=1)

        if self._resampler is not None:
            # Device-rate audio → cfg.SAMPLE_RATE, then re-chunk to exact
            # HOP_SIZE hops (a 512-frame 48 kHz callback yields ~470 samples
            # at 44.1 kHz, so chunks accumulate across callbacks).
            out = self._resampler.resample_chunk(
                np.ascontiguousarray(samples, dtype=np.float32))
            if out.size:
                self._resample_buf = np.concatenate([self._resample_buf, out])
            while self._resample_buf.size >= cfg.HOP_SIZE:
                self._enqueue(self._resample_buf[:cfg.HOP_SIZE])
                self._resample_buf = self._resample_buf[cfg.HOP_SIZE:]
            return (None, pyaudio.paContinue)

        # Ensure HOP_SIZE length (truncate/pad).
        if samples.shape[0] != cfg.HOP_SIZE:
            samples = np.resize(samples, cfg.HOP_SIZE)
        self._enqueue(samples)
        return (None, pyaudio.paContinue)

    def _enqueue(self, chunk: np.ndarray) -> None:
        chunk = np.ascontiguousarray(chunk, dtype=np.float32)
        try:
            self.out_queue.put_nowait(chunk)
        except queue.Full:
            # Drop oldest to stay live.
            try:
                self.out_queue.get_nowait()
                self.out_queue.put_nowait(chunk)
            except queue.Empty:
                pass

    def _close_stream(self) -> None:
        try:
            if self._stream is not None:
                self._stream.stop_stream()
                self._stream.close()
        except Exception as e:
            log.debug("Stream close error (ignored): %s", e)
        self._stream = None

    def _reopen(self, reason: str) -> None:
        with self._lock:
            if self._stopped:
                return
            log.warning("Reopening audio capture (%s)…", reason)
            self._close_stream()
            # WASAPI's device enumeration can stay stale across plug events
            # unless we cycle the PyAudio instance.
            try:
                if self._p is not None:
                    self._p.terminate()
            except Exception:
                pass
            try:
                self._p = pyaudio.PyAudio()
                self._open_stream()
            except Exception as e:
                log.error("Audio reopen failed: %s — will retry.", e)

    def _watchdog_loop(self) -> None:
        log.info("AudioWatchdog started (silence=%.1fs, poll=%.1fs).",
                 cfg.AUDIO_SILENCE_RESTART_S, cfg.AUDIO_DEVICE_POLL_S)
        # Initial grace period — first callback may take a moment.
        time.sleep(cfg.AUDIO_SILENCE_RESTART_S)
        while not self._stopped:
            time.sleep(cfg.AUDIO_DEVICE_POLL_S)
            if self._stopped:
                break

            # Trigger 1: stream has gone silent (no callbacks).
            silent_for = time.perf_counter() - self._last_callback_t
            if silent_for > cfg.AUDIO_SILENCE_RESTART_S:
                self._reopen(f"no callbacks for {silent_for:.1f}s")
                continue

            # Trigger 2: Windows default device for our source mode changed
            # under us (USB DAC plugged in, headphones connected, new mic
            # selected, etc.). In mic mode we watch the default input; in
            # system mode the default output.
            current = self._current_default_name()
            if current and current != self._device_name:
                # The default device's loopback partner has a name like
                # "<dev> [Loopback]" — match by substring so we don't loop
                # on cosmetic differences.
                if (self._device_name not in current
                        and current not in self._device_name):
                    self._reopen(f"default {self.source} device → {current!r}")

    def stop(self) -> None:
        self._stopped = True
        with self._lock:
            self._close_stream()
            try:
                if self._p is not None:
                    self._p.terminate()
            except Exception:
                pass


if pyaudio is None and sys.platform == "darwin":
    from input_capture import InputCapture as AudioCapture  # noqa: E402,F811


# ──────────────────────────────────────────────────────────────────────
# Onset detection (raw log-magnitude spectral flux + MAD threshold)
# ──────────────────────────────────────────────────────────────────────
class SpectralFluxOnsetDetector:
    """
    Robust onset detector. One instance per frequency range (kick, snare,
    hat). Operates on the raw rfft magnitudes — log-compressed — rather
    than on the post-AGC display bands. See config.py for the algorithm
    rationale; the three concrete fixes vs. the previous detector are:

      1. **Raw spectrum, not post-AGC**. AGC's job is to flatten loudness
         over time. That's the opposite of what onset detection needs —
         after a loud kick, AGC raises its scale and the next hit looks
         smaller than it is. We work on log1p(|rfft|), which preserves
         attack contrast and doesn't drift with envelope.

      2. **Per-bin half-wave rectified flux, summed**. We sum
         max(0, log_spec[t]-log_spec[t-1]) across every bin in the range.
         A spike in any one bin contributes at full amplitude even if
         neighbours are simultaneously decaying. The old approach
         (max-across-bands then diff) could cancel an attack against a
         decaying neighbour.

      3. **Median + sensitivity × MAD threshold**. Median absolute
         deviation is the robust-statistics analogue of σ; one loud
         beat can't inflate it the way it inflates a mean. So a strong
         kick can't lift the threshold high enough to mask the next 1-2
         hits — which was the most common "missing beat" failure of the
         previous mean-and-ratio scheme.

    Exposes `last_flux` / `last_threshold` for dashboard / tuning.
    """

    def __init__(self, freq_lo: float, freq_hi: float,
                 sample_rate: int, fft_chunk: int,
                 refractory_s: float, sensitivity: float,
                 min_flux: float, history_frames: int) -> None:
        bin_res = sample_rate / fft_chunk
        n_bins = fft_chunk // 2 + 1
        self.bin_lo = max(0, int(round(freq_lo / bin_res)))
        self.bin_hi = min(n_bins, max(self.bin_lo + 1, int(round(freq_hi / bin_res))))
        self.refractory_s = float(refractory_s)
        self.sensitivity = float(sensitivity)
        self.min_flux = float(min_flux)
        self._flux_history: deque = deque(maxlen=history_frames)
        self._prev: Optional[np.ndarray] = None
        self._last_fire = 0.0
        self.last_flux = 0.0
        self.last_threshold = 0.0

    def update(self, log_spectrum: np.ndarray, now: float) -> bool:
        slc = log_spectrum[self.bin_lo:self.bin_hi]
        if self._prev is None or self._prev.shape != slc.shape:
            self._prev = slc.copy()
            return False

        # Per-bin spectral flux (half-wave rectified), summed across the band.
        flux = float(np.sum(np.maximum(0.0, slc - self._prev)))
        self._prev = slc.copy()
        self._flux_history.append(flux)
        self.last_flux = flux

        if now - self._last_fire < self.refractory_s:
            return False
        if len(self._flux_history) < 15:
            return False

        # Robust adaptive threshold from rolling history.
        arr = np.fromiter(self._flux_history, dtype=np.float32,
                          count=len(self._flux_history))
        median = float(np.median(arr))
        mad = float(np.median(np.abs(arr - median)))
        threshold = max(median + self.sensitivity * mad, self.min_flux)
        self.last_threshold = threshold

        if flux > threshold:
            self._last_fire = now
            return True
        return False

    def reset(self) -> None:
        self._flux_history.clear()
        self._prev = None
        self._last_fire = 0.0
        self.last_flux = 0.0
        self.last_threshold = 0.0


# ──────────────────────────────────────────────────────────────────────
# Fast amplitude pulse follower (stutter / rumble detection)
# ──────────────────────────────────────────────────────────────────────
class PulseFollower:
    """
    Detects rapid amplitude pulses — the gated/chopped sections in tracks like
    Fred again..'s "Rumble", "Five Hours", "Food for the Soul".

    Operates on the per-HOP RMS (11.6 ms resolution at 44.1k/512), NOT the
    4096-sample FFT-window RMS, which would smear ~10-20 Hz stutter pulses
    into mush. A pulse is a local maximum of the hop-RMS envelope that rises a
    set ratio above a slow baseline, gated by a short refractory (so a single
    rumble cell counts once). Peak-picking uses a one-frame lookback, so a fire
    reports the pulse ~11 ms after its true peak — imperceptible.

    Also tracks recent pulse rate (pulses/sec) so effects can stay calm on
    ordinary beats and ramp to a full strobe only when pulses get dense.
    """

    def __init__(self, frame_rate: float) -> None:
        self.refractory_s = float(cfg.PULSE_REFRACTORY_S)
        self.rise_ratio = float(cfg.PULSE_RISE_RATIO)
        self._baseline = 1e-4   # slow loudness floor (gates out silence)
        self._prev = 0.0        # hop-RMS one frame ago
        self._last_fire = -1e9
        self._recent: deque = deque(maxlen=16)   # timestamps of recent pulses
        self.last_pulse_t = 0.0
        self.last_level = 0.0

    def update(self, hop_rms: float, now: float) -> bool:
        # Rising-edge trigger: a pulse is a sharp jump in the per-hop RMS above
        # the previous frame. This fires on the ONSET of each gate cell (good
        # timing) and, unlike a slow-baseline peak test, reliably catches every
        # cell of a sustained stutter. The slow baseline is only a noise floor
        # so silence/steady tones don't trigger.
        self._baseline += 0.01 * (hop_rms - self._baseline)
        base = max(self._baseline, 1e-4)
        fired = False
        rising = hop_rms > self._prev * self.rise_ratio
        if (rising and hop_rms > base * 1.1 and hop_rms > 1e-3
                and (now - self._last_fire) >= self.refractory_s):
            fired = True
            self._last_fire = now
            self.last_pulse_t = now
            self.last_level = float(np.clip(hop_rms / (base * 2.0), 0.0, 1.0))
            self._recent.append(now)
        self._prev = hop_rms
        return fired

    def rate(self, now: float, window_s: float = 1.2) -> float:
        """Pulses per second over the recent window."""
        recent = [t for t in self._recent if now - t <= window_s]
        return len(recent) / window_s


# ──────────────────────────────────────────────────────────────────────
# Audio analysis (FFT + aubio tempo + per-band onsets)
# ──────────────────────────────────────────────────────────────────────
class AudioAnalyzer(threading.Thread):
    """
    Consumes audio chunks, runs FFT + beat/onset detection, and writes new
    AudioState into SharedState. Maintains AGC and BPM smoothing.
    """

    def __init__(self, in_queue: "queue.Queue[np.ndarray]", shared: SharedState,
                 listener=None) -> None:
        super().__init__(daemon=True, name="AudioAnalyzer")
        self._listener = listener      # listen.service.Listener: the new engine
        self._bridge = None
        if listener is not None:
            from listen.bridge import Bridge
            self._bridge = Bridge(listener, cfg.HOP_SIZE / cfg.SAMPLE_RATE)
        self.in_queue = in_queue
        self.shared = shared
        self._stop = threading.Event()

        if aubio is not None:
            # BPM tracker only — onset detection is done via the per-band
            # detectors below, which empirically match this setup's FFT.
            self._tempo = aubio.tempo(
                "default", cfg.WIN_SIZE, cfg.HOP_SIZE, cfg.SAMPLE_RATE,
            )
            try:
                self._tempo.set_silence(cfg.AUBIO_SILENCE_DB)
                self._tempo.set_threshold(cfg.AUBIO_TEMPO_THRESHOLD)
            except AttributeError:
                pass
        else:
            self._tempo = None
            log.warning("aubio not installed — BPM tracking disabled.")

        # Onset detectors — three band-limited spectral-flux detectors that
        # all operate on the raw log-magnitude rfft (NOT the post-AGC band
        # display). Kick + snare feed `is_beat`; hat is separate because
        # 16th-note rolls would over-trigger beat-locked effects.
        # Frame rate ≈ SAMPLE_RATE / HOP_SIZE (86 Hz at 44.1k / 512).
        history_frames = max(15, int(cfg.SAMPLE_RATE / cfg.HOP_SIZE
                                     * cfg.ONSET_HISTORY_S))
        self._kick_onset = SpectralFluxOnsetDetector(
            cfg.KICK_FREQ_LO, cfg.KICK_FREQ_HI,
            cfg.SAMPLE_RATE, cfg.FFT_CHUNK,
            cfg.KICK_REFRACTORY_S, cfg.KICK_SENSITIVITY,
            cfg.KICK_MIN_FLUX, history_frames,
        )
        self._snare_onset = SpectralFluxOnsetDetector(
            cfg.SNARE_FREQ_LO, cfg.SNARE_FREQ_HI,
            cfg.SAMPLE_RATE, cfg.FFT_CHUNK,
            cfg.SNARE_REFRACTORY_S, cfg.SNARE_SENSITIVITY,
            cfg.SNARE_MIN_FLUX, history_frames,
        )
        self._hat_onset = SpectralFluxOnsetDetector(
            cfg.HAT_FREQ_LO, cfg.HAT_FREQ_HI,
            cfg.SAMPLE_RATE, cfg.FFT_CHUNK,
            cfg.HAT_REFRACTORY_S, cfg.HAT_SENSITIVITY,
            cfg.HAT_MIN_FLUX, history_frames,
        )
        # ── BeatClock + structure tracker ────────────────────────────────
        frame_rate = cfg.SAMPLE_RATE / cfg.HOP_SIZE
        self._clock = BeatClock(frame_rate)
        self._structure = StructureTracker(frame_rate)
        self._frame_dt = cfg.HOP_SIZE / cfg.SAMPLE_RATE
        self._last_drop_t = 0.0
        self._last_drop_conf = 0.0
        self._prev_drop_prob = 0.0
        self._drop_conf_until = 0.0
        # Attack interlock in front of the trained drop head — the same causal
        # gate the tracker runs on its own slam, with its own threshold and its
        # own ring so the two candidates never share a pending slot.
        self._nn_attack = AttackGate(
            frame_rate, min_db=getattr(cfg, "NN_DROP_ATTACK_DB", 0.0))

        # Live level normalization for the NN input. All training audio is
        # peak-normalized to 0.9, but WASAPI loopback captures POST-volume
        # audio — at normal listening volume the live signal sits far below
        # the training distribution, deflating the net's probabilities under
        # its calibrated thresholds (flux/clock are adaptive and don't care).
        # Rolling peak: instant attack, ~16 s half-life decay.
        self._live_peak = 1e-3

        # ── Beat engine selection (spectral-flux vs trained BeatNet) ─────
        # The model (if present) ALWAYS runs in shadow mode so the dashboard
        # can A/B its kick_prob/hat_prob against the flux detectors; the
        # BEAT_ENGINE flag only decides which engine drives is_kick/is_hat.
        # Any load failure (torch missing, model absent) logs and leaves the
        # always-available spectral-flux triad in charge.
        self.beat_engine = getattr(cfg, "BEAT_ENGINE", "spectralflux")
        self._beatnet = None
        try:
            from pathlib import Path as _Path
            if listener is None and _Path(cfg.NN_MODEL_PATH).exists():
                from beatnet.infer import RealTimeBeatNet
                self._beatnet = RealTimeBeatNet(
                    cfg.NN_MODEL_PATH,
                    kick_threshold=cfg.NN_KICK_THRESHOLD,
                    hat_threshold=cfg.NN_HAT_THRESHOLD,
                    kick_refractory_s=cfg.NN_KICK_REFRACTORY_S,
                    hat_refractory_s=cfg.NN_HAT_REFRACTORY_S,
                    drop_threshold=getattr(cfg, "NN_DROP_THRESHOLD", None),
                    drop_refractory_s=getattr(cfg, "NN_DROP_REFRACTORY_S", 8.0),
                )
                log.info("BeatNet loaded (%s), context %d frames — %s",
                         cfg.NN_MODEL_PATH, self._beatnet.context,
                         "DRIVING is_kick/is_hat" if self.beat_engine == "nn"
                         else "shadow mode (A/B only)")
        except Exception as e:
            log.error("BeatNet load failed (%s) — shadow mode unavailable.", e)
            self._beatnet = None
        if self._beatnet is None and self.beat_engine == "nn":
            if self._listener is None:
                log.warning("BEAT_ENGINE='nn' but no model loaded — using spectral flux.")
            self.beat_engine = "spectralflux"
        log.info("Beat engine: %s | BeatClock frame rate %.1f Hz",
                 self.beat_engine, frame_rate)

        log.info(
            "Onset: kick %d-%d Hz (bins %d-%d), snare %d-%d Hz (bins %d-%d), "
            "hat %d-%d Hz (bins %d-%d), history %d frames",
            int(cfg.KICK_FREQ_LO), int(cfg.KICK_FREQ_HI),
            self._kick_onset.bin_lo, self._kick_onset.bin_hi,
            int(cfg.SNARE_FREQ_LO), int(cfg.SNARE_FREQ_HI),
            self._snare_onset.bin_lo, self._snare_onset.bin_hi,
            int(cfg.HAT_FREQ_LO), int(cfg.HAT_FREQ_HI),
            self._hat_onset.bin_lo, self._hat_onset.bin_hi,
            history_frames,
        )

        self._sample_smth = 0.0
        self._agc_max = 1e-3
        self._band_history: deque = deque(maxlen=int(50 * cfg.AGC_HISTORY_SECONDS))

        self._bpm_history: deque = deque(maxlen=cfg.BPM_MEDIAN_WINDOW)
        self._smoothed_bpm = 0.0
        self._last_beat_time = time.perf_counter()
        self._frame_counter = 0

        # Carry-over buffer so we can run an FFT_CHUNK-wide FFT even though
        # we get HOP_SIZE chunks. Saves the most recent FFT_CHUNK samples.
        self._fft_buf = np.zeros(cfg.FFT_CHUNK, dtype=np.float32)
        # Hann window matched to FFT_CHUNK.
        self._window = np.hanning(cfg.FFT_CHUNK).astype(np.float32)

        # Updated by AudioCapture when the device or source changes
        # (USB hot-plug or set_source toggle).
        self.device_name: str = ""
        self.audio_source: str = cfg.AUDIO_SOURCE

        # Tap-tempo state. Pending taps are pushed from any thread (WS
        # handler) via register_tap(); the analyzer thread consumes them on
        # its next hop and folds them into is_beat / BPM.
        self._tap_lock = threading.Lock()
        self._pending_taps: list[float] = []
        self._tap_history: deque = deque(maxlen=8)
        self._tap_bpm_value: float = 0.0
        # Reflects whether the most recent BPM was tap-derived; written each hop.
        self.bpm_source: str = "audio"

        # Manual performance pads (jam mode). The WS handler pushes pad hits
        # from any thread; the analyzer latches a per-pad timestamp each hop
        # so the 20 fps effect loop can detect new hits without missing them.
        self._pad_lock = threading.Lock()
        self._pending_pads: list[int] = []
        self._pad_last_t = np.zeros(cfg.NUM_PADS, dtype=np.float64)

        # Fast amplitude pulse follower (stutter/rumble mode). Runs at the
        # analyzer's 86 fps on the per-hop RMS so it can catch rapid gating
        # the 20 fps effect loop never sees; latches last_pulse_t + level.
        self._pulse = PulseFollower(frame_rate)

        # ── Wub follower (TEAM S3, SONGBRAIN 3) ──────────────────────────
        # 40-120 Hz envelope + LFO-rate estimate, computed here because the
        # spectrum already exists per hop — two slice-sums and an EMA, no new
        # FFT. `wub` is the envelope against its own rolling peak (instant
        # attack, slow decay) with ~30 ms smoothing so a 1-4 Hz dubstep wobble
        # survives; the rate estimate counts mean-crossings over a 2 s ring,
        # refreshed every 16 hops (~186 ms). Published on AudioState; the
        # Director passes `wub` through to frame.wub for the surfaces.
        bin_res = cfg.SAMPLE_RATE / cfg.FFT_CHUNK
        self._wub_lo = max(1, int(round(
            float(getattr(cfg, "WUB_FREQ_LO", 40.0)) / bin_res)))
        self._wub_hi = max(self._wub_lo + 1, int(round(
            float(getattr(cfg, "WUB_FREQ_HI", 120.0)) / bin_res)) + 1)
        self._wub_peak = 1e-3
        self._wub_env = 0.0
        self._wub_rate = 0.0
        self._wub_hist: deque = deque(maxlen=max(16, int(2.0 * frame_rate)))
        self._wub_rate_n = 0

        # ── Audio taps (TEAM S3): lightweight subscribers to the capture ──
        # Each tap is a bounded queue; the hop path does ONE put_nowait per
        # tap and drops on overflow — a stalled consumer (SongLock doing a
        # 42 ms search) can never back-pressure the 86 Hz analyzer.
        self._audio_taps: list = []

        # Manual drop ("D" button): a pending flag folded into is_drop on the
        # next hop so the dashboard + drop-aware effects react coherently.
        self._manual_drop = False

    def stop(self) -> None:
        self._stop.set()

    def register_manual_drop(self) -> None:
        """Force a drop right now (manual 'D' trigger). Thread-safe enough —
        a single bool set is atomic in CPython; consumed on the next hop."""
        self._manual_drop = True

    def run(self) -> None:
        log.info("AudioAnalyzer thread started.")
        while not self._stop.is_set():
            try:
                chunk = self.in_queue.get(
                    timeout=0.5 if self._listener is None else 0.05)
            except queue.Empty:
                if self._listener is None:
                    continue
                chunk = None
            try:
                if chunk is not None:
                    self._process(chunk)
                if self._listener is not None and self.in_queue.empty():
                    for _ in range(self._listener.silence_due(time.perf_counter(), chunk is not None)):
                        self._process(np.zeros(cfg.HOP_SIZE, np.float32))
            except Exception as e:
                log.exception("Analyzer error: %s", e)
        log.info("AudioAnalyzer thread exiting.")

    # ── Audio tap API (TEAM S3; called once at wiring time) ──────────────
    def add_audio_tap(self, q: "queue.Queue") -> None:
        """Subscribe a bounded queue to the raw capture chunks. The hop path
        only ever put_nowait()s into it (overflow = drop), so a slow consumer
        costs audio history, never analyzer latency. SongLock feeds on this."""
        self._audio_taps.append(q)

    # ── Tap-tempo API (thread-safe; called from WS handler) ──────────────
    def register_tap(self) -> None:
        """Record a manual beat tap. Folded into is_beat on the next hop."""
        now = time.perf_counter()
        with self._tap_lock:
            self._pending_taps.append(now)
        if self._listener is not None:
            self._listener.tap(now)

    def _consume_taps(self) -> bool:
        with self._tap_lock:
            if not self._pending_taps:
                return False
            self._tap_history.extend(self._pending_taps)
            self._pending_taps.clear()
        return True

    # ── Performance pads (thread-safe; called from WS handler) ───────────
    def register_pad(self, pad_id: int) -> None:
        """Record a manual pad hit (jam mode). Latched on the next hop."""
        if 0 <= pad_id < cfg.NUM_PADS:
            with self._pad_lock:
                self._pending_pads.append(pad_id)

    def _consume_pads(self, now: float) -> None:
        with self._pad_lock:
            pending = self._pending_pads
            self._pending_pads = []
        for pid in pending:
            self._pad_last_t[pid] = now

    def _compute_tap_bpm(self, now: float) -> float:
        """Derive BPM from recent tap intervals; 0 if fewer than 2 recent taps."""
        # Snapshot under lock so the deque isn't mutated mid-iteration.
        with self._tap_lock:
            taps = list(self._tap_history)
        if len(taps) < 2:
            return 0.0
        # Only consider taps in the last 4 s — older taps are stale (user
        # stopped tapping or changed tempo).
        recent = [t for t in taps if now - t < 4.0]
        if len(recent) < 2:
            return 0.0
        intervals = np.diff(recent)
        median_interval = float(np.median(intervals))
        if not (0.15 <= median_interval <= 2.0):   # 30–400 BPM sanity bounds
            return 0.0
        return 60.0 / median_interval

    def _process(self, chunk: np.ndarray) -> None:
        now = time.perf_counter()
        if not np.abs(chunk).max(initial=0.0) < 4.0:      # broken samples (also NaN) would stick in every filter
            chunk = np.clip(np.nan_to_num(chunk, nan=0.0, posinf=0.0, neginf=0.0), -4.0, 4.0)

        # ── Audio taps (SongLock et al) — one put_nowait each, never work ──
        for q in self._audio_taps:
            try:
                q.put_nowait(chunk)
            except queue.Full:
                pass                      # the consumer's loss, not ours

        # ── Manual pads + fast pulse follower (per-hop time resolution) ──
        self._consume_pads(now)
        hop_rms = float(np.sqrt(np.mean(chunk ** 2))) if chunk.size else 0.0
        self._pulse.update(hop_rms, now)   # latches last_pulse_t / last_level
        pulse_rate = self._pulse.rate(now)

        # Shift FFT buffer and append newest chunk.
        n = chunk.shape[0]
        if n >= cfg.FFT_CHUNK:
            self._fft_buf = chunk[-cfg.FFT_CHUNK:].copy()
        else:
            self._fft_buf = np.roll(self._fft_buf, -n)
            self._fft_buf[-n:] = chunk

        # ── aubio BPM + beat tracker ─────────────────────────────────────
        hop_chunk = chunk[: cfg.HOP_SIZE]
        is_aubio_beat = False
        confidence = 0.0
        raw_bpm = 0.0
        if self._tempo is not None:
            beat = self._tempo(hop_chunk)
            is_aubio_beat = bool(beat[0])
            confidence = float(self._tempo.get_confidence())
            raw_bpm = float(self._tempo.get_bpm())

        # ── FFT + log-magnitude spectrum (shared input to onset detectors) ─
        windowed = self._fft_buf * self._window
        spectrum = np.abs(np.fft.rfft(windowed, n=cfg.FFT_CHUNK))
        # log1p compresses the dynamic range so attacks are visible above
        # baseline at any input level — and unlike AGC, the compression is
        # per-sample (no history), so it can't drift over time and mask
        # the next hit. This is the single biggest fix vs. the old
        # post-AGC scheme.
        log_spectrum = np.log1p(spectrum).astype(np.float32)

        # ── Wub follower (TEAM S3): 40-120 Hz envelope + LFO rate ────────
        raw_wub = float(np.sum(spectrum[self._wub_lo:self._wub_hi]))
        self._wub_peak = max(self._wub_peak * 0.999, 1e-3)   # ~8 s half-life
        if raw_wub > self._wub_peak:
            self._wub_peak = raw_wub                          # instant attack
        inst = min(1.0, raw_wub / self._wub_peak)
        self._wub_env += 0.3 * (inst - self._wub_env)         # ~30 ms EMA
        self._wub_hist.append(self._wub_env)
        self._wub_rate_n += 1
        if self._wub_rate_n >= 16:                            # every ~186 ms
            self._wub_rate_n = 0
            h = np.asarray(self._wub_hist, dtype=np.float32)
            if h.size >= 32 and float(np.std(h)) > 0.05:
                c = h - float(np.mean(h))
                crossings = int(np.count_nonzero(np.signbit(c[:-1]) != np.signbit(c[1:])))
                window_s = h.size * cfg.HOP_SIZE / cfg.SAMPLE_RATE
                self._wub_rate = float(np.clip(crossings / (2.0 * window_s),
                                               0.0, 8.0))
            else:
                self._wub_rate = 0.0

        # ── Kick / snare / hat onsets ────────────────────────────────────
        # The flux detectors always run (they feed the BeatClock envelope and
        # the A/B dashboard); the BeatNet — when loaded — always runs in
        # shadow (kick_prob/hat_prob). BEAT_ENGINE picks which one drives
        # is_kick / is_hat. Snare is flux-only (not a trained class).
        is_snare = self._snare_onset.update(log_spectrum, now)
        flux_kick = self._kick_onset.update(log_spectrum, now)
        flux_hat = self._hat_onset.update(log_spectrum, now)
        kick_prob = hat_prob = drop_prob = 0.0
        nn_drop = False
        if self._beatnet is not None:
            # Scale the spectrum so the NN sees training-level audio (peak
            # ~0.9) regardless of Windows volume. Linear spectrum scaling is
            # exactly equivalent to scaling the waveform.
            m = float(np.max(np.abs(chunk))) if chunk.size else 0.0
            if m > self._live_peak:
                self._live_peak = m
            else:
                self._live_peak = max(self._live_peak * 0.9995, 1e-4)
            nn_gain = float(np.clip(0.9 / self._live_peak, 0.05, 40.0))
            res = self._beatnet.update(spectrum * nn_gain, now)
            kick_prob, hat_prob = res.kick_prob, res.hat_prob
            drop_prob, nn_drop = res.drop_prob, res.is_drop
            if self.beat_engine == "nn":
                is_kick, is_hat = res.is_kick, res.is_hat
            else:
                is_kick, is_hat = flux_kick, flux_hat
        else:
            is_kick, is_hat = flux_kick, flux_hat
        is_energy_beat = is_kick or is_snare or is_hat   # any onset this frame
        is_peak = is_energy_beat   # `sample_peak` = any transient this frame

        # ── BeatClock: feed envelope + onsets ────────────────────────────
        # Tempo comes from autocorrelating this kick-weighted flux envelope;
        # phase is pulled by real onsets. Hats are not fed — 8th/16th-note
        # rolls would bias the phase off the quarter-note.
        env = self._kick_onset.last_flux + 0.5 * self._snare_onset.last_flux
        self._clock.feed_frame(env, now)
        if is_kick:
            self._clock.on_onset(now, 1.0)
        elif is_snare:
            self._clock.on_onset(now, 0.5)

        # ── Tap fold-in ─────────────────────────────────────────────────
        # Taps bypass refractory entirely — user intent always wins. A run
        # of taps also forces the clock's tempo + phase outright.
        is_tap_beat = self._consume_taps()
        tap_bpm = self._compute_tap_bpm(now)
        if is_tap_beat:
            if tap_bpm > 0:
                self._clock.force_tempo(tap_bpm, now)
            else:
                self._clock.on_onset(now, 1.0)

        # ── Real (non-predicted) musical beat ────────────────────────────
        # Hats are deliberately NOT included — they're typically 8th/16th
        # notes and would over-trigger beat-locked visuals like cascade.
        # aubio is no longer a beat source: it's a BPM cross-check only.
        is_real_beat = is_kick or is_snare or is_tap_beat
        if is_real_beat:
            self._last_beat_time = now

        # ── Grid-fill: the clock covers beat slots no onset claimed ─────
        # This is what keeps beat-locked effects pulsing through breakdowns.
        is_predicted_beat = self._clock.maybe_grid_beat(now)
        if is_predicted_beat:
            self._last_beat_time = now
        is_beat = is_real_beat or is_predicted_beat

        # Bar position: kicks vote for the downbeat slot.
        if is_beat:
            self._structure.on_beat(is_kick)

        # ── BPM: tap > clock > aubio fallback ────────────────────────────
        grid_conf = self._clock.confidence
        # aubio cross-check, median-smoothed with octave correction (shown
        # on the dashboard next to the clock; also the fallback source).
        if raw_bpm > 0 and confidence >= cfg.BPM_CONFIDENCE_THRESHOLD:
            candidate = raw_bpm
            if confidence >= cfg.BPM_DOUBLE_CONFIDENCE:
                if candidate < cfg.BPM_DOUBLING_THRESHOLD:
                    candidate *= 2.0
                elif candidate > cfg.BPM_HALVING_THRESHOLD:
                    candidate *= 0.5
            self._bpm_history.append(candidate)
        aubio_bpm = float(np.median(self._bpm_history)) if self._bpm_history else 0.0

        if tap_bpm > 0:
            bpm = tap_bpm
            bpm_source = "tap"
        elif self._clock.bpm > 0 and grid_conf >= cfg.BEATCLOCK_MIN_CONFIDENCE:
            bpm = self._clock.bpm
            bpm_source = "clock"
        elif aubio_bpm > 0:
            bpm = aubio_bpm
            bpm_source = "audio"
        else:
            bpm = self._smoothed_bpm
            bpm_source = "audio"
        if bpm > 0:
            self._smoothed_bpm = bpm
        self.bpm_source = bpm_source

        # ── 16-band aggregation (for display / WLED V2 packets) ─────────
        freqs = np.fft.rfftfreq(cfg.FFT_CHUNK, d=1.0 / cfg.SAMPLE_RATE)
        raw_bands = np.zeros(cfg.FFT_BANDS, dtype=np.float32)
        for i in range(cfg.FFT_BANDS):
            lo, hi = BAND_EDGES[i], BAND_EDGES[i + 1]
            mask = (freqs >= lo) & (freqs < hi)
            if mask.any():
                raw_bands[i] = float(np.mean(spectrum[mask]))

        # ── AGC normalization (visuals only — onset detection bypasses it) ─
        current_max = float(np.max(raw_bands)) if raw_bands.size else 0.0
        self._band_history.append(current_max)
        if cfg.AGC_ENABLED:
            # Rolling max with decay/attack envelope.
            self._agc_max *= cfg.AGC_DECAY
            if current_max > self._agc_max:
                self._agc_max += (current_max - self._agc_max) * cfg.AGC_ATTACK
            scale_ref = max(self._agc_max, cfg.AGC_FLOOR)
        else:
            scale_ref = max(np.max(list(self._band_history) + [1e-3]), cfg.AGC_FLOOR)

        norm_bands = np.clip(raw_bands / scale_ref * cfg.AGC_TARGET * 2.0, 0, 255)
        fft_bands_u8 = norm_bands.astype(np.uint8)

        # ── Beat phase 0..1 within current beat ─────────────────────────
        # Clock-driven when the grid is locked (the clock's confidence
        # decays in silence, so visuals naturally freeze); falls back to
        # since-last-beat estimation when there's no grid lock.
        if grid_conf >= cfg.BEATCLOCK_MIN_CONFIDENCE:
            beat_phase = self._clock.beat_phase(now)
            next_beat_eta = self._clock.next_beat_eta(now)
        else:
            beat_phase = 0.0
            next_beat_eta = -1.0
            if bpm > 0:
                beat_period = 60.0 / bpm
                since_beat = now - self._last_beat_time
                if since_beat < beat_period * 4:
                    beat_phase = (since_beat / beat_period) % 1.0

        # ── Volume metrics ────────────────────────────────────────────────
        rms = float(np.sqrt(np.mean(self._fft_buf ** 2)))
        sample_raw = float(np.clip(rms * 4.0 / scale_ref * cfg.AGC_TARGET * 8.0, 0, 255))
        # EMA smooth.
        a = 0.2
        self._sample_smth = a * sample_raw + (1 - a) * self._sample_smth

        # ── Structure: build / drop / breakdown over raw band trends ─────
        # Raw (pre-AGC) sums — AGC flattens exactly the trends this needs.
        raw_low = float(np.sum(raw_bands[0:3]))
        raw_high = float(np.sum(raw_bands[10:16]))
        heur_drop = self._structure.update(raw_low, raw_high, rms,
                                           is_energy_beat, is_kick,
                                           self._frame_dt)
        # ── One drop bus, one owner ───────────────────────────────────────
        # The trained head fires only when NN_DROP_THRESHOLD is set (None =
        # probe-only: probability on the dashboard, no firing). While it is
        # armed it OWNS the bus and the heuristic's own slam is not published:
        # the plan measured the union and it is strictly worse than the head
        # alone (0.31 vs 0.11 FP/min held out) because the two detectors are
        # correlated, not independent evidence. The tracker still runs every
        # frame — section / build_intensity / bar position are unaffected.
        # Manual "D" trigger always forces a drop, past every gate.
        low_db = 10.0 * math.log10(max(raw_low, 0.0) + 1e-9)
        # `BeatNet._peak` fires on the PREVIOUS frame once it can be seen to
        # have been a local maximum, so the probability that actually crossed
        # the threshold is last frame's, not this one's. Grading ceremony on
        # `drop_prob` here would systematically UNDER-state the head's
        # confidence (this frame is by construction <= the peak) and demote
        # full-arc drops to soft ones.
        prev_drop_prob, self._prev_drop_prob = self._prev_drop_prob, drop_prob
        nn_drop, nn_conf = self._nn_attack.update(low_db, nn_drop,
                                                 prev_drop_prob)
        head_armed = (self._beatnet is not None
                      and getattr(self._beatnet, "has_drop", False)
                      and getattr(cfg, "NN_DROP_THRESHOLD", None) is not None)
        if head_armed:
            heur_drop = False
        manual_drop = self._manual_drop
        self._manual_drop = False
        is_drop = heur_drop or nn_drop or manual_drop
        if is_drop:
            # Timestamp latch: is_drop lives for one 11.6 ms analyzer frame,
            # which 20 fps effect/WS consumers can miss — they react to the
            # age of last_drop_t instead. The confidence rides alongside it:
            # > 0 means "the trained head fired this and this is how sure it
            # was", which is what the Director grades ceremony on. A heuristic
            # or manual drop publishes 0.0 — no NN opinion, full drop path.
            self._last_drop_t = now
            self._last_drop_conf = (float(nn_conf) if (nn_drop and not
                                    manual_drop and nn_conf is not None)
                                    else 0.0)
            self._drop_conf_until = (now + DROP_CONF_WINDOW_S
                                     if self._last_drop_conf > 0.0 else 0.0)
            log.info("STRUCTURE: drop detected (section=%s, bpm=%.0f, "
                     "src=%s, conf=%.3f)", self._structure.section, bpm,
                     "manual" if manual_drop else ("nn" if nn_drop else "heur"),
                     self._last_drop_conf)
        elif now < self._drop_conf_until:
            # The head's confidence RIPENS. At the fire instant the probability
            # has only just crossed the threshold (measured: it never reaches
            # 0.995 there), and the band that earns a sustained arc is defined
            # on the peak the run reaches — held out, peak-in-1 s splits the
            # fires into P 0.63 below 0.995 and P 0.81 at or above it, while the
            # firing frame's own value splits nothing. So the confidence keeps
            # climbing for DROP_CONF_WINDOW_S and the Director upgrades a SOFT
            # impact to the full path if it clears the bar while the burst is
            # still speaking. Downgrades never happen — it is a running max.
            self._last_drop_conf = max(self._last_drop_conf, float(drop_prob))

        # ── Spectrum extras ───────────────────────────────────────────────
        fft_magnitude = float(np.sum(raw_bands))
        if spectrum.size:
            peak_idx = int(np.argmax(spectrum))
            fft_major_peak = float(freqs[peak_idx])
        else:
            fft_major_peak = 0.0

        # Melody peak: strongest bin in the lead/vocal range. The full-
        # spectrum peak above almost always locks onto the bass fundamental;
        # this one follows the actual melodic line.
        bin_res = cfg.SAMPLE_RATE / cfg.FFT_CHUNK
        mlo, mhi = int(180 / bin_res), int(4500 / bin_res)
        if spectrum.size > mhi:
            seg = spectrum[mlo:mhi]
            mi = int(np.argmax(seg))
            melody_freq = float((mlo + mi) * bin_res)
            melody_mag = float(seg[mi])
        else:
            melody_freq = melody_mag = 0.0

        # ── Energy buckets ────────────────────────────────────────────────
        energy_low = float(np.mean(fft_bands_u8[0:3]))
        energy_mid = float(np.mean(fft_bands_u8[4:10]))
        energy_high = float(np.mean(fft_bands_u8[10:16]))

        self._frame_counter = (self._frame_counter + 1) & 0xFF

        new_state = AudioState(
            sample_raw=sample_raw,
            sample_smth=self._sample_smth,
            sample_peak=is_peak,
            fft_bands=fft_bands_u8,
            fft_magnitude=fft_magnitude,
            fft_major_peak=fft_major_peak,
            melody_freq=melody_freq,
            melody_mag=melody_mag,
            is_beat=is_beat,
            is_aubio_beat=is_aubio_beat,
            is_kick=is_kick,
            is_snare=is_snare,
            is_hat=is_hat,
            is_energy_beat=is_energy_beat,
            is_tap_beat=is_tap_beat,
            is_predicted_beat=is_predicted_beat,
            beat_phase=beat_phase,
            bpm=bpm,
            confidence=confidence,
            bpm_source=bpm_source,
            grid_confidence=grid_conf,
            next_beat_eta_s=next_beat_eta,
            aubio_bpm=aubio_bpm,
            section=self._structure.section,
            build_intensity=self._structure.build_intensity,
            is_drop=is_drop,
            last_drop_t=self._last_drop_t,
            last_drop_conf=self._last_drop_conf,
            beat_in_bar=self._structure.beat_in_bar,
            bar_phase=self._structure.bar_phase(beat_phase),
            kick_prob=kick_prob,
            hat_prob=hat_prob,
            drop_prob=drop_prob,
            last_pulse_t=self._pulse.last_pulse_t,
            pulse_level=self._pulse.last_level,
            pulse_rate=pulse_rate,
            wub=self._wub_env,
            wub_rate_hz=self._wub_rate,
            pad_last_t=self._pad_last_t.copy(),
            energy_low=energy_low,
            energy_mid=energy_mid,
            energy_high=energy_high,
            frame_counter=self._frame_counter,
            device_name=self.device_name,
            audio_source=self.audio_source,
        )
        if self._bridge is not None:
            self._bridge.fill(new_state, chunk, now, raw_bands, manual_drop)
        self.shared.replace(new_state)


# ──────────────────────────────────────────────────────────────────────
# UDP sender (50 fps WLED V2 packets, unicast)
# ──────────────────────────────────────────────────────────────────────
class UDPSender(threading.Thread):
    def __init__(self, shared: SharedState) -> None:
        super().__init__(daemon=True, name="UDPSender")
        self.shared = shared
        self._stop = threading.Event()
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        # Best-effort low latency; ignored on most OSes.
        try:
            self._sock.setsockopt(socket.IPPROTO_IP, socket.IP_TOS, 0xB8)
        except OSError:
            pass
        # When a Python effect is streaming pixels, WLED is in realtime
        # override and ignores these V2 audio-sync packets — so sending them
        # is pure RX-buffer contention that knocks out tail pixel packets.
        # Set by main() so we can pause V2 except in wled_builtin mode.
        self.runner: Optional["EffectRunner"] = None

    def stop(self) -> None:
        self._stop.set()

    def _v2_useful(self) -> bool:
        """V2 packets only drive output in wled_builtin mode (no Python effect)."""
        if self.runner is None:
            return True
        return self.runner.current_name() == "wled_builtin"

    def run(self) -> None:
        target = (cfg.WLED_IP, cfg.WLED_UDP_PORT)
        period = 1.0 / cfg.TARGET_FPS
        next_t = time.perf_counter()
        log.info("UDP sender → %s at %d fps", target, cfg.TARGET_FPS)
        sent = 0
        last_report = time.perf_counter()
        while not self._stop.is_set():
            now = time.perf_counter()
            if now < next_t:
                time.sleep(max(0.0, next_t - now))
            next_t += period
            # If we fell behind, snap forward.
            if time.perf_counter() - next_t > period * 4:
                next_t = time.perf_counter() + period

            if not self._v2_useful():
                continue          # Python effect active — don't contend for RX
            state = self.shared.snapshot()
            try:
                pkt = build_v2_packet(state)
                self._sock.sendto(pkt, target)
                sent += 1
            except OSError as e:
                log.warning("UDP send failed: %s", e)

            if time.perf_counter() - last_report > 10.0:
                log.debug("UDP packets sent in last 10s: %d", sent)
                sent = 0
                last_report = time.perf_counter()
        log.info("UDP sender exiting.")


# ──────────────────────────────────────────────────────────────────────
# WLED HTTP JSON controller
# ──────────────────────────────────────────────────────────────────────
class WLEDController:
    """
    Wraps the WLED JSON API. Maintains a small worker thread + bounded queue
    so effects can fire-and-forget without blocking the audio loop.
    """

    # DNRGB protocol: 1 header byte (4), 1 timeout byte, 2-byte start index,
    # then RGB triplets. Standard MTU caps us at 489 LEDs/packet.
    _DNRGB_MAX_LEDS = 489

    def __init__(self, ip: Optional[str] = None,
                 num_strips: Optional[int] = None,
                 label: str = "main") -> None:
        # Defaults target the main ceiling rig; pass ip/num_strips to drive a
        # second device (e.g. the booth triangle) from its own instance.
        self._ip = ip or cfg.WLED_IP
        self._num_strips = cfg.NUM_STRIPS if num_strips is None else int(num_strips)
        self._label = label
        self.base = f"http://{self._ip}:{cfg.WLED_HTTP_PORT}/json"
        self._session = requests.Session()
        # Maxsize=1 keeps only the freshest pixel buffer; older ones drop.
        self._queue: "queue.Queue[dict]" = queue.Queue(maxsize=2)
        self._stop = threading.Event()
        self._thread = threading.Thread(
            target=self._worker, daemon=True, name="WLEDController",
        )
        # Dedicated UDP socket for realtime pixel streaming (DNRGB on :21324).
        self._rt_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            self._rt_sock.setsockopt(socket.IPPROTO_IP, socket.IP_TOS, 0xB8)
        except OSError:
            pass
        self._rt_target = (self._ip, cfg.WLED_REALTIME_UDP_PORT)
        self._rt_timeout = max(1, min(255, int(cfg.REALTIME_TIMEOUT_S)))
        self._protocol = getattr(cfg, "OUTPUT_PROTOCOL", "dnrgb").lower()
        self._ddp_target = (self._ip, getattr(cfg, "DDP_PORT", 4048))
        self._ddp_seq = 0
        self._pkt_gap = max(0.0, float(getattr(cfg, "REALTIME_PACKET_GAP_S", 0.0)))
        # DDP paces separately, and by default not at all. REALTIME_PACKET_GAP_S
        # was added to stop DNRGB partial-frame tearing; DDP's PUSH flag already
        # gives frame atomicity, so under DDP the gap bought nothing and cost
        # 9.44 ms (ceiling) + 6.51 ms (triangle) of time.sleep INSIDE the render
        # thread on every frame — 78% of a 20 ms budget (R1). Hard-capped at
        # 0.5 ms: if tail-strip loss ever reappears, that is the whole allowance,
        # because anything larger belongs in a sender thread.
        self._ddp_gap = max(0.0, min(0.0005,
                                     float(getattr(cfg, "DDP_PACKET_GAP_S", 0.0))))
        # Show-wide output gain, refreshed each frame by the EffectRunner from
        # the Director's ShowFrame. It is applied HERE, not inside the effects,
        # because every effect calls set_pixels itself — this is the single
        # point every pixel path (effects, the berserk overlay, the triangle)
        # passes through, so neither the grand master nor a panic blackout can
        # be bypassed by an effect that forgot about them.
        self._master = 1.0
        self._blackout = False
        log.info("WLED[%s] %s realtime pixel transport: %s (packet gap %.2f ms)",
                 self._label, self._ip, self._protocol.upper(),
                 (self._ddp_gap if self._protocol == "ddp" else self._pkt_gap) * 1000)
        # Reachability is updated by the worker (on POST success/fail) and by
        # a small background probe thread; the public reachable() is non-blocking.
        self._reachable = False
        self._reach_thread = threading.Thread(
            target=self._reach_loop, daemon=True, name="WLEDReachProbe",
        )
        self._thread.start()
        self._reach_thread.start()

    def stop(self) -> None:
        self._stop.set()
        try:
            self._rt_sock.close()
        except OSError:
            pass

    @classmethod
    def _equal_chunk(cls, total: int, target_packets: int) -> int:
        """Pick a chunk size so the strand splits into N equal-sized packets.

        Avoids a small trailing packet (e.g. 489/489/489/133) — the runt
        rides behind a burst of full-sized packets and is the most likely
        to be dropped on a congested ESP32 RX buffer, leaving the *tail*
        strip stuck on stale pixels.
        """
        n = max(1, target_packets)
        # Bump n until each packet fits the DNRGB protocol limit.
        while -(-total // n) > cls._DNRGB_MAX_LEDS:
            n += 1
        return -(-total // n)   # ceil(total / n)

    # ── Public API ────────────────────────────────────────────────────
    def set_output_gain(self, master: float = 1.0, blackout: bool = False) -> None:
        """Grand master + panic blackout for everything this controller sends.
        Called once per frame by the EffectRunner; a bad value fails LOUD-safe
        (full brightness) rather than dark, since silence on this path would be
        indistinguishable from a crashed renderer."""
        try:
            m = float(master)
        except (TypeError, ValueError):
            m = 1.0
        self._master = 0.0 if m < 0.0 else 1.0 if m > 1.0 else m
        self._blackout = bool(blackout)

    def set_pixels(self, pixels: np.ndarray) -> None:
        """
        pixels: shape (NUM_STRIPS, LEDS_PER_STRIP, 3), uint8.
        Streams via WLED's DNRGB UDP realtime protocol. Strips are assumed
        wired in sequence (strip 0 → LEDs 0..LEDS_PER_STRIP-1, etc.) per the
        README's "wired in sequence" layout — that matches the segment config.

        Packets are equal-sized so no runt packet rides behind a burst of
        full-sized ones (the runt was the most-likely-dropped → tail strip
        stale). At this LED count the bottleneck is WS2812 render time on
        the ESP32 (~48 ms for 1600 LEDs), not network throughput — so we
        rely on EFFECT_HTTP_FPS being capped to ~25 fps instead of trying
        to pace at the packet level.
        """
        flat = np.ascontiguousarray(pixels, dtype=np.uint8).reshape(-1, 3)
        # Grand master / blackout, applied to the finished frame right before
        # it goes on the wire (see set_output_gain).
        if self._blackout:
            flat = np.zeros_like(flat)
        elif self._master < 0.999:
            flat = (flat * self._master).astype(np.uint8)
        if self._protocol == "ddp":
            self._send_ddp(flat)
            return
        total = flat.shape[0]
        chunk = self._equal_chunk(total, cfg.DNRGB_TARGET_PACKETS)
        starts = list(range(0, total, chunk))
        try:
            for i, start in enumerate(starts):
                end = min(start + chunk, total)
                # >BBH = big-endian: protocol byte, timeout, start index (uint16)
                header = struct.pack(">BBH", 4, self._rt_timeout, start)
                self._rt_sock.sendto(header + flat[start:end].tobytes(),
                                     self._rt_target)
                # Pace the burst so the ESP32 RX buffer doesn't drop tail packets.
                if self._pkt_gap and i < len(starts) - 1:
                    time.sleep(self._pkt_gap)
        except OSError as e:
            log.debug("DNRGB send failed: %s", e)
            self._reachable = False

    # DDP: 10-byte header + RGB data. ~1440 data bytes/packet (480 LEDs) is the
    # conventional MTU-safe cap. The PUSH flag (0x01) is set only on the final
    # packet of a frame so WLED renders the whole frame once.
    _DDP_MAX_LEDS = 480

    def _send_ddp(self, flat: np.ndarray) -> None:
        data = flat.tobytes()
        total = len(data)                      # bytes
        chunk = self._DDP_MAX_LEDS * 3
        self._ddp_seq = (self._ddp_seq % 15) + 1   # 1..15 (0 = "not used")
        offsets = list(range(0, total, chunk))
        try:
            for i, offset in enumerate(offsets):
                end = min(offset + chunk, total)
                last = end >= total
                flags = 0x40 | (0x01 if last else 0x00)   # VER1 | PUSH-on-last
                # >BBBBIH: flags, seq, datatype(RGB888=0x01), dest-id(1),
                #          byte offset (uint32), byte length (uint16)
                header = struct.pack(">BBBBIH", flags, self._ddp_seq, 0x01, 1,
                                     offset, end - offset)
                self._rt_sock.sendto(header + data[offset:end], self._ddp_target)
                # Back-to-back by default: PUSH-on-last already makes the frame
                # atomic at the ESP32, so pacing here only delays it. See
                # _ddp_gap in __init__ (DDP_PACKET_GAP_S, capped at 0.5 ms).
                if self._ddp_gap and i < len(offsets) - 1:
                    time.sleep(self._ddp_gap)
        except OSError as e:
            log.debug("DDP send failed: %s", e)
            self._reachable = False

    def set_all_segments_solid(self, colors: list[tuple[int, int, int]]) -> None:
        """Set each segment to a flat color (much smaller payload than `i`)."""
        seg_list = [
            {"id": i, "fx": 0, "col": [[int(r), int(g), int(b)]], "tt": 0}
            for i, (r, g, b) in enumerate(colors)
        ]
        self._enqueue({"seg": seg_list})

    def set_power(self, on: bool) -> None:
        """Turn the whole device on/off via the JSON API. Persists after the
        realtime override times out (used to park the triangle when disabled)."""
        self._enqueue({"on": bool(on)})

    def select_wled_builtin(self, fx_id: int = 11) -> None:
        """Hand control back to WLED's own audio-reactive effect (UDP-driven)."""
        seg_list = [{"id": i, "fx": fx_id} for i in range(self._num_strips)]
        self._enqueue({"seg": seg_list})

    def reachable(self) -> bool:
        # Non-blocking — value is maintained by worker + reach probe threads.
        return self._reachable

    # ── Internal ──────────────────────────────────────────────────────
    def _enqueue(self, payload: dict) -> None:
        try:
            # Replace stale payload so we always send the newest frame.
            try:
                self._queue.get_nowait()
            except queue.Empty:
                pass
            self._queue.put_nowait(payload)
        except queue.Full:
            pass

    def _worker(self) -> None:
        while not self._stop.is_set():
            try:
                payload = self._queue.get(timeout=0.25)
            except queue.Empty:
                continue
            try:
                self._session.post(f"{self.base}/state", json=payload, timeout=0.5)
                self._reachable = True
            except requests.RequestException as e:
                log.debug("WLED HTTP error: %s", e)
                self._reachable = False

    def _reach_loop(self) -> None:
        # Probes /info every 5s so the dashboard "WLED" indicator stays fresh
        # even when no HTTP traffic flows (e.g., in wled_builtin mode).
        while not self._stop.is_set():
            try:
                r = self._session.get(f"{self.base}/info", timeout=1.0)
                self._reachable = (r.status_code == 200)
            except requests.RequestException:
                self._reachable = False
            # Sleep in small slices so stop() is responsive.
            for _ in range(50):
                if self._stop.is_set():
                    return
                time.sleep(0.1)


# ──────────────────────────────────────────────────────────────────────
# Effect runner thread
# ──────────────────────────────────────────────────────────────────────
class EffectRunner(threading.Thread):
    def __init__(self, shared: SharedState, wled: WLEDController,
                 triangle: Optional[object] = None,
                 director: Optional[object] = None) -> None:
        super().__init__(daemon=True, name="EffectRunner")
        self.shared = shared
        self.wled = wled
        # Show director (show/director.py). Optional: without one the LED side
        # runs exactly as it did before the show layer existed.
        self.director = director
        # Booth triangle (second WLED). Driven every frame alongside the main
        # effect from the same AudioState so its look stays coherent with the
        # ceiling regardless of which effect (or wled_builtin) is selected.
        # Runtime-toggleable from the dashboard (disable → park it dark).
        self._triangle = triangle
        self._triangle_enabled = triangle is not None
        # Operator dim for the triangle ALONE (dashboard slider beside the TRI
        # chip). Runtime-only, deliberately not persisted — see
        # cfg.TRIANGLE_DIM_DEFAULT. It is applied by multiplying the grand
        # master on the triangle's OWN controller (_apply_output_gain), so it
        # rides the one gate every triangle pixel already passes through and
        # touches no other surface.
        self._triangle_dim = self._clamp_dim(
            getattr(cfg, "TRIANGLE_DIM_DEFAULT", 1.0), 1.0)
        self._stop = threading.Event()
        self._current_name: Optional[str] = None
        self._current: Optional[object] = None
        self._lock = threading.Lock()
        # Predictive beat scheduling: the grid instant we last fired for, so
        # one beat is scheduled exactly once even across multiple frames.
        self._last_sched_target = -1.0
        # Manual-drop berserk overlay (the "D" button).
        from effects.berserk_drop import BerserkDrop
        self._berserk = BerserkDrop(wled, cfg)
        self._berserk_until = -1.0
        self._berserk_active = False
        # Pre-allocated all-black full-rig frame, used to force the ceiling
        # dark while a panic blackout is latched in wled_builtin mode (see
        # the blackout branch in run()).
        self._black_frame = np.zeros(
            (cfg.NUM_STRIPS, cfg.LEDS_PER_STRIP, 3), dtype=np.uint8)
        if self._triangle is not None:
            try:
                self._triangle.on_enter()
            except Exception as e:
                log.exception("Triangle on_enter failed: %s", e)
        self.set_effect(cfg.DEFAULT_EFFECT)

    def stop(self) -> None:
        self._stop.set()

    def _report_effect(self) -> None:
        """Tell the Director what is on the ceiling. Its one consumer is the
        ceremony gate: no gasp (a room-wide dark beat) may be scheduled while
        wled_builtin runs, because panic/grand-master cannot black that mode
        out (SONGBRAIN 3 / R4 risk)."""
        if self.director is not None:
            try:
                self.director.set_active_effect(self._current_name or "")
            except AttributeError:
                pass                      # an older Director: nothing to gate

    def set_effect(self, name: str) -> bool:
        ok = self._set_effect_locked(name)
        if ok:
            self._report_effect()
        return ok

    def _set_effect_locked(self, name: str) -> bool:
        with self._lock:
            if name == "wled_builtin":
                if self._current is not None:
                    try:
                        self._current.on_exit()
                    except Exception:
                        pass
                self._current = None
                self._current_name = "wled_builtin"
                self.wled.select_wled_builtin(11)   # 11 = GEQ
                log.info("Effect → wled_builtin (GEQ)")
                return True

            if name not in EFFECTS:
                log.warning("Unknown effect %r; available: %s",
                            name, list(EFFECTS.keys()))
                return False
            if self._current is not None:
                try:
                    self._current.on_exit()
                except Exception:
                    pass
            klass = EFFECTS[name]
            self._current = klass(self.wled, cfg)
            self._current_name = name
            try:
                self._current.on_enter()
            except Exception as e:
                log.exception("on_enter failed: %s", e)
            log.info("Effect → %s", name)
            return True

    def current_name(self) -> Optional[str]:
        return self._current_name

    # ── Booth triangle enable/disable (dashboard toggle) ─────────────────
    def triangle_available(self) -> bool:
        """True if a triangle device is configured (regardless of on/off)."""
        return self._triangle is not None

    def triangle_enabled(self) -> bool:
        """True if the triangle is configured AND currently being driven."""
        return self._triangle is not None and self._triangle_enabled

    @staticmethod
    def _clamp_dim(v, fallback: float) -> float:
        """A 0..1 dim, or `fallback` if the value is not a usable number.

        Fails LOUD-safe for the same reason set_output_gain does: a surface
        that went silent because someone sent it "0.8 " is indistinguishable
        from a crashed renderer, so a bad command is a no-op, never a dim.
        """
        try:
            f = float(v)
        except (TypeError, ValueError):
            log.warning("Bad triangle dim %r - holding %.2f", v, fallback)
            return fallback
        if f != f:                       # NaN
            log.warning("Bad triangle dim %r - holding %.2f", v, fallback)
            return fallback
        return 0.0 if f < 0.0 else 1.0 if f > 1.0 else f

    def triangle_dim(self) -> float:
        """The operator's triangle dim, 0..1 (1.0 = no attenuation)."""
        return self._triangle_dim

    def set_triangle_dim(self, v) -> Optional[float]:
        """Set the operator dim for the booth triangle. Returns the clamped
        value, or None if no triangle is configured (same contract as
        set_triangle_enabled, which the API already reads that way).

        This is NOT the grand master: it multiplies it, on the triangle's
        controller only, so panic and the room master keep their full authority
        over this surface and the ceiling/movers/lasers never see the dim.
        """
        if self._triangle is None:
            return None
        dim = self._clamp_dim(v, self._triangle_dim)
        with self._lock:
            self._triangle_dim = dim
        # Same cadence and level as the Director's grand master (both faders
        # throttle to ~10 msg/s), so the two levels read as one story in a log.
        log.info("Booth triangle dim -> %.2f", dim)
        return dim

    def _apply_output_gain(self, master: float, blackout: bool,
                           ceiling: float = 1.0,
                           triangle: float = 1.0) -> None:
        """Publish this frame's grand master + panic latch to both LED devices.

        The ceiling gets the room's master times its own busk dim (v4
        BUSKING §1.8: per-surface dims are MULTIPLICATIVE under the master,
        never a second one — panic still zeroes everything, and 1.0 is the
        v3 behaviour byte for byte). The triangle gets the master times its
        SHOW dim times the operator's own TRI slider — one surface quieter,
        same master, same panic. Applying both here (rather than inside the
        renderers) keeps them on the single gate every pixel already passes
        through, so no future renderer path can forget one.

        TIMECODE v2.0 (RL-fixture-envelope §7.4): `triangle` is the
        Director's `ShowFrame.dim_triangle`, the authorable per-show dim the
        booth never had. It multiplies the operator's runtime slider rather
        than replacing it, so a show holding the triangle at 25 % and an
        operator who then pulls TRI to 50 % get 12.5 %, which is what both
        of them asked for. With no show conducting the field is 1.0 and this
        line is byte-identical to v1.x.
        """
        self.wled.set_output_gain(master * _clip_gain(ceiling), blackout)
        if self._triangle is None:
            return
        try:
            self._triangle.wled.set_output_gain(
                master * _clip_gain(triangle) * self._triangle_dim, blackout)
        except AttributeError:
            pass

    def set_triangle_enabled(self, on: bool) -> Optional[bool]:
        """Enable/disable the booth triangle at runtime. Returns the new state,
        or None if no triangle is configured. Disabling parks it dark (a black
        frame + power-off); enabling resets it and resumes rendering."""
        if self._triangle is None:
            return None
        on = bool(on)
        with self._lock:
            self._triangle_enabled = on
        try:
            if on:
                self._triangle.wled.set_power(True)
                self._triangle.on_enter()
            else:
                self._triangle.blackout()
        except Exception as e:
            log.exception("Triangle %s failed: %s", "enable" if on else "disable", e)
        log.info("Booth triangle %s", "enabled" if on else "disabled")
        return on

    def trigger_drop(self) -> None:
        """Manual 'D' button: overlay the berserk burst for BERSERK_DROP_S,
        regardless of the selected effect. The new choreography has its own answer to
        a drop, which the same button triggers."""
        if self._current_name in choreo_live.NAMES:
            return
        self._berserk_until = time.perf_counter() + cfg.BERSERK_DROP_S

    def toggle_mode(self) -> "Optional[str]":
        """V key: cycle the current effect's internal variant (e.g. cascade
        direction). Operates on the selected effect, not the berserk overlay."""
        with self._lock:
            if self._current is None:
                return None
            try:
                label = self._current.toggle_mode()
                if label is not None:
                    log.info("Effect %s mode → %s", self._current_name, label)
                return label
            except Exception as e:
                log.debug("toggle_mode failed: %s", e)
                return None

    # ── Predictive beat scheduling (SONGBRAIN 1.1/1.2) ───────────────────
    def _schedule_beat(self, state, frame, t0: float, period: float) -> bool:
        """Flag `state.is_beat_scheduled` on the frame whose PIXELS should land
        on the next grid beat, and return whether we did.

        Two authorities, in order of trust:

        * the Director's absolute `next_beat_t` whenever `beat_lead_ok` — the
          grid instant itself, published once per tick from the earliest (i.e.
          least stale) estimate the BeatClock gave for that beat;
        * otherwise `state.next_beat_eta_s`, which is the same knowledge in
          relative form but measured on the ANALYZER's clock and therefore
          stale here by the age of the frame (0..11.6 ms). Exactly the v2 path.

        The window is `LED_BEAT_LEAD_S + half a frame`, not `+ a whole frame`:
        we can only render on frame boundaries, so the honest goal is the
        boundary NEAREST (beat - lead). Firing at the first boundary inside a
        full frame of it is systematically half a frame early instead.
        """
        lead = float(getattr(cfg, "LED_BEAT_LEAD_S", cfg.TRANSPORT_LATENCY_S))
        target = -1.0
        if frame is not None and bool(getattr(frame, "beat_lead_ok", False)):
            nbt = float(getattr(frame, "next_beat_t", 0.0) or 0.0)
            if nbt > t0 - period:
                target = nbt
        if target < 0.0:
            eta = float(state.next_beat_eta_s)
            if eta < 0.0:
                return False
            target = t0 + eta
        if t0 + lead + 0.5 * period < target:
            return False
        # One grid beat is scheduled exactly once even across several frames.
        # Safe for quarter notes down to 300 BPM; a tap-tempo force_tempo above
        # that would silently drop every other scheduled beat (R1).
        if abs(target - self._last_sched_target) <= 0.2:
            return False
        self._last_sched_target = target
        state.is_beat_scheduled = True
        return True

    def run(self) -> None:
        log.info("EffectRunner thread started.")
        while not self._stop.is_set():
            now = time.perf_counter()
            # ── Berserk overlay (manual drop) supersedes the current effect ─
            berserk = now < self._berserk_until
            if berserk and not self._berserk_active:
                self._berserk.on_enter()
                self._berserk_active = True
            elif not berserk and self._berserk_active:
                self._berserk_active = False
                if self._current is not None:   # resume the underlying effect clean
                    try:
                        self._current.on_enter()
                    except Exception:
                        pass

            with self._lock:
                effect = self._berserk if berserk else self._current
                name = "berserk_drop" if berserk else self._current_name
            # Frame rate follows the active effect; when control is handed to
            # WLED's own audio effects (effect is None) idle at 20 fps so the
            # triangle renderer still gets regular frames.
            if effect is not None:
                fps = cfg.EFFECT_HTTP_FPS.get(name, getattr(cfg, "DEFAULT_EFFECT_FPS", 30))
            else:
                fps = 20
            period = 1.0 / max(1, fps)
            t0 = time.perf_counter()
            state = self.shared.snapshot()
            # ── Show frame: snapshot ONCE per frame ──────────────────────
            # Every consumer below reads the same immutable frame, so the
            # master the triangle used can't differ from the one the ceiling
            # used, and a mid-frame panic can't half-apply.
            frame = (self.director.snapshot()
                     if self.director is not None else None)
            master = float(frame.grand_master) if frame is not None else 1.0
            blackout = bool(frame.blackout) if frame is not None else False
            ceil_dim = (float(getattr(frame, "dim_ceiling", 1.0))
                        if frame is not None else 1.0)
            tri_dim = (float(getattr(frame, "dim_triangle", 1.0))
                       if frame is not None else 1.0)
            stage = choreo_live.current
            if stage is not None and frame is not None and stage.leads(name):
                master = stage.master(frame)
            else:
                stage = None
            self._apply_output_gain(master, blackout, ceil_dim, tri_dim)
            # ── Predictive beat scheduling ───────────────────────────────
            # If the next grid beat lands within a lead of our render, flag it
            # NOW — the packet arrives at the ESP32 right as the beat hits,
            # instead of one frame after it.
            self._schedule_beat(state, frame, t0, period)
            # ── Booth triangle (second WLED): same state, every frame ────
            # SENT FIRST, before the ceiling (SONGBRAIN 1.4). 1014 WS2812 on
            # one data line is 30.4 ms of shift time against the ceiling's
            # 6.0 ms, so the triangle is the slow surface; queueing it BEHIND
            # the ceiling's packets added the ceiling's send time on top of
            # that and put two surfaces meant to hit together a third of a
            # beat apart (R1). Same frame, same AudioState — only the order
            # on the wire changed.
            if self._triangle is not None and self._triangle_enabled:
                try:
                    if stage is not None:
                        choreo_live.triangle(self._triangle)
                    else:
                        self._triangle.update(state, frame)
                except Exception as e:
                    log.exception("Triangle update error: %s", e)
            if effect is not None:
                # Duck-typed conductor hook (SONGBRAIN §4 / R6): ANY effect
                # that exposes set_show_frame gets the Director's frame —
                # auto_pilot and the 'show' ceiling conductor today. Effects
                # without the hook stay pure AudioState renderers for free.
                try:
                    effect.set_show_frame(frame)
                except AttributeError:
                    pass
                try:
                    effect.update(state)
                except Exception as e:
                    log.exception("Effect %s update error: %s", name, e)
            elif blackout:
                # wled_builtin mode: no Python effect calls set_pixels, so the
                # gain/blackout applied inside set_pixels never runs and the
                # ceiling would keep dancing to the V2 audio packets the
                # UDPSender still streams in this mode. Push an explicit black
                # frame instead: any realtime pixel packet (DDP/DNRGB) puts
                # WLED into realtime override, which outranks its own effects
                # for as long as frames keep arriving — so black wins over V2.
                # We only send while blackout is latched; when it clears we
                # stop, WLED's realtime override lapses after REALTIME_TIMEOUT_S
                # and the builtin effect resumes on its own (no repaint needed).
                try:
                    self.wled.set_pixels(self._black_frame)
                except Exception as e:
                    log.exception("Blackout frame send error: %s", e)
            elapsed = time.perf_counter() - t0
            time.sleep(max(0.0, period - elapsed))
        log.info("EffectRunner thread exiting.")


# ──────────────────────────────────────────────────────────────────────
# SongLock thread (TEAM S3, SONGBRAIN 3) — "the VJ who knows every song"
# ──────────────────────────────────────────────────────────────────────
class SongLockThread(threading.Thread):
    """Owns songbrain.songlock on its own thread (NEVER in the analyzer hop:
    the NN already eats 5.74 of the 11.61 ms budget — R5). Feeds on a bounded
    audio tap off the analyzer, decimates to the fingerprinter's 8 kHz once
    per 0.25 s push, ticks the SongLock state machine, and publishes a
    Director-pollable view (show.director.SongLockView) under a lock.

    Time base: SongLock's stream clock is fed perf_counter directly, so its
    position anchors extrapolate in the Director's own time domain — the
    0.25 s cadence never shows up as position stair-steps.

    Artifacts: on a new lock the song's songbrain.json + showplan.json are
    resolved via songbrain.paths (sessions indexed once by song_key, with a
    source-path fallback) and handed to the Director inside the view; the
    Director compiles them, so a fake provider in tests exercises the same
    consumption path. Everything here fails soft: no db.npz, no soxr, a
    corrupt artifact — each just means "no lock ever", which the Director
    renders as exactly v2.
    """

    def __init__(self, analyzer: "AudioAnalyzer") -> None:
        super().__init__(daemon=True, name="SongLock")
        self._stop = threading.Event()
        self._q: "queue.Queue[np.ndarray]" = queue.Queue(maxsize=256)
        analyzer.add_audio_tap(self._q)
        self._lock = threading.Lock()
        self._view = None              # show.director.SongLockView | None
        self._view_t = 0.0             # perf_counter anchor of that view
        self._sl = None                # songbrain.songlock.SongLock
        self._db = None
        self._resampler = None
        self._sessions_by_key: dict = {}
        self._sessions_by_path: dict = {}
        self._cur_sid = None           # db row of the current lock
        self._cur_artifacts = (None, None, "")   # (songbrain, showplan, title)
        self._push_s = float(getattr(cfg, "SONGLOCK_PUSH_S", 0.25))

    def stop(self) -> None:
        self._stop.set()

    def relock(self) -> bool:
        """Operator re-search (POST /show/relock, WS 'relock'): drop any
        sticky hold and identify from scratch. Called from the HTTP/WS thread,
        so it only raises a flag the tracker consumes on its own thread."""
        sl = self._sl
        if sl is None:
            return False
        sl.request_relock()
        log.info("SongLock: manual RE-SEARCH requested.")
        return True

    # ── Director-facing API (any thread) ──────────────────────────────
    def view(self, now: float):
        """The latest lock state with the position extrapolated to `now` —
        pos0 + scale·dt, the same coasting rule SongLock itself uses, so the
        0.25 s publish cadence never reads as position stair-steps (a gasp
        scheduled off a 250 ms stale position would be half a beat late).
        None until the machinery is up (same as 'no lock')."""
        with self._lock:
            v, t = self._view, self._view_t
        if v is None:
            return None
        dt = max(0.0, now - t)
        return dataclasses.replace(
            v,
            pos_s=(v.pos_s + v.scale * dt if v.pos_s >= 0.0 else -1.0),
            confirm_age_s=v.confirm_age_s + dt,
        )

    # ── internals (thread-owned) ──────────────────────────────────────
    def _setup(self) -> bool:
        try:
            from songbrain import paths as sb_paths
            from songbrain.match import DB
            from songbrain.songlock import SongLock
            db_path = sb_paths.FP_DB_PATH
            if not db_path.exists():
                log.warning("SongLock: no fingerprint index at %s — "
                            "running without song identification.", db_path)
                return False
            self._db = DB(str(db_path))
            self._sl = SongLock(
                self._db,
                mode=str(getattr(cfg, "LOCK_MODE", "sticky")),
                hold_after_s=float(getattr(cfg, "LOCK_HOLD_AFTER_S", 4.0)),
                hold_conf_floor=float(getattr(cfg, "LOCK_HOLD_CONF_FLOOR", 0.60)),
                hold_conf_tau_s=float(getattr(cfg, "LOCK_HOLD_CONF_TAU_S", 20.0)),
                release_grace_s=float(getattr(cfg, "LOCK_RELEASE_GRACE_S", 10.0)),
                switch_confirms=int(getattr(cfg, "LOCK_SWITCH_CONFIRMS", 3)),
            )
            # session index: song_key -> Session (plus source-path fallback).
            # ~300 small JSON reads, once, on this background thread.
            for s in sb_paths.iter_sessions():
                sb = s.songbrain()
                if sb and sb.get("song_key"):
                    self._sessions_by_key[str(sb["song_key"])] = s
                if s.source_file:
                    self._sessions_by_path[sb_paths.norm(s.source_file)] = s
            log.info("SongLock up: %d songs indexed, %d sessions with "
                     "artifacts, lock mode %s.", self._db.nsongs,
                     len(self._sessions_by_key), self._sl.mode)
            return True
        except Exception as e:  # noqa: BLE001 - absence of songbrain = v2
            log.error("SongLock unavailable (%s) — running reactive-only.", e)
            return False

    def _artifacts_for(self, sid: int) -> tuple:
        """(songbrain, showplan, title) for a db row; best effort."""
        from songbrain import paths as sb_paths
        key = self._db.key_of(sid)
        wav = self._db.files[sid] if 0 <= sid < len(self._db.files) else ""
        title = Path(wav).stem if wav else (key or "unknown")
        sess = self._sessions_by_key.get(key)
        if sess is None and wav:
            sess = self._sessions_by_path.get(sb_paths.norm(wav))
        if sess is None:
            return None, None, title
        sb = sess.songbrain()
        sp = sess.showplan()
        if sb and sb.get("name"):
            title = str(sb["name"])
        return sb, sp, title

    def _publish(self, rep: dict, now: float, follow: bool = False) -> None:
        from show.director import SongLockView
        sl = self._sl
        sid = rep.get("sid")
        if sid is not None and sid != self._cur_sid:
            self._cur_sid = sid
            try:
                self._cur_artifacts = self._artifacts_for(int(sid))
            except Exception as e:  # noqa: BLE001
                log.error("SongLock artifact resolve failed: %s", e)
                self._cur_artifacts = (None, None, "")
        sb, sp, title = self._cur_artifacts if sid is not None else (None, None, "")
        song_id = self._db.key_of(int(sid)) if sid is not None else ""
        if sid is not None and not song_id:
            song_id = f"row{int(sid)}"        # legacy index without keys
        view = SongLockView(
            state=str(rep.get("state", "SEARCHING")),
            song_id=song_id if sid is not None else "",
            title=title,
            conf=float(rep.get("conf") or 0.0),
            pos_s=(float(rep["pos"]) if rep.get("pos") is not None else -1.0),
            scale=float(rep.get("scale") or 1.0),
            confirm_age_s=max(0.0, now - float(getattr(sl, "last_good", -1e9))),
            songbrain=sb, showplan=sp, follow=follow,
        )
        with self._lock:
            self._view = view
            self._view_t = now

    def run(self) -> None:
        if not self._setup():
            return
        import soxr
        # ── The decimator MUST be STATEFUL ───────────────────────────────
        # This loop hands the fingerprinter one 0.25 s block at a time. The
        # original code called the one-shot soxr.resample() on each block,
        # which builds a FRESH resampler every time: every block is filtered
        # against a zero initial state, its fractional output remainder
        # (11264 in -> 2043.36 out) is discarded, and the polyphase phase
        # restarts at 0. Four seams per second, each one a small discontinuity
        # and a sub-sample timing slip, land inside 64 ms analysis frames.
        #
        # MEASURED on the real 345-song index, whole-song A/B (offline 8 kHz
        # vs this loop's audio, identical fingerprint code on both):
        #   votes median 377 -> 217, p10 295 -> 131  (-46%)
        # across every song tried. A stateful soxr.ResampleStream reproduces
        # the offline numbers EXACTLY (377 / 295) — the loss is entirely the
        # per-block restart, not the decimation. Halving the votes halves the
        # confidence and halves the margin over V_MIN, which is why a DJ
        # filter sweep that merely dipped the lock offline walked it all the
        # way to LOST live. This was invisible to every offline harness
        # because they all feed 8 kHz audio straight in.
        rs = None
        try:
            rs = soxr.ResampleStream(cfg.SAMPLE_RATE, 8000, 1,
                                     dtype="float32", quality="HQ")
        except Exception as e:  # noqa: BLE001 - very old soxr: degrade, warn
            log.warning("SongLock: no streaming resampler (%s) — falling back "
                        "to per-block resampling, which costs ~46%% of the "
                        "fingerprint votes.", e)
        log.info("SongLock thread started (%.2f s push cadence, %s decimator).",
                 self._push_s, "streaming" if rs is not None else "per-block")
        buf: list = []
        buffered = 0
        need = int(self._push_s * cfg.SAMPLE_RATE)
        while not self._stop.is_set():
            try:
                chunk = self._q.get(timeout=0.5)
            except queue.Empty:
                continue
            buf.append(chunk)
            buffered += len(chunk)
            if buffered < need:
                continue
            try:
                x = np.concatenate(buf)
                buf, buffered = [], 0
                if rs is not None:
                    x8 = np.asarray(rs.resample_chunk(x), dtype=np.float32)
                else:
                    x8 = soxr.resample(x, cfg.SAMPLE_RATE, 8000,
                                       quality="HQ").astype(np.float32)
                if x8.size == 0:
                    continue          # a streaming resampler may prime empty
                now = time.perf_counter()
                self._sl.push(x8, now)
                rep = self._sl.tick()
                self._publish(rep, now)
            except Exception as e:  # noqa: BLE001 - the show must not stop
                log.exception("SongLock tick failed: %s", e)
                buf, buffered = [], 0
        log.info("SongLock thread exiting.")


class SteadyConfidence:
    """Song confidence that sinks slowly while the same song plays straight on, so a
    moment of doubt does not switch things off and on. Another song or another place
    in it counts at once."""
    SINK = 0.2                          # per second
    JUMP_S = 0.12

    def __init__(self) -> None:
        self._last, self._t, self._conf = None, 0.0, 0.0

    def __call__(self, s, now: float) -> float:
        last, conf = self._last, s.confidence
        if (last is not None and s.key and s.key == last.key
                and abs(s.at(now) - last.at(now)) < self.JUMP_S):
            conf = max(conf, self._conf - self.SINK * (now - self._t))
        self._last, self._t, self._conf = s, now, conf
        return conf


class ListenSongThread(SongLockThread):
    """The same interface as SongLockThread, answered by listen/song.py."""

    def __init__(self, listener) -> None:
        threading.Thread.__init__(self, daemon=True, name="ListenSong")
        self._listener = listener
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self._view, self._view_t = None, 0.0
        self._sl = None
        self._db = None
        self._sessions_by_key, self._sessions_by_path = {}, {}
        self._cur_sid, self._cur_artifacts = None, (None, None, "")

    def relock(self) -> bool:
        return self._listener.relock()

    def run(self) -> None:
        from types import SimpleNamespace
        if not self._setup():
            return
        rows = {k: i for i, k in enumerate(self._db.song_keys)}
        states = {"locked": "LOCKED", "holding": "HOLDING"}
        steady = SteadyConfidence()
        while not self._stop.wait(0.02):
            now = time.perf_counter()
            s = self._listener.song()
            self._sl = SimpleNamespace(last_good=s.confirmed_t)
            self._publish({"sid": rows.get(s.key), "conf": steady(s, now),
                           "state": states.get(s.status, "SEARCHING"),
                           "pos": s.at(now), "scale": s.rate}, now, follow=True)


# ──────────────────────────────────────────────────────────────────────
# TIMECODE registry (TIMECODE.md §1) — the hand-authored show files
# ──────────────────────────────────────────────────────────────────────
def _tc_norm(s) -> str:
    """`show.timecode._norm_name`, borrowed. The identity rule lives THERE;
    this module only ever reads it. The local spelling is the fallback for
    an import that is not available (tests that stub the layer out)."""
    try:
        from show.timecode import _norm_name           # noqa: PLC0415
        return _norm_name(s)
    except Exception:  # noqa: BLE001
        return re.sub(r"[^a-z0-9]+", "", str(s or "").lower())


def _tc_arm_names(show) -> tuple:
    """(names, derived) — every string `show` answers to, and whether we had
    to reproduce the rule to get them.

    The rule itself is `TimecodeShow.matches` in show/timecode.py, and this
    is a READ of it, never a second copy: when the show object publishes its
    own alias list we print THAT, so an identity fix which widens the rule
    widens the boot line and /show/timecode with it. Only when it publishes
    nothing do we reproduce today's rule (the show's own name, plus the
    source WAV's stem) — and then we SAY SO, because a boot line naming the
    wrong strings is worse than no boot line at all.
    """
    for attr in ("arm_names", "match_names", "match_keys", "aliases"):
        v = getattr(show, attr, None)
        if callable(v):
            try:
                v = v()
            except Exception:  # noqa: BLE001
                continue
        if v and not isinstance(v, (str, bytes)):
            try:
                names = [str(x) for x in v if str(x).strip()]
            except TypeError:
                continue
            if names:
                return names, False
    names = [str(getattr(show, "song", "") or "")]
    stem = Path(str(getattr(show, "source_file", "") or "")).stem
    if stem and stem not in names:
        names.append(stem)
    return [n for n in names if n], True


def _tc_first_lock(show) -> tuple:
    """(earliest hard-lock instant, cues that can never fire before it).

    TIMECODE.md §2 v1.1 prices `confirm_n` — the lock cannot arm before the
    confirm_n-th anchor has been HEARD, and every cue before that instant is
    generative on every play. That price is the single most useful number
    about a show file and nothing printed it. (-1.0, 0) when unknowable.
    """
    try:
        anchors, n = list(show.anchors), int(show.confirm_n)
        if n <= 0 or len(anchors) < n:
            return -1.0, 0
        t = float(anchors[n - 1].t)
        return t, sum(1 for c in show.cues if float(c.t_s) < t)
    except Exception:  # noqa: BLE001
        return -1.0, 0


def _tc_show_arm(show) -> dict:
    """One registered show's ARM STATE: what it answers to, whether it can
    take the room tonight, and what it costs before it can. The boot line
    and /show/timecode are two renderings of this one dict."""
    names, derived = _tc_arm_names(show)
    ready = getattr(show, "expectations", None) is not None
    first, dark = _tc_first_lock(show)
    # `key` is the RESOLVED content key (authored song_key, else whatever the
    # fingerprint DB matched the source WAV to) — the identity that actually
    # decides, and the one worth printing first. Older builds carry only the
    # authored one.
    key = str(getattr(show, "key", "") or getattr(show, "song_key", "") or "")
    return {
        "song": str(getattr(show, "song", "") or ""),
        "file": Path(str(getattr(show, "path", "") or "")).name,
        "key": key,
        "key_source": str(getattr(show, "key_source", "") or ""),
        # The strings a live title is matched against, and the normalised
        # forms the comparison actually runs on (the near-miss that hid the
        # 'auto ' prefix bug for three gates is only visible in these).
        "arms_against": names,
        "arms_normalised": [_tc_norm(n) for n in names],
        "arms_derived": bool(derived),
        "armable": bool(ready),
        "blocked": "" if ready else "anchor expectations not measured",
        "cues": len(getattr(show, "cues", ()) or ()),
        "anchors": len(getattr(show, "anchors", ()) or ()),
        "confirm_n": int(getattr(show, "confirm_n", 0) or 0),
        "first_lock_s": round(first, 2),
        "cues_before_lock": int(dark),
    }


def _timecode_boot(director) -> int:
    """Load docs/shows/*.timecode.json and hand them to the Director.

    Two passes, deliberately. The first is synchronous and cheap: parse,
    validate, resolve the grid, and pick up any anchor sidecar that is
    still fresh — so a rig that was precomputed before the gig is armed
    the moment the Director starts ticking. The second runs on a daemon
    thread for the files whose expectations are missing or stale, and
    re-attaches the registry when they land. Neither pass can fail the
    boot: without expectations a show simply never hard-locks, and
    without a hard lock the room is the reactive show it has always been.
    """
    from show import timecode as tc
    shows, errors = tc.load_registry(expectations="cache")
    for e in errors:
        log.error("TIMECODE: %s", e)
    director.attach_timecode(shows)
    # ONE LOUD LINE PER SHOW, stating what it will arm against. The identity
    # bug that hid for three release gates ('auto INZO - Overthinker' never
    # matching 'INZO - Overthinker') was invisible precisely because nothing
    # ever printed the strings being compared. warning(), not info(): the
    # operator reads this console at load-in and LOG_LEVEL is theirs to set.
    if not shows:
        log.warning("TIMECODE: NO show files registered — every song tonight "
                    "is the generative show.")
    for s in shows:
        a = _tc_show_arm(s)
        log.warning(
            "TIMECODE ARM %-28s <- key=%s names=%s%s | %d cues / %d anchors "
            "/ confirm_n=%d -> no hard lock before %s (%d cues generative)%s",
            '"%s"' % a["song"],
            (a["key"] + ("[%s]" % a["key_source"] if a["key_source"] else ""))
            if a["key"] else "(NONE — name matching only)",
            a["arms_against"], "" if not a["arms_derived"] else " (derived)",
            a["cues"], a["anchors"], a["confirm_n"],
            "%.1fs" % a["first_lock_s"] if a["first_lock_s"] >= 0 else "?",
            a["cues_before_lock"],
            "" if a["armable"] else "  ** ANCHORS PENDING: cannot hard-lock **")
    pending = [s for s in shows if s.expectations is None]
    if pending:
        def _precompute() -> None:
            done = 0
            for s in pending:
                try:
                    s.expectations = tc.build_expectations(s, write=True)
                    done += 1
                    log.warning("TIMECODE: anchors measured for %r (%d) — it "
                                "can hard-lock now", s.song, len(s.anchors))
                except Exception as e:  # noqa: BLE001 - one bad WAV, one show
                    log.error("TIMECODE: anchor precompute failed for %r: %s",
                              s.song, e)
            if done:
                director.attach_timecode(shows)
        threading.Thread(target=_precompute, name="TimecodePrecompute",
                         daemon=True).start()
    return len(shows)


# ──────────────────────────────────────────────────────────────────────
# Dashboard (FastAPI + WebSocket)
# ──────────────────────────────────────────────────────────────────────
def _flag(v) -> bool:
    """REST path flag: /show/arm/1, /show/arm/on, /show/arm/true all arm."""
    return str(v).strip().lower() in ("1", "on", "true", "yes", "arm", "armed",
                                      "enable", "enabled")


def _auto_name(v):
    """Override names: "auto" (REST) and null / "" (WS) all mean "back to
    automatic", i.e. the None the Director's setters expect."""
    if v is None:
        return None
    s = str(v).strip()
    return None if (s == "" or s.lower() in ("auto", "none", "clear")) else s


def make_app(shared: SharedState, runner: EffectRunner, wled: WLEDController,
             analyzer: "AudioAnalyzer", capture: "AudioCapture",
             dmx_show=None, triangle_wled: Optional[WLEDController] = None,
             director=None, songlock: Optional["SongLockThread"] = None) -> FastAPI:
    here = Path(__file__).parent
    dash_dir = here / "dashboard"

    # ── Show registries ──────────────────────────────────────────────────
    # Constant for the life of the process, so they are resolved once here and
    # shipped on /status only. The 30 Hz WS payload carries the live scalars
    # alone — re-sending four static name lists thirty times a second is pure
    # bandwidth, and the dashboard builds its grids once at load.
    show_lists = {"laser_cues": [], "mover_programs": [], "palettes": [],
                  "looks": []}
    if director is not None:
        try:
            from dmx.laser import CUE_ORDER
            from dmx.mover_programs import PROGRAM_ORDER
            from show.director import LOOK_ORDER
            from show.palettes import PALETTE_ORDER
            show_lists = {
                "laser_cues": list(CUE_ORDER),
                "mover_programs": list(PROGRAM_ORDER),
                "palettes": list(PALETTE_ORDER),
                "looks": list(LOOK_ORDER),
            }
        except Exception as e:
            log.error("Show registries unavailable for /status: %s", e)
        # v4 busking (BUSKING §1): the busk surfaces build their 8x8 grid
        # from these once at load and FEATURE-DETECT from them — a pad whose
        # registry entry is missing renders dark and inert rather than
        # dispatching into a server that cannot answer (RE R6 phase-1
        # gating). Static for the life of the process, like the four above.
        try:
            from effects.programs import LED_PROGRAM_ORDER
            show_lists["led_programs"] = list(LED_PROGRAM_ORDER)
        except Exception as e:  # noqa: BLE001 - optional ceiling layer
            log.warning("LED program registry unavailable: %s", e)
            show_lists["led_programs"] = []
        try:
            from show.director import (DIM_SURFACES, JAM_FIXTURES,
                                       MOMENT_BARS, MOMENTARY_NAMES,
                                       POSE_NAMES)
            show_lists["poses"] = list(POSE_NAMES)
            show_lists["momentaries"] = list(MOMENTARY_NAMES)
            show_lists["moments"] = list(MOMENT_BARS)
            show_lists["dim_surfaces"] = list(DIM_SURFACES)
            # v4.3 (BUSKING §5): the per-fixture/jam registry — the busk
            # surfaces gate rows r1/r4-r6 on it (phase-1 doctrine).
            show_lists["fixtures"] = list(JAM_FIXTURES)
            show_lists["jam_alts"] = list(range(1, 9))
        except Exception as e:  # noqa: BLE001 - pre-busk Director
            log.warning("Busk vocabulary unavailable: %s", e)
        try:
            show_lists["drop_seqs"] = {
                str(k): str(v) for k, v in
                sorted((getattr(cfg, "BUSK_DROP_SEQ_ARCS", {}) or {}).items())}
        except Exception:  # noqa: BLE001
            show_lists["drop_seqs"] = {}
        show_lists["apron_available"] = bool(
            director.busk_state().get("apron", False)
            if hasattr(director, "busk_state") else False)
        # The SRC track button cycles this list; the dashboard already knows
        # the sources, the APC has to be told what they are.
        show_lists["audio_sources"] = ["system", "mic"]   # AudioCapture.set_source

    # ── The APC bridge handle (TEAM B ships apc.bridge; we construct it in
    # the lifespan below). A one-slot list because the closures below are
    # written before it exists and must never capture a stale None.
    apc_bridge: list = [None]

    def busk_block() -> dict:
        """The `busk` block of show_state(): the SINGLE LED/pad truth both
        surfaces render from (BUSKING §1.10).

        The Director owns the show half (what is active, what is pinned,
        what is held, the levels); the APC bridge owns the surface half
        (its bank, whether MIDI is actually connected). Building it in one
        place is the whole point — a browser grid and a hardware grid
        rendering from two local states is exactly the split brain RE risk 5
        describes, and the mover_active/mover_program split already had to
        fix once."""
        if director is None or not hasattr(director, "busk_state"):
            return {"enabled": False, "active": {}, "latched": [], "held": [],
                    "pending": [], "bank": 0, "midi_connected": False}
        try:
            b = director.busk_state()
        except Exception as e:  # noqa: BLE001 - a busk block must not 500
            log.debug("busk_state failed: %s", e)
            return {"enabled": False, "active": {}, "latched": [], "held": [],
                    "pending": [], "bank": 0, "midi_connected": False}
        bridge = apc_bridge[0]
        view = {}
        if bridge is not None:
            try:
                view = bridge.view() or {}
            except Exception:  # noqa: BLE001 - a dead bridge is not a dead page
                view = {}
        b["bank"] = int(view.get("bank", 0) or 0)
        b["midi_connected"] = bool(view.get("midi_connected", False))
        b["arm_pending"] = bool(view.get("arm_pending", False))
        # The bridge's own held set is the SURFACE's belief; the Director's is
        # the truth. They agree by construction (both move through
        # dispatch_command), and the union is what a pad should light on.
        for name in view.get("held", ()) or ():
            if name not in b["held"]:
                b["held"].append(str(name))
        return b

    def show_state(live: bool = False) -> Optional[dict]:
        """Live show scalars — cheap enough for the 30 Hz WS loop (no numpy,
        no lists). None when no Director is running, which is how the
        dashboard knows to hide the SHOW strip entirely.

        `live=True` (the /show/* replies) overlays the operator-owned fields
        read at call time: snapshot() is the LAST PUBLISHED frame, up to one
        tick stale, and a reply built in the same call stack as the setter
        it acknowledges must reflect the command — the WS-down dashboard
        reconciles against that reply, and a pre-command echo read as
        REJECTED (and a fresh PANIC as UNCONFIRMED over a dark rig)."""
        if director is None:
            return None
        f = (director.snapshot_live()
             if live and hasattr(director, "snapshot_live")
             else director.snapshot())
        busk = busk_block()
        return {
            "look": f.look,
            "palette": f.palette,
            "energy": round(float(f.energy), 4),
            "mode": f.mode,
            "mover_program": f.mover_program,
            "laser_cue": f.laser_cue,
            "mover_override": f.mover_override,
            "laser_override": f.laser_override,
            # What is ACTUALLY on the wire this frame, which is not always what
            # the Director asked for: an override, manual mode, the blackout
            # scene and the manual-drop overlay all resolve inside DMXShow.
            # None when there is no DMX layer to ask.
            "mover_active": dmx_show.current_mover() if dmx_show else None,
            "laser_active": dmx_show.current_cue() if dmx_show else None,
            "laser_armed": bool(f.laser_armed),
            "grand_master": round(float(f.grand_master), 4),
            # The operator's own master, before the ceremony's room_dim: the
            # dashboard fader reads AND writes this one unit (echoing the
            # effective master into a control that writes the operator master
            # ratcheted the room down on every mid-ceremony touch).
            "operator_master": round(float(getattr(f, "operator_master",
                                                   f.grand_master)), 4),
            "blackout": bool(f.blackout),
            "phrase_count": int(f.phrase_count),
            "bar_count": int(f.bar_count),
            "beat_reliable": bool(f.beat_reliable),
            # ── SongBrain timeline (TEAM S3; S8 builds the NOW PLAYING
            # strip on these — published now so the data is already flowing)
            "song_title": str(getattr(f, "song_title", "")),
            "timeline_conf": round(float(getattr(f, "timeline_conf", 0.0)), 3),
            "next_event": str(getattr(f, "next_event", "")),
            "next_event_beats": round(float(getattr(f, "next_event_beats",
                                                     -1.0)), 2),
            "bars_to_drop": round(float(getattr(f, "bars_to_drop", -1.0)), 2),
            "drop_ceremony": int(getattr(f, "drop_ceremony", 0)),
            "moment": str(getattr(f, "moment", "")),
            "profile": str(getattr(f, "profile", "default")),
            "night_arc": round(float(getattr(f, "night_arc", 0.5)), 3),
            "room_dim": round(float(getattr(f, "room_dim", 1.0)), 3),
            # False = the song-ID thread was never wired (SONGLOCK_ENABLED
            # off, or wiring failed). The dashboard's hasSongFields honours
            # it, so pulling the big red switch takes the NOW PLAYING strip
            # down instead of leaving a permanently-LOST readout (SHOW.md
            # §5.2: "no strip means no song brain").
            "songlock": (bool(director.has_songlock())
                         if hasattr(director, "has_songlock") else True),
            # ── v4 ceiling cast (SONGBRAIN 4 / BUSKING §1.5). led_program is
            # what the Director WANTS (auto's wish or the operator's pin);
            # led_active is what the ceiling is actually rendering, which is
            # None whenever another effect owns it — the same wish/wire split
            # mover_program/mover_active already draws for the movers.
            "led_program": str(getattr(f, "led_program", "breathe")),
            "led_override": getattr(f, "led_override", None),
            "led_active": (str(getattr(f, "led_program", "breathe"))
                           if runner.current_name() == "show" else None),
            # The arc the drop is riding ("" = none): the busk surfaces gate
            # their BIG DROP pad on it, the dashboard names the sustain.
            "drop_arc": str(getattr(f, "drop_arc", "")),
            # ── v4 busk override layer (BUSKING §1.7/1.8/1.9) ────────────
            "pose": str(getattr(f, "pose", "")),
            # pose_active / pose_override are the same field today (a pose is
            # only ever an operator pin — auto never sets one), published as
            # both so the pad grammar reads it exactly like mover/laser.
            "pose_active": str(getattr(f, "pose", "")),
            "pose_override": (str(getattr(f, "pose", "")) or None),
            # The remaining pins the pad grammar draws dashed. mover/laser
            # already had theirs; palette and look were REST/WS-only until
            # BUSK put them on a pad (SHOW.md §3 — reversed by design).
            "palette_override": busk.get("pins", {}).get("palette"),
            "look_override": busk.get("pins", {}).get("look"),
            "dims": {"movers": round(float(getattr(f, "dim_movers", 1.0)), 4),
                     "lasers": round(float(getattr(f, "dim_lasers", 1.0)), 4),
                     "ceiling": round(float(getattr(f, "dim_ceiling", 1.0)), 4),
                     # v2.0 (TIMECODE.md §1d): the authorable triangle dim,
                     # published so a gate can read the whole wash bed off
                     # /status. Read-only here - `triangle` is NOT in the
                     # operator's DIM_SURFACES, and the dashboard's dim
                     # sliders gate on that list, so this adds no control.
                     "triangle": round(float(getattr(f, "dim_triangle", 1.0)), 4)},
            "strobe_rate": round(float(getattr(f, "strobe_rate", 1.0)), 4),
            "speed": round(float(getattr(f, "motion_scale", 1.0)), 4),
            # v4.3 (BUSKING §5): the r6 floor-solo pin's latch field (the
            # pad grammar reads it exactly like the other overrides), plus
            # the jam echo flag for the pulse-on-echo LED grammar.
            "floor_solo": bool((busk.get("jam") or {}).get("floor_solo",
                                                           False)),
            "jam_echo": bool((busk.get("jam") or {}).get("echo", False)),
            "busk": busk,
            # ── TIMECODE (TIMECODE.md §2/§3). Always present, and inert
            # ({"enabled":..., "state":"", "shows":0, ...}) on a rig with no
            # show files — the NOW PLAYING strip reads `state` for its lock
            # LED and gets "" exactly when nothing is authored.
            "timecode": timecode_block(),
            # The tracker's OWN state word, not a threshold on timeline_conf.
            # Under LOCK_MODE="sticky" a coasting lock publishes a confidence
            # floored at LOCK_HOLD_CONF_FLOOR, so confidence alone can no
            # longer tell the dashboard whether the last match was FRESH — and
            # that distinction is the whole point of the HOLD readout. "" when
            # there is no tracker at all.
            "lock_state": lock_state(),
        }

    # ── the WHY-NOT (TIMECODE visibility) ─────────────────────────────
    # "Overthinker still not hard locking" was unanswerable from the room:
    # the layer refuses silently, and a refusal that only exists in a log
    # line nobody scrolled back to is not a signal. Every refusal now
    # arrives on the same wire as the state, in one normalised shape:
    #
    #   {"code", "text", "detail", "song", "show", "file", "source"}
    #
    # `source` is "director" when the Director published it (it knows the
    # real reason and always wins) and "server" when this layer worked it
    # out from the registry because the Director published nothing.
    _tc_why_cache = {"key": None, "val": None}
    _TC_WHY_KEYS = ("why_not", "why", "not_armed", "arm_why_not",
                    "mismatch", "why_not_armed")
    # show/timecode.py resolve_show()'s `how` words, as the chip says them.
    _TC_CODES = {"none": "NO SHOW FILE", "ambiguous": "AMBIGUOUS",
                 "no anchor expectations": "ANCHORS PENDING",
                 "key": "OK", "title": "OK", "title~": "OK"}
    _TC_REASONS = {"none": "no show file claims this song",
                   "ambiguous": "more than one show file would claim this "
                                "song — refusing to guess"}
    # The remedy for each `how`, from the identity contract's own table.
    _TC_FIXES = {
        "no anchor expectations":
            "run `python -m show.timecode precompute %s`",
        "ambiguous":
            "needs a human: rename the show files or author a song_key",
    }

    def _tc_severity(how: str, near_hit: bool) -> str:
        """"miss" (the chip goes RED) or "info" (the chip stays quiet).

        This distinction is the difference between a useful alarm and one
        the operator learns to ignore. The Director records a WHY-NOT for
        EVERY song no show file claims — which, on a normal night, is
        almost every song — and painting all of those TC MISMATCH would
        make the one night it matters indistinguishable from the other
        forty. A refusal is only loud when a show file was RIGHT THERE:
        one it would have taken but for a decorated title, one it refused
        because two files fit, or one it matched and cannot arm. "This
        song simply is not authored" is not a fault; it is Tuesday."""
        if how == "ambiguous" or how == "no anchor expectations":
            return "miss"
        if how == "none":
            return "miss" if near_hit else "info"
        return "info"

    def _tc_why_from_director(st: dict) -> Optional[dict]:
        """The Director's own WHY-NOT, whatever shape it publishes it in.

        The identity fix lands its diagnostic through timecode_state(); this
        reads it without dictating the spelling, so the two halves of the
        contract can be merged in either order.

        Per that contract (logs/gate/identity_fix_report.md §4b) the KEY'S
        PRESENCE is the signal, not its truthiness — so the key is what we
        look for."""
        raw = None
        for k in _TC_WHY_KEYS:
            if k in st:
                raw = st[k]
                break
        if raw is None or raw == {} or raw == "":
            return None
        if isinstance(raw, str):
            return {"code": "REFUSED", "text": raw, "detail": "",
                    "song": str(st.get("title", "") or ""),
                    "show": str(st.get("song", "") or ""), "file": "",
                    "severity": "miss", "source": "director"}
        if not isinstance(raw, dict):
            return {"code": "REFUSED", "text": str(raw), "detail": "",
                    "song": "", "show": "", "file": "",
                    "severity": "miss", "source": "director"}

        def pick(*names) -> str:
            for n in names:
                v = raw.get(n)
                if v:
                    return str(v)
            return ""

        # The v1.3 shape (show/director.py _tc_why_not): `how` is the machine
        # word, `reason` the sentence, and `near` the per-show near-miss
        # table — which is where the actual evidence lives. NOT `state`: that
        # is SongLock's state ("LOCKED"), and reading it as a code is how a
        # refusal ends up labelled with the name of a healthy lock.
        title = pick("title", "live_title", "playing")
        how = pick("how")
        code = pick("code", "kind") or _TC_CODES.get(how) or (
            how.replace(" ", "_").upper() if how else "MISMATCH")
        text = pick("text", "message", "msg", "summary", "reason", "why")
        if not text:
            body = ", ".join("%s=%s" % (k, raw[k]) for k in sorted(raw)
                             if k not in ("code", "kind", "near", "wall"))
            text = body or code
        if title:
            text = "%s: %s" % (title, text)

        # The near-miss the operator is actually looking for is the show the
        # tolerant rule would have taken (`title_near`) — that is the file
        # that is one prefix away from arming.
        near = raw.get("near")
        near = [m for m in near if isinstance(m, dict)] if isinstance(
            near, (list, tuple)) else []
        hot = next((m for m in near if m.get("title_near")), None)
        best = hot if hot is not None else (near[0] if near else None)
        if how == "none" and hot is not None:
            code = "TITLE NEAR MISS"
        show_name = (pick("show", "show_song", "candidate", "nearest")
                     or str((best or {}).get("show") or ""))
        fname = pick("file", "path") or str((best or {}).get("file") or "")

        # The detail line, in the order an operator needs it: what to DO,
        # then the evidence, then the whole comparison table.
        bits = []
        fix = _TC_FIXES.get(how, "")
        if fix:
            # The remedy names the FILE — that is what the command takes.
            bits.append(fix % fname if "%s" in fix else fix)
        given = pick("detail", "details", "hint")
        if given:
            bits.append(given)
        rows = [m for m in near if m.get("why")]
        if len(rows) == 1:
            bits.append(str(rows[0].get("why")))
        elif len(rows) > 1:
            # §4b: the near[].why lines, all of them, on hover.
            bits.append("%d show files checked — " % len(rows) + " || ".join(
                "%s: %s" % (m.get("show") or "?", m.get("why"))
                for m in rows))
        elif best is not None and best.get("why"):
            bits.append(str(best.get("why")))
        sid = pick("song_id")
        if sid:
            bits.append("live song_id %s" % sid)
        return {"code": code, "text": text, "detail": " — ".join(bits),
                "song": title, "show": show_name, "file": fname,
                "severity": _tc_severity(how, hot is not None),
                "source": "director"}

    def _tc_live_id() -> tuple:
        """(title, song_id) as the tracker names them — the LEFT side of
        every identity comparison the timecode layer makes."""
        if songlock is None:
            return "", ""
        try:
            v = songlock.view(time.perf_counter())
        except Exception:  # noqa: BLE001
            return "", ""
        if v is None or str(getattr(v, "state", "")) not in (
                "LOCKED", "DRIFTING", "HOLDING"):
            return "", ""
        return (str(getattr(v, "title", "") or ""),
                str(getattr(v, "song_id", "") or ""))

    def _tc_near_miss(title: str, shows) -> Optional[dict]:
        """The registered show closest to `title` that is NOT matching it,
        and the reason in words. This is the diagnostic the 'auto ' prefix
        bug needed: the comparison is normalised, so on the page the two
        strings look identical and only the verdict differs."""
        import difflib                                   # noqa: PLC0415
        want = _tc_norm(title)
        if not want:
            return None
        best, best_r, best_why = None, 0.0, ""
        for s in shows:
            for raw in _tc_arm_names(s)[0]:
                n = _tc_norm(raw)
                if not n or n == want:
                    continue
                if want.endswith(n):
                    r, why = 0.99, "prefix"
                elif want.startswith(n):
                    r, why = 0.98, "suffix"
                elif n in want or want in n:
                    r, why = 0.97, "substring"
                else:
                    r, why = difflib.SequenceMatcher(None, want, n).ratio(), \
                        "spelling"
                if r > best_r:
                    best, best_r, best_why = (s, raw), r, why
        if best is None or best_r < 0.8:
            return None
        show, raw = best
        extra = ""
        if best_why == "prefix":
            # Recover the human-readable extra from the RAW title, which is
            # what the operator is looking at ("auto INZO - Overthinker").
            keep = len(_tc_norm(raw))
            for i in range(len(title) + 1):
                if len(_tc_norm(title[i:])) == keep:
                    extra = title[:i]
                    break
        detail = {
            "prefix": ("the live title carries a leading %s the show file "
                       "does not" % (repr(extra) if extra else "prefix")),
            "suffix": "the live title carries a trailing extra the show file "
                      "does not",
            "substring": "one title contains the other but they are not the "
                         "same string",
            "spelling": "the two titles differ in spelling",
        }[best_why]
        return {"code": "TITLE_NEAR_MISS",
                "text": "no show armed: %r does not match the show file %r"
                        % (title, raw),
                "detail": detail + " — identity is an EXACT match on the "
                          "normalised name, so this show cannot arm",
                "song": title, "show": str(getattr(show, "song", "") or ""),
                "file": Path(str(getattr(show, "path", "") or "")).name,
                "severity": "miss", "source": "server"}

    def _tc_why_fallback(st: dict) -> Optional[dict]:
        """WHY-NOT worked out from the registry, for a Director that does
        not publish one. Only ever speaks when a song IS playing, show files
        ARE registered, and nothing is conducting — the exact hole the
        operator was staring into."""
        if str(st.get("state", "")) or not st.get("shows"):
            return None
        title, song_id = _tc_live_id()
        if not title:
            return None
        try:
            shows = list(director.timecode_shows())
        except Exception:  # noqa: BLE001
            return None
        if not shows:
            return None
        # Ask the REAL identity ladder (show/timecode.resolve_show) — the one
        # the Director itself runs — so this layer can never accuse the
        # registry of a miss the engine would not make. The local difflib
        # reading is only for a build that has no ladder to ask.
        hit, how, misses = None, "", ()
        try:
            from show.timecode import resolve_show      # noqa: PLC0415
            hit, how, misses = resolve_show(shows, title, song_id)
        except Exception:  # noqa: BLE001
            for s in shows:
                try:
                    if s.matches(title, song_id):
                        hit = s
                        break
                except Exception:  # noqa: BLE001
                    continue
        if hit is None:
            best = next((m for m in misses if isinstance(m, dict)
                         and m.get("title_near")), None)
            if best is not None:
                return {"code": _TC_CODES.get(how, "MISMATCH"),
                        "text": "%s: %s" % (title, _TC_REASONS.get(
                            how, "no show file claims this song")),
                        "detail": str(best.get("why") or ""),
                        "song": title, "show": str(best.get("show") or ""),
                        "file": str(best.get("file") or ""),
                        "severity": _tc_severity(how, True),
                        "source": "server"}
            return _tc_near_miss(title, shows)
        if getattr(hit, "expectations", None) is None:
            return {"code": "ANCHORS_PENDING",
                    "text": "%r has a show file but its anchors are not "
                            "measured" % str(getattr(hit, "song", "")),
                    "detail": "it cannot hard-lock until they are — run "
                              "`python -m show.timecode precompute %s`"
                              % Path(str(getattr(hit, "path", ""))).name,
                    "song": title, "show": str(getattr(hit, "song", "")),
                    "file": Path(str(getattr(hit, "path", ""))).name,
                    "severity": "miss", "source": "server"}
        return {"code": "NOT_ENTERED",
                "text": "%r matches a show file but the layer has not "
                        "entered REFINING" % title,
                "detail": "the tracker's confidence is below "
                          "TIMECODE_MIN_CONF, the position is unknown, PANIC "
                          "is held, or an exit cool-down is still running",
                "song": title, "show": str(getattr(hit, "song", "")),
                "file": Path(str(getattr(hit, "path", ""))).name,
                # Transient by nature (a confidence still ramping), so it
                # informs rather than alarms.
                "severity": "info", "source": "server"}

    def timecode_why_not(st: dict) -> Optional[dict]:
        """Why the authored show is NOT driving the room, or None when it
        is (or when there is nothing authored to drive it).

        Cached on the identity being judged: this runs inside the 30 Hz
        publish and the answer only moves when the song, the state or the
        registry moves."""
        try:
            direct = _tc_why_from_director(st)
        except Exception:  # noqa: BLE001
            direct = None
        if direct is not None:
            # An unclassified refusal is shown, not swallowed: silence is the
            # failure mode this whole layer exists to end.
            direct.setdefault("severity", "miss")
            return direct
        try:
            key = (str(st.get("state", "")), int(st.get("shows", 0) or 0),
                   _tc_live_id())
        except Exception:  # noqa: BLE001
            return None
        if key != _tc_why_cache["key"]:
            _tc_why_cache["key"] = key
            try:
                _tc_why_cache["val"] = _tc_why_fallback(st)
            except Exception:  # noqa: BLE001
                _tc_why_cache["val"] = None
        return _tc_why_cache["val"]

    def timecode_block() -> dict:
        """The authored-show layer's state, for the NOW PLAYING lock LED and
        /show/timecode. Inert (state "") whenever nothing is conducting.

        Carries `why_not` (None when the show IS conducting): the refusal,
        on the same wire as the state, so the chip that says TC MISMATCH can
        also say why in the same glance."""
        if director is None or not hasattr(director, "timecode_state"):
            return {"enabled": False, "shows": 0, "state": "", "why_not": None}
        try:
            st = dict(director.timecode_state())
        except Exception:  # noqa: BLE001 - never take the page down for it
            return {"enabled": False, "shows": 0, "state": "", "why_not": None}
        st["why_not"] = timecode_why_not(st)
        return st

    def lock_state() -> str:
        """SEARCHING | LOCKED | DRIFTING | HOLDING | LOST | HARD.

        HARD is a state of its own (TIMECODE.md §2), not a confidence: it
        says the room proved this song's position against the show file's
        own anchors and is now running a hand-authored cue list off a grid
        clock. A dashboard that does not know the word falls through to its
        confidence reading and draws a healthy lock, which is true — but
        the operator is entitled to see WHICH kind of lock is driving the
        room, because the two fail in completely different ways.
        """
        try:
            if director is not None and hasattr(director, "timecode_state"):
                if str(director.timecode_state().get("state", "")) == "HARD":
                    return "HARD"
        except Exception:  # noqa: BLE001
            pass
        if songlock is None:
            return ""
        try:
            v = songlock.view(time.perf_counter())
        except Exception:  # noqa: BLE001 - a dead tracker is not a dead page
            return ""
        return str(getattr(v, "state", "") or "") if v is not None else "SEARCHING"

    def show_full() -> Optional[dict]:
        """Scalars + the static registries (for /status)."""
        s = show_state()
        if s is not None:
            s.update(show_lists)
        return s

    def show_reply(ok: bool, error: str = "") -> dict:
        """Every /show/* answer carries the resulting state, so a dashboard
        never has to guess whether its click landed. Built LIVE (see
        show_state) — the published frame lags the setter by up to one tick,
        and this reply is the setter's acknowledgement. A rejected name (the
        Director's setters return False on unknown ones) is an explicit error
        rather than a silent no-op."""
        r: dict = {"ok": bool(ok), "show": show_state(live=True)}
        if not ok and error:
            r["error"] = error
        return r

    def no_director() -> dict:
        return {"ok": False, "error": "show director not running", "show": None}

    def bridge_state() -> Optional[dict]:
        """What the APC bridge renders its LEDs from: the SAME published
        state the browser gets, plus the static registries (its capability
        gating needs to know which endpoints exist) and the handful of
        non-show scalars its track row cycles. It never reads the Director.

        Deliberately the full block rather than the lean 30 Hz WS one: this
        is an in-process call at APC_LED_HZ, so four static lists cost
        nothing here, while sending them 30 times a second down a socket is
        the bandwidth the WS payload has always refused."""
        s = show_full()
        if s is None:
            return None
        return {
            "show": s,
            "effect": runner.current_name(),
            "audio_source": capture.source,
            "triangle_available": triangle_wled is not None,
            "triangle_on": runner.triangle_enabled(),
            "triangle_dim": round(float(runner.triangle_dim()), 4),
        }

    # ══════════════════════════════════════════════════════════════════
    # dispatch_command — THE authority path (BUSKING doctrine, RE R6 #1)
    # ══════════════════════════════════════════════════════════════════
    def desk(data: dict, who: str, ok, err) -> dict:
        """{"type": "desk", "do": NAME, "value": ..., "on": true}: see choreo/desk.py, plus the
        few things that belong to the rest of the program."""
        do, value, on = str(data.get("do", "")), data.get("value"), bool(data.get("on", True))
        stage = choreo_live.current
        if stage is None:
            return err("the new choreography is not running")
        if do == "design":              # a name for the whole room, or {"ceiling": name, ...}
            parts = dict(stage.look.every) if stage.look else {}
            surfaces = ("ceiling", "triangle", "movers", "screen")
            parts |= value if isinstance(value, dict) else dict.fromkeys(surfaces, value)
            names = [parts.get(k) for k in surfaces]
            if any(n not in choreo_live.NAMES or n == choreo_live.MIX for n in names):
                return err("no such design: %r" % (value,))
            name = names[0] if len(set(names)) == 1 else choreo_live.MIX
            choreo_live.NAMES[choreo_live.MIX] = ",".join(names)
            return ok() if runner.set_effect(name) else err("could not start it")
        if do == "master":
            if director is None:
                return err("no director")
            try:
                value = float(value)
            except (TypeError, ValueError):
                value = float("nan")
            if not 0.0 <= value <= 1.0:
                return err("master needs a number from 0 to 1")
            director.set_master(value)
            return ok()
        if do == "blackout":
            if director is None:
                return err("no director")
            director.panic() if on else director.resume()
            return ok()
        if do == "tap":
            analyzer.register_tap()
            return ok()
        if do == "premade":
            stage.premade(on)
            return ok()
        if do == "version":             # of the premade show that plays: a name, "" today's, "auto" the design; none: the other of the two
            wrong = stage.prefer(None if value is None else str(value))
            return err(wrong) if wrong else ok()
        if do == "one":
            stage.one()
            return ok()
        if do == "forget":              # the learned song that plays, or the one with this id
            wrong = stage.know.forget(str(value or "")) if stage.know is not None else "songs aren't learned"
            return err(wrong) if wrong else ok()
        if do == "source":
            return ok() if capture.set_source(str(value)) else err("unknown sound source %r" % (value,))
        wrong = stage.desk.do(do, value, on, who)
        return err(wrong) if wrong else ok()

    def desk_state() -> dict:
        """What the dashboard and the APC show."""
        stage = choreo_live.current
        health = dmx_show.status() if hasattr(dmx_show, "status") else {}
        return {"running": stage is not None, "effect": runner.current_name(),
                "sound": {"source": capture.source, "device": str(shared.snapshot().device_name)},
                "health": {"ceiling": bool(wled.reachable()), "triangle": bool(triangle_wled.reachable()) if triangle_wled else None,
                           "heads": bool(health.get("ok")) if dmx_show is not None else None},
                "apc": bool(getattr(apc_bridge[0], "midi_connected", False)),
                **(stage.state() if stage is not None else {})}

    def dispatch_command(data: dict, source: str = "") -> Optional[dict]:
        """One function, every surface. The browser WS, the /show/* REST
        adapters and the APC bridge all turn their gesture into one of these
        command dicts and hand it here; nothing else may touch the Director.
        That is what makes two mirrored surfaces possible at all — one
        authority, one published state, no third opinion.

        Returns {"ok": bool, "error": str, ...} for every command it knows,
        and None for one it does not: a surface can then tell "the server
        refused me" from "this server is older than my pad map" and light
        the pad dark instead of dispatching into a void (RE phase-1 gating).

        `source` tags the caller ("ws:<id>", "rest", "apc"). It does two
        jobs, both safety: momentaries are released per source when that
        surface disconnects, and PANIC is refused outright from the APC —
        the binding does not exist in the bridge's map, and this is the
        second lock on the same door (BUSKING §3)."""
        if not isinstance(data, dict):
            return None
        mtype = str(data.get("type", "") or "")

        def _ok(**extra) -> dict:
            r = {"ok": True, "error": ""}
            r.update(extra)
            return r

        def _err(msg: str, **extra) -> dict:
            r = {"ok": False, "error": str(msg)}
            r.update(extra)
            return r

        def _no_dir() -> dict:
            return _err("show director not running")

        # ── layers that run with or without a Director ────────────────
        if mtype == "set_effect":
            name = str(data.get("name", ""))
            ok = runner.set_effect(name)
            return (_ok(effect=runner.current_name()) if ok
                    else _err("unknown effect %r" % name,
                              effect=runner.current_name()))
        if mtype == "tap_beat":
            analyzer.register_tap()
            return _ok()
        if mtype == "pad":
            try:
                analyzer.register_pad(int(data.get("id", -1)))
            except (TypeError, ValueError):
                return _err("bad pad id %r" % data.get("id"))
            return _ok()
        if mtype == "toggle_mode":
            return _ok(effect=runner.toggle_mode())
        if mtype == "dmx_scene":
            if dmx_show is None:
                return _err("DMX disabled")
            name = str(data.get("name", ""))
            ok = dmx_show.set_scene(name)
            return (_ok(dmx_scene=dmx_show.current_scene()) if ok
                    else _err("unknown scene %r" % name,
                              dmx_scene=dmx_show.current_scene()))
        if mtype == "set_audio_source":
            src = str(data.get("source", ""))
            ok = capture.set_source(src)
            return (_ok(audio_source=capture.source) if ok
                    else _err("unknown audio source %r" % src,
                              audio_source=capture.source))
        if mtype == "set_triangle":
            r = runner.set_triangle_enabled(bool(data.get("enabled", True)))
            return (_ok(triangle_on=runner.triangle_enabled()) if r is not None
                    else _err("no triangle configured",
                              triangle_on=runner.triangle_enabled()))
        if mtype == "set_triangle_dim":
            r = runner.set_triangle_dim(data.get("v", 1.0))
            return (_ok(triangle_dim=runner.triangle_dim()) if r is not None
                    else _err("no triangle configured",
                              triangle_dim=runner.triangle_dim()))
        if mtype == "relock":
            if songlock is None:
                return _err("songlock not running")
            # TIMECODE §2: manual relock is one of the hard lock's four
            # exits, and it has to be BOTH — releasing the tracker while a
            # hard lock kept conducting the old show off its own grid clock
            # is exactly the split brain the operator pressed this to end.
            if director is not None:
                try:
                    director.timecode_release("manual relock")
                except Exception:  # noqa: BLE001 - an older Director
                    pass
            return _ok() if songlock.relock() else _err("songlock not running")
        if mtype == "manual_drop" and data.get("seq") in (None, "", 0):
            # The v1 contract: no sequence = the D key, unchanged.
            analyzer.register_manual_drop()
            runner.trigger_drop()
            if director is not None:
                director.register_manual_drop()
            return _ok()

        if mtype == "desk":
            return desk(data, source, _ok, _err)

        # ── everything below needs the show layer ────────────────────
        if director is None:
            return _no_dir()

        if mtype == "set_dmx_mode":
            mode = str(data.get("mode", "")).lower()
            return (_ok() if director.set_mode(mode)
                    else _err("unknown mode %r (auto|manual)" % mode))
        if mtype == "set_mover_override":
            scene = _auto_name(data.get("scene"))
            return (_ok() if director.set_mover_override(scene)
                    else _err("unknown mover scene/program %r"
                              % data.get("scene")))
        if mtype == "set_laser_override":
            cue = _auto_name(data.get("cue"))
            return (_ok() if director.set_laser_override(cue)
                    else _err("unknown laser cue %r" % data.get("cue")))
        if mtype == "set_led_override":
            if not hasattr(director, "set_led_override"):
                return None
            prog = _auto_name(data.get("program", data.get("name")))
            return (_ok() if director.set_led_override(prog)
                    else _err("unknown LED program %r"
                              % data.get("program", data.get("name"))))
        if mtype == "arm_lasers":
            director.arm_lasers(bool(data.get("armed", False)))
            return _ok()
        if mtype == "set_master":
            director.set_master(data.get("v", 1.0))
            return _ok()
        if mtype == "panic":
            if source == "apc":
                # RE + BUSKING §3: PANIC has NO APC binding. The bridge's map
                # does not carry one; this is the second lock on that door.
                log.warning("PANIC refused from the APC surface (no binding)")
                return _err("PANIC is not bound on this surface")
            director.panic()
            return _ok()
        if mtype == "resume":
            director.resume()
            return _ok()
        if mtype == "force_look":
            look = _auto_name(data.get("look", data.get("name")))
            return (_ok() if director.force_look(look)
                    else _err("unknown look %r" % data.get("look")))
        if mtype == "force_palette":
            name = _auto_name(data.get("name", data.get("palette")))
            return (_ok() if director.force_palette(name)
                    else _err("unknown palette %r" % data.get("name")))
        if mtype == "set_arc":
            ok = director.set_night_arc(_auto_name(data.get("v")))
            return (_ok() if ok
                    else _err("bad night arc %r (0..1 or 'auto')"
                              % data.get("v")))
        if mtype == "bigdrop":
            if not hasattr(director, "big_drop"):
                return None
            r = director.big_drop()
            if r.get("ok") and r.get("action") == "fire":
                analyzer.register_manual_drop()
                runner.trigger_drop()
            return {"ok": bool(r.get("ok")), "error": str(r.get("error", "")),
                    "bigdrop": str(r.get("action", ""))}

        # ── v4 busk layer (BUSKING §1.3-1.9) ─────────────────────────
        if mtype in ("manual_drop", "drop"):
            if not hasattr(director, "busk_drop"):
                return None
            r = director.busk_drop(data.get("seq", 1))
            if r.get("ok") and r.get("action") == "fire":
                # Same rule as BIG DROP: the analyzer's LED overlay and the
                # Director's room envelope fire together, or the ceiling
                # argues with the movers about when the drop was.
                analyzer.register_manual_drop()
                runner.trigger_drop()
            return {"ok": bool(r.get("ok")), "error": str(r.get("error", "")),
                    "seq": int(r.get("seq", 0)),
                    "action": str(r.get("action", ""))}
        if mtype == "momentary":
            if not hasattr(director, "momentary"):
                return None
            # `press` disambiguates the operator's press edge from the 5 Hz
            # keepalive (BUSKING §1.3): a keepalive that races the dead-man
            # re-establishes the hold but must never re-fire BIG DROP or
            # re-arm the gasp. Absent (legacy client) = None = old behaviour.
            press = data.get("press")
            r = director.momentary(data.get("name"), bool(data.get("on", False)),
                                   source=source,
                                   press=None if press is None else bool(press))
            if r.get("bigdrop") == "fire":
                # The r1 DROP pad took the full drop path: the analyzer's LED
                # overlay and the Director's room envelope fire together, the
                # same rule /manual_drop and /show/bigdrop already follow.
                analyzer.register_manual_drop()
                runner.trigger_drop()
            return {"ok": bool(r.get("ok")), "error": str(r.get("error", "")),
                    "name": str(r.get("name", "")), "on": bool(r.get("on",
                                                                    False)),
                    "held": list(r.get("busk", {}).get("held", []))}
        if mtype in ("release_momentaries", "momentary_release_all"):
            if not hasattr(director, "release_momentaries"):
                return None
            # A surface saying "I am going away": release what IT held. No
            # source = the unconditional everything-off.
            who = data.get("source", source if data.get("mine") else None)
            names = director.release_momentaries(who or None,
                                                 why=str(data.get("why", ""))
                                                 or "requested")
            return _ok(released=names)
        if mtype == "moment":
            if not hasattr(director, "busk_moment"):
                return None
            r = director.busk_moment(str(data.get("name", "")))
            return {"ok": bool(r.get("ok")), "error": str(r.get("error", "")),
                    "name": str(r.get("name", ""))}
        if mtype == "set_pose":
            if not hasattr(director, "set_pose"):
                return None
            pose = _auto_name(data.get("pose", data.get("name")))
            return (_ok() if director.set_pose(pose)
                    else _err("unknown or unavailable pose %r"
                              % data.get("pose", data.get("name"))))
        if mtype == "set_dim":
            if not hasattr(director, "set_dim"):
                return None
            surface = str(data.get("surface", ""))
            return (_ok() if director.set_dim(surface, data.get("v", 1.0))
                    else _err("bad dim %r/%r" % (surface, data.get("v"))))
        if mtype == "set_strobe_rate":
            if not hasattr(director, "set_strobe_rate"):
                return None
            return (_ok() if director.set_strobe_rate(data.get("v", 1.0))
                    else _err("bad strobe rate %r" % data.get("v")))
        if mtype == "set_speed":
            if not hasattr(director, "set_speed"):
                return None
            return (_ok() if director.set_speed(data.get("v", 1.0))
                    else _err("bad speed %r" % data.get("v")))

        # ── v4.3 JAM layer (BUSKING §5) ───────────────────────────────
        if mtype == "jam":
            if not hasattr(director, "jam_pad"):
                return None
            press = data.get("press")
            r = director.jam_pad(data.get("alt"),
                                 bool(data.get("on", False)), source=source,
                                 press=None if press is None else bool(press))
            return {"ok": bool(r.get("ok")), "error": str(r.get("error", "")),
                    "alt": int(r.get("alt", 0) or 0),
                    "on": bool(r.get("on", False)),
                    "tapped": bool(r.get("tapped", False))}
        if mtype == "jam_fixture":
            if not hasattr(director, "jam_fixture"):
                return None
            press = data.get("press")
            r = director.jam_fixture(data.get("fixture", data.get("name")),
                                     bool(data.get("on", False)),
                                     source=source,
                                     press=None if press is None else bool(press))
            return {"ok": bool(r.get("ok")), "error": str(r.get("error", "")),
                    "fixture": str(r.get("fixture", "")),
                    "on": bool(r.get("on", False)),
                    "tapped": bool(r.get("tapped", False))}
        if mtype == "jam_flash":
            if not hasattr(director, "jam_flash"):
                return None
            r = director.jam_flash(data.get("fixture", data.get("name")))
            return {"ok": bool(r.get("ok")), "error": str(r.get("error", "")),
                    "fixture": str(r.get("fixture", ""))}
        if mtype == "jam_solo":
            if not hasattr(director, "jam_solo"):
                return None
            r = director.jam_solo(data.get("fixture", data.get("name")),
                                  clear=True if data.get("clear") else None)
            return {"ok": bool(r.get("ok")), "error": str(r.get("error", "")),
                    "fixture": str(r.get("fixture", "")),
                    "floor_solo": bool(r.get("floor_solo", False))}
        if mtype == "jam_clear":
            if not hasattr(director, "jam_clear"):
                return None
            r = director.jam_clear()
            return {"ok": bool(r.get("ok")), "error": str(r.get("error", ""))}
        return None

    # ── APC bridge (BUSKING §1.11; TEAM B ships apc.bridge) ───────────
    def start_apc_bridge() -> None:
        """Construct and start the bridge from the one signature Team B
        ships, and fail SOFT in every direction: APC_ENABLED off, no apc
        package, no python-rtmidi, no device, a device another process
        already holds, or a constructor that raises — each one logs a line
        and leaves the show exactly as it was. A MIDI surface is a
        convenience; the show is not allowed to depend on one."""
        if not bool(getattr(cfg, "APC_ENABLED", True)):
            log.info("APC bridge disabled (APC_ENABLED = False).")
            return
        new = choreo_live.current is not None       # the desk (choreo/desk.py) has its own layout: apc/desk.py
        if director is None and not new:
            log.info("APC bridge not started: no Director to drive.")
            return
        try:
            if new:
                from apc.desk import DeskThread as ApcBridgeThread
            else:
                from apc.bridge import ApcBridgeThread
        except Exception as e:  # noqa: BLE001 - optional package
            log.info("APC bridge unavailable (%s); show unchanged.", e)
            return
        try:
            th = ApcBridgeThread(
                # The bridge's own commands are tagged at the seam, so the
                # Director can release ITS momentaries on unplug and refuse
                # the one thing this surface may never do.
                dispatch=lambda c: dispatch_command(c, source="apc"),
                state=desk_state if new else bridge_state, cfg=cfg)
            th.start()
        except Exception as e:  # noqa: BLE001 - a MIDI toy is not the show
            log.warning("APC bridge failed to start (%s); show unchanged.", e)
            return
        apc_bridge[0] = th
        log.info("APC bridge constructed and started.")

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        log.info("Dashboard server up.")
        start_apc_bridge()
        try:
            yield
        finally:
            th = apc_bridge[0]
            if th is not None:
                try:
                    th.stop()
                except Exception:  # noqa: BLE001
                    pass
            # Nothing may be left held over a server that is going away.
            if director is not None and hasattr(director, "release_momentaries"):
                director.release_momentaries(None, why="server shutdown")
            log.info("Dashboard server shutting down.")

    app = FastAPI(lifespan=lifespan)
    # Test/embedding seam: the suites drive these directly instead of
    # standing up a socket (tests/test_busk.py), and they are the same
    # objects every adapter above uses — there is no second implementation
    # to drift.
    app.state.dispatch_command = dispatch_command
    app.state.show_state = show_state
    app.state.busk_block = busk_block
    app.state.bridge_state = bridge_state
    app.state.desk_state = desk_state
    app.state.apc_bridge = apc_bridge

    @app.get("/")
    async def index():
        return FileResponse(dash_dir / "live" / "index.html", headers={"Cache-Control": "no-cache"})

    @app.get("/old")
    async def old_index():              # authored shows, lasers, calibration
        return FileResponse(dash_dir / "index.html")

    mimetypes.add_type("text/javascript", ".js")    # some Windows registries say text/plain: no page then
    app.mount("/live", StaticFiles(directory=dash_dir / "live"))

    @app.get("/desk/catalogue")
    async def desk_catalogue():
        return choreo_live.catalogue() if choreo_live.current is not None else {}

    @app.get("/desk")
    async def desk_now():
        return desk_state()

    @app.post("/desk")
    async def desk_do(data: dict):
        return dispatch_command({**data, "type": "desk"}, source="rest")

    @app.websocket("/ws/desk")
    async def desk_stream(ws: WebSocket):
        """State out thirty times a second, commands in as they come."""
        origin = ws.headers.get("origin", "")
        if origin and origin.split("//")[-1] != ws.headers.get("host"):
            return await ws.close(1008)         # some other website
        await ws.accept()
        who = "desk:%d" % id(ws)

        async def listen():
            while True:
                data = await ws.receive_json()
                if isinstance(data, dict):
                    r = dispatch_command({**data, "type": "desk"}, source=who)
                    if r and not r["ok"]:
                        await ws.send_json({"error": r["error"]})
        ear = asyncio.create_task(listen())
        try:
            while not ear.done():
                await ws.send_json(desk_state())
                await asyncio.sleep(1 / 30)
        except (WebSocketDisconnect, RuntimeError):
            pass
        finally:
            ear.cancel()
            if choreo_live.current is not None:
                choreo_live.current.desk.leave(who)

    @app.get("/status")
    async def status():
        s = shared.snapshot()
        return {
            "effect": runner.current_name(),
            "available_effects": list(EFFECTS.keys()) + ["wled_builtin"],
            "wled_reachable": wled.reachable(),
            "triangle_available": triangle_wled is not None,
            "triangle_on": runner.triangle_enabled(),
            "triangle_dim": round(float(runner.triangle_dim()), 4),
            "triangle_reachable": triangle_wled.reachable() if triangle_wled else None,
            "bpm": s.bpm,
            "confidence": s.confidence,
            "dmx_enabled": dmx_show is not None,
            "dmx_scenes": dmx_show.scene_list() if dmx_show else [],
            "dmx_scene": dmx_show.current_scene() if dmx_show else None,
            # Liveness of the DMX thread itself. Without this the dashboard
            # cannot tell a running show from a frozen rig: an Art-Net node
            # holds its last frame, so a dead thread looks identical to a
            # still look until someone walks over and watches the movers.
            "dmx_health": (dmx_show.status()
                           if hasattr(dmx_show, "status") else None),
            "show": show_full(),
        }

    # ══════════════════════════════════════════════════════════════════
    # REST adapters. Every one of them is a THIN shell over
    # dispatch_command: the semantics live there, once, so a REST click and
    # a WS message and an APC pad cannot drift apart. The reply SHAPES are
    # unchanged from v3 (show_reply carries the live resulting state) —
    # the dashboard's echo reconciliation reads them verbatim.
    # ══════════════════════════════════════════════════════════════════
    def rest(cmd: dict, error: str = "") -> dict:
        """Dispatch + the standard /show/* reply. An unknown command (None)
        is a server that predates the caller's surface, reported as such."""
        r = dispatch_command(cmd, source="rest")
        if r is None:
            return show_reply(False, error or "unsupported command %r"
                              % cmd.get("type"))
        return show_reply(bool(r.get("ok")), str(r.get("error", "")) or error)

    @app.post("/manual_drop")
    async def manual_drop():
        # Mirrors into the Director so ONE drop envelope drives the movers,
        # the lasers and the LEDs instead of the LED overlay running alone.
        r = dispatch_command({"type": "manual_drop"}, source="rest")
        return {"ok": bool(r and r.get("ok"))}

    # ── Show director (SHOW_ARCHITECTURE section 6) ──────────────────────
    @app.post("/show/mode/{mode}")
    async def show_mode(mode: str):
        if director is None:
            return no_director()
        return rest({"type": "set_dmx_mode", "mode": str(mode).lower()},
                    f"unknown mode {mode!r} (auto|manual)")

    @app.post("/show/arm/{state}")
    async def show_arm(state: str):
        if director is None:
            return no_director()
        return rest({"type": "arm_lasers", "armed": _flag(state)})

    @app.post("/show/panic")
    async def show_panic():
        if director is None:
            return no_director()
        return rest({"type": "panic"})

    @app.post("/show/resume")
    async def show_resume():
        if director is None:
            return no_director()
        return rest({"type": "resume"})

    @app.post("/show/master/{v}")
    async def show_master(v: str):
        if director is None:
            return no_director()
        try:
            level = float(v)
        except (TypeError, ValueError):
            return show_reply(False, f"bad master value {v!r}")
        return rest({"type": "set_master", "v": level})

    @app.post("/show/arc/{v}")
    async def show_arc(v: str):
        """Night-arc override: a 0..1 float pins it, 'auto' returns it to the
        wall-clock schedule (TEAM S3, SONGBRAIN 3)."""
        if director is None:
            return no_director()
        return rest({"type": "set_arc", "v": v},
                    f"bad night arc {v!r} (0..1 or 'auto')")

    @app.post("/show/bigdrop")
    async def show_bigdrop():
        """BIG DROP (TEAM A v4 — CHOREOGRAPHY 8.3, RC rec 5). During a live
        drop envelope: +16 bars of sustain, escalation +1, an immediate
        SWITCH arrival. Outside one: the full drop path, mirroring
        /manual_drop (the D-key contract) so the analyzer's LED overlay and
        the Director's room-wide envelope fire together. Debounced 2 s
        inside the Director (wall-clock gate); it never buys strobe the
        profile refused and never arms a gasp."""
        if director is None or not hasattr(director, "big_drop"):
            return no_director()
        r = dispatch_command({"type": "bigdrop"}, source="rest") or {}
        reply = show_reply(bool(r.get("ok")), str(r.get("error", "")))
        reply["bigdrop"] = str(r.get("bigdrop", ""))
        return reply

    @app.post("/show/relock")
    async def show_relock():
        """Manual RE-SEARCH (SONGBRAIN §3, sticky lock). Always available:
        under LOCK_MODE="sticky" the tracker will not let a lock go on its
        own until the song ends, so the operator needs one button that says
        "you are wrong, look again". Clears any hold and forces a fresh
        SEARCH on the next tick (~0.25 s)."""
        if songlock is None:
            return {"ok": False, "error": "songlock not running",
                    "show": show_state(live=True)}
        return rest({"type": "relock"}, "songlock not running")

    @app.post("/show/look/{name}")
    async def show_look(name: str):
        if director is None:
            return no_director()
        return rest({"type": "force_look", "look": name},
                    f"unknown look {name!r}")

    @app.post("/show/palette/{name}")
    async def show_palette(name: str):
        if director is None:
            return no_director()
        return rest({"type": "force_palette", "name": name},
                    f"unknown palette {name!r}")

    @app.post("/show/mover/{scene}")
    async def show_mover(scene: str):
        if director is None:
            return no_director()
        return rest({"type": "set_mover_override", "scene": scene},
                    f"unknown mover scene/program {scene!r}")

    @app.post("/show/laser/{cue}")
    async def show_laser(cue: str):
        if director is None:
            return no_director()
        return rest({"type": "set_laser_override", "cue": cue},
                    f"unknown laser cue {cue!r}")

    # ══════════════════════════════════════════════════════════════════
    # TIMECODE endpoints (TIMECODE.md §3). Read-only status, the bench
    # preview, and the manual exit. Ordered so the literal paths are
    # declared BEFORE /show/timecode/{song}/... — FastAPI matches in
    # declaration order and would otherwise read "release" as a song name.
    # ══════════════════════════════════════════════════════════════════
    @app.get("/show/timecode")
    async def show_timecode():
        """What is loaded, what is conducting — and, when nothing is, WHY.

        Every show carries its ARM STATE: the strings it answers to (raw and
        normalised), whether it CAN hard-lock tonight, and what confirm_n
        costs it before it can. `matching` marks the one the live title
        resolves to through the Director's own rule, so `curl` alone
        distinguishes "no show for this song" from "the show is right there
        and the names miss by a prefix"."""
        if director is None:
            return no_director()
        title, song_id = _tc_live_id()
        shows = []
        try:
            for s in director.timecode_shows():
                row = {
                    "song": s.song, "file": Path(s.path).name,
                    "source_file": s.source_file,
                    "bpm": s.bpm, "downbeat0_s": s.downbeat0_s,
                    "beats_per_bar": s.beats_per_bar,
                    "cues": len(s.cues), "anchors": len(s.anchors),
                    "confirm_n": s.confirm_n, "tol_ms": s.tol_ms,
                    "duration_s": s.duration_s,
                    "expectations": s.expectations is not None,
                }
                row["arm"] = _tc_show_arm(s)
                try:
                    row["matching"] = bool(title) and bool(
                        s.matches(title, song_id))
                except Exception:  # noqa: BLE001
                    row["matching"] = None
                shows.append(row)
        except Exception as e:  # noqa: BLE001
            return {"ok": False, "error": str(e), "show": show_state()}
        tc_block = timecode_block()
        return {"ok": True, "timecode": tc_block, "shows": shows,
                # Hoisted out of the block so a curl reads it without
                # digging, and so a WHY-NOT is impossible to miss here.
                "why_not": tc_block.get("why_not"),
                # The LEFT side of every identity comparison above.
                "playing": {"title": title, "song_id": song_id,
                            "normalised": _tc_norm(title)},
                "armable": sum(1 for r in shows if r["arm"]["armable"])}

    @app.get("/show/timecode/{song}/cues")
    async def show_timecode_cues(song: str):
        """The authored cue list, as loaded — the bench's copy of the paper
        cue sheet (docs/shows/<song>_show.md is the human one)."""
        if director is None:
            return no_director()
        show = director.timecode_show(song)
        if show is None:
            return {"ok": False, "error": "no show file for %r" % song}
        return {"ok": True, "song": show.song,
                "anchors": [{"t": a.t, "note": a.note} for a in show.anchors],
                "cues": [{"i": c.i, "t_s": round(c.t_s, 4), "bar": c.bar,
                          "beat16": c.beat16, "off_grid": c.off_grid,
                          "label": c.label, "track": c.track,
                          "action": c.action, "params": dict(c.params),
                          "dur": c.dur, "state": c.is_state}
                         for c in show.cues]}

    @app.post("/show/timecode/release")
    async def show_timecode_release():
        """One of §2's four exits, by hand: hand every authored pin back to
        auto and let the generative show take the room again."""
        if director is None:
            return no_director()
        ok = bool(director.timecode_release("operator"))
        return {"ok": ok, "error": "" if ok else "no timecode show running",
                "timecode": timecode_block(), "show": show_state(live=True)}

    @app.post("/show/timecode/{song}/preview/{t}")
    async def show_timecode_preview(song: str, t: float):
        """Bench preview (§3): dispatch the authored scene at `t` seconds —
        every state cue up to there, plus the one-shots within
        TIMECODE_PREVIEW_TOL_S of it. Runs on the tick thread; the reply is
        what the file says will fire."""
        if director is None:
            return no_director()
        r = director.timecode_preview(song, t)
        r["show"] = show_state(live=True)
        return r

    # ══════════════════════════════════════════════════════════════════
    # v4 BUSK endpoints (BUSKING §1.3-1.9). Same shell, same authority
    # path, same reply shape — every one of them is the exact twin of a WS
    # command, which is what lets a WS-down tablet keep busking over plain
    # HTTP and the two surfaces stay identical.
    # ══════════════════════════════════════════════════════════════════
    @app.post("/show/led/{program}")
    async def show_led(program: str):
        """LED ceiling override: a program name pins it, 'auto' hands the
        ceiling back to the look's own ring (mover/laser grammar verbatim)."""
        if director is None:
            return no_director()
        return rest({"type": "set_led_override", "program": program},
                    f"unknown LED program {program!r}")

    @app.post("/show/flash/{name}/{state}")
    async def show_flash(name: str, state: str, press: str | None = None):
        """Momentary carrier hold/release — the REST twin of the WS
        `momentary` command, and the keepalive too: a client without a
        socket re-POSTs /1 at BUSK_KEEPALIVE_HZ while the button is down and
        the Director's dead-man releases it the moment those stop.

        `?press=1` marks the operator's press edge, `?press=0` a keepalive
        (which may re-establish a dead-manned hold but never re-fires the
        press actions); absent = legacy client = press-on-fresh."""
        if director is None:
            return no_director()
        cmd = {"type": "momentary", "name": name, "on": _flag(state)}
        if press is not None:
            cmd["press"] = _flag(press)
        r = dispatch_command(cmd, source="rest")
        if r is None:
            return show_reply(False, "momentary layer unavailable")
        reply = show_reply(bool(r.get("ok")), str(r.get("error", "")))
        reply["held"] = list(r.get("held", []))
        return reply

    # ── v4.3 JAM layer REST twins (BUSKING §5). /show/jam/clear MUST be
    # declared before /show/jam/{alt}/{state} or FastAPI would try to parse
    # "clear" as an altitude. The tap/hold pads carry the same press/
    # keepalive grammar the momentaries do.
    @app.post("/show/jam/clear")
    async def show_jam_clear():
        """jam-clear (r2 col8): wipe the echo loop + teaching buffer."""
        if director is None:
            return no_director()
        r = dispatch_command({"type": "jam_clear"}, source="rest")
        if r is None:
            return show_reply(False, "jam layer unavailable")
        return show_reply(bool(r.get("ok")), str(r.get("error", "")))

    @app.post("/show/jam/{alt}/{state}")
    async def show_jam(alt: str, state: str, press: str | None = None):
        """JAM ROW pad (BUSKING §5.1): /1 on press (re-POST at
        BUSK_KEEPALIVE_HZ while held), /0 on release. A release inside
        JAM_HOLD_MS is the TAP (16th-quantized impact); a longer hold is
        the altitude's sustained form, dead-man rules and all."""
        if director is None:
            return no_director()
        cmd = {"type": "jam", "alt": alt, "on": _flag(state)}
        if press is not None:
            cmd["press"] = _flag(press)
        r = dispatch_command(cmd, source="rest")
        if r is None:
            return show_reply(False, "jam layer unavailable")
        reply = show_reply(bool(r.get("ok")), str(r.get("error", "")))
        reply["alt"] = int(r.get("alt", 0) or 0)
        reply["tapped"] = bool(r.get("tapped", False))
        return reply

    @app.post("/show/fixture/flash/{name}")
    async def show_fixture_flash(name: str):
        """Tap-only per-fixture flash (the r6 floor-line flash pad)."""
        if director is None:
            return no_director()
        r = dispatch_command({"type": "jam_flash", "fixture": name},
                             source="rest")
        if r is None:
            return show_reply(False, "jam layer unavailable")
        return show_reply(bool(r.get("ok")), str(r.get("error", "")))

    @app.post("/show/fixture/solo/{name}")
    async def show_fixture_solo(name: str):
        """The r6 floor-solo TOGGLE (a pin, not a hold)."""
        if director is None:
            return no_director()
        r = dispatch_command({"type": "jam_solo", "fixture": name},
                             source="rest")
        if r is None:
            return show_reply(False, "jam layer unavailable")
        reply = show_reply(bool(r.get("ok")), str(r.get("error", "")))
        reply["floor_solo"] = bool(r.get("floor_solo", False))
        return reply

    @app.post("/show/fixture/{name}/{state}")
    async def show_fixture(name: str, state: str, press: str | None = None):
        """Per-fixture pad (§5 rows r4-r6): TAP = beat-quantized flash on
        THAT head, HOLD = solo-hold with the room dimmed 0.3 around it.
        Same press/keepalive grammar as /show/flash."""
        if director is None:
            return no_director()
        cmd = {"type": "jam_fixture", "fixture": name, "on": _flag(state)}
        if press is not None:
            cmd["press"] = _flag(press)
        r = dispatch_command(cmd, source="rest")
        if r is None:
            return show_reply(False, "jam layer unavailable")
        reply = show_reply(bool(r.get("ok")), str(r.get("error", "")))
        reply["tapped"] = bool(r.get("tapped", False))
        return reply

    @app.post("/show/drop/{seq}")
    async def show_drop(seq: str):
        """Drop sequences 1-8 (BUSKING §1.4). The reply's `action` says what
        the press did: fire (a full drop path), switch (an arc change inside
        a live envelope), extend (the BIG DROP alias) or dark (unauthored)."""
        if director is None:
            return no_director()
        r = dispatch_command({"type": "drop", "seq": seq}, source="rest")
        if r is None:
            return show_reply(False, "drop sequences unavailable")
        reply = show_reply(bool(r.get("ok")), str(r.get("error", "")))
        reply["seq"] = int(r.get("seq", 0))
        reply["action"] = str(r.get("action", ""))
        return reply

    @app.post("/show/moment/{name}")
    async def show_moment(name: str):
        """One-shot from the room vocabulary, quantized to the next beat and
        refused during a drop tail (afterglow discipline)."""
        if director is None:
            return no_director()
        return rest({"type": "moment", "name": name},
                    f"unknown moment {name!r}")

    @app.post("/show/pose/{name}")
    async def show_pose(name: str):
        """Held pose under the running program's intensity; 'auto' clears."""
        if director is None:
            return no_director()
        return rest({"type": "set_pose", "pose": name},
                    f"unknown or unavailable pose {name!r}")

    @app.post("/show/dim/{surface}/{v}")
    async def show_dim(surface: str, v: str):
        """Per-surface dim (movers|lasers|ceiling), 0..1. Multiplicative
        under the grand master — panic still wins."""
        if director is None:
            return no_director()
        return rest({"type": "set_dim", "surface": surface, "v": v},
                    f"bad dim {surface!r}/{v!r}")

    @app.post("/show/strobe_rate/{v}")
    async def show_strobe_rate(v: str):
        if director is None:
            return no_director()
        return rest({"type": "set_strobe_rate", "v": v},
                    f"bad strobe rate {v!r}")

    @app.post("/show/speed/{v}")
    async def show_speed(v: str):
        if director is None:
            return no_director()
        return rest({"type": "set_speed", "v": v}, f"bad speed {v!r}")

    @app.post("/dmx_scene/{name}")
    async def dmx_scene(name: str):
        r = dispatch_command({"type": "dmx_scene", "name": name},
                             source="rest") or {}
        if dmx_show is None:
            return {"ok": False, "error": "DMX disabled"}
        return {"ok": bool(r.get("ok")), "dmx_scene": dmx_show.current_scene()}

    @app.post("/effect/{name}")
    async def set_effect(name: str):
        r = dispatch_command({"type": "set_effect", "name": name},
                             source="rest") or {}
        return {"ok": bool(r.get("ok")), "effect": runner.current_name()}

    @app.post("/audio_source/{source}")
    async def set_audio_source(source: str):
        r = dispatch_command({"type": "set_audio_source", "source": source},
                             source="rest") or {}
        return {"ok": bool(r.get("ok")), "audio_source": capture.source}

    @app.post("/triangle/{state}")
    async def set_triangle(state: str):
        r = dispatch_command({"type": "set_triangle", "enabled": _flag(state)},
                             source="rest") or {}
        return {"ok": bool(r.get("ok")),
                "triangle_on": runner.triangle_enabled()}

    @app.post("/show/triangle_dim/{v}")
    async def set_triangle_dim(v: str):
        """Operator dim for the booth triangle, 0..1. Lives in the /show/
        namespace because it is an operator LEVEL like /show/master — but it
        is answered by the EffectRunner, not the Director: the triangle is
        driven with or without a show layer, so this must work with or without
        one too (no no_director() guard, on purpose)."""
        try:
            level = float(v)
        except (TypeError, ValueError):
            return {"ok": False, "error": f"bad triangle dim {v!r}",
                    "triangle_dim": runner.triangle_dim()}
        r = dispatch_command({"type": "set_triangle_dim", "v": level},
                             source="rest") or {}
        return {"ok": bool(r.get("ok")),
                "error": str(r.get("error", "")),
                "triangle_dim": runner.triangle_dim()}

    # A busking burst is a two-handed pad roll: eight commands can land
    # inside one 33 ms frame. Draining ONE per frame queued them ~33 ms
    # apart, which at gig tempo reads as a broken surface (RF risk). This is
    # the ceiling on one frame's drain — high enough that no human burst
    # reaches it, low enough that a runaway client cannot starve the sender.
    WS_DRAIN_MAX = 64

    @app.websocket("/ws")
    async def ws_stream(ws: WebSocket):
        await ws.accept()
        loop = asyncio.get_running_loop()
        q: asyncio.Queue = asyncio.Queue(maxsize=4)
        # This connection's identity, for the momentary layer: when it goes
        # away, whatever IT held is released at once (BUSKING §3) — without
        # touching what another surface is holding, and without waiting out
        # the dead-man that would have caught it anyway.
        src = "ws:%d" % id(ws)

        # Bridge thread-side state updates into this asyncio queue.
        def push(state: AudioState):
            try:
                loop.call_soon_threadsafe(q.put_nowait, state)
            except RuntimeError:
                pass

        # We don't add `push` to the listeners list (listeners are asyncio
        # queues), so poll snapshot at DASHBOARD_WS_FPS instead.
        period = 1.0 / cfg.DASHBOARD_WS_FPS

        # ── Inbound: ONE reader task feeding a local queue ─────────────
        # The old loop read exactly one message per frame (a wait_for on
        # receive_text doubled as the pacer), so a burst queued up at ~33 ms
        # per command. A dedicated reader takes them the instant they land
        # and the frame body drains the whole queue, which is what makes a
        # two-handed pad roll arrive as a chord instead of an arpeggio.
        inbox: asyncio.Queue = asyncio.Queue(maxsize=256)

        async def reader() -> None:
            while True:
                msg = await ws.receive_text()
                if inbox.full():
                    # A flood must cost the OLDEST commands, never the
                    # newest: the last thing the operator did is the thing
                    # that matters, and the socket must not block.
                    try:
                        inbox.get_nowait()
                    except asyncio.QueueEmpty:
                        pass
                inbox.put_nowait(msg)

        rx = asyncio.create_task(reader())
        try:
            while True:
                s = shared.snapshot()
                payload = {
                    "ts": time.time(),
                    "sample_raw": s.sample_raw,
                    "sample_smth": s.sample_smth,
                    "sample_peak": s.sample_peak,
                    "fft_bands": [int(b) for b in s.fft_bands],
                    "fft_magnitude": s.fft_magnitude,
                    "fft_major_peak": s.fft_major_peak,
                    "is_beat": bool(s.is_beat),
                    "is_aubio_beat": bool(s.is_aubio_beat),
                    "is_kick": bool(s.is_kick),
                    "is_snare": bool(s.is_snare),
                    "is_hat": bool(s.is_hat),
                    "is_energy_beat": bool(s.is_energy_beat),
                    "is_tap_beat": bool(s.is_tap_beat),
                    "is_predicted_beat": bool(s.is_predicted_beat),
                    "beat_phase": s.beat_phase,
                    "bpm": s.bpm,
                    "confidence": s.confidence,
                    "bpm_source": s.bpm_source,
                    "grid_confidence": s.grid_confidence,
                    "aubio_bpm": s.aubio_bpm,
                    "section": s.section,
                    "build_intensity": s.build_intensity,
                    # Age-based so a 30 fps consumer can't miss the one-frame
                    # event; the dashboard's flash handler is idempotent.
                    "is_drop": bool(s.last_drop_t > 0
                                    and time.perf_counter() - s.last_drop_t < 0.15),
                    "beat_in_bar": int(s.beat_in_bar),
                    "kick_prob": s.kick_prob,
                    "hat_prob": s.hat_prob,
                    "drop_prob": s.drop_prob,
                    # What the head thought of the LAST drop (0 = it wasn't the
                    # head's — heuristic or manual). This is the number the
                    # Director grades ceremony on, so it has to be visible
                    # while confirming the head on the live path (gate G8).
                    "last_drop_conf": s.last_drop_conf,
                    "energy_low": s.energy_low,
                    "energy_mid": s.energy_mid,
                    "energy_high": s.energy_high,
                    "device_name": s.device_name,
                    "audio_source": s.audio_source,
                    "effect": runner.current_name(),
                    "wled_reachable": wled.reachable(),
                    "triangle_reachable": (triangle_wled.reachable()
                                           if triangle_wled else None),
                    "triangle_available": triangle_wled is not None,
                    "triangle_on": runner.triangle_enabled(),
                    # Operator dim for the triangle alone (not the master).
                    # A scalar, so it rides the 30 Hz payload like the rest.
                    "triangle_dim": round(float(runner.triangle_dim()), 4),
                    # Live show state (null when no Director is running). The
                    # static cue/program/palette/look lists come from /status.
                    "show": show_state(),
                }
                await ws.send_text(json.dumps(payload))
                # Allow command messages to interleave.
                # Pace the frame, then take EVERYTHING that arrived during
                # it — the drain is bounded only by WS_DRAIN_MAX, so a burst
                # lands inside one frame instead of one command per frame.
                await asyncio.sleep(period)
                if rx.done():
                    # The reader is the disconnect detector now.
                    exc = rx.exception()
                    if exc is not None:
                        raise exc
                    raise WebSocketDisconnect(1000)
                for _ in range(WS_DRAIN_MAX):
                    try:
                        msg = inbox.get_nowait()
                    except asyncio.QueueEmpty:
                        break
                    try:
                        data = json.loads(msg)
                    except (json.JSONDecodeError, TypeError, ValueError):
                        continue
                    if not isinstance(data, dict):
                        continue
                    # Commands stay fire-and-forget: the verdict rides the
                    # next status frame, which is what the dashboard's echo
                    # reconciliation has always read.
                    try:
                        dispatch_command(data, source=src)
                    except Exception as e:  # noqa: BLE001 - one bad command
                        #                     must never drop the socket
                        log.debug("WS command %r failed: %s",
                                  data.get("type"), e)
        except WebSocketDisconnect:
            return
        except Exception as e:
            log.debug("WS error: %s", e)
            try:
                await ws.close()
            except Exception:
                pass
        finally:
            rx.cancel()
            # THE disconnect release (BUSKING §3). A hold whose release was
            # lost — tab discarded, tablet asleep, Wi-Fi gone mid-strobe —
            # is exactly the failure the momentary layer exists to make
            # impossible, and the dead-man is the other half of this pair.
            if director is not None and hasattr(director, "release_momentaries"):
                try:
                    director.release_momentaries(src, why="ws disconnect")
                except Exception as e:  # noqa: BLE001
                    log.debug("momentary release on WS close failed: %s", e)

    return app


# ──────────────────────────────────────────────────────────────────────
# DMX supervision
# ──────────────────────────────────────────────────────────────────────
class DMXSupervisor(threading.Thread):
    """Owns the DMXShow thread, watches it, and restarts it when it dies.

    Why this exists: Art-Net nodes hold whatever frame they last received. So
    when the DMX thread stopped, the rig did not go dark and nothing crashed —
    the movers simply FROZE mid-show, holding their last pose, while the
    process stayed up and /status happily reported a running scene. There was
    no signal anywhere that the show had stopped being driven. That is the bug
    the operator saw on the rig as "the movers get stuck".

    Everything the dashboard used to call on DMXShow is proxied here, so the
    app holds the SUPERVISOR rather than a particular thread object: a restart
    swaps the thread underneath without the API layer holding a stale
    reference to a corpse.

    Two failure shapes, deliberately handled differently:
      * DEAD — the thread object has exited. Safe to rebuild immediately
        (rate-limited), because nothing is writing Art-Net any more.
      * STALLED — alive but not shipping frames. We ask it to stop and wait
        for it to actually exit before rebuilding. A wedged thread that never
        honours stop() is left alone and reported DEAD instead: two threads
        writing the same universes would fight over every fixture, which is a
        worse rig than a frozen one.
    """

    def __init__(self, shared, director=None) -> None:
        super().__init__(daemon=True, name="DMXSupervisor")
        self._shared = shared
        self._director = director
        self._stopping = threading.Event()
        self._lock = threading.RLock()
        self._show = None
        self._scene = getattr(cfg, "DMX_DEFAULT_SCENE", "ambient_wash")
        self.restarts = 0
        self.last_restart_t = 0.0        # time.monotonic of the last restart
        self.last_death_t = 0.0          # wall clock, for the dashboard
        self.last_reason = ""
        self._build()                    # raises -> caller runs without DMX

    # ── Lifecycle ─────────────────────────────────────────────────────
    def _build(self) -> None:
        from dmx.show import DMXShow
        show = DMXShow(self._shared, self._director)
        # Carry the operator's current scene across a restart — coming back
        # on the startup default would silently undo their last choice.
        try:
            show.set_scene(self._scene)
        except Exception:  # noqa: BLE001
            pass
        show.start()
        with self._lock:
            self._show = show

    def stop(self) -> None:
        self._stopping.set()
        show = self._show
        if show is not None:
            show.stop()

    # ── Watchdog ──────────────────────────────────────────────────────
    def run(self) -> None:
        poll = float(getattr(cfg, "DMX_WATCHDOG_POLL_S", 1.0))
        while not self._stopping.wait(poll):
            try:
                self._check()
            except Exception:  # noqa: BLE001
                log.exception("DMX watchdog check failed")

    def _check(self) -> None:
        show = self._show
        if show is None:
            self._maybe_restart("never built")
            return
        h = show.health()
        if h.get("stopping"):
            return                        # deliberate shutdown, not a fault
        if h.get("alive") and not h.get("stalled"):
            return
        reason = "thread DEAD" if not h.get("alive") else (
            "STALLED (no frame for %.1fs)" % h.get("frame_age_s", -1.0))
        log.error("=" * 60)
        log.error("DMX SHOW %s - the movers are frozen on their last frame.",
                  reason)
        log.error("  frames=%s faults=%s last_fault=%s",
                  h.get("frames"), h.get("faults"), h.get("last_fault"))
        log.error("=" * 60)
        self.last_death_t = time.time()
        self.last_reason = reason
        show.dump_flight()                # so the NEXT one is diagnosable

        if h.get("alive"):
            # Stalled: ask it to leave, and only rebuild once it really has.
            show.stop()
            for _ in range(20):
                if not show.is_alive():
                    break
                time.sleep(0.1)
            if show.is_alive():
                log.error("DMX thread ignored stop() - NOT starting a second "
                          "writer; the rig stays frozen until restart.")
                return
        self._maybe_restart(reason)

    def _maybe_restart(self, reason: str) -> None:
        gap = float(getattr(cfg, "DMX_RESTART_MIN_INTERVAL_S", 60.0))
        now = time.monotonic()
        if self.last_restart_t and (now - self.last_restart_t) < gap:
            return                        # rate limited: no restart storms
        try:
            self._build()
        except Exception as e:  # noqa: BLE001
            log.error("DMX auto-restart FAILED (%s)", e)
            return
        self.last_restart_t = now
        self.restarts += 1
        log.error("DMX show auto-restarted after %s (restart #%d)",
                  reason, self.restarts)

    # ── Health, for /status and the dashboard chip ────────────────────
    def status(self) -> dict:
        show = self._show
        h = show.health() if show is not None else {}
        alive = bool(h.get("alive"))
        stalled = bool(h.get("stalled"))
        return {
            "ok": alive and not stalled,
            "alive": alive,
            "stalled": stalled,
            "frames": h.get("frames", 0),
            "faults": h.get("faults", 0),
            "frame_age_s": round(float(h.get("frame_age_s", -1.0)), 3),
            "restarts": self.restarts,
            "last_fault": h.get("last_fault"),
            "last_death_t": self.last_death_t or None,
            "last_reason": self.last_reason or None,
        }

    # ── DMXShow facade (what the API layer calls) ─────────────────────
    def set_scene(self, name: str) -> bool:
        show = self._show
        ok = bool(show.set_scene(name)) if show is not None else False
        if ok:
            self._scene = name            # remembered across a restart
        return ok

    def current_scene(self):
        show = self._show
        return show.current_scene() if show is not None else None

    def scene_list(self):
        show = self._show
        if show is not None:
            return show.scene_list()
        from dmx.scenes import SCENE_ORDER
        return SCENE_ORDER

    def current_mover(self):
        show = self._show
        return show.current_mover() if show is not None else None

    def current_cue(self):
        show = self._show
        return show.current_cue() if show is not None else None


# ──────────────────────────────────────────────────────────────────────
# Main
# ──────────────────────────────────────────────────────────────────────
def main() -> int:
    log.info("WLED audio server starting. Target: %s:%d (UDP)",
             cfg.WLED_IP, cfg.WLED_UDP_PORT)
    log.info("Strip layout: %d strips × %d LEDs = %d total",
             cfg.NUM_STRIPS, cfg.LEDS_PER_STRIP, cfg.TOTAL_LEDS)

    audio_q: "queue.Queue[np.ndarray]" = queue.Queue(maxsize=64)     # 0.7 s: a stall must not lose audio
    shared = SharedState()

    listener = None
    if getattr(cfg, "LISTEN_ENGINE", "old") == "new":
        try:
            from listen.service import Listener
            from songbrain.paths import FP_DB_PATH
            listener = Listener(FP_DB_PATH if FP_DB_PATH.exists()
                                and getattr(cfg, "SONGLOCK_ENABLED", True) else None)
        except Exception as e:  # noqa: BLE001 - the old engine still works
            log.error("New listening engine unavailable (%s) — using the old one.", e)

    analyzer = AudioAnalyzer(audio_q, shared, listener)
    capture = AudioCapture(audio_q, analyzer=analyzer, source=cfg.AUDIO_SOURCE)
    sender = UDPSender(shared)
    wled = WLEDController()

    # ── Booth triangle (optional second WLED device) ────────────────────
    triangle_wled: Optional[WLEDController] = None
    triangle_renderer = None
    if getattr(cfg, "TRIANGLE_ENABLED", False):
        try:
            triangle_wled = WLEDController(
                ip=cfg.TRIANGLE_WLED_IP, num_strips=1, label="triangle")
            from effects.triangle import TriangleRenderer
            triangle_renderer = TriangleRenderer(triangle_wled, cfg)
            log.info("Booth triangle enabled → %s (%d LEDs)",
                     cfg.TRIANGLE_WLED_IP, cfg.TRIANGLE_LEDS)
        except Exception as e:
            log.error("Triangle init failed (%s) — continuing without it.", e)
            triangle_wled = None
            triangle_renderer = None

    # ── Show director ("Conductor") ─────────────────────────────────────
    # One musical + creative authority (beat, phrase, energy, drop envelope,
    # look, palette, master, panic) that the LEDs, the triangle, the movers and
    # the lasers all read. Built before the consumers so each can hold on to
    # it; started after the analyzer so its first ticks see real audio.
    director = None
    try:
        from show.director import Director
        director = Director(shared)
    except Exception as e:
        log.error("Show director unavailable (%s) — running unconducted.", e)
        director = None

    # ── SongLock (SONGBRAIN 3): streaming song ID + timeline position ────
    # Its own thread on a decimated tap off the capture — never in the 86 Hz
    # hop path. The Director polls it every tick; without it (no index, no
    # soxr, SONGLOCK_ENABLED=False) the show is exactly v2 reactive.
    songlock = None
    if director is not None and getattr(cfg, "SONGLOCK_ENABLED", True):
        try:
            songlock = (SongLockThread(analyzer) if listener is None
                        else ListenSongThread(listener))
            director.attach_songlock(songlock)
        except Exception as e:
            log.error("SongLock wiring failed (%s) — reactive-only.", e)
            songlock = None

    # ── TIMECODE (TIMECODE.md): the hand-authored show files ────────────
    # docs/shows/*.timecode.json, loaded once at boot. A file that fails
    # validation is logged and skipped — one broken show file must never
    # keep the other one, or the reactive show, off the air.
    #
    # Anchor expectations come from the sidecar when it is fresh; anything
    # missing is measured on a BACKGROUND thread (a 4-minute WAV takes ~2 s,
    # but boot is not the place to spend it) and the registry is re-attached
    # when it lands. Until then the show simply cannot hard-lock, which is
    # the correct failure: no proven position, no cue.
    if director is not None and getattr(cfg, "TIMECODE_ENABLED", True):
        try:
            _timecode_boot(director)
        except Exception as e:  # noqa: BLE001 - never fatal
            log.error("TIMECODE registry unavailable (%s) — the authored "
                      "shows will not run.", e)

    runner = EffectRunner(shared, wled, triangle=triangle_renderer,
                          director=director)
    if listener is not None:
        try:
            chosen = choreo_live.start(listener, director, EFFECTS)
            if chosen:
                runner.set_effect(chosen)
        except Exception:  # noqa: BLE001 - the old show still works
            log.exception("The new choreography is unavailable, using the old one.")
    sender.runner = runner   # let the V2 sender pause itself during Python effects

    try:
        capture.start()
    except Exception as e:
        log.error("Failed to start audio capture: %s", e)
        log.error("Windows needs PyAudioWPatch and a Mac sounddevice: pip install -r requirements.txt")
        return 1

    if listener is not None:
        listener.start()
    analyzer.start()
    sender.start()
    if songlock is not None:
        songlock.start()
    if director is not None:
        director.start()
    runner.start()

    # ── DMX / Art-Net moving-head + laser show (optional) ────────────
    # The app holds the SUPERVISOR, not the DMXShow thread: it proxies the
    # whole scene API and swaps the thread underneath on a restart, so nothing
    # up here can end up holding a reference to a thread that has died.
    dmx_show = None
    if getattr(cfg, "DMX_ENABLED", False):
        try:
            dmx_show = DMXSupervisor(shared, director)
            dmx_show.start()
        except Exception as e:
            log.error("DMX show failed to start (%s) — continuing without it.", e)
            dmx_show = None

    app = make_app(shared, runner, wled, analyzer, capture, dmx_show,
                   triangle_wled, director, songlock)

    import uvicorn  # local import so module import is cheap

    config_uvicorn = uvicorn.Config(
        app,
        host=cfg.DASHBOARD_HOST,
        port=cfg.DASHBOARD_PORT,
        log_level=cfg.LOG_LEVEL.lower(),
        access_log=False,
    )
    server = uvicorn.Server(config_uvicorn)

    try:
        server.run()
    except KeyboardInterrupt:
        log.info("Ctrl-C received, shutting down.")
    finally:
        choreo_live.stop()               # leaves the LED screen dark
        runner.stop()
        sender.stop()
        if songlock is not None:
            songlock.stop()
        if listener is not None:
            listener.stop()
        analyzer.stop()
        wled.stop()
        if triangle_wled is not None:
            triangle_wled.stop()
        capture.stop()
        if dmx_show is not None:
            dmx_show.stop()
        if director is not None:
            # Unlike the other show threads the Director does not shadow
            # Thread._stop, so it is genuinely joinable — wait for it, so the
            # DMX thread's last frames still read a live frame instead of a
            # half-torn one.
            director.stop()
            director.join(timeout=1.0)
        # Brief grace period for threads to exit.
        time.sleep(0.2)
    return 0


if __name__ == "__main__":
    sys.exit(main())
