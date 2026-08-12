"""
effects.programs.ambient — the quiet end of the vocabulary.

breathe (idle), embers (deep), starfield (quiet groove) and row_tide (deep
groove). These are the looks that must never take attention: the room at
rest, emptiness as tension, texture without motion, stillness as a look.
"""
from __future__ import annotations

import numpy as np

from .base import (LedProgram, _bands, _beat_s, _clip01, _dt, _mix, _now,
                   _phrase_bars, _tri, _wave)


class Breathe(LedProgram):
    """Idle — a near-dark breath of the palette's dark end on an 8 s period,
    the booth rows a shade warmer (a touch of accent leaning toward the DJ),
    the whole thing riding gently on `loud` so a track fading in already
    stirs the ceiling before any look change lands. This is the room between
    songs: it must read as OFF from across the street and as ALIVE from the
    dancefloor."""
    name, label = "breathe", "Breathe"

    def render(self, ctx) -> np.ndarray:
        f = self._sync(ctx)
        prof = self._prof(f)
        d = np.asarray(ctx.depth, dtype=np.float32)
        buf = self._zeros(ctx)

        breath = _wave(self._phase_s(ctx, "breath", 8.0))
        # The dark end of the gradient only: t compressed into [0, 0.35].
        rows = self._rows_rgb(ctx, d * 0.35)
        # Booth rows a shade warmer: a whisper of accent, strongest at depth 0.
        rows = _mix(rows, ctx.accent[None, :], (0.15 * (1.0 - d))[:, None])
        floor = float(prof["base_floor"])
        gain = (floor * (0.7 + 0.8 * breath)) * (1.0 + 0.35 * (1.0 - d))
        gain = gain * (0.8 + 0.4 * f.loud)
        return self._paint(buf, self._sat(rows, prof), gain)


class Embers(LedProgram):
    """Deep — sparse palette embers igniting at random pixels and cooling
    back into the dark, density riding the room's loudness; a faint booth-row
    heartbeat on trusted beats. Emptiness is the tension: most of the ceiling
    stays a barely-there coat of the gradient, and whatever look follows this
    one should feel like an event."""
    name, label = "embers", "Embers"

    _TAU = 1.2                     # ember cooling time constant (seconds)
    _RATE = 26.0                   # spawn budget, embers/second at full tilt

    def _init_state(self) -> None:
        super()._init_state()
        self._e = None             # (n_strips, n_leds) ember heat 0..1
        self._hb = 0.0             # booth heartbeat envelope
        self._rng = np.random.default_rng(0xE3B)

    def render(self, ctx) -> np.ndarray:
        f = self._sync(ctx)
        prof = self._prof(f)
        n, m = int(ctx.n_strips), int(ctx.n_leds)
        d = np.asarray(ctx.depth, dtype=np.float32)
        dt = _dt(ctx)
        buf = self._zeros(ctx)

        if self._e is None or self._e.shape != (n, m):
            self._e = np.zeros((n, m), dtype=np.float32)
        self._e *= np.float32(np.exp(-dt / self._TAU))

        # Spawn: a Poisson trickle whose rate rides loudness and the profile's
        # sparkle appetite. Expected count per frame stays well under one at
        # 72 fps — the ignitions themselves are the rhythm here.
        rate = self._RATE * float(prof["sparkle_density"]) * (0.15 + 0.85 * f.loud)
        k = self._rng.poisson(max(0.0, rate * dt))
        if k > 0:
            si = self._rng.integers(0, n, size=k)
            li = self._rng.integers(0, m, size=k)
            self._e[si, li] = self._rng.uniform(0.75, 1.0, size=k).astype(np.float32)

        # Booth heartbeat: only when the grid is trusted — a heartbeat on a
        # guess reads as a twitch.
        self._hb *= float(np.exp(-dt / 0.30))
        if self._accent and f.beat_reliable:
            self._hb = 1.0

        rows = self._rows_rgb(ctx, d * 0.5)
        floor = float(prof["base_floor"]) * 0.6
        hb_row = (1.0 - d) ** 3 * (0.14 * self._hb)
        base_gain = floor * (0.8 + 0.4 * f.loud) + hb_row
        self._paint(buf, self._sat(rows, prof), base_gain)

        # Embers glow from the row's own colour toward the accent as they
        # peak — a coal, not a pixel of confetti.
        e = self._e[:, :, None]
        ember_rgb = _mix(rows[:, None, :], ctx.accent[None, None, :], 0.55 * e)
        return self._brighter(buf, ember_rgb * e)


