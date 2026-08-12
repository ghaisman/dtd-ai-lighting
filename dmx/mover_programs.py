"""
dmx.mover_programs — what the line of heads does while the Director conducts.

scenes.py is a cue list: buttons an operator presses. These are the automatic
looks the show director selects from musical structure, so they read
`ctx.show` (the Director's ShowFrame) instead of poking at raw audio — that is
the whole point of the Director: LEDs, movers and lasers agree on ONE beat,
one phrase clock and one drop envelope, and the room hits together.

This is the v2 motion language (CHOREOGRAPHY.md). v1 moved the heads fast and
small — beat-rate wiggle the slew limiter clipped into a buzz around the pose.
v2 is the inverse, the professional grammar:

    Position moves slow and big, or it moves dark. Intensity, colour and
    strobe do the fast dancing. Stillness is a look, not a failure.

How that is built here:

  * a POSE VOCABULARY — WALL / FAN / FAN_TIGHT / CROSS / CROWN / FOCUS / SKY —
    each a function of (i, n) sized by _spread, mirror-symmetric around the
    line's centre, so the formations mean the same thing on 8 heads or on 12
    the day the middle four arrive;
  * every lit position command goes through _aim(), which limits it to
    LIT_RATE_PER_S (0.5 arc/s — a third of the slew budget) using ctx.dt, so
    authored motion renders exactly as authored, never clipped, at any fps;
  * anything faster moves DARK: _DarkSnap is the dark-move rule as machinery —
    dimmer 0 for 0.35–0.5 s, ONE snap=True jump frame, then a reveal (unison
    pop, L→R ripple, centre-out bloom, odd/even) staggered in seconds, never
    frames;
  * formation changes land on phrase (groove) or bar (peak/impact) boundaries;
    with no trusted grid they fall back to the 2 s timer the doc prescribes;
  * the musicality lives in INTENSITY: a travelling dimmer wave, per-beat
    odd/even melts, centre-out blooms, white runner blips. Colour changes only
    inside dark frames or on phrase downbeats; palette is the base, "white" is
    the accent; strobe exists in the build's final half-bar and the drop burst
    ONLY, capped under the house rate.

Signal discipline (same rule as scenes.py, applied harder): never one-frame
booleans. Beat accents come from `beat_count` changing, with `pulse_count` as
the fallback when the grid is not trusted, and everything else runs off
timestamps and decaying envelopes. A consumer that misses a frame here loses a
little brightness, never a cue.

With no Director attached (the legacy DMXShow, bench tools, tests) every
program still runs: _MoverProgram synthesises the same clocks from AudioState
timestamps, so nothing here depends on wave-2 wiring existing.

v2.1 — the second line (CHOREOGRAPHY.md section 6). The 4 middle heads hang as
a second line over the dancefloor, parallel to and deeper than the booth line.
Every program now speaks in two voices: the FRONT voice is the booth zone,
running the v2 choreography above unchanged; the FLOOR voice is the middle
zone, a 4-head symmetric formation of its own that ANSWERS — echoes at 0.7 a
half-bar late, continues the travelling wavefront into the depth of the room,
counter-poses through dark snaps one bar after the front's, and takes the
breakdown as a solo while the front goes dark. Front leads, floor answers —
never two soloists. With no middle zone patched (the 8-head rig) every floor
layer is a no-op and the front voice renders exactly as v2 did.

Fine-grained deviations from CHOREOGRAPHY.md section 6 are recorded in the
program docstrings, per SHOW_ARCHITECTURE.md section 11 deviation 21.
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
LIT_RATE_PER_S = 0.5       # arc/s ceiling for continuously-lit position moves
                           # (~1/3 of MH_MAX_SLEW_PER_S, so authored motion is
                           # never the thing the slew clamp has to rescue)
DARK_MOVE_S = 0.40         # darkness before a snap (doc band: 0.35–0.5 s)
POSE_TIMER_S = 2.0         # pose-change fallback cadence, untrusted grid
BLOOM_STEP_S = 0.045       # centre → out stagger per head PAIR (seconds)
REVEAL_RAMP_S = 0.08       # a reveal is a pop, not a fade
FLOOR_ECHO = 0.7           # the answer voice repeats at 0.7 brightness (doc 6)
FLOOR_LAG_S = 0.12         # centre-bloom stagger extension into the floor line
CANOPY_TILT = 0.72         # floor line leaning back over the booth (drop hit)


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


def _pair(i: int, n: int) -> int:
    """Pair index counted OUT from the centre: the middle pair is 0, the
    outermost pair is n//2 - 1. Blooms and runners walk this."""
    return int(abs(i - (n - 1) / 2.0))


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


def _lines(ctx) -> tuple:
    """(front, floor) — the booth line (the front voice) and the middle line
    over the dancefloor (the answer voice), per CHOREOGRAPHY section 6.

    front falls back to ctx.heads when no 'booth' zone is patched, which keeps
    every pre-zone context (bench tools, tests, odd patches) driving whatever
    exists as ONE line — and in that fallback the floor list is forced empty,
    so no head can be conducted by both voices in the same frame. An empty
    floor list IS the 8-head rig: every floor layer must no-op on it."""
    booth = ctx.zone("booth") if hasattr(ctx, "zone") else []
    if not booth:
        return ctx.heads, []
    return booth, ctx.zone("middle")


# ── Pose vocabulary (CHOREOGRAPHY.md section 2) ───────────────────────
# Each pose is (i, n) -> (pan, tilt), mirror-symmetric around the centre via
# the signed _spread, so the same table drives any head count. Coefficients
# keep the widest look INSIDE the calibrated arc (outer head at 0.5 ± 0.425):
# ask for more and set_pan clips heads onto the mechanical stops together.

def _wall(i: int, n: int) -> tuple:
    return 0.5 + _spread(i, n) * 0.15, 0.62


def _fan(i: int, n: int) -> tuple:
    return 0.5 + _spread(i, n) * 0.85, 0.58


def _fan_tight(i: int, n: int) -> tuple:
    return 0.5 + _spread(i, n) * 0.55, 0.58


def _cross(i: int, n: int, sign: float = 1.0) -> tuple:
    """Odd heads aim one way, even the other — beams cross over the floor.
    `sign` flips the direction (crossover snaps it every 4 bars)."""
    return 0.5 + sign * (0.35 if i % 2 else -0.35), 0.55


def _crown(i: int, n: int, invert: bool = False) -> tuple:
    hi = (i % 2 == 1) != bool(invert)
    return 0.5 + _spread(i, n) * 0.50, 0.78 if hi else 0.44


def _focus(i: int, n: int) -> tuple:
    return 0.5 - _spread(i, n) * 0.12, 0.66     # converged, just past centre


