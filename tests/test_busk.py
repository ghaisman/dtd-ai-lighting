"""
tests/test_busk.py — the busking layer's flight test (BUSKING.md §4).

Plain stdlib script, no pytest, same house harness as test_show_sim.py: one
PASS/FAIL line per assertion group, non-zero exit on any FAIL.

    .venv\\Scripts\\python.exe tests\\test_busk.py

What it defends, in the order BUSKING.md ranks it:

  1. The published CONTRACT — the busk ShowFrame fields exist and their
     frozen defaults are still the wave-1 show, so every consumer that
     builds a frame by hand keeps rendering exactly what it rendered
     before anyone touched a pad.
  2. ONE AUTHORITY — dispatch_command answers every command shape the APC
     bridge's frozen map can emit, and the REST adapters are thin shells
     over the same function. A command the server does not know returns
     None (the surface renders that pad dark) rather than silently doing
     nothing.
  3. The DEAD-MAN — a momentary that stops being re-pinged is released by
     the server, and a surface that disconnects releases what it held.
     This is the whole safety argument for exposing a strobe to a pad, so
     it is tested from both ends: expiry and disconnect.
  4. The GASP is beat-quantized, one press = one gasp, and it is refused
     while wled_builtin owns the ceiling (the R4 gate: panic cannot black
     that mode out, so a room-wide dark gesture would leave the biggest
     surface dancing).
  5. DIM COMPOSITION — per-surface dims are multiplicative under the grand
     master and panic still wins; the dark carriers ride room_dim, the one
     scalar every surface already obeys.
  6. DROP SEQUENCES map to the CHOREOGRAPHY §8.3 arcs, fire outside an
     envelope and SWITCH inside one, and pads 7-8 stay refused.
  7. The BUSK BLOCK is identical whichever surface moved: a WS message, a
     REST call and an injected APC bridge dispatch produce byte-identical
     published state (RE risk 5: split brain).
  8. STROBE-CLASS METERING — a held strobe spends the same room budget auto
     does, and the surfaces' own _strobe_grant stops at the same place.

Everything runs against the REAL Director (_tick with an injected clock) and
the REAL make_app closures (dispatch_command / show_state / the REST
endpoints, reached through app.state and app.routes). Nothing opens a
socket, nothing needs a rig, nothing needs an APC.
"""
from __future__ import annotations

import asyncio
import dataclasses
import logging
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import config as cfg                                              # noqa: E402
from effects.base import AudioState                               # noqa: E402
from show.director import (DIM_SURFACES, MOMENTARY_NAMES,         # noqa: E402
                           MOMENT_BARS, POSE_NAMES, Director,
                           ShowFrame)

BPM = 124.0
BEAT_S = 60.0 / BPM
SUBSTEPS = 12
DT = BEAT_S / SUBSTEPS


# ══════════════════════════════════════════════════════════════════════
# Harness (house style — the same Group as tests/test_show_sim.py)
# ══════════════════════════════════════════════════════════════════════
class Group:
    def __init__(self, num: int, title: str) -> None:
        self.num, self.title = num, title
        self.fails: list = []
        self.checks = 0

    def check(self, cond, msg: str) -> bool:
        self.checks += 1
        if not cond:
            self.fails.append(msg)
            return False
        return True

    def report(self, note: str = "") -> bool:
        tag = "PASS" if not self.fails else "FAIL"
        extra = (" - " + note) if note else ""
        print("%s  group %d: %s (%d checks)%s"
              % (tag, self.num, self.title, self.checks, extra))
        for msg in self.fails[:6]:
            print("        %s" % msg)
        if len(self.fails) > 6:
            print("        ... and %d more" % (len(self.fails) - 6))
        return not self.fails


class ErrorSink(logging.Handler):
    def __init__(self) -> None:
        super().__init__(logging.ERROR)
        self.records: list = []

    def emit(self, record) -> None:
        self.records.append(record)

    def drain(self) -> list:
        out = [("%s: %s" % (r.name, r.getMessage()))[:160] for r in self.records]
        self.records = []
        return out


SINK = ErrorSink()
logging.getLogger().addHandler(SINK)
logging.getLogger("director").setLevel(logging.CRITICAL)
logging.getLogger("soundserver").setLevel(logging.CRITICAL)


class StubShared:
    """SharedState's read side, which is all the Director uses."""

    def __init__(self) -> None:
        self.state = AudioState()

    def snapshot(self) -> AudioState:
        return self.state


class StubRunner:
    """EffectRunner's dashboard-facing surface."""

    def __init__(self, name: str = "show") -> None:
        self.name = name
        self.drops = 0
        self.tri_on = True
        self.tri_dim = 1.0

    def current_name(self):
        return self.name

    def set_effect(self, n):
        self.name = str(n)
        return True

    def trigger_drop(self):
        self.drops += 1

    def toggle_mode(self):
        return self.name

    def triangle_enabled(self):
        return self.tri_on

    def set_triangle_enabled(self, on):
        self.tri_on = bool(on)
        return self.tri_on

    def triangle_dim(self):
        return self.tri_dim

    def set_triangle_dim(self, v):
        self.tri_dim = float(v)
        return self.tri_dim


class StubAnalyzer:
    def __init__(self) -> None:
        self.drops = 0
        self.taps = 0
        self.pads = []

    def register_manual_drop(self):
        self.drops += 1

    def register_tap(self):
        self.taps += 1

    def register_pad(self, i):
        self.pads.append(i)


class StubCapture:
    source = "system"

    def set_source(self, s):
        if s not in ("system", "mic"):
            return False
        StubCapture.source = s
        return True


class StubWled:
    def __init__(self) -> None:
        self.gain = (1.0, False)

    def reachable(self):
        return True

    def set_output_gain(self, master, blackout=False):
        self.gain = (float(master), bool(blackout))


def audio(now: float, t0: float, *, bpm: float = BPM, level: float = 130.0,
          mag: float = 700.0, grid: float = 0.9,
          drop_t: float = 0.0) -> AudioState:
    t = max(0.0, now - t0)
    beats = t * bpm / 60.0
    phase = beats % 1.0
    return AudioState(
        sample_raw=level, sample_smth=level, fft_magnitude=mag,
        beat_phase=phase, bpm=bpm, grid_confidence=grid,
        next_beat_eta_s=(1.0 - phase) * 60.0 / bpm,
        beat_in_bar=int(beats) % 4, section="steady", last_drop_t=drop_t,
        energy_low=0.6 * level, energy_mid=0.5 * level,
        energy_high=0.4 * level)


def make_rig(effect: str = "show"):
    """A Director + the real make_app closures over stub surfaces."""
    import soundserver as ss
    shared = StubShared()
    director = Director(shared)
    runner, analyzer = StubRunner(effect), StubAnalyzer()
    wled = StubWled()
    app = ss.make_app(shared, runner, wled, analyzer, StubCapture(),
                      None, None, director, None)
    return {"ss": ss, "shared": shared, "director": director,
            "runner": runner, "analyzer": analyzer, "wled": wled, "app": app,
            "dispatch": app.state.dispatch_command,
            "show_state": app.state.show_state,
            "busk_block": app.state.busk_block,
            "bridge_state": app.state.bridge_state}


def drive(rig, t0: float, seconds: float, *, drop_t: float = 0.0,
          start: float | None = None, on_tick=None) -> float:
    """Step the REAL _tick over an injected clock. Returns the last `now`."""
    d, shared = rig["director"], rig["shared"]
    now = t0 if start is None else start
    end = (t0 if start is None else start) + seconds
    while now < end:
        shared.state = audio(now, t0, drop_t=drop_t)
        d._tick(shared.state, now, DT)
        if on_tick is not None:
            on_tick(now)
        now += DT
    return now


def rest_call(app, path: str, *args):
    """Invoke a REST endpoint's real coroutine (no socket, no TestClient)."""
    for route in app.routes:
        if getattr(route, "path", None) == path:
            return asyncio.run(route.endpoint(*args))
    raise AssertionError("no route %r" % path)


# ══════════════════════════════════════════════════════════════════════
# 1 — the published contract
# ══════════════════════════════════════════════════════════════════════
BUSK_FIELD_DEFAULTS = {
    "led_override": None, "pose": "", "busk_hold": (), "dim_movers": 1.0,
    "dim_lasers": 1.0, "dim_ceiling": 1.0, "strobe_rate": 1.0,
    "motion_scale": 1.0,
    # v4.3 JAM layer (BUSKING §5): frozen defaults = the layer inert
    "busk_flash": (), "busk_flash_white": False, "busk_flash_t": 0.0,
    "busk_solo": (), "jam_echo": False,
}


