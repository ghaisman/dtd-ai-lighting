"""apc.bridge — the APC mini mk2 bridge thread (RE R6, BUSKING §1.11).

Doctrine (BUSKING §"Doctrine", RE R1-R2): the APC is an OVERRIDE SURFACE, not
a second brain. Every pad press becomes one of the same command dicts the
dashboard sends, handed to the SAME `dispatch_command`; every LED is derived
from the SAME published state the browser renders. The bridge never touches
the Director, never caches show state, and never invents a command the
operator did not press.

Structural twin of SongLockThread: daemon, Event stop, fails soft in every
direction — no rtmidi, no device, no Director, another app holding the port,
a mid-set unplug — each one degrades to "the show runs, midi_connected is
false", never to an exception on the audio path.

The four safety-shaped rules, all verified against RE:

  * **ARM is two-step IN THE BRIDGE.** Director.arm_lasers(True) arms
    INSTANTLY; the 3 s confirm window is a surface-side contract, and a
    surface that does not implement it has silently removed the safety
    interlock. Press one blinks and opens the window, press two inside it
    dispatches, expiry closes it. Disarm is always one press.
  * **PANIC has no binding at all** — not on a pad, not on a track button,
    not behind SHIFT. It lives on the dashboard/keyboard/REST rail only.
  * **Momentaries are hold-only and release on unplug.** A dropped USB cable
    mid-strobe synthesises the release for every held pad; the Director's own
    dead-man is the other half of that belt-and-braces pair.
  * **Phase-1 gating**: a pad whose endpoint does not exist is dark AND
    inert. Dark-but-live pads are how a dark stage gets surprises.
"""
from __future__ import annotations

import logging
import threading
import time
from typing import Callable, Dict, List, Optional, Tuple

from . import mapping as M
from .leds import LedSurface
from .ports import make_ports, name_matches

log = logging.getLogger(__name__)

# Defaults mirror RE's config block; cfg overrides all of them.
DEF_PORT_NAME = "APC mini mk2"
DEF_TICK_HZ = 60.0
DEF_LED_HZ = 20.0
DEF_FADER_MIN_MS = 100.0        # == the dashboard's MASTER_MIN_MS
DEF_RESCAN_S = 2.0
DEF_ARM_CONFIRM_MS = 3000.0
DEF_KEEPALIVE_HZ = 5.0          # == config.BUSK_KEEPALIVE_HZ (BUSKING §1.3)
PENDING_MS = 900.0              # == the dashboard's REJECT_MS echo window


def _cfgf(cfg, name: str, default: float) -> float:
    try:
        return float(getattr(cfg, name, default))
    except (TypeError, ValueError):
        return default


