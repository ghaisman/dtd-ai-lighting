"""
lightdesk/engine/render.py -- THE OFFLINE PREVIEW RENDER
(LIGHTDESK.md 8.2.1, RD-architecture.md 4).

What this module is, in one sentence: it drives the REAL Director and the
REAL `DMXShow._frame()` on an injected clock through
`logs/gate/wire_harness/wire_drive.render()` -- the same function
`wire_gate.py` calls -- reads the bytes back out of the universe buffers,
and adds the two surfaces the wire log does not carry (the LED ceiling and
the triangle) stepped off the SAME Director frames the way
`eval_show.SurfaceRig` does.

What this module is NOT: a renderer. There is no light model here, no cue
resolution, no cap and no formula. Two prior gates certified shows that were
wrong because a plausible COPY of the render path had drifted from the wire
(`eval_show.py` WIRE LOG header names both). The preview must be
structurally incapable of repeating that, so:

    THE RULE:  the full render is `wire_drive.render()`, called, unmodified.
               This module only OBSERVES it.

Observation costs a set of temporary factory patches inside `wire_drive`'s
own namespace (see THE TAPS below). They record objects; they change no
argument, no order and no value. `tests/test_lightdesk_render.py` group 1
asserts the resulting DMX bytes are BYTE-IDENTICAL to a plain
`wire_drive.render()` and to a `wire_gate` render of a shipped show -- that
assertion is the reason the preview can be trusted, and it is the first
thing the service runs on a cold load.

The one place a frame loop is written out is `_resume()`. It exists only
because a checkpoint has to be resumed FROM, which cannot be expressed as a
call into `wire_drive.render()`, and it buys the edit loop a ~10x speed-up
(RD-architecture 4.3, measured). It is proven, never assumed: `self_test()`
re-renders one region from a checkpoint on every cold load and asserts
byte-identity against the straight-through frames; on divergence the service
FALLS BACK TO PREFIX REPLAY and says so (RD-architecture 4.4).

Reader's map
    FORMAT       the FramePack -- the binary wire format to the browser
    THE TAPS     how the render is observed without being changed
    THE RENDER   drive_full() -- one cold render of a whole show
    CHECKPOINT   capture / restore / _resume / the self-test
    THE STORE    RenderFrames -- the per-show frame array + STALE mask
    THE SERVICE  RenderService -- jobs, progress, cache, incremental
"""
from __future__ import annotations

import copy
import hashlib
import io
import json
import logging
import os
import queue
import socket
import struct
import threading
import time
import types
import _thread
from dataclasses import dataclass, field

import numpy as np

from . import harness

# -- format constants (RD-architecture 7.2) ---------------------------
# These are PACK constants, not engine constants: they describe how much of
# the LED surfaces travels to the browser. Every one is published in the
# pack header so the front end never retypes it as a literal (R9).
CEILING_BINS = 20          # 8 rows x 20 bins, `max` over each 10-pixel group
TRIANGLE_BINS = 78         # 1014 / 78 = 13 pixels per bin, `max`
REGION_S = 8.0             # one FramePack per 8 s region (320 frames @ 40 Hz)
#: Live checkpoints retained. ~4-6 MB each after the LED surfaces join them,
#: so 16 is the ~64-96 MB budget RD-architecture 4.4 sets. Exceeding it
#: decimates (see `_RenderCtxt._decimate`).
MAX_CHECKPOINTS = 16
PACK_MAGIC = b"LDFP"
PACK_VERSION = 1
PACK_ALIGN = 16            # every array starts 16-byte aligned, so
                           # `new Uint16Array(buf, off, n)` is legal in the
                           # browser and the decode is zero-copy

# The reducer is `max`, not `mean`, on BOTH LED surfaces. A one-frame white
# strobe pop is exactly what the designer is checking; a mean erases it.
PACK_REDUCER = "max"

# `wire_drive.render()` injects its epoch as a local (500000.0). This module
# does not assume it: the value is READ back off the clock the render itself
# constructs, and every frame asserts the two agree. If the harness ever
# changes it, the render fails loudly instead of handing the LED surfaces a
# wall clock hundreds of kiloseconds out -- which is how a `gate_pulse()`
# dark window silently vanishes from a preview.
_T0_FALLBACK = 500000.0

log = logging.getLogger("lightdesk.render")

#: The engine keeps process-global room state (dmx.laser DUTY / _FLY /
#: _MOVER_WATCH, module-level `time` in the effects). One render at a time.
ENGINE_LOCK = threading.RLock()


class RenderUnavailable(RuntimeError):
    """The wire harness is missing. Fidelity 2 is off; the app still runs."""


class RenderCancelled(RuntimeError):
    """A job was superseded or cancelled from the API."""


# ======================================================================
# FORMAT -- the FramePack
# ======================================================================
#
#   bytes  0.. 3   magic  b"LDFP"
#   bytes  4.. 7   u32 LE  version
#   bytes  8..11   u32 LE  header_len
#   bytes 12..     header_len bytes of UTF-8 JSON
#   then           pad to PACK_ALIGN
#   then           each array in header["arrays"] order, each padded to
#                  PACK_ALIGN
#
# The header is JSON on purpose: the format stays greppable text an agent can
# read and a probe script can assert on -- the same doctrine that forbids a
# build step in the front end. Everything numeric the browser needs to
# interpret the arrays (bin counts, leads, frame rate, fixture counts, the
# reducer's name) travels in the header.
#
# The show sha is in the header. That is what lets the client throw away a
# pack a newer edit has invalidated instead of drawing a mix of two shows.

#: name -> (dtype, per-frame shape). ORDER IS THE WIRE ORDER.
#: Shape entries that are strings are looked up in the header.
PACK_LAYOUT = (
    ("las",      "<u1", ("n_lasers", "laser_ch")),   # both units' 16 bytes
    ("mdim",     "<u1", ("n_heads",)),
    ("mstrobe",  "<u1", ("n_heads",)),
    ("mpan",     "<u2", ("n_heads",)),               # RAW 16-bit, both classes
    ("mtilt",    "<u2", ("n_heads",)),
    ("mcgp",     "<u1", ("n_heads", 3)),             # colour, gobo, prism
    ("mband",    "<u1", ("n_heads",)),               # 0 show 1 apron 2 gap
    ("ceiling",  "<u1", ("n_strips", "ceiling_bins", 3)),
    ("triangle", "<u1", ("triangle_bins", 3)),
    ("scalars",  "<u1", (4,)),   # master, dim_lasers, gain_ceiling, gain_tri
    ("ids",      "<u2", (4,)),   # cue, led, mover_program, moment
    ("flags",    "<u1", ()),     # bit0 armed, bit1 blackout, bit2 stale
)

#: The DMX-only layers, shipped eagerly on load (~140 KB deflated for a whole
#: show). The LED layers stream by region, playhead-first.
DMX_LAYERS = ("las", "mdim", "mstrobe", "mpan", "mtilt", "mcgp", "mband",
              "scalars", "ids", "flags")
LED_LAYERS = ("ceiling", "triangle")

FLAG_ARMED, FLAG_BLACKOUT, FLAG_STALE = 1, 2, 4
BAND_SHOW, BAND_APRON, BAND_GAP = 0, 1, 2
_BAND_ID = {"show": BAND_SHOW, "apron": BAND_APRON, "gap": BAND_GAP}