def _sky(i: int, n: int) -> tuple:
    return 0.5 + _spread(i, n) * 0.40, 0.84


# ── Dark-move machinery ───────────────────────────────────────────────
def _reveal_delay(style: str, i: int, n: int, step_s: float) -> float:
    """Per-head delay after the jump — the four reveals from the doc."""
    if style == "lr":
        return i * step_s                       # L → R ripple
    if style == "center":
        return _pair(i, n) * step_s             # centre-out bloom
    if style == "oddeven":
        return 0.0 if i % 2 == 0 else 4.0 * step_s
    return 0.0                                  # unison pop


class _DarkSnap:
    """The dark-move rule as a tiny state machine, one per program instance.

    start() begins the darkness; update() returns True exactly ONCE — the jump
    frame, where the program swaps its pose and passes snap=True to _aim();
    gate() is the per-head dimmer multiplier: 0.0 while dark, the reveal's
    staggered pop afterwards, 1.0 in steady state. Colour steps belong on the
    jump frame too — the wheel turns while nobody can see it.

    start(delay=...) schedules the darkness for LATER while staying fully lit
    until it begins: how the floor line rides the front's snap boundary one
    bar behind (CHOREOGRAPHY 6) without a second scheduling mechanism."""

    def __init__(self) -> None:
        self._t0 = -1e9
        self._jump_t = -1e9
        self._dark_s = DARK_MOVE_S
        self._jumped = True
        self.reveal = "unison"
        self.step_s = 0.04

    def start(self, now: float, reveal: str = "unison",
              dark_s: float = DARK_MOVE_S, step_s: float = 0.04,
              delay: float = 0.0) -> None:
        self._t0 = now + max(0.0, float(delay))
        self._dark_s = max(0.35, min(0.5, float(dark_s)))
        self._jumped = False
        self.reveal, self.step_s = reveal, step_s

    def update(self, now: float) -> bool:
        """Advance; True on the single frame the position may jump."""
        if self._jumped:
            return False
        if now - self._t0 >= self._dark_s:
            self._jumped = True
            self._jump_t = now
            return True
        return False

    def gate(self, i: int, n: int, now: float) -> float:
        if not self._jumped:
            # A scheduled snap stays fully lit until its darkness begins.
            return 1.0 if now < self._t0 else 0.0
        age = now - self._jump_t - _reveal_delay(self.reveal, i, n, self.step_s)
        if age <= 0.0:
            return 0.0
        return min(1.0, age / REVEAL_RAMP_S)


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
    next_beat_t: float = 0.0       # absolute instant of the NEXT grid beat
    beat_lead_ok: bool = False     # that instant is trustworthy (else v2)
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


# Send-ahead for this surface: Art-Net wait + DMX slot time + fixture dimmer
# response, measured/derived in R1 as ~52 ms of the movers' +55..92 ms budget.
# The consumer's own frame quantization is NOT in here — accent_due adds half
# of its own measured poll period, so this stays correct at any DMX_FPS.
MOVER_BEAT_LEAD_S = float(getattr(cfg, "MOVER_BEAT_LEAD_S", 0.052))
# Longest call gap still treated as "our cadence" when accent_due measures its
# own poll period: 0.25 s = 4 fps, slower than any surface the show runs.
_ACCENT_GAP_MAX_S = 0.25


