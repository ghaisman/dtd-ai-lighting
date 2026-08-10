r"""
dmx_calibrate.py — interactive calibration for the moving heads.

The heads are single-white-LED + an 8-slot COLOUR WHEEL (ch8) and a gobo wheel
(ch9), so "colour" is discrete DMX values you must discover on the real fixture.
This tool streams Art-Net continuously (beam on, wheel exposed) and lets you
probe channel values by hand, TAG the ones that look right, and prints a
ready-to-paste MH_COLORS / MH_GOBOS block when you quit.

IMPORTANT: stop soundserver.py and QLC+ first — only one Art-Net source may
drive these channels at once, or they'll fight.

Run:
    python dmx_calibrate.py

Commands (type + Enter):
    c <0-127>     set colour-wheel value (ch8) — watch the beam
    tag <name>    record the CURRENT colour value as <name>  (e.g. tag red)
    g <0-127>     set gobo value (ch9)
    gtag <name>   record the current gobo value as <name>
    csweep        slowly step colour 0→127, printing each value (Ctrl-C to stop)
    gsweep        same for gobo
    s <0-255>     strobe (0=open)  ·  d <0-1> dimmer

  Pan/tilt (values are the RAW mechanical sweep, 0..1, so you see the true range):
    p <0-1>  t <0-1>     set pan / tilt
    p+ p- t+ t- [step]   nudge (default 0.02) — home in on an aim point
    pdeg <0-540>  tdeg <0-180>   set by degrees
    pmin pmax tmin tmax  record the CURRENT pan/tilt as a usable-arc limit
    speed <0-255>        motor-speed channel (ch5) — try 0 vs 255 if moves are laggy

    f <name|all>  drive one head (e.g. f booth1) or all (default)
    show          print current channel values + pan/tilt
    q / quit      blackout + print MH_COLORS / MH_GOBOS / pan-tilt arc to paste

Direction wrong (beam goes opposite the way you expect)? Set MH_PAN_INVERT /
MH_TILT_INVERT = True in config. Beams sweep too far (ceiling/behind)? Record a
tighter pmin/pmax/tmin/tmax so scene 0..1 stays on the floor.
"""
from __future__ import annotations

import sys
import threading
import time

import config as cfg
from dmx.artnet import ArtNetLink
from dmx.fixtures import load_moving_heads, universes_used

if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

_COLOR_CH, _GOBO_CH = 7, 8   # 0-based indices within a head