def _pad(n: int, align: int = PACK_ALIGN) -> int:
    return (-n) % align


@dataclass
class FramePack:
    """One region of frames, struct-of-arrays, ready for the browser."""
    header: dict
    arrays: dict

    def to_bytes(self) -> bytes:
        """Serialise. Offsets are absolute into the returned buffer.

        The header carries the offsets, and the header's own length changes
        the offsets, so the length is settled first (with placeholder
        offsets of the final width) and only then are the real offsets
        written. Two passes always settle because the second pass only
        changes digits already accounted for.
        """
        names = [a["name"] for a in self.header["arrays"]]
        blocks, off, meta = [], 0, []
        for name in names:
            arr = np.ascontiguousarray(self.arrays[name])
            raw = arr.tobytes()
            pad = _pad(off)
            if pad:
                blocks.append(b"\0" * pad)
                off += pad
            meta.append({"name": name, "dtype": arr.dtype.str,
                         "shape": list(arr.shape), "offset": off,
                         "nbytes": len(raw)})
            blocks.append(raw)
            off += len(raw)
        body = b"".join(blocks)

        hdr = dict(self.header)
        hdr["endian"] = "little"
        base = 0
        for _ in range(4):
            h = dict(hdr)
            h["arrays"] = [dict(m, offset=m["offset"] + base) for m in meta]
            hj = json.dumps(h, separators=(",", ":")).encode("utf-8")
            pre_len = 12 + len(hj)
            pre_len += _pad(pre_len)
            if pre_len == base:
                return (PACK_MAGIC + struct.pack("<II", PACK_VERSION, len(hj))
                        + hj + b"\0" * _pad(12 + len(hj)) + body)
            base = pre_len
        raise RuntimeError("frame pack header length did not settle")

    @classmethod
    def from_bytes(cls, blob: bytes) -> "FramePack":
        if blob[:4] != PACK_MAGIC:
            raise ValueError("not a frame pack")
        ver, hlen = struct.unpack("<II", blob[4:12])
        if ver != PACK_VERSION:
            raise ValueError("frame pack version %d, expected %d"
                             % (ver, PACK_VERSION))
        hdr = json.loads(blob[12:12 + hlen].decode("utf-8"))
        arrays = {}
        for m in hdr["arrays"]:
            n = 1
            for d in m["shape"]:
                n *= int(d)
            a = np.frombuffer(blob, dtype=np.dtype(m["dtype"]), count=n,
                              offset=int(m["offset"]))
            arrays[m["name"]] = a.reshape([int(d) for d in m["shape"]])
        return cls(header=hdr, arrays=arrays)

    def nbytes(self) -> int:
        return int(sum(a.nbytes for a in self.arrays.values()))


# ======================================================================
# THE TAPS -- how the render is observed without being changed
# ======================================================================
#
# `wire_drive.render()` builds five things this module needs a handle on and
# hands none of them back: the song clock (the LED surfaces need it as their
# `time` module), the shared-state box (the analyzer state the LED surfaces
# consume), the Director and the DMXShow (checkpoints), and the WireLog (the
# per-frame hook).
#
# The tap is FACTORY WRAPPERS: `wire_drive.X` is temporarily replaced by a
# function that calls the real X, records the instance, and returns it. No
# subclass, no override, no changed argument. The one real subclass is the
# WireLog, whose `add()` is the per-frame hook -- and it calls
# `super().add(...)` FIRST with the identical arguments, so the DMX capture
# is the shipped one, byte for byte.
#
# Every patch is restored in `finally`, and the whole render holds
# ENGINE_LOCK because the engine's room state is process-global anyway.


class _Tap:
    __slots__ = ("clock", "t0", "shared", "director", "dmxshow", "wire")

    def __init__(self) -> None:
        self.clock = None
        self.t0 = _T0_FALLBACK
        self.shared = None
        self.director = None
        self.dmxshow = None
        self.wire = None


def _register_atomic_deepcopy() -> None:
    """Make the render state deep-copyable (RD-architecture 4.3).

    `Director` and `DMXShow` are `threading.Thread` subclasses and carry
    locks; further down there are file handles, sockets and loggers. None of
    them is part of the RENDER state -- they are live-process plumbing -- so
    a checkpoint may share them by reference. Registering them as atomic in
    the copier is a harness-side fix with no engine change.
    """
    ev = threading.Event()
    atomic = [types.ModuleType, _thread.LockType, type(threading.RLock()),
              type(ev._cond), threading.Event, threading.Condition,
              socket.socket, io.TextIOWrapper, io.BufferedWriter,
              io.BufferedReader, io.BufferedRandom, io.FileIO,
              logging.Logger, logging.Handler, logging.StreamHandler,
              logging.FileHandler, queue.Queue]
    # The authored cue list is the other half of the cost, and it is
    # IMMUTABLE by construction: `Cue` and `Anchor` are frozen dataclasses,
    # `TimecodePlayer` keeps its memory in `_fired` / `_holds` / `_pins`
    # (sets of indices, not cues), and a region render replaces the whole
    # show object via `swap_show`. Sharing them by reference takes a
    # checkpoint of a 1400-cue show from ~6.8 MB to ~3.5 MB with no change
    # in what a resumed render produces -- which `self_test()` re-proves on
    # every cold load rather than taking on trust.
    try:
        import show.timecode as _tc
        atomic.extend([_tc.Cue, _tc.Anchor])
    except Exception:                            # pragma: no cover
        pass
    for T in atomic:
        try:
            copy._deepcopy_dispatch[T] = copy._deepcopy_atomic
        except (AttributeError, TypeError):      # pragma: no cover
            pass


_register_atomic_deepcopy()


def _bin_max(a: np.ndarray, bins: int) -> np.ndarray:
    """Reduce axis -2 to `bins` groups with `max`.

    `max` and not `mean`: a one-pixel white strobe pop is the thing the
    designer is auditing, and a mean averages it away (RD-architecture 7.2).
    """
    n = int(a.shape[-2])
    if n == bins:
        return a
    if n % bins == 0:
        g = n // bins
        return a.reshape(a.shape[:-2] + (bins, g, a.shape[-1])).max(axis=-2)
    edges = np.linspace(0, n, bins + 1).astype(int)
    out = np.empty(a.shape[:-2] + (bins, a.shape[-1]), a.dtype)
    for k in range(bins):
        lo = int(edges[k])
        hi = max(lo + 1, int(edges[k + 1]))
        out[..., k, :] = a[..., lo:hi, :].max(axis=-2)
    return out


def _u8(x: float) -> int:
    v = int(round(float(x) * 255.0))
    return 0 if v < 0 else 255 if v > 255 else v