# ──────────────────────────────────────────────────────────────────────
class _MoverProgram(Scene):
    """Shared machinery: bpm-locked phase integrators, beat/pulse edge
    tracking (with the pulse fallback), the lit-motion governor (_aim), the
    dark-snap state machine, boundary-quantized pose timing, per-head
    envelopes sized to whatever is patched, and the ShowFrame fallback.
    Subclasses write render() (and extend _init_state for their own knobs).

    Zone-AWARE as of v2.1: render() resolves (front, floor) through _lines()
    and choreographs the two voices separately — the front voice on the booth
    zone exactly as v2 wrote it, the floor voice on the middle zone via the
    section-6 layers. The governor (_aim) is keyed per head, so both lines
    share one door; the floor's dark snaps ride _floor_fx, the same _DarkSnap
    machinery started with a one-bar delay off the front's own boundary.
    """
    name, label = "program", "Program"

    def __init__(self) -> None:
        self._init_state()

    # ── Lifecycle ─────────────────────────────────────────────────────
    def _init_state(self) -> None:
        self._ph: dict = {}            # integrated phases, keyed by role
        self._env: list = []           # per-head envelopes (sized lazily)
        self._cmd: dict = {}           # last COMMANDED (pan, tilt) per head name
        self._snap_fx = _DarkSnap()    # the dark-move machinery (front voice)
        self._floor_fx = _DarkSnap()   # the floor voice's, one bar behind
        self._pose_mark = None         # (phrase, bar, t) of the last pose move
        # Accent gate state (see accent_due). The counters are adopted on the
        # first rendered frame, so entering never fakes an accent.
        self._acc_call_t = -1.0
        self._acc_period = 0.0
        self._acc_target = -1.0
        self._acc_sched_t = -1e9
        self._acc_seen_beat = -1
        self._acc_seen_pulse = -1
        self._accent = False           # this frame only — never read elsewhere
        self._accent_i = 0             # monotonic: survives missed frames
        self._last_accent_t = -1e9
        self._ripple_t = -1e9
        self._ripple_v = 0.0
        self._pulse_env = 0.0          # scalar unison pulse (drop tail)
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
            next_beat_t=float(g(show, "next_beat_t", 0.0) or 0.0),
            beat_lead_ok=bool(g(show, "beat_lead_ok", False)),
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
        hit = self.accent_due(_now(ctx), f, MOVER_BEAT_LEAD_S)
        self._accent = hit
        if hit:
            self._accent_i += 1
            self._last_accent_t = _now(ctx)
        return f

    # ── Scheduled beat accents (SONGBRAIN 1.2) ────────────────────────
    def accent_due(self, now: float, frame, lead_s: float = 0.0) -> bool:
        """True on the ONE call that should carry this grid beat's accent.

        SCHEDULED path — a frame with `beat_lead_ok`: the accent is issued on
        the poll NEAREST `next_beat_t - lead_s`, latched per grid beat so one
        beat fires exactly once however fast we are called. "Nearest", not "the
        first poll at or after": a consumer running at F Hz can only land
        within 1/(2F) of any instant, so firing on the first poll PAST the
        target is systematically half a frame late — which is exactly the
        +12.1 ms R1 measured on this 40 fps path. The half-frame term comes
        from this helper's OWN observed call interval, so one config lead per
        surface stays correct at 20, 40, 50 and 72 fps alike.

        FALLBACK — no grid trust, no eta, no Director: exactly the v2 edge this
        replaces, so every anticipatory behaviour degrades to reactive
        behaviour instead of forking. Beat when the grid is trusted, pulse
        otherwise; counters compared with !=, so a Director restart re-syncs
        instead of going deaf.

        beat_count keeps every phase and pattern job it already had — only the
        ACCENT moved onto the schedule.
        """
        # Our own cadence — half of it is the centring term.
        prev = self._acc_call_t
        self._acc_call_t = now
        if prev > 0.0:
            gap = now - prev
            if 0.0 < gap <= _ACCENT_GAP_MAX_S:
                self._acc_period = (gap if self._acc_period <= 0.0 else
                                    self._acc_period + 0.25 * (gap - self._acc_period))

        beat_s = _beat_s(frame)
        nbt = float(getattr(frame, "next_beat_t", 0.0) or 0.0)
        if bool(getattr(frame, "beat_lead_ok", False)) and nbt > 0.0:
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

        beat = int(getattr(frame, "beat_count", 0) or 0)
        pulse = int(getattr(frame, "pulse_count", 0) or 0)
        if self._acc_seen_beat < 0:          # adopt: entering never fakes one
            self._acc_seen_beat, self._acc_seen_pulse = beat, pulse
            return False
        if bool(getattr(frame, "beat_reliable", False)):
            hit = beat != self._acc_seen_beat
        else:
            hit = pulse != self._acc_seen_pulse
        self._acc_seen_beat, self._acc_seen_pulse = beat, pulse
        # A grid that loses trust between our early accent and the beat it
        # anticipated must not fire that same beat a second time down here.
        if hit and (now - self._acc_sched_t) < 0.5 * beat_s:
            return False
        return hit

    # ── The lit-motion governor ───────────────────────────────────────
    def _aim(self, ctx, h, pan: float, tilt: float,
             snap: bool = False) -> None:
        """The ONE door every position command walks through.

        Lit motion is limited to LIT_RATE_PER_S against what THIS program last
        commanded, derived from ctx.dt — so authored motion always fits inside
        the fixture's slew budget and renders exactly as written, at 40 fps or
        any other. Keyed by head NAME (unique per patch), so the front and
        floor voices share one governor without caring how long either line
        is. snap=True (a dark-move jump, a drop hit) bypasses the governor AND
        marks the head's snap flag so finalize() lets it through. Tilt is
        clamped to the crowd-safe band before anything else."""
        pan, tilt = _clip01(pan), _tilt(tilt)
        prev = self._cmd.get(h.name)
        if snap:
            h.snap = True
        elif prev is not None:
            lim = LIT_RATE_PER_S * _dt(ctx)
            dp, dtl = pan - prev[0], tilt - prev[1]
            if dp > lim:
                pan = prev[0] + lim
            elif dp < -lim:
                pan = prev[0] - lim
            if dtl > lim:
                tilt = prev[1] + lim
            elif dtl < -lim:
                tilt = prev[1] - lim
        self._cmd[h.name] = (pan, tilt)
        h.set_pan(pan)
        h.set_tilt(tilt)

    # ── Pose timing ───────────────────────────────────────────────────
    def _pose_due(self, ctx, f: _Frame, *, bar_every=None,
                  timer_s: float = POSE_TIMER_S) -> bool:
        """True when a formation change should LAND: on the phrase boundary
        (groove) or every `bar_every` bars (peak/impact) while the grid is
        trusted; on the doc's 2 s timer when it is not. The first call only
        adopts the clocks — entering a program never snaps it."""
        now = _now(ctx)
        if self._pose_mark is None:
            self._pose_mark = (f.phrase_count, f.bar_count, now)
            return False
        p0, b0, t0 = self._pose_mark
        if f.phrase_count < p0 or f.bar_count < b0:   # Director restarted
            self._pose_mark = (f.phrase_count, f.bar_count, now)
            return False
        if f.beat_reliable:
            due = (f.bar_count - b0 >= int(bar_every) if bar_every is not None
                   else f.phrase_count != p0)
        else:
            due = now - t0 >= timer_s
        if due:
            self._pose_mark = (f.phrase_count, f.bar_count, now)
        return due

    def _floor_snap(self, now: float, f: _Frame, *, reveal: str = "unison",
                    dark_s: float = DARK_MOVE_S, step_s: float = 0.04) -> None:
        """Floor pose changes ride the SAME dark-snap machinery ONE BAR after
        the front's (CHOREOGRAPHY 6): called where the front's snap starts,
        it schedules _floor_fx off that very boundary — not off a second
        scheduler that could drift from it."""
        self._floor_fx.start(now, reveal=reveal, dark_s=dark_s, step_s=step_s,
                             delay=4.0 * _beat_s(f))

    # ── Motion + envelope helpers ─────────────────────────────────────
    def _phase(self, ctx, f: _Frame, key: str, bars: float) -> float:
        """Integrated 0..1 phase for one cycle per `bars` bars. Integrating
        (rather than now*hz) means a bpm correction bends the motion instead
        of jumping the beams across the room."""
        p = (self._ph.get(key, 0.0) + _bars_hz(f, bars) * _dt(ctx)) % 1.0
        self._ph[key] = p
        return p

    def _phase_s(self, ctx, key: str, period_s: float) -> float:
        """Integrated 0..1 phase with a WALL-CLOCK period, for the layers the
        doc sizes in seconds (a 60 s idle sway, a 30 s breakdown glide)."""
        p = (self._ph.get(key, 0.0) + _dt(ctx) / max(1e-3, period_s)) % 1.0
        self._ph[key] = p
        return p

    def _envs(self, n: int) -> list:
        if len(self._env) != n:
            self._env = [0.0] * n
        return self._env

    def _ripple(self, ctx, delays: list, tau: float, trigger: bool,
                strength: float = 1.0) -> list:
        """Impulse that walks an explicit per-head DELAY schedule (seconds
        after the trigger) — the caller shapes the geography: centre-out over
        one line, or on across the room into the floor line. Analytic
        (age-based) rather than per-frame stepping, so it is identical at
        40 Hz and 200 Hz and survives overlapping accents."""
        env = self._envs(len(delays))
        now, dt = _now(ctx), _dt(ctx)
        if trigger:
            self._ripple_t = now
            self._ripple_v = _clip01(strength)
        k = math.exp(-dt / max(1e-3, tau))
        for i, delay in enumerate(delays):
            age = now - self._ripple_t - delay
            target = (self._ripple_v * math.exp(-age / max(1e-3, tau))
                      if age >= 0.0 else 0.0)
            env[i] = max(env[i] * k, min(1.0, target))
        return env

    def render(self, ctx) -> None:
        raise NotImplementedError


