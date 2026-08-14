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

v3 — SONGBRAIN section 5. The programs now CONSUME the Director's timeline
instead of only its counters: genre-profile knobs (motion_scale on glide
rates, halftime chase/step clocks, per-song strobe budgets, colour cadence),
the ceremony countdown (trench floor-strip, -4 bar FOCUS convergence, -1 bar
room-wide blinks, the gasp), a SUSTAIN drop phase (dnb/dubstep plateau with
the wub follower and halftime spatial chains), the soft-drop variant
(house_melodic: bloom + canopy glide, no white, no strobe), and the moment
one-shot vocabulary (room_wave, unison_hit, spotlight, call_response,
heartbeat, laser_statement) layered over the running look. EVERY one of these
reads frozen-default ShowFrame fields through getattr and is bit-neutral when
they are absent — v2 reactive is the fallback layer, extended, never forked.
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


# ── Genre-profile bridge (SONGBRAIN 5 / R4 rank 2) ────────────────────
# show/profiles.py (team S3, same wave) is the AUTHORITY for these once it
# lands; this table is the fallback so the surfaces modulate correctly before
# it exists. Only the knobs the SURFACES consume live here — cruise levels,
# ceremony caps and envelopes are the Director's business.
#
# "default" is deliberately ALL-NEUTRAL (motion 1.0, no halftime, budget -1 =
# unmetered): with no profile published every program renders byte-identical
# v2, which is the fallback doctrine, not an accident. Known genre profiles
# meter their own strobe budget locally even if the Director never publishes
# one ("cap locally regardless"); the fixture caps stay structural underneath.
_PROFILE_FALLBACK = {
    "default":       dict(motion_scale=1.0, halftime=False, wub_follow=False,
                          soft_drop=False, strobe_budget_s=-1.0,
                          strobe_max_hz=10.0, color_cadence=1,
                          sustain_level=0.0),
    "party_pop":     dict(motion_scale=1.0, halftime=False, wub_follow=False,
                          soft_drop=False, strobe_budget_s=3.0,
                          strobe_max_hz=8.0, color_cadence=1,
                          sustain_level=0.0),
    "house_melodic": dict(motion_scale=0.5, halftime=False, wub_follow=False,
                          soft_drop=True, strobe_budget_s=1.0,
                          strobe_max_hz=8.0, color_cadence=8,
                          sustain_level=0.5),
    "dnb":           dict(motion_scale=1.0, halftime=True, wub_follow=False,
                          soft_drop=False, strobe_budget_s=6.0,
                          strobe_max_hz=10.0, color_cadence=2,
                          sustain_level=0.75),
    "dubstep_bass":  dict(motion_scale=1.0, halftime=True, wub_follow=True,
                          soft_drop=False, strobe_budget_s=10.0,
                          strobe_max_hz=10.0, color_cadence=2,
                          sustain_level=0.8),
    "big_room":      dict(motion_scale=1.0, halftime=False, wub_follow=False,
                          soft_drop=False, strobe_budget_s=8.0,
                          strobe_max_hz=10.0, color_cadence=1,
                          sustain_level=0.0),
    "tech_house":    dict(motion_scale=1.0, halftime=False, wub_follow=False,
                          soft_drop=False, strobe_budget_s=0.0,
                          strobe_max_hz=8.0, color_cadence=4,
                          sustain_level=0.0),
}
_PROF_CACHE: dict = {}


