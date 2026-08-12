"""
effects.programs.impact — the drop and its residue.

shockwave renders the room's ONE drop envelope (frame.drop_phase /
frame.drop_env, t=0 = frame.last_drop_t — the same timestamp the movers'
frozen FAN, the laser burst and the triangle strobe key off, so the ceiling
erupts on the same millisecond). afterglow_embers is what the shockwave
leaves on the ceiling when the room comes down.
"""
from __future__ import annotations

import numpy as np

import config as cfg

from .base import (LedProgram, _WHITE, _beat_s, _clip01, _dt, _mix, _now,
                   _wave)


class Shockwave(LedProgram):
    """Impact — the drop, radiating FROM THE BOOTH:

      hit    one solid accent-white wall, perfectly still — the ceiling's
             copy of the movers' frozen FAN. White is licensed here.
      burst  wavefronts erupt from the booth row and race to the back wall
             (one lap per bar, an echo each bar), strobed by the 8 Hz
             wall-clock gate. dnb: half-bar echo spacing on the half-tempo
             clock; house: a single slower wave and NO gate strobe after the
             first bar (the soft-drop grammar).
      tail   per-beat booth->back waves decaying on drop_env — the come-down,
             not a second drop.
      none   still selected after the envelope (a pinned override): a calm
             breathing gradient rather than freezing on a burst frame."""
    name, label = "shockwave", "Shockwave"

    def _init_state(self) -> None:
        super()._init_state()
        self._wave_t = -1e9        # tail: last per-beat wave launch

    def render(self, ctx) -> np.ndarray:
        f = self._sync(ctx)
        prof = self._prof(f)
        now = _now(ctx)
        d = np.asarray(ctx.depth, dtype=np.float32)
        buf = self._zeros(ctx)
        rows = self._rows_rgb(ctx, d)
        floor = float(prof["base_floor"])
        phase = f.drop_phase
        # ONE t=0 for the whole room: the Director's last_drop_t.
        age = (now - f.last_drop_t) if f.last_drop_t > 0.0 else -1.0

        if phase == "hit" and age >= 0.0:
            buf[:] = _mix(ctx.accent, _WHITE, 0.7)
            return buf

        if phase == "burst" and age >= 0.0:
            hit_s = float(getattr(cfg, "DROP_HIT_S", 0.5))
            bar_s = 4.0 * self._step_beat_s(f, prof)
            house = bool(prof.get("crest_rate", 1.0) <= 1.0
                         and prof.get("halftime") is False
                         and float(prof.get("crest_width", 0.3)) >= 0.35)
            lap = 2.0 * bar_s if house else bar_s
            burst_age = max(0.0, age - hit_s)
            p = (burst_age / max(1e-3, lap)) % 1.0
            offsets = (0.0, 0.5) if prof.get("halftime") else (0.0,)

            sigma = max(0.08, float(prof["crest_width"]) * 0.6)
            w = np.zeros(len(d), dtype=np.float32)
            for k in offsets:
                pos = ((p + k) % 1.0) * (1.0 + 4.0 * sigma) - 2.0 * sigma
                np.maximum(w, np.exp(-0.5 * ((d - pos) / sigma) ** 2)
                           .astype(np.float32), out=w)

            strobing = not (house and burst_age > bar_s)
            lit = self._gate(age, 8.0) if strobing else True
            env = _clip01(f.drop_env)
            if lit:
                front = _mix(rows, ctx.accent[None, :], (0.85 * w)[:, None])
                gain = floor * 2.0 + 0.95 * env * w
                return self._paint(buf, front, gain)
            return self._paint(buf, rows, np.full(len(d), floor, np.float32))

        if phase == "tail":
            step_s = self._step_beat_s(f, prof)
            if self._accent:
                self._wave_t = now
            wage = now - self._wave_t
            pos = _clip01(wage / max(1e-3, step_s))
            w = (np.exp(-0.5 * ((d - pos) / 0.24) ** 2).astype(np.float32)
                 * float(np.exp(-wage / max(1e-3, 1.5 * step_s))))
            env = _clip01(f.drop_env)
            front = _mix(rows, ctx.accent[None, :], (0.6 * w * env)[:, None])
            gain = floor * 2.0 + (0.20 + 0.70 * w) * env
            return self._paint(buf, self._sat(front, prof), gain)

        # "none" — calm breathing gradient; being pinned must not freeze us.
        breath = _wave(self._phase_s(ctx, "idle", 8.0))
        gain = floor * 2.0 + (0.10 + 0.25 * f.loud) * (0.75 + 0.25 * breath)
        return self._paint(buf, self._sat(rows, prof),
                           np.full(len(d), gain, np.float32))


class AfterglowEmbers(LedProgram):
    """Afterglow — the shockwave's residue. Per-beat SOFT depth pulses floored
    on drop_env, cooling from the accent toward the palette's dark end as the
    envelope dies, plus a thinning trickle of embers. The hand-over from
    shockwave decays instead of cutting; when drop_env reaches zero this is a
    dim ember coat that any groove look can relight from."""
    name, label = "afterglow_embers", "Afterglow Embers"

    _TAU = 0.9                     # ember cooling (seconds)

    def _init_state(self) -> None:
        super()._init_state()
        self._pulse_t = -1e9
        self._e = None
        self._rng = np.random.default_rng(0xAF7E)

    def render(self, ctx) -> np.ndarray:
        f = self._sync(ctx)
        prof = self._prof(f)
        now = _now(ctx)
        n, m = int(ctx.n_strips), int(ctx.n_leds)
        d = np.asarray(ctx.depth, dtype=np.float32)
        dt = _dt(ctx)
        buf = self._zeros(ctx)

        env = _clip01(f.drop_env)
        cool = 1.0 - env                       # 0 = fresh slam, 1 = cold
        dark = self._rows_rgb(ctx, d * 0.35)   # the palette's dark end
        hot = _mix(ctx.accent[None, :], dark, 0.75 * cool)

        if self._accent:
            self._pulse_t = now
        step_s = self._step_beat_s(f, prof)
        page = now - self._pulse_t
        pos = _clip01(page / max(1e-3, 1.5 * step_s))
        w = (np.exp(-0.5 * ((d - pos) / 0.30) ** 2).astype(np.float32)
             * float(np.exp(-page / max(1e-3, 1.2 * step_s))))

        floor = float(prof["base_floor"])
        gain = floor * 1.5 + (0.12 + 0.55 * w) * max(env, 0.18 * f.loud)
        rows = _mix(dark, hot, (0.8 * w)[:, None])
        self._paint(buf, self._sat(rows, prof), gain)

        # The thinning ember trickle, densest right after the slam.
        if self._e is None or self._e.shape != (n, m):
            self._e = np.zeros((n, m), dtype=np.float32)
        self._e *= np.float32(np.exp(-dt / self._TAU))
        rate = 18.0 * float(prof["sparkle_density"]) * (0.2 + 0.8 * env)
        k = self._rng.poisson(max(0.0, rate * dt))
        if k > 0:
            si = self._rng.integers(0, n, size=k)
            li = self._rng.integers(0, m, size=k)
            self._e[si, li] = 1.0
        e = self._e[:, :, None]
        return self._brighter(buf, hot[:, None, :] * e * (0.4 + 0.6 * env))