def group_1_contract(g: Group) -> None:
    names = {f.name: f for f in dataclasses.fields(ShowFrame)}
    for key, want in BUSK_FIELD_DEFAULTS.items():
        if not g.check(key in names, "ShowFrame is missing the busk field %r "
                                     "(BUSKING §1) - the layer is not built"
                       % key):
            continue
        got = names[key].default
        g.check(got == want, "ShowFrame.%s default is %r, the frozen default "
                             "is %r" % (key, got, want))
    f = ShowFrame()
    g.check(f.room_dim == 1.0 and f.grand_master == 1.0,
            "a default ShowFrame is no longer inert")
    # the frozen vocabulary (RF's 8x8 map may gain entries, never move)
    for name in ("strobe", "blinder", "gasp", "blackout", "sweep_l",
                 "sweep_r", "canopy", "apron"):
        g.check(name in MOMENTARY_NAMES,
                "momentary carrier %r is missing (BUSKING §1.3)" % name)
    for name in ("wall", "fan", "fan_tight", "cross", "crown", "focus", "sky",
                 "apron"):
        g.check(name in POSE_NAMES, "pose %r is missing (BUSKING §1.7)" % name)
    for name in ("room_wave", "unison_hit", "spotlight", "call_response",
                 "heartbeat", "laser_statement", "beam_whip", "triple_pop",
                 "scissor_arm", "sheet_drop", "pillars", "laser_dark"):
        g.check(name in MOMENT_BARS,
                "moment %r is missing from the vocabulary (BUSKING §1.6)"
                % name)
    g.check(tuple(DIM_SURFACES) == ("movers", "lasers", "ceiling"),
            "dim surfaces are %r, the contract's are movers/lasers/ceiling"
            % (DIM_SURFACES,))
    # config block
    for key, want in (("BUSK_DEADMAN_MS", 500), ("BUSK_KEEPALIVE_HZ", 5.0),
                      ("BUSK_SPEED_MIN", 0.25), ("BUSK_SPEED_MAX", 2.0)):
        g.check(getattr(cfg, key, None) == want,
                "config.%s is %r, the contract says %r"
                % (key, getattr(cfg, key, None), want))
    g.check(dict(getattr(cfg, "BUSK_DROP_SEQ_ARCS", {})) ==
            {2: "chase", 3: "strobe", 4: "canopy", 5: "wub"},
            "BUSK_DROP_SEQ_ARCS moved: the 8x8 map is FROZEN (RE risk)")


# ══════════════════════════════════════════════════════════════════════
# 2 — one authority path
# ══════════════════════════════════════════════════════════════════════
def group_2_authority(g: Group) -> None:
    rig = make_rig()
    dispatch, app = rig["dispatch"], rig["app"]

    # Every command shape the FROZEN APC map can emit must be understood.
    try:
        from apc import mapping as M
        cmds = []
        for bank in range(M.N_BANKS):
            for row in range(8):
                for spec in M.PADS[bank][row]:
                    cmds.extend(spec.commands(True))
                    cmds.extend(spec.commands(False))
                    if spec.shift_cmd:
                        cmds.append(dict(spec.shift_cmd))
        for spec in M.FADERS.values():
            cmds.extend(spec.command(0.5))
        unknown = sorted({c.get("type") for c in cmds
                          if dispatch(dict(c)) is None})
        g.check(not unknown, "dispatch_command does not know the APC map's "
                             "commands %r - those pads dispatch into a void"
                % unknown)
    except ImportError:
        g.check(False, "apc.mapping missing: cannot verify the pad map's "
                       "commands round-trip through dispatch_command")

    # ... and the WS vocabulary the dashboard has always sent.
    for cmd in ({"type": "set_effect", "name": "show"}, {"type": "tap_beat"},
                {"type": "pad", "id": 1}, {"type": "manual_drop"},
                {"type": "set_dmx_mode", "mode": "auto"},
                {"type": "set_mover_override", "scene": "auto"},
                {"type": "set_laser_override", "cue": "auto"},
                {"type": "arm_lasers", "armed": False},
                {"type": "set_master", "v": 1.0}, {"type": "resume"},
                {"type": "force_look", "look": "auto"},
                {"type": "force_palette", "name": "auto"},
                {"type": "toggle_mode"}, {"type": "set_triangle_dim", "v": 1.0},
                {"type": "bigdrop"}):
        g.check(dispatch(dict(cmd)) is not None,
                "dispatch_command lost the v3 WS command %r" % cmd["type"])
    g.check(dispatch({"type": "not_a_command"}) is None,
            "an unknown command must return None (the surface renders that "
            "pad dark), not a fake ok")

    # REST adapters are shells over the same function: the state a REST call
    # leaves behind is the state the WS command leaves behind.
    r = rest_call(app, "/show/pose/{name}", "cross")
    g.check(r.get("ok") and rig["busk_block"]()["active"]["pose"] == "cross",
            "REST /show/pose did not route through dispatch_command: %r" % r)
    dispatch({"type": "set_pose", "pose": "auto"})
    g.check(rig["busk_block"]()["active"]["pose"] == "",
            "WS set_pose auto did not clear the pose the REST call pinned")
    r = rest_call(app, "/show/dim/{surface}/{v}", "movers", "0.25")
    g.check(r.get("ok") and rig["director"].busk_state()["dim"]["movers"]
            == 0.25, "REST /show/dim did not land: %r" % r)
    r = rest_call(app, "/show/speed/{v}", "9")
    g.check(r.get("ok") and rig["director"].busk_state()["speed"] == 2.0,
            "REST /show/speed did not clamp to the documented band: %r" % r)
    r = rest_call(app, "/show/strobe_rate/{v}", "0.5")
    g.check(r.get("ok") and rig["director"].busk_state()["strobe_rate"] == 0.5,
            "REST /show/strobe_rate did not land: %r" % r)
    r = rest_call(app, "/show/led/{program}", "embers")
    g.check(r.get("ok") and r["show"]["led_program"] == "embers"
            and r["show"]["led_override"] == "embers",
            "REST /show/led did not pin the ceiling live: %r"
            % (r.get("show", {}).get("led_program"),))
    r = rest_call(app, "/show/led/{program}", "not_a_program")
    g.check(not r.get("ok"), "an unknown LED program must be refused, not "
                             "latched (a typo may not blank the ceiling)")
    r = rest_call(app, "/show/moment/{name}", "nope")
    g.check(not r.get("ok"), "an unknown moment must be refused")
    # every /show/* reply still carries the live resulting state
    for path, args in (("/show/pose/{name}", ("wall",)),
                       ("/show/flash/{name}/{state}", ("strobe", "1")),
                       ("/show/drop/{seq}", ("7",)),
                       ("/show/dim/{surface}/{v}", ("lasers", "1"))):
        r = rest_call(app, path, *args)
        g.check(isinstance(r, dict) and "show" in r and isinstance(r["show"],
                                                                   dict),
                "%s reply lost the live show block (the WS-down fallback "
                "path reads it)" % path)
    rig["director"].release_momentaries(None, why="test")

    # PANIC: dashboard/keyboard/REST only. Never the APC (BUSKING §3).
    g.check(dispatch({"type": "panic"}, source="apc").get("ok") is False,
            "PANIC was accepted from the APC surface")
    g.check(rig["director"].snapshot_live().blackout is False,
            "the refused APC panic still latched the blackout")
    g.check(rest_call(app, "/show/panic").get("ok") is True,
            "PANIC from the REST rail must always work")


# ══════════════════════════════════════════════════════════════════════
# 3 — the dead-man and the disconnect release
# ══════════════════════════════════════════════════════════════════════
def group_3_deadman(g: Group) -> None:
    rig = make_rig()
    d, dispatch = rig["director"], rig["dispatch"]
    t0 = 1000.0
    dead_s = cfg.BUSK_DEADMAN_MS / 1000.0

    d.momentary("strobe", True, now=t0, source="ws:1")
    g.check(d.held_momentaries() == ["strobe"],
            "a pressed momentary is not held: %r" % d.held_momentaries())
    # keepalives at the documented 5 Hz hold it indefinitely
    now = t0
    for _ in range(10):
        now += 1.0 / cfg.BUSK_KEEPALIVE_HZ
        d.momentary("strobe", True, now=now, source="ws:1")
        d._update_busk(now, DT)
    g.check(d.held_momentaries() == ["strobe"],
            "a keepalive-pinged momentary was released early (the pad was "
            "still down)")
    # ... and the moment they stop, the server releases it
    d._update_busk(now + dead_s * 0.9, DT)
    g.check(d.held_momentaries() == ["strobe"],
            "released BEFORE the dead-man window expired (%.0f ms)"
            % (dead_s * 1000.0))
    d._update_busk(now + dead_s * 1.2, DT)
    g.check(d.held_momentaries() == [],
            "DEAD-MAN FAILED: a momentary survived %.0f ms without a "
            "keepalive - a lost release can leave a strobe on the rig"
            % (dead_s * 1000.0))

    # the frame stops publishing it too (the pad LED is state, not memory)
    rig["shared"].state = audio(t0, t0)
    d._tick(rig["shared"].state, now + dead_s * 1.3, DT)
    g.check(d.snapshot().busk_hold == (),
            "the published busk_hold still carries a dead-manned momentary")

    # blackout-hold: dark while held, restored the instant it expires
    d.momentary("blackout", True, now=now, source="ws:1")
    d._update_busk(now, DT)
    d._tick(rig["shared"].state, now, DT)
    g.check(d.snapshot().grand_master == 0.0 and d.snapshot().room_dim == 0.0,
            "BLACKOUT-hold did not dark the room through room_dim (%.2f)"
            % d.snapshot().grand_master)
    g.check(d.snapshot().blackout is False,
            "BLACKOUT-hold latched the PANIC flag - a momentary must never "
            "become the panic latch")
    d.momentary("blackout", False, now=now)
    d._tick(rig["shared"].state, now + DT, DT)
    g.check(d.snapshot().grand_master == 1.0,
            "the room stayed dark after BLACKOUT-hold was released")

    # disconnect: what THAT surface held goes, what another holds stays
    d.momentary("strobe", True, now=now, source="ws:7")
    d.momentary("canopy", True, now=now, source="apc")
    released = d.release_momentaries("ws:7", why="ws disconnect")
    g.check(released == ["strobe"] and d.held_momentaries() == ["canopy"],
            "a WS disconnect released the wrong set (%r left %r)"
            % (released, d.held_momentaries()))
    g.check(sorted(d.release_momentaries(None, why="all")) == ["canopy"],
            "the unconditional release did not clear everything")

    # the WS close path is wired to exactly that call
    src = "ws:%d" % id(g)
    dispatch({"type": "momentary", "name": "strobe", "on": True}, source=src)
    g.check(d.held_momentaries() == ["strobe"],
            "a WS-sourced momentary did not reach the Director")
    dispatch({"type": "release_momentaries", "source": src}, source=src)
    g.check(d.held_momentaries() == [],
            "the WS-close release command did not release this connection's "
            "holds")

    # hold-only: there is no command that latches one
    r = dispatch({"type": "momentary", "name": "strobe"})
    g.check(r is not None and d.held_momentaries() == [],
            "a momentary without on=True was treated as a press")
    # unknown carriers are refused, never held
    g.check(dispatch({"type": "momentary", "name": "nuke",
                      "on": True}).get("ok") is False
            and d.held_momentaries() == [],
            "an unknown momentary name was accepted")
    # APRON refuses while the zone is uncalibrated (CHOREOGRAPHY 8.6)
    if not getattr(cfg, "MH_APRON_AVAILABLE", False):
        r = dispatch({"type": "momentary", "name": "apron", "on": True})
        g.check(r.get("ok") is False and d.held_momentaries() == [],
                "APRON-hold was accepted with the zone uncalibrated")
        g.check(d.set_pose("apron") is False,
                "the APRON pose was accepted with the zone uncalibrated")