class ApcBridge:
    """The synchronous core: ticked by the thread, or by a test, or by a
    single-stepping debugger. It owns no wall-clock of its own — `clock` is
    injected, which is why every timing rule below is testable."""

    def __init__(self, port_in, port_out,
                 dispatch: Callable[[dict], object],
                 state: Callable[[], Optional[dict]],
                 cfg=None,
                 clock: Callable[[], float] = time.monotonic) -> None:
        self.i, self.o = port_in, port_out
        self.dispatch_fn = dispatch
        self.state_fn = state
        self.clock = clock
        self.cfg = cfg
        self.name = str(getattr(cfg, "APC_PORT_NAME", DEF_PORT_NAME))
        self.rescan_s = _cfgf(cfg, "APC_RESCAN_S", DEF_RESCAN_S)
        self.fader_min_ms = _cfgf(cfg, "APC_FADER_MIN_MS", DEF_FADER_MIN_MS)
        self.arm_confirm_s = _cfgf(cfg, "APC_ARM_CONFIRM_MS",
                                   DEF_ARM_CONFIRM_MS) / 1000.0
        self.keepalive_s = 1.0 / max(0.5, _cfgf(cfg, "BUSK_KEEPALIVE_HZ",
                                                DEF_KEEPALIVE_HZ))
        self.leds = LedSurface(port_out,
                              led_hz=_cfgf(cfg, "APC_LED_HZ", DEF_LED_HZ))

        self.connected = False
        self.bank = 0
        self.shift = False
        self._next_probe = 0.0
        self._held: Dict[int, M.PadSpec] = {}          # note -> spec at PRESS
        self._ka_next = 0.0             # next keepalive re-ping instant
        self._pending: Dict[str, Tuple[float, M.PadSpec]] = {}
        self._arm_until = 0.0
        self._fader_last: Dict[int, float] = {}
        self._fader_pend: Dict[int, int] = {}
        self._unbound: set = set()      # caps this server answered None for
        self.last_refusal = ""
        self.dispatched = 0

    # ── published view (folded into show_state()'s busk block) ─────────
    @property
    def midi_connected(self) -> bool:
        return bool(self.connected)

    def view(self) -> dict:
        """What the busk block wants from this surface. `midi_connected` is
        the single fact the dashboard needs to tell 'no APC' from 'APC that
        disagrees with me'."""
        return {
            "midi_connected": self.midi_connected,
            "bank": int(self.bank),
            "held": sorted(s.name for s in self._held.values()),
            "arm_pending": bool(self._arm_until),
            "shift": bool(self.shift),
        }

    # ── connection lifecycle (hot-plug; WinMM has no callbacks) ────────
    def _probe(self, now: float) -> None:
        if now < self._next_probe:
            return
        self._next_probe = now + self.rescan_s
        if self.i is None or self.o is None:
            return
        try:
            ok = self.i.open(self.name) and self.o.open(self.name)
        except Exception as e:                          # noqa: BLE001
            log.debug("APC: open failed: %s", e)
            ok = False
        if not ok:
            # Exclusive WinMM opens: another process may hold the device.
            try:
                self.i.close()
                self.o.close()
            except Exception:                           # noqa: BLE001
                pass
            return
        self.connected = True
        try:
            self.leds.on_connect()                      # session mode + repaint
        except OSError:
            self._drop(now)
            return
        log.info("APC mini mk2 connected (%r).", self.name)

    def _drop(self, now: float) -> None:
        """Unplug / dead handle. Releases every held momentary through the
        normal command path FIRST — the rig must not keep strobing because a
        cable moved."""
        had_held = bool(self._held)
        self._release_all_held()
        if had_held:
            # Belt and braces over the per-pad releases: ask the Director to
            # drop everything THIS surface holds, in case a press landed whose
            # release the dead port swallowed. Older servers answer None and
            # the per-pad releases above already did the work.
            self._dispatch({"type": "release_momentaries", "mine": True,
                            "why": "apc disconnected"})
        self._arm_until = 0.0
        self.connected = False
        self.shift = False
        for p in (self.i, self.o):
            try:
                if p is not None:
                    p.close()
            except Exception:                           # noqa: BLE001
                pass
        self.leds.invalidate()
        self._fader_pend.clear()
        self._next_probe = now + self.rescan_s
        log.warning("APC mini mk2 disconnected.")

    def _vanished(self) -> bool:
        """RE: detect unplug via BOTH a send OSError and the port vanishing
        from the enumeration (WinMM reports each on its own schedule)."""
        try:
            names = self.i.ports() if self.i is not None else []
        except Exception:                               # noqa: BLE001
            return True
        return not any(name_matches(n, self.name) for n in names)

    # ── the 60 Hz tick ────────────────────────────────────────────────
    def tick(self) -> None:
        now = self.clock()
        if not self.connected:
            self._probe(now)
            if not self.connected:
                return
        try:
            for msg in self.i.drain():                  # drain ALL, per tick
                self._on_midi(list(msg), now)
            self._expire(now)
            self._keepalive(now)
            self._flush_faders(now)
            if self.leds.due(now):
                if self._vanished():
                    raise OSError("port vanished")
                self.render()
                self.leds.mark_rendered(now)
        except OSError:
            self._drop(now)
        except Exception as e:                          # noqa: BLE001
            log.debug("APC tick error: %s", e)

    # ── inbound ───────────────────────────────────────────────────────
    def _on_midi(self, m: List[int], now: float) -> None:
        if not m:
            return
        if m[0] == 0xF0:                    # SysEx (0x61 fader dump etc.)
            return
        if len(m) < 3:
            return
        status, d1, d2 = m[0] & 0xF0, m[1], m[2]
        if status == 0xB0:
            if d1 in M.FADER_CC:
                self._fader(d1, d2, now)
            return
        # RE addendum: the device sends REAL Note Off (0x80). mido/rtmidi may
        # normalise either way, so BOTH 0x80 and note-on-velocity-0 release.
        down = (status == 0x90 and d2 > 0)
        up = (status == 0x80) or (status == 0x90 and d2 == 0)
        if d1 == M.SHIFT_NOTE:
            self.shift = bool(down)
            return
        if down:
            self._press(d1, now)
        elif up:
            self._release(d1, now)

    def _press(self, note: int, now: float) -> None:
        if M.is_scene(note):
            self._set_bank(note - M.SCENE_LO)
            return
        if M.is_track(note):
            self._track(note, now)
            return
        if not M.is_pad(note):
            return
        spec = M.pad_spec(note, self.bank)
        caps = self._caps()
        if not M.available(spec, caps):
            return                                      # phase-1 gate: inert
        if spec.kind == "momentary":
            if not self._held:
                # First hold down: the re-ping cadence starts one interval
                # from NOW (the press below IS this instant's ping).
                self._ka_next = now + self.keepalive_s
            self._held[note] = spec
        else:
            self._pending[spec.name] = (now + PENDING_MS / 1000.0, spec)
        for c in spec.commands(True, shift=self.shift):
            if spec.kind == "momentary":
                c["press"] = True       # the EDGE: keepalives say False
            self._dispatch(c, cap=spec.cap)

    def _release(self, note: int, now: float) -> None:
        # The spec captured at PRESS is what releases: a bank switch mid-hold
        # must not release some other row's momentary.
        spec = self._held.pop(note, None)
        if spec is None:
            return
        for c in spec.commands(False, shift=self.shift):
            self._dispatch(c, cap=spec.cap)

    def _release_all_held(self) -> None:
        for note in sorted(self._held):
            spec = self._held[note]
            for c in spec.commands(False):
                self._dispatch(c)
        self._held.clear()

    def _set_bank(self, bank: int) -> None:
        if not (0 <= bank < M.N_BANKS):
            return
        self.bank = bank
        # Repaint on the next tick: a bank is a whole new 8x8 of meanings, and
        # a stale grid in the dark is a pressed pad the operator did not mean.
        self.leds.force_next()

    # ── track row ─────────────────────────────────────────────────────
    def _track(self, note: int, now: float) -> None:
        spec = M.track_spec(note)
        if spec is None:
            return
        view = self._view()
        caps = self._caps(view)
        if not M.available(spec, caps):
            return
        act = spec.action
        if act == "page":
            step = -1 if self.shift else 1
            self._set_bank((self.bank + step) % M.N_BANKS)
            return
        if act == "arm":
            self._arm_press(view, now)
            return
        if act == "mode":
            cur = str(view.get("mode", "auto")).lower()
            self._dispatch({"type": "set_dmx_mode",
                            "mode": "auto" if cur == "manual" else "manual"},
                           cap=spec.cap)
            return
        if act == "tap":
            self._dispatch({"type": "tap_beat"}, cap=spec.cap)
            return
        if act == "src":
            srcs = [str(s) for s in (view.get("audio_sources") or ()) if s]
            if not srcs:
                return
            cur = str(view.get("audio_source", ""))
            nxt = srcs[(srcs.index(cur) + 1) % len(srcs)] if cur in srcs \
                else srcs[0]
            self._dispatch({"type": "set_audio_source", "source": nxt},
                           cap=spec.cap)
            return
        if act == "triangle":
            self._dispatch({"type": "set_triangle",
                            "enabled": not bool(view.get("triangle_on", True))},
                           cap=spec.cap)
            return
        if act == "resume":
            self._dispatch({"type": "resume"}, cap=spec.cap)
            return
        if act == "relock":
            self._dispatch({"type": "relock"}, cap=spec.cap)

    def _arm_press(self, view: "M.StateView", now: float) -> None:
        """ARM two-step, in-bridge (RE R4). Never bind arm to a single press:
        the Director arms the moment it is asked."""
        if bool(view.get("laser_armed", False)):
            self._arm_until = 0.0
            self._dispatch({"type": "arm_lasers", "armed": False})
            return
        if self._arm_until and now < self._arm_until:
            self._arm_until = 0.0
            # The server may still refuse (blackout, panic). The refusal
            # rides the dispatch reply; the bridge does NOT pretend.
            self._dispatch({"type": "arm_lasers", "armed": True})
            return
        self._arm_until = now + self.arm_confirm_s
        self.leds.force_next()

    # ── faders: throttle + idle flush ─────────────────────────────────
    def _fader(self, cc: int, val: int, now: float) -> None:
        spec = M.FADERS.get(cc)
        if spec is None or not M.available(spec, self._caps()):
            return
        self._fader_pend[cc] = int(val)
        if (now - self._fader_last.get(cc, -1e9)) * 1000.0 >= self.fader_min_ms:
            self._emit_fader(cc, now)

    def _flush_faders(self, now: float) -> None:
        """MIDI has no release event: the last value of a drag would sit in
        the throttle forever. Every tick, anything still pending whose window
        has passed goes out."""
        for cc in sorted(self._fader_pend):
            if (now - self._fader_last.get(cc, -1e9)) * 1000.0 \
                    >= self.fader_min_ms:
                self._emit_fader(cc, now)

    def _emit_fader(self, cc: int, now: float) -> None:
        val = self._fader_pend.pop(cc, None)
        if val is None:
            return
        spec = M.FADERS.get(cc)
        if spec is None:
            return
        self._fader_last[cc] = now
        for c in spec.command(round(float(val) / 127.0, 4)):
            self._dispatch(c, cap=spec.cap)

    # ── momentary keepalive (BUSKING §1.3) ────────────────────────────
    def _keepalive(self, now: float) -> None:
        """Re-ping every held momentary at BUSK_KEEPALIVE_HZ. The keepalive
        is the MECHANISM, not an optimisation: the Director's dead-man
        (BUSK_DEADMAN_MS) releases any hold whose pings stop, so a bridge
        that never re-pinged had every hardware hold released 500 ms into
        the press while the pad LED kept promising it was live. `press` is
        False on the wire so a ping that races the dead-man re-establishes
        the carrier without re-firing the press-edge actions (BIG DROP,
        the gasp arm)."""
        if not self._held or now < self._ka_next:
            return
        self._ka_next = now + self.keepalive_s
        for note in sorted(self._held):
            spec = self._held[note]
            for c in spec.commands(True):
                # v4.3: the JAM map's tap/hold pads ride the same keepalive
                # grammar — an unmarked ping would read as a fresh press
                # after a dead-man race and manufacture a phantom tap.
                if c.get("type") in ("momentary", "jam", "jam_fixture"):
                    c["press"] = False
                    self._dispatch(c, cap=spec.cap)

    # ── housekeeping ──────────────────────────────────────────────────
    def _expire(self, now: float) -> None:
        if self._arm_until and now >= self._arm_until:
            self._arm_until = 0.0                       # window closed: dark
            self.leds.force_next()
        for name in [n for n, (exp, _s) in self._pending.items()
                     if now >= exp]:
            self._pending.pop(name, None)

    def _dispatch(self, cmd: dict, cap: str = "") -> None:
        self.dispatched += 1
        try:
            reply = self.dispatch_fn(cmd)
        except Exception as e:                          # noqa: BLE001
            log.debug("APC dispatch %r failed: %s", cmd.get("type"), e)
            return
        if reply is None and cap:
            # dispatch_command's documented contract: None = "this server is
            # older than your pad map". Retire the capability so the pad goes
            # dark and inert instead of dispatching into a void again.
            if cap not in self._unbound:
                self._unbound.add(cap)
                self.leds.force_next()
                log.info("APC: %r unimplemented here; %s pads go dark.",
                         cmd.get("type"), cap)
            return
        if isinstance(reply, dict) and reply.get("ok") is False:
            # A refusal (blackout gate, unknown name, uncalibrated zone) is
            # the SERVER's verdict and the surface simply reports it: state
            # keeps telling the LEDs the truth on the next render.
            self.last_refusal = str(reply.get("error", "") or cmd.get("type"))
            log.info("APC: %s refused (%s)", cmd.get("type"),
                     self.last_refusal)

    def _view(self) -> "M.StateView":
        try:
            raw = self.state_fn()
        except Exception as e:                          # noqa: BLE001
            log.debug("APC state error: %s", e)
            raw = None
        return M.StateView(raw)

    def _caps(self, view: "M.StateView" = None) -> frozenset:
        caps = (view or self._view()).caps()
        return caps - self._unbound if self._unbound else caps

    # ── outbound: LEDs from published state ONLY ──────────────────────
    def render(self) -> None:
        view = self._view()
        caps = self._caps(view)          # minus anything this server retired
        if not view.present:
            # No Director: dark grid, dark buttons. A lit pad over a dead show
            # is a lie the operator will act on.
            self.leds.all_dark(range(M.PAD_LO, M.PAD_HI + 1))
            for n in range(M.TRACK_LO, M.TRACK_HI + 1):
                self.leds.button(n, M.SINGLE_OFF)
            for n in range(M.SCENE_LO, M.SCENE_HI + 1):
                self.leds.button(n, M.SINGLE_OFF)
            return
        self._reconcile(view)
        held = [s.name for s in self._held.values()]
        pend = list(self._pending)
        for row in range(8):
            for col in range(8):
                spec = M.PADS[self.bank][row][col]
                st = M.pad_led_state(spec, view, caps, held=held, pending=pend)
                self.leds.pad_state(M.pad_note(row, col), st,
                                    M.pad_color(spec, row))
        self._render_tracks(view, caps)
        for b in range(M.N_BANKS):
            self.leds.button(M.SCENE_LO + b,
                             M.SINGLE_ON if b == self.bank else M.SINGLE_OFF)

    def _render_tracks(self, view: "M.StateView", caps: frozenset) -> None:
        for i, spec in enumerate(M.TRACKS):
            note = M.TRACK_LO + i
            if not M.available(spec, caps):
                self.leds.button(note, M.SINGLE_OFF)
                continue
            act, val = spec.action, M.SINGLE_OFF
            if act == "mode":
                val = (M.SINGLE_ON
                       if str(view.get("mode", "")).lower() == "manual"
                       else M.SINGLE_OFF)
            elif act == "arm":
                # blink = the confirm window is open (press again to arm);
                # solid = armed. Two visually distinct states, deliberately.
                if self._arm_until:
                    val = M.SINGLE_BLINK
                elif bool(view.get("laser_armed", False)):
                    val = M.SINGLE_ON
            elif act == "tap":
                val = (M.SINGLE_ON if bool(view.get("beat_reliable", False))
                       else M.SINGLE_OFF)
            elif act == "src":
                val = M.SINGLE_ON
            elif act == "triangle":
                val = (M.SINGLE_ON if bool(view.get("triangle_on", False))
                       else M.SINGLE_OFF)
            elif act == "resume":
                # A blackout is an invitation to press RESUME.
                val = (M.SINGLE_BLINK if bool(view.get("blackout", False))
                       else M.SINGLE_OFF)
            elif act == "relock":
                val = (M.SINGLE_ON
                       if str(view.get("lock_state", "")) == "LOCKED"
                       else M.SINGLE_OFF)
            elif act == "page":
                val = M.SINGLE_ON
            self.leds.button(note, val)

    def _reconcile(self, view: "M.StateView") -> None:
        """Echo reconciliation, exactly the dashboard's rule: a pending pad
        stops blinking the moment the published state carries its name."""
        for name, (_exp, spec) in list(self._pending.items()):
            hit = False
            for field_pair in (spec.latch, spec.active):
                if field_pair is None:
                    continue
                field, value = field_pair
                if view.get(field, "__missing__") == value:
                    hit = True
                    break
            if hit or name in view.names("latched") or \
                    name in view.names("active"):
                self._pending.pop(name, None)


