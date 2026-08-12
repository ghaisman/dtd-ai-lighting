"""
show.director — the one brain the whole room obeys.

Before this module every renderer improvised: the LED auto_pilot rotated on its
own timer, the triangle ran a private 0.6 s drop window, DMX scenes were picked
by hand and each layer derived "is it a beat?" differently. Same song, four
opinions. The Director makes ONE set of decisions per frame — where we are
musically (beat / bar / phrase), how hard the room is going (energy), what the
drop is doing right now (one envelope), what mood we are in (look), what colour
everything is (palette) — and publishes them as an immutable ShowFrame that
every consumer reads at its own cadence.

Two rules shape the design:

1. **Counters, never flags.** AudioState's one-frame booleans (is_beat, is_drop)
   live for 11.6 ms; a 40 Hz DMX thread misses most of them. Everything here is
   a monotonic counter or a timestamp, so a consumer polling at any rate can ask
   "has it changed since I last looked?" and never miss an event.

2. **Immutable frames.** A ShowFrame is built fresh each tick and published
   under a lock; nothing mutates one after publish, so a consumer can hold on to
   a frame for a whole render pass without tearing.

The thread runs at DIRECTOR_FPS (100 Hz) — deliberately faster than the 86 Hz
analyzer so no analyzer frame goes unseen. Beat authority is the same rule
DMXShow has always used (grid phase wrap, trusted only at grid_confidence >=
0.4), so the new layer and the old one agree on what a beat is by construction.

Operator setters are called from FastAPI handlers on other threads; they take
the same lock and validate their input, and unknown names are rejected rather
than latched — a typo from the dashboard must not blank the room mid-set.
"""
from __future__ import annotations

import logging
import math
import threading
import time
from dataclasses import dataclass

import config as cfg

from . import palettes

log = logging.getLogger("director")

# Beat authority: the BeatClock's lock confidence below which we do not trust
# the grid at all and fall back to the pulse follower (same value DMXShow uses).
GRID_TRUST = 0.4
# Silence: sample_smth below this counts as quiet (same test AutoPilot makes).
SILENCE_LEVEL = 3.0
# A look change is quantized to the phrase only while the phrase clock is
# actually running. If no trusted beat has landed this recently the grid is
# stale (silence, a lost lock that has not decayed yet) and waiting for a
# phrase boundary that will never arrive would freeze the room in the old look.
QUANTIZE_STALE_S = 2.0
# Energy macro shaping. The peak decays slowly so a quiet passage does not
# instantly re-normalize itself back up to "peak". The decay is per SECOND and
# applied through dt, not per tick: the EMA beside it is already dt-aware,
# DIRECTOR_FPS is a documented config knob, and run()'s catch-up branch drops
# ticks under load — a per-tick multiply would silently retune the peak/groove
# threshold with the loop rate. 0.9512/s is exactly the old 0.9995/tick at the
# default 100 Hz, so the shipped feel is unchanged.
ENERGY_EMA_S = 0.25
ENERGY_PEAK_DECAY_PER_S = 0.9512
ENERGY_PEAK_FLOOR = 1e-3
# `loud` is the same machinery with the peak following the RAW magnitude
# instead of its own smoothed copy (SONGBRAIN 1.6): energy's peak tracks the
# EMA, so a transient can never push the normalizer and the macro reads as a
# slow arc — right for "how big is this section", wrong for "how loud is the
# room RIGHT NOW". Post-AGC energy_mid / sample_smth cannot answer either: R1
# measured them ANTI-correlated with real loudness (-0.42 / -0.36), i.e. every
# dimmer driven by them dips on the drop. LOUD_EMA_S is the contract's ~250 ms.
LOUD_EMA_S = 0.25
# Structural looks (entered because the SONG is doing something) may be LEFT as
# soon as that thing stops, instead of serving out LOOK_MIN_S — otherwise the
# room sits in breakdown_drift over a full-energy section. This short dwell is
# the only thing between them and a flapping section detector.
STRUCTURAL_LOOKS = ("deep", "lift", "impact", "afterglow")
STRUCT_EXIT_MIN_S = 1.5


def _clip01(v: float) -> float:
    return 0.0 if v < 0.0 else 1.0 if v > 1.0 else v


# ── Looks ─────────────────────────────────────────────────────────────
@dataclass(frozen=True)
class Look:
    """A room-wide mood: which mover program and laser cue auto mode wants, and
    how those rotate. Rotation is expressed in PHRASES (not seconds) so a
    formation change lands on a musical boundary instead of a stopwatch."""
    name: str
    label: str
    movers: tuple                  # rotation ring of MOVER_PROGRAMS keys
    lasers: tuple                  # rotation ring of LASER_CUES keys
    mover_phrases: int = 0         # phrases per mover step (0 = no rotation)
    laser_phrases: int = 0         # phrases per laser step (0 = no rotation)
    palette_phrases: int = 0       # phrases per palette rotation (0 = hold)
    immediate: bool = False        # bypasses LOOK_MIN_S + phrase quantization

    def mover_at(self, phrase: int) -> str:
        return _ring(self.movers, self.mover_phrases, phrase, "drift")

    def laser_at(self, phrase: int) -> str:
        return _ring(self.lasers, self.laser_phrases, phrase, "off")


