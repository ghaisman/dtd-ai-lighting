r"""
dmx_calibrate.py — interactive calibration for the moving heads.

The heads are single-white-LED + an 8-slot COLOUR WHEEL (ch8) and a gobo wheel
(ch9), so "colour" is discrete DMX values you must discover on the real fixture.
This tool streams Art-Net continuously (beam on, wheel exposed) and lets you
probe channel values by hand, TAG the ones that look right, and prints a
ready-to-paste MH_COLORS / MH_GOBOS block when you quit.

TWO FIXTURE PROFILES. The booth line is the 12-ch beam; the middle line over
the dancefloor is a different 11-ch model (SHOW_ARCHITECTURE.md 0.2) whose
wheels have never been seen — MID_COLORS/MID_GOBOS in config are guesses, and
this session is how they stop being guesses. Select a middle head ('f mid1')
and the tool follows THAT profile: 8-bit pan/tilt stepping, colour range 0-139,
gobo 0-127, a focus channel, and a MID_* block printed on quit.

IMPORTANT: stop soundserver.py and QLC+ first — only one Art-Net source may
drive these channels at once, or they'll fight.

Run:
    python dmx_calibrate.py

Commands (type + Enter):
    c <0-127>     set colour-wheel value (ch8; 0-139 on a middle head)
    tag <name>    record the CURRENT colour value as <name>  (e.g. tag red)
    g <0-127>     set gobo value (ch9)
    gtag <name>   record the current gobo value as <name>
    csweep        slowly step colour 0→127, printing each value (Ctrl-C to stop)
    gsweep        same for gobo
    s <0-255>     strobe (0=open)  ·  d <0-1> dimmer

  Pan/tilt (values are the RAW mechanical sweep, 0..1, so you see the true range):
    p <0-1>  t <0-1>     set pan / tilt
    p+ p- t+ t- [step]   nudge (default 0.02; one 8-bit step on a middle head)
    pdeg <0-540>  tdeg <0-180>   set by degrees
    pmin pmax tmin tmax  record the CURRENT pan/tilt as a usable-arc limit
    speed <0-255>        motor-speed channel (ch5) — try 0 vs 255 if moves are laggy

  Middle heads only (11-ch model):
    focus <0-255> focus channel (ch9) — hunt the sharp value, paste as
                  MID_FOCUS_DEFAULT
    fixreset      hold CH11 = 255 for 6 s to factory-reset a locked-up head.
                  Asks for a typed YES. The ONLY path past the fixture class's
                  CH10/CH11 pins, and the only one you want.

  Booth heads only — APRON down-tilt zone (CHOREOGRAPHY.md 8.6):
    tdown         show the capture checklist + what is recorded so far
    tdown aim     record CURRENT pan/tilt as the apron WASH AIM (the beam on
                  the floor strip in front of the booth) -> MH_APRON_TILT
    tdown pl/pr   record CURRENT pan as the strip's left/right edge
                  -> MH_APRON_PAN_LO/HI
    tdown tl/th   record CURRENT tilt as the zone's shallow/deep edge
                  -> MH_APRON_TILT_LO/HI (the band finalize() polices)
    tdown clear   forget all apron recordings
                  'q' prints the MH_APRON_* paste block once all five exist —
                  including MH_APRON_AVAILABLE = True, which is what arms the
                  feature. Until you paste it, APRON stays unavailable.

    f <name|all>  drive one head (e.g. f booth1, f mid1) or all (default)
    show          print current channel values + pan/tilt
    q / quit      blackout + print the MH_* (booth) / MID_* (middle) block

Direction wrong (beam goes opposite the way you expect)? Set MH_PAN_INVERT /
MH_TILT_INVERT = True in config (MID_* for the middle line). Beams sweep too
far (ceiling/behind)? Record a tighter pmin/pmax/tmin/tmax so scene 0..1 stays
on the floor.
"""
from __future__ import annotations

import sys
import threading
import time

import config as cfg
from dmx.artnet import ArtNetLink
from dmx.fixtures import MidMovingHead, load_moving_heads, universes_used

if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

# Function -> class attribute holding its 0-based channel index. The two
# profiles put the same job on different channels, so every label and every
# read goes through the SELECTED head instead of a hard-coded number.
_CH_ATTR = {"color": "COLOR", "gobo": "GOBO", "strobe": "STROBE",
            "speed": "SPEED", "focus": "FOCUS"}
