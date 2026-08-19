"""
effects.programs.peaks — the loud end: the build's hammer-cock (charge) and
the peak-section wall (strobe_wall). The only two programs licensed to
strobe, both through the base class's one wall-clock _gate().

v4 (CHOREOGRAPHY 8.3 arc B, RC rec 2B): strobe_wall stays out of every auto
ring (deviation 23 — strobe scarcity is the house grammar), but the STROBE
drop arc may now license it during FILL bars only, budget-metered. The wall
voice itself lives in wall_strobe_fill() so shockwave's B-arc fill and a
Director-cast strobe_wall render the identical, identically-metered thing.
"""
from __future__ import annotations

import numpy as np

from .base import (LedProgram, _WHITE, _beat_s, _clip01, _dt, _ease, _mix,
                   _now, _peak_energy, arc_id)


def wall_strobe_promo(prog: LedProgram, ctx, f, prof: dict, buf: np.ndarray,
                      rows: np.ndarray, d: np.ndarray,
                      gate_age: float) -> np.ndarray:
    """v4.2 (CHOREOGRAPHY 9.4) — strobe_wall PROMOTED into the impact
    HIT + BURST for arcs A/B: the WLED strips are the room's brightest
    strobe surface, so the drop OPENS on them. Full-brightness WHITE and
    accent ALTERNATING rows, chopped by the ONE budgeted wall-clock gate
    (house 10 Hz ceiling and the strobe_budget_left soft-stop both live
    in LedProgram._gate; the Director bills these ceiling seconds at
    LED_STROBE_WEIGHT — half the lamp cost). The OFF half-cycle keeps a
    full accent wall — the impact stays full-brightness; the chop is the
    strobe, never a blackout."""
    n = len(d)
    hz = float(prof.get("strobe_hz", 8.0))
    lit = prog._gate(gate_age, hz)
    idx = np.rint(d * (n - 1)).astype(np.int32)
    cyc = int(gate_age * max(0.5, hz)) % 2
    grp = (idx % 2 == cyc).astype(np.float32)[:, None]
    if lit:
        front = _WHITE[None, :] * grp + ctx.accent[None, :] * (1.0 - grp)
        return prog._paint(buf, front, np.ones(n, np.float32))
    # off half-cycle (or budget spent): the accent wall, still bright
    front = _mix(rows, ctx.accent[None, :], 0.7)
    return prog._paint(buf, front, np.full(n, 0.45, np.float32))


def wall_strobe_fill(prog: LedProgram, ctx, f, prof: dict, buf: np.ndarray,
                     rows: np.ndarray, d: np.ndarray, gate_age: float,
                     env: float) -> np.ndarray:
    """The STROBE arc's fill voice: a full-ceiling ACCENT wall chopped by the
    ONE budgeted wall-clock gate (LedProgram._gate — house 10 Hz ceiling and
    the Director's strobe_budget_left soft-stop both live there). Odd/even
    row alternation per flash cycle walks the DEPTH index, so it reads the
    same whichever wall strip 0 hangs on. gate_age is the drop's own age
    (now - last_drop_t): deterministic and fps-invariant, the same clock the
    burst's 8 Hz gate rides."""
    n = len(d)
    floor = float(prof["base_floor"])
    lit = prog._gate(gate_age, float(prof.get("strobe_hz", 8.0)))
    if not lit:
        # OFF half-cycle (or budget spent): the coat, never black.
        return prog._paint(buf, rows, np.full(n, floor, np.float32))
    cyc = int(gate_age * float(prof.get("strobe_hz", 8.0))) % 2
    idx = np.rint(d * (n - 1)).astype(np.int32)
    grp = (idx % 2 == cyc).astype(np.float32)
    front = _mix(rows, ctx.accent[None, :], (0.9 * grp)[:, None])
    gain = floor * 2.0 + 0.95 * _clip01(env) * grp
    return prog._paint(buf, front, gain)


