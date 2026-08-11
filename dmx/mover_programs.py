"""
dmx.mover_programs — what the line of heads does while the Director conducts.

scenes.py is a cue list: buttons an operator presses. These are the automatic
looks the show director selects from musical structure, so they read
`ctx.show` (the Director's ShowFrame) instead of poking at raw audio — that is
the whole point of the Director: LEDs, movers and lasers agree on ONE beat, one
phrase clock and one drop envelope, and the room hits together.

Design language, because the rig is a LINE of 8 beams over the booth
(index 0 = leftmost; the centre of the room falls between heads 3 and 4):

  * symmetry first — heads mirror around the centre pair, so a fan opens like
    a fan instead of drifting off to one side of the room.
  * waves travel ALONG the line (a phase offset per head). It is the only
    thing that makes eight identical beams read as one instrument.
  * formations change on PHRASES, accents land on BEATS. A fan opens across
    exactly one phrase (via phrase_pos) so the move resolves where the music
    does; LFO rates are one cycle per N bars locked to bpm, and are integrated
    as phase rather than computed from now*hz, so a wobbling tempo estimate
    slides the motion instead of teleporting the beams.
  * tilt stays in the mid arc: over the crowd, not in their eyes, not lost in
    the ceiling.
  * strobe is rationed — the drop burst and the last bar of a build, nothing
    else — and rates are capped well under the 10 Hz house rule.

Signal discipline (same rule as scenes.py, applied harder): never one-frame
booleans. Beat accents come from `beat_count` changing, with `pulse_count` as
the fallback when the grid is not trusted, and everything else runs off
timestamps and decaying envelopes. A consumer that misses a frame here loses a
little brightness, never a cue.

With no Director attached (the legacy DMXShow, bench tools, tests) every
program still runs: _MoverProgram synthesises the same clocks from AudioState
timestamps, so nothing here depends on wave-2 wiring existing.
"""
from __future__ import annotations

import logging
import math
from dataclasses import dataclass

import config as cfg

from .scenes import Scene

log = logging.getLogger("moverprog")

# ── House limits for a line of beams over a crowd ─────────────────────
TILT_FLOOR = 0.30          # below this the beams hit the booth / faces
TILT_CEIL = 0.88           # above this they are just painting the ceiling
STROBE_MAX = 0.5           # conservative: ~<10 Hz on these fixture curves
BLOOM_RIPPLE_S = 0.09      # centre pair → outermost head impulse delay


def _clip01(v: float) -> float:
    return 0.0 if v < 0.0 else 1.0 if v > 1.0 else float(v)


def _ease(x: float) -> float:
    """Smoothstep — formations accelerate out of the old shape and settle into
    the new one instead of ramping linearly like a machine."""
    x = _clip01(x)
    return x * x * (3.0 - 2.0 * x)


def _wave(phase: float) -> float:
    """Sine 0..1 from a 0..1 phase (scenes._lfo, but phase-integrated)."""
    return 0.5 + 0.5 * math.sin(2.0 * math.pi * phase)


def _swing(phase: float) -> float:
    """Sine -1..+1 from a 0..1 phase — the symmetric partner of _wave(), for
    offsets that must stay centred on where the beam already points."""
    return math.sin(2.0 * math.pi * phase)


def _pos(i: int, n: int) -> float:
    """0..1 position along the line (0 = leftmost head)."""
    return i / (n - 1) if n > 1 else 0.5


def _spread(i: int, n: int) -> float:
    """-0.5..+0.5, symmetric about the centre pair."""
    return _pos(i, n) - 0.5 if n > 1 else 0.0


def _dist(i: int, n: int) -> float:
    """0 at the centre pair .. 1 at the outermost heads."""
    return abs(_spread(i, n)) * 2.0


def _tilt(v: float) -> float:
    """Clamp into the arc that actually lands on the crowd."""
    return TILT_FLOOR if v < TILT_FLOOR else TILT_CEIL if v > TILT_CEIL else v


def _strobe(head, rate: float) -> None:
    """Every strobe in this module goes through here — one place to be sure we
    never ask a head for more than the house limit."""
    head.set_strobe(min(STROBE_MAX, max(0.0, rate)))