class Calibrator:
    def __init__(self) -> None:
        self.heads = load_moving_heads()
        if not self.heads:
            raise SystemExit("No moving heads patched (config.DMX_MOVING_HEADS).")
        self.universes = sorted(universes_used(self.heads))
        self.buffers = {u: bytearray(512) for u in self.universes}
        self.link = ArtNetLink(cfg.ARTNET_IP, cfg.ARTNET_PORT)
        self.selected = list(self.heads)           # drive all by default
        self.color_tags: dict[str, int] = {}
        self.gobo_tags: dict[str, int] = {}
        self.pt_limits: dict[str, float] = {}   # pan/tilt min/max recordings
        self._pan = 0.5                          # current RAW mechanical fracs
        self._tilt = 0.5
        self._stop = threading.Event()

        # Start visible: beam open, wheel exposed, mechanical centre, white.
        for h in self.heads:
            h.reset_defaults()
            h.set_dimmer(1.0)
            h.set_strobe(0.0)
            h.set_gobo("open")
            h.set_color(0)
            h.set_pan_raw(0.5)
            h.set_tilt_raw(0.5)
        # Torn frames during edits are harmless here (self-correct next frame),
        # so we skip locking — the sender only reads, we only write.
        self._tx = threading.Thread(target=self._send_loop, daemon=True)

    def _send_loop(self) -> None:
        period = 1.0 / max(1, cfg.DMX_FPS)
        while not self._stop.is_set():
            for h in self.heads:
                h.blit(self.buffers)
            for u in self.universes:
                self.link.send(u, bytes(self.buffers[u]))
            time.sleep(period)

    def start(self) -> None:
        self._tx.start()
        print(f"Streaming Art-Net → {cfg.ARTNET_IP}:{cfg.ARTNET_PORT} "
              f"(universe {self.universes}), {len(self.heads)} heads, beam ON white.")
        print("Type 'help' for commands.")

    # ── Command handling (unit-testable) ──────────────────────────────
    def apply(self, line: str) -> bool:
        """Apply one command; return False to quit."""
        parts = line.strip().split()
        if not parts:
            return True
        cmd, args = parts[0].lower(), parts[1:]
        sel = self.selected

        if cmd in ("q", "quit", "exit"):
            return False
        elif cmd in ("help", "?", "h"):
            print(__doc__)
        elif cmd == "f":
            self._select(args[0] if args else "all")
        elif cmd == "c" and args:
            v = _clampi(args[0], 0, 127)
            for h in sel: h.set_color(v)
            print(f"colour ch8 = {v}")
        elif cmd == "g" and args:
            v = _clampi(args[0], 0, 127)
            for h in sel: h.set_gobo(v)
            print(f"gobo ch9 = {v}")
        elif cmd == "tag" and args:
            v = sel[0].ch[_COLOR_CH]
            self.color_tags[args[0]] = v
            print(f"tagged colour '{args[0]}' = {v}")
        elif cmd == "gtag" and args:
            v = sel[0].ch[_GOBO_CH]
            self.gobo_tags[args[0]] = v
            print(f"tagged gobo '{args[0]}' = {v}")
        elif cmd == "s" and args:
            v = _clampi(args[0], 0, 255)
            for h in sel: h.ch[h.STROBE] = v
            print(f"strobe ch7 = {v}")
        elif cmd in ("speed", "sp") and args:
            v = _clampi(args[0], 0, 255)
            for h in sel: h.set_speed(v)
            print(f"motor speed ch5 = {v}  (try 0 and 255 — one is fast tracking)")
        elif cmd == "d" and args:
            for h in sel: h.set_dimmer(_clampf(args[0]))
            print(f"dimmer = {args[0]}")
        # ── Pan/tilt: RAW mechanical fraction so you see the true sweep ──
        elif cmd == "p" and args:
            self._set_pan(_clampf(args[0]))
        elif cmd == "t" and args:
            self._set_tilt(_clampf(args[0]))
        elif cmd in ("p+", "p-", "t+", "t-"):
            step = _clampf(args[0]) if args else 0.02
            step = step if cmd[1] == "+" else -step
            (self._set_pan if cmd[0] == "p" else self._set_tilt)(
                (self._pan if cmd[0] == "p" else self._tilt) + step)
        elif cmd == "pdeg" and args:
            self._set_pan(_clampf_deg(args[0], cfg.MH_PAN_RANGE_DEG))
        elif cmd == "tdeg" and args:
            self._set_tilt(_clampf_deg(args[0], cfg.MH_TILT_RANGE_DEG))
        elif cmd in ("pmin", "pmax", "tmin", "tmax"):
            frac = self._pan if cmd[0] == "p" else self._tilt
            self.pt_limits[cmd] = round(frac, 4)
            print(f"recorded {cmd} = {frac:.4f}  "
                  f"({frac * (cfg.MH_PAN_RANGE_DEG if cmd[0]=='p' else cfg.MH_TILT_RANGE_DEG):.0f}°)")
        elif cmd == "show":
            for h in sel:
                print(f"  {h.name}: {h.ch}")
            print(f"  pan={self._pan:.3f} tilt={self._tilt:.3f} "
                  f"(raw mechanical fraction)")
        elif cmd in ("csweep", "gsweep"):
            self._sweep(cmd == "csweep")
        else:
            print(f"?  unknown command {line!r} (type 'help')")
        return True

    def _set_pan(self, frac: float) -> None:
        self._pan = max(0.0, min(1.0, frac))
        for h in self.selected: h.set_pan_raw(self._pan)
        print(f"pan = {self._pan:.3f}  ({self._pan * cfg.MH_PAN_RANGE_DEG:.0f}°)")

    def _set_tilt(self, frac: float) -> None:
        self._tilt = max(0.0, min(1.0, frac))
        for h in self.selected: h.set_tilt_raw(self._tilt)
        print(f"tilt = {self._tilt:.3f}  ({self._tilt * cfg.MH_TILT_RANGE_DEG:.0f}°)")

    def _select(self, name: str) -> None:
        if name == "all":
            self.selected = list(self.heads)
            print("driving ALL heads")
            return
        match = [h for h in self.heads if h.name == name]
        if match:
            self.selected = match
            print(f"driving {name}")
        else:
            print(f"no head '{name}'; have {[h.name for h in self.heads]}")

    def _sweep(self, is_color: bool) -> None:
        setter = "set_color" if is_color else "set_gobo"
        print(f"{'colour' if is_color else 'gobo'} sweep 0→127 (Ctrl-C to stop)…")
        try:
            for v in range(0, 128, 4):
                for h in self.selected:
                    getattr(h, setter)(v)
                print(f"  value = {v}")
                time.sleep(1.0)
        except KeyboardInterrupt:
            print(" (stopped)")

    def finish(self) -> None:
        self._stop.set()
        time.sleep(0.1)
        for u in self.universes:                       # blackout frame
            self.link.send(u, bytes(512))
        self.link.close()
        self._print_results()

    def _print_results(self) -> None:
        print("\n" + "=" * 60)
        if self.color_tags:
            print("Paste into config.py:\n\nMH_COLORS = {")
            for name, v in self.color_tags.items():
                print(f'    "{name}": {v},')
            print("}")
        if self.gobo_tags:
            print("\nMH_GOBOS = {")
            for name, v in self.gobo_tags.items():
                print(f'    "{name}": {v},')
            print("}")
        lim = self.pt_limits
        if lim:
            print("\n# pan/tilt usable arc:")
            for cfg_key, rec in (("MH_PAN_MIN", "pmin"), ("MH_PAN_MAX", "pmax"),
                                 ("MH_TILT_MIN", "tmin"), ("MH_TILT_MAX", "tmax")):
                if rec in lim:
                    print(f"{cfg_key} = {lim[rec]}")
        if not (self.color_tags or self.gobo_tags or lim):
            print("No tags recorded.  Use  c <v> + tag <name>,  or move p/t + pmin/pmax.")
        print("=" * 60)

    def run(self) -> None:
        self.start()
        try:
            while True:
                try:
                    line = input("cal> ")
                except (EOFError, KeyboardInterrupt):
                    break
                if not self.apply(line):
                    break
        finally:
            self.finish()


def _clampf_deg(s, range_deg):
    """Degrees → 0..1 fraction of the mechanical range."""
    try:
        return max(0.0, min(1.0, float(s) / float(range_deg)))
    except (ValueError, ZeroDivisionError):
        return 0.5


def _clampi(s, lo, hi):
    try:
        return max(lo, min(hi, int(s)))
    except ValueError:
        return lo


def _clampf(s):
    try:
        return max(0.0, min(1.0, float(s)))
    except ValueError:
        return 0.0


if __name__ == "__main__":
    Calibrator().run()