def _profile_knobs(name: str) -> dict:
    """The surface knobs for one profile name, preferring show/profiles.py
    whenever it imports (per-key, so a partial dataclass still fills in)."""
    name = str(name or "default")
    hit = _PROF_CACHE.get(name)
    if hit is not None:
        return hit
    knobs = dict(_PROFILE_FALLBACK.get(name, _PROFILE_FALLBACK["default"]))
    try:
        from show.profiles import PROFILES          # lazy: S3's module
        p = PROFILES.get(name)
        if p is not None:
            for k in knobs:
                if hasattr(p, k):
                    knobs[k] = getattr(p, k)
            # R4 shapes the plateau as drop_env.sustain_level — accept both.
            env = getattr(p, "drop_env", None)
            if env is not None and hasattr(env, "sustain_level"):
                knobs["sustain_level"] = float(env.sustain_level)
    except Exception:  # noqa: BLE001 — profiles are modulation, never safety
        pass
    _PROF_CACHE[name] = knobs
    return knobs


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
    # ── v3 timeline / profile fields (SONGBRAIN 3+5). The frozen defaults
    # are the v2 fallback: absent Director fields leave all of them here.
    profile: str = "default"       # genre profile name (show/profiles.py)
    timeline_conf: float = 0.0     # SongLock confidence (0 = v2 reactive)
    bars_to_drop: float = -1.0     # countdown to the next planned slam
    drop_ceremony: int = 0         # 0..3 — how much ceremony this drop earned
    moment: str = ""               # one-shot overlay name ("" = none)
    moment_t0: float = 0.0         # the room-shared start instant
    wub: float = 0.0               # 40-120 Hz envelope follower (0..1)
    strobe_left: float = -1.0      # Director-published strobe seconds left
    song_id: str = ""              # per-song identity (budget reset edge)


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
        # ── v3 state (SONGBRAIN 5). All neutral by default = exact v2. ──
        self._knobs = _PROFILE_FALLBACK["default"]   # active profile knobs
        self._snap_i = 0               # dark snaps seen (colour cadence)
        self._strobe_used = 0.0        # local per-song strobe metering (s)
        self._strobe_song = ""
        self._strobe_grant_bar = -10   # soft stop: bar of the last grant
        self._gasp = False             # the Director's all-dark beat
        self._converge = 0.0           # 0..1 ceremony glide toward FOCUS
        self._trench_floor = 1.0       # floor-line strip multiplier
        self._cblink = False           # ceremony unison blink window
        self._m_name = ""              # active moment ("" = none)
        self._m_age = 0.0
        self._m_beat = 0.5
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
            profile=str(g(show, "profile", "default") or "default"),
            timeline_conf=_clip01(float(g(show, "timeline_conf", 0.0) or 0.0)),
            bars_to_drop=float(g(show, "bars_to_drop", -1.0)
                               if g(show, "bars_to_drop", None) is not None
                               else -1.0),
            drop_ceremony=int(g(show, "drop_ceremony", 0) or 0),
            moment=str(g(show, "moment", "") or ""),
            moment_t0=float(g(show, "moment_t0", 0.0) or 0.0),
            wub=_clip01(float(g(show, "wub", 0.0) or 0.0)),
            strobe_left=float(g(show, "strobe_budget_left", -1.0)
                              if g(show, "strobe_budget_left", None) is not None
                              else -1.0),
            song_id=str(g(show, "song_id", "") or ""),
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
        render() starts with this. v3: also resolves the genre profile and
        the ceremony / moment overlays for the frame — all neutral when the
        Director publishes nothing, so v2 renders untouched."""
        f = self._read_show(ctx)
        self._knobs = _profile_knobs(f.profile)
        hit = self.accent_due(_now(ctx), f, MOVER_BEAT_LEAD_S)
        self._accent = hit
        if hit:
            self._accent_i += 1
            self._last_accent_t = _now(ctx)
        self._ceremony_sync(ctx, f)
        self._moment_sync(ctx, f)
        return f

    # ── v3 profile modulation (SONGBRAIN 5.2) ─────────────────────────
    def _mscale(self) -> float:
        """motion_scale, clamped so a bad profile can neither freeze nor race
        the rig. It scales AUTHORED glide rates only — the _aim governor still
        owns the 0.5 arc/s lit ceiling regardless, so nothing here can push a
        lit move past it."""
        try:
            ms = float(self._knobs.get("motion_scale", 1.0))
        except (TypeError, ValueError):
            ms = 1.0
        return min(1.5, max(0.25, ms))

    def _mbars(self, bars: float) -> float:
        """Bars-per-cycle for a POSITION layer, stretched by motion_scale
        (0.5 = glides at half rate: house_melodic's 8-30 s language)."""
        ms = self._mscale()
        return bars if ms == 1.0 else bars / ms

    def _msecs(self, s: float) -> float:
        """Wall-clock period for a POSITION layer, same scaling."""
        ms = self._mscale()
        return s if ms == 1.0 else s / ms

    def _halftime(self) -> bool:
        """Chase/step clocks derive from the HALF tempo (dnb / dubstep_bass:
        the pulse lives at 85-88 while the grid runs 170-176)."""
        return bool(self._knobs.get("halftime", False))

    def _step_hit(self) -> bool:
        """The accent for chase/step layers: every accent, or every other one
        under halftime. Phase/pattern math keeps the full-rate counters."""
        return self._accent and (not self._halftime()
                                 or self._accent_i % 2 == 0)

    def _step_i(self) -> int:
        """Step index for alternation layers, halved under halftime."""
        return self._accent_i // 2 if self._halftime() else self._accent_i

    def _color_step_due(self) -> bool:
        """Whether THIS dark snap carries the colour step. color_cadence 1
        (default) = every snap, exactly v2; house_melodic holds colour for 8
        snaps — restraint IS the look."""
        try:
            every = max(1, int(self._knobs.get("color_cadence", 1)))
        except (TypeError, ValueError):
            every = 1
        self._snap_i += 1
        return self._snap_i % every == 0

    def _strobe_grant(self, ctx, f: _Frame, rate: float) -> float:
        """Every WANTED strobe rate passes through here ONCE per frame (not
        per head — the budget is metered in wall seconds). Three lowers, in
        order: the profile's Hz cap, the Director's published remaining
        budget (frame.strobe_budget_left), and the local per-song meter
        against the profile's own budget — so an absent Director field cannot
        un-cap a genre look. The structural fixture caps (STROBE_MAX, the
        10 Hz house rule) stay underneath and always win. Neutral (default
        profile, nothing published) returns the rate untouched = v2."""
        if rate <= 0.0:
            return 0.0
        per = float(getattr(cfg, "MOVER_STROBE_HZ_PER_RATE", 20.0))
        if per > 0.0:
            try:
                hz_cap = float(self._knobs.get("strobe_max_hz", 10.0))
            except (TypeError, ValueError):
                hz_cap = 10.0
            rate = min(rate, hz_cap / per)
        if 0.0 <= f.strobe_left < 1e-3:
            # Director says the song's budget is spent. SOFT stop: a strobe
            # already granted this bar finishes its bar (a hard mid-gesture
            # cut reads as a fault); nothing new starts.
            if self._strobe_grant_bar != int(f.bar_count):
                return 0.0
        try:
            budget = float(self._knobs.get("strobe_budget_s", -1.0))
        except (TypeError, ValueError):
            budget = -1.0
        if budget >= 0.0:
            if f.song_id != self._strobe_song:
                self._strobe_song, self._strobe_used = f.song_id, 0.0
            if self._strobe_used >= budget:
                return 0.0
            self._strobe_used += _dt(ctx)
        self._strobe_grant_bar = int(f.bar_count)
        return rate

    # ── v3 ceremony (SONGBRAIN 3 timeline, R4 rank 1) ─────────────────
    def _ceremony_sync(self, ctx, f: _Frame) -> None:
        """Trench / convergence / blinks from the Director's countdown.
        bars_to_drop < 0 (no timeline) leaves everything neutral = v2. The
        gates (confidence, re-confirmation, abort) are the Director's: it
        simply stops publishing the countdown and these ease back out."""
        self._trench_floor = 1.0
        self._converge = 0.0
        self._cblink = False
        btd, lvl = f.bars_to_drop, f.drop_ceremony
        if btd < 0.0 or lvl <= 0:
            return
        trench = float(getattr(cfg, "CEREMONY_TRENCH_BARS", 16.0))
        strip2 = float(getattr(cfg, "CEREMONY_STRIP2_BARS", 8.0))
        conv = float(getattr(cfg, "CEREMONY_CONVERGE_BARS", 4.0))
        blink = float(getattr(cfg, "CEREMONY_BLINK_BARS", 1.0))
        if lvl >= 3 and btd <= trench:
            # THE TRENCH strips layers: the floor line hands the room back
            # to the front, fading across -16 -> -8 bars, gone by strip two.
            # Perceived light goes DOWN while the music rises: stored tension.
            self._trench_floor = _clip01((btd - strip2)
                                         / max(1e-6, trench - strip2))
        if lvl >= 2 and btd <= conv:
            # CONVERGENCE: everyone glides toward FOCUS over the dancefloor.
            # 0.5 arc/s reaches it comfortably inside 4 bars; _aim enforces.
            self._converge = _ease(_clip01(1.0 - btd / conv))
        if lvl >= 1 and btd <= blink:
            # Final bar: room-wide unison blinks on the beats. Timestamp-
            # gated exactly like build_rise's own — a missed frame costs
            # brightness, never the blink.
            self._cblink = (_now(ctx) - self._last_accent_t) < 0.12

    # ── v3 moments (R4 rank 3d) — one-shots layered OVER the look ─────
    _MOMENT_BARS = {"room_wave": 2.0, "unison_hit": 0.25, "spotlight": 2.0,
                    "call_response": 1.0, "heartbeat": 2.0,
                    "laser_statement": 0.5}

    def _moment_sync(self, ctx, f: _Frame) -> None:
        """Parse frame.moment against the room-shared t0. Every moment self-
        expires here even if the Director forgets to clear the field."""
        self._m_name = ""
        self._gasp = False
        name = f.moment
        if not name:
            return
        beat = _beat_s(f)
        age = _now(ctx) - f.moment_t0 if f.moment_t0 > 0.0 else -1.0
        if name == "gasp":
            # THE GASP: the Director's all-dark beat before the slam. Honour
            # its clock — dark from moment_t0 for exactly one beat.
            self._gasp = 0.0 <= age < beat
            return
        dur = 4.0 * beat * self._MOMENT_BARS.get(name, 0.0)
        if dur <= 0.0 or age < 0.0 or age >= dur:
            return                        # unknown or expired: neutral
        self._m_name = name
        self._m_age = age
        self._m_beat = beat

    def _fx(self, dim: float, i: int, n: int, zone: str = "front"):
        """(dimmer, force_white) after the ceremony + moment overlays. The
        LAST stop before set_dimmer at every site in every program. Neutral
        frames return the input bit-identical — this is where 'degrades to
        v2' is enforced, not hoped for."""
        if self._gasp:
            return 0.0, False             # darkness wins everything
        white = False
        if zone == "floor" and self._trench_floor < 1.0:
            dim *= self._trench_floor
        m = self._m_name
        if m:
            a, b = self._m_age, self._m_beat
            bar = 4.0 * b
            if m == "unison_hit":
                dim = max(dim, 1.0)       # every surface pops the accent
            elif m == "room_wave":
                # One wavefront down the depth axis: triangle and ceiling
                # lead, the front line crests at ~1 bar, the floor half a
                # bar later, the laser pop answers (R4 3d).
                crest = bar * (1.0 if zone == "front" else 1.5)
                x = abs(a - crest) / (0.25 * bar)
                if x < 1.0:
                    dim = max(dim, 0.5 + 0.5 * math.cos(math.pi * x))
            elif m == "spotlight":
                # The room dips to 0.2; the centre pairs hold FOCUS white
                # over the dancefloor (the one non-drop use of white).
                if _pair(i, n) == 0:
                    dim, white = 1.0, True
                else:
                    dim *= 0.2
            elif m == "call_response":
                # The front asks two beats; the floor answers two beats.
                if zone == "front":
                    if a < 2.0 * b:
                        dim = max(dim, 0.9)
                elif a >= 2.0 * b:
                    dim = max(dim, 0.9)
            elif m == "heartbeat":
                # Halftime dim pulses — a thump every 2 beats, decaying.
                ph = (a % (2.0 * b)) / (2.0 * b)
                dim *= 0.35 + 0.65 * math.exp(-4.0 * ph)
            elif m == "laser_statement":
                dim *= 0.55               # everyone holds; the laser arrives
        if self._cblink:
            return 1.0, True              # the -1 bar unison blink, all heads
        return _clip01(dim), white

    def _fx_pose(self, i: int, n: int, pan: float, tilt: float):
        """Ceremony convergence (and spotlight's centre-pair FOCUS) blended
        over the authored pose, ahead of _aim — the governor keeps the glide
        lit-legal at any distance. Neutral = untouched."""
        w = self._converge
        if self._m_name == "spotlight" and _pair(i, n) == 0:
            w = 1.0
        if w <= 0.0:
            return pan, tilt
        fp, ft = _focus(i, n)
        return pan + (fp - pan) * w, tilt + (ft - tilt) * w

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

        sway = 0.06 * _swing(self._phase_s(ctx, "sway", self._msecs(60.0)))
        bp = self._phase_s(ctx, "breath", 9.0)
        breath = _wave(bp)
        for i, h in enumerate(front):
            pan, tilt = self._fx_pose(i, nf, *_wall(i, nf))
            self._aim(ctx, h, pan + sway + self._bias, tilt, snap=jump)
            dim, fxw = self._fx((0.05 + 0.07 * breath)
                                * self._snap_fx.gate(i, nf, now), i, nf)
            h.set_dimmer(dim)
            h.set_color("white" if fxw else color)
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
            pan, tilt = self._fx_pose(j, nm, *_wall(j, nm))
            self._aim(ctx, h, pan + sway + self._floor_bias, tilt, snap=fjump)
            dim, fxw = self._fx(0.6 * (0.05 + 0.07 * echo)
                                * self._floor_fx.gate(j, nm, now),
                                j, nm, zone="floor")
            h.set_dimmer(dim)
            h.set_color("white" if fxw else color)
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
            if self._color_step_due():           # colour step, inside the dark
                self._two = not self._two        # (cadence 1 = every snap, v2)

        pose = _fan_tight if self._tight else _fan
        fast = f.energy >= _peak_energy()
        # Halftime (dnb/dubstep): the dimmer wave crosses once per TWO bars —
        # the chase clock derives from the half tempo, per the profile.
        cb = 2.0 if self._halftime() else 1.0
        crest_p = self._phase(ctx, f, "crest", (0.5 if fast else 1.0) * cb)
        seesaw = _swing(self._phase(ctx, f, "seesaw", self._mbars(8.0)))
        sway = 0.10 * _swing(self._phase(ctx, f, "sway", self._mbars(4.0)))
        hw = 1.25 / max(1, nf - 1)               # half-width: ~2.5 heads total
        crest = crest_p * (1.0 + 2.0 * hw) - hw  # enters off-left, exits off-right

        for i, h in enumerate(front):
            pan, tilt = pose(i, nf)
            pan, tilt = self._fx_pose(i, nf, pan + sway,
                                      tilt + 0.14 * (2.0 * _spread(i, nf))
                                      * seesaw)
            self._aim(ctx, h, pan, tilt, snap=jump)
            dx = abs(_pos(i, nf) - crest)
            wave = 0.5 + 0.5 * math.cos(math.pi * min(1.0, dx / hw))
            dim = 0.25 + 0.75 * wave             # trough 0.25, crest 1.0
            white = self._two and i % 2 == 0
            if white:
                dim *= 0.35                      # two-tone: even = white, low
            dim, fxw = self._fx(dim * self._snap_fx.gate(i, nf, now), i, nf)
            h.set_dimmer(dim)
            h.set_color("white" if (white or fxw) else color)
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
            pan, tilt = self._fx_pose(j, nm, pan + sway,
                                      tilt + 0.14 * (2.0 * _spread(j, nm))
                                      * seesaw)
            self._aim(ctx, h, pan, tilt, snap=fjump)
            dx = abs(_pos(j, nm) - crest_f)
            wave = 0.5 + 0.5 * math.cos(math.pi * min(1.0, dx / hwf))
            dim, fxw = self._fx((0.25 + 0.75 * wave)
                                * self._floor_fx.gate(j, nm, now),
                                j, nm, zone="floor")
            h.set_dimmer(dim)
            h.set_color("white" if fxw else color)  # the answer voice: base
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

        drift = 0.08 * _swing(self._phase(ctx, f, "drift", self._mbars(8.0)))
        # The odd/even flip rides the STEP clock: per beat, per 2 beats under
        # halftime — the melt breathes at the tempo the genre actually moves.
        target = 1.0 if self._step_i() % 2 == 0 else 0.0
        k = 1.0 - math.exp(-_dt(ctx) / 0.08)     # the ~80 ms melt
        self._mix += (target - self._mix) * k

        for i, h in enumerate(front):
            pan, tilt = self._fx_pose(i, nf, *_cross(i, nf, self._dir))
            self._aim(ctx, h, pan, tilt + drift, snap=jump)
            m = self._mix if i % 2 == 0 else 1.0 - self._mix
            dim, fxw = self._fx((0.35 + 0.55 * m)
                                * self._snap_fx.gate(i, nf, now), i, nf)
            h.set_dimmer(dim)
            h.set_color("white" if fxw else color)
            h.set_gobo("open")
            h.set_strobe(0.0)
            h.set_prism(False)

        if not floor:
            return
        fjump = self._floor_fx.update(now)
        if fjump:
            self._floor_dir = -self._dir         # counter the front's NEW X
        for j, h in enumerate(floor):
            pan, tilt = self._fx_pose(j, nm, *_cross(j, nm, self._floor_dir))
            self._aim(ctx, h, pan, tilt + drift, snap=fjump)
            m = 1.0 - self._mix if j % 2 == 0 else self._mix   # melt swapped
            dim, fxw = self._fx((0.35 + 0.55 * m)
                                * self._floor_fx.gate(j, nm, now),
                                j, nm, zone="floor")
            h.set_dimmer(dim)
            h.set_color("white" if fxw else color)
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

        # The runner: once per bar (every 2nd bar under halftime — the step
        # clock derives from the half tempo), walking outward pair by pair.
        if self._bar_seen is None:
            self._bar_seen = f.bar_count
        if f.beat_reliable:
            run = f.bar_count != self._bar_seen
            if run and self._halftime() and f.bar_count % 2 != 0:
                run = False
        else:
            every = 8 if self._halftime() else 4
            run = self._accent and self._accent_i % every == 0
        self._bar_seen = f.bar_count
        if run:
            self._runner_t = now

        w = _ease(f.phrase_pos)
        self._w = w
        sway = 0.09 * _swing(self._phase(ctx, f, "sway", self._mbars(4.0)))

        for i, h in enumerate(front):
            fp, ft = _focus(i, nf)
            ap, at = _fan(i, nf)
            pan, tilt = self._fx_pose(i, nf, fp + (ap - fp) * w + sway,
                                      ft + (at - ft) * w)
            self._aim(ctx, h, pan, tilt, snap=jump)
            dim = 0.30 + 0.60 * f.energy
            age = now - (self._runner_t + _pair(i, nf) * 0.07)
            blip = 0.0 <= age < 0.09
            if blip:
                dim = max(dim, 0.95)
            dim, fxw = self._fx(dim * self._snap_fx.gate(i, nf, now), i, nf)
            h.set_dimmer(dim)
            h.set_color("white" if (blip or fxw) else color)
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
            pan, tilt = self._fx_pose(j, nm, ap + (fp - ap) * wf + sway,
                                      at + (ft - at) * wf)
            self._aim(ctx, h, pan, tilt, snap=fjump)
            dim = FLOOR_ECHO * (0.30 + 0.60 * f.energy)
            agef = now - (self._runner_t + 2.0 * _beat_s(f)
                          + _pair(j, nm) * 0.07)
            blip = 0.0 <= agef < 0.09            # the runner's echo
            if blip:
                dim = max(dim, FLOOR_ECHO * 0.95)
            dim, fxw = self._fx(dim * self._floor_fx.gate(j, nm, now),
                                j, nm, zone="floor")
            h.set_dimmer(dim)
            h.set_color("white" if (blip or fxw) else color)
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
        # Under halftime the bloom fires on every OTHER accent and breathes
        # over the doubled beat — the pulse the genre actually dances to.
        delays = [_pair(i, nf) * BLOOM_STEP_S for i in range(nf)]
        if floor:
            edge = max(delays) if delays else 0.0
            delays += [edge + FLOOR_LAG_S + _pair(j, nm) * BLOOM_STEP_S
                       for j in range(nm)]
        beat_eff = _beat_s(f) * (2.0 if self._halftime() else 1.0)
        env = self._ripple(ctx, delays, 0.27 * beat_eff, self._step_hit(),
                           strength=_clip01(0.7 + 0.3 * f.energy))
        tail = f.drop_env if f.drop_phase == "tail" else 0.0

        for i, h in enumerate(front):
            pan, tilt = self._fx_pose(i, nf, *_crown(i, nf, self._invert))
            self._aim(ctx, h, pan, tilt, snap=jump)
            e = max(env[i], tail)
            dim, fxw = self._fx((0.12 + 0.10 * f.energy + 0.78 * e)
                                * self._snap_fx.gate(i, nf, now), i, nf)
            h.set_dimmer(dim)
            h.set_color("white" if fxw else color)
            h.set_gobo("open")
            h.set_strobe(0.0)
            h.set_prism(False)

        if not floor:
            return
        fjump = self._floor_fx.update(now)
        if fjump:
            self._floor_invert = not self._floor_invert
        for j, h in enumerate(floor):
            pan, tilt = self._fx_pose(j, nm, *_crown(j, nm, self._floor_invert))
            self._aim(ctx, h, pan, tilt, snap=fjump)
            e = max(env[nf + j], tail)
            dim, fxw = self._fx((0.12 + 0.10 * f.energy + 0.78 * e)
                                * self._floor_fx.gate(j, nm, now),
                                j, nm, zone="floor")
            h.set_dimmer(dim)
            h.set_color("white" if fxw else color)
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
        # Ceremony (SONGBRAIN 3): the Director's countdown makes "one bar
        # out" a KNOWN fact instead of a phrase-clock guess — the unison
        # blinks trigger off bars_to_drop too, so a planned drop gets its
        # final bar even when the phrase clock and the song disagree.
        cere_bar = (f.drop_ceremony >= 1 and 0.0 <= f.bars_to_drop
                    <= float(getattr(cfg, "CEREMONY_BLINK_BARS", 1.0)))
        final_bar = (committed and f.phrase_pos > 0.875) or cere_bar
        half_bar = ((committed and f.phrase_pos > 0.9375)
                    or (cere_bar and f.bars_to_drop <= 0.5))
        # Blinks are timestamp-gated, so a missed frame costs brightness, not
        # the flash: 120 ms of white after each accent, final bar only.
        blink = final_bar and (now - self._last_accent_t) < 0.12
        # The final half-bar strobe walks through the budget gate ONCE per
        # frame (profile Hz cap + per-song metering); structural caps under.
        srate = self._strobe_grant(ctx, f, 0.45) if half_bar else 0.0

        for i, h in enumerate(front):
            fp, _ft = _fan(i, nf)
            cp, _ct = _focus(i, nf)
            pan, tilt = self._fx_pose(i, nf, fp + (cp - fp) * w,
                                      0.55 + 0.30 * rise)
            self._aim(ctx, h, pan, tilt)
            dim = _clip01(0.25 + 0.55 * _ease(f.build_intensity) + 0.15 * mid)
            if final_bar:
                # Clean blinks need contrast: the base drops away so the four
                # hits read as four hits, not a shimmer on a wash.
                dim = 1.0 if (blink or half_bar) else 0.35
            dim, fxw = self._fx(dim, i, nf)
            h.set_dimmer(dim)
            h.set_color("white" if (blink or half_bar or fxw) else color)
            h.set_gobo("open")
            _strobe(h, srate)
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
            pan, tilt = self._fx_pose(j, nm, ap + (cp - ap) * wf,
                                      0.55 + 0.30 * risef)
            self._aim(ctx, h, pan, tilt)
            dim = _clip01(0.25 + 0.55 * _ease(bi) + 0.15 * mid)
            if final_bar:
                # The four unison blinks are ALL heads — no echo, no lag.
                dim = 1.0 if (blink or half_bar) else 0.35
            dim, fxw = self._fx(dim, j, nm, zone="floor")
            h.set_dimmer(dim)
            h.set_color("white" if (blink or half_bar or fxw) else color)
            h.set_gobo("open")
            _strobe(h, srate)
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
             FAN_TIGHT that still GROOVES — a wide sway with a counter-phase
             tilt breath, lagged along the line so it travels as a wave, and
             a per-accent unison pulse on the dimmer. Calm is a look; still
             and silent is a fault report, and this branch is what an
             operator sees whenever they pin drop_slam by hand.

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
        self._soft_t0 = -1e9           # when the soft bloom began
        self._wub_seen_t = -1e9        # last time frame.wub was live

    def _render_soft(self, ctx, f: _Frame, front: list, floor: list,
                     now: float) -> None:
        """SOFT DROP (SONGBRAIN 5.3, house_melodic): the drop is an ARRIVAL,
        not a slam. One bar of bloom up to the palette base while the canopy
        GLIDES shut at the lit rate (the governor makes the glide legal) —
        no white, no strobe, no prism, no snap. Restraint IS the look."""
        nf, nm = len(front), len(floor)
        color = _mover_color(f)
        bloom = _ease(_clip01((now - self._soft_t0) / (4.0 * _beat_s(f))))
        for i, h in enumerate(front):
            pan, _t = _fan(i, nf)
            self._aim(ctx, h, pan, 0.52)         # lit glide, never a snap
            dim, _w = self._fx(0.30 + 0.70 * bloom, i, nf)
            h.set_dimmer(dim)
            h.set_strobe(0.0)
            h.set_prism(False)
            h.set_color(color)
            h.set_gobo("open")
        for j, h in enumerate(floor):
            pan, _t = _fan_tight(j, nm)
            self._aim(ctx, h, pan, CANOPY_TILT)  # canopy GLIDE, not snap
            dim, _w = self._fx(0.30 + 0.70 * bloom, j, nm, zone="floor")
            h.set_dimmer(dim)
            h.set_strobe(0.0)
            h.set_prism(False)
            h.set_color(color)
            h.set_gobo("open")

    def _render_sustain(self, ctx, f: _Frame, front: list, floor: list,
                        now: float) -> None:
        """The SUSTAIN plateau (SONGBRAIN 5.4): a dnb/dubstep drop is a
        16-32 bar SECTION — decay-to-zero reads dead. Position holds the
        burst's pose; the ENERGY carries the plateau:

          * wub_follow (dubstep_bass): frame.wub — the 40-120 Hz envelope at
            the wub rate — drives the dimmer of BOTH lines in sync with the
            laser size and the ceiling. The genre signature.
          * halftime (dnb/dubstep): spatial chains — front line trades with
            floor line on the half-tempo pulse, strobing only while the
            budget grants it, plain full/low chase when it does not.
          * anything else that reaches here: a clean plateau at the
            profile's sustain level, unison per-beat breath on top.
        """
        nf, nm = len(front), len(floor)
        color = _mover_color(f)
        try:
            level = float(self._knobs.get("sustain_level", 0.0))
        except (TypeError, ValueError):
            level = 0.0
        if level <= 0.0:
            level = float(getattr(cfg, "SUSTAIN_LEVEL_DEFAULT", 0.75))
        ht = self._halftime()
        # A live wub is LATCHED for a second: the follower must ride through
        # the envelope's own zero crossings (wub == 0 twice per cycle) without
        # snapping to the plateau for one frame, while a Director that stops
        # publishing (field back at its 0.0 default) still hands back.
        if f.wub > 0.0:
            self._wub_seen_t = now
        use_wub = (bool(self._knobs.get("wub_follow", False))
                   and (now - self._wub_seen_t) < 1.0)
        wfloor = _clip01(float(getattr(cfg, "SUSTAIN_WUB_FLOOR", 0.25)))
        base = (wfloor + (1.0 - wfloor) * f.wub) if use_wub else level
        group = self._step_i() % 2               # halftime-aware alternation
        srate = self._strobe_grant(ctx, f, STROBE_MAX) if ht else 0.0
        spatial = bool(floor)

        for i, h in enumerate(front):
            pan, _t = (_cross(i, nf) if self._pose_now == "cross"
                       else _fan(i, nf))
            self._aim(ctx, h, pan, 0.52)
            lit = ((group == 0) if spatial else ((i % 2) == group)) if ht \
                else True
            dim = base if lit else 0.45 * base
            dim, _w = self._fx(dim, i, nf)
            h.set_dimmer(dim)
            _strobe(h, srate if (ht and lit) else 0.0)
            h.set_prism(False)
            h.set_color(color)
            h.set_gobo("open")
        for j, h in enumerate(floor):
            pan, _t = _fan_tight(j, nm)
            self._aim(ctx, h, pan, CANOPY_TILT)
            lit = (group == 1) if ht else True
            dim = base if lit else 0.45 * base
            dim, _w = self._fx(dim, j, nm, zone="floor")
            h.set_dimmer(dim)
            _strobe(h, srate if (ht and lit) else 0.0)
            h.set_prism(False)
            h.set_color(color)
            h.set_gobo("open")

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
        soft = bool(self._knobs.get("soft_drop", False))

        if phase == "hit":
            if entered:
                self._crossed = False
                self._burst_t = None
                self._burst_bar = None
                self._pose_now = "fan"
                self._pulse_env = 1.0            # primes the tail pulses
                self._floor_pulse = 0.0
                self._echo_i = self._accent_i
                self._soft_t0 = now
            if soft:
                self._render_soft(ctx, f, front, floor, now)
                return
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
            if soft:
                # SOFT DROP: the burst is the rest of the bloom — no strobe
                # chase, no white, no CROSS snap. The statement is the glide.
                self._render_soft(ctx, f, front, floor, now)
                return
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
            group = self._step_i() % 2           # halftime-aware chase clock
            spatial = bool(floor)                # front line vs floor line
            srate = self._strobe_grant(ctx, f, STROBE_MAX)
            for i, h in enumerate(front):
                pan, _t = (_cross(i, nf) if self._pose_now == "cross"
                           else _fan(i, nf))
                self._aim(ctx, h, pan, 0.52, snap=jump)
                gate = self._snap_fx.gate(i, nf, now)
                lit = (group == 0) if spatial else ((i % 2) == group)
                h.set_dimmer((1.0 if lit else 0.30) * gate)
                _strobe(h, srate if (lit and gate >= 1.0) else 0.0)
                h.set_prism(True, rotate=0.6)
                h.set_color("white")
                h.set_gobo("open")
            for j, h in enumerate(floor):
                pan, _t = _fan_tight(j, nm)
                self._aim(ctx, h, pan, CANOPY_TILT)  # canopy stays frozen
                lit = group == 1                     # the spatial alternation
                h.set_dimmer(1.0 if lit else 0.30)
                _strobe(h, srate if lit else 0.0)
                h.set_prism(True, rotate=0.6)
                h.set_color("white")
                h.set_gobo("open")
            return

        if phase == "sustain":
            # The plateau (SONGBRAIN 5.4) — between burst and tail when the
            # profile's envelope holds the section. Unknown to v2's Director,
            # so this branch is unreachable until S3 publishes it.
            self._render_sustain(ctx, f, front, floor, now)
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
                dim, _w = self._fx(_clip01(0.20 + 0.50 * f.drop_env
                                           + 0.30 * self._pulse_env
                                           * f.drop_env), i, nf)
                h.set_dimmer(dim)
                h.set_strobe(0.0)
                h.set_prism(False)
                h.set_color(color)
                h.set_gobo("open")
            for j, h in enumerate(floor):
                pan, _t = _fan_tight(j, nm)
                # The canopy un-crosses: both tilts melt toward 0.62.
                self._aim(ctx, h, pan, CANOPY_TILT - 0.10 * melt)
                dim, _w = self._fx(_clip01(0.20 + 0.50 * f.drop_env
                                           + 0.30 * self._floor_pulse
                                           * f.drop_env), j, nm, zone="floor")
                h.set_dimmer(dim)
                h.set_strobe(0.0)
                h.set_prism(False)
                h.set_color(color)
                h.set_gobo("open")
            return

        # "none" — the drop is over but we are still SELECTED. This is the
        # branch an operator lands on whenever they pin drop_slam by hand
        # outside a drop, so it is the one they judge the look by, and the
        # v3 version of it read as a fault on the rig: tilt was a constant
        # 0.60 (zero travel), the pan sway was ±0.05 of arc on a 16 s period
        # — a tenth of an arc, slower than the eye reads as motion — and the
        # dimmer was a pure function of energy, so on a steady passage it sat
        # at one value forever. Lit, still, and silent on the beat is
        # indistinguishable from a wedged program. "The drop look does
        # nothing" was a fair description of what it actually did.
        #
        # It is still the CALM branch — no white, no strobe, no prism, the
        # drop is over — but it now obeys the house grammar rather than
        # opting out of it: position moves slow and BIG (a wide sway with a
        # counter-phase tilt breath, offset along the line so the heads
        # travel as a wave instead of a block), and INTENSITY does the fast
        # dancing (a per-accent unison pulse over the energy floor). Both
        # layers stay far inside _aim's lit ceiling: the sway peaks at
        # ~0.06 arc/s against the 0.5 the governor allows.
        pan_ph = self._phase(ctx, f, "idle", self._mbars(8.0))
        tilt_ph = self._phase(ctx, f, "idle_t", self._mbars(11.0))
        self._pulse_env *= math.exp(-_dt(ctx) / max(1e-3, 0.55 * _beat_s(f)))
        if self._accent:
            self._pulse_env = 1.0
        pulse = self._pulse_env

        for i, h in enumerate(front):
            # A quarter-cycle of lag per head-pair out from the centre turns
            # the unison sway into a travelling wave down the line.
            lag = 0.08 * _pair(i, nf)
            sway = 0.14 * _swing(pan_ph - lag)
            breath = 0.06 * _swing(tilt_ph - lag)
            pan, tilt = self._fx_pose(i, nf, _fan_tight(i, nf)[0] + sway,
                                      0.60 + breath)
            self._aim(ctx, h, pan, tilt)
            dim, _w = self._fx(0.15 + 0.30 * f.energy + 0.25 * pulse, i, nf)
            h.set_dimmer(dim)
            h.set_strobe(0.0)
            h.set_prism(False)
            h.set_color(color)
            h.set_gobo("open")
        for j, h in enumerate(floor):
            # The floor answers half a bar behind the front, at FLOOR_ECHO.
            lag = 0.08 * _pair(j, nm) + 0.125
            sway = 0.14 * _swing(pan_ph - lag)
            breath = 0.06 * _swing(tilt_ph - lag)
            pan, tilt = self._fx_pose(j, nm, _fan_tight(j, nm)[0] + sway,
                                      0.60 + breath)
            self._aim(ctx, h, pan, tilt)
            dim, _w = self._fx(FLOOR_ECHO * (0.15 + 0.30 * f.energy
                                             + 0.25 * pulse),
                               j, nm, zone="floor")
            h.set_dimmer(dim)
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

        sway = 0.05 * _swing(self._phase_s(ctx, "glide", self._msecs(30.0)))
        breath = _wave(self._phase_s(ctx, "breath", 7.0))
        lvl = 0.30 * (0.72 + 0.28 * breath)      # breathing under 0.3
        xf = _ease(self._xf)

        # Floor solo: the middle line carries the whole gesture and the front
        # goes dark (still aimed, so it is placed when something relights it).
        if floor:
            for i, h in enumerate(front):
                pan, tilt = self._fx_pose(i, nf, *_sky(i, nf))
                self._aim(ctx, h, pan + sway, tilt)
                dim, _w = self._fx(0.0, i, nf)
                h.set_dimmer(dim)
                h.set_color(color)
                h.set_gobo("open")
                h.set_strobe(0.0)
                h.set_prism(False)
        line, n_line = (floor, nm) if floor else (front, nf)
        for i, h in enumerate(line):
            pan, tilt = self._fx_pose(i, n_line, *_sky(i, n_line))
            self._aim(ctx, h, pan + sway, tilt)
            if _pair(i, n_line) == 0:            # the centre pair
                w = 1.0 - xf
            elif i == 0 or i == n_line - 1:      # the outer pair
                w = xf
            else:
                w = 0.0                          # everyone else: dark
            # The solo line is the LEAD voice here whichever zone it is, so
            # the trench's floor-strip does not apply to it (stripping the
            # only lit layer would read as failure, not tension).
            dim, fxw = self._fx(lvl * w, i, n_line)
            h.set_dimmer(dim)
            h.set_color("white" if fxw else color)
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
