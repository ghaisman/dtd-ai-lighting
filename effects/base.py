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
    last_drop_conf: float = 0.0        # the trained head's confidence in that
                                       # drop, latched with last_drop_t.
                                       # 0.0 = NO NN opinion (heuristic or
                                       # manual fire) and therefore the full
                                       # drop path; below NN_DROP_ARC_THRESHOLD
                                       # the Director renders a SOFT impact.
    beat_in_bar: int = 0               # 0..3 position within the bar
    bar_phase: float = 0.0             # 0..1 position within the bar
    bar_confidence: float = 0.0        # 0..1 trust in beat_in_bar (new engine only)

    # Latest hit of each kind (new engine only): perf_counter of the attack and how
    # hard it was, 0..1. Compare times to spot a new one; the is_* flags last 12 ms.
    last_kick_t: float = 0.0
    last_snare_t: float = 0.0
    last_hat_t: float = 0.0
    kick_strength: float = 0.0
    snare_strength: float = 0.0
    hat_strength: float = 0.0

    # Neural engine shadow outputs (always populated when a model is loaded,
    # regardless of BEAT_ENGINE — for dashboard A/B comparison)
    kick_prob: float = 0.0
    hat_prob: float = 0.0
    drop_prob: float = 0.0        # trained drop head (0 if checkpoint has none)

    # Fast amplitude pulse follower (stutter/rumble mode)
    last_pulse_t: float = 0.0     # perf_counter of the most recent pulse
    pulse_level: float = 0.0      # 0..1 strength of that pulse
    pulse_rate: float = 0.0       # recent pulses/sec (high during stutters)

    # Wub follower (SONGBRAIN 3): 40-120 Hz envelope against its own rolling
    # peak (fast attack), plus an LFO-rate estimate of that envelope's wobble.
    # The dubstep signature: during a drop sustain the ceiling brightness /
    # mover dimmer / laser size ride `wub` at the wub rate (profile-gated).
    wub: float = 0.0              # 0..1 low-band envelope, ~30 ms smoothing
    wub_rate_hz: float = 0.0      # estimated envelope LFO rate (0 = none)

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
            last_drop_conf=self.last_drop_conf,
            beat_in_bar=self.beat_in_bar,
            bar_phase=self.bar_phase,
            bar_confidence=self.bar_confidence,
            last_kick_t=self.last_kick_t,
            last_snare_t=self.last_snare_t,
            last_hat_t=self.last_hat_t,
            kick_strength=self.kick_strength,
            snare_strength=self.snare_strength,
            hat_strength=self.hat_strength,
            kick_prob=self.kick_prob,
            hat_prob=self.hat_prob,
            drop_prob=self.drop_prob,
            last_pulse_t=self.last_pulse_t,
            pulse_level=self.pulse_level,
            pulse_rate=self.pulse_rate,
            wub=self.wub,
            wub_rate_hz=self.wub_rate_hz,
            pad_last_t=self.pad_last_t.copy(),
            energy_low=self.energy_low,
            energy_mid=self.energy_mid,
            energy_high=self.energy_high,
            frame_counter=self.frame_counter,
            device_name=self.device_name,
            audio_source=self.audio_source,
        )


# Grid-confidence floor below which no lead is trusted and every accent falls
# back to the v2 reactive path. Same number as show.director.GRID_TRUST and
# dmx.mover_programs' fallback — duplicated rather than imported because the
# LED layer must keep importing cleanly with no show/ or dmx/ package present.
_GRID_TRUST = 0.4
# Longest call gap still treated as "our cadence" when accent_due measures its
# own poll period: 0.25 s = 4 fps, slower than any surface the show runs, so a
# stall or a re-entry cannot inflate the centring term below.
_ACCENT_GAP_MAX_S = 0.25


