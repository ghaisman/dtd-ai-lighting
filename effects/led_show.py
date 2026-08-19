"""
effects.led_show — "show": the ceiling's conductor host (SONGBRAIN.md §4, R6).

One registry-compatible Effect that owns the LED program instances the way
DMXShow owns the mover programs: the Director casts a program by name
(frame.led_program, published from the Look table's `leds` ring), this host
enters it on change, renders it, and makes the ONE set_pixels call. Every
existing dashboard control keeps working — 'show' is just another chip in
the effects grid, and selecting any classic effect IS the manual override.

What the host owns (and programs never touch):

  * program lifecycle — enter() on cast change, 200 ms buffer crossfades on
    switches EXCEPT into shockwave/charge (impact must snap);
  * the palette — LUTs memoized per name, 400 ms melts on palette change,
    snapped instantly during a drop hit or a dark frame (PaletteMelt);
  * ceremony consumption — the trench's room-dim scalar, the convergence
    booth->back fill inside 4 bars of a known drop, the final bar's unison
    WHITE blinks, and THE GASP (a published dim of zero = the ceiling goes
    black with the rest of the room; the one licensed all-black frame);
  * the ambient floor — while the room is loud the ceiling is never fully
    dark outside the gasp (a dead ceiling over a loud floor reads as a
    fault, not a look);
  * the depth axis plumbing — CEILING_DEPTH row_flip applied at the very
    end, so programs think in booth->back space only.

Berserk 'D' overlay: the EffectRunner supersedes this effect for exactly the
burst window and then on_enter()s it; every program derives its drop state
analytically from frame.last_drop_t / drop_env, so the show resumes into the
drop tail instead of restarting it.

With no Director attached the host renders 'breathe' and the programs
synthesise their clocks from AudioState — Director-less operation degrades,
never raises. DEFAULT_EFFECT stays auto_pilot until the wave-3 gate flips it.
"""
from __future__ import annotations

import logging
import time

import numpy as np

from .base import AudioState, Effect
from .programs import (LED_BEAT_LEAD_S, LED_PROGRAMS, LedContext, PaletteMelt,
                       depth_positions, row_flip)
from .programs.base import _WHITE, _clip01, _mix
from .programs.base import LedProgram as _LP

log = logging.getLogger("ledshow")

# Program switches that must land as a CUT: the drop's eruption and the
# build's hammer-cock lose their snap under a crossfade.
_HARD_CUT = ("shockwave", "charge")
_DARK_MAX = 2.0                 # a frame whose peak is below this is "dark"
_BLINK_S = 0.12                 # ceremony unison blink width (matches movers)


