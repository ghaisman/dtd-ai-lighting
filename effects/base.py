"""
Base classes shared by all effects.

AudioState is the immutable per-frame snapshot of analyzed audio.
Effect is the abstract base every concrete effect inherits from.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

import numpy as np

if TYPE_CHECKING:
    from soundserver import WLEDController  # noqa: F401


@dataclass
class AudioState:
    # Volume / peak
    sample_raw: float = 0.0       # 0–255 instantaneous
    sample_smth: float = 0.0      # 0–255 smoothed (EMA)
    sample_peak: bool = False     # transient detected this frame

    # 16-band FFT, 0–255 each
    fft_bands: np.ndarray = field(default_factory=lambda: np.zeros(16, dtype=np.uint8))
    fft_magnitude: float = 0.0    # sum of band energies
    fft_major_peak: float = 0.0   # dominant freq, Hz (full spectrum — often bass)

    # Melody tracking: strongest spectral peak restricted to the lead/vocal
    # range (~180–4500 Hz), where the full-spectrum peak would lock onto bass.
    melody_freq: float = 0.0      # Hz of the mid-range peak
    melody_mag: float = 0.0       # raw magnitude of that peak (unnormalized)

    # Beat tracking — the canonical "fire on this" signal is `is_beat`.
    # It catches musical beats from any of: kick onset, snare onset, aubio
    # tempo, BPM-locked prediction, manual tap. Hats are tracked separately
    # because they're typically too fast (16th-note rolls) to drive
    # beat-locked visuals.
    is_beat: bool = False              # kick / snare / aubio / predicted / tap
    is_aubio_beat: bool = False        # aubio tempo tracker fired this frame
    is_kick: bool = False              # low-freq onset (~30-250 Hz)
    is_snare: bool = False             # mid-freq onset (~200-2500 Hz)
    is_hat: bool = False               # high-freq onset (~4-16 kHz)
    is_energy_beat: bool = False       # any spectral-flux onset (kick/snare/hat)
    is_tap_beat: bool = False          # user pressed a tap key this frame
    is_predicted_beat: bool = False    # grid-filled by the BeatClock (no onset)
    is_beat_scheduled: bool = False    # set by EffectRunner: predicted beat lands
                                       # within this frame (+ transport latency) —
                                       # fire NOW so the light hits ON the beat
    beat_phase: float = 0.0            # 0..1 position within current beat
    bpm: float = 0.0
    confidence: float = 0.0            # aubio confidence (cross-check)
    bpm_source: str = "clock"          # "clock", "tap", or "audio" (aubio fallback)
    grid_confidence: float = 0.0       # BeatClock lock confidence 0..1
    next_beat_eta_s: float = -1.0      # seconds until next grid beat (-1 = no lock)
    aubio_bpm: float = 0.0             # aubio's BPM, kept as dashboard cross-check

    # Structure (build / drop / breakdown / steady)
    section: str = "steady"            # current musical section state
    build_intensity: float = 0.0       # 0..1 ramp while a build is in progress
    is_drop: bool = False              # one-shot: the drop hit THIS analyzer
                                       # frame (11.6 ms — effects at 20 fps can
                                       # miss it; use last_drop_t instead)
    last_drop_t: float = 0.0           # perf_counter of the most recent drop
                                       # (0 = never). Effects react to its age.
    beat_in_bar: int = 0               # 0..3 position within the bar
    bar_phase: float = 0.0             # 0..1 position within the bar

    # Neural engine shadow outputs (always populated when a model is loaded,
    # regardless of BEAT_ENGINE — for dashboard A/B comparison)
    kick_prob: float = 0.0
    hat_prob: float = 0.0
    drop_prob: float = 0.0        # trained drop head (0 if checkpoint has none)

    # Fast amplitude pulse follower (stutter/rumble mode)
    last_pulse_t: float = 0.0     # perf_counter of the most recent pulse
    pulse_level: float = 0.0      # 0..1 strength of that pulse
    pulse_rate: float = 0.0       # recent pulses/sec (high during stutters)

    # Manual performance pads (jam mode): perf_counter of each pad's last hit
    pad_last_t: np.ndarray = field(default_factory=lambda: np.zeros(8))

    # Derived energy buckets (each 0–255)
    energy_low: float = 0.0       # bands[0:3]
    energy_mid: float = 0.0       # bands[4:9]
    energy_high: float = 0.0      # bands[10:16]

    # Rolling counter for the V2 packet
    frame_counter: int = 0

    # Diagnostics
    device_name: str = ""
    audio_source: str = "system"  # "system" (loopback) or "mic" (input)

    def snapshot(self) -> "AudioState":
        """Return a defensive copy effects can read without worrying about races."""
        return AudioState(
            sample_raw=self.sample_raw,
            sample_smth=self.sample_smth,
            sample_peak=self.sample_peak,
            fft_bands=self.fft_bands.copy(),
            fft_magnitude=self.fft_magnitude,
            fft_major_peak=self.fft_major_peak,
            melody_freq=self.melody_freq,
            melody_mag=self.melody_mag,
            is_beat=self.is_beat,
            is_aubio_beat=self.is_aubio_beat,
            is_kick=self.is_kick,
            is_snare=self.is_snare,
            is_hat=self.is_hat,
            is_energy_beat=self.is_energy_beat,
            is_tap_beat=self.is_tap_beat,
            is_predicted_beat=self.is_predicted_beat,
            is_beat_scheduled=self.is_beat_scheduled,
            beat_phase=self.beat_phase,
            bpm=self.bpm,
            confidence=self.confidence,
            bpm_source=self.bpm_source,
            grid_confidence=self.grid_confidence,
            next_beat_eta_s=self.next_beat_eta_s,
            aubio_bpm=self.aubio_bpm,
            section=self.section,
            build_intensity=self.build_intensity,
            is_drop=self.is_drop,
            last_drop_t=self.last_drop_t,
            beat_in_bar=self.beat_in_bar,
            bar_phase=self.bar_phase,
            kick_prob=self.kick_prob,
            hat_prob=self.hat_prob,
            drop_prob=self.drop_prob,
            last_pulse_t=self.last_pulse_t,
            pulse_level=self.pulse_level,
            pulse_rate=self.pulse_rate,
            pad_last_t=self.pad_last_t.copy(),
            energy_low=self.energy_low,
            energy_mid=self.energy_mid,
            energy_high=self.energy_high,
            frame_counter=self.frame_counter,
            device_name=self.device_name,
            audio_source=self.audio_source,
        )


class Effect:
    """Subclass and implement update(). Effects are constructed once and reused."""

    name: str = "base"

    def __init__(self, wled, cfg):
        self.wled = wled
        self.cfg = cfg
        self.num_strips: int = cfg.NUM_STRIPS
        self.leds_per_strip: int = cfg.LEDS_PER_STRIP

    # Lifecycle hooks ─────────────────────────────────────────────────
    def on_enter(self) -> None:
        """Called once when this effect becomes active. Reset state, clear LEDs."""
        # Default: blank all strips so we don't fight the previous effect.
        self.wled.set_all_segments_solid([(0, 0, 0)] * self.num_strips)

    def on_exit(self) -> None:
        """Called once when leaving this effect."""

    # The hot path ────────────────────────────────────────────────────
    def update(self, state: AudioState) -> None:
        """Called per frame at the effect's HTTP rate cap."""
        raise NotImplementedError

    def toggle_mode(self) -> "str | None":
        """Cycle an internal variant, if the effect has one (e.g. cascade's
        propagation direction). Returns the new variant's name for feedback,
        or None if the effect has no toggleable modes. Triggered by the V key."""
        return None

    # Shared helpers ──────────────────────────────────────────────────
    @staticmethod
    def hsv_to_rgb(h: float, s: float, v: float) -> tuple[int, int, int]:
        """h in [0,1), s in [0,1], v in [0,1]. Returns 8-bit RGB."""
        h = h % 1.0
        i = int(h * 6)
        f = h * 6 - i
        p = v * (1 - s)
        q = v * (1 - f * s)
        t = v * (1 - (1 - f) * s)
        i %= 6
        if i == 0:
            r, g, b = v, t, p
        elif i == 1:
            r, g, b = q, v, p
        elif i == 2:
            r, g, b = p, v, t
        elif i == 3:
            r, g, b = p, q, v
        elif i == 4:
            r, g, b = t, p, v
        else:
            r, g, b = v, p, q
        return int(r * 255), int(g * 255), int(b * 255)

    @staticmethod
    def freq_to_hue(freq_hz: float) -> float:
        """Map 40 Hz–20 kHz log-scaled to hue 0..0.75 (red→violet)."""
        if freq_hz <= 0:
            return 0.0
        f = max(40.0, min(20000.0, freq_hz))
        # log10(40)=1.602, log10(20000)=4.301
        t = (np.log10(f) - 1.602) / (4.301 - 1.602)
        return float(np.clip(t, 0.0, 1.0)) * 0.75

    @staticmethod
    def scale(v: float, src_max: float = 255.0) -> float:
        """Normalize a 0..src_max value to 0..1."""
        if src_max <= 0:
            return 0.0
        return float(np.clip(v / src_max, 0.0, 1.0))