def _ring(items: tuple, every: int, phrase: int, fallback: str) -> str:
    if not items:
        return fallback
    if every <= 0 or len(items) == 1:
        return items[0]
    return items[(max(0, phrase) // every) % len(items)]


LOOKS: dict[str, Look] = {
    look.name: look for look in (
        # silent: park the room, and the palette has already rotated for the
        # next song (see _update_silence — resume from silence is the hook).
        Look("idle", "Idle", ("drift",), ("off",)),
        # breakdown: immediate, because arriving late to a breakdown is the
        # single most obvious way for lights to look un-musical.
        Look("deep", "Deep", ("breakdown_drift",), ("breakdown_dots",),
             immediate=True),
        Look("groove", "Groove",
             ("line_wave", "crossover", "phrase_fan"), ("ambient_lines", "sky_fan"),
             mover_phrases=2, laser_phrases=4, palette_phrases=4),
        # peak: line_wave here is the same program run hot (it reads `energy`).
        # peak rotates the palette on the same cadence as groove: a set that
        # keeps crossing the energy threshold must not be a set that never
        # changes colour (see _enter_look — the rotation mark survives look
        # changes now, and holding here would still stall it in every hot set).
        Look("peak", "Peak", ("center_bloom", "line_wave"), ("beat_step",),
             mover_phrases=2, palette_phrases=4),
        Look("lift", "Lift", ("build_rise",), ("build_spin",), immediate=True),
        Look("impact", "Impact", ("drop_slam",), ("drop_burst",), immediate=True),
        Look("afterglow", "Afterglow", ("center_bloom",), ("beat_step",)),
    )
}
LOOK_ORDER: list[str] = ["idle", "deep", "groove", "peak",
                         "lift", "impact", "afterglow"]


# ── The published frame ───────────────────────────────────────────────
@dataclass(frozen=True)
class ShowFrame:
    t: float = 0.0              # perf_counter when computed
    # ── beat authority (grid-confidence >= 0.4, else pulse fallback) ──
    beat_count: int = 0         # ++ on each trusted grid-beat phase wrap
    last_beat_t: float = 0.0    # the GRID instant of that beat, NOT the poll
                                #   time that noticed it (SONGBRAIN 1.1)
    next_beat_t: float = 0.0    # absolute perf_counter of the NEXT grid beat
                                #   (0 = unknown). Consumers fire an accent at
                                #   next_beat_t - their own transport lead.
    beat_lead_ok: bool = False  # next_beat_t is trustworthy: grid trusted AND
                                #   the BeatClock published a valid eta. False
                                #   means "fall back to v2 reactive edges".
    beat_phase: float = 0.0     # pass-through
    bpm: float = 0.0
    beat_reliable: bool = False  # grid_confidence >= 0.4 and bpm > 0
    pulse_count: int = 0        # ++ on each PulseFollower pulse (beat-free)
    # ── phrase clock ──
    bar_count: int = 0          # ++ every 4 trusted beats (beat_in_bar==0 sync)
    beat_in_bar: int = 0        # pass-through
    phrase_count: int = 0       # ++ every PHRASE_BARS bars
    phrase_pos: float = 0.0     # 0..1 within the phrase; fades to 0 while the
                                #   beat grid is stale (see _phrase_pos)
    # ── structure / energy ──
    section: str = "steady"     # pass-through
    build_intensity: float = 0.0  # pass-through
    energy: float = 0.0         # 0..1 macro from RAW magnitude (not post-AGC)
    loud: float = 0.0           # 0..1 raw dynamics: fft_magnitude against a
                                #   rolling peak of the RAW signal, 250 ms EMA.
                                #   The intensity authority for dimmers.
    silent: bool = False        # sample_smth < 3.0 for > AUTOPILOT_SILENCE_S
    # ── unified drop envelope (single authority for the whole room) ──
    drop_count: int = 0
    last_drop_t: float = 0.0
    drop_phase: str = "none"    # "none" | "hit" | "burst" | "tail"
    drop_env: float = 0.0       # 1.0 at hit -> 0.0 at end of tail
    # ── creative state ──
    look: str = "idle"          # LOOKS key
    look_since: float = 0.0
    palette: str = palettes.DEFAULT_PALETTE   # PALETTES key
    mover_program: str = "drift"  # what auto mode wants movers doing
    laser_cue: str = "off"        # what auto mode wants lasers doing
    # ── operator state ──
    mode: str = "auto"          # "auto" | "manual" (movers + lasers direction)
    mover_override: str | None = None   # manual scene name or None
    laser_override: str | None = None   # manual cue name or None
    laser_armed: bool = False
    grand_master: float = 1.0   # 0..1
    blackout: bool = False      # panic latch


# ── Lazy registry lookups (wave-2 modules) ────────────────────────────
def _mover_names() -> set:
    """Valid mover-override names: manual scenes plus auto programs.

    Imported inside the call on purpose. dmx.mover_programs does not exist until
    wave 2, and importing dmx.scenes at module scope would drag the whole DMX
    stack (and an import cycle through dmx.show) into the Director.
    """
    names: set = set()
    try:
        from dmx.scenes import SCENES
        names.update(SCENES)
    except Exception:  # noqa: BLE001 - module optional at this layer
        log.debug("dmx.scenes unavailable for override validation")
    try:
        from dmx.mover_programs import MOVER_PROGRAMS
        names.update(MOVER_PROGRAMS)
    except Exception:  # noqa: BLE001 - wave-2 module
        log.debug("dmx.mover_programs unavailable for override validation")
    return names


def _laser_names() -> set:
    try:
        from dmx.laser import LASER_CUES
        return set(LASER_CUES)
    except Exception:  # noqa: BLE001 - wave-2 module
        log.debug("dmx.laser unavailable for override validation")
        return set()


class Director(threading.Thread):
    def __init__(self, shared) -> None:
        super().__init__(daemon=True, name="Director")
        self.shared = shared
        # NOT named _stop: threading.Thread._stop is a real method that join()
        # calls internally, so shadowing it makes director.join() raise
        # TypeError. The other show threads only ever get .stop()'d, which is
        # why they get away with it; this one is meant to be joinable.
        self._stopping = threading.Event()
        # One lock guards the published frame AND the operator state. It is
        # never held across a call to another method of this class.
        self._lock = threading.Lock()

        # ── Tunables. The config block lands in wave 2, so every new key is
        # read defensively with its contract default (SHOW_ARCHITECTURE §8).
        self._fps = max(1, int(getattr(cfg, "DIRECTOR_FPS", 100)))
        self._phrase_bars = max(1, int(getattr(cfg, "PHRASE_BARS", 8)))
        self._look_min_s = float(getattr(cfg, "LOOK_MIN_S", 8.0))
        self._hit_s = float(getattr(cfg, "DROP_HIT_S", 0.5))
        # BERSERK_DROP_S and DROP_BURST_S are equal BY DESIGN so the LED berserk
        # window and the DMX burst end on the same millisecond.
        self._burst_s = float(getattr(cfg, "DROP_BURST_S",
                                      getattr(cfg, "BERSERK_DROP_S", 2.6)))
        self._tail_s = float(getattr(cfg, "DROP_TAIL_S", 8.0))
        self._peak_energy = float(getattr(cfg, "ENERGY_PEAK_THRESHOLD", 0.65))
        self._silence_s = float(cfg.AUTOPILOT_SILENCE_S)

        # ── Operator state (guarded by _lock) ─────────────────────────
        self._mode = "auto"
        self._mover_override: str | None = None
        self._laser_override: str | None = None
        self._laser_armed = bool(getattr(cfg, "LASER_ARM_ON_START", False))
        self._grand_master = _clip01(float(getattr(cfg, "GRAND_MASTER_DEFAULT", 1.0)))
        self._blackout = False
        self._forced_look: str | None = None
        self._forced_palette: str | None = None
        self._manual_drop_t = 0.0
        # True while an override was pinned BY set_mode("manual") rather than
        # by the operator, so returning to auto can hand the layer back.
        self._mover_pin_auto = False
        self._laser_pin_auto = False

        # ── Director state (thread-owned; only the run loop touches it) ──
        now = time.perf_counter()
        self._last_t = now
        self._prev_phase = 0.0
        self._tick_err_n = 0       # rate-limits the tick failure log (see run)
        self._tick_err_last_log = 0.0
        self._triggers_primed = False
        self._seen_pulse_t = 0.0
        self._seen_drop_t = 0.0
        self._beat_count = 0
        self._last_beat_t = 0.0
        self._next_beat_t = 0.0
        self._beat_lead_ok = False
        self._beat_reliable = False
        self._pulse_count = 0
        self._drop_count = 0
        self._last_drop_t = 0.0
        self._bar_count = 0
        self._bar_beat = -1        # position of the last trusted beat in its bar
        self._bar_in_phrase = -1   # -1 = phrase clock has not started yet
        self._phrase_count = 0
        self._energy = 0.0
        self._energy_ema = 0.0
        self._energy_peak = ENERGY_PEAK_FLOOR
        self._energy_primed = False
        self._loud = 0.0
        self._loud_ema = 0.0
        self._loud_peak = ENERGY_PEAK_FLOOR
        self._loud_primed = False
        self._quiet_since = 0.0
        self._silent = False
        self._heard_music = False  # False until real audio arrives even once
        self._beat_edge = False    # a trusted beat landed on THIS tick
        self._look = "idle"
        self._look_since = now
        self._palette = palettes.DEFAULT_PALETTE
        self._palette_phrase_mark = 0

        # Publish a sane frame before the thread starts so a consumer that
        # polls early never has to handle None.
        spec = LOOKS[self._look]
        self._frame = ShowFrame(
            t=now,
            look=self._look, look_since=self._look_since,
            palette=self._palette,
            mover_program=spec.mover_at(0), laser_cue=spec.laser_at(0),
            mode=self._mode, laser_armed=self._laser_armed,
            grand_master=self._grand_master,
        )
        log.info("Director ready: %d Hz, phrase = %d bars, drop env %.2f/%.2f/%.2f s",
                 self._fps, self._phrase_bars, self._hit_s, self._burst_s, self._tail_s)

    # ── Consumer API ──────────────────────────────────────────────────
    def snapshot(self) -> ShowFrame:
        """The most recently published frame. Frozen — hold it as long as you
        like; the next tick builds a new one instead of mutating this.

        Staleness: this is the LAST PUBLISHED frame, not a live read of the
        Director's fields. The operator setters (set_mode, the overrides,
        set_grand_master, set_blackout, …) mutate thread-owned state; the
        change only becomes visible here once the next tick publishes — up to
        one tick period (1/fps) later. That is deliberate: consumers get a
        self-consistent frame rather than a mix of old and new fields. Callers
        that must echo an operator action back immediately (the /show/* HTTP
        replies) are accepting that one-tick lag, not reading it live.
        """
        with self._lock:
            return self._frame

    def stop(self) -> None:
        self._stopping.set()

    # ── Operator API (called from FastAPI handler threads) ────────────
    def set_mode(self, mode: str) -> bool:
        """auto/manual. MANUAL takes BOTH layers — movers AND lasers.

        Entering it with nothing pinned would otherwise mean "movers jump to
        whatever manual scene was last selected, lasers go dark", i.e. the room
        changes at the exact moment the operator asked to freeze it. So pin the
        auto choices that are already on the rig; from there every change is
        the operator's. Leaving manual hands back only what WE pinned — an
        override the operator set by hand survives, because clicking a chip has
        always meant "hold this until I clear it"."""
        if mode not in ("auto", "manual"):
            log.warning("Director: unknown mode %r", mode)
            return False
        with self._lock:
            self._mode = mode
            if mode == "manual":
                f = self._frame
                if self._mover_override is None:
                    self._mover_override = f.mover_program
                    self._mover_pin_auto = True
                if self._laser_override is None:
                    self._laser_override = f.laser_cue
                    self._laser_pin_auto = True
            else:
                if self._mover_pin_auto:
                    self._mover_override = None
                    self._mover_pin_auto = False
                if self._laser_pin_auto:
                    self._laser_override = None
                    self._laser_pin_auto = False
            pinned = (self._mover_override, self._laser_override)
        log.info("Show mode -> %s (movers %s, lasers %s)", mode,
                 pinned[0] or "auto", pinned[1] or "auto")
        return True

    def set_mover_override(self, scene: str | None) -> bool:
        if scene is None:
            with self._lock:
                self._mover_override = None
                self._mover_pin_auto = False
            log.info("Mover override -> auto")
            return True
        known = _mover_names()
        if known and scene not in known:
            log.warning("Director: unknown mover scene/program %r", scene)
            return False
        if not known:
            log.warning("Director: mover registries unavailable; accepting %r "
                        "unvalidated", scene)
        with self._lock:
            self._mover_override = scene
            self._mover_pin_auto = False      # the operator owns it now
        log.info("Mover override -> %s", scene)
        return True

    def set_laser_override(self, cue: str | None) -> bool:
        if cue is None:
            with self._lock:
                self._laser_override = None
                self._laser_pin_auto = False
            log.info("Laser override -> auto")
            return True
        known = _laser_names()
        if known and cue not in known:
            log.warning("Director: unknown laser cue %r", cue)
            return False
        if not known:
            log.warning("Director: laser registry unavailable; accepting %r "
                        "unvalidated", cue)
        with self._lock:
            self._laser_override = cue
            self._laser_pin_auto = False      # the operator owns it now
        log.info("Laser override -> %s", cue)
        return True

    def arm_lasers(self, armed: bool) -> None:
        """Operator intent only — the fixture gate still has the last word.

        Arming is REFUSED while the blackout latch is held. Behind a blackout
        the fixture gate keeps CH1 at 0, so an arm click there changes nothing
        on the wire and everything about the next RESUME: emission would start
        within one DMX frame of lifting the latch, from a click made minutes
        earlier for a different reason. Disarming is never refused."""
        with self._lock:
            if armed and self._blackout:
                log.warning("LASER ARM REFUSED: blackout latched "
                            "(resume first, then arm)")
                return
            self._laser_armed = bool(armed)
        log.warning("LASERS %s", "ARMED" if armed else "disarmed")

    def set_master(self, v: float) -> None:
        try:
            level = _clip01(float(v))
        except (TypeError, ValueError):
            log.warning("Director: bad master value %r", v)
            return
        with self._lock:
            self._grand_master = level
        log.info("Grand master -> %.2f", level)

    def panic(self) -> None:
        """Everything dark, lasers disarmed. The one button that always works."""
        with self._lock:
            self._blackout = True
            self._laser_armed = False
        log.warning("PANIC: blackout latched, lasers disarmed")

    def resume(self) -> None:
        """Lift the blackout. Lasers stay disarmed — re-arming is deliberate.

        The disarm is re-asserted here rather than merely inherited from
        panic(): the dashboard, SHOW.md and this docstring all promise RESUME
        leaves the lasers dark, and a promise that depends on nothing having
        touched the flag in between is not a promise. arm_lasers() already
        refuses while the latch is held; this is the belt to that pair of
        braces."""
        with self._lock:
            self._blackout = False
            self._laser_armed = False
        log.warning("Blackout released (lasers still disarmed)")

    def force_look(self, look: str | None) -> bool:
        if look is not None and look not in LOOKS:
            log.warning("Director: unknown look %r", look)
            return False
        with self._lock:
            self._forced_look = look
        log.info("Look pinned -> %s", look if look else "auto")
        return True

    def force_palette(self, name: str | None) -> bool:
        if name is not None and name not in palettes.PALETTES:
            log.warning("Director: unknown palette %r", name)
            return False
        with self._lock:
            self._forced_palette = name
        log.info("Palette pinned -> %s", name if name else "auto")
        return True

    def register_manual_drop(self) -> None:
        """Operator hit the drop button — same timeline as an analyzer drop, so
        one envelope still drives the whole room."""
        with self._lock:
            self._manual_drop_t = time.perf_counter()

    # ── Frame loop ────────────────────────────────────────────────────
    def _update_triggers(self, state, now: float) -> bool:
        """Advance the beat / bar / phrase / pulse / drop counters.
        Returns True when this tick crossed a phrase boundary."""
        if not self._triggers_primed:
            # Adopt whatever the analyzer already had as "seen". A drop that
            # fired before the Director existed is not ours to react to, and a
            # consumer watching drop_count must not see a phantom bump on the
            # first tick.
            self._triggers_primed = True
            self._seen_pulse_t = float(state.last_pulse_t)
            self._seen_drop_t = float(state.last_drop_t)
            self._prev_phase = float(state.beat_phase)

        # Pulse edge (beat-free fallback): timestamp comparison, not a flag.
        if state.last_pulse_t > self._seen_pulse_t:
            self._seen_pulse_t = state.last_pulse_t
            self._pulse_count += 1

        # Drop edge: analyzer drops and operator drops share one timeline.
        with self._lock:
            manual_t = self._manual_drop_t
        drop_t = max(float(state.last_drop_t), manual_t)
        if drop_t > self._seen_drop_t:
            self._seen_drop_t = drop_t
            self._last_drop_t = drop_t
            self._drop_count += 1

        # Grid beat edge, trusted only when the clock is locked — identical to
        # DMXShow._update_triggers so both layers call the same frames beats.
        self._beat_reliable = (state.grid_confidence >= GRID_TRUST
                               and state.bpm > 0)
        beat = False
        if self._beat_reliable:
            ph = state.beat_phase
            if ph + 1e-6 < self._prev_phase:      # phase wrapped -> new beat
                beat = True
            self._prev_phase = ph
        else:
            self._prev_phase = state.beat_phase

        # ── Publish the GRID, not the poll (SONGBRAIN 1.1) ────────────
        # BeatClock already knows where the next grid line is; next_beat_eta_s
        # is that knowledge in relative form and, until now, nothing but the
        # EffectRunner ever read it. Turn it into an ABSOLUTE instant so every
        # surface can subtract its own transport lead from it.
        period = 60.0 / state.bpm if state.bpm > 0.0 else 0.0
        eta = float(state.next_beat_eta_s)
        if eta >= 0.0 and period > 0.0:
            cand = now + eta
            # eta is measured on the ANALYZER's clock and read on ours, so it
            # is always STALE — never early — by the age of the frame we are
            # looking at (0..~11.6 ms of hop, plus our own poll offset). Adding
            # it to the poll time therefore places the grid line slightly LATE,
            # and does so afresh every tick. Since the error only ever has one
            # sign, the EARLIEST estimate seen for a given beat is the best
            # one: keep the minimum while the candidate still refers to the
            # same grid line, and resync whenever it moves by half a period or
            # more (the beat passed, or the clock re-anchored).
            if (self._next_beat_t <= 0.0
                    or abs(cand - self._next_beat_t) >= 0.5 * period):
                self._next_beat_t = cand
            else:
                self._next_beat_t = min(self._next_beat_t, cand)
        else:
            self._next_beat_t = 0.0
        # Trusted only where the show layer trusts the grid at all, so a lead
        # can never fire ahead of a beat the Director itself does not believe.
        self._beat_lead_ok = (self._beat_reliable and eta >= 0.0
                              and self._next_beat_t > 0.0)

        self._beat_edge = beat
        phrase_edge = False
        if beat:
            self._beat_count += 1
            # last_beat_t is the GRID instant, not this poll: the wrap is only
            # NOTICED here (analyzer hop quantization + our poll = mean +10.8,
            # max +21.6 ms after the fact — R1). beat_phase measures how far
            # past the line we already are, so back it out. Any consumer that
            # asks "how long since the beat" now gets the honest answer.
            self._last_beat_t = (now - _clip01(state.beat_phase) * period
                                 if period > 0.0 else now)
            # Bar position advances mod 4 and snaps whenever the analyzer says
            # this beat is a downbeat, so a mis-count self-heals within a bar.
            if state.beat_in_bar == 0:
                self._bar_beat = 0
            else:
                self._bar_beat = (self._bar_beat + 1) % 4
            if self._bar_beat == 0:
                self._bar_count += 1
                if (self._bar_in_phrase < 0
                        or self._bar_in_phrase + 1 >= self._phrase_bars):
                    self._bar_in_phrase = 0
                    self._phrase_count += 1
                    phrase_edge = True
                else:
                    self._bar_in_phrase += 1
        return phrase_edge

    def _phrase_pos(self, state, now: float) -> float:
        """0..1 through the current phrase. 0 until the clock has a downbeat.

        The clock only advances on TRUSTED beats, so when the grid goes away
        (a filtered riser with no percussion is the normal case, not a corner
        one) the raw position would freeze wherever it stopped — and every
        consumer written as `phrase_pos > 0.875` ("one bar out") would latch
        ON or OFF for the whole outage. Movers strobed pre-hits for a 30 s
        build that way; more often the last-bar cue simply never fired.

        So: hold the internal clock (it re-syncs on the next downbeat and the
        bar/phrase counters stay put), but publish a position that FADES to 0
        once the grid has been stale past QUANTIZE_STALE_S. A stale grid then
        reads as "start of a phrase, nothing pending", which is the honest
        answer, and every phrase gate relaxes instead of latching."""
        if self._bar_in_phrase < 0:
            return 0.0
        bar_prog = (self._bar_beat + _clip01(state.beat_phase)) / 4.0
        pos = _clip01((self._bar_in_phrase + bar_prog) / self._phrase_bars)
        if self._quantizing(now):
            return pos                       # clock is live: as measured
        if self._last_beat_t <= 0.0:
            return 0.0
        stale = now - self._last_beat_t
        fade = _clip01(1.0 - (stale - QUANTIZE_STALE_S) / max(1e-6,
                                                              QUANTIZE_STALE_S))
        return pos * fade

    def _update_energy(self, state, dt: float) -> float:
        """Macro energy from the RAW band sum: the AGC deliberately flattens
        loudness over time, which would erase exactly the arc we want."""
        raw = max(0.0, float(state.fft_magnitude))
        if not self._energy_primed:
            self._energy_ema = raw
            self._energy_primed = True
        else:
            alpha = 1.0 - math.exp(-dt / ENERGY_EMA_S)
            self._energy_ema += alpha * (raw - self._energy_ema)
        decay = ENERGY_PEAK_DECAY_PER_S ** max(0.0, dt)
        self._energy_peak = max(self._energy_peak * decay, ENERGY_PEAK_FLOOR)
        if self._energy_ema > self._energy_peak:
            self._energy_peak = self._energy_ema     # attack: jump to new peaks
        self._energy = _clip01(self._energy_ema / self._energy_peak)
        return self._energy

    def _update_loud(self, state, dt: float) -> float:
        """Raw dynamics, 0..1 — the intensity authority (SONGBRAIN 1.6).

        Same rolling-peak shape as _update_energy with ONE difference: the peak
        follows the UN-SMOOTHED magnitude, so it is a true recent maximum of
        what the room actually did rather than of a 250 ms average of it. That
        makes `loud` sit lower and move harder than `energy`, which is what a
        dimmer wants: energy answers "how big is this section", loud answers
        "how loud is it right now". Everything post-AGC (energy_mid,
        sample_smth) answers neither — R1 measured them anti-correlated with
        real loudness, so dimmers riding them dip exactly when the drop lands.
        """
        raw = max(0.0, float(state.fft_magnitude))
        decay = ENERGY_PEAK_DECAY_PER_S ** max(0.0, dt)
        self._loud_peak = max(self._loud_peak * decay, ENERGY_PEAK_FLOOR)
        if raw > self._loud_peak:
            self._loud_peak = raw          # attack: jump to new peaks
        inst = _clip01(raw / self._loud_peak)
        if not self._loud_primed:
            self._loud_ema = inst
            self._loud_primed = True
        else:
            alpha = 1.0 - math.exp(-dt / LOUD_EMA_S)
            self._loud_ema += alpha * (inst - self._loud_ema)
        self._loud = _clip01(self._loud_ema)
        return self._loud

    def _update_silence(self, state, now: float) -> bool:
        quiet = state.sample_smth < SILENCE_LEVEL
        if quiet:
            if self._quiet_since <= 0.0:
                self._quiet_since = now
        else:
            self._quiet_since = 0.0
        silent = quiet and (now - self._quiet_since) >= self._silence_s
        if not quiet:
            self._heard_music = True
        elif not self._heard_music:
            # Startup into a silent room (soundserver before the music — the
            # normal load-in order). AUTOPILOT_SILENCE_S exists to ride out a
            # gap BETWEEN sounds; there is no sound yet to ride out from, and
            # waiting it out publishes a full music look — line_wave sweeping
            # at 22-50%, ambient_lines emitting if armed — over an empty room
            # for the silence timer plus LOOK_MIN_S. Park immediately instead.
            silent = True
        if self._silent and not silent:
            # Music is back after a gap: treat it as the next song and open on
            # a new colour. This is the whole "rotate palette" idle behaviour.
            self._rotate_palette()
        self._silent = silent
        return silent

    def _drop_envelope(self, now: float) -> tuple[str, float]:
        """One envelope for the entire room, so LEDs / movers / lasers decay
        together instead of each running a private timer."""
        if self._last_drop_t <= 0.0:
            return "none", 0.0
        age = now - self._last_drop_t
        if age < 0.0:
            return "none", 0.0
        if age < self._hit_s:
            return "hit", 1.0
        if age < self._burst_s:
            f = (age - self._hit_s) / max(1e-6, self._burst_s - self._hit_s)
            return "burst", 1.0 - 0.35 * _clip01(f)
        if age < self._tail_s:
            f = (age - self._burst_s) / max(1e-6, self._tail_s - self._burst_s)
            return "tail", 0.65 * (1.0 - _clip01(f))
        return "none", 0.0

    def _desired_look(self, state, silent: bool, drop_phase: str,
                      energy: float) -> str:
        if silent:
            return "idle"
        if drop_phase in ("hit", "burst"):
            return "impact"
        if state.section == "build":
            return "lift"
        if state.section == "breakdown":
            return "deep"
        if drop_phase == "tail":
            return "afterglow"
        return "peak" if energy >= self._peak_energy else "groove"

    def _update_look(self, want: str, phrase_edge: bool, now: float) -> None:
        if self._look_since > now:
            # Clock base moved under us (a simulated timeline, a consumer
            # driving _tick directly). Re-anchor instead of holding forever.
            self._look_since = now
        with self._lock:
            forced = self._forced_look
        if forced is not None:
            self._enter_look(forced, now)
            return
        if want == self._look:
            return

        # lift / impact / deep are structural: arriving a phrase late reads as
        # the lights not listening to the song.
        immediate = LOOKS[want].immediate
        # idle is the ABSENCE of music, not a mood worth holding — the moment
        # there is something to react to, react. (Without this the room sits
        # dark for LOOK_MIN_S, or a whole phrase, after the track starts.)
        if self._look == "idle":
            immediate = True
        # Structural looks are entered because the SONG is doing something, so
        # they are LEFT the moment it stops: holding LOOK_MIN_S (plus the next
        # phrase edge — up to 23 s) on the way out is what parks the room in
        # breakdown_drift over a full-energy section, or in build_rise over an
        # ordinary groove after a build fizzles. LOOK_MIN_S is hysteresis for
        # the steady family (groove <-> peak), which is where it earns its
        # keep. STRUCT_EXIT_MIN_S is all that remains, to keep a flapping
        # section detector from ping-ponging the room.
        if (self._look in STRUCTURAL_LOOKS
                and (now - self._look_since) >= STRUCT_EXIT_MIN_S):
            immediate = True
        # The drop envelope owns the timing of its own aftermath: impact ends
        # when the burst ends, not LOOK_MIN_S later (which would make afterglow
        # unreachable, since the tail is over by then). But the burst boundary
        # is a stopwatch, not a musical event — cutting there dropped the whole
        # rig from full to ambient on an arbitrary off-beat frame. Land it on
        # the next trusted beat instead; with no trusted grid there is nothing
        # to wait for, so it stays immediate. drop_slam / drop_burst keep
        # rendering their own drop_env-driven `tail` branch until it lands.
        if self._look == "impact" and want == "afterglow":
            immediate = self._beat_edge or not self._beat_reliable
        if immediate:
            self._enter_look(want, now)
            return

        if (now - self._look_since) < self._look_min_s:
            return                       # hysteresis: the current look holds
        if self._quantizing(now) and not phrase_edge:
            return                       # wait for the phrase to wrap
        self._enter_look(want, now)

    def _quantizing(self, now: float) -> bool:
        """True while the phrase clock is live enough to schedule against."""
        return (self._beat_reliable and self._last_beat_t > 0.0
                and (now - self._last_beat_t) < QUANTIZE_STALE_S)

    def _enter_look(self, name: str, now: float) -> None:
        if name == self._look:
            return
        log.info("Look %s -> %s (energy %.2f, phrase %d)",
                 self._look, name, self._energy, self._phrase_count)
        self._look = name
        self._look_since = now
        # NOTE: the palette rotation mark is deliberately NOT reset here. It
        # used to be, "so a look never inherits a half-elapsed window" — but
        # rotation needs 4 consecutive phrases (~62 s) inside a rotating look,
        # and every drop, build and breakdown crosses this line. Re-marking on
        # each one meant the counter never reached 4: a whole set ran on the
        # palette it started with. The mark now belongs to the PALETTE (only
        # _rotate_palette moves it), so colour turns over on the phrase clock
        # regardless of how many looks the song passes through.

    def _update_palette(self) -> None:
        with self._lock:
            forced = self._forced_palette
        if forced is not None:
            self._palette = forced
            return
        every = LOOKS[self._look].palette_phrases
        if every > 0 and (self._phrase_count - self._palette_phrase_mark) >= every:
            self._rotate_palette()

    def _rotate_palette(self) -> None:
        with self._lock:
            forced = self._forced_palette
        if forced is not None:
            return
        self._palette = palettes.next_palette(self._palette)
        self._palette_phrase_mark = self._phrase_count
        log.info("Palette -> %s", self._palette)

    def _publish(self, state, now: float, energy: float, loud: float,
                 silent: bool, drop_phase: str, drop_env: float) -> None:
        spec = LOOKS[self._look]
        with self._lock:
            self._frame = ShowFrame(
                t=now,
                beat_count=self._beat_count,
                last_beat_t=self._last_beat_t,
                next_beat_t=self._next_beat_t,
                beat_lead_ok=self._beat_lead_ok,
                beat_phase=float(state.beat_phase),
                bpm=float(state.bpm),
                beat_reliable=self._beat_reliable,
                pulse_count=self._pulse_count,
                bar_count=self._bar_count,
                beat_in_bar=int(state.beat_in_bar),
                phrase_count=self._phrase_count,
                phrase_pos=self._phrase_pos(state, now),
                section=str(state.section),
                build_intensity=float(state.build_intensity),
                energy=energy,
                loud=loud,
                silent=silent,
                drop_count=self._drop_count,
                last_drop_t=self._last_drop_t,
                drop_phase=drop_phase,
                drop_env=drop_env,
                look=self._look,
                look_since=self._look_since,
                palette=self._palette,
                mover_program=spec.mover_at(self._phrase_count),
                laser_cue=spec.laser_at(self._phrase_count),
                mode=self._mode,
                mover_override=self._mover_override,
                laser_override=self._laser_override,
                laser_armed=self._laser_armed,
                grand_master=self._grand_master,
                blackout=self._blackout,
            )

    def _tick(self, state, now: float, dt: float) -> None:
        phrase_edge = self._update_triggers(state, now)
        energy = self._update_energy(state, dt)
        loud = self._update_loud(state, dt)
        silent = self._update_silence(state, now)
        drop_phase, drop_env = self._drop_envelope(now)
        want = self._desired_look(state, silent, drop_phase, energy)
        self._update_look(want, phrase_edge, now)
        self._update_palette()
        self._publish(state, now, energy, loud, silent, drop_phase, drop_env)

    def _log_tick_error(self, e: Exception) -> None:
        """Rate-limited tick-failure logging. A fault that reproduces every
        tick fires at the Director's full rate, and every traceback is the
        same one — unthrottled it buries the rest of the log (and the disk)
        within seconds. Keep the FULL traceback for the first failure, then
        again every 100th failure or once every 5 s, whichever comes first;
        in between, one counted line so the rate is still visible."""
        self._tick_err_n += 1
        now = time.perf_counter()
        if (self._tick_err_n == 1 or self._tick_err_n % 100 == 0
                or now - self._tick_err_last_log >= 5.0):
            self._tick_err_last_log = now
            log.exception("Director tick failed (#%d): %s", self._tick_err_n, e)
        else:
            log.warning("Director tick failed (#%d, traceback suppressed): %s",
                        self._tick_err_n, e)

    def run(self) -> None:
        log.info("Director thread started.")
        period = 1.0 / self._fps
        next_t = time.perf_counter()
        while not self._stopping.is_set():
            now = time.perf_counter()
            if now < next_t:
                time.sleep(max(0.0, next_t - now))
            next_t += period
            if time.perf_counter() - next_t > period * 4:
                next_t = time.perf_counter() + period

            try:
                # shared.snapshot() is inside the guard too: if it ever raises,
                # an unguarded call would kill this thread outright and every
                # consumer would silently freeze on the last published frame
                # (snapshot() never returns None, so nothing would notice).
                state = self.shared.snapshot()
                now = time.perf_counter()
                dt = min(0.5, max(1e-4, now - self._last_t))
                self._last_t = now
                self._tick(state, now, dt)
            except Exception as e:  # noqa: BLE001 - the show must not stop
                self._log_tick_error(e)
        log.info("Director thread exiting.")