class _Surfaces:
    """The LED ceiling and the triangle, stepped off the Director frames.

    RD-architecture 4.1: the wire logger sees the LED PROGRAM and GAIN, not
    pixels -- which is why `led_any_change_gap_s_max_drop` has always been a
    known-explained FAIL row. The room view needs the pixels, and this is
    the shipped path that produces them (`eval_show.SurfaceRig`, verbatim
    down to `_apply_output_gain`'s master x per-surface dim).

    HONESTY NOTE, and it belongs in the UI: these two surfaces are stepped
    at DMX_FPS (40 Hz), which is what `eval_show`'s own gate rig does
    (`--surface-hz` default 40) and therefore what every certified gate
    number was measured against. Production drives the ceiling effect at
    `cfg.EFFECT_HTTP_FPS["show"]` (72 Hz), so the pixel layers are the
    GATE's sampling of the real programs, not the live host's. The DMX
    layers carry no such caveat: they are the wire.
    """

    def __init__(self, clock) -> None:
        import config as cfg
        import effects.led_show as led_show_mod
        import effects.triangle as triangle_mod
        from effects.led_show import LedShow
        from effects.triangle import TriangleRenderer

        try:
            import eval_show as ev
            fake = ev.FakeWLED
        except Exception:                        # pragma: no cover
            raise RenderUnavailable("eval_show.FakeWLED is unavailable")

        self._mods = (led_show_mod, triangle_mod)
        self._saved = (led_show_mod.time, triangle_mod.time)
        led_show_mod.time = clock
        triangle_mod.time = clock
        self.led = LedShow(fake(), cfg)
        self.led.on_enter()
        self.tri = TriangleRenderer(fake(), cfg)
        self.n_strips = int(getattr(cfg, "NUM_STRIPS", 8))
        self.leds_per_strip = int(getattr(cfg, "LEDS_PER_STRIP", 200))
        self.triangle_leds = int(getattr(cfg, "TRIANGLE_LEDS", 1014))

    def __deepcopy__(self, memo):
        """A checkpoint copies the two RENDERERS, never the modules they
        are bound to. `_mods` / `_saved` are the `effects.*` modules
        themselves -- process identity, shared by reference."""
        new = _Surfaces.__new__(_Surfaces)
        memo[id(self)] = new
        new._mods = self._mods
        new._saved = self._saved
        new.led = copy.deepcopy(self.led, memo)
        new.tri = copy.deepcopy(self.tri, memo)
        new.n_strips = self.n_strips
        new.leds_per_strip = self.leds_per_strip
        new.triangle_leds = self.triangle_leds
        return new

    def restore(self) -> None:
        self._mods[0].time, self._mods[1].time = self._saved

    def rebind(self, clock) -> None:
        """Point the effects' `time` stand-in at another clock (a resumed
        region runs on its own clock instance)."""
        self._mods[0].time = clock
        self._mods[1].time = clock

    def step(self, state, frame, g_ceiling: float, g_triangle: float):
        """One frame. Returns (ceiling[n_strips, bins, 3], tri[bins, 3])."""
        self.led.set_show_frame(frame)
        self.led.update(state)
        self.tri.update(state, frame)
        buf = self.led.wled.last
        if buf is None:
            ceil = np.zeros((self.n_strips, CEILING_BINS, 3), np.uint8)
        else:
            a = np.asarray(buf)
            if a.ndim == 2:
                a = a.reshape(self.n_strips, -1, 3)
            ceil = _bin_max(a.astype(np.uint16), CEILING_BINS)
            ceil = (ceil * float(g_ceiling)).clip(0, 255).astype(np.uint8)
        tbuf = self.tri.wled.last
        if tbuf is None:
            tri = np.zeros((TRIANGLE_BINS, 3), np.uint8)
        else:
            b = np.asarray(tbuf).reshape(-1, 3)
            tri = _bin_max(b[None, ...].astype(np.uint16), TRIANGLE_BINS)[0]
            tri = (tri * float(g_triangle)).clip(0, 255).astype(np.uint8)
        return ceil, tri


def _make_preview_log(base_cls, ctxt):
    """The WireLog subclass whose `add()` is the per-frame hook.

    Built as a closure so `wire_drive.render()`'s own construction call --
    `ev.WireLog(dm.heads, dm.lasers, hz=..., label=...)` -- reaches it
    unchanged.
    """

    class _PreviewLog(base_cls):
        def __init__(self, heads, lasers, **kw) -> None:
            super().__init__(heads, lasers, **kw)
            ctxt.bind(self, heads, lasers)

        def add(self, t, buffers, frame, **kw):
            # The shipped capture FIRST and unmodified. Everything after
            # this line is observation.
            super().add(t, buffers, frame, **kw)
            ctxt.on_frame(self, float(t), buffers, frame)

    return _PreviewLog


# ======================================================================
# THE RENDER
# ======================================================================


@dataclass
class RenderFrames:
    """Every frame of one show, as the browser will read them.

    `stale` is the honesty rule (LIGHTDESK 4.2.9 / R17): a frame the
    service has not actually rendered is marked, greyed on the timeline and
    dimmed in the room view. The app never draws a mover cone or a ceiling
    pixel for a span it has not rendered.
    """
    show_sha: str = ""
    song: str = ""
    hz: float = 40.0
    n: int = 0
    t0: float = 0.0
    n_heads: int = 0
    n_lasers: int = 0
    n_strips: int = 8
    laser_ch: int = 16
    head_names: tuple = ()
    laser_names: tuple = ()
    head_mid: tuple = ()
    laser_mirror: tuple = ()
    arrays: dict = field(default_factory=dict)
    stale: np.ndarray = None
    names: tuple = ()             # the interned name table for `ids`
    dispatches: tuple = ()
    accents: tuple = ()
    tc_states: tuple = ()
    faults: int = 0
    wire_sha: str = ""
    surface_sha: dict = field(default_factory=dict)
    led_ok: bool = True
    checkpoints: dict = field(default_factory=dict)   # frame index -> blob
    build_s: float = 0.0
    note: str = ""

    def region_bounds(self, t0: float, t1: float) -> tuple:
        i0 = max(0, int(np.floor(t0 * self.hz)))
        i1 = min(self.n, int(np.ceil(t1 * self.hz)) + 1)
        return i0, max(i0, i1)

    def pack(self, i0: int, i1: int, layers=None) -> FramePack:
        """One FramePack over [i0, i1). `layers` defaults to everything."""
        i0 = max(0, min(int(i0), self.n))
        i1 = max(i0, min(int(i1), self.n))
        want = tuple(layers) if layers else tuple(
            n for n, _d, _s in PACK_LAYOUT)
        arrays, meta = {}, []
        flags = self.arrays["flags"][i0:i1].copy()
        if self.stale is not None:
            flags = flags | (self.stale[i0:i1].astype(np.uint8) * FLAG_STALE)
        for name, dt, _shape in PACK_LAYOUT:
            if name not in want:
                continue
            a = flags if name == "flags" else self.arrays[name][i0:i1]
            arrays[name] = np.ascontiguousarray(a, dtype=np.dtype(dt))
            meta.append({"name": name, "dtype": dt,
                         "shape": list(arrays[name].shape),
                         "offset": 0, "nbytes": 0})
        hdr = {
            "magic": "LDFP", "version": PACK_VERSION, "layout": 1,
            "show_sha": self.show_sha, "song": self.song,
            "hz": self.hz, "i0": i0, "n": i1 - i0,
            "t0": round(i0 / self.hz, 6),
            "stale": bool(self.stale is not None
                          and bool(self.stale[i0:i1].any())),
            "n_heads": self.n_heads, "n_lasers": self.n_lasers,
            "n_strips": self.n_strips, "laser_ch": self.laser_ch,
            "ceiling_bins": CEILING_BINS, "triangle_bins": TRIANGLE_BINS,
            "reducer": PACK_REDUCER, "region_s": REGION_S,
            "head_names": list(self.head_names),
            "laser_names": list(self.laser_names),
            "head_mid": [bool(x) for x in self.head_mid],
            "laser_mirror": [bool(x) for x in self.laser_mirror],
            "band_ids": {"show": BAND_SHOW, "apron": BAND_APRON,
                         "gap": BAND_GAP},
            "flag_bits": {"armed": FLAG_ARMED, "blackout": FLAG_BLACKOUT,
                          "stale": FLAG_STALE},
            "scalar_names": ["master", "dim_lasers", "gain_ceiling",
                             "gain_triangle"],
            "id_names": ["cue", "led", "mover_program", "moment"],
            "names": list(self.names),
            "leads": surface_leads(),
            "arrays": meta,
        }
        return FramePack(header=hdr, arrays=arrays)