class Starfield(LedProgram):
    """Quiet groove (pop breakouts) — the dim gradient plus accent-coloured
    sparkles whose density rides the hat band. Texture, not motion: nothing
    travels, the ceiling just glitters politely. Density is capped so a
    cymbal wash cannot turn the room into television static."""
    name, label = "starfield", "Starfield"

    _TAU = 0.28                    # sparkle decay (seconds)
    _RATE = 110.0                  # spawn budget, sparkles/second at full tilt

    def _init_state(self) -> None:
        super()._init_state()
        self._s = None             # (n_strips, n_leds) sparkle energy
        self._rng = np.random.default_rng(0x5F1E)

    def render(self, ctx) -> np.ndarray:
        f = self._sync(ctx)
        prof = self._prof(f)
        n, m = int(ctx.n_strips), int(ctx.n_leds)
        d = np.asarray(ctx.depth, dtype=np.float32)
        dt = _dt(ctx)
        buf = self._zeros(ctx)

        if self._s is None or self._s.shape != (n, m):
            self._s = np.zeros((n, m), dtype=np.float32)
        self._s *= np.float32(np.exp(-dt / self._TAU))

        _low, _mid, high = _bands(ctx)          # hat shimmer = density only
        rate = self._RATE * float(prof["sparkle_density"]) * (0.15 + 0.85 * high)
        k = self._rng.poisson(max(0.0, rate * dt))
        if k > 0:
            si = self._rng.integers(0, n, size=k)
            li = self._rng.integers(0, m, size=k)
            self._s[si, li] = 1.0

        rows = self._rows_rgb(ctx, d)
        gain = float(prof["base_floor"]) * 1.5 + 0.18 * f.loud
        self._paint(buf, self._sat(rows, prof), np.full(n, gain, np.float32))

        s = np.clip(self._s, 0.0, 1.0)[:, :, None]
        # Sparkles are the palette's ACCENT — white stays reserved for drops.
        buf[:] = _mix(buf, ctx.accent[None, None, :] * 0.95, s)
        return buf


class RowTide(LedProgram):
    """Deep groove — the whole booth->back gradient slides slowly along the
    depth axis, one lap out and back every two phrases, while beats lift the
    global brightness ~15%. Stillness as a look: nothing travels faster than
    the tide, and the lift is the only thing allowed to move on the beat."""
    name, label = "row_tide", "Row Tide"

    def _init_state(self) -> None:
        super()._init_state()
        self._lift = 0.0

    def render(self, ctx) -> np.ndarray:
        f = self._sync(ctx)
        prof = self._prof(f)
        d = np.asarray(ctx.depth, dtype=np.float32)
        buf = self._zeros(ctx)

        # 2 phrases per lap; the triangle fold slides the gradient window up
        # the room and back without the snap a sawtooth wrap would paint.
        tide = _tri(self._phase(ctx, f, "tide", 2.0 * _phrase_bars()))
        rows = self._rows_rgb(ctx, np.clip(d * 0.6 + 0.4 * tide, 0.0, 1.0))

        self._lift *= float(np.exp(-_dt(ctx) / (0.35 * _beat_s(f))))
        if self._accent:
            self._lift = 1.0

        gain = (float(prof["base_floor"]) * 2.0
                + 0.40 * (0.35 + 0.65 * f.loud)) * (1.0 + 0.15 * self._lift)
        return self._paint(buf, self._sat(rows, prof),
                           np.full(len(d), _clip01(gain), np.float32))