def _now(ctx) -> float:
    return float(getattr(ctx, "now", 0.0))


def _dt(ctx) -> float:
    """Frame time, clamped: a stalled frame must not authorise a huge step."""
    return max(0.0, min(0.25, float(getattr(ctx, "dt", 0.0))))


def _bands(ctx) -> tuple:
    """(low, mid, high) 0..1 from the analyzer's band energies."""
    st = getattr(ctx, "state", None)
    if st is None:
        return (0.0, 0.0, 0.0)
    return (_clip01(float(getattr(st, "energy_low", 0.0)) / 255.0),
            _clip01(float(getattr(st, "energy_mid", 0.0)) / 255.0),
            _clip01(float(getattr(st, "energy_high", 0.0)) / 255.0))


def _level(ctx) -> float:
    st = getattr(ctx, "state", None)
    return _clip01(float(getattr(st, "sample_smth", 0.0)) / 255.0) if st else 0.0


def _peak_energy() -> float:
    return float(getattr(cfg, "ENERGY_PEAK_THRESHOLD", 0.65))


# ── Palette bridge ────────────────────────────────────────────────────
# show/palettes.py lands in the same wave as this file, so the import is lazy
# and failure is survivable: "white" on these heads is the open (0) wheel slot,
# which is exactly the right thing to fall back to.
_PALETTES = None
_PALETTES_TRIED = False


def _palettes():
    global _PALETTES, _PALETTES_TRIED
    if not _PALETTES_TRIED:
        _PALETTES_TRIED = True
        try:
            from show.palettes import PALETTES
            _PALETTES = PALETTES
        except Exception:  # noqa: BLE001
            log.info("show.palettes unavailable; movers fall back to white")
            _PALETTES = None
    return _PALETTES


def _mover_color(f: "_Frame") -> str:
    """Colour-wheel slot name for the palette the room is currently on."""
    pal = _palettes()
    if pal:
        p = pal.get(f.palette)
        if p is not None:
            return str(getattr(p, "mover_color", "white") or "white")
    return "white"


# ── The one frame of show state every program reads ───────────────────
@dataclass
class _Frame:
    """Duck-typed read of ShowFrame — the subset the movers care about, with
    defaults so a missing Director degrades instead of raising."""
    beat_count: int = 0
    pulse_count: int = 0
    bar_count: int = 0
    phrase_count: int = 0
    phrase_pos: float = 0.0
    section: str = "steady"
    build_intensity: float = 0.0
    energy: float = 0.0
    drop_phase: str = "none"
    drop_env: float = 0.0
    palette: str = ""
    bpm: float = 0.0
    beat_reliable: bool = False


def _beat_s(f: _Frame) -> float:
    """Seconds per beat, with a musical stand-in when the grid is unsure."""
    bpm = f.bpm if (f.beat_reliable and f.bpm > 0.0) else 120.0
    return 60.0 / min(200.0, max(60.0, bpm))


def _bars_hz(f: _Frame, bars: float) -> float:
    """Cycles/sec for one full cycle every `bars` bars of 4/4."""
    return 1.0 / (4.0 * max(0.25, bars) * _beat_s(f))