# ══════════════════════════════════════════════════════════════════════
# 4 — GASP-safe: beat-quantized, one press one gasp, gated on wled_builtin
# ══════════════════════════════════════════════════════════════════════
def group_4_gasp(g: Group) -> None:
    rig = make_rig()
    d = rig["director"]
    t0 = 2000.0
    drive(rig, t0, 4.0)                      # warm the grid up

    # press mid-beat: it must WAIT for the boundary
    fired = []
    press_at = [None]
    state = {"pressed": False}

    def on_tick(now):
        f = d.snapshot()
        if f.moment == "gasp" and (not fired or fired[-1][0] != f.moment_t0):
            fired.append((f.moment_t0, now))

    now = t0 + 4.0
    end = now + 3.0
    while now < end:
        rig["shared"].state = audio(now, t0)
        if not state["pressed"] and now - t0 > 5.13:
            # deliberately off the grid: between two beats
            ph = ((now - t0) / BEAT_S) % 1.0
            if 0.25 < ph < 0.75:
                d.momentary("gasp", True, now=now, source="ws:1")
                press_at[0] = now
                state["pressed"] = True
        elif state["pressed"]:
            d.momentary("gasp", True, now=now, source="ws:1")   # keepalive
        d._tick(rig["shared"].state, now, DT)
        on_tick(now)
        now += DT

    g.check(len(fired) >= 1, "the GASP never fired (%d presses)" % 1)
    if fired:
        t_fire, seen = fired[0], None
        beat_off = abs(((t_fire[0] - t0) / BEAT_S) % 1.0)
        beat_off = min(beat_off, 1.0 - beat_off)
        g.check(beat_off <= 0.12,
                "the GASP landed %.2f beats off the grid - a dark beat "
                "between beats reads as a fault, not a gesture" % beat_off)
        g.check(t_fire[0] >= press_at[0] - 1e-9,
                "the GASP fired BEFORE the press")
        g.check(t_fire[1] - press_at[0] <= BEAT_S * 1.5,
                "the GASP waited %.2f s for its boundary (max one beat)"
                % (t_fire[1] - press_at[0]))
    g.check(len(fired) == 1,
            "ONE press produced %d gasps - a leant-on pad must never "
            "machine-gun the room" % len(fired))

    # the dark is exactly one beat, and it rides room_dim so every surface
    # obeys it (the moment vocabulary carries the same word for the ones
    # that render their own dark)
    dark = []
    now2 = now
    d.momentary("gasp", False, now=now2)
    d.momentary("gasp", True, now=now2 + 2.0, source="ws:1")
    now2 += 2.0
    end2 = now2 + 2.0 * BEAT_S
    while now2 < end2:
        rig["shared"].state = audio(now2, t0)
        d._tick(rig["shared"].state, now2, DT)
        f = d.snapshot()
        dark.append((now2, f.grand_master == 0.0, f.moment))
        now2 += DT
    on = [t for t, isdark, _m in dark if isdark]
    if on:
        span = on[-1] - on[0] + DT
        g.check(abs(span - BEAT_S) <= 2.5 * DT,
                "the GASP darkened the room for %.3f s, one beat is %.3f s"
                % (span, BEAT_S))
        g.check(any(m == "gasp" for _t, _d, m in dark),
                "the GASP did not publish the room's own `gasp` moment - the "
                "surfaces' existing dark renderer never sees it")
    else:
        g.check(False, "the second GASP never darkened the room")

    # the R4 gate: no room-wide dark while WLED's own engine owns the ceiling
    rig2 = make_rig()
    d2 = rig2["director"]
    d2.set_active_effect("wled_builtin")
    r = rig2["dispatch"]({"type": "momentary", "name": "gasp", "on": True})
    g.check(r.get("ok") is False and d2.held_momentaries() == [],
            "the GASP was accepted while wled_builtin owns the ceiling: "
            "panic cannot black that mode out, so the biggest surface would "
            "keep dancing through the room's dark beat")


# ══════════════════════════════════════════════════════════════════════
# 5 — dim composition (multiplicative; panic wins)
# ══════════════════════════════════════════════════════════════════════
def group_5_dims(g: Group) -> None:
    import soundserver as ss
    rig = make_rig()
    d, dispatch = rig["director"], rig["dispatch"]
    t0 = time.perf_counter() - 1.3        # holds expire on the real clock

    dispatch({"type": "set_master", "v": 0.5})
    dispatch({"type": "set_dim", "surface": "ceiling", "v": 0.4})
    dispatch({"type": "set_dim", "surface": "movers", "v": 0.25})
    dispatch({"type": "set_dim", "surface": "lasers", "v": 0.0})
    drive(rig, t0, 0.2)
    f = d.snapshot()
    g.check(f.dim_ceiling == 0.4 and f.dim_movers == 0.25
            and f.dim_lasers == 0.0,
            "the per-surface dims are not published: %r"
            % ((f.dim_movers, f.dim_lasers, f.dim_ceiling),))
    g.check(f.grand_master == 0.5,
            "a per-surface dim moved the grand master (%.2f) - dims are "
            "multiplicative UNDER it, not a second master" % f.grand_master)
    g.check(dispatch({"type": "set_dim", "surface": "nope",
                      "v": 0.5}).get("ok") is False,
            "an unknown dim surface was accepted")

    # the ceiling dim is folded into the SAME gain gate the master uses
    class _FakeRunner:
        def __init__(self):
            self.wled = StubWled()
            self._triangle = None
    fake = _FakeRunner()
    ss.EffectRunner._apply_output_gain(fake, 0.5, False, 0.4)
    g.check(abs(fake.wled.gain[0] - 0.2) < 1e-6,
            "the ceiling gain is %.3f, master 0.5 x dim 0.4 = 0.20 "
            "(multiplicative, BUSKING §1.8)" % fake.wled.gain[0])
    ss.EffectRunner._apply_output_gain(fake, 0.5, True, 0.4)
    g.check(fake.wled.gain[1] is True,
            "the panic latch stopped being passed to the ceiling gate")
    ss.EffectRunner._apply_output_gain(fake, 1.0, False, float("nan"))
    g.check(fake.wled.gain[0] == 1.0,
            "a NaN dim darkened the room instead of falling back to unity")

    # panic wins outright, over every busk level
    dispatch({"type": "momentary", "name": "blackout", "on": True})
    dispatch({"type": "panic"})
    drive(rig, t0, 0.2, start=t0 + 1.0)
    f = d.snapshot()
    g.check(f.blackout is True and f.grand_master == 0.0,
            "PANIC did not win over the busk layer")
    d.release_momentaries(None, why="test")
    dispatch({"type": "resume"})
    drive(rig, t0, 0.2, start=t0 + 2.0)
    g.check(d.snapshot().blackout is False
            and d.snapshot().laser_armed is False,
            "RESUME's contract changed (it must never re-arm)")

    # speed / strobe_rate bands
    dispatch({"type": "set_speed", "v": 0.01})
    dispatch({"type": "set_strobe_rate", "v": 5.0})
    drive(rig, t0, 0.2, start=t0 + 3.0)
    f = d.snapshot()
    g.check(f.motion_scale == cfg.BUSK_SPEED_MIN,
            "speed clamped to %r, the band floor is %r"
            % (f.motion_scale, cfg.BUSK_SPEED_MIN))
    g.check(f.strobe_rate == cfg.BUSK_STROBE_RATE_MAX,
            "strobe_rate clamped to %r, the ceiling is %r"
            % (f.strobe_rate, cfg.BUSK_STROBE_RATE_MAX))


