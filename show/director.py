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
# Energy macro shaping. The peak decays slowly (~20 s at 100 Hz) so a quiet
# passage does not instantly re-normalize itself back up to "peak".
ENERGY_EMA_S = 0.25
ENERGY_PEAK_DECAY = 0.9995
ENERGY_PEAK_FLOOR = 1e-3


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
        Look("peak", "Peak", ("center_bloom", "line_wave"), ("beat_step",),
             mover_phrases=2),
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
    last_beat_t: float = 0.0
    beat_phase: float = 0.0     # pass-through
    bpm: float = 0.0
    beat_reliable: bool = False  # grid_confidence >= 0.4 and bpm > 0
    pulse_count: int = 0        # ++ on each PulseFollower pulse (beat-free)
    # ── phrase clock ──
    bar_count: int = 0          # ++ every 4 trusted beats (beat_in_bar==0 sync)
    beat_in_bar: int = 0        # pass-through
    phrase_count: int = 0       # ++ every PHRASE_BARS bars
    phrase_pos: float = 0.0     # 0..1 position within current phrase
    # ── structure / energy ──
    section: str = "steady"     # pass-through
    build_intensity: float = 0.0  # pass-through
    energy: float = 0.0         # 0..1 macro from RAW magnitude (not post-AGC)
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

        # ── Director state (thread-owned; only the run loop touches it) ──
        now = time.perf_counter()
        self._last_t = now
        self._prev_phase = 0.0
        self._triggers_primed = False
        self._seen_pulse_t = 0.0
        self._seen_drop_t = 0.0
        self._beat_count = 0
        self._last_beat_t = 0.0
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
        self._quiet_since = 0.0
        self._silent = False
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
        like; the next tick builds a new one instead of mutating this."""
        with self._lock:
            return self._frame

    def stop(self) -> None:
        self._stopping.set()

    # ── Operator API (called from FastAPI handler threads) ────────────
    def set_mode(self, mode: str) -> bool:
        if mode not in ("auto", "manual"):
            log.warning("Director: unknown mode %r", mode)
            return False
        with self._lock:
            self._mode = mode
        log.info("Show mode -> %s", mode)
        return True

    def set_mover_override(self, scene: str | None) -> bool:
        if scene is None:
            with self._lock:
                self._mover_override = None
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
        log.info("Mover override -> %s", scene)
        return True

    def set_laser_override(self, cue: str | None) -> bool:
        if cue is None:
            with self._lock:
                self._laser_override = None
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
        log.info("Laser override -> %s", cue)
        return True

    def arm_lasers(self, armed: bool) -> None:
        with self._lock:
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
        """Lift the blackout. Lasers stay disarmed — re-arming is deliberate."""
        with self._lock:
            self._blackout = False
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

        phrase_edge = False
        if beat:
            self._beat_count += 1
            self._last_beat_t = now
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

    def _phrase_pos(self, state) -> float:
        """0..1 through the current phrase. 0 until the clock has a downbeat."""
        if self._bar_in_phrase < 0:
            return 0.0
        bar_prog = (self._bar_beat + _clip01(state.beat_phase)) / 4.0
        return _clip01((self._bar_in_phrase + bar_prog) / self._phrase_bars)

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
        self._energy_peak = max(self._energy_peak * ENERGY_PEAK_DECAY,
                                ENERGY_PEAK_FLOOR)
        if self._energy_ema > self._energy_peak:
            self._energy_peak = self._energy_ema     # attack: jump to new peaks
        self._energy = _clip01(self._energy_ema / self._energy_peak)
        return self._energy

    def _update_silence(self, state, now: float) -> bool:
        quiet = state.sample_smth < SILENCE_LEVEL
        if quiet:
            if self._quiet_since <= 0.0:
                self._quiet_since = now
        else:
            self._quiet_since = 0.0
        silent = quiet and (now - self._quiet_since) >= self._silence_s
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
        # The drop envelope owns the timing of its own aftermath: impact ends
        # when the burst ends, not LOOK_MIN_S later (which would make afterglow
        # unreachable, since the tail is over by then).
        if self._look == "impact" and want == "afterglow":
            immediate = True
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
        # Rotations are measured from the moment the look started, so a look
        # never inherits a half-elapsed rotation window from the previous one.
        self._palette_phrase_mark = self._phrase_count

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

    def _publish(self, state, now: float, energy: float, silent: bool,
                 drop_phase: str, drop_env: float) -> None:
        spec = LOOKS[self._look]
        with self._lock:
            self._frame = ShowFrame(
                t=now,
                beat_count=self._beat_count,
                last_beat_t=self._last_beat_t,
                beat_phase=float(state.beat_phase),
                bpm=float(state.bpm),
                beat_reliable=self._beat_reliable,
                pulse_count=self._pulse_count,
                bar_count=self._bar_count,
                beat_in_bar=int(state.beat_in_bar),
                phrase_count=self._phrase_count,
                phrase_pos=self._phrase_pos(state),
                section=str(state.section),
                build_intensity=float(state.build_intensity),
                energy=energy,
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
        silent = self._update_silence(state, now)
        drop_phase, drop_env = self._drop_envelope(now)
        want = self._desired_look(state, silent, drop_phase, energy)
        self._update_look(want, phrase_edge, now)
        self._update_palette()
        self._publish(state, now, energy, silent, drop_phase, drop_env)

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
                log.exception("Director tick failed: %s", e)
        log.info("Director thread exiting.")