_MID_COLOR_MAX = MidMovingHead.COLOR_MAX     # 140+ = fixture auto colour-cycle
_MID_GOBO_MAX = MidMovingHead.GOBO_MAX
_FIXRESET_S = 6.0            # manual wants CH11 >= 250 held ~5 s; 6 s to spare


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
        # The middle line is a different fixture with its own config keys, so
        # its recordings live in their own stores and print as their own block.
        self.mid_color_tags: dict[str, int] = {}
        self.mid_gobo_tags: dict[str, int] = {}
        self.mid_pt_limits: dict[str, float] = {}
        # APRON down-tilt zone recordings (booth line only) — raw fractions,
        # printed as the MH_APRON_* block on quit (CHOREOGRAPHY.md 8.6).
        self.apron: dict[str, float] = {}
        self._mid_strobe: int | None = None      # last strobe value shown on a
        self._mid_focus: int | None = None       #   middle head (-> MID_*)
        self._pan = 0.5                          # current RAW mechanical fracs
        self._tilt = 0.5
        self._fixreset_until = 0.0               # see _fixreset()
        self._fixreset_heads: list = []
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
            self._poke_fixreset()      # after blit, on purpose — see _fixreset
            for u in self.universes:
                self.link.send(u, bytes(self.buffers[u]))
            time.sleep(period)

    def _poke_fixreset(self) -> None:
        """Write CH11 = 255 straight into the universe buffer while a fixreset
        is armed. It has to happen AFTER blit because MidMovingHead pins CH10
        and CH11 to 0 on its way out — the pin is what stops a stray value from
        resetting a head mid-set, so the bench escape hatch lives out here in
        the tool rather than as a hole in the fixture class."""
        if time.monotonic() >= self._fixreset_until:
            return
        for h in self._fixreset_heads:
            buf = self.buffers.get(h.universe)
            idx = h.addr - 1 + h.RESET
            if buf is not None and 0 <= idx < len(buf):
                buf[idx] = 255

    def start(self) -> None:
        self._tx.start()
        print(f"Streaming Art-Net → {cfg.ARTNET_IP}:{cfg.ARTNET_PORT} "
              f"(universe {self.universes}), {len(self.heads)} heads, beam ON white.")
        mids = [h.name for h in self.heads if isinstance(h, MidMovingHead)]
        if mids:
            print(f"Middle line patched (11-ch model): {', '.join(mids)}.")
            print("  Their CH10 (auto mode) and CH11 (reset) are PINNED to 0 by the")
            print("  fixture class at blit time, so nothing you type here can hand a")
            print("  head to its internal shows or reset it — except 'fixreset',")
            print("  which confirms first. Colour on these runs 0-139 (140+ is the")
            print("  auto colour-cycle), gobo 0-127, and 'focus' drives ch9.")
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
            v = _clampi(args[0], 0, _MID_COLOR_MAX if self._mid_sel() else 127)
            for h in sel: h.set_color(v)
            print(f"colour {self._chname('color')} = {v}")
        elif cmd == "g" and args:
            v = _clampi(args[0], 0, _MID_GOBO_MAX if self._mid_sel() else 127)
            for h in sel: h.set_gobo(v)
            print(f"gobo {self._chname('gobo')} = {v}")
        elif cmd == "tag" and args:
            v = sel[0].ch[sel[0].COLOR]
            self._colors()[args[0]] = v
            print(f"tagged colour '{args[0]}' = {v}")
        elif cmd == "gtag" and args:
            v = sel[0].ch[sel[0].GOBO]
            self._gobos()[args[0]] = v
            print(f"tagged gobo '{args[0]}' = {v}")
        elif cmd == "s" and args:
            v = _clampi(args[0], 0, 255)
            for h in sel: h.ch[h.STROBE] = v
            if self._mid_sel():
                self._mid_strobe = v      # the onset you leave on -> config
            print(f"strobe {self._chname('strobe')} = {v}")
        elif cmd in ("speed", "sp") and args:
            v = _clampi(args[0], 0, 255)
            for h in sel: h.set_speed(v)
            print(f"motor speed {self._chname('speed')} = {v}"
                  f"  (try 0 and 255 — one is fast tracking)")
        elif cmd == "focus" and args:
            self._set_focus(args[0])
        elif cmd == "fixreset":
            self._fixreset()
        elif cmd == "tdown":
            self._tdown(args[0].lower() if args else "")
        elif cmd == "d" and args:
            for h in sel: h.set_dimmer(_clampf(args[0]))
            print(f"dimmer = {args[0]}")
        # ── Pan/tilt: RAW mechanical fraction so you see the true sweep ──
        elif cmd == "p" and args:
            self._set_pan(_clampf(args[0]))
        elif cmd == "t" and args:
            self._set_tilt(_clampf(args[0]))
        elif cmd in ("p+", "p-", "t+", "t-"):
            step = _clampf(args[0]) if args else self._nudge()
            step = step if cmd[1] == "+" else -step
            (self._set_pan if cmd[0] == "p" else self._set_tilt)(
                (self._pan if cmd[0] == "p" else self._tilt) + step)
        elif cmd == "pdeg" and args:
            self._set_pan(_clampf_deg(args[0], self._range_deg("p")))
        elif cmd == "tdeg" and args:
            self._set_tilt(_clampf_deg(args[0], self._range_deg("t")))
        elif cmd in ("pmin", "pmax", "tmin", "tmax"):
            frac = self._pan if cmd[0] == "p" else self._tilt
            self._limits()[cmd] = round(frac, 4)
            print(f"recorded {cmd} = {frac:.4f}  "
                  f"({frac * self._range_deg(cmd[0]):.0f}°)"
                  f"{self._byte_note(cmd[0])}")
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

    # ── Profile switch: the tool follows the SELECTED fixture ─────────
    def _mid_sel(self) -> bool:
        """True when everything selected is a middle head. Ranges, channel
        labels, nudge size and the printed block all follow this — a mixed
        selection ('f all') stays on the booth profile, which is the safe
        subset: 0-127 colour and 0.02 nudges are legal on both models."""
        return bool(self.selected) and all(
            isinstance(h, MidMovingHead) for h in self.selected)

    def _chname(self, what: str) -> str:
        """Human channel number of a function on the current selection."""
        h = self.selected[0] if self.selected else None
        idx = getattr(h, _CH_ATTR[what], None) if h is not None else None
        return f"ch{idx + 1}" if idx is not None else "ch?"

    def _colors(self) -> dict:
        return self.mid_color_tags if self._mid_sel() else self.color_tags

    def _gobos(self) -> dict:
        return self.mid_gobo_tags if self._mid_sel() else self.gobo_tags

    def _limits(self) -> dict:
        return self.mid_pt_limits if self._mid_sel() else self.pt_limits

    def _range_deg(self, axis: str) -> float:
        pan = axis == "p"
        key = ("MID_" if self._mid_sel() else "MH_") + \
              ("PAN_RANGE_DEG" if pan else "TILT_RANGE_DEG")
        return float(getattr(cfg, key, 540.0 if pan else 180.0))

    def _nudge(self) -> float:
        """Default step for p+/t-. The middle heads are 8-bit: anything finer
        than 1/255 does not move them, so the default IS one DMX step."""
        return (1.0 / 255.0) if self._mid_sel() else 0.02

    def _byte_note(self, axis: str) -> str:
        """On an 8-bit head, show which DMX unit you are actually on — an arc
        limit wants to be recorded at a step, not between two."""
        if not self._mid_sel():
            return ""
        h = self.selected[0]
        chan, label = (h.PAN, "ch1") if axis == "p" else (h.TILT, "ch2")
        return f"  [{label} = {h.ch[chan]}]"

    def _set_pan(self, frac: float) -> None:
        self._pan = max(0.0, min(1.0, frac))
        for h in self.selected: h.set_pan_raw(self._pan)
        print(f"pan = {self._pan:.3f}  ({self._pan * self._range_deg('p'):.0f}°)"
              f"{self._byte_note('p')}")

    def _set_tilt(self, frac: float) -> None:
        self._tilt = max(0.0, min(1.0, frac))
        for h in self.selected: h.set_tilt_raw(self._tilt)
        print(f"tilt = {self._tilt:.3f}  ({self._tilt * self._range_deg('t'):.0f}°)"
              f"{self._byte_note('t')}")

    def _set_focus(self, arg: str) -> None:
        """ch9 on the middle heads only — the booth beams have no focus."""
        if not self._mid_sel():
            print("focus is a middle-head channel (ch9); select one first, "
                  "e.g. 'f mid1'")
            return
        v = _clampi(arg, 0, 255)
        for h in self.selected: h.set_focus(v)
        self._mid_focus = v
        print(f"focus {self._chname('focus')} = {v}  "
              f"(paste the sharp one as MID_FOCUS_DEFAULT)")

    # ── APRON down-tilt zone capture (CHOREOGRAPHY.md 8.6) ─────────────
    _APRON_KEYS = {"aim": "MH_APRON_TILT", "pl": "MH_APRON_PAN_LO",
                   "pr": "MH_APRON_PAN_HI", "tl": "MH_APRON_TILT_LO",
                   "th": "MH_APRON_TILT_HI"}

    def _tdown(self, sub: str) -> None:
        """Record the booth-front floor strip in RAW mechanical fractions.

        Booth beams only: the zone is the FRONT line's grammar (lasers are
        never part of down-tilt, and the middle heads have no apron). The
        five recordings become the MH_APRON_* paste block on quit; nothing
        is armed until the user pastes it — the feature ships hard OFF."""
        if self._mid_sel():
            print("tdown is a BOOTH-line capture — select a booth head "
                  "first, e.g. 'f booth1'")
            return
        if sub == "clear":
            self.apron.clear()
            print("apron recordings cleared")
            return
        if sub in self._APRON_KEYS:
            if sub == "aim":
                # the wash aim wants BOTH axes on record: tilt is the
                # config value; pan should sit mid-strip when you take it.
                self.apron["MH_APRON_TILT"] = round(self._tilt, 4)
                print(f"recorded apron AIM tilt = {self._tilt:.4f}  "
                      f"({self._tilt * self._range_deg('t'):.0f}°) — take it "
                      f"with the beam ON the strip, pan mid-strip")
            elif sub in ("pl", "pr"):
                self.apron[self._APRON_KEYS[sub]] = round(self._pan, 4)
                print(f"recorded apron pan edge {sub} = {self._pan:.4f}")
            else:
                self.apron[self._APRON_KEYS[sub]] = round(self._tilt, 4)
                print(f"recorded apron tilt edge {sub} = {self._tilt:.4f}")
        elif sub:
            print("?  tdown subcommands: aim | pl | pr | tl | th | clear")
            return
        have = {k for k in self._APRON_KEYS.values() if k in self.apron}
        missing = [s for s, k in self._APRON_KEYS.items() if k not in have]
        print("APRON capture checklist (dim the beam first — 'd 0.3'):")
        print("  1. sweep the beam onto the floor strip in front of the booth")
        print("  2. 'tdown aim' on the wash aim   3. 'tdown pl'/'tdown pr' at")
        print("     the strip's pan edges         4. 'tdown tl'/'tdown th' at")
        print("     the shallowest/deepest safe tilt (the finalize band)")
        print(f"  recorded: {sorted(have) if have else 'nothing yet'}"
              + (f"  ·  missing: {missing}" if missing else
                 "  ·  COMPLETE — 'q' prints the paste block"))

    def _print_apron(self) -> bool:
        if not self.apron:
            return False
        complete = all(k in self.apron for k in self._APRON_KEYS.values())
        print("\n# ── v4 APRON down-tilt zone (raw mechanical fractions; "
              "CHOREOGRAPHY.md 8.6) ──")
        if complete:
            # normalise edge ordering so the config band is always lo < hi
            plo = min(self.apron["MH_APRON_PAN_LO"],
                      self.apron["MH_APRON_PAN_HI"])
            phi = max(self.apron["MH_APRON_PAN_LO"],
                      self.apron["MH_APRON_PAN_HI"])
            tlo = min(self.apron["MH_APRON_TILT_LO"],
                      self.apron["MH_APRON_TILT_HI"])
            thi = max(self.apron["MH_APRON_TILT_LO"],
                      self.apron["MH_APRON_TILT_HI"])
            print("MH_APRON_AVAILABLE = True   # arms the feature — review "
                  "the values before pasting")
            print(f"MH_APRON_PAN_LO = {plo}")
            print(f"MH_APRON_PAN_HI = {phi}")
            print(f"MH_APRON_TILT_LO = {tlo}")
            print(f"MH_APRON_TILT_HI = {thi}")
            print(f"MH_APRON_TILT = {self.apron['MH_APRON_TILT']}")
        else:
            print("# INCOMPLETE capture — APRON stays unavailable. Recorded:")
            for k in sorted(self.apron):
                print(f"#   {k} = {self.apron[k]}")
            print("# re-run tdown for the missing edges; do NOT set "
                  "MH_APRON_AVAILABLE = True on a partial zone.")
        return True

    def _fixreset(self) -> None:
        """Factory-reset a locked-up middle head: CH11 = 255 held 6 s.

        This is the one legitimate reason to reach that channel, so it is the
        one thing here that gets past MidMovingHead's blit-time pin — via the
        universe buffer (see _poke_fixreset), never by weakening the fixture.
        The head goes dark, re-homes, and drops whatever you were showing."""
        sel = [h for h in self.selected if isinstance(h, MidMovingHead)]
        if not sel:
            print("fixreset is for the middle heads only — select one, "
                  "e.g. 'f mid1'")
            return
        names = ", ".join(h.name for h in sel)
        print(f"!! FIXTURE RESET on {names}: CH11 = 255 held {_FIXRESET_S:.0f} s.")
        print("   The head will go dark, re-home, and forget the look you had up.")
        try:
            answer = input("   type YES to confirm: ").strip()
        except (EOFError, KeyboardInterrupt):
            answer = ""
        if answer != "YES":
            print("   aborted.")
            return
        self._fixreset_heads = sel
        self._fixreset_until = time.monotonic() + _FIXRESET_S
        print("   holding CH11 = 255 ", end="", flush=True)
        try:
            while time.monotonic() < self._fixreset_until:
                time.sleep(0.5)
                print(".", end="", flush=True)
        finally:
            # Releasing is not optional: the next blit re-pins CH11 to 0 only
            # once we stop poking it, so Ctrl-C must land here too.
            self._fixreset_until = 0.0
            self._fixreset_heads = []
        print(" released — the head re-homes on its own.")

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
        # The middle head's colour wheel has slots all the way to 139; its gobo
        # wheel stops at 127 like the booth head's. Past either, the fixture
        # starts cycling on its own clock — which is why set_color/set_gobo
        # clamp there too, and why the sweep stops where it does.
        hi = _MID_COLOR_MAX if (is_color and self._mid_sel()) else 127
        print(f"{'colour' if is_color else 'gobo'} sweep 0→{hi} "
              f"(Ctrl-C to stop)…")
        try:
            for v in range(0, hi + 1, 4):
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
        wrote = self._print_block("MH", self.color_tags, self.gobo_tags,
                                  self.pt_limits)
        # Whatever was recorded against the middle line prints as its own
        # block: same shape, MID_* keys, plus the two channels the booth heads
        # do not have. A session that touched both lines gets both blocks.
        wrote = self._print_block("MID", self.mid_color_tags,
                                  self.mid_gobo_tags, self.mid_pt_limits) or wrote
        wrote = self._print_apron() or wrote
        if not wrote:
            print("No tags recorded.  Use  c <v> + tag <name>,  or move p/t + pmin/pmax.")
        print("=" * 60)

    def _print_block(self, prefix: str, colors: dict, gobos: dict,
                     limits: dict) -> bool:
        """One profile's paste-ready config. Returns False if it had nothing."""
        extras = []
        if prefix == "MID":
            # Not tags but the values you left the fixture showing: the strobe
            # onset you stopped at IS MID_STROBE_MIN, the focus you stopped at
            # IS MID_FOCUS_DEFAULT.
            if self._mid_strobe is not None:
                extras.append(("MID_STROBE_MIN", self._mid_strobe))
            if self._mid_focus is not None:
                extras.append(("MID_FOCUS_DEFAULT", self._mid_focus))
        if not (colors or gobos or limits or extras):
            return False
        if colors:
            print(f"Paste into config.py:\n\n{prefix}_COLORS = {{")
            for name, v in colors.items():
                print(f'    "{name}": {v},')
            print("}")
        if gobos:
            print(f"\n{prefix}_GOBOS = {{")
            for name, v in gobos.items():
                print(f'    "{name}": {v},')
            print("}")
        if limits:
            print("\n# pan/tilt usable arc:")
            for cfg_key, rec in ((f"{prefix}_PAN_MIN", "pmin"),
                                 (f"{prefix}_PAN_MAX", "pmax"),
                                 (f"{prefix}_TILT_MIN", "tmin"),
                                 (f"{prefix}_TILT_MAX", "tmax")):
                if rec in limits:
                    print(f"{cfg_key} = {limits[rec]}")
        if extras:
            print("\n# channels the booth heads do not have:")
            for key, v in extras:
                print(f"{key} = {v}")
        return True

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