# ══════════════════════════════════════════════════════════════════════
# 6 — drop sequences -> the CHOREOGRAPHY §8.3 arcs
# ══════════════════════════════════════════════════════════════════════
def group_6_drops(g: Group) -> None:
    for seq, want in sorted(cfg.BUSK_DROP_SEQ_ARCS.items()):
        rig = make_rig()
        d = rig["director"]
        t0 = 4000.0 + seq
        drive(rig, t0, 2.0)
        r = rig["dispatch"]({"type": "drop", "seq": seq})
        g.check(r.get("ok") and r.get("action") == "fire",
                "drop seq %d outside an envelope should FIRE: %r" % (seq, r))
        g.check(rig["analyzer"].drops == 1 and rig["runner"].drops == 1,
                "drop seq %d did not fire the analyzer/LED overlay with the "
                "Director (the ceiling would argue with the movers about "
                "when the drop was)" % seq)
        drive(rig, t0, 1.0, start=t0 + 2.0)
        f = d.snapshot()
        g.check(f.drop_arc == want,
                "drop seq %d ran arc %r, BUSK_DROP_SEQ_ARCS says %r"
                % (seq, f.drop_arc, want))
        g.check(f.drop_phase != "none" and f.drop_block >= 0,
                "drop seq %d did not open an envelope with a block clock"
                % seq)

    # seq 1 = the default arc path: an arc from the profile's own cycle
    rig = make_rig()
    d = rig["director"]
    t0 = 4100.0
    drive(rig, t0, 2.0)
    r = rig["dispatch"]({"type": "drop", "seq": 1})
    drive(rig, t0, 1.0, start=t0 + 2.0)
    g.check(r.get("ok") and r.get("action") == "fire", "drop seq 1: %r" % r)
    g.check(d.snapshot().drop_arc != "",
            "drop seq 1 must ride the default arc path, got no arc")

    # 6 = the BIG DROP alias, with its own debounce
    rig = make_rig()
    d = rig["director"]
    t0 = 4200.0
    drive(rig, t0, 2.0)
    r = rig["dispatch"]({"type": "drop", "seq": 6})
    g.check(r.get("ok") and r.get("action") in ("fire", "extend"),
            "drop seq 6 is the BIG DROP alias: %r" % r)
    r2 = rig["dispatch"]({"type": "drop", "seq": 6})
    g.check(r2.get("ok") is False,
            "the BIG DROP debounce is gone on the alias path: %r" % r2)

    # the r1 DROP pad is the BIG DROP under the hold grammar: it fires once
    # on the press, takes the whole room with it, and can never latch
    rig = make_rig()
    d = rig["director"]
    t0 = 4250.0
    drive(rig, t0, 2.0)
    r = rig["dispatch"]({"type": "momentary", "name": "drop", "on": True},
                        source="ws:1")
    g.check(r.get("ok"), "the r1 DROP momentary was refused: %r" % r)
    g.check(rig["analyzer"].drops == 1 and rig["runner"].drops == 1,
            "the r1 DROP pad did not take the LED overlay with it")
    rig["dispatch"]({"type": "momentary", "name": "drop", "on": False},
                    source="ws:1")
    g.check(d.held_momentaries() == [],
            "the DROP pad latched after release")

    # 7-8 stay dark until authored — refused, and nothing fires
    rig = make_rig()
    drive(rig, 4300.0, 1.0)
    for seq in (7, 8):
        r = rig["dispatch"]({"type": "drop", "seq": seq})
        g.check(r.get("ok") is False and r.get("action") == "dark",
                "drop seq %d must be refused until authored: %r" % (seq, r))
    g.check(rig["analyzer"].drops == 0 and rig["runner"].drops == 0,
            "an unauthored drop pad still fired the room")

    # during a live envelope a sequence SWITCHES the arc at the next block
    rig = make_rig()
    d = rig["director"]
    t0 = 4400.0
    drive(rig, t0, 2.0)
    rig["dispatch"]({"type": "drop", "seq": 2})
    now = drive(rig, t0, 6.0, start=t0 + 2.0)
    before = d.snapshot()
    if before.drop_phase in ("sustain", "burst", "hit", "tail"):
        r = rig["dispatch"]({"type": "drop", "seq": 4})
        drive(rig, t0, 0.5, start=now)
        after = d.snapshot()
        g.check(r.get("action") == "switch",
                "a sequence fired during an envelope must SWITCH: %r" % r)
        g.check(after.drop_arc == cfg.BUSK_DROP_SEQ_ARCS[4],
                "the SWITCH did not change the arc (%r -> %r)"
                % (before.drop_arc, after.drop_arc))
        g.check(rig["analyzer"].drops == 1,
                "a SWITCH re-fired the drop overlay (it is an arc change, "
                "not a second drop)")
    else:
        g.check(False, "the seq-2 envelope ended before the SWITCH test "
                       "(phase %r)" % before.drop_phase)

    # /show/drop/{n} is the same command
    rig = make_rig()
    drive(rig, 4500.0, 1.0)
    r = rest_call(rig["app"], "/show/drop/{seq}", "3")
    g.check(r.get("ok") and r.get("seq") == 3 and r.get("action") == "fire",
            "REST /show/drop/3 did not route through dispatch_command: %r" % r)
    g.check(rig["busk_block"]()["drop_seq"] == 3,
            "the busk block did not record the sequence the pad fired")


# ══════════════════════════════════════════════════════════════════════
# 7 — the busk block is identical whichever surface moved
# ══════════════════════════════════════════════════════════════════════
def _norm_block(b: dict) -> dict:
    out = dict(b)
    out.pop("midi_connected", None)     # surface-local, not show state
    out.pop("bank", None)
    out.pop("arm_pending", None)
    return out


def group_7_block(g: Group) -> None:
    # the same three commands from three surfaces -> the same published block
    blocks = []
    for source, how in (("ws:1", "ws"), ("rest", "rest"), ("apc", "apc")):
        rig = make_rig()
        d, app = rig["director"], rig["app"]
        t0 = time.perf_counter() - 1.3
        drive(rig, t0, 1.0)
        if how == "rest":
            rest_call(app, "/show/mover/{scene}", "line_wave")
            rest_call(app, "/show/pose/{name}", "crown")
            rest_call(app, "/show/dim/{surface}/{v}", "lasers", "0.5")
            rest_call(app, "/show/flash/{name}/{state}", "strobe", "1")
        else:
            disp = rig["dispatch"]
            disp({"type": "set_mover_override", "scene": "line_wave"},
                 source=source)
            disp({"type": "set_pose", "pose": "crown"}, source=source)
            disp({"type": "set_dim", "surface": "lasers", "v": 0.5},
                 source=source)
            disp({"type": "momentary", "name": "strobe", "on": True},
                 source=source)
        drive(rig, t0, 0.2, start=t0 + 1.0)
        blocks.append((how, _norm_block(rig["busk_block"]())))
    base = blocks[0][1]
    for how, b in blocks[1:]:
        g.check(b == base, "the %s surface published a DIFFERENT busk block "
                           "than the ws one (split brain, RE risk 5):\n"
                           "        ws:   %r\n        %s: %r"
                % (how, base, how, b))
    g.check(base["held"] == ["strobe"] and base["active"]["pose"] == "crown"
            and base["active"]["mover"] == "line_wave"
            and base["dim"]["lasers"] == 0.5,
            "the busk block does not reflect the commands: %r" % base)
    g.check(sorted(base["latched"]) == ["crown", "line_wave"],
            "latched carries %r; it must carry the pinned NAMES both "
            "surfaces match their pads against" % (base["latched"],))

    # an injected bridge's view folds in (bank + midi_connected), and the
    # bridge reads the state through the same getter the browser does.
    rig = make_rig()
    drive(rig, 5100.0, 0.5)

    class FakeBridge:
        def view(self):
            return {"midi_connected": True, "bank": 3, "held": ["canopy"],
                    "arm_pending": True, "shift": False}
    rig["app"].state.apc_bridge[0] = FakeBridge()
    b = rig["busk_block"]()
    g.check(b["midi_connected"] is True and b["bank"] == 3,
            "the busk block does not carry the APC surface's own truth: %r"
            % b)
    g.check("canopy" in b["held"],
            "a pad the bridge reports held is missing from the published "
            "held set")

    class DeadBridge:
        def view(self):
            raise OSError("unplugged")
    rig["app"].state.apc_bridge[0] = DeadBridge()
    b = rig["busk_block"]()
    g.check(b.get("midi_connected") is False,
            "a raising bridge must degrade to midi_connected False, not "
            "take the page down")

    # the bridge's own state getter sees the block and the registries its
    # capability gating needs (RE phase-1: unknown endpoint = dark pad)
    st = rig["bridge_state"]()
    g.check(isinstance(st, dict) and "show" in st,
            "bridge_state() must publish the show block the bridge reads")
    show = st["show"]
    for key in ("busk", "poses", "momentaries", "moments", "drop_seqs",
                "led_programs", "apron_available", "audio_sources", "dims",
                "strobe_rate", "speed", "pose_active", "led_active",
                "led_override", "pose_override", "palette_override"):
        g.check(key in show, "bridge_state()'s show block is missing %r - the "
                             "APC would render that row dark" % key)
    try:
        from apc.mapping import StateView
        view = StateView(st)
        caps = view.caps()
        for cap in ("flash", "pose", "moment", "drop_seq", "dim",
                    "strobe_rate", "speed", "led", "mover", "laser",
                    "palette", "bigdrop", "src"):
            g.check(cap in caps, "the APC's capability probe does not see %r "
                                 "in the published state (that row stays "
                                 "dark and inert)" % cap)
    except ImportError:
        pass