# ──────────────────────────────────────────────────────────────────────
class _MoverProgram(Scene):
    """Shared machinery: bpm-locked phase integrators, beat/pulse edge
    tracking (with the pulse fallback), per-head envelopes sized to whatever
    is patched, and the ShowFrame fallback. Subclasses write render() only.

    Zone-agnostic on purpose: everything walks ctx.heads in patch order, so if
    the middle 4 are ever enabled the waves simply get longer.
    """
    name, label = "program", "Program"

    def __init__(self) -> None:
        self._init_state()

    # ── Lifecycle ─────────────────────────────────────────────────────
    def _init_state(self) -> None:
        self._ph: dict = {}            # integrated phases, keyed by role
        self._env: list = []           # per-head envelopes (sized lazily)
        self._beat_seen = None         # adopted on the first rendered frame,
        self._pulse_seen = None        #   so entering never fakes an accent
        self._phrase_seen = None
        self._accent = False           # this frame only — never read elsewhere
        self._accent_i = 0             # monotonic: survives missed frames
        self._last_accent_t = -1e9
        self._ripple_t = -1e9
        self._ripple_v = 0.0
        self._opening = True
        # Fallback clocks, used only when no ShowFrame is attached.
        self._fb_pulse_t = 0.0
        self._fb_pulse_n = 0
        self._fb_beat_n = 0
        self._fb_beat_ph = 0.0

    def enter(self, ctx) -> None:
        # NOTE: ctx.state may still be None here (DMXShow calls enter() at
        # construction time), so this must not touch the audio.
        self._init_state()

    # ── Show state ────────────────────────────────────────────────────
    def _read_show(self, ctx) -> _Frame:
        show = getattr(ctx, "show", None)
        if show is None:
            return self._fallback(ctx)
        g = getattr
        return _Frame(
            beat_count=int(g(show, "beat_count", 0)),
            pulse_count=int(g(show, "pulse_count", 0)),
            bar_count=int(g(show, "bar_count", 0)),
            phrase_count=int(g(show, "phrase_count", 0)),
            phrase_pos=_clip01(float(g(show, "phrase_pos", 0.0))),
            section=str(g(show, "section", "steady")),
            build_intensity=_clip01(float(g(show, "build_intensity", 0.0))),
            energy=_clip01(float(g(show, "energy", 0.0))),
            drop_phase=str(g(show, "drop_phase", "none")),
            drop_env=_clip01(float(g(show, "drop_env", 0.0))),
            palette=str(g(show, "palette", "")),
            bpm=float(g(show, "bpm", 0.0)),
            beat_reliable=bool(g(show, "beat_reliable", False)),
        )

    def _fallback(self, ctx) -> _Frame:
        """No Director attached: synthesise the same clocks from AudioState so
        every program still runs standalone. The counters are ours and
        monotonic; the edges come from timestamps and a phase wrap, never from
        a one-frame boolean."""
        st = getattr(ctx, "state", None)
        if st is None:
            return _Frame()
        now = _now(ctx)

        lpt = float(getattr(st, "last_pulse_t", 0.0))
        if lpt > self._fb_pulse_t:
            self._fb_pulse_t = lpt
            self._fb_pulse_n += 1

        bpm = float(getattr(st, "bpm", 0.0))
        reliable = float(getattr(st, "grid_confidence", 0.0)) >= 0.4 and bpm > 0
        ph = _clip01(float(getattr(st, "beat_phase", 0.0)))
        if reliable and ph + 1e-6 < self._fb_beat_ph:
            self._fb_beat_n += 1
        self._fb_beat_ph = ph

        # Phrase clock from trusted beats when we have them, else a 120 BPM
        # stand-in so formations still change on something musical-shaped.
        bars = int(getattr(cfg, "PHRASE_BARS", 8))
        bpp = max(4, 4 * bars)
        if reliable:
            beats = self._fb_beat_n
            bar_count, phrase_count = beats // 4, beats // bpp
            phrase_pos = ((beats % bpp) + ph) / bpp
        else:
            cyc = now / (bpp * 0.5)
            bar_count, phrase_count = int(now / 2.0), int(cyc)
            phrase_pos = cyc % 1.0

        # Same piecewise envelope the Director publishes, so drop_slam behaves
        # identically with or without one.
        hit_s = float(getattr(cfg, "DROP_HIT_S", 0.5))
        burst_s = float(getattr(cfg, "DROP_BURST_S", 2.6))
        tail_s = float(getattr(cfg, "DROP_TAIL_S", 8.0))
        ldt = float(getattr(st, "last_drop_t", 0.0))
        age = (now - ldt) if ldt > 0 else 1e9
        if age < hit_s:
            phase, env = "hit", 1.0
        elif age < burst_s:
            phase = "burst"
            env = 1.0 - 0.35 * ((age - hit_s) / max(1e-6, burst_s - hit_s))
        elif age < tail_s:
            phase = "tail"
            env = 0.65 * (1.0 - (age - burst_s) / max(1e-6, tail_s - burst_s))
        else:
            phase, env = "none", 0.0

        return _Frame(
            beat_count=self._fb_beat_n,
            pulse_count=self._fb_pulse_n,
            bar_count=bar_count,
            phrase_count=phrase_count,
            phrase_pos=_clip01(phrase_pos),
            section=str(getattr(st, "section", "steady")),
            build_intensity=_clip01(float(getattr(st, "build_intensity", 0.0))),
            energy=_level(ctx),
            drop_phase=phase,
            drop_env=_clip01(env),
            palette="",
            bpm=bpm,
            beat_reliable=reliable,
        )

    def _sync(self, ctx) -> _Frame:
        """Read the show state and advance the accent edge detector. Every
        render() starts with this."""
        f = self._read_show(ctx)
        if self._beat_seen is None:
            self._beat_seen, self._pulse_seen = f.beat_count, f.pulse_count

        # Beat when the grid is trusted, pulse otherwise — counters compared
        # with !=, so a Director restart re-syncs instead of going deaf.
        if f.beat_reliable:
            hit = f.beat_count != self._beat_seen
        else:
            hit = f.pulse_count != self._pulse_seen
        self._beat_seen, self._pulse_seen = f.beat_count, f.pulse_count

        self._accent = hit
        if hit:
            self._accent_i += 1
            self._last_accent_t = _now(ctx)
        return f

    # ── Motion + envelope helpers ─────────────────────────────────────
    def _phase(self, ctx, f: _Frame, key: str, bars: float) -> float:
        """Integrated 0..1 phase for one cycle per `bars` bars. Integrating
        (rather than now*hz) means a bpm correction bends the motion instead
        of jumping the beams across the room."""
        p = (self._ph.get(key, 0.0) + _bars_hz(f, bars) * _dt(ctx)) % 1.0
        self._ph[key] = p
        return p

    def _envs(self, n: int) -> list:
        if len(self._env) != n:
            self._env = [0.0] * n
        return self._env

    def _decay_env(self, ctx, n: int, tau: float) -> list:
        """Per-head envelopes decayed for this frame; callers poke 1.0 into the
        heads an accent should light."""
        env = self._envs(n)
        k = math.exp(-_dt(ctx) / max(1e-3, tau))
        for i in range(n):
            env[i] *= k
        return env

    def _ripple(self, ctx, n: int, tau: float, trigger: bool,
                strength: float = 1.0, spread_s: float = BLOOM_RIPPLE_S) -> list:
        """Impulse that starts at the centre pair and walks out to the ends.
        Analytic (age-based) rather than per-frame stepping, so it is identical
        at 40 Hz and 200 Hz and survives overlapping accents."""
        env = self._envs(n)
        now, dt = _now(ctx), _dt(ctx)
        if trigger:
            self._ripple_t = now
            self._ripple_v = _clip01(strength)
        k = math.exp(-dt / max(1e-3, tau))
        for i in range(n):
            age = now - self._ripple_t - _dist(i, n) * spread_s
            target = (self._ripple_v * math.exp(-age / max(1e-3, tau))
                      if age >= 0.0 else 0.0)
            env[i] = max(env[i] * k, min(1.0, target))
        return env

    def render(self, ctx) -> None:
        raise NotImplementedError