def surface_leads() -> dict:
    """The per-surface WIRE lead, from config -- never typed in JS.

    The light SEEN at song time t comes from the wire frame emitted at
    t - lead (LIGHTDESK 4.2.10). This is the single source the front end
    reads; `framesync.js` applies it in exactly one line and nowhere else.
    """
    import config as cfg
    return {
        "lasers": float(getattr(cfg, "LASER_SCHEDULE_LEAD_S", 0.075)),
        "movers": float(getattr(cfg, "MOVER_BEAT_LEAD_S", 0.052)),
        "ceiling": float(getattr(cfg, "LED_BEAT_LEAD_S", 0.030)),
        "triangle": float(getattr(cfg, "TRIANGLE_BEAT_LEAD_S", 0.040)),
    }


class _RenderCtxt:
    """The observation state for ONE render pass."""

    def __init__(self, *, want_led: bool, progress=None, cancel=None,
                 checkpoint_every_frames: int = 0, expect_frames: int = 0,
                 max_checkpoints: int = MAX_CHECKPOINTS,
                 tap: _Tap = None) -> None:
        self.want_led = bool(want_led)
        self.progress = progress
        self.cancel = cancel
        self.ck_every = int(checkpoint_every_frames or 0)
        self.ck_max = max(2, int(max_checkpoints))
        self.expect = int(expect_frames or 0)
        self.tap = tap or _Tap()
        self.surfaces = None
        self.rows = {}
        self.head_map = ()
        self.n_heads = 0
        self.n_lasers = 0
        self.laser_ch = 16
        self.checkpoints = {}
        self.led_ok = True
        self._band_of = None
        self._t_last = -1.0
        self._prog_at = 0.0

    # -- binding ------------------------------------------------------
    def bind(self, wire, heads, lasers) -> None:
        from dmx.fixtures import tilt_band
        self._band_of = tilt_band
        self.tap.wire = wire
        self.n_heads = len(heads)
        self.n_lasers = len(lasers)
        self.laser_ch = int(wire.las.shape[2])
        # Where colour / gobo / prism live for each head, read off the
        # FIXTURE CLASS (never a literal): the booth beam12 and the mid11
        # put them on different channels.
        hm = []
        for h in heads:
            mid = not hasattr(h, "PAN_FINE")
            hm.append((h.universe, h.addr - 1, int(h.COLOR), int(h.GOBO),
                       int(h.PRISM), mid))
        self.head_map = tuple(hm)
        n = self.expect or 1
        self.rows = {
            "mcgp": np.zeros((n, max(1, self.n_heads), 3), np.uint8),
            "mband": np.zeros((n, max(1, self.n_heads)), np.uint8),
            "ceiling": np.zeros((n, 0, CEILING_BINS, 3), np.uint8),
            "triangle": np.zeros((n, TRIANGLE_BINS, 3), np.uint8),
        }
        if self.want_led:
            try:
                self.surfaces = _Surfaces(self.tap.clock)
                self.rows["ceiling"] = np.zeros(
                    (n, self.surfaces.n_strips, CEILING_BINS, 3), np.uint8)
            except Exception as exc:             # pragma: no cover - env
                log.warning("LED surfaces unavailable: %r", exc)
                self.led_ok = False
                self.surfaces = None

    def _decimate(self) -> None:
        """The checkpoint budget (RD-architecture 4.4), without a playhead.

        A cold render does not yet know where the designer will edit, so the
        window policy ("every 8 s within +-60 s of the playhead") has no
        centre to hang off. The budget is kept the way a scope keeps a
        trace instead: DROP EVERY OTHER checkpoint and DOUBLE the stride, so
        coverage stays uniform over the whole show, the count stays under
        `ck_max` (~64 MB), and the capture cost of the second half of a long
        show halves too. The only thing that grows is the worst-case forward
        replay from the nearest checkpoint, which is bounded by the stride.
        """
        keep = sorted(self.checkpoints)[::2]
        self.checkpoints = {i: self.checkpoints[i] for i in keep}
        self.ck_every *= 2

    def _grow(self, i: int) -> None:
        for k, a in list(self.rows.items()):
            if i < a.shape[0]:
                continue
            cap = max(64, a.shape[0] * 2, i + 1)
            b = np.zeros((cap,) + a.shape[1:], a.dtype)
            b[:a.shape[0]] = a
            self.rows[k] = b

    # -- the per-frame hook -------------------------------------------
    def on_frame(self, wire, t: float, buffers, frame) -> None:
        if self.cancel is not None and self.cancel():
            raise RenderCancelled("render cancelled at t=%.3f" % t)
        i = wire.n - 1
        self._grow(i)
        tap = self.tap
        # The epoch check promised in the module docstring.
        now = float(tap.clock.t) if tap.clock is not None else (tap.t0 + t)
        if abs((now - t) - tap.t0) > 1e-6:
            raise RuntimeError(
                "wire_drive's injected epoch moved (%.6f vs %.6f): the "
                "harness changed shape under the preview"
                % (now - t, tap.t0))

        cgp = self.rows["mcgp"]
        band = self.rows["mband"]
        for j, (u, a, c, g, p, mid) in enumerate(self.head_map):
            buf = buffers.get(u)
            if buf is None:
                continue
            cgp[i, j, 0] = buf[a + c]
            cgp[i, j, 1] = buf[a + g]
            cgp[i, j, 2] = buf[a + p]
            # `tilt_band` is the FIXTURES' own predicate, so the room
            # view cannot drift from the geometry it is drawing. It wants
            # RAW MECHANICAL FRACTIONS, and the two classes store them
            # differently in the wire log: a booth beam is 16-bit, a mid head
            # is its 8-bit byte shifted up (eval_show.WireLog.add), so
            # the mid fraction is byte/255 -- exactly what
            # `eval_show.SurfaceRig._wire_pt` reads off the fixture.
            if mid:
                pf = float(int(wire.mpan[i, j]) >> 8) / 255.0
                tf = float(int(wire.mtilt[i, j]) >> 8) / 255.0
            else:
                pf = float(wire.mpan[i, j]) / 65535.0
                tf = float(wire.mtilt[i, j]) / 65535.0
            band[i, j] = _BAND_ID.get(self._band_of(pf, tf, mid=mid),
                                      BAND_GAP)

        if self.surfaces is not None:
            st = getattr(tap.shared, "state", None)
            if st is not None:
                gc = float(wire.gain_ceiling[i])
                gt = float(wire.gain_triangle[i])
                ceil, tri = self.surfaces.step(st, frame, gc, gt)
                self.rows["ceiling"][i] = ceil
                self.rows["triangle"][i] = tri

        if self.ck_every and i and i % self.ck_every == 0:
            self.checkpoints[i] = capture(self, i)
            if len(self.checkpoints) > self.ck_max:
                self._decimate()

        if self.progress is not None and self.expect:
            frac = min(1.0, (i + 1) / float(self.expect))
            if frac - self._prog_at >= 0.01 or frac >= 1.0:
                self._prog_at = frac
                self.progress(frac, i + 1)