# ══════════════════════════════════════════════════════════════════════
# 8 — strobe-class momentaries spend the same budget auto does
# ══════════════════════════════════════════════════════════════════════
def group_8_strobe_budget(g: Group) -> None:
    rig = make_rig()
    d = rig["director"]
    t0 = 6000.0
    # a locked song is what makes the budget exist at all (unlocked
    # publishes -1 and the surfaces' local meters apply, v2 exactly)
    d._strobe_song = "busk-song"
    d._strobe_used = 0.0

    class _Model:
        song_id = "busk-song"
        budgets = {"strobe_budget_s": 6.0}
    d._model = _Model()
    d._tl_conf = 0.9
    d._tl_period = BEAT_S

    # The metering method is exercised directly: a full _tick would re-poll
    # the (absent) SongLock and drop the locked model this budget belongs to.
    # This is the SHIPPED billing code, not a copy of it.
    state = audio(t0, t0)
    d._update_strobe_budget(state, t0, DT, "none")
    left0 = d._strobe_left
    g.check(left0 > 0.0, "no room strobe budget to meter (%r)" % left0)

    now = t0 + DT
    end = now + 1.0
    while now < end:
        d.momentary("strobe", True, now=now, source="ws:1")
        d._update_strobe_budget(state, now, DT, "none")
        now += DT
    spent = left0 - d._strobe_left
    g.check(0.7 <= spent <= 1.3,
            "a held STROBE spent %.2f s of the room budget over 1.0 s of "
            "wall time - strobe-class momentaries meter exactly like auto"
            % spent)
    d.momentary("strobe", False, now=now)
    left2 = d._strobe_left
    for _ in range(25):
        d._update_strobe_budget(state, now, DT, "none")
        now += DT
    g.check(abs(d._strobe_left - left2) < 0.05,
            "the budget kept draining after the STROBE was released (%.2f -> "
            "%.2f)" % (left2, d._strobe_left))

    # BLINDER is strobe-class too (all-surface white at master)
    before = d._strobe_left
    end2 = now + 0.5
    while now < end2:
        d.momentary("blinder", True, now=now, source="ws:1")
        d._update_strobe_budget(state, now, DT, "none")
        now += DT
    g.check(before - d._strobe_left > 0.3,
            "BLINDER did not spend the strobe budget (BUSKING §3: "
            "strobe-class momentaries meter through the same path)")
    # a carrier that is NOT strobe-class must not bill anything
    d.release_momentaries(None, why="test")
    before2 = d._strobe_left
    end3 = now + 0.5
    while now < end3:
        d.momentary("canopy", True, now=now, source="ws:1")
        d._update_strobe_budget(state, now, DT, "none")
        now += DT
    g.check(abs(before2 - d._strobe_left) < 0.05,
            "a non-strobe carrier (CANOPY) spent strobe budget")
    d.release_momentaries(None, why="test")

    # and the surfaces' own gate refuses at zero, which is what actually
    # stops the fixtures (the Director only publishes the number)
    try:
        from dmx.mover_programs import MOVER_PROGRAMS, _Frame
        prog = MOVER_PROGRAMS["drop_slam"]()
        prog._knobs = dict(prog._knobs)
        f_ok = _Frame(strobe_left=5.0, bar_count=1, song_id="busk-song")
        f_dead = _Frame(strobe_left=0.0, bar_count=99, song_id="busk-song")

        class _Ctx:
            now = 0.0
            dt = 0.02
        g.check(prog._strobe_grant(_Ctx(), f_ok, 0.4) > 0.0,
                "_strobe_grant refused a rate with budget left")
        g.check(prog._strobe_grant(_Ctx(), f_dead, 0.4) == 0.0,
                "_strobe_grant did not refuse with the room budget spent - a "
                "held busk strobe would outlive the budget it spends")
    except Exception as e:                                    # noqa: BLE001
        g.check(False, "could not exercise the surfaces' _strobe_grant: %r" % e)


# ══════════════════════════════════════════════════════════════════════
# 9 — the WS loop: drain-ALL per tick, and release on close
# ══════════════════════════════════════════════════════════════════════
class FakeWS:
    """A WebSocket the real ws_stream coroutine can talk to. `queued` is
    what a two-handed pad roll leaves in the socket buffer; the connection
    dies after `frames` status frames so the coroutine returns."""

    def __init__(self, queued, frames: int = 3) -> None:
        self.queued = list(queued)
        self.frames = frames
        self.sent = 0
        self.marks: list = []
        self.closed = False

    async def accept(self):
        return None

    async def send_text(self, text: str):
        from fastapi import WebSocketDisconnect
        self.sent += 1
        if self.sent > self.frames:
            raise WebSocketDisconnect(1000)

    async def receive_text(self):
        if self.queued:
            return self.queued.pop(0)
        await asyncio.sleep(3600)          # nothing pending: wait_for cancels

    async def close(self):
        self.closed = True


def group_9_ws(g: Group) -> None:
    rig = make_rig()
    app, analyzer, d = rig["app"], rig["analyzer"], rig["director"]
    ws_route = None
    for route in app.routes:
        if getattr(route, "path", None) == "/ws":
            ws_route = route
    if not g.check(ws_route is not None, "no /ws route to test"):
        return

    import json as _json
    burst = [_json.dumps({"type": "pad", "id": i}) for i in range(8)]
    burst.append(_json.dumps({"type": "momentary", "name": "strobe",
                              "on": True}))
    fake = FakeWS(burst, frames=2)

    async def _run():
        marks = []
        orig = fake.send_text

        async def send(text):
            marks.append(len(analyzer.pads))
            await orig(text)
        fake.send_text = send
        await ws_route.endpoint(fake)
        return marks

    marks = asyncio.run(_run())
    g.check(len(analyzer.pads) == 8,
            "the WS loop delivered %d of an 8-command burst"
            % len(analyzer.pads))
    g.check(len(marks) >= 2 and marks[1] == 8,
            "WS MULTI-DRAIN FAILED: after the first frame only %r of 8 "
            "commands had landed - a pad roll queues ~33 ms per press and "
            "reads as a broken surface (BUSKING §1.1)"
            % (marks[1] if len(marks) > 1 else marks))
    g.check(d.held_momentaries() == [],
            "a momentary held over a WS that closed was NOT released - the "
            "exact stuck-strobe failure the layer exists to prevent")
    # ... and the socket was not left carrying a fake-live UI
    g.check(fake.sent >= 1, "the WS loop never published a status frame")


# ══════════════════════════════════════════════════════════════════════
# 10 — press vs keepalive: the dead-man race must not re-fire press edges
# ══════════════════════════════════════════════════════════════════════
def group_10_press_semantics(g: Group) -> None:
    """v4 review closure: `press` disambiguates the operator's press EDGE
    from the 5 Hz keepalive. A keepalive that races the dead-man (the hold
    was popped while the finger never left the pad) re-establishes the
    carrier — but NEVER re-fires the press-edge actions (BIG DROP, the
    gasp arm). Unmarked commands (legacy clients) keep the old
    fresh-is-a-press behaviour. Also: the frame publishes moment_until,
    the Director's own moment clock, which the surfaces now honour over
    their private bpm-derived tables."""
    rig = make_rig()
    d = rig["director"]
    t0 = 7000.0

    # a marked PRESS arms the gasp edge
    d.momentary("gasp", True, now=t0, source="ws:1", press=True)
    g.check(d._busk_gasp_arm == t0, "a marked press did not arm the gasp")
    d.momentary("gasp", False, now=t0)
    g.check(d._busk_gasp_arm == 0.0, "release did not disarm the gasp")

    # a KEEPALIVE landing after the dead-man popped the hold: the carrier
    # comes back, the edge does not
    d.momentary("gasp", True, now=t0 + 1.0, source="ws:1", press=False)
    g.check(d.held_momentaries() == ["gasp"],
            "a keepalive did not re-establish the dead-manned carrier")
    g.check(d._busk_gasp_arm == 0.0,
            "A KEEPALIVE ARMED THE GASP - the dead-man race re-fires the "
            "press edge (a second room-dark the operator never asked for)")
    d.momentary("gasp", False, now=t0 + 1.0)

    # unmarked (legacy client): fresh is still a press, as it always was
    d.momentary("gasp", True, now=t0 + 2.0, source="ws:1")
    g.check(d._busk_gasp_arm == t0 + 2.0,
            "an unmarked legacy press lost its edge action")
    d.momentary("gasp", False, now=t0 + 2.0)

    # DROP: the whole scenario against the real dead-man, counting the
    # actual big_drop invocations
    rig2 = make_rig()
    d2 = rig2["director"]
    drive(rig2, t0, 2.0)
    calls = []
    orig_bigdrop = d2.big_drop

    def spy_bigdrop(now=None):
        calls.append(now)
        return orig_bigdrop(now)
    d2.big_drop = spy_bigdrop
    now1 = t0 + 2.0                       # the drive's own clock domain
    r = d2.momentary("drop", True, now=now1, source="ws:1", press=True)
    g.check(r.get("ok") and len(calls) == 1,
            "the marked DROP press did not fire BIG DROP exactly once: %r"
            % (calls,))
    # no keepalives arrive: the dead-man pops the hold
    d2._update_busk(now1 + 0.6, DT)
    g.check(d2.held_momentaries() == [],
            "the dead-man did not pop the unpinged DROP hold")
    # the next keepalive (pad still physically down, PAST the 2 s BIG DROP
    # debounce — a press here genuinely would fire) must not re-fire
    r = d2.momentary("drop", True, now=now1 + 2.5, source="ws:1",
                     press=False)
    g.check(r.get("ok") and d2.held_momentaries() == ["drop"],
            "the keepalive did not re-establish the DROP hold")
    g.check(len(calls) == 1,
            "A KEEPALIVE RE-FIRED BIG DROP (%d calls) - +16 bars and an "
            "escalation step from a ping the operator never meant as a "
            "press" % len(calls))
    d2.big_drop = orig_bigdrop
    d2.momentary("drop", False, now=now1 + 2.6)

    # the REST twin carries the flag too (?press=0 = keepalive)
    rig3 = make_rig()
    r = rest_call(rig3["app"], "/show/flash/{name}/{state}", "gasp", "1", "0")
    g.check(r.get("ok") and rig3["director"].held_momentaries() == ["gasp"]
            and rig3["director"]._busk_gasp_arm == 0.0,
            "REST ?press=0 did not reach the Director as a keepalive: %r" % r)
    rig3["director"].release_momentaries(None, why="test")

    # the frame publishes the Director's own moment clock
    rig4 = make_rig()
    d4 = rig4["director"]
    drive(rig4, 7200.0, 2.0)
    rig4["dispatch"]({"type": "moment", "name": "room_wave"})
    drive(rig4, 7200.0, 1.0, start=7202.0)
    f = d4.snapshot()
    g.check(f.moment == "room_wave" and f.moment_until > f.moment_t0 > 0.0,
            "the frame does not publish moment_until (the duration "
            "authority the mover surface honours): %r"
            % ((f.moment, f.moment_t0, f.moment_until),))