# ──────────────────────────────────────────────────────────────────────
class Drift(_MoverProgram):
    """Idle and silence. Almost nothing happens, slowly: a 16-bar breath opens
    and closes the line, a lazy tilt wave rolls across it, dimmers barely
    alive. This is the look between songs — it must never take attention."""
    name, label = "drift", "Drift"

    def render(self, ctx) -> None:
        f = self._sync(ctx)
        heads = ctx.heads
        n = len(heads)
        if n == 0:                      # nothing patched — nothing to conduct
            return
        color = _mover_color(f)
        breath = _wave(self._phase(ctx, f, "breath", 16.0))
        roll = self._phase(ctx, f, "roll", 24.0)
        vol = _level(ctx)
        for i, h in enumerate(heads):
            h.set_pan(0.5 + _spread(i, n) * (0.30 + 0.30 * breath))
            h.set_tilt(_tilt(0.62 + 0.10 * _swing(roll + _pos(i, n) * 0.5)))
            chase = _wave(roll * 2.0 - _pos(i, n))
            h.set_dimmer(0.07 + 0.10 * chase + 0.12 * vol)
            h.set_color(color)
            h.set_gobo("open")
            h.set_strobe(0.0)
            h.set_prism(False)


class LineWave(_MoverProgram):
    """The groove signature: a tilt wave travels along the line while the whole
    line sways in pan. The wave crosses the rig in 2 bars normally and 1 bar
    once `energy` is past the peak threshold — the director asks for the same
    program and the music decides whether it is the fast one. Accents light
    symmetric PAIRS, walking centre→edges, so the beat reads as a chase across
    the booth rather than a flat flash."""
    name, label = "line_wave", "Line Wave"

    def render(self, ctx) -> None:
        f = self._sync(ctx)
        heads = ctx.heads
        n = len(heads)
        if n == 0:                      # nothing patched — nothing to conduct
            return
        color = _mover_color(f)
        low, _mid, _high = _bands(ctx)
        fast = f.energy >= _peak_energy()

        wave = self._phase(ctx, f, "wave", 1.0 if fast else 2.0)
        sway = self._phase(ctx, f, "sway", 8.0)
        env = self._decay_env(ctx, n, 0.45 * _beat_s(f))
        if self._accent:
            pairs = max(1, (n + 1) // 2)
            k = pairs - 1 - (self._accent_i % pairs)   # centre pair first
            for j in (k, n - 1 - k):
                if 0 <= j < n:
                    env[j] = 1.0

        for i, h in enumerate(heads):
            ph = wave - _pos(i, n)                    # crest travels left → right
            h.set_pan(0.5 + _spread(i, n) * 0.55 + 0.12 * _swing(sway))
            h.set_tilt(_tilt(0.56 + 0.16 * _swing(ph)))
            h.set_dimmer(0.22 + 0.28 * _wave(ph) + 0.18 * low + 0.42 * env[i])
            h.set_color(color)
            h.set_gobo("open")
            h.set_strobe(0.0)
            h.set_prism(False)


class Crossover(_MoverProgram):
    """Beams trade sides: the left half sweeps right, the right half sweeps
    left, one full exchange every 4 bars (2 at peak energy). The interesting
    moment is the collapse — halfway through the cycle every head points at
    the same spot and the line reads as a single column — so the dimmer dips
    into it and swells back out. Odd/even heads carry opposite tilt offsets so
    the crossing separates in height instead of smearing into one line."""
    name, label = "crossover", "Crossover"

    def render(self, ctx) -> None:
        f = self._sync(ctx)
        heads = ctx.heads
        n = len(heads)
        if n == 0:                      # nothing patched — nothing to conduct
            return
        color = _mover_color(f)
        low, _mid, high = _bands(ctx)

        bars = 2.0 if f.energy >= _peak_energy() else 4.0
        p = self._phase(ctx, f, "cross", bars)
        swing = math.cos(2.0 * math.pi * p)           # +1 fanned, -1 mirrored
        open_amt = abs(swing)                         # 0 at the collapse

        env = self._decay_env(ctx, n, 0.4 * _beat_s(f))
        if self._accent:
            group = self._accent_i % 2                # odd/even call+response
            for j in range(n):
                if j % 2 == group:
                    env[j] = 1.0

        for i, h in enumerate(heads):
            side = 1.0 if (i % 2) else -1.0
            h.set_pan(0.5 + _spread(i, n) * 0.9 * swing)
            h.set_tilt(_tilt(0.56 + 0.10 * side * _swing(p)))
            h.set_dimmer(0.20 + 0.30 * open_amt + 0.15 * low
                         + 0.10 * high + 0.35 * env[i])
            h.set_color(color)
            h.set_gobo("open")
            h.set_strobe(0.0)
            h.set_prism(False)


class PhraseFan(_MoverProgram):
    """The formation change you can hear coming. The fan opens across exactly
    ONE phrase and closes across the next, eased so it lands on the phrase
    boundary and not a beat before. Heads join the move in order of distance
    from the centre — the middle pair leads, the ends arrive last — and the
    dimmer follows them out, so the shape itself is the effect. Nothing else
    moves much; the phrase IS the move."""
    name, label = "phrase_fan", "Phrase Fan"

    def render(self, ctx) -> None:
        f = self._sync(ctx)
        heads = ctx.heads
        n = len(heads)
        if n == 0:                      # nothing patched — nothing to conduct
            return
        color = _mover_color(f)
        low, mid, _high = _bands(ctx)

        if self._phrase_seen is None:
            self._phrase_seen = f.phrase_count
        elif f.phrase_count != self._phrase_seen:
            self._phrase_seen = f.phrase_count
            self._opening = not self._opening         # alternate open / close

        pos = _ease(f.phrase_pos)
        w = pos if self._opening else 1.0 - pos       # 0 = column, 1 = full fan
        shimmer = self._phase(ctx, f, "shimmer", 8.0)
        env = self._decay_env(ctx, n, 0.35 * _beat_s(f))
        if self._accent:
            env[self._accent_i % n] = 1.0             # a single travelling spark

        for i, h in enumerate(heads):
            d = _dist(i, n)
            reach = _clip01((w - d * 0.35) / 0.65)    # centre leads, ends follow
            h.set_pan(0.5 + _spread(i, n) * (0.12 + 0.85 * reach))
            h.set_tilt(_tilt(0.60 - 0.08 * d * reach
                             + 0.05 * _swing(shimmer + d * 0.5)))
            h.set_dimmer(0.16 + 0.34 * reach + 0.20 * mid + 0.12 * low
                         + 0.25 * env[i])
            h.set_color(color)
            h.set_gobo("open")
            h.set_strobe(0.0)
            h.set_prism(False)


class CenterBloom(_MoverProgram):
    """Peak and afterglow. Every accent blooms out of the centre pair: the two
    middle heads punch first, the impulse walks to the ends a few tens of
    milliseconds later, then decays. Position blooms with it — the fan opens
    on the hit and relaxes between hits — so the whole line breathes with the
    kick instead of only flashing."""
    name, label = "center_bloom", "Center Bloom"

    def render(self, ctx) -> None:
        f = self._sync(ctx)
        heads = ctx.heads
        n = len(heads)
        if n == 0:                      # nothing patched — nothing to conduct
            return
        color = _mover_color(f)
        low, _mid, _high = _bands(ctx)

        drift = self._phase(ctx, f, "drift", 8.0)
        strength = _clip01(0.55 + 0.45 * max(low, f.energy))
        env = self._ripple(ctx, n, 0.38 * _beat_s(f), self._accent, strength)
        # A drop tail still belongs to the drop. This program IS the
        # `afterglow` look, so it takes over from drop_slam mid-decay; without
        # a floor on the room's envelope the whole line cut from the burst
        # (full / strobing) to the ambient level in one 25 ms frame. Floor the
        # bloom on drop_env and the come-down decays instead of dropping.
        tail = f.drop_env if f.drop_phase == "tail" else 0.0

        for i, h in enumerate(heads):
            e = max(env[i], tail)
            # Kept inside what a 120 W head can physically track in one beat —
            # a bigger swing would just sit against the slew clamp and mush.
            h.set_pan(0.5 + _spread(i, n) * (0.28 + 0.42 * e)
                      + 0.08 * _swing(drift))
            h.set_tilt(_tilt(0.60 - 0.14 * e))         # punches up on the hit
            h.set_dimmer(0.14 + 0.12 * f.energy + 0.74 * e)
            h.set_color(color)
            h.set_gobo("open")
            h.set_strobe(0.0)
            h.set_prism(False)


class BuildRise(_MoverProgram):
    """The climb. Tilt lifts from the mid arc toward the high one, the fan
    narrows toward the centre, the dimmer swells and the shimmer speeds up —
    everything converging on one point ahead of the drop. In the final bar of a
    phrase, once the build is genuinely committed (>0.6), each accent adds a
    short white pre-hit strobe: the last four flashes before the room opens."""
    name, label = "build_rise", "Build Rise"

    def render(self, ctx) -> None:
        f = self._sync(ctx)
        heads = ctx.heads
        n = len(heads)
        if n == 0:                      # nothing patched — nothing to conduct
            return
        color = _mover_color(f)
        _low, mid, high = _bands(ctx)

        lift = _ease(f.build_intensity)
        p = self._phase(ctx, f, "rise", 4.0 - 3.0 * lift)   # tightens as it climbs
        # Pre-hits are timestamp-gated, so a missed frame costs brightness, not
        # the flash: on for 100 ms after each accent, final bar only.
        # `beat_reliable` is part of the gate: "one bar out" is a claim about
        # the phrase clock, and an untrusted grid has no phrase clock to make
        # it with. Without this the strobe fired on every pulse of an entire
        # filtered riser — the exact material where the grid drops out.
        final_bar = (f.beat_reliable and f.phrase_pos > 0.875
                     and f.build_intensity > 0.6)
        age = _now(ctx) - self._last_accent_t
        flash = final_bar and 0.0 <= age < 0.10

        for i, h in enumerate(heads):
            d = _dist(i, n)
            h.set_pan(0.5 + _spread(i, n) * (0.60 - 0.48 * lift))
            h.set_tilt(_tilt(0.50 + 0.30 * lift
                             + 0.06 * (1.0 - lift) * _swing(p + d * 0.5)))
            h.set_dimmer(_clip01(0.20 + 0.65 * lift + 0.15 * mid + 0.10 * high))
            h.set_color("white" if flash else color)
            h.set_gobo("open")
            _strobe(h, (0.35 + 0.15 * lift) if flash else 0.0)
            h.set_prism(False)


class DropSlam(_MoverProgram):
    """The drop, driven off ShowFrame.drop_phase so movers, LEDs and lasers ride
    one envelope:

      hit    snap (slew bypassed — the slam IS the cue) to the widest symmetric
             fan, dimmer full, prism spinning, wheel open/white.
      burst  odd/even strobe chase: the two interleaved halves trade the flash
             on every accent while the fan keeps sweeping, capped at the house
             strobe limit.
      tail   per-beat tilt bounces rippling out from the centre and decaying
             with drop_env, prism off, fan easing back in — the come-down, not
             a second drop.

    In AUTO the look hands over to `afterglow` (center_bloom) on the first
    trusted beat after the burst, so the `tail` branch renders the part-beat in
    between; pinned as an override it owns the whole tail, which is what it was
    written for. center_bloom floors its bloom on drop_env, so the two agree
    across the seam instead of cutting.
    """
    name, label = "drop_slam", "Drop Slam"

    def render(self, ctx) -> None:
        f = self._sync(ctx)
        heads = ctx.heads
        n = len(heads)
        if n == 0:                      # nothing patched — nothing to conduct
            return
        color = _mover_color(f)
        phase = f.drop_phase

        if phase == "hit":
            env = self._envs(n)
            for i, h in enumerate(heads):
                h.snap = True                      # bypass the slew clamp
                # Widest fan the CALIBRATED ARC holds. _spread is +/-0.5, so
                # the factor is the full-width span in scene space: 1.8 asked
                # for -0.40..1.40 and set_pan clipped it, collapsing heads 0+1
                # and 6+7 onto identical raw values at the mechanical stops —
                # and `snap` had just removed the slew clamp that would
                # otherwise have softened the slam into them.
                h.set_pan(0.5 + _spread(i, n) * 0.96)
                h.set_tilt(_tilt(0.52))
                h.set_dimmer(1.0)
                h.set_strobe(0.0)
                h.set_prism(True, rotate=0.65)
                h.set_color("white")
                h.set_gobo("open")
                env[i] = 1.0                       # primes the tail bounces
            self._ripple_t, self._ripple_v = _now(ctx), 1.0
            return

        if phase == "burst":
            p = self._phase(ctx, f, "burst", 1.0)
            group = self._accent_i % 2
            env = self._envs(n)
            for i, h in enumerate(heads):
                lit = (i % 2) == group
                # Same reason as the hit: 1.2..1.8 was always wider than the
                # arc, so the outer heads sat on the stops for the whole burst
                # and the sweep only moved the inner ones.
                h.set_pan(0.5 + _spread(i, n) * (0.66 + 0.30 * _wave(p)))
                h.set_tilt(_tilt(0.50 + 0.14 * _swing(p * 2.0 + _pos(i, n))))
                h.set_dimmer(1.0 if lit else 0.30)
                _strobe(h, STROBE_MAX if lit else 0.0)
                h.set_prism(True, rotate=0.9)
                h.set_color("white")
                h.set_gobo("open")
                env[i] = 1.0
            self._ripple_t, self._ripple_v = _now(ctx), 1.0
            return

        if phase == "tail":
            env = self._ripple(ctx, n, 0.40 * _beat_s(f), self._accent,
                               strength=_clip01(0.4 + 0.6 * f.drop_env))
            width = 0.45 + 0.70 * f.drop_env
            for i, h in enumerate(heads):
                bounce = env[i] * f.drop_env
                h.set_pan(0.5 + _spread(i, n) * width)
                h.set_tilt(_tilt(0.62 - 0.22 * bounce))
                h.set_dimmer(_clip01(0.20 + 0.45 * f.drop_env + 0.45 * bounce))
                h.set_strobe(0.0)
                h.set_prism(False)
                h.set_color(color)
                h.set_gobo("open")
            return

        # "none" — the drop is over but we are still selected: hold a calm,
        # wide fan rather than freezing on the last burst frame.
        sway = self._phase(ctx, f, "idle", 8.0)
        for i, h in enumerate(heads):
            h.set_pan(0.5 + _spread(i, n) * 0.65 + 0.06 * _swing(sway))
            h.set_tilt(_tilt(0.62))
            h.set_dimmer(0.18 + 0.35 * f.energy)
            h.set_strobe(0.0)
            h.set_prism(False)
            h.set_color(color)
            h.set_gobo("open")


class BreakdownDrift(_MoverProgram):
    """The breakdown — the room exhales. Tilt lifts high and stays there, the
    two halves counter-rotate around a narrow centre, and the dimmer breathes
    with the mid/high bands instead of the kick, because in a breakdown there
    usually isn't one. Deliberately the slowest thing in the show: whatever
    follows it should feel like an event."""
    name, label = "breakdown_drift", "Breakdown Drift"

    def render(self, ctx) -> None:
        f = self._sync(ctx)
        heads = ctx.heads
        n = len(heads)
        if n == 0:                      # nothing patched — nothing to conduct
            return
        color = _mover_color(f)
        _low, mid, high = _bands(ctx)

        turn = self._phase(ctx, f, "turn", 12.0)
        roll = self._phase(ctx, f, "roll", 16.0)
        breath = _wave(self._phase(ctx, f, "breath", 8.0))

        for i, h in enumerate(heads):
            side = -1.0 if _spread(i, n) < 0.0 else 1.0     # halves counter-turn
            h.set_pan(0.5 + _spread(i, n) * 0.34 + side * 0.12 * _swing(turn))
            h.set_tilt(_tilt(0.74 + 0.06 * _swing(roll + _pos(i, n) * 0.5)))
            h.set_dimmer(0.08 + 0.10 * breath + 0.28 * mid + 0.12 * high)
            h.set_color(color)
            h.set_gobo("open")
            h.set_strobe(0.0)
            h.set_prism(False)


# ── Registry — what the Director's look table selects by name ─────────
MOVER_PROGRAMS = {
    p.name: p for p in (
        Drift, LineWave, Crossover, PhraseFan,
        CenterBloom, BuildRise, DropSlam, BreakdownDrift,
    )
}
PROGRAM_ORDER = ["drift", "line_wave", "crossover", "phrase_fan",
                 "center_bloom", "build_rise", "drop_slam", "breakdown_drift"]