# ──────────────────────────────────────────────────────────────────────
class Drift(_MoverProgram):
    """Idle and silence — WALL, nearly still by design. The whole line sways
    ±0.06 on a 60 s period, the dimmer breathes 0.05–0.12, and every ~2 min
    the wall re-strikes itself through a dark snap onto a slightly different
    centre, so an hour of idle never fossilises. This is the look between
    songs: it must never take attention.

    Floor layer (doc 6): a WALL echo of the front's breathing — the same
    breath half a bar late at 0.6 brightness, the re-pose riding its own dark
    snap one bar behind the front's."""
    name, label = "drift", "Drift"

    def _init_state(self) -> None:
        super()._init_state()
        self._repose_t = None          # adopted on the first rendered frame
        self._bias = 0.04              # which side of centre the wall leans
        self._floor_bias = 0.04        # the floor's lean (flips a bar later)

    def render(self, ctx) -> None:
        f = self._sync(ctx)
        front, floor = _lines(ctx)
        nf, nm = len(front), len(floor)
        if nf == 0:                     # nothing patched — nothing to conduct
            return
        now = _now(ctx)
        color = _mover_color(f)

        if self._repose_t is None:
            self._repose_t = now
        if now - self._repose_t >= 120.0:        # the ~2 min dark re-pose
            self._repose_t = now
            self._snap_fx.start(now, reveal="unison")
            if floor:
                self._floor_snap(now, f, reveal="unison")
        jump = self._snap_fx.update(now)
        if jump:
            self._bias = -self._bias             # the re-pose, inside the dark

        sway = 0.06 * _swing(self._phase_s(ctx, "sway", 60.0))
        bp = self._phase_s(ctx, "breath", 9.0)
        breath = _wave(bp)
        for i, h in enumerate(front):
            pan, tilt = _wall(i, nf)
            self._aim(ctx, h, pan + sway + self._bias, tilt, snap=jump)
            h.set_dimmer((0.05 + 0.07 * breath) * self._snap_fx.gate(i, nf, now))
            h.set_color(color)
            h.set_gobo("open")
            h.set_strobe(0.0)
            h.set_prism(False)

        if not floor:
            return
        fjump = self._floor_fx.update(now)
        if fjump:
            self._floor_bias = -self._floor_bias
        # The echo gesture: the floor repeats the front's breathing half a bar
        # late, at the row's 0.6 — an answer, not a mirror.
        echo = _wave((bp - 2.0 * _beat_s(f) / 9.0) % 1.0)
        for j, h in enumerate(floor):
            pan, tilt = _wall(j, nm)
            self._aim(ctx, h, pan + sway + self._floor_bias, tilt, snap=fjump)
            h.set_dimmer(0.6 * (0.05 + 0.07 * echo)
                         * self._floor_fx.gate(j, nm, now))
            h.set_color(color)
            h.set_gobo("open")
            h.set_strobe(0.0)
            h.set_prism(False)


class LineWave(_MoverProgram):
    """The groove signature. FAN held while a DIMMER wave travels the line
    left→right once per bar (crest 1.0, trough 0.25, ~2.5 heads wide — twice
    per bar past the peak-energy threshold, because intensity is what is
    allowed to dance fast). Under it, two slow agreements: a tilt seesaw
    ±0.14 across 8 bars and a whole-line pan sway ±0.10 across 4 bars — the
    formation leans together, which reads huge because every beam agrees.
    Phrase turnaround: dark snap between FAN and FAN_TIGHT with the colour
    step inside the darkness (alternate phrases run the two-tone split:
    odd heads palette, even heads white at low dim).

    Floor layer (doc 6): the wavefront CONTINUES into the floor line — one
    pulse crossing the whole room — while the floor holds FAN_TIGHT and rides
    the turnaround snap one bar late as pure punctuation (no pose change; the
    table holds the floor's pose). Declared deviations: the floor crest runs
    half a WAVE CYCLE behind — half a bar in the slow wave, the doc's own
    number, but still a visible chase when the peak look doubles the wave
    rate (a half-BAR lag there is a full cycle, i.e. no chase at all); the
    front's whole-line sway and tilt seesaw extend to the floor so the room
    keeps leaning together."""
    name, label = "line_wave", "Line Wave"

    def _init_state(self) -> None:
        super()._init_state()
        self._tight = False
        self._two = False

    def render(self, ctx) -> None:
        f = self._sync(ctx)
        front, floor = _lines(ctx)
        nf, nm = len(front), len(floor)
        if nf == 0:                     # nothing patched — nothing to conduct
            return
        now = _now(ctx)
        color = _mover_color(f)

        if self._pose_due(ctx, f):                       # phrase turnaround
            self._snap_fx.start(now, reveal="lr", step_s=0.04)
            if floor:
                self._floor_snap(now, f, reveal="lr", step_s=0.04)
        jump = self._snap_fx.update(now)
        if jump:
            self._tight = not self._tight
            self._two = not self._two            # colour step, inside the dark

        pose = _fan_tight if self._tight else _fan
        fast = f.energy >= _peak_energy()
        crest_p = self._phase(ctx, f, "crest", 0.5 if fast else 1.0)
        seesaw = _swing(self._phase(ctx, f, "seesaw", 8.0))
        sway = 0.10 * _swing(self._phase(ctx, f, "sway", 4.0))
        hw = 1.25 / max(1, nf - 1)               # half-width: ~2.5 heads total
        crest = crest_p * (1.0 + 2.0 * hw) - hw  # enters off-left, exits off-right

        for i, h in enumerate(front):
            pan, tilt = pose(i, nf)
            self._aim(ctx, h, pan + sway,
                      tilt + 0.14 * (2.0 * _spread(i, nf)) * seesaw, snap=jump)
            dx = abs(_pos(i, nf) - crest)
            wave = 0.5 + 0.5 * math.cos(math.pi * min(1.0, dx / hw))
            dim = 0.25 + 0.75 * wave             # trough 0.25, crest 1.0
            white = self._two and i % 2 == 0
            if white:
                dim *= 0.35                      # two-tone: even = white, low
            h.set_dimmer(dim * self._snap_fx.gate(i, nf, now))
            h.set_color("white" if white else color)
            h.set_gobo("open")
            h.set_strobe(0.0)
            h.set_prism(False)

        if not floor:
            return
        fjump = self._floor_fx.update(now)
        # Depth chase: the same wavefront, half a cycle behind, crossing the
        # floor line L→R after it leaves head 8.
        hwf = 1.25 / max(1, nm - 1)
        crest_f = ((crest_p - 0.5) % 1.0) * (1.0 + 2.0 * hwf) - hwf
        for j, h in enumerate(floor):
            pan, tilt = _fan_tight(j, nm)        # the table: floor holds FAN_TIGHT
            self._aim(ctx, h, pan + sway,
                      tilt + 0.14 * (2.0 * _spread(j, nm)) * seesaw, snap=fjump)
            dx = abs(_pos(j, nm) - crest_f)
            wave = 0.5 + 0.5 * math.cos(math.pi * min(1.0, dx / hwf))
            h.set_dimmer((0.25 + 0.75 * wave) * self._floor_fx.gate(j, nm, now))
            h.set_color(color)                   # the answer voice stays on base
            h.set_gobo("open")
            h.set_strobe(0.0)
            h.set_prism(False)