# ══════════════════════════════════════════════════════════════════════
# 11 — JAM per-fixture pads: tap quantization + solo-hold (BUSKING §5)
# ══════════════════════════════════════════════════════════════════════
def drive_bpm(rig, t0: float, seconds: float, bpm: float,
              start: float | None = None) -> float:
    d, shared = rig["director"], rig["shared"]
    now = t0 if start is None else start
    end = now + seconds
    step = (60.0 / bpm) / SUBSTEPS
    while now < end:
        shared.state = audio(now, t0, bpm=bpm)
        d._tick(shared.state, now, step)
        now += step
    return now


def group_11_fixture(g: Group) -> None:
    for bpm in (124.0, 174.0):
        rig = make_rig()
        d = rig["director"]
        t0 = 8000.0
        now = drive_bpm(rig, t0, 4.0, bpm)
        six = (60.0 / bpm) / 4.0
        # TAP: press + release inside JAM_HOLD_MS = a quantized flash
        press_t = now + 0.6 * six          # deliberately OFF the 16th grid
        r = d.jam_fixture("booth3", True, now=press_t, source="ws:1",
                          press=True)
        g.check(r.get("ok"), "fixture press refused at %.0f BPM: %r"
                % (bpm, r))
        r = d.jam_fixture("booth3", False, now=press_t + 0.05)
        g.check(r.get("ok") and r.get("tapped") is True,
                "a %.0f ms release did not read as a TAP" % 50.0)
        qt = float(r.get("quantized_t", 0.0))
        # ±half a director frame of the nearest 16th (§5.2)
        offs = abs((qt - d._last_beat_t) / six
                   - round((qt - d._last_beat_t) / six)) * six
        g.check(offs <= DT / 2.0 + 1e-6,
                "tap quantization %.1f ms off the 16th grid at %.0f BPM"
                % (offs * 1000.0, bpm))
        g.check(abs(qt - press_t) <= six / 2.0 + 1e-6,
                "quantized to a NON-nearest 16th (%.1f ms away) at %.0f BPM"
                % (abs(qt - press_t) * 1000.0, bpm))
        # the flash window publishes THAT head, through the frame
        seen = []
        now2 = press_t + 0.06
        step = (60.0 / bpm) / SUBSTEPS
        while now2 < press_t + 1.0:
            rig["shared"].state = audio(now2, t0, bpm=bpm)
            d._tick(rig["shared"].state, now2, step)
            f = d.snapshot()
            if f.busk_flash:
                seen.append((now2, f.busk_flash, f.busk_flash_t))
            now2 += step
        g.check(bool(seen) and "booth3" in seen[0][1],
                "the fixture tap never published its flash window at "
                "%.0f BPM: %r" % (bpm, seen[:1]))
        if seen:
            g.check(abs(seen[0][2] - qt) <= 1e-6,
                    "busk_flash_t is not the quantized instant")
            span = seen[-1][0] - seen[0][0]
            g.check(span <= cfg.JAM_FLASH_MS / 1000.0 + 2 * step,
                    "the flash window stayed open %.0f ms (a pop, not a "
                    "hold)" % (span * 1000.0))

    # HOLD = solo: past JAM_HOLD_MS the head is soloed; the frame dims the
    # other surfaces 0.3 and the mover hook dims every OTHER head
    rig = make_rig()
    d = rig["director"]
    t0 = 8200.0
    now = drive_bpm(rig, t0, 2.0, BPM)
    hold_s = cfg.JAM_HOLD_MS / 1000.0
    d.jam_fixture("mid2", True, now=now, source="ws:1", press=True)
    n2 = now
    for _ in range(int((hold_s * 3) / DT)):
        n2 += DT
        d.jam_fixture("mid2", True, now=n2, source="ws:1", press=False)
        rig["shared"].state = audio(n2, t0)
        d._tick(rig["shared"].state, n2, DT)
    f = d.snapshot()
    g.check("mid2" in f.busk_solo,
            "a held fixture pad did not publish busk_solo: %r"
            % (f.busk_solo,))
    g.check(abs(f.dim_lasers - cfg.JAM_SOLO_DIM) < 1e-6
            and abs(f.dim_ceiling - cfg.JAM_SOLO_DIM) < 1e-6,
            "solo did not dim the other surfaces to %.2f: lasers %.2f "
            "ceiling %.2f" % (cfg.JAM_SOLO_DIM, f.dim_lasers, f.dim_ceiling))
    g.check(f.grand_master == 1.0,
            "solo dimmed the GRAND MASTER — that would dim the soloed head "
            "too (the §5 dim is per-head + per-surface, never the master)")
    # release ends the solo, and it was never a tap
    r = d.jam_fixture("mid2", False, now=n2 + DT)
    g.check(r.get("tapped") is False, "a long hold read as a TAP on release")
    d._tick(rig["shared"].state, n2 + 2 * DT, DT)
    g.check(d.snapshot().busk_solo == () and d.snapshot().dim_lasers == 1.0,
            "solo survived its release")

    # the mover render hook: soloed head lit, the rest at JAM_SOLO_DIM;
    # a flash key pops ITS head to 1.0 (white on downbeats)
    try:
        from dmx.mover_programs import MOVER_PROGRAMS
        prog = MOVER_PROGRAMS["line_wave"]()
        prog._jam_solo = frozenset({"booth3"})
        dim_solo, _w = prog._fx(0.5, 2, 8, "front")       # booth3
        dim_rest, _w = prog._fx(0.5, 0, 8, "front")       # booth1
        g.check(dim_solo >= 0.9 - 1e-6,
                "the soloed head is not held lit (%.2f)" % dim_solo)
        g.check(abs(dim_rest - 0.5 * cfg.JAM_SOLO_DIM) < 1e-6,
                "the rest of the line is not dimmed 0.3 (%.3f)" % dim_rest)
        prog2 = MOVER_PROGRAMS["line_wave"]()
        prog2._jam_flash = frozenset({"mid2"})
        prog2._jam_white = True
        dim_f, white_f = prog2._fx(0.2, 1, 4, "floor")    # mid2
        g.check(dim_f == 1.0 and white_f is True,
                "the per-fixture flash did not pop its head white "
                "(%.2f, %r)" % (dim_f, white_f))
        dim_o, white_o = prog2._fx(0.2, 0, 4, "floor")    # mid1: untouched
        g.check(dim_o == 0.2 and white_o is False,
                "a flash leaked onto a neighbouring head")
        # the "floor" group key flashes the whole middle line
        prog3 = MOVER_PROGRAMS["line_wave"]()
        prog3._jam_flash = frozenset({"floor"})
        g.check(prog3._fx(0.2, 3, 4, "floor")[0] == 1.0
                and prog3._fx(0.2, 3, 8, "front")[0] == 0.2,
                "the floor-line flash must light the floor zone only")
    except Exception as e:                                # noqa: BLE001
        g.check(False, "mover render hook unavailable: %r" % (e,))

    # the floor-solo TOGGLE is a pin: on, published, off
    rig2 = make_rig()
    d2 = rig2["director"]
    drive(rig2, 8300.0, 1.0)
    r = rig2["dispatch"]({"type": "jam_solo", "fixture": "floor"})
    g.check(r.get("ok") and r.get("floor_solo") is True,
            "the floor-solo toggle did not pin: %r" % (r,))
    drive(rig2, 8300.0, 0.3, start=8301.0)
    f2 = d2.snapshot()
    g.check("floor" in f2.busk_solo, "the floor pin is not published")
    st = rig2["show_state"]()
    g.check(st.get("floor_solo") is True,
            "show_state does not publish floor_solo (the pad's latch truth)")
    r = rig2["dispatch"]({"type": "jam_solo", "fixture": "floor"})
    g.check(r.get("floor_solo") is False, "the toggle did not release")


# ══════════════════════════════════════════════════════════════════════
# 12 — JAM ECHO: lock / teach / clear / yield-to-drop (BUSKING §5.1)
# ══════════════════════════════════════════════════════════════════════
def _tap(d, alt, t):
    d.jam_pad(alt, True, now=t, source="ws:1", press=True)
    return d.jam_pad(alt, False, now=t + 0.04)


