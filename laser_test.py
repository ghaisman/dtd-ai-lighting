r"""
laser_test.py — interactive bench tool for the two ZQ03251 lasers.

These units have NO dimmer and NO shutter: DMX channel 1 is a hard on/off
switch. So unlike the movers, "try a value and see" is not a harmless act —
which is why this tool starts DARK (all-zero frames streaming so the units are
held, not free-running), refuses to emit until you literally type ARM, and
zeroes the universe on every exit path including Ctrl-C.

It exists to answer the two questions the manufacturer's manual cannot:

  1. WHICH END OF CH14 IS UP? The vertical-position range is 0-127 but the
     manual mislabels it, and it depends on how the unit is hung. 'ycal' walks
     you through it and prints a paste-ready LASER_Y_MIN / LASER_Y_MAX /
     LASER_Y_INVERT block for config.py — the safe band the show clamps into.
  2. WHAT HAPPENS WHEN THE DMX STOPS? Some of these clones go dark, some hold
     the last frame, some fall back to SOUND-ACTIVE and start scanning on their
     own. 'loss' runs that test and tells you what the answer means for how you
     shut the show down. Until you have run it, treat the lasers as if they will
     free-run: power them from a switched outlet you can kill.

IMPORTANT: stop soundserver.py and close QLC+ first — only ONE Art-Net source
may drive the adapter at a time, or the two senders fight and the fixture sees
interleaved frames (worst case: our CH1=0 frames lose to somebody else's).

Run:
    python laser_test.py

Commands (type + Enter; every prompt defaults to the SAFE answer):
    arm             type-to-confirm prompt; emission stays off unless you type ARM
    disarm          CH1 forced to 0 again (also: 'panic')
    sel l|r|both    choose which unit the commands drive (default both)

    on / off        CH1 on (needs arm) / off
    strobe <hz>     CH1 gate-strobe, 0 = off (capped at LASER_STROBE_MAX_HZ)
    color <name|0-255> [flow]   CH2 colour + CH3 flow speed
                    names: white red blue pink cyan yellow green
    group <geo|edge|dots|anim1|anim2> [sel 0-1]   CH4 group + CH5 pattern
    pattern <0-1>   CH5 pattern select only
    size <0-1>      CH8 pattern size
    pos <x 0-1> <y 0-1>   CH13/CH14 manual position (y inside the SAFE BAND)
    y <0-127>       raw CH14 (clamped to the safe band unless you are in ycal)
    angle <0-1>     CH10 static rotation      rot <0-1> [ccw]   CH10 spin speed
    wave <0-1>      CH15 X wave               draw <0-255>      CH16 gradual draw
    ch <1-16> <0-255>   raw channel poke (the blit gate still clamps 1/11/14)

    ycal            guided CH14 orientation + safe-band capture -> config block
    loss            guided DMX-signal-loss test (stop the stream and watch)
    stream on|off   start/stop sending (that is what 'loss' toggles)
    show            print set vs actually-sent channel values
    q / quit        all-zero frames, then exit

BEFORE YOU ARM: aim both units at a wall or ceiling ABOVE head height, clear the
room downrange, remove mirrors/glass from the beam path, and wear the glasses.
The show's safety band exists so cues cannot point output at people — this tool
can temporarily open that band (inside ycal only) so you can measure it.
"""
from __future__ import annotations

import signal
import sys
import threading
import time

import config as cfg
from dmx.artnet import ArtNetLink
from dmx.laser import FIXED_COLORS, GROUP_BANDS, load_lasers

if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

_TX_FPS = 30                 # bench refresh; DMX only needs continuity here
_ARM_WORD = "ARM"

_BANNER = """\
==============================================================
 ZQ03251 LASER BENCH  -  starts DARK, arming is opt-in
--------------------------------------------------------------
 Close soundserver.py AND QLC+ first: only ONE Art-Net source
 may drive the adapter, or your CH1=0 frames can lose a race.
 Aim both units ABOVE head height before you type 'arm'.
==============================================================\
"""


