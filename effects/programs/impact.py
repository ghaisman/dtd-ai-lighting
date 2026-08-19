"""
effects.programs.impact — the drop and its residue.

shockwave renders the room's ONE drop envelope (frame.drop_phase /
frame.drop_env, t=0 = frame.last_drop_t — the same timestamp the movers'
frozen FAN, the laser burst and the triangle strobe key off, so the ceiling
erupts on the same millisecond). afterglow_embers is what the shockwave
leaves on the ceiling when the room comes down.

v4 (CHOREOGRAPHY 8.3 / RC rec 1-2, LED-side): shockwave is arc-aware. Inside
a sustained drop the Director publishes the 8-bar block clock (drop_block /
drop_fill / drop_arc / drop_escalation) and shockwave voices the arc:

    A CHASE   fast depth waves, direction flipped per block; fills double
              the chase DENSITY (a half-bar-spaced crest pair).
    B STROBE  the frozen wall — steady, chase-deck row grouping rotating per
              block; strobe_wall's true strobe is licensed ONLY in the fill
              bar, through the budgeted gate (peaks.wall_strobe_fill).
    C CANOPY  per-bar depth chases under the movers' canopy; blocks step the
              chase texture (single wide crest <-> half-bar pair); no strobe.
    D WUB     brightness plateau riding frame.wub, per-block texture
              rotation; no gate strobes on the ceiling.
    E SOFT    wide soft bloom waves; the SWITCH is a LIT GLIDE (the accent
              weight eases across the arrival bar); zero strobe.

The SWITCH participation is ONE dimension per arc (direction, grouping,
texture or accent — never several at once, per contract 8.3/Team D). IMPACT
(bar 0: hit+burst) and RESOLVE (tail) render the untouched v3 branches, and
drop_arc=='' falls through to the v3 sustain byte-identically.
"""
from __future__ import annotations

import numpy as np

import config as cfg

from .base import (LedProgram, _WHITE, _beat_s, _clip01, _dt, _ease, _mix,
                   _now, _wave, arc_id)
from .peaks import wall_strobe_fill, wall_strobe_promo