class LedShow(Effect):
    name = "show"

    def __init__(self, wled, cfg) -> None:
        super().__init__(wled, cfg)
        self._programs = {name: cls() for name, cls in LED_PROGRAMS.items()}
        self._frame = None
        self._active: "str | None" = None
        self._melt = PaletteMelt()
        self._xfade_s = max(0.0, float(getattr(cfg, "LED_CROSSFADE_S", 0.2)))
        self._floor8 = max(0.0, float(getattr(cfg, "LED_AMBIENT_FLOOR", 2.5)))
        self._last_t: "float | None" = None
        self._last_max = 0.0        # peak of the previous OUTPUT frame
        self._xf_from: "np.ndarray | None" = None
        self._xf_t0 = -1e9
        self._blink_t = -1e9

    # ── Show director hook (duck-typed, same as AutoPilot) ────────────
    def set_show_frame(self, frame) -> None:
        """The EffectRunner pushes the Director's current ShowFrame here just
        before update(). Frames are immutable and may be None."""
        self._frame = frame

    # ── Lifecycle ─────────────────────────────────────────────────────
    def on_enter(self) -> None:
        super().on_enter()
        self._active = None          # re-enter the cast program next frame
        self._xf_from = None
        self._last_t = None
        self._last_max = 0.0

    # ── The hot path ──────────────────────────────────────────────────
    def update(self, state: AudioState) -> None:
        now = time.perf_counter()
        dt = 0.0 if self._last_t is None else max(0.0, min(0.25, now - self._last_t))
        self._last_t = now
        frame = self._frame
        g = getattr

        # ── Which program the Director cast (contract default: breathe) ─
        name = str(g(frame, "led_program", "") or "") if frame is not None else ""
        if name not in self._programs:
            name = "breathe"

        # ── Palette: memoized LUT, 400 ms melt, snap in hits/dark ──────
        pal = str(g(frame, "palette", "") or "") if frame is not None else ""
        snap = (self._last_max < _DARK_MAX
                or (frame is not None and str(g(frame, "drop_phase", "none")) == "hit"))
        lut, accent = self._melt.resolve(pal, now, snap=snap)

        ctx = LedContext(now=now, dt=dt, state=state, show=frame,
                         lut=lut, accent=accent,
                         depth=depth_positions(self.num_strips),
                         n_strips=self.num_strips,
                         n_leds=self.leds_per_strip)

        # ── Enter-on-change, crossfade bookkeeping ─────────────────────
        if name != self._active:
            if (self._active is not None and name not in _HARD_CUT
                    and self._xfade_s > 0.0):
                self._xf_from = None if self._out is None else self._out.copy()
                self._xf_t0 = now
            else:
                self._xf_from = None
            prog = self._programs[name]
            try:
                prog.enter(ctx)
            except Exception:  # noqa: BLE001 — a bad enter must not kill the show
                log.exception("LED program %s enter() failed", name)
            self._active = name
        prog = self._programs[name]

        out = np.asarray(prog.render(ctx), dtype=np.float32)

        # ── 200 ms program crossfade (never INTO shockwave/charge) ─────
        if self._xf_from is not None:
            w = (now - self._xf_t0) / max(1e-3, self._xfade_s)
            if w >= 1.0 or self._xf_from.shape != out.shape:
                self._xf_from = None
            else:
                out = _mix(self._xf_from, out, _clip01(w))

        # ── Ceremony consumption + ambient floor ───────────────────────
        out = self._apply_ceremony(out, ctx, frame, state, now)

        # ── v4.3 deviation #69 closure (RB2): the r8 WHITE POP one-shot ──
        out = self._white_pop(out, frame, now)

        # ── Depth plumbing: within-row reversal, then the ONE send ─────
        self._out = out
        self._last_max = float(out.max()) if out.size else 0.0
        final = out
        flips = row_flip(self.num_strips)
        if any(flips):
            final = out.copy()
            for s, fl in enumerate(flips):
                if fl:
                    final[s] = final[s, ::-1]
        self.wled.set_pixels(np.clip(final, 0.0, 255.0).astype(np.uint8))

    # Kept as an attribute so update() can read "last frame" before the first
    # render without a hasattr dance.
    _out: "np.ndarray | None" = None

    # ── Ceremony: trench dim, convergence fill, unison blinks, gasp ───
    def _apply_ceremony(self, out, ctx, frame, state, now: float):
        """The Director's drop ceremony, as the ceiling experiences it. Every
        field is read through getattr with a neutral default, so a pre-S3
        Director (or none at all) renders exactly the un-ceremonied program —
        v2 equivalence by construction."""
        g = getattr
        if frame is None:
            return self._ambient_floor(out, ctx, float(getattr(state, "sample_smth", 0.0)) / 255.0)

        # Trench / gasp: S3 publishes a room-dim scalar; honor the first
        # mechanism present and degrade to 1.0 when none is.
        dim = 1.0
        for key in ("ceremony_dim", "room_dim", "trench_dim"):
            v = g(frame, key, None)
            if v is not None:
                dim = _clip01(float(v))
                break
        stage = str(g(frame, "ceremony_stage", g(frame, "ceremony", "")) or "")
        gasp = dim <= 0.001 or stage == "gasp"
        if gasp:
            out[:] = 0.0            # the one licensed all-black frame
            return out

        bars = float(g(frame, "bars_to_drop", -1.0))
        level = int(g(frame, "drop_ceremony", 0) or 0)

        # Convergence: booth -> back row fill across the last 4 bars — the
        # ceiling points at the booth before the booth erupts.
        if level >= 2 and 1.0 < bars <= 4.0:
            frac = _clip01((4.0 - bars) / 3.0)
            d = np.asarray(ctx.depth, dtype=np.float32)
            lit = np.clip((frac - d) / 0.12 + 0.5, 0.0, 1.0).astype(np.float32)
            idx = np.clip(d * 255, 0, 255).astype(np.int32)
            fill_rgb = _mix(ctx.lut[idx], ctx.accent[None, :], 0.5)
            fill = (fill_rgb * ((0.30 + 0.40 * frac) * lit)[:, None])[:, None, :]
            out = _LP._brighter(out, fill)      # SELECT, never channel-max

        # Unison blinks, last bar: the whole room speaks at once. WHITE is
        # licensed here (final-bar blinks) and nowhere else outside the hit.
        if level >= 1 and 0.0 <= bars <= 1.0:
            if self.accent_due(now, frame, LED_BEAT_LEAD_S):
                self._blink_t = now
            if now - self._blink_t < _BLINK_S:
                out[:] = _WHITE

        # The dim itself is NOT re-applied here: the Director folds room_dim
        # into the published grand_master, and the EffectRunner applies that
        # at the controller (set_output_gain) to every pixel this host sends.
        # Multiplying it into the buffer as well would SQUARE the trench on
        # the ceiling (0.22 -> 0.05) while the movers ride it once. `dim` is
        # consumed above purely as the gasp signal and below as the ambient-
        # floor gate.

        loud = g(frame, "loud", None)
        if loud is None:
            loud = g(frame, "energy", 0.0)
        return self._ambient_floor(out, ctx, float(loud), dim)

    def _white_pop(self, out, frame, now: float):
        """The WHITE POP busk moment (BUSKING §5 r8; deviation #69 closure —
        RB2 names the voice): ONE clean white ceiling pop. Full white for a
        blink (the ceremony blink width, so the two whites read as one
        vocabulary), then easing out inside its beat. White stays licensed
        only at the drop hit, the final-bar blinks and THIS sanctioned
        moment; the blend is convex toward the hull's white vertex, so the
        realism group's hull gate still holds. Neutral (no moment, no
        Director) is byte-identical by construction."""
        if frame is None:
            return out
        if str(getattr(frame, "moment", "") or "") != "white_pop":
            return out
        t0 = float(getattr(frame, "moment_t0", 0.0) or 0.0)
        if t0 <= 0.0:
            return out
        bpm = float(getattr(frame, "bpm", 0.0) or 0.0)
        beat = (60.0 / bpm
                if bool(getattr(frame, "beat_reliable", False)) and bpm > 0.0
                else 0.5)
        age = now - t0
        if not 0.0 <= age < beat:
            return out
        if age < _BLINK_S:
            w = 1.0
        else:
            w = 1.0 - _clip01((age - _BLINK_S) / max(1e-3, beat - _BLINK_S))
            w *= w                   # eased OUT — a pop, not a swell
        return _mix(out, _WHITE, w)

    def _ambient_floor(self, out, ctx, loud: float, dim: float = 1.0):
        """No all-black ceiling while the room is loud (outside the gasp):
        a barely-visible coat of the palette gradient, per row, scaled so its
        peak 8-bit channel is ~LED_AMBIENT_FLOOR. Applied AFTER the trench
        dim, so a deep trench still leaves the coat."""
        if self._floor8 <= 0.0 or loud <= 0.05 or dim <= 0.02:
            return out
        d = np.asarray(ctx.depth, dtype=np.float32)
        idx = np.clip(d * 255, 0, 255).astype(np.int32)
        rows = ctx.lut[idx]
        peak = np.maximum(rows.max(axis=1), 1.0)
        coat = rows * (self._floor8 / peak)[:, None]
        return _LP._brighter(out, coat[:, None, :])
