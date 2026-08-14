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
    dancefloor.

    v4 (RD R3/R8 texture floor): a slow drifting within-row shimmer under
    the breath, so the coat never reads frozen — amplitude scales DOWN only
    (toward black: the hull holds), far under the breath itself."""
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
        out = self._paint(buf, self._sat(rows, prof), gain)

        # Texture floor: three spatial cycles drifting once per 2.5 s, phase
        # offset per row — a barely-there liquid grain, never a gesture.
        x = np.linspace(0.0, 1.0, int(ctx.n_leds), dtype=np.float32)
        sh = self._phase_s(ctx, "shimmer", 2.5)
        shim = (1.0 - 0.35 * (0.5 + 0.5 * np.sin(
            2.0 * np.pi * (x[None, :] * 3.0 - sh)
            + d[:, None] * 2.4))).astype(np.float32)
        out *= shim[:, :, None]
        # RD R4 fill parity — dimmed hard by amp * loud when the room idles.
        return self._fill_blip(ctx, f, out, amp=0.6)


class Embers(LedProgram):
    """Deep — sparse palette embers igniting at random pixels and cooling
    back into the dark, density riding the room's loudness; a faint booth-row
    heartbeat on trusted beats. Emptiness is the tension: most of the ceiling
    stays a barely-there coat of the gradient, and whatever look follows this
    one should feel like an event.

    v4 (RD R8 breakdown presence): ONE ember-FLARE per bar — a coal bed
    crackling alight somewhere on the ceiling, a smooth glow under a spark
    speckle, cooling out inside the bar. The deep ring's measured frame-delta
    was 0.16-0.33 of 255 (visually frozen over 45-66 s breakdowns); the flare
    carries it to the annex's ~1.0 target while the emptiness survives —
    one coal, once a bar, nothing travelling."""
    name, label = "embers", "Embers"

    _TAU = 1.2                     # ember cooling time constant (seconds)
    _RATE = 26.0                   # spawn budget, embers/second at full tilt

    def _init_state(self) -> None:
        super()._init_state()
        self._e = None             # (n_strips, n_leds) ember heat 0..1
        self._hb = 0.0             # booth heartbeat envelope
        self._rng = np.random.default_rng(0xE3B)
        self._flare_seen = -1      # bar edge (adopt-on-first)
        self._flare_t = -1e9
        self._flare_c = (0.5, 0.5)  # flare centre (depth 0..1, x 0..1)

    def render(self, ctx) -> np.ndarray:
        f = self._sync(ctx)
        prof = self._prof(f)
        n, m = int(ctx.n_strips), int(ctx.n_leds)
        d = np.asarray(ctx.depth, dtype=np.float32)
        dt = _dt(ctx)
        now = _now(ctx)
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
        out = self._brighter(buf, ember_rgb * e)

        # The per-bar flare (bar edge, adopt-on-first so entering never
        # fires one). Glow + fresh spark speckle each frame — the crackle IS
        # per-frame, so the delta target holds at any fps.
        bar = int(f.bar_count)
        if self._flare_seen < 0:
            self._flare_seen = bar
        elif bar != self._flare_seen:
            self._flare_seen = bar
            self._flare_t = now
            self._flare_c = (float(self._rng.uniform(0.1, 0.9)),
                             float(self._rng.uniform(0.15, 0.85)))
        bar_s = 4.0 * _beat_s(f)
        flare_age = now - self._flare_t
        if 0.0 <= flare_age < bar_s:
            fenv = float(np.exp(-flare_age / (0.30 * bar_s)))
            cd, cx = self._flare_c
            x = np.linspace(0.0, 1.0, m, dtype=np.float32)
            region = (np.exp(-0.5 * ((d - cd) / 0.20) ** 2)[:, None]
                      * np.exp(-0.5 * ((x - cx) / 0.12) ** 2)[None, :])
            spark = self._rng.uniform(0.0, 1.0, size=(n, m)).astype(np.float32)
            heat = np.clip(region * fenv * (0.55 + 0.85 * spark ** 2),
                           0.0, 1.0)[:, :, None]
            flare_rgb = _mix(rows[:, None, :], ctx.accent[None, None, :], 0.75)
            out = self._brighter(out, flare_rgb * heat * (0.5 + 0.5 * f.loud))

        # RD R4 fill parity: the breakdown acknowledges the turnaround too.
        return self._fill_blip(ctx, f, out, amp=0.8)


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
        # RD R4 fill parity.
        return self._fill_blip(ctx, f, buf)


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
        out = self._paint(buf, self._sat(rows, prof),
                          np.full(len(d), _clip01(gain), np.float32))
        # RD R4 fill parity.
        return self._fill_blip(ctx, f, out)