class Crossover(_MoverProgram):
    """CROSS held: odd heads aim one way, even heads the other, the beams
    trading sides over the floor. The fast dancing is the per-beat odd/even
    dimmer flip (0.9 / 0.35) EASED over ~80 ms — a melt, not a cut. The only
    lit motion is a unison tilt drift ±0.08 across 8 bars; every 4 bars the
    cross direction flips through a dark snap with an L→R ripple reveal.

    Floor layer (doc 6): counter-cross — the floor's X held OPPOSITE the
    front's, snapping to the new opposite one bar after the front flips, with
    the odd/even melt running swapped so the two lines trade weight."""
    name, label = "crossover", "Crossover"

    def _init_state(self) -> None:
        super()._init_state()
        self._dir = 1.0
        self._floor_dir = -1.0         # counter-cross: opposite from the start
        self._mix = 0.5                # eased odd/even flip state, 0..1

    def render(self, ctx) -> None:
        f = self._sync(ctx)
        front, floor = _lines(ctx)
        nf, nm = len(front), len(floor)
        if nf == 0:                     # nothing patched — nothing to conduct
            return
        now = _now(ctx)
        color = _mover_color(f)

        if self._pose_due(ctx, f, bar_every=4):
            self._snap_fx.start(now, reveal="lr", step_s=0.04)
            if floor:
                self._floor_snap(now, f, reveal="lr", step_s=0.04)
        jump = self._snap_fx.update(now)
        if jump:
            self._dir = -self._dir

        drift = 0.08 * _swing(self._phase(ctx, f, "drift", 8.0))
        target = 1.0 if self._accent_i % 2 == 0 else 0.0
        k = 1.0 - math.exp(-_dt(ctx) / 0.08)     # the ~80 ms melt
        self._mix += (target - self._mix) * k

        for i, h in enumerate(front):
            pan, tilt = _cross(i, nf, self._dir)
            self._aim(ctx, h, pan, tilt + drift, snap=jump)
            m = self._mix if i % 2 == 0 else 1.0 - self._mix
            h.set_dimmer((0.35 + 0.55 * m) * self._snap_fx.gate(i, nf, now))
            h.set_color(color)
            h.set_gobo("open")
            h.set_strobe(0.0)
            h.set_prism(False)

        if not floor:
            return
        fjump = self._floor_fx.update(now)
        if fjump:
            self._floor_dir = -self._dir         # counter the front's NEW X
        for j, h in enumerate(floor):
            pan, tilt = _cross(j, nm, self._floor_dir)
            self._aim(ctx, h, pan, tilt + drift, snap=fjump)
            m = 1.0 - self._mix if j % 2 == 0 else self._mix   # melt swapped
            h.set_dimmer((0.35 + 0.55 * m) * self._floor_fx.gate(j, nm, now))
            h.set_color(color)
            h.set_gobo("open")
            h.set_strobe(0.0)
            h.set_prism(False)


class PhraseFan(_MoverProgram):
    """The flower. FOCUS opens to FAN across exactly ONE phrase, eased via
    phrase_pos so the shape resolves where the music does; the dimmer rides
    energy 0.3–0.9; once per bar a white runner blip walks outward pair by
    pair; and the phrase wrap is a 0.4 s dark reset back to the closed flower
    (the room's palette rotates on the same phrase cadence, so the new colour
    lands inside this darkness when both align). A gentle whole-line sway
    keeps the flower alive between openings — and keeps the outer heads
    travelling, which is what makes the opening read as motion and not as a
    slideshow of two poses.

    Floor layer (doc 6): breathing room — the floor CLOSES as the front
    opens (FAN shutting into FOCUS across the same phrase), dim echoed at
    0.7, the white runner answered half a bar late at echo strength. Across
    the phrase wrap the floor HOLDS its last counter-pose until its own dark
    snap lands one bar after the front's reset, so the counter never glides
    lit through the wrap discontinuity."""
    name, label = "phrase_fan", "Phrase Fan"

    def _init_state(self) -> None:
        super()._init_state()
        self._runner_t = -1e9
        self._bar_seen = None
        self._w = 0.0                  # last commanded opening, for the reset
        self._floor_hold = None        # counter-pose frozen across the wrap

    def render(self, ctx) -> None:
        f = self._sync(ctx)
        front, floor = _lines(ctx)
        nf, nm = len(front), len(floor)
        if nf == 0:                     # nothing patched — nothing to conduct
            return
        now = _now(ctx)
        color = _mover_color(f)

        # The dark reset only fires when there is an open fan to reset — a
        # parked flower (grid gone, phrase_pos faded to 0) stays still instead
        # of blinking at nothing every 2 s.
        if self._pose_due(ctx, f) and self._w > 0.15:
            self._snap_fx.start(now, reveal="center", step_s=BLOOM_STEP_S,
                                dark_s=0.4)
            if floor:
                self._floor_snap(now, f, reveal="center", step_s=BLOOM_STEP_S,
                                 dark_s=0.4)
                self._floor_hold = self._w       # freeze the counter-pose
        jump = self._snap_fx.update(now)

        # The runner: once per bar, walking outward pair by pair.
        if self._bar_seen is None:
            self._bar_seen = f.bar_count
        if f.beat_reliable:
            run = f.bar_count != self._bar_seen
        else:
            run = self._accent and self._accent_i % 4 == 0
        self._bar_seen = f.bar_count
        if run:
            self._runner_t = now

        w = _ease(f.phrase_pos)
        self._w = w
        sway = 0.09 * _swing(self._phase(ctx, f, "sway", 4.0))

        for i, h in enumerate(front):
            fp, ft = _focus(i, nf)
            ap, at = _fan(i, nf)
            self._aim(ctx, h, fp + (ap - fp) * w + sway,
                      ft + (at - ft) * w, snap=jump)
            dim = 0.30 + 0.60 * f.energy
            age = now - (self._runner_t + _pair(i, nf) * 0.07)
            blip = 0.0 <= age < 0.09
            if blip:
                dim = max(dim, 0.95)
            h.set_dimmer(dim * self._snap_fx.gate(i, nf, now))
            h.set_color("white" if blip else color)
            h.set_gobo("open")
            h.set_strobe(0.0)
            h.set_prism(False)

        if not floor:
            return
        fjump = self._floor_fx.update(now)
        if fjump:
            self._floor_hold = None              # jump onto the live phrase
        wf = self._floor_hold if self._floor_hold is not None else w
        for j, h in enumerate(floor):
            ap, at = _fan(j, nm)
            fp, ft = _focus(j, nm)
            # Counter-pose: the floor closes as the front opens.
            self._aim(ctx, h, ap + (fp - ap) * wf + sway,
                      at + (ft - at) * wf, snap=fjump)
            dim = FLOOR_ECHO * (0.30 + 0.60 * f.energy)
            agef = now - (self._runner_t + 2.0 * _beat_s(f)
                          + _pair(j, nm) * 0.07)
            blip = 0.0 <= agef < 0.09            # the runner's echo
            if blip:
                dim = max(dim, FLOOR_ECHO * 0.95)
            h.set_dimmer(dim * self._floor_fx.gate(j, nm, now))
            h.set_color("white" if blip else color)
            h.set_gobo("open")
            h.set_strobe(0.0)
            h.set_prism(False)