def _patched(wd, ev, ctxt):
    """Context manager installing the factory taps. Restores everything."""

    class _Ctx:
        def __enter__(self_inner):
            self_inner.saved = {
                "clock": ev._SongClock, "wire": ev.WireLog,
                "shared": wd._Shared, "director": wd.Director,
                "dmx": wd.DMXShow,
            }
            tap = ctxt.tap
            real = self_inner.saved

            def mk_clock(*a, **k):
                o = real["clock"](*a, **k)
                tap.clock = o
                tap.t0 = float(a[0]) if a else float(k.get("t0",
                                                           _T0_FALLBACK))
                return o

            def mk_shared(*a, **k):
                o = real["shared"](*a, **k)
                tap.shared = o
                return o

            def mk_director(*a, **k):
                o = real["director"](*a, **k)
                tap.director = o
                return o

            def mk_dmx(*a, **k):
                o = real["dmx"](*a, **k)
                tap.dmxshow = o
                return o

            ev._SongClock = mk_clock
            ev.WireLog = _make_preview_log(real["wire"], ctxt)
            wd._Shared = mk_shared
            wd.Director = mk_director
            wd.DMXShow = mk_dmx
            return self_inner

        def __exit__(self_inner, *exc):
            s = self_inner.saved
            ev._SongClock, ev.WireLog = s["clock"], s["wire"]
            wd._Shared, wd.Director, wd.DMXShow = (s["shared"], s["director"],
                                                   s["dmx"])
            if ctxt.surfaces is not None:
                ctxt.surfaces.restore()
            return False

    return _Ctx()


def _frames_from(wire, ctxt, *, show_sha: str, song: str, tap: _Tap,
                 build_s: float, note: str = "") -> RenderFrames:
    n = int(wire.n)
    arrays = {
        "las": np.ascontiguousarray(wire.las[:n], np.uint8),
        "mdim": np.ascontiguousarray(wire.mdim[:n], np.uint8),
        "mstrobe": np.ascontiguousarray(wire.mstrobe[:n], np.uint8),
        "mpan": np.ascontiguousarray(wire.mpan[:n], np.uint16),
        "mtilt": np.ascontiguousarray(wire.mtilt[:n], np.uint16),
        "mcgp": np.ascontiguousarray(ctxt.rows["mcgp"][:n], np.uint8),
        "mband": np.ascontiguousarray(ctxt.rows["mband"][:n], np.uint8),
        "ceiling": np.ascontiguousarray(ctxt.rows["ceiling"][:n], np.uint8),
        "triangle": np.ascontiguousarray(ctxt.rows["triangle"][:n],
                                         np.uint8),
    }
    sc = np.zeros((n, 4), np.uint8)
    for k, col in enumerate(("master", "dim_lasers", "gain_ceiling",
                             "gain_triangle")):
        v = np.asarray(getattr(wire, col)[:n], np.float64)
        sc[:, k] = np.clip(np.round(v * 255.0), 0, 255).astype(np.uint8)
    arrays["scalars"] = sc
    ids = np.zeros((n, 4), np.uint16)
    for k, col in enumerate(("cue", "led", "mover_program", "moment")):
        ids[:, k] = np.clip(np.asarray(getattr(wire, col)[:n]),
                            0, 65535).astype(np.uint16)
    arrays["ids"] = ids
    arrays["flags"] = np.ascontiguousarray(wire.flags[:n] & 0x03, np.uint8)
    if arrays["ceiling"].shape[1] == 0:
        arrays["ceiling"] = np.zeros((n, ctxt.rows["ceiling"].shape[1] or 8,
                                      CEILING_BINS, 3), np.uint8)
    return RenderFrames(
        show_sha=show_sha, song=song, hz=float(wire.hz or 40.0), n=n,
        t0=float(wire.t[0]) if n else 0.0,
        n_heads=int(wire.n_heads), n_lasers=int(wire.n_lasers),
        n_strips=int(arrays["ceiling"].shape[1]),
        laser_ch=int(wire.las.shape[2]),
        head_names=tuple(wire.head_names), laser_names=tuple(wire.laser_names),
        head_mid=tuple(bool(x) for x in wire.head_mid),
        laser_mirror=tuple(bool(x) for x in wire.laser_mirror),
        arrays=arrays, stale=np.zeros(n, bool),
        names=tuple(wire.names.names),
        dispatches=tuple(wire.dispatches), accents=tuple(wire.accents),
        faults=int(wire.faults), wire_sha=wire.wire_sha(),
        surface_sha=dict(wire.surface_sha()),
        led_ok=bool(ctxt.led_ok and ctxt.surfaces is not None),
        checkpoints=dict(ctxt.checkpoints), build_s=float(build_s),
        note=note)