def group_12_echo(g: Group) -> None:
    rig = make_rig()
    d = rig["director"]
    t0 = 9000.0
    now = drive(rig, t0, 4.0)
    # a 1-bar pattern (alt3 on the 1, alt5 on the 3), played for 2 bars.
    # Taps land ON grid beats so the quantized intervals match exactly.
    base = d._last_beat_t + BEAT_S           # the next beat
    plan = [(base, 3), (base + 2 * BEAT_S, 5),
            (base + 4 * BEAT_S, 3), (base + 6 * BEAT_S, 5)]
    i = 0
    end = base + 7.5 * BEAT_S
    while now < end:
        while i < len(plan) and now >= plan[i][0]:
            _tap(d, plan[i][1], plan[i][0])
            i += 1
        rig["shared"].state = audio(now, t0)
        d._tick(rig["shared"].state, now, DT)
        now += DT
    g.check(d._jam.echo is not None,
            "2 bars of a matching pattern did not LOCK the echo")
    g.check(d.snapshot().jam_echo is True
            and rig["busk_block"]()["jam"]["echo"] is True,
            "the locked echo is not published (frame + busk block)")

    # the loop keeps playing: flash windows keep opening with no taps
    fires = []
    last_t = [d.snapshot().busk_flash_t]

    def watch(t):
        f = d.snapshot()
        if f.busk_flash_t > last_t[0] + 1e-9:
            last_t[0] = f.busk_flash_t
            fires.append((t, f.busk_flash))
    now = drive(rig, t0, 8 * BEAT_S, start=now, on_tick=watch)
    g.check(len(fires) >= 3,
            "the echo only fired %d times over 2 bars — it must keep "
            "playing the taught loop" % len(fires))

    # yield-to-drop: a drop envelope silences echo fires...
    rig["dispatch"]({"type": "manual_drop"})
    fires.clear()

    def watch2(t):
        f = d.snapshot()
        if f.drop_phase != "none" and f.busk_flash_t > last_t[0] + 1e-9:
            last_t[0] = f.busk_flash_t
            fires.append(t)
    now = drive(rig, t0, 3.0, start=now, on_tick=watch2)
    g.check(not fires,
            "the echo fired %d times DURING a drop envelope (it must "
            "yield)" % len(fires))
    g.check(d._jam.echo is not None,
            "yielding to a drop KILLED the echo (it must resume)")
    # ... and resumes after RESOLVE (default envelope: burst+tail ~11 s)
    fires.clear()

    def watch3(t):
        f = d.snapshot()
        if f.drop_phase == "none" and f.busk_flash_t > last_t[0] + 1e-9:
            last_t[0] = f.busk_flash_t
            fires.append(t)
    now = drive(rig, t0, 14.0, start=now, on_tick=watch3)
    g.check(len(fires) >= 2,
            "the echo did not RESUME after the drop resolved (%d fires)"
            % len(fires))

    # teaching: a manual tap takes the instrument back (echo unlocks)
    _tap(d, 4, now)
    g.check(d._jam.echo is None,
            "a manual tap must unlock the echo (a new pattern is being "
            "taught)")

    # jam-clear wipes the teaching buffer + echo, through dispatch
    now = drive(rig, t0, 1.0, start=now)
    r = rig["dispatch"]({"type": "jam_clear"})
    g.check(r is not None and r.get("ok"),
            "jam_clear did not dispatch: %r" % (r,))
    g.check(d._jam.echo is None and d._jam.taps == []
            and rig["busk_block"]()["jam"]["echo"] is False,
            "jam_clear left state behind")

    # REST twin
    r = rest_call(rig["app"], "/show/jam/clear")
    g.check(r.get("ok") is True, "/show/jam/clear did not route: %r" % (r,))
    # the JAM REST pad twin carries press semantics
    r = rest_call(rig["app"], "/show/jam/{alt}/{state}", "5", "1", "1")
    g.check(r.get("ok") and r.get("alt") == 5,
            "/show/jam/5/1 did not land: %r" % (r,))
    r = rest_call(rig["app"], "/show/jam/{alt}/{state}", "5", "0")
    g.check(r.get("ok") and r.get("tapped") in (True, False),
            "/show/jam/5/0 did not answer the tap verdict: %r" % (r,))
    d.release_momentaries(None, why="test")


# ══════════════════════════════════════════════════════════════════════
# 13 — altitude table on every look + budgets at 7-8 (BUSKING §5.1)
# ══════════════════════════════════════════════════════════════════════
def group_13_jam_budget(g: Group) -> None:
    from show.director import LOOKS, JamConductor
    c = JamConductor()
    for look in list(LOOKS) + ["", "nonsense"]:
        for alt in range(1, 9):
            act = c.orchestrate(alt, look)
            g.check(bool(act.get("keys")),
                    "altitude %d renders NOTHING in look %r — the table "
                    "must cover every look" % (alt, look))
    # the variety ring: consecutive same-altitude taps differ
    c2 = JamConductor()
    for alt in (1, 2, 3, 4, 5):
        a1 = c2.orchestrate(alt, "groove")
        a2 = c2.orchestrate(alt, "groove")
        g.check(a1["keys"] != a2["keys"],
                "consecutive altitude-%d taps orchestrated identically "
                "(variety ring dead)" % alt)
    # alt 7/8 carry the room words
    c3 = JamConductor()
    g.check(c3.orchestrate(7, "peak")["moment"] == "unison_hit"
            and c3.orchestrate(8, "peak")["moment"] == "re_hit",
            "altitude 7/8 must speak unison_hit / re_hit")

    # budgets: alt 8 spends; a starved strobe budget DEGRADES to 7, and a
    # starved room budget degrades further — never silence.
    rig = make_rig()
    d = rig["director"]
    t0 = 9500.0
    now = drive(rig, t0, 2.0)
    d._jam_fire(8, now, now)
    g.check(d.snapshot_live() is not None, "")
    g.check(d._moment == "re_hit",
            "altitude 8 did not fire the mini-slam (moment %r)"
            % (d._moment,))
    g.check(len(d._budget._spent.get("jam_slam", [])) == 1,
            "altitude 8 did not SPEND the jam_slam budget")
    # starved strobe budget: no re_hit, degraded to the alt-7 room hit
    rig2 = make_rig()
    d2 = rig2["director"]
    now2 = drive(rig2, t0, 2.0)
    d2._strobe_left = 0.0                     # the room budget reads spent
    d2._jam_fire(8, now2, now2)
    g.check(d2._moment == "unison_hit",
            "a starved strobe budget must degrade alt 8 to the alt-7 room "
            "hit (got %r)" % (d2._moment,))
    g.check(not d2._budget._spent.get("jam_slam"),
            "a degraded alt 8 still spent the slam budget")
    # starved room budget: degrades to a line-wide flash, NEVER silence
    rig3 = make_rig()
    d3 = rig3["director"]
    now3 = drive(rig3, t0, 2.0)
    for _ in range(int(getattr(cfg, "JAM_ROOM_PER_10MIN", 12)) * 3):
        d3._budget.spend("jam_room", now3)
    d3._strobe_left = 0.0
    before = len(d3._jam_flashes)
    d3._jam_fire(8, now3, now3)
    g.check(d3._moment == "",
            "a starved room budget still fired a room moment")
    g.check(len(d3._jam_flashes) > before,
            "DEGRADED TO SILENCE: a starved budget must still flash the "
            "line (§5.1: degraded, never silenced)")

    # a jam-8 HOLD synthesizes the STROBE carrier, which is billed like one
    rig4 = make_rig()
    d4 = rig4["director"]
    now4 = drive(rig4, t0, 2.0)
    d4.jam_pad(8, True, now=now4, source="ws:1", press=True)
    n = now4
    for _ in range(int(0.5 / DT)):
        n += DT
        d4.jam_pad(8, True, now=n, source="ws:1", press=False)
        rig4["shared"].state = audio(n, t0)
        d4._tick(rig4["shared"].state, n, DT)
    f = d4.snapshot()
    g.check("strobe" in f.busk_hold,
            "a held altitude 8 did not synthesize the STROBE carrier: %r"
            % (f.busk_hold,))
    g.check("strobe" in d4._strobe_class_held(),
            "the synthesized carrier is not billed as strobe-class")
    d4.jam_pad(8, False, now=n + DT)
    d4._tick(rig4["shared"].state, n + 2 * DT, DT)
    g.check("strobe" not in d4.snapshot().busk_hold,
            "the synthesized carrier survived its release")


# ══════════════════════════════════════════════════════════════════════
# 14 — TIMECODE visibility: the server half of the operator's answer to
#      "why is the authored show not driving the room?"
#
# The failure this defends: a hard lock that never armed, a dashboard that
# drew a healthy green LOCKED anyway, and three release gates that stayed
# green while a real identity bug sat in the middle of it. Every reading
# below is one the operator can now get from `curl` alone.
# ══════════════════════════════════════════════════════════════════════
def _tc_fixture(song="INZO - Overthinker", *, expectations=True,
                anchors=(5.3, 69.3, 118.4), confirm_n=3):
    from show import timecode as tc
    cues = tuple(tc.Cue(i=i, t_s=t, label=lbl, track="look", action="look",
                        params={"name": "deep"})
                 for i, (t, lbl) in enumerate([(2.0, "intro"), (60.0, "build"),
                                               (130.0, "slam")]))
    return tc.TimecodeShow(
        song=song, source_file="music/%s.wav" % song,
        path="docs/shows/%s.timecode.json" % song.replace(" ", "_"),
        bpm=140.0, downbeat0_s=0.0, beats_per_bar=4,
        anchors=tuple(tc.Anchor(t=t, note="a") for t in anchors),
        confirm_n=confirm_n, tol_ms=60.0, cues=cues, duration_s=240.0,
        expectations=(object() if expectations else None))


class _TcView:
    def __init__(self, title, song_id="", state="LOCKED", conf=1.0, pos=30.0):
        self.title, self.song_id = title, song_id
        self.state, self.conf, self.pos_s = state, conf, pos


class _TcLock:
    def __init__(self, v=None):
        self.v = v

    def view(self, now):
        return self.v


def _tc_rig(shows, view):
    import soundserver as ss
    shared = StubShared()
    d = Director(shared)
    d.attach_timecode(shows)
    app = ss.make_app(shared, StubRunner("show"), StubWled(), StubAnalyzer(),
                      StubCapture(), None, None, d, _TcLock(view))
    return d, app