class CenterBloom(_MoverProgram):
    """Peak and afterglow. CROWN held — pan static, tilts alternating low and
    high — and every beat an INTENSITY bloom walks centre→out at 45 ms per
    pair, dying inside 0.8 of a beat. The position is still; the bloom is the
    dance. Every 4 bars the crown inverts (low↔high swap, a big tilt jump)
    through a dark snap with a centre-out reveal. In a drop tail the whole
    look floors on drop_env, so the hand-over from drop_slam decays instead
    of cutting.

    Floor layer (doc 6): the bloom radiates front-centre → front-edges →
    floor line — the stagger schedule extends ~120 ms past the front's edges
    and keeps walking centre-out across the floor's own CROWN, whose invert
    rides a dark snap one bar behind the front's. The drop_env floor binds
    both lines."""
    name, label = "center_bloom", "Center Bloom"

    def _init_state(self) -> None:
        super()._init_state()
        self._invert = False
        self._floor_invert = False     # the floor crown's, one bar behind

    def render(self, ctx) -> None:
        f = self._sync(ctx)
        front, floor = _lines(ctx)
        nf, nm = len(front), len(floor)
        if nf == 0:                     # nothing patched — nothing to conduct
            return
        now = _now(ctx)
        color = _mover_color(f)

        if self._pose_due(ctx, f, bar_every=4):
            self._snap_fx.start(now, reveal="center", step_s=BLOOM_STEP_S)
            if floor:
                self._floor_snap(now, f, reveal="center", step_s=BLOOM_STEP_S)
        jump = self._snap_fx.update(now)
        if jump:
            self._invert = not self._invert

        # tau such that the bloom has ~died by 0.8 beats (e^-3). The delay
        # schedule is the geography: centre-out over the front, then off the
        # front's edges onto the floor line ~120 ms later, centre-out again.
        delays = [_pair(i, nf) * BLOOM_STEP_S for i in range(nf)]
        if floor:
            edge = max(delays) if delays else 0.0
            delays += [edge + FLOOR_LAG_S + _pair(j, nm) * BLOOM_STEP_S
                       for j in range(nm)]
        env = self._ripple(ctx, delays, 0.27 * _beat_s(f), self._accent,
                           strength=_clip01(0.7 + 0.3 * f.energy))
        tail = f.drop_env if f.drop_phase == "tail" else 0.0

        for i, h in enumerate(front):
            pan, tilt = _crown(i, nf, self._invert)
            self._aim(ctx, h, pan, tilt, snap=jump)
            e = max(env[i], tail)
            h.set_dimmer((0.12 + 0.10 * f.energy + 0.78 * e)
                         * self._snap_fx.gate(i, nf, now))
            h.set_color(color)
            h.set_gobo("open")
            h.set_strobe(0.0)
            h.set_prism(False)

        if not floor:
            return
        fjump = self._floor_fx.update(now)
        if fjump:
            self._floor_invert = not self._floor_invert
        for j, h in enumerate(floor):
            pan, tilt = _crown(j, nm, self._floor_invert)
            self._aim(ctx, h, pan, tilt, snap=fjump)
            e = max(env[nf + j], tail)
            h.set_dimmer((0.12 + 0.10 * f.energy + 0.78 * e)
                         * self._floor_fx.gate(j, nm, now))
            h.set_color(color)
            h.set_gobo("open")
            h.set_strobe(0.0)
            h.set_prism(False)


class BuildRise(_MoverProgram):
    """The climb — and NO fast pan anywhere, because the rise IS the effect.
    Across build_intensity 0→0.5 the FAN glides shut into FOCUS (eased on the
    build itself; the governor keeps a jumpy estimate lit-legal); across
    0.5→1.0 the converged column rises in unison, tilt 0.55→0.85 with the
    swell. In the final bar of the phrase — only with a trusted grid, because
    "one bar out" is a claim the phrase clock has to be able to make — four
    clean unison blinks land on the beats, and the final HALF-bar is the one
    place outside a drop this module is allowed to strobe. White is the
    accent; the base stays on palette.

    Floor layer (doc 6): both lines converge on a point above the dancefloor
    centre — the floor runs the same FAN→FOCUS glide and tilt rise on a swell
    10% behind the front's. GEOMETRY ASSUMPTION (commented at the site): the
    two lines hang facing the dancefloor between them, so the floor's high
    tilt leans BACK toward the booth and mirrored tilt values meet overhead.
    The final-bar unison blinks and the half-bar strobe are ALL heads, in
    unison — the one moment the two lines speak at once."""
    name, label = "build_rise", "Build Rise"

    def render(self, ctx) -> None:
        f = self._sync(ctx)
        front, floor = _lines(ctx)
        nf, nm = len(front), len(floor)
        if nf == 0:                     # nothing patched — nothing to conduct
            return
        now = _now(ctx)
        color = _mover_color(f)
        _low, mid, _high = _bands(ctx)

        w = _ease(_clip01(f.build_intensity / 0.5))          # FAN → FOCUS
        rise = _ease(_clip01((f.build_intensity - 0.5) / 0.5))
        committed = f.beat_reliable and f.build_intensity > 0.6
        final_bar = committed and f.phrase_pos > 0.875
        half_bar = committed and f.phrase_pos > 0.9375
        # Blinks are timestamp-gated, so a missed frame costs brightness, not
        # the flash: 120 ms of white after each accent, final bar only.
        blink = final_bar and (now - self._last_accent_t) < 0.12

        for i, h in enumerate(front):
            fp, _ft = _fan(i, nf)
            cp, _ct = _focus(i, nf)
            self._aim(ctx, h, fp + (cp - fp) * w, 0.55 + 0.30 * rise)
            dim = _clip01(0.25 + 0.55 * _ease(f.build_intensity) + 0.15 * mid)
            if final_bar:
                # Clean blinks need contrast: the base drops away so the four
                # hits read as four hits, not a shimmer on a wash.
                dim = 1.0 if (blink or half_bar) else 0.35
            h.set_dimmer(dim)
            h.set_color("white" if (blink or half_bar) else color)
            h.set_gobo("open")
            _strobe(h, 0.45 if half_bar else 0.0)
            h.set_prism(False)

        if not floor:
            return
        # The floor rides the same swell 10 % behind. GEOMETRY: both lines
        # hang facing the dancefloor between them, so the same rising tilt
        # values lean the floor line back toward the booth — two columns
        # converging on a point above the dancefloor's centre. 'Toward the
        # booth' is purely the pose's tilt choice, inside the same _tilt
        # band; pan is untouched.
        bi = _clip01(f.build_intensity * 0.9)
        wf = _ease(_clip01(bi / 0.5))
        risef = _ease(_clip01((bi - 0.5) / 0.5))
        for j, h in enumerate(floor):
            ap, _at = _fan(j, nm)
            cp, _ct = _focus(j, nm)
            self._aim(ctx, h, ap + (cp - ap) * wf, 0.55 + 0.30 * risef)
            dim = _clip01(0.25 + 0.55 * _ease(bi) + 0.15 * mid)
            if final_bar:
                # The four unison blinks are ALL heads — no echo, no lag.
                dim = 1.0 if (blink or half_bar) else 0.35
            h.set_dimmer(dim)
            h.set_color("white" if (blink or half_bar) else color)
            h.set_gobo("open")
            _strobe(h, 0.45 if half_bar else 0.0)
            h.set_prism(False)