class Charge(LedProgram):
    """Lift — light drains from the back of the room and PILES AGAINST THE
    BOOTH EDGE as build_intensity rises: the room cocks the hammer toward
    the drop's point of origin, the same direction the shockwave will erupt
    from. With a trusted grid the final bar lands four unison WHITE blinks
    with the movers (BuildRise's own timestamp gate), and the final HALF-bar
    is this program's one licensed strobe window."""
    name, label = "charge", "Charge"

    def _init_state(self) -> None:
        super()._init_state()
        self._strobe_t0 = -1.0

    def render(self, ctx) -> np.ndarray:
        f = self._sync(ctx)
        prof = self._prof(f)
        now = _now(ctx)
        d = np.asarray(ctx.depth, dtype=np.float32)
        buf = self._zeros(ctx)

        b = _ease(f.build_intensity)
        # The pile-up: weight collapses toward depth 0 as the build rises.
        sharp = 1.0 + 6.0 * b
        w = (1.0 - d) ** sharp
        peak = float(w.max()) or 1.0
        gain = (float(prof["base_floor"]) * 2.0
                + (0.15 + 0.80 * b) * (w / peak))

        rows = self._rows_rgb(ctx, d)
        rows = _mix(rows, ctx.accent[None, :], (0.40 * b * (1.0 - d))[:, None])

        # Same commitment rule as BuildRise: "one bar out" is a claim only a
        # trusted phrase clock may make.
        committed = f.beat_reliable and f.build_intensity > 0.6
        final_bar = committed and f.phrase_pos > 0.875
        half_bar = committed and f.phrase_pos > 0.9375
        blink = final_bar and (now - self._last_accent_t) < 0.12

        if half_bar:
            if self._strobe_t0 < 0.0:
                self._strobe_t0 = now
            lit = self._gate(now - self._strobe_t0, float(prof["strobe_hz"]))
            if lit or blink:
                buf[:] = _WHITE
            else:
                self._paint(buf, rows, gain * 0.25)
            return buf
        self._strobe_t0 = -1.0

        if blink:
            # Four clean unison hits — contrast over shimmer, all rows.
            buf[:] = _WHITE
            return buf
        if final_bar:
            gain = gain * 0.35                  # base drops away between hits
        return self._paint(buf, self._sat(rows, prof), gain)


class StrobeWall(LedProgram):
    """Peak (edm/dnb) — hard beat-locked full-ceiling ACCENT pulses with
    odd/even row alternation, doubling to eighth-note pulses only above the
    peak-energy threshold (and only when the doubled rate still clears the
    10 Hz house rule). Pulses, never continuous strobe: each hit is an
    analytic decay envelope, so the wall reads identically at any fps.

    v4: the ONE context in which this wall truly STROBES is a STROBE-arc
    FILL bar (drop_arc B, drop_fill > 0, sustain), through the budgeted
    gate. Everywhere else — manual cast, berserk word, any other arc or
    block — it keeps the beat-locked pulses above and nothing more."""
    name, label = "strobe_wall", "Strobe Wall"

    _TAU = 0.10                    # pulse decay (seconds)

    def render(self, ctx) -> np.ndarray:
        f = self._sync(ctx)
        prof = self._prof(f)
        now = _now(ctx)
        n = int(ctx.n_strips)
        d = np.asarray(ctx.depth, dtype=np.float32)
        buf = self._zeros(ctx)

        # v4 licence (CHOREOGRAPHY 8.3 B): STROBE-arc fills only, metered.
        if (arc_id(f.drop_arc) == "B" and f.drop_phase == "sustain"
                and f.drop_fill > 0.0 and f.last_drop_t > 0.0):
            age = now - f.last_drop_t
            if age >= 0.0:
                rows = self._rows_rgb(ctx, d)
                out = wall_strobe_fill(self, ctx, f, prof, buf, rows, d, age,
                                       max(0.25, f.drop_env))
                return self._fill_blip(ctx, f, out)

        beat_s = self._step_beat_s(f, prof)
        double = (f.energy >= _peak_energy()
                  and (2.0 / max(1e-3, beat_s)) <= 10.0)

        age = now - self._last_accent_t
        env = float(np.exp(-age / self._TAU)) if age >= 0.0 else 0.0
        group = self._accent_i % 2
        if double and age >= 0.5 * beat_s:
            mid = float(np.exp(-(age - 0.5 * beat_s) / self._TAU))
            if mid > env:
                env, group = mid, (self._accent_i + 1) % 2
        env = _clip01(env)

        # Odd/even ROW alternation walks the DEPTH index, so it reads as the
        # same pattern whichever wall strip 0 hangs on.
        depth_idx = np.rint(d * (n - 1)).astype(np.int32)
        lit = (depth_idx % 2 == group).astype(np.float32)

        rows = self._rows_rgb(ctx, d)
        gain = float(prof["base_floor"]) * 2.0 + 0.95 * env * lit
        rows = _mix(rows, ctx.accent[None, :], (0.85 * env * lit)[:, None])
        out = self._paint(buf, self._sat(rows, prof), gain)
        # RD R4 fill parity: the wall acknowledges the phrase turnaround too.
        return self._fill_blip(ctx, f, out)