class ApcBridgeThread(threading.Thread):
    """The thread Team A constructs from make_app's lifespan:

        ApcBridgeThread(dispatch=dispatch_command, state=show_state, cfg=cfg)

    Both callables are duck-typed: `dispatch(dict) -> None|reply`, and
    `state() -> dict|None`. Neither is MIDI-aware, and this thread is the only
    thing in the process that knows a MIDI surface exists.
    """

    def __init__(self, dispatch: Callable[[dict], object] = None,
                 state: Callable[[], Optional[dict]] = None,
                 cfg=None, port_in=None, port_out=None,
                 clock: Callable[[], float] = time.monotonic) -> None:
        super().__init__(daemon=True, name="ApcBridge")
        self._stopping = threading.Event()
        self.cfg = cfg
        self.enabled = bool(getattr(cfg, "APC_ENABLED", True))
        self._tick_s = 1.0 / max(1.0, _cfgf(cfg, "APC_TICK_HZ", DEF_TICK_HZ))
        self._clock = clock
        self.bridge: Optional[ApcBridge] = None
        if not self.enabled:
            log.info("APC bridge disabled (APC_ENABLED=False).")
            return
        if port_in is None or port_out is None:
            port_in, port_out = make_ports()
        if port_in is None or port_out is None:
            log.info("APC bridge: python-rtmidi unavailable; no MIDI surface.")
            return
        self.bridge = ApcBridge(port_in, port_out,
                                dispatch or (lambda _c: None),
                                state or (lambda: None),
                                cfg=cfg, clock=clock)

    # -- Director/dashboard-facing --
    @property
    def midi_connected(self) -> bool:
        return bool(self.bridge is not None and self.bridge.midi_connected)

    def view(self) -> dict:
        if self.bridge is None:
            return {"midi_connected": False, "bank": 0, "held": [],
                    "arm_pending": False, "shift": False}
        return self.bridge.view()

    def stop(self) -> None:
        self._stopping.set()

    def run(self) -> None:
        if self.bridge is None:
            return
        log.info("APC bridge thread up (%.0f Hz).", 1.0 / self._tick_s)
        while not self._stopping.is_set():
            t0 = self._clock()
            try:
                self.bridge.tick()
            except Exception as e:                      # noqa: BLE001
                # A bridge that raises must never take the show with it.
                log.debug("APC bridge tick raised: %s", e)
            dt = self._tick_s - (self._clock() - t0)
            if dt > 0:
                self._stopping.wait(dt)
        # Leave the rig in a defined state: release anything still held.
        try:
            self.bridge._release_all_held()
            if self.bridge.connected:
                self.bridge.leds.all_dark(range(M.PAD_LO, M.PAD_HI + 1))
        except Exception:                               # noqa: BLE001
            pass
        log.info("APC bridge thread down.")