class DropSlam(_MoverProgram):
    """The drop, on the room's ONE envelope (ShowFrame.drop_phase):

      hit    ONE snap frame to the widest FAN — white, dimmer full, prism —
             then perfectly still for the whole hit. Stillness sells it: v1
             pumped the fan width at beat rate and the slew clamp turned that
             into mush.
      burst  position stays FROZEN while an odd/even strobe chase carries all
             the speed; exactly one dark snap to CROSS at the bar turn, the
             only move the burst is allowed.
      tail   unison per-beat pulses decaying with drop_env while the tilt
             melts 0.52→0.62; prism off; palette colour back. The come-down,
             not a second drop.
      none   still selected after the envelope (a pinned override): a calm
             FAN_TIGHT with a slow sway rather than freezing on a burst frame.

    In AUTO the look hands over to afterglow (center_bloom) on the first
    trusted beat of the tail, so this tail branch renders the part-beat in
    between; center_bloom floors on drop_env, so the seam decays instead of
    cutting.

    Floor layer (doc 6): the hit is the CROSSING CANOPY — the floor snaps to
    its own fan leaning back over the booth so the two lines cross overhead
    in an X over the dancefloor, all white, perfectly still. The burst's
    strobe chase goes SPATIAL: the whole front line trades with the whole
    floor line (odd/even within the front only when no floor is patched); the
    floor holds the frozen canopy through the front's CROSS snap. The tail is
    per-beat depth chases — front crest on the accent, floor crest behind —
    decaying with drop_env while both tilts melt toward 0.62, un-crossing the
    canopy. Declared deviations: the canopy uses FAN_TIGHT for the floor
    (counter-pose grammar — front wide, floor narrower — and no two heads in
    the room share a pan); the depth-chase lag is half a BEAT, not half a
    bar — a per-beat pulse echoed two full beats later lands back ON the
    beats and reads as unison, so the travel must fit inside the pulse it
    echoes."""
    name, label = "drop_slam", "Drop Slam"

    def _init_state(self) -> None:
        super()._init_state()
        self._seen_phase = None
        self._crossed = False
        self._burst_t = None
        self._burst_bar = None
        self._pose_now = "fan"
        self._floor_pulse = 0.0        # the depth-chase echo (tail)
        self._echo_i = 0               # which accent the floor last echoed

    def render(self, ctx) -> None:
        f = self._sync(ctx)
        front, floor = _lines(ctx)
        nf, nm = len(front), len(floor)
        if nf == 0:                     # nothing patched — nothing to conduct
            return
        now = _now(ctx)
        color = _mover_color(f)
        phase = f.drop_phase
        entered = phase != self._seen_phase
        self._seen_phase = phase

        if phase == "hit":
            if entered:
                self._crossed = False
                self._burst_t = None
                self._burst_bar = None
                self._pose_now = "fan"
                self._pulse_env = 1.0            # primes the tail pulses
                self._floor_pulse = 0.0
                self._echo_i = self._accent_i
            for i, h in enumerate(front):
                # Widest fan the CALIBRATED ARC holds: _spread is ±0.5, so the
                # FAN pose's 0.85 asks for 0.075..0.925 — wider would clip the
                # outer heads onto the mechanical stops together, with `snap`
                # having just removed the clamp that would soften the slam.
                pan, _t = _fan(i, nf)
                self._aim(ctx, h, pan, 0.52, snap=entered)
                h.set_dimmer(1.0)
                h.set_strobe(0.0)
                h.set_prism(True, rotate=0.6)
                h.set_color("white")
                h.set_gobo("open")
            for j, h in enumerate(floor):
                # Crossing canopy. GEOMETRY: both lines hang facing the
                # dancefloor between them, so the floor's higher tilt leans
                # its beams BACK over the booth while the front's 0.52 aims
                # deep — an X overhead. 'Toward the booth' is only the pose's
                # tilt choice inside the _tilt band; pan is untouched.
                pan, _t = _fan_tight(j, nm)
                self._aim(ctx, h, pan, CANOPY_TILT, snap=entered)
                h.set_dimmer(1.0)
                h.set_strobe(0.0)
                h.set_prism(True, rotate=0.6)
                h.set_color("white")
                h.set_gobo("open")
            return

        if phase == "burst":
            if self._burst_t is None:
                self._burst_t = now
                self._burst_bar = f.bar_count
            # ONE dark snap to CROSS at the bar turn (2 s timer, untrusted).
            if not self._crossed:
                turn = (f.bar_count != self._burst_bar if f.beat_reliable
                        else now - self._burst_t >= POSE_TIMER_S)
                if turn:
                    self._crossed = True
                    self._snap_fx.start(now, reveal="unison", dark_s=0.35)
            jump = self._snap_fx.update(now)
            if jump:
                self._pose_now = "cross"
            group = self._accent_i % 2
            spatial = bool(floor)                # front line vs floor line
            for i, h in enumerate(front):
                pan, _t = (_cross(i, nf) if self._pose_now == "cross"
                           else _fan(i, nf))
                self._aim(ctx, h, pan, 0.52, snap=jump)
                gate = self._snap_fx.gate(i, nf, now)
                lit = (group == 0) if spatial else ((i % 2) == group)
                h.set_dimmer((1.0 if lit else 0.30) * gate)
                _strobe(h, STROBE_MAX if (lit and gate >= 1.0) else 0.0)
                h.set_prism(True, rotate=0.6)
                h.set_color("white")
                h.set_gobo("open")
            for j, h in enumerate(floor):
                pan, _t = _fan_tight(j, nm)
                self._aim(ctx, h, pan, CANOPY_TILT)  # canopy stays frozen
                lit = group == 1                     # the spatial alternation
                h.set_dimmer(1.0 if lit else 0.30)
                _strobe(h, STROBE_MAX if lit else 0.0)
                h.set_prism(True, rotate=0.6)
                h.set_color("white")
                h.set_gobo("open")
            return

        if phase == "tail":
            tau = 0.30 * _beat_s(f)
            decay = math.exp(-_dt(ctx) / max(1e-3, tau))
            self._pulse_env *= decay
            self._floor_pulse *= decay
            if self._accent:
                self._pulse_env = 1.0
            # The depth chase: the floor crests half a beat behind the front.
            if (floor and self._echo_i != self._accent_i
                    and now - self._last_accent_t >= 0.5 * _beat_s(f)):
                self._echo_i = self._accent_i
                self._floor_pulse = 1.0
            melt = _clip01(1.0 - f.drop_env / 0.65)          # 0 → 1 over the tail
            for i, h in enumerate(front):
                pan, _t = (_cross(i, nf) if self._pose_now == "cross"
                           else _fan(i, nf))
                self._aim(ctx, h, pan, 0.52 + 0.10 * melt)
                h.set_dimmer(_clip01(0.20 + 0.50 * f.drop_env
                                     + 0.30 * self._pulse_env * f.drop_env))
                h.set_strobe(0.0)
                h.set_prism(False)
                h.set_color(color)
                h.set_gobo("open")
            for j, h in enumerate(floor):
                pan, _t = _fan_tight(j, nm)
                # The canopy un-crosses: both tilts melt toward 0.62.
                self._aim(ctx, h, pan, CANOPY_TILT - 0.10 * melt)
                h.set_dimmer(_clip01(0.20 + 0.50 * f.drop_env
                                     + 0.30 * self._floor_pulse * f.drop_env))
                h.set_strobe(0.0)
                h.set_prism(False)
                h.set_color(color)
                h.set_gobo("open")
            return

        # "none" — the drop is over but we are still selected: hold a calm,
        # narrow fan rather than freezing on the last burst frame.
        sway = 0.05 * _swing(self._phase(ctx, f, "idle", 8.0))
        for i, h in enumerate(front):
            pan, tilt = _fan_tight(i, nf)
            self._aim(ctx, h, pan + sway, 0.60)
            h.set_dimmer(0.15 + 0.35 * f.energy)
            h.set_strobe(0.0)
            h.set_prism(False)
            h.set_color(color)
            h.set_gobo("open")
        for j, h in enumerate(floor):
            pan, tilt = _fan_tight(j, nm)
            self._aim(ctx, h, pan + sway, 0.60)
            h.set_dimmer(FLOOR_ECHO * (0.15 + 0.35 * f.energy))
            h.set_strobe(0.0)
            h.set_prism(False)
            h.set_color(color)
            h.set_gobo("open")


