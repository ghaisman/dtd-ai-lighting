"""
auto_pilot — the fully-automatic, structure-aware show director.

Select it once and leave it running all night. It owns an instance of every
other effect and delegates each frame to the one that fits the music:

  steady      → rotates through the "groove" effects (beat_flash, cascade,
                bass_kick, dual_pulse, rainbow_rain, freq_bars). Rotation
                happens every AUTOPILOT_ROTATE_S seconds, waiting for a
                downbeat so the cut lands musically. Order reshuffles per song.
  build       → hands over to the current "arc" effect (strobe_drop or
                drop_wave) — charge-up visuals that resolve into that same
                effect's drop language.
  DROP        → the arc effect's burst (strobe or shockwave). Arc effects
                alternate from drop to drop so consecutive drops differ.
  breakdown   → the arc effect's calm branch (breathing / twinkles).
  silence     → a dim idle breath after AUTOPILOT_SILENCE_S of quiet; the next
                song starts on a fresh groove with a reshuffled order.

The director itself never draws (except the idle breath) — it conducts.
"""
from __future__ import annotations

import random
import time

import numpy as np

from .base import Effect, AudioState
from .beat_flash import BeatFlash
from .freq_bars import FreqBars
from .cascade import Cascade
from .bass_kick import BassKick
from .rainbow_rain import RainbowRain
from .dual_pulse import DualPulse
from .strobe_drop import StrobeDrop
from .drop_wave import DropWave
from .build_strobe import BuildStrobe
from .note_fall import NoteFall


class AutoPilot(Effect):
    name = "auto_pilot"

    GROOVES = ["beat_flash", "cascade", "bass_kick", "dual_pulse",
               "rainbow_rain", "freq_bars", "note_fall"]
    ARCS = ["build_strobe", "strobe_drop", "drop_wave"]

    def __init__(self, wled, cfg):
        super().__init__(wled, cfg)
        classes = {
            "beat_flash": BeatFlash, "cascade": Cascade,
            "bass_kick": BassKick, "dual_pulse": DualPulse,
            "rainbow_rain": RainbowRain, "freq_bars": FreqBars,
            "note_fall": NoteFall,
            "strobe_drop": StrobeDrop, "drop_wave": DropWave,
            "build_strobe": BuildStrobe,
        }
        self._children = {n: c(wled, cfg) for n, c in classes.items()}
        self._rng = random.Random()
        self._groove_order = list(self.GROOVES)
        self._rng.shuffle(self._groove_order)
        self._gi = 0
        self._arc_i = 0
        self._active: str | None = None
        self._last_rotate = 0.0
        self._quiet_since: float | None = None
        self._idle = False
        self._buf = np.zeros((self.num_strips, self.leds_per_strip, 3),
                             dtype=np.uint8)
        self._rotate_s = float(getattr(cfg, "AUTOPILOT_ROTATE_S", 45.0))
        self._silence_s = float(getattr(cfg, "AUTOPILOT_SILENCE_S", 3.0))
        self._drop_hold_s = float(getattr(cfg, "AUTOPILOT_DROP_HOLD_S", 3.0))

    # ── Lifecycle ─────────────────────────────────────────────────────
    def on_enter(self) -> None:
        super().on_enter()
        self._active = None
        self._idle = False
        self._quiet_since = None
        self._activate(self._groove_order[self._gi], time.perf_counter())

    def on_exit(self) -> None:
        if self._active:
            try:
                self._children[self._active].on_exit()
            except Exception:
                pass

    # ── Conducting ────────────────────────────────────────────────────
    def _activate(self, name: str, now: float) -> None:
        if name == self._active:
            return
        self._active = name
        self._children[name].on_enter()
        self._last_rotate = now

    def _rotate_groove(self, now: float) -> None:
        self._gi = (self._gi + 1) % len(self._groove_order)
        self._activate(self._groove_order[self._gi], now)

    def _new_song(self, now: float) -> None:
        """Music resumed after real silence — fresh deck for the next track."""
        self._rng.shuffle(self._groove_order)
        self._gi = 0
        self._arc_i = (self._arc_i + 1) % len(self.ARCS)
        self._activate(self._groove_order[0], now)

    def update(self, state: AudioState) -> None:
        now = time.perf_counter()

        # ── Silence / new-song tracking ───────────────────────────────
        quiet = state.sample_smth < 3.0
        if quiet:
            if self._quiet_since is None:
                self._quiet_since = now
            if now - self._quiet_since > self._silence_s:
                self._idle = True
                self._render_idle(now)
                return
        else:
            if self._idle:
                self._new_song(now)     # music is back — new track, new deck
                self._idle = False
            self._quiet_since = None

        drop_age = (now - state.last_drop_t
                    if state.last_drop_t > 0 else 1e9)
        in_arc = (state.section in ("build", "breakdown")
                  or drop_age < self._drop_hold_s)

        if in_arc:
            # Builds, drops and breakdowns belong to the arc effect; it has
            # branches for all three, so the whole tension→release reads in
            # one visual language.
            self._activate(self.ARCS[self._arc_i], now)
        else:
            if self._active in self.ARCS:
                # Arc just resolved (drop burst finished / breakdown ended):
                # alternate the arc style for next time and cut to a fresh
                # groove immediately.
                self._arc_i = (self._arc_i + 1) % len(self.ARCS)
                self._rotate_groove(now)
            elif (now - self._last_rotate > self._rotate_s
                    and (state.beat_in_bar == 0
                         or state.grid_confidence < 0.2)):
                # Periodic variety, cut on a downbeat when the grid knows one.
                self._rotate_groove(now)

        self._children[self._active].update(state)

    # ── Idle breath (the only thing the director draws itself) ───────
    def _render_idle(self, now: float) -> None:
        breathe = 0.03 + 0.03 * (0.5 + 0.5 * np.sin(now * 0.4 * 2 * np.pi))
        r, g, b = self.hsv_to_rgb(0.66, 0.85, breathe)
        self._buf[:] = np.array([r, g, b], dtype=np.uint8)[None, None, :]
        self.wled.set_pixels(self._buf)