# v4.2 (CHOREOGRAPHY 9.4): one full-room strobe bar per this many bars —
# the odd block's FILL joins the movers' unison bar on the same clock.
_FULL_ROOM_BARS = max(8, int(getattr(cfg, "FULL_ROOM_STROBE_BARS", 16)))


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
            # v4.2 (9.4): strobe-forward drops — arcs A/B open on the
            # PROMOTED strobe wall (white/accent alternating rows, <= 10
            # Hz wall-clock, budget-metered at LED_STROBE_WEIGHT). No arc
            # ('' and every other id) keeps the v3 solid wall bit-exact.
            if arc_id(f.drop_arc) in ("A", "B"):
                return wall_strobe_promo(self, ctx, f, prof, buf, rows,
                                         d, age)
            buf[:] = _mix(ctx.accent, _WHITE, 0.7)
            return buf

        if phase == "burst" and age >= 0.0:
            if arc_id(f.drop_arc) in ("A", "B"):
                # 9.4: the promotion carries through the whole burst —
                # the ceiling IS the impact's strobe surface on these arcs.
                return wall_strobe_promo(self, ctx, f, prof, buf, rows,
                                         d, age)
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

        if phase == "sustain":
            arc = arc_id(f.drop_arc)
            if arc:
                return self._render_arc(ctx, f, prof, arc, buf, rows, d,
                                        floor, now, age)
            # drop_arc=='' — fall through to the v3 sustain (the breathing
            # coat below), byte-identical: the identity gate's path.

        # "none" — calm breathing gradient; being pinned must not freeze us.
        breath = _wave(self._phase_s(ctx, "idle", 8.0))
        gain = floor * 2.0 + (0.10 + 0.25 * f.loud) * (0.75 + 0.25 * breath)
        return self._paint(buf, self._sat(rows, prof),
                           np.full(len(d), gain, np.float32))

    # ── v4: the drop-arc RIDE/FILL/SWITCH voices (see module docstring) ─
    def _render_arc(self, ctx, f, prof: dict, arc: str, buf: np.ndarray,
                    rows: np.ndarray, d: np.ndarray, floor: float,
                    now: float, age: float) -> np.ndarray:
        env = max(0.25, _clip01(f.drop_env))     # the plateau level
        block = max(0, int(f.drop_block))
        fill = _clip01(f.drop_fill)
        esc = max(0, min(2, int(f.drop_escalation)))
        n = len(d)

        # ── v4.2 (9.4): the FULL-ROOM strobe bar — once per
        # _FULL_ROOM_BARS the odd block's fill joins the movers' unison
        # strobe bar with the same budgeted wall voice arc B's fills run.
        blocks_per = max(1, int(round(_FULL_ROOM_BARS / 8.0)))
        if (arc in ("A", "D") and fill > 0.0 and age >= 0.0
                and block % blocks_per == blocks_per - 1):
            return wall_strobe_fill(self, ctx, f, prof, buf, rows, d,
                                    age, env)

        if arc == "A":
            # CHASE — fast depth waves; the block's ONE switch dimension is
            # DIRECTION (booth->back on even blocks, back->booth on odd).
            # The fill's double-time acknowledgment is chase DENSITY: a
            # half-bar-spaced crest PAIR, not a faster clock (RC rec 2A);
            # escalation raises the crest rate.
            rate = 2.0 + float(esc)              # crests per bar
            p = self._phase(ctx, f, "arcA", 1.0 / rate)
            sigma = 0.14
            offsets = (0.0, 0.5) if fill > 0.0 else (0.0,)
            w = np.zeros(n, dtype=np.float32)
            for k in offsets:
                pos = ((p + k) % 1.0) * (1.0 + 4.0 * sigma) - 2.0 * sigma
                if block % 2 == 1:
                    pos = 1.0 - pos
                np.maximum(w, np.exp(-0.5 * ((d - pos) / sigma) ** 2)
                           .astype(np.float32), out=w)
            front = _mix(rows, ctx.accent[None, :], (0.80 * w)[:, None])
            gain = floor * 2.0 + (0.30 + 0.65 * env) * w
            return self._paint(buf, front, gain)

        if arc == "B":
            if fill > 0.0 and age >= 0.0:
                # strobe_wall LICENSED here only — through the budgeted gate.
                return wall_strobe_fill(self, ctx, f, prof, buf, rows, d,
                                        age, env)
            # RIDE: the frozen wall. The block's ONE switch dimension is the
            # chase-deck ROW GROUPING (all -> odd/even -> booth-half), with
            # bar parity swapping which group is hot; per-beat pulse lift is
            # the only motion — pulses, never a strobe, outside the fill.
            idx = np.rint(d * (n - 1)).astype(np.int32)
            pat = block % 3
            if pat == 0:
                grp = np.ones(n, dtype=np.float32)
            elif pat == 1:
                grp = (idx % 2 == 0).astype(np.float32)
            else:
                grp = (d < 0.5).astype(np.float32)
            if pat and int(max(0.0, f.drop_bar)) % 2 == 1:
                grp = 1.0 - grp
            lift = float(np.exp(-max(0.0, now - self._last_accent_t) / 0.10))
            front = _mix(rows, ctx.accent[None, :],
                         (0.50 * grp * env)[:, None])
            gain = (floor * 2.0
                    + (0.30 + 0.45 * env) * (0.35 + 0.65 * grp)
                    * (1.0 + 0.25 * lift))
            return self._paint(buf, front, gain)

        if arc == "C":
            # CANOPY/DEPTH — the ceiling's per-bar depth chase under the
            # movers' canopy. The block's ONE switch dimension is chase
            # TEXTURE: a single wide crest on even blocks, a half-bar pair
            # on odd; fills run the pair regardless (denser, never faster).
            pairs = (block % 2 == 1) or fill > 0.0
            p = self._phase(ctx, f, "arcC", 1.0)     # one lap per bar
            sigma = 0.22
            offsets = (0.0, 0.5) if pairs else (0.0,)
            w = np.zeros(n, dtype=np.float32)
            for k in offsets:
                pos = ((p + k) % 1.0) * (1.0 + 4.0 * sigma) - 2.0 * sigma
                np.maximum(w, np.exp(-0.5 * ((d - pos) / sigma) ** 2)
                           .astype(np.float32), out=w)
            front = _mix(rows, ctx.accent[None, :], (0.60 * w)[:, None])
            gain = floor * 2.0 + (0.30 + 0.55 * env) * w
            return self._paint(buf, self._sat(front, prof), gain)

        if arc == "D":
            # WUB — the plateau rides the 40-120 Hz follower; the block's
            # ONE switch dimension is TEXTURE (solid -> odd/even -> booth
            # ridge -> centre ridge). No gate strobes on the ceiling: the
            # wub LFO is the motion.
            wub = _clip01(f.wub)
            level = env * (0.45 + 0.55 * wub)
            idx = np.rint(d * (n - 1)).astype(np.int32)
            tex = block % 4
            if tex == 0:
                shape = np.ones(n, dtype=np.float32)
            elif tex == 1:
                shape = 0.55 + 0.45 * (idx % 2 == 0).astype(np.float32)
            elif tex == 2:
                shape = (0.55 + 0.45 * (1.0 - d)).astype(np.float32)
            else:
                shape = (0.55 + 0.45
                         * (1.0 - np.abs(2.0 * d - 1.0))).astype(np.float32)
            front = _mix(rows, ctx.accent[None, :],
                         np.clip(0.55 * wub * shape, 0.0, 1.0)[:, None])
            gain = floor * 2.0 + 0.90 * level * shape
            return self._paint(buf, front, gain)

        # E SOFT — wide slow bloom waves, zero strobe; the SWITCH is a LIT
        # GLIDE: the accent weight steps per block and EASES across the
        # arrival bar (the one dimension, and no snap — house grammar).
        p = self._phase(ctx, f, "arcE", 2.0)         # one bloom per 2 bars
        sigma = 0.45
        pos = p * (1.0 + 4.0 * sigma) - 2.0 * sigma
        w = np.exp(-0.5 * ((d - pos) / sigma) ** 2).astype(np.float32)
        bar_in = f.drop_bar - 8.0 * block if f.drop_bar >= 0.0 else 1.0
        step = _ease(_clip01(bar_in))
        wa_prev = 0.25 + 0.20 * float((block - 1) % 2)
        wa_cur = 0.25 + 0.20 * float(block % 2)
        wa = wa_prev + (wa_cur - wa_prev) * step
        front = _mix(rows, ctx.accent[None, :],
                     np.clip(wa + 0.35 * w, 0.0, 1.0)[:, None])
        gain = floor * 2.0 + (0.25 + 0.45 * env) * (0.35 + 0.65 * w)
        return self._paint(buf, self._sat(front, prof), gain)