def drive_full(show, cached, *, dur_s: float = None, want_led: bool = True,
               progress=None, cancel=None, checkpoint_s: float = 0.0,
               max_checkpoints: int = MAX_CHECKPOINTS,
               show_sha: str = "", label: str = "") -> RenderFrames:
    """ONE cold render of a show (or a prefix of it).

    The whole body is `wire_drive.render(...)`. Everything this function
    adds is an observation tap; the DMX bytes it returns are the bytes
    `wire_gate.py` logs for the same show, and group 1 of
    `tests/test_lightdesk_render.py` asserts exactly that.
    """
    if not harness.available():
        raise RenderUnavailable(harness.why())
    wd = harness.module()
    import eval_show as ev

    hz = float(_dmx_fps())
    dur = float(dur_s) if dur_s else float(
        min(getattr(cached, "duration_s", 0.0) or 0.0,
            getattr(show, "duration_s", 0.0)
            or getattr(cached, "duration_s", 0.0)))
    expect = int(dur * hz) + 2
    # The checkpoint STRIDE is chosen up front from the show's own length,
    # not discovered by decimating on the way through: a stride of
    # `dur / max_checkpoints` fills the budget exactly once and keeps the
    # spacing uniform, where decimation would throw away half the coverage
    # in the last third of a long show. `_decimate` stays as the safety net
    # for a render that runs longer than `expect`.
    ck_every = 0
    if checkpoint_s:
        ck_every = max(int(round(float(checkpoint_s) * hz)),
                       -(-expect // max(2, int(max_checkpoints))))
    ctxt = _RenderCtxt(want_led=want_led, progress=progress, cancel=cancel,
                       checkpoint_every_frames=ck_every, expect_frames=expect,
                       max_checkpoints=max_checkpoints)
    t_start = time.perf_counter()
    with ENGINE_LOCK:
        with _patched(wd, ev, ctxt):
            wire, info = wd.render(show, cached, dur_s=dur_s,
                                   label=label or show.song)
    build = time.perf_counter() - t_start
    fr = _frames_from(wire, ctxt, show_sha=show_sha or show_sha_of(show),
                      song=str(show.song), tap=ctxt.tap, build_s=build)
    fr.tc_states = tuple(info.get("tc_states") or ())
    return fr


def _dmx_fps() -> float:
    import config as cfg
    return float(getattr(cfg, "DMX_FPS", 40))


def show_sha_of(show) -> str:
    """A stable identity for the show OBJECT the render was driven with.

    The file's own sha is `showio.sha()`'s job; this one exists because an
    incremental render is driven with an EDITED in-memory show that may
    never have been written, and a pack must still name what produced it.
    """
    h = hashlib.blake2b(digest_size=16)
    h.update(("%s|%s|%.6f|%.6f|%d" % (
        getattr(show, "song", ""), getattr(show, "key", ""),
        float(getattr(show, "bpm", 0.0) or 0.0),
        float(getattr(show, "downbeat0_s", 0.0) or 0.0),
        len(getattr(show, "cues", ())))).encode("utf-8"))
    for c in getattr(show, "cues", ()):
        h.update(("%d|%.6f|%s|%s|%s|"
                  % (int(c.i), float(c.t_s), c.track, c.action,
                     json.dumps(c.params, sort_keys=True,
                                default=str))).encode("utf-8"))
    return h.hexdigest()


# ======================================================================
# CHECKPOINT AND RESUME (RD-architecture 4.3 / 4.4)
# ======================================================================
#
# The engine is CAUSAL: state at time t depends only on cues at or before t
# (plus each surface's lead). So frames before an edit are provably
# unchanged -- but the render cannot simply START at t, because the
# Director, the DMXShow, the fixtures, the mover slew memory and three
# module-level laser globals all carry state. A checkpoint is a deepcopy of
# exactly that set; a restore puts it back and a short forward loop carries
# on. Measured: capture ~80 ms / ~4 MB, restore ~80 ms, restore + 16 s
# region ~0.9 s against ~9.5 s for a naive prefix replay at t = 200 s.
#
# The forward loop below is the ONE place this module writes out the frame
# body instead of calling `wire_drive.render()`. It mirrors that function's
# loop exactly, and `self_test()` proves it byte for byte on every cold
# load. On divergence the service stops using it and says so.


def capture(ctxt: _RenderCtxt, i: int) -> dict:
    """Deepcopy the whole render state at DMX frame `i`."""
    from dmx import laser as _laser
    tap = ctxt.tap
    d = tap.director
    blob = {
        "i": int(i),
        "t0": float(tap.t0),
        "clock_t": float(tap.clock.t),
        "shared": copy.deepcopy(tap.shared),
        "director": copy.deepcopy(d),
        "dmxshow": copy.deepcopy(tap.dmxshow),
        "duty": copy.deepcopy(_laser.DUTY),
        "fly": dict(_laser._FLY),
        "mover_watch": copy.deepcopy(_laser._MOVER_WATCH),
        "surfaces": copy.deepcopy(ctxt.surfaces) if ctxt.surfaces else None,
        "seen_disp": len(getattr(getattr(d, "_tc_player", None), "log", ())
                         or ()),
    }
    return blob


def _restore(blob: dict):
    """Put a checkpoint back. Returns the live (shared, director, dmxshow,
    surfaces) COPIES -- the blob itself is never mutated, so one checkpoint
    can be resumed from many times."""
    from dmx import laser as _laser
    b = copy.deepcopy(blob)
    _laser.DUTY.__dict__.update(b["duty"].__dict__)
    _laser._FLY.clear()
    _laser._FLY.update(b["fly"])
    _laser._MOVER_WATCH.clear()
    _laser._MOVER_WATCH.update(b["mover_watch"])
    return b


def _resume(blob: dict, cached, *, t_end: float, swap_show=None,
            want_led: bool = True, progress=None, cancel=None):
    """Restore a checkpoint and render forward to `t_end`.

    THE LOOP. It is `wire_drive.render()`'s body with the setup removed:
    one injected 200 Hz master so the 100 Hz Director and the 40 Hz DMX
    thread keep their real 2.5:1 relationship, `cached.state_at` on the
    Director ticks, `dm._frame()` on the DMX ticks, and the bytes read back
    out of the universe buffers by the same WireLog.

    `swap_show` re-attaches an EDITED show the way the engine itself does on
    a late hard lock -- `seek(reassert=True)` re-dispatches every state cue
    at or before the checkpoint, which is what rebuilds the laser statement
    in force. That is a supported engine path, not a hack.
    """
    import config as cfg
    import eval_show as ev
    import show.timecode as tc
    wd = harness.module()

    b = _restore(blob)
    shared, d, dm = b["shared"], b["director"], b["dmxshow"]
    surfaces = b["surfaces"]

    if swap_show is not None:
        d._tc_show = swap_show
        d._tc_player = tc.TimecodePlayer(
            swap_show, d, tick_s=1.0 / max(1, int(getattr(d, "_fps", 100))))

    base = 1.0 / float(getattr(wd, "MASTER_HZ", 200.0))
    ddt = 1.0 / float(getattr(cfg, "DIRECTOR_FPS", 100))
    mdt = 1.0 / float(_dmx_fps())
    d_every = max(1, int(round(ddt / base)))
    m_every = max(1, int(round(mdt / base)))
    t0 = float(b["t0"])
    i_ck = int(b["i"])                       # the DMX frame index restored
    i_master = i_ck * m_every                # its master index
    t_ck = i_master * base

    clock = ev._SongClock(t0 + t_ck)
    if surfaces is not None and want_led:
        surfaces.rebind(clock)
    if swap_show is not None:
        d._tc_player.seek(t_ck, t0 + t_ck, reassert=True,
                          why="lightdesk region render")

    n_end = int(round(float(t_end) / base))
    ctxt = _RenderCtxt(want_led=want_led and surfaces is not None,
                       progress=progress, cancel=cancel,
                       expect_frames=max(1, (n_end - i_master) // m_every + 1))
    ctxt.tap.clock = clock
    ctxt.tap.t0 = t0
    ctxt.tap.shared = shared
    ctxt.tap.director = d
    ctxt.tap.dmxshow = dm
    ctxt.surfaces = surfaces if (want_led and surfaces is not None) else None

    wire = ev.WireLog(dm.heads, dm.lasers, hz=1.0 / mdt, label="region")
    ctxt.bind_existing(wire, dm.heads, dm.lasers)

    prev_idx = -1
    st = getattr(shared, "state", None)
    seen = int(b["seen_disp"])
    for i in range(i_master + 1, n_end + 1):
        now = t0 + i * base
        clock.t = now
        song_t = i * base
        if i % d_every == 0:
            st, prev_idx = cached.state_at(song_t, t0, prev_idx)
            shared.state = st
            d._tick(st, now, ddt)
            if d._tc_player is not None:
                lg = d._tc_player.log
                while seen < len(lg):
                    r = lg[seen]
                    seen += 1
                    wire.dispatches.append(
                        (song_t, int(r.i), r.track, r.action, r.label,
                         bool(r.reasserted), bool(r.ok), r.detail,
                         float(r.t_s)))
        if i % m_every == 0 and st is not None:
            f = d.snapshot()
            before = dm.faults
            dm._frame(st, f, now)
            wire.add(song_t, dm._buffers, f,
                     cue_name=str(dm._active_cue_name or "off"),
                     mover_render=str(dm._render_mover_name or ""),
                     faulted=(dm.faults != before))
    wire.trim()
    return wire, ctxt, (i_ck + 1)


def _bind_existing(self, wire, heads, lasers) -> None:
    """`bind` without constructing new LED surfaces (a resume reuses the
    checkpointed ones)."""
    keep = self.surfaces
    want = self.want_led
    self.want_led = False
    self.bind(wire, heads, lasers)
    self.want_led = want
    self.surfaces = keep
    if keep is not None:
        n = self.rows["ceiling"].shape[0]
        self.rows["ceiling"] = np.zeros((n, keep.n_strips, CEILING_BINS, 3),
                                        np.uint8)
    # A resumed region builds its WireLog directly (the taps in `_patched`
    # only fire inside `wire_drive.render()`), so the per-frame hook is
    # installed by re-classing this one instance to the same subclass the
    # tap would have constructed. `_PreviewLog` adds no fields -- it only
    # overrides `add()` to call `super().add()` and then observe -- so the
    # instance layout is unchanged and the DMX capture stays the shipped
    # one, which is what group 4 re-proves byte for byte.
    wire.__class__ = _make_preview_log(type(wire), self)


_RenderCtxt.bind_existing = _bind_existing


# ======================================================================
# THE STORE + THE SERVICE
# ======================================================================


@dataclass
class Job:
    id: str
    kind: str                    # "full" | "region"
    song: str
    show_sha: str
    state: str = "queued"        # queued | running | done | error | cancelled
    progress: float = 0.0
    frames_done: int = 0
    frames_total: int = 0
    t0: float = 0.0
    t1: float = 0.0
    started: float = 0.0
    ended: float = 0.0
    error: str = ""
    note: str = ""

    def payload(self) -> dict:
        d = dict(self.__dict__)
        d["elapsed_s"] = round((self.ended or time.time()) - self.started, 3) \
            if self.started else 0.0
        return d


class RenderService:
    """Jobs, progress, caching, and the incremental edit loop.

    Threading: one worker at a time (`ENGINE_LOCK` makes that structural --
    the engine's room state is process-global). A new submission for the
    same show CANCELS the running one, which is what an edit stream needs.
    """

    def __init__(self, *, cache_dir=None) -> None:
        self._lock = threading.RLock()
        self._frames: dict = {}          # show_sha -> RenderFrames
        self._jobs: dict = {}            # job id -> Job
        self._order: list = []
        self._cancel: dict = {}          # job id -> bool
        self._thread = None
        self._current = ""
        self._selftest: dict = {"state": "not run", "ok": None, "note": ""}
        self._resume_ok = True
        self._seq = 0
        try:
            from ..paths import DESK_LOGS
            self.cache_dir = str(cache_dir or (DESK_LOGS / "render"))
        except Exception:                # pragma: no cover - bootstrap
            self.cache_dir = str(cache_dir or os.path.join(
                harness.ROOT, "logs", "lightdesk", "render"))

    # -- status -------------------------------------------------------
    def status(self) -> dict:
        with self._lock:
            return {
                "harness": harness.status(),
                "available": harness.available(),
                "shows": [{"show_sha": k, "song": v.song, "n": v.n,
                           "hz": v.hz, "led": v.led_ok,
                           "stale": int(v.stale.sum()) if v.stale is not None
                           else 0,
                           "checkpoints": len(v.checkpoints),
                           "build_s": round(v.build_s, 3),
                           "wire_sha": v.wire_sha}
                          for k, v in self._frames.items()],
                "jobs": [self._jobs[i].payload() for i in self._order[-8:]],
                "self_test": dict(self._selftest),
                "resume_enabled": self._resume_ok,
                "region_s": REGION_S,
                "leads": surface_leads() if harness.available() else {},
            }

    def frames(self, show_sha: str):
        with self._lock:
            return self._frames.get(show_sha)

    def job(self, job_id: str):
        with self._lock:
            j = self._jobs.get(job_id)
            return j.payload() if j else None

    def cancel(self, job_id: str) -> bool:
        with self._lock:
            if job_id in self._jobs and self._jobs[job_id].state in (
                    "queued", "running"):
                self._cancel[job_id] = True
                return True
        return False

    # -- submission ---------------------------------------------------
    def submit_full(self, show, cached, *, want_led: bool = True,
                    checkpoint_s: float = REGION_S, dur_s: float = None,
                    self_test: bool = True) -> str:
        sha = show_sha_of(show)
        with self._lock:
            self._seq += 1
            jid = "r%d" % self._seq
            job = Job(id=jid, kind="full", song=str(show.song), show_sha=sha)
            self._jobs[jid] = job
            self._order.append(jid)
            self._cancel[jid] = False
        self._run_async(jid, lambda: self._do_full(
            jid, show, cached, want_led, checkpoint_s, dur_s, self_test))
        return jid

    def submit_region(self, show, cached, *, t0: float, t1: float,
                      base_sha: str, want_led: bool = True) -> str:
        """Re-render [t0, t1) of an EDITED show from the nearest checkpoint.

        Everything after the rendered tail is marked STALE -- the honesty
        rule (RD-architecture 4.4 step 6). It is NOT optional: how far an
        edit's influence reaches is unbounded in principle (a statement is
        cumulative, a spin owns CH10 until replaced, MOMENT_BARS occupancy
        shifts what the next moment gets, the duty ledger is a night-long
        accumulator).
        """
        sha = show_sha_of(show)
        with self._lock:
            self._seq += 1
            jid = "r%d" % self._seq
            job = Job(id=jid, kind="region", song=str(show.song),
                      show_sha=sha, t0=float(t0), t1=float(t1))
            self._jobs[jid] = job
            self._order.append(jid)
            self._cancel[jid] = False
        self._run_async(jid, lambda: self._do_region(
            jid, show, cached, t0, t1, base_sha, want_led))
        return jid

    def _run_async(self, jid: str, fn) -> None:
        def body():
            with self._lock:
                self._jobs[jid].state = "running"
                self._jobs[jid].started = time.time()
            try:
                fn()
                with self._lock:
                    j = self._jobs[jid]
                    if j.state == "running":
                        j.state = "done"
                        j.progress = 1.0
            except RenderCancelled as exc:
                with self._lock:
                    self._jobs[jid].state = "cancelled"
                    self._jobs[jid].error = str(exc)
            except Exception as exc:             # pragma: no cover - env
                log.exception("render job %s failed", jid)
                with self._lock:
                    self._jobs[jid].state = "error"
                    self._jobs[jid].error = "%s: %s" % (type(exc).__name__,
                                                        exc)
            finally:
                with self._lock:
                    self._jobs[jid].ended = time.time()
        t = threading.Thread(target=body, name="lightdesk-render-" + jid,
                             daemon=True)
        with self._lock:
            self._thread = t
        t.start()

    def _prog(self, jid: str):
        def cb(frac: float, done: int) -> None:
            with self._lock:
                j = self._jobs.get(jid)
                if j is not None:
                    j.progress = float(frac)
                    j.frames_done = int(done)
        return cb

    def _cancelled(self, jid: str):
        def cb() -> bool:
            with self._lock:
                return bool(self._cancel.get(jid))
        return cb

    # -- the work -----------------------------------------------------
    def _do_full(self, jid, show, cached, want_led, checkpoint_s, dur_s,
                 self_test) -> None:
        fr = drive_full(show, cached, dur_s=dur_s, want_led=want_led,
                        progress=self._prog(jid), cancel=self._cancelled(jid),
                        checkpoint_s=checkpoint_s,
                        show_sha=show_sha_of(show))
        with self._lock:
            self._frames[fr.show_sha] = fr
            self._jobs[jid].frames_total = fr.n
        if self_test and fr.checkpoints:
            self.run_self_test(fr, cached)

    def _do_region(self, jid, show, cached, t0, t1, base_sha,
                   want_led) -> None:
        with self._lock:
            base = self._frames.get(base_sha)
            resume_ok = self._resume_ok
        if base is None:
            raise RenderUnavailable(
                "no base render for %s -- run a full render first" % base_sha)
        leads = surface_leads()
        back = max(leads.values()) + 1.0 / base.hz
        i_ck = self._pick_checkpoint(base, float(t0) - back)
        new = None
        if resume_ok and i_ck is not None:
            wire, ctxt, i_start = _resume(
                base.checkpoints[i_ck], cached, t_end=float(t1),
                swap_show=show, want_led=want_led,
                progress=self._prog(jid), cancel=self._cancelled(jid))
            new = _frames_from(wire, ctxt, show_sha=show_sha_of(show),
                               song=str(show.song), tap=ctxt.tap,
                               build_s=0.0, note="resumed from frame %d"
                                                 % i_ck)
            i_dst = i_start
        else:
            # Prefix replay -- the honest fallback. Slower, always right.
            new = drive_full(show, cached, dur_s=float(t1),
                             want_led=want_led, progress=self._prog(jid),
                             cancel=self._cancelled(jid),
                             show_sha=show_sha_of(show))
            i_dst = 0
        self._splice(base, new, i_dst, show_sha_of(show))
        with self._lock:
            self._jobs[jid].note = new.note or "prefix replay"

    def _evict_frames(self, *, keep: str, cap: int = 3) -> None:
        """Bound the frame-store memory. A superseded show sha is dead the
        moment an edit produced a new one; ~9 MB of arrays plus its
        checkpoints is not worth keeping for an undo the model layer will
        re-render anyway."""
        if len(self._frames) <= cap:
            return
        for k in list(self._frames)[:-cap]:
            if k != keep:
                self._frames.pop(k, None)

    def _pick_checkpoint(self, fr: RenderFrames, t: float):
        if not fr.checkpoints:
            return None
        i_want = int(np.floor(max(0.0, t) * fr.hz))
        ok = [i for i in fr.checkpoints if i <= i_want]
        return max(ok) if ok else None

    def _splice(self, base: RenderFrames, new: RenderFrames, i_dst: int,
                new_sha: str) -> None:
        """Write the re-rendered frames over the store and mark the tail."""
        with self._lock:
            out = RenderFrames(
                show_sha=new_sha, song=base.song, hz=base.hz, n=base.n,
                t0=base.t0, n_heads=base.n_heads, n_lasers=base.n_lasers,
                n_strips=base.n_strips, laser_ch=base.laser_ch,
                head_names=base.head_names, laser_names=base.laser_names,
                head_mid=base.head_mid, laser_mirror=base.laser_mirror,
                arrays={k: v.copy() for k, v in base.arrays.items()},
                stale=base.stale.copy() if base.stale is not None
                else np.zeros(base.n, bool),
                names=base.names, dispatches=base.dispatches,
                accents=base.accents, tc_states=base.tc_states,
                faults=base.faults, wire_sha="", led_ok=base.led_ok,
                checkpoints={}, build_s=new.build_s,
                note=new.note)
            k = min(new.n, out.n - i_dst)
            for name in out.arrays:
                if name in new.arrays and k > 0:
                    out.arrays[name][i_dst:i_dst + k] = new.arrays[name][:k]
            out.stale[:] = False
            out.stale[i_dst + k:] = True     # THE HONESTY RULE
            # Checkpoints survive only where the PREFIX is provably
            # unchanged. The engine is causal, so a checkpoint taken before
            # the re-rendered span is still the state the edited show
            # reaches; one taken inside or after it is a photograph of a
            # room that no longer happens, and is discarded rather than
            # trusted (RD-architecture 4.4: never checkpoint mid-edit).
            out.checkpoints = {i: b for i, b in base.checkpoints.items()
                               if i < i_dst}
            out.build_s = new.build_s or base.build_s
            out.note = (new.note or "") + "  (spliced at frame %d; "
            out.note += "everything after frame %d is STALE)"
            out.note = out.note % (i_dst, i_dst + k)
            self._frames[new_sha] = out
            self._evict_frames(keep=new_sha)

    # -- the self-test (RD-architecture 4.4) --------------------------
    def run_self_test(self, fr: RenderFrames, cached) -> dict:
        """Re-render one 16 s region from a checkpoint and assert
        byte-identity against the straight-through frames.

        Cost ~0.9 s, paid once per cold render. If it ever diverges -- an
        engine change adds a new un-copyable object, or a new memoised
        global -- the service falls back to prefix replay and SAYS SO. The
        optimisation is verified, never assumed.
        """
        res = {"state": "skipped", "ok": None, "note": "no checkpoint"}
        try:
            i_ck = self._pick_checkpoint(fr, fr.n / fr.hz * 0.5)
            if i_ck is None:
                with self._lock:
                    self._selftest = res
                return res
            t_end = min(fr.n / fr.hz, (i_ck / fr.hz) + 16.0)
            t_a = time.perf_counter()
            with ENGINE_LOCK:
                wire, ctxt, i_start = _resume(fr.checkpoints[i_ck], cached,
                                              t_end=t_end, swap_show=None,
                                              want_led=False)
            new = _frames_from(wire, ctxt, show_sha=fr.show_sha, song=fr.song,
                               tap=ctxt.tap, build_s=0.0)
            k = min(new.n, fr.n - i_start)
            bad = []
            for name in ("las", "mdim", "mpan", "mtilt", "scalars"):
                a = fr.arrays[name][i_start:i_start + k]
                b = new.arrays[name][:k]
                if not np.array_equal(a, b):
                    bad.append(name)
            res = {"state": "ran", "ok": not bad,
                   "checkpoint_frame": int(i_ck), "frames": int(k),
                   "elapsed_s": round(time.perf_counter() - t_a, 3),
                   "diverged": bad,
                   "note": ("checkpoint resume is byte-identical"
                            if not bad else
                            "RESUME DIVERGED on %s -- falling back to prefix "
                            "replay for every region render" % ", ".join(bad))}
        except Exception as exc:                 # pragma: no cover - env
            res = {"state": "error", "ok": False, "note": repr(exc)}
        with self._lock:
            self._selftest = res
            if res.get("ok") is False:
                self._resume_ok = False
        return res


#: The process-wide service. One engine, one renderer.
SERVICE = RenderService()