class Effect:
    """Subclass and implement update(). Effects are constructed once and reused."""

    name: str = "base"

    # Accent-gate state (see accent_due). Class-level defaults so a subclass
    # that forgets super().__init__() degrades instead of raising.
    _acc_call_t = -1.0
    _acc_period = 0.0
    _acc_target = -1.0
    _acc_sched_t = -1e9
    _acc_seen_beat = -1
    _acc_seen_pulse = -1
    _acc_seen_pulse_t = -1.0

    def __init__(self, wled, cfg):
        self.wled = wled
        self.cfg = cfg
        self.num_strips: int = cfg.NUM_STRIPS
        self.leds_per_strip: int = cfg.LEDS_PER_STRIP
        self._acc_call_t = -1.0
        self._acc_period = 0.0
        self._acc_target = -1.0
        self._acc_sched_t = -1e9
        self._acc_seen_beat = -1
        self._acc_seen_pulse = -1
        self._acc_seen_pulse_t = -1.0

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

    # Scheduled beat accents (SONGBRAIN 1.2/1.3) ──────────────────────
    def accent_due(self, now: float, frame=None, lead_s: float = 0.0,
                   state: "AudioState | None" = None) -> bool:
        """True on the ONE call that should carry this grid beat's accent.

        SCHEDULED path — a Director ShowFrame with `beat_lead_ok`: the accent
        is issued on the poll NEAREST `next_beat_t - lead_s`, latched per grid
        beat so one beat fires exactly once however fast we are called.
        "Nearest", not "the first poll at or after": a consumer running at F Hz
        can only land within 1/(2F) of any instant, so firing on the first poll
        PAST the target is systematically half a frame late — which is most of
        what R1 measured as poll lag (+12.1 ms at 40 fps, +5.0 at 100 Hz). The
        half-frame term is taken from this helper's OWN observed call interval,
        so one config lead per surface stays correct at 20, 40, 50 and 72 fps.

        FALLBACK — no frame, no grid trust, no eta: exactly the v2 edge this
        replaces, so every anticipatory behaviour degrades to reactive
        behaviour instead of forking. With a frame that is beat_count while the
        grid is trusted and pulse_count otherwise; with only an AudioState (the
        ceiling effects, which never see a ShowFrame) it is the EffectRunner's
        scheduled beat while the grid is trusted and the last_pulse_t latch
        otherwise. Never `state.is_kick`: that flag lives for one 11.6 ms
        analyzer frame and a 50 fps consumer sees 52-57% of them.
        """
        # Our own cadence — half of it is the centring term.
        prev = self._acc_call_t
        self._acc_call_t = now
        if prev > 0.0:
            gap = now - prev
            if 0.0 < gap <= _ACCENT_GAP_MAX_S:
                self._acc_period = (gap if self._acc_period <= 0.0 else
                                    self._acc_period + 0.25 * (gap - self._acc_period))

        bpm = float(getattr(frame, "bpm", 0.0) or 0.0) if frame is not None \
            else float(getattr(state, "bpm", 0.0) or 0.0)
        beat_s = 60.0 / bpm if bpm > 0.0 else 0.5

        nbt = float(getattr(frame, "next_beat_t", 0.0) or 0.0) if frame is not None else 0.0
        if frame is not None and bool(getattr(frame, "beat_lead_ok", False)) and nbt > 0.0:
            # One latch per grid beat: the Director republishes next_beat_t
            # every tick and it wobbles by milliseconds, while a genuinely new
            # beat (or a re-anchored clock) moves it by half a period or more.
            if abs(nbt - self._acc_target) < 0.5 * beat_s:
                return False
            if now + lead_s + 0.5 * self._acc_period < nbt:
                return False              # armed, but the beat is still ahead
            self._acc_target = nbt
            self._acc_sched_t = now
            return True

        if frame is not None:
            beat = int(getattr(frame, "beat_count", 0) or 0)
            pulse = int(getattr(frame, "pulse_count", 0) or 0)
            if self._acc_seen_beat < 0:      # adopt: entering never fakes one
                self._acc_seen_beat, self._acc_seen_pulse = beat, pulse
                return False
            hit = (beat != self._acc_seen_beat
                   if bool(getattr(frame, "beat_reliable", False))
                   else pulse != self._acc_seen_pulse)
            self._acc_seen_beat, self._acc_seen_pulse = beat, pulse
        elif state is not None:
            hit = self._audio_edge(state, now)
        else:
            return False
        # A grid that loses trust between our early accent and the beat it
        # anticipated must not fire that same beat a second time down here.
        if hit and (now - self._acc_sched_t) < 0.5 * beat_s:
            return False
        return hit

    def _audio_edge(self, state: "AudioState", now: float) -> bool:
        """The AudioState half of accent_due, for the ceiling effects: the
        EffectRunner's scheduled beat while the grid is trusted (it is computed
        fresh every render frame, so no fps drops it), the pulse-follower
        timestamp otherwise. `is_tap_beat` rides along — it is the operator's
        own key, and it also reaches the BeatClock and the pulse follower."""
        lpt = float(getattr(state, "last_pulse_t", 0.0) or 0.0)
        seen = self._acc_seen_pulse_t
        self._acc_seen_pulse_t = lpt          # kept in step on BOTH branches
        if bool(getattr(state, "is_tap_beat", False)):
            return True
        trusted = (float(getattr(state, "grid_confidence", 0.0) or 0.0) >= _GRID_TRUST
                   and float(getattr(state, "bpm", 0.0) or 0.0) > 0.0)
        if trusted:
            return bool(getattr(state, "is_beat_scheduled", False))
        return seen >= 0.0 and lpt > seen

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
