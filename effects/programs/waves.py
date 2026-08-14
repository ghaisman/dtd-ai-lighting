"""
effects.programs.waves — the groove signatures: light that TRAVELS the depth
axis, continuing the mover depth-chase grammar into the ceiling.
"""
from __future__ import annotations

import numpy as np

from .base import LedProgram, _beat_s, _clip01, _dt, _mix, _now


class DepthWave(LedProgram):
    """THE groove signature — one soft crest of palette light rolling
    booth -> back over the dim gradient, the ceiling's continuation of the
    movers' travelling dimmer wave. The crest phase is INTEGRATED, so a DJ
    tempo bend bends the wave; the crest core leans into the accent colour,
    never white.

    Profile voices: house = one wide soft crest per bar; dnb = narrow
    high-contrast crests at double rate on the half-tempo clock; pop/hip-hop
    = the crest launches on the BACKBEAT (half-bar phase offset), sitting in
    the pocket instead of on the one."""
    name, label = "depth_wave", "Depth Wave"

    def render(self, ctx) -> np.ndarray:
        f = self._sync(ctx)
        prof = self._prof(f)
        d = np.asarray(ctx.depth, dtype=np.float32)
        buf = self._zeros(ctx)

        # One crest per (1/crest_rate) bars, stretched 2x for halftime feels.
        bars = (1.0 / max(0.25, float(prof["crest_rate"])))
        if prof.get("halftime"):
            bars *= 2.0
        p = self._phase(ctx, f, "crest", bars)
        if prof.get("backbeat"):
            p = (p + 0.5) % 1.0
        sigma = max(0.05, float(prof["crest_width"]))
        # Crest enters off-booth and exits off-back (no wraparound pop).
        crest = p * (1.0 + 4.0 * sigma) - 2.0 * sigma

        w = np.exp(-0.5 * ((d - crest) / sigma) ** 2).astype(np.float32)
        rows = self._rows_rgb(ctx, d)
        rows = _mix(rows, ctx.accent[None, :], (0.55 * w * w)[:, None])
        gain = (float(prof["base_floor"]) * 2.0
                + (0.50 + 0.42 * f.loud) * w)
        out = self._paint(buf, self._sat(rows, prof), gain)
        # RD R4 fill parity.
        return self._fill_blip(ctx, f, out)


class BeatBloom(LedProgram):
    """Groove/peak — every beat an accent bloom is BORN AT THE BOOTH ROW and
    relaxes into the gradient as it runs up the room: downbeats reach the
    back wall, offbeats die mid-room. Call-and-response with the floor mover
    line's echo, on the same counters.

    Blooms are analytic (age-based), so overlapping accents and any fps
    render identically — a missed frame costs brightness, never a bloom."""
    name, label = "beat_bloom", "Beat Bloom"

    _KEEP = 4                      # concurrent blooms worth drawing

    def _init_state(self) -> None:
        super()._init_state()
        self._blooms: list = []    # (t0, reach 0..1, strength)

    def render(self, ctx) -> np.ndarray:
        f = self._sync(ctx)
        prof = self._prof(f)
        now = _now(ctx)
        d = np.asarray(ctx.depth, dtype=np.float32)
        buf = self._zeros(ctx)

        step_s = self._step_beat_s(f, prof)
        if self._accent:
            reach = 1.0 if self._accent_downbeat(f) else 0.55
            self._blooms.append((now, reach, _clip01(0.7 + 0.3 * f.loud)))
            self._blooms = self._blooms[-self._KEEP:]

        decay_s = max(0.1, float(prof["decay_beats"]) * step_s)
        travel_s = step_s                     # one beat to cross its reach
        w = np.zeros(len(d), dtype=np.float32)
        for t0, reach, strength in self._blooms:
            age = now - t0
            if age < 0.0:
                continue
            pos = reach * min(1.0, age / max(1e-3, travel_s))
            amp = strength * float(np.exp(-age / decay_s))
            # The front dies where its reach ends: offbeats fade mid-room.
            front = np.exp(-0.5 * ((d - pos) / 0.18) ** 2)
            front[d > reach + 0.12] = 0.0
            np.maximum(w, (amp * front).astype(np.float32), out=w)

        rows = self._rows_rgb(ctx, d)
        rows = _mix(rows, ctx.accent[None, :], (0.7 * w)[:, None])
        gain = float(prof["base_floor"]) * 2.0 + (0.45 + 0.40 * f.loud) * w
        out = self._paint(buf, self._sat(rows, prof), gain)
        # RD R4 fill parity.
        return self._fill_blip(ctx, f, out)