class LaserBench:
    def __init__(self) -> None:
        self.lasers = load_lasers()
        if not self.lasers:
            raise SystemExit("No lasers patched (config.DMX_LASERS).")
        self.universes = sorted({las.universe for las in self.lasers})
        self.buffers = {u: bytearray(512) for u in self.universes}
        self.link = ArtNetLink(cfg.ARTNET_IP, cfg.ARTNET_PORT)
        self.selected = list(self.lasers)          # drive both by default
        self.armed = False
        self.strobe_hz = 0.0
        self.streaming = True
        self._stop = threading.Event()
        self._finished = False

        for las in self.lasers:
            las.reset_defaults()                   # all 16 channels 0 = dark
            las.armed = False
            las.emit_ok = False
        # Torn frames during edits are harmless (they self-correct next frame),
        # so we skip locking — the sender only reads, we only write.
        self._tx = threading.Thread(target=self._send_loop, daemon=True,
                                    name="laser-tx")

    # ── Art-Net stream ────────────────────────────────────────────────
    def _send_loop(self) -> None:
        period = 1.0 / _TX_FPS
        while not self._stop.is_set():
            if self.streaming:
                now = time.perf_counter()
                for las in self.lasers:
                    if self.strobe_hz > 0.0:
                        las.strobe(self.strobe_hz, now)
                    las.blit(self.buffers)         # the gate runs every frame
                for u in self.universes:
                    self.link.send(u, bytes(self.buffers[u]))
            time.sleep(period)

    def start(self) -> None:
        self._tx.start()
        print(f"Streaming Art-Net -> {cfg.ARTNET_IP}:{cfg.ARTNET_PORT} "
              f"(universe {self.universes}) at {_TX_FPS} fps, ALL ZEROS.")
        for las in self.lasers:
            print(f"  {las.name}: addr {las.addr} (ch {las.addr}-{las.addr + 15}), "
                  f"universe {las.universe}, mirror={las.mirror}")
        print("Set both units to CHND = CH 16 on their panel, DMX mode (not "
              "sound-active / auto).")
        print("Lasers are DARK and DISARMED. Type 'help' for commands, 'arm' "
              "when the room is clear.")

    # ── Arming ────────────────────────────────────────────────────────
    def _set_armed(self, armed: bool, quiet: bool = False) -> None:
        self.armed = bool(armed)
        for las in self.lasers:
            las.armed = self.armed
            las.emit_ok = self.armed
        if not self.armed:
            self.strobe_hz = 0.0
            for las in self.lasers:
                las.on(False)
        if not quiet:
            print("*** ARMED - emission enabled ***" if self.armed
                  else "disarmed - CH1 forced to 0")

    def _arm_prompt(self) -> None:
        print("SAFETY CHECK before arming:")
        print("  - both units aimed at a wall/ceiling ABOVE every head in the room")
        print("  - nobody downrange, no mirrors or glass in the beam path")
        print("  - laser glasses on, hand on the power switch")
        ans = _ask(f"Type {_ARM_WORD} to enable emission (anything else cancels)",
                   "")
        if ans != _ARM_WORD:
            print("not armed (safe default).")
            return
        self._set_armed(True)

    # ── Command handling ──────────────────────────────────────────────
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
        elif cmd == "arm":
            self._arm_prompt()
        elif cmd in ("disarm", "panic", "dark"):
            self._set_armed(False)
        elif cmd in ("sel", "f"):
            self._select(args[0] if args else "both")
        elif cmd == "on":
            if not self.armed:
                print("not armed - type 'arm' first (CH1 stays 0 until then).")
            else:
                for las in sel:
                    las.on(True)
                print("CH1 = on")
        elif cmd == "off":
            # ALL units, not just `sel`. The gate-strobe is global (_send_loop
            # drives every laser from self.strobe_hz) and nothing rewrites CH1
            # once it is back to 0, so an `off` limited to the selection left a
            # deselected unit latched on whatever the last strobe frame wrote —
            # emitting at full output, forever, while the tool printed CH1 = 0.
            # `off` is the command for stopping emission WITHOUT disarming, so
            # it is the one that must not have a blind spot.
            self.strobe_hz = 0.0
            for las in self.lasers:
                las.on(False)
            print("CH1 = 0 (both units, gate-strobe cleared)")
        elif cmd == "strobe" and args:
            self.strobe_hz = max(0.0, _clampf(args[0], 0.0, 40.0))
            if self.strobe_hz <= 0.0:
                # "0 = off" per the command help — and over every unit, for the
                # same reason `off` is.
                for las in self.lasers:
                    las.on(False)
                print("gate-strobe off, CH1 = 0 (both units)")
            else:
                print(f"gate-strobe = {self.strobe_hz:.1f} Hz requested "
                      f"(fixture caps at LASER_STROBE_MAX_HZ)")
        elif cmd in ("color", "col") and args:
            val = FIXED_COLORS.get(args[0].lower())
            if val is None:
                val = _clampi(args[0], 0, 255)
            flow = _clampi(args[1], 0, 255) if len(args) > 1 else 0
            for las in sel:
                las.color(val, flow)
            print(f"CH2 colour = {val}, CH3 flow = {flow}  "
                  f"(names: {' '.join(sorted(FIXED_COLORS))})")
        elif cmd in ("group", "g") and args:
            g = args[0].lower()
            if g not in GROUP_BANDS:
                print(f"groups: {' '.join(GROUP_BANDS)}")
            else:
                s = _clampf(args[1], 0.0, 1.0) if len(args) > 1 else 0.0
                for las in sel:
                    las.pattern(g, s)
                print(f"CH4 group = {g} {GROUP_BANDS[g]}, CH5 sel = {s:.2f}")
        elif cmd in ("pattern", "pat") and args:
            v = int(_clampf(args[0], 0.0, 1.0) * 255)
            for las in sel:
                las.ch[las.PATTERN] = v
            print(f"CH5 pattern = {v}")
        elif cmd == "size" and args:
            v = _clampf(args[0], 0.0, 1.0)
            for las in sel:
                las.size(v)
            print(f"CH8 size = {v:.2f}")
        elif cmd == "pos" and len(args) >= 2:
            x, y = _clampf(args[0], 0.0, 1.0), _clampf(args[1], 0.0, 1.0)
            for las in sel:
                las.pos(x, y)
            print(f"CH13/CH14 = ({x:.2f}, {y:.2f}) normalized; y maps into the "
                  f"safe band, x mirrors on the right unit")
        elif cmd == "y" and args:
            v = _clampi(args[0], 0, 127)
            for las in sel:
                las.set_y_raw(v)
            print(f"CH14 raw = {v} -> sent {sel[0].ch[sel[0].POS_Y]} "
                  f"(clamped to the safe band; use 'ycal' to measure it)")
        elif cmd == "angle" and args:
            v = _clampf(args[0], 0.0, 1.0)
            for las in sel:
                las.rotate_angle(v)
            print(f"CH10 angle = {v:.2f} (mirrored unit takes 1-v)")
        elif cmd == "rot" and args:
            v = _clampf(args[0], 0.0, 1.0)
            ccw = len(args) > 1 and args[1].lower().startswith("c")
            for las in sel:
                las.rotate_speed(v, ccw=ccw)
            print(f"CH10 spin = {v:.2f} {'CCW' if ccw else 'CW'} "
                  f"(mirrored unit spins the other way)")
        elif cmd == "wave" and args:
            v = _clampf(args[0], 0.0, 1.0)
            for las in sel:
                las.wave(v)
            print(f"CH15 wave = {v:.2f}")
        elif cmd == "draw" and args:
            v = _clampi(args[0], 0, 255)
            for las in sel:
                las.draw(v)
            print(f"CH16 draw = {v}")
        elif cmd == "ch" and len(args) >= 2:
            num = _clampi(args[0], 0, 999)
            if not 1 <= num <= 16:
                print("channel must be 1-16 (this fixture is 16-ch mode)")
            else:
                val = _clampi(args[1], 0, 255)
                for las in sel:
                    las.ch[num - 1] = val
                print(f"ch{num} = {val}  (blit still gates CH1 and clamps "
                      f"CH11/CH14 + speed channels)")
        elif cmd == "stream" and args:
            self.streaming = args[0].lower() in ("on", "1", "start", "true")
            print("streaming ON" if self.streaming else
                  "streaming OFF - the fixture is now on its own (see 'loss')")
        elif cmd == "ycal":
            self.y_calibrate()
        elif cmd in ("loss", "losstest"):
            self.loss_test()
        elif cmd == "show":
            self._show()
        else:
            print(f"?  unknown command {line!r} (type 'help')")
        return True

    def _select(self, which: str) -> None:
        which = which.lower()
        if which in ("both", "all", "lr"):
            self.selected = list(self.lasers)
        elif which in ("l", "left", "laser_l"):
            self.selected = [self.lasers[0]]
        elif which in ("r", "right", "laser_r"):
            self.selected = [self.lasers[-1]]
        else:
            match = [x for x in self.lasers if x.name == which]
            if not match:
                print(f"no laser '{which}'; have "
                      f"{[x.name for x in self.lasers]} (or l / r / both)")
                return
            self.selected = match
        print(f"driving {[x.name for x in self.selected]}")

    def _show(self) -> None:
        print(f"  armed={self.armed}  streaming={self.streaming}  "
              f"strobe={self.strobe_hz:.1f} Hz")
        for las in self.lasers:
            mark = "*" if las in self.selected else " "
            start = las.addr - 1
            sent = list(self.buffers[las.universe][start:start + 16])
            print(f" {mark}{las.name} addr {las.addr} mirror={las.mirror} "
                  f"cal_unlocked={las.cal_unlocked}")
            print(f"     set : {list(las.ch[:16])}")
            print(f"     sent: {sent}")

    # ── Guided CH14 orientation + safe-band capture ───────────────────
    def y_calibrate(self) -> None:
        """Find which end of CH14's 0-127 manual range is UP, then record the
        band the show is allowed to use. This is the one place the config safe
        band is temporarily opened — you cannot measure a band you cannot leave."""
        if not self.armed:
            print("ARM first (type 'arm') - you need to see the output for this.")
            return
        print("This opens the CH14 safe band to the FULL manual range (0-127,")
        print("never the 128-255 auto-move band) so you can see both extremes.")
        print("Output may sweep well below where the show would ever put it.")
        if _ask("Beams on a wall/ceiling, room CLEAR downrange? type YES",
                "no") != "YES":
            print("aborted (safe default).")
            return

        for las in self.lasers:
            las.cal_unlocked = True
            las.reset_defaults()
            las.color(FIXED_COLORS["white"], 0)
            las.pattern("geo", 0.02)
            las.size(0.45)
            las.pos(0.5, 0.5)
            las.on(True)
        try:
            self._y_raw_all(0)
            print("CH14 = 0. Where is the output pointing?")
            a = _ask("[u]p / [d]own / [s]ame level / [a]bort", "a")[:1].lower()
            if a not in ("u", "d", "s"):
                print("aborted (safe default).")
                return
            self._y_raw_all(127)
            print("CH14 = 127. And now?")
            b = _ask("[u]p / [d]own / [s]ame level / [a]bort", "a")[:1].lower()
            if b not in ("u", "d", "s"):
                print("aborted (safe default).")
                return
            invert = (a == "u") or (b == "d")
            if a == b:
                print("WARNING: both ends looked the same - CH14 may not be the "
                      "vertical axis on this unit, or the pattern is too small "
                      "to read. Re-check before trusting the numbers below.")
            print(f"-> 0 = {'UP' if invert else 'DOWN'}, so LASER_Y_INVERT = {invert}")
            print("   (with invert applied, the show's y=1.0 always means UP)")

            print("")
            print("Now capture the SAFE BAND - the raw CH14 values the show is")
            print("allowed to use. Walk the output to the LOWEST point you are")
            print("happy for it to EVER reach (still clearly above every head,")
            print("with the fan's full spread above them) and mark it 'lo'; then")
            print("the highest useful point and mark it 'hi'.")
            print("  +[n] / -[n]  nudge (default 4)   =<v>  jump   lo / hi  mark")
            print("  done  finish and print the config block   abort  discard")
            cur = 127
            self._y_raw_all(cur)
            marks: dict[str, int] = {}
            while True:
                cmd = _ask(f"ycal (CH14={cur}) [+n|-n|=v|lo|hi|done|abort]",
                           "abort").lower()
                if cmd in ("abort", "a", ""):
                    print("ycal aborted - nothing recorded.")
                    return
                if cmd in ("done", "d"):
                    break
                if cmd.startswith("="):
                    cur = _clampi(cmd[1:], 0, 127)
                    self._y_raw_all(cur)
                elif cmd.startswith("+") or cmd.startswith("-"):
                    step = _clampi(cmd[1:], 1, 127) if len(cmd) > 1 else 4
                    cur = max(0, min(127, cur + (step if cmd[0] == "+" else -step)))
                    self._y_raw_all(cur)
                elif cmd in ("lo", "hi"):
                    marks[cmd] = cur
                    print(f"marked {cmd} = {cur}")
                else:
                    print("  +n / -n / =v / lo / hi / done / abort")
            if "lo" not in marks or "hi" not in marks:
                print("both 'lo' and 'hi' must be marked - nothing recorded.")
                return
            lo, hi = sorted((marks["lo"], marks["hi"]))
            print("")
            print("=" * 60)
            print("# paste into config.py (Lasers block) - bench-measured:")
            print(f"LASER_Y_MIN = {lo}")
            print(f"LASER_Y_MAX = {hi}")
            print(f"LASER_Y_INVERT = {invert}")
            print("=" * 60)
            print("Every cue's y (0..1) now maps only into that band, and blit()")
            print("re-clamps it, so no cue can aim below the point you marked.")
        finally:
            for las in self.lasers:
                las.on(False)
                las.cal_unlocked = False          # band locked again
                las.reset_defaults()
            print("ycal finished - safe band re-locked, lasers dark.")

    def _y_raw_all(self, v: int) -> None:
        for las in self.lasers:
            las.set_y_raw(v)
        time.sleep(0.15)                          # let a few frames go out

    # ── Guided DMX-loss behaviour test ────────────────────────────────
    def loss_test(self) -> None:
        """Stop sending and watch. The answer decides how the show may be shut
        down — and whether these units need a switched outlet."""
        print("DMX-LOSS TEST - what does the unit do when Art-Net stops?")
        print("We will emit a small pattern, then stop sending entirely.")
        print("Watch the unit for ~15 s: does it go dark, freeze the last frame,")
        print("or start moving on its own (sound-active / auto fallback)?")
        if not self.armed:
            print("ARM first (type 'arm') - the test needs visible output.")
            return
        if _ask("Room clear, beams above head height? type GO", "no") != "GO":
            print("cancelled (safe default).")
            return

        for las in self.lasers:
            las.reset_defaults()
            las.color(FIXED_COLORS["green"], 0)
            las.pattern("geo", 0.10)
            las.size(0.35)
            las.pos(0.5, 0.9)
            las.on(True)
        time.sleep(1.0)
        print("Emitting. Stopping the Art-Net stream NOW - watch the unit.")
        self.streaming = False
        try:
            ans = _ask("What did it do? [d]ark / [h]old last frame / "
                       "[a]nimating on its own / [c]ancel", "c")[:1].lower()
        finally:
            for las in self.lasers:               # dark BEFORE we resume sending
                las.on(False)
                las.reset_defaults()
            for u in self.universes:
                self.buffers[u] = bytearray(512)
            self.streaming = True
        print("stream resumed with all-zero frames.")

        print("=" * 60)
        if ans == "d":
            print("RESULT: goes DARK on signal loss - the good case.")
            print("  Stopping soundserver (or losing the network) blanks the")
            print("  lasers by itself. Still send a blackout frame on exit, but")
            print("  you do not need a switched outlet to be safe.")
        elif ans == "h":
            print("RESULT: HOLDS the last frame - it keeps emitting whatever was")
            print("  on CH1 when the packets stopped.")
            print("  Operationally: NEVER kill the sender while emitting. Blackout")
            print("  first (PANIC / disarm, CH1=0 for a second), then stop. A crash")
            print("  or a dropped network link WILL leave a live beam - so power")
            print("  these from a switched outlet you can reach.")
        elif ans == "a":
            print("RESULT: falls back to SOUND-ACTIVE / AUTO - the dangerous case.")
            print("  With no DMX it scans on its own, ignoring our safe band, and")
            print("  it can aim anywhere including at the crowd.")
            print("  Operationally: ALWAYS leave the show running while the lasers")
            print("  have power, and power them from a switched outlet (or a DMX")
            print("  relay) that you kill BEFORE you stop soundserver. Record this")
            print("  in DMX.md - it changes the shutdown procedure for the rig.")
        else:
            print("cancelled - nothing recorded.")
        print("=" * 60)

    # ── Shutdown ──────────────────────────────────────────────────────
    def finish(self, quiet: bool = False) -> None:
        """Idempotent: park dark, send several all-zero frames, close the link."""
        if self._finished:
            return
        self._finished = True
        self.strobe_hz = 0.0
        self._set_armed(False, quiet=True)
        for las in self.lasers:
            las.reset_defaults()
            las.cal_unlocked = False
        self._stop.set()
        time.sleep(0.1)
        for u in self.universes:
            self.buffers[u] = bytearray(512)
        for _ in range(5):                        # a few frames so it latches
            for u in self.universes:
                self.link.send(u, bytes(512))
            time.sleep(0.02)
        self.link.close()
        if not quiet:
            print("\nall-zero frames sent; lasers dark. bye.")

    def run(self) -> None:
        self.start()
        try:
            while True:
                try:
                    line = input("laser> ")
                except (EOFError, KeyboardInterrupt):
                    break
                if not self.apply(line):
                    break
        finally:
            self.finish()


# ── Input helpers — every default is the safe answer ──────────────────
def _ask(prompt: str, default: str = "") -> str:
    try:
        s = input(f"{prompt} [{default or 'cancel'}]: ")
    except (EOFError, KeyboardInterrupt):
        return default
    return s.strip() or default


def _clampi(s, lo: int, hi: int) -> int:
    try:
        v = int(str(s).strip())
    except (TypeError, ValueError):
        return lo
    return lo if v < lo else hi if v > hi else v


def _clampf(s, lo: float = 0.0, hi: float = 1.0) -> float:
    try:
        v = float(str(s).strip())
    except (TypeError, ValueError):
        return lo
    return lo if v < lo else hi if v > hi else v


def main() -> int:
    print(_BANNER)
    bench = LaserBench()

    def _sigint(_signum, _frame):
        bench.finish(quiet=True)                  # zero the universe first
        print("\nCtrl-C: all-zero frames sent; lasers dark.")
        raise SystemExit(130)

    try:
        signal.signal(signal.SIGINT, _sigint)
    except (ValueError, OSError):                 # not the main thread / no SIGINT
        pass
    bench.run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