class BreakdownDrift(_MoverProgram):
    """The breakdown — emptiness is the tension. Only the centre pair is lit
    (0.3, breathing), crossfading to the outer pair every 8 bars over a slow
    4 s; every other head is DARK. The line holds SKY — tilted up into the
    haze, out of everyone's eyes — and the whole formation glides ±0.05 on a
    30 s period. Deliberately the sparsest thing in the show: whatever
    follows it should feel like an event.

    Floor layer (doc 6): the breakdown is the FLOOR'S SOLO. With a middle
    line patched, the whole gesture — centre pair breathing, the 8-bar
    crossfade to the outer pair, the 30 s glide — moves onto the floor's 4
    heads and the front goes fully dark (it keeps holding SKY, dark heads may
    glide freely, so whatever look relights it finds it placed). With no
    floor the front runs the solo itself, exactly as v2 did."""
    name, label = "breakdown_drift", "Breakdown Drift"

    def _init_state(self) -> None:
        super()._init_state()
        self._outer = False            # which pair carries the light
        self._xf = 0.0                 # 0 = centre pair, 1 = outer pair
        self._fade_mark = None         # (bar_count, t) of the last hand-over

    def render(self, ctx) -> None:
        f = self._sync(ctx)
        front, floor = _lines(ctx)
        nf, nm = len(front), len(floor)
        if nf == 0:                     # nothing patched — nothing to conduct
            return
        now = _now(ctx)
        color = _mover_color(f)

        # Every 8 bars the light changes hands. The intensity crossfade is not
        # a pose change, so the untrusted-grid fallback is musical time (8
        # bars at the bpm stand-in), not the 2 s pose timer — a breakdown with
        # no kick to trust must not churn every 2 s.
        if self._fade_mark is None:
            self._fade_mark = (f.bar_count, now)
        b0, t0 = self._fade_mark
        if f.bar_count < b0:                     # Director restarted
            self._fade_mark = (f.bar_count, now)
        elif (f.bar_count - b0 >= 8 if f.beat_reliable
              else now - t0 >= 32.0 * _beat_s(f)):
            self._fade_mark = (f.bar_count, now)
            self._outer = not self._outer

        step = _dt(ctx) / 4.0                    # the 4 s crossfade
        if self._outer:
            self._xf = min(1.0, self._xf + step)
        else:
            self._xf = max(0.0, self._xf - step)

        sway = 0.05 * _swing(self._phase_s(ctx, "glide", 30.0))
        breath = _wave(self._phase_s(ctx, "breath", 7.0))
        lvl = 0.30 * (0.72 + 0.28 * breath)      # breathing under 0.3
        xf = _ease(self._xf)

        # Floor solo: the middle line carries the whole gesture and the front
        # goes dark (still aimed, so it is placed when something relights it).
        if floor:
            for i, h in enumerate(front):
                pan, tilt = _sky(i, nf)
                self._aim(ctx, h, pan + sway, tilt)
                h.set_dimmer(0.0)
                h.set_color(color)
                h.set_gobo("open")
                h.set_strobe(0.0)
                h.set_prism(False)
        line, n_line = (floor, nm) if floor else (front, nf)
        for i, h in enumerate(line):
            pan, tilt = _sky(i, n_line)
            self._aim(ctx, h, pan + sway, tilt)
            if _pair(i, n_line) == 0:            # the centre pair
                w = 1.0 - xf
            elif i == 0 or i == n_line - 1:      # the outer pair
                w = xf
            else:
                w = 0.0                          # everyone else: dark
            h.set_dimmer(lvl * w)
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