class AfterglowEmbers(LedProgram):
    """Afterglow — the shockwave's residue. Per-beat SOFT depth pulses floored
    on drop_env, cooling from the accent toward the palette's dark end as the
    envelope dies, plus a thinning trickle of embers. The hand-over from
    shockwave decays instead of cutting; when drop_env reaches zero this is a
    dim ember coat that any groove look can relight from.

    v4 (RD R3/R8 texture floor): the trickle keeps a minimum rate once the
    envelope is spent and a slow shimmer grains the coat, so a room parked in
    afterglow never freezes. The phrase-turnaround blip joins ONLY after
    drop_env reaches zero — CHOREOGRAPHY 7.7's afterglow discipline: no new
    gestures during a drop tail (the shimmer is a continuous texture layer,
    not a gesture; recorded as such per RD's risk note)."""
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

        # Texture floor: a slow drifting grain over the coat (scales DOWN
        # only, so the hull holds) — the cooled room still smoulders.
        x = np.linspace(0.0, 1.0, m, dtype=np.float32)
        sh = self._phase_s(ctx, "shimmer", 5.0)
        shim = (1.0 - 0.25 * (0.5 + 0.5 * np.sin(
            2.0 * np.pi * (x[None, :] * 3.0 - sh)
            + d[:, None] * 2.4))).astype(np.float32)
        buf *= shim[:, :, None]

        # The thinning ember trickle, densest right after the slam — floored
        # once the envelope is spent (RD R8: the coat keeps breathing).
        if self._e is None or self._e.shape != (n, m):
            self._e = np.zeros((n, m), dtype=np.float32)
        self._e *= np.float32(np.exp(-dt / self._TAU))
        rate = (18.0 * float(prof["sparkle_density"])
                * max(0.45, 0.2 + 0.8 * env))
        k = self._rng.poisson(max(0.0, rate * dt))
        if k > 0:
            si = self._rng.integers(0, n, size=k)
            li = self._rng.integers(0, m, size=k)
            self._e[si, li] = 1.0
        e = self._e[:, :, None]
        out = self._brighter(buf, hot[:, None, :] * e * (0.4 + 0.6 * env))
        # RD R4 fill parity — but only once the tail is truly over (7.7).
        if env <= 0.05:
            out = self._fill_blip(ctx, f, out, amp=0.8)
        return out