def group_14_timecode_visibility(g: Group) -> None:
    import soundserver as ss

    # ── the FastAPI declaration order the endpoints depend on ─────────
    # /show/timecode/release must be declared BEFORE the parameterized
    # /show/timecode/{song}/... routes: FastAPI matches in declaration
    # order and would otherwise read "release" as a song name. Reordering
    # them silently turns the manual exit into a 404-shaped no-op.
    _d0, app0 = _tc_rig([], None)
    routes = [(getattr(r, "path", ""), set(getattr(r, "methods", ()) or ()), i)
              for i, r in enumerate(app0.routes)
              if str(getattr(r, "path", "")).startswith("/show/timecode")]
    names = {p for p, _m, _i in routes}
    for want in ("/show/timecode", "/show/timecode/release",
                 "/show/timecode/{song}/cues"):
        g.check(want in names, "the TIMECODE endpoint %s is missing" % want)

    def _shadows(param: str, literal: str) -> bool:
        """Would `param` capture a request for `literal`? Only when the two
        have the same shape — same segment count, every segment equal or a
        placeholder. Differing depths never collide, which is why
        /show/timecode/{song}/cues may sit above /show/timecode/release."""
        a, b = param.strip("/").split("/"), literal.strip("/").split("/")
        if len(a) != len(b):
            return False
        return all(x == y or (x.startswith("{") and x.endswith("}"))
                   for x, y in zip(a, b))

    literals = [(p, m, i) for p, m, i in routes if "{" not in p]
    params = [(p, m, i) for p, m, i in routes if "{" in p]
    for lp, lm, li in literals:
        for pp, pm, pi in params:
            if not _shadows(pp, lp) or not (lm & pm):
                continue
            g.check(li < pi,
                    "route order broken: %s (%s) is declared before the "
                    "literal %s and will swallow it — FastAPI matches in "
                    "declaration order" % (pp, ",".join(sorted(pm)), lp))

    # The invariant that actually matters, asserted the way Starlette
    # decides it: walk the routes IN ORDER and see which one claims the
    # URL. This catches a shadow the shape comparison above cannot — a
    # future /show/timecode/{song} declared over /show/timecode/release
    # would resolve "release" to a song name and the manual exit would
    # quietly become a lookup for a show file called "release".
    def _resolves_to(url: str, method: str) -> str:
        for r in app0.routes:
            rx = getattr(r, "path_regex", None)
            if rx is None or not rx.match(url):
                continue
            methods = set(getattr(r, "methods", ()) or ())
            if methods and method not in methods:
                continue
            return str(getattr(r, "path", ""))
        return ""

    for url, method, want in (
            ("/show/timecode", "GET", "/show/timecode"),
            ("/show/timecode/release", "POST", "/show/timecode/release"),
            ("/show/timecode/x/cues", "GET", "/show/timecode/{song}/cues"),
            ("/show/timecode/x/preview/1.5", "POST",
             "/show/timecode/{song}/preview/{t}")):
        got = _resolves_to(url, method)
        g.check(got == want, "%s %s resolves to %r, not %r — the literal "
                             "TIMECODE routes must win" % (method, url, got,
                                                           want))

    # ── the boot line states what each show will arm against ──────────
    show = _tc_fixture()
    arm = ss._tc_show_arm(show)
    for key in ("song", "file", "key", "arms_against", "arms_normalised",
                "armable", "cues", "anchors", "confirm_n", "first_lock_s",
                "cues_before_lock"):
        g.check(key in arm, "the arm state is missing %r — the boot log and "
                            "/show/timecode both render this dict" % key)
    g.check(show.song in arm["arms_against"],
            "the show's own name is not in what it arms against (%s)"
            % arm["arms_against"])
    g.check(arm["arms_normalised"] == [ss._tc_norm(n)
                                       for n in arm["arms_against"]],
            "the normalised arm names do not match the raw ones — the "
            "near-miss is only visible in these")
    # confirm_n's price (TIMECODE.md §2 v1.1), which nothing used to print
    g.check(abs(arm["first_lock_s"] - 118.4) < 1e-6,
            "the earliest hard lock is the confirm_n-th anchor (got %s)"
            % arm["first_lock_s"])
    g.check(arm["cues_before_lock"] == 2,
            "cues that cannot fire before the lock: expected 2, got %s"
            % arm["cues_before_lock"])
    g.check(ss._tc_show_arm(_tc_fixture(expectations=False))["armable"]
            is False,
            "a show with no anchor expectations reports itself armable")

    # ── /show/timecode carries the arm state and the WHY-NOT ──────────
    shows = [_tc_fixture(), _tc_fixture("INZO - Angst", anchors=(21.1,),
                                        confirm_n=1)]
    d, app = _tc_rig(shows, _TcView("Skrillex - Rumble", song_id="f" * 16))
    r = rest_call(app, "/show/timecode")
    g.check(r.get("ok") is True, "/show/timecode failed: %s" % r.get("error"))
    g.check(len(r.get("shows", [])) == 2, "both shows are not listed")
    g.check(all("arm" in s for s in r["shows"]),
            "a show row carries no arm state")
    g.check(r["playing"]["title"] == "Skrillex - Rumble",
            "/show/timecode does not name what is playing (the LEFT side of "
            "every identity comparison)")
    g.check(r["armable"] == 2, "armable count wrong: %s" % r.get("armable"))
    g.check(all(s["matching"] is False for s in r["shows"]),
            "a show claims to match a song it does not")
    g.check("why_not" in r, "/show/timecode does not hoist the WHY-NOT")

    # ── severity: an unauthored song is NOT a fault ───────────────────
    # The engine records a WHY-NOT for every song no show file claims. On a
    # normal night that is almost every song, so this must NOT read as a
    # mismatch or the one night it matters is buried.
    d._tc_maybe_enter(_TcView("Skrillex - Rumble", song_id="f" * 16), 100.0)
    blk = app.state.show_state()["timecode"]
    g.check(blk.get("why_not") is not None,
            "no WHY-NOT published for a song with no show file")
    g.check(blk["why_not"]["severity"] == "info",
            "an unauthored song is reported as severity %r — it is Tuesday, "
            "not a fault" % blk["why_not"].get("severity"))
    g.check(blk["why_not"]["code"] not in ("LOCKED", "DRIFTING", "HOLDING"),
            "SongLock's state word leaked into the WHY-NOT code (%r)"
            % blk["why_not"].get("code"))

    # ── the real bug: a decorated title over a show that cannot arm ────
    d2, app2 = _tc_rig([_tc_fixture(expectations=False)],
                       _TcView("auto INZO - Overthinker", song_id="f" * 16))
    d2._tc_maybe_enter(_TcView("auto INZO - Overthinker", song_id="f" * 16),
                       100.0)
    w = app2.state.show_state()["timecode"]["why_not"]
    g.check(w is not None, "no WHY-NOT for a show that cannot arm")
    if w:
        g.check(w["severity"] == "miss",
                "a show file that is right there and cannot arm is reported "
                "as %r" % w["severity"])
        g.check("Overthinker" in (w.get("show") or w.get("text") or ""),
                "the WHY-NOT does not name the show file it is about (%s)" % w)
        g.check(bool(w.get("text")), "the WHY-NOT carries no readable text")

    # ── the states the chip draws, straight off the wire ──────────────
    d3, app3 = _tc_rig(shows, _TcView("INZO - Angst", song_id="b" * 16))
    d3._tc_state, d3._tc_show = "REFINING", shows[1]
    d3._tc_confirms, d3._tc_anchor_i = 0, 0
    b = app3.state.show_state()["timecode"]
    g.check(b["state"] == "REFINING", "REFINING is not published")
    for key in ("anchor_next", "confirms", "confirm_n", "anchors"):
        g.check(key in b, "REFINING publishes no %r — the chip shows which "
                          "anchor is next and the confirms so far" % key)
    g.check(b.get("why_not") is None,
            "a WHY-NOT survived into REFINING (the chip would read MISMATCH "
            "while the layer is working)")
    d3._tc_state = "LOCKED_HARD"
    b = app3.state.show_state()["timecode"]
    g.check(b["state"] == "HARD", "HARD is not published as its own word")
    g.check(b.get("why_not") is None, "a WHY-NOT survived into HARD")
    g.check(ss.__dict__ and app3.state.show_state()["lock_state"] == "HARD",
            "lock_state() does not report HARD alongside the block")

    # ── a rig with nothing authored stays exactly as it was ───────────
    d4, app4 = _tc_rig([], _TcView("Skrillex - Rumble", song_id="a" * 16))
    b4 = app4.state.show_state()["timecode"]
    g.check(b4.get("state") == "" and b4.get("why_not") is None,
            "a rig with no show files is not inert (%s)" % b4)


# ══════════════════════════════════════════════════════════════════════
def main() -> int:
    t_start = time.perf_counter()
    groups = [
        (Group(1, "busk ShowFrame contract + frozen vocabulary"),
         group_1_contract),
        (Group(2, "dispatch_command: one authority for WS/REST/APC"),
         group_2_authority),
        (Group(3, "momentary dead-man + disconnect release"),
         group_3_deadman),
        (Group(4, "GASP-safe: beat-quantized, one press, wled gate"),
         group_4_gasp),
        (Group(5, "dim composition (multiplicative; panic wins)"),
         group_5_dims),
        (Group(6, "drop sequences -> arcs (fire / switch / dark)"),
         group_6_drops),
        (Group(7, "busk block: one truth for both surfaces"),
         group_7_block),
        (Group(8, "strobe-class momentaries spend the room budget"),
         group_8_strobe_budget),
        (Group(9, "WS loop: drain-all per tick + release on close"),
         group_9_ws),
        (Group(10, "press vs keepalive: no edge re-fire after the dead-man"),
         group_10_press_semantics),
        (Group(11, "JAM per-fixture: tap quantization + solo-hold"),
         group_11_fixture),
        (Group(12, "JAM ECHO: lock / teach / clear / yield-to-drop"),
         group_12_echo),
        (Group(13, "JAM altitudes: table per look + budgets at 7-8"),
         group_13_jam_budget),
        (Group(14, "TIMECODE visibility: arm state, WHY-NOT, route order"),
         group_14_timecode_visibility),
    ]
    ok = True
    for g, fn in groups:
        try:
            fn(g)
        except Exception as e:                                # noqa: BLE001
            import traceback
            g.check(False, "group %d raised %r" % (g.num, e))
            traceback.print_exc()
        errors = SINK.drain()
        g.check(not errors, "production code logged %d error(s); first: %s"
                % (len(errors), errors[0] if errors else ""))
    print("")
    for g, _fn in groups:
        ok = g.report() and ok
    print("")
    print("wall %.2f s" % (time.perf_counter() - t_start))
    print("RESULT: %s" % ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
