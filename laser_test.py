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
    ch <1-16> <0-255>   raw channel poke. The blit gate still binds: CH1 is
                    gated AND rate-limited AND normalised to 0/235, CH11 and
                    CH14 are band-clamped, CH12 and CH13 are held out of
                    their auto/speed bands, CH6/CH9 are pinned at 0-1/0 and
                    CH4 can never reach an anim clipart group

    ycal            guided CH14 orientation + safe-band capture -> config block
    loss            guided DMX-signal-loss test (stop the stream and watch)
    stream on|off   start/stop sending (that is what 'loss' toggles)
    show            print set vs actually-sent channel values
    q / quit        all-zero frames, then exit

v4 bench-verify session (CHOREOGRAPHY 8.5 / RB — run all five, then 'tags'):
    circle          find the CIRCLE pattern byte in the geo group (M5/M10)
    drawtest        walk the CH16 gradual-draw bands (M6 write-on)
    extent          ROTATION EXTENT TEST: measure how far a rotated pattern
                    reaches below its CH14 centre -> the extent-rule table
    yfliptest       CH12 jump-cut cleanliness (M11)
    whiptest        M2 beam-whip smoothness (CH13 stepped ~5 bytes/frame)
    tags            print the LASER_PATTERN_TAGS / LASER_EXTENT_RULE paste
                    block for config.py

v4.4 bench-verify additions (RB2 — the gradient license + carrier swap):
    segtest         CH2 16/32-seg READABILITY on the line: walk bytes
                    153/186/232 at sizes 0.40/0.55/0.80 with forward flow;
                    nudge the band centres, tag seg16_color/seg32_color
    carrier         beat_step's NEW edge-fan carrier: step the 4 mirrored
                    (x, angle) pose marks with the accent pop, eyeball the
                    swap that retired the geo 0.50 "weird shape" byte

RL note-resolution session (RL-BRIEF §4.7 / RL-fixture-envelope §8.3) — the
four measurements the authored laser engine is BLOCKED on. Until they run,
dmx/laser_authored.py refuses the bytes they cover, by name, with a reason:
    bench           print exactly what the engine refuses right now and why
                    (no emission — safe to run before you arm)
    wheel [grp]     FULL CH5 SWEEP of a graphics group: walk 0-255, name and
                    tag every distinct shape you can see. This is the single
                    thing that unlocks per-note PATTERN CHOPPING — we own 4
                    bytes of a 768-value legal space today
    chop            PATTERN-SWITCH GLITCH: alternate two CH5 bytes at 1/4,
                    1/8 and 1/16 and watch for mid-scan tearing. This one
                    unknown decides whether T7 is a primitive or a mistake
    gatetest        CH1 legibility at 2 / 3 / 4 frames — confirms the 50 ms
                    authoring floor on THIS clone through the real
                    rate-limited gate_pulse() path
    steptest        CH13 / CH14 / CH10-angle stepping visibility at the
                    show's own frame rate — sets the travel budgets for the
                    wipe (P6), the flyover (P7) and the angle sweep (P8)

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

# The bench streams at the SHOW's own frame rate, not a convenience rate:
# 'gatetest' and 'steptest' measure what 2 frames and N bytes/frame look
# like, and those answers are only worth having at the cadence the show
# will actually run (config.DMX_FPS). DMX512 tops out near 44 Hz.
_TX_FPS = max(1, min(44, int(getattr(cfg, "DMX_FPS", 40) or 40)))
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
        # v4 bench-verify results (CHOREOGRAPHY 8.5): seeded from config so a
        # partial session refines rather than resets; 'tags' prints the
        # paste block.
        self.tags = dict(getattr(cfg, "LASER_PATTERN_TAGS", {}) or {})
        self.extent_rows = None                    # measured (dev_hi, hs) rows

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
                print(f"ch{num} = {val}  (blit still gates + rate-limits "
                      f"CH1 and clamps CH4/6/9/11/12/13/14 + speeds)")
        elif cmd == "stream" and args:
            self.streaming = args[0].lower() in ("on", "1", "start", "true")
            print("streaming ON" if self.streaming else
                  "streaming OFF - the fixture is now on its own (see 'loss')")
        elif cmd == "ycal":
            self.y_calibrate()
        elif cmd in ("loss", "losstest"):
            self.loss_test()
        elif cmd == "circle":
            self.circle_tag()
        elif cmd == "drawtest":
            self.draw_test()
        elif cmd == "extent":
            self.extent_test()
        elif cmd == "yfliptest":
            self.yflip_test()
        elif cmd == "whiptest":
            self.whip_test()
        elif cmd == "segtest":
            self.seg_test()
        elif cmd == "carrier":
            self.carrier_test()
        elif cmd == "bench":
            self.bench_status()
        elif cmd == "wheel":
            self.wheel_sweep(args[0] if args else "")
        elif cmd == "chop":
            self.chop_test()
        elif cmd in ("gatetest", "gate"):
            self.gate_test()
        elif cmd == "steptest":
            self.step_test()
        elif cmd == "tags":
            self.print_tags()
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

    # ══════════════════════════════════════════════════════════════════
    # v4 bench-verify session (CHOREOGRAPHY 8.5 / RB) — every result lands
    # in self.tags / self.extent_rows; 'tags' prints the config paste block.
    # ══════════════════════════════════════════════════════════════════
    def _need_armed(self) -> bool:
        if not self.armed:
            print("ARM first (type 'arm') - you need to see the output.")
            return False
        return True

    def circle_tag(self) -> None:
        """Find the CIRCLE/ellipse byte in the geo group — the pattern M5's
        cone bloom and the drop variant ring depend on. Every select on this
        clone wheel is an unknown; only what YOU see counts."""
        if not self._need_armed():
            return
        sel = _clampi(int(float(self.tags.get("circle_sel", 0.28)) * 255),
                      0, 255)
        for las in self.selected:
            las.reset_defaults()
            las.color(FIXED_COLORS["green"], 0)
            las.pattern("geo", sel / 255.0)
            las.size(0.5)
            las.pos(0.5, 0.75)
            las.on(True)
        print("Sweeping CH5 inside the geo group. Find the CIRCLE (a closed")
        print("ring/ellipse — NOT the line, NOT a fan).")
        print("  +[n] / -[n]  nudge (default 4)   =<v>  jump   mark   abort")
        try:
            while True:
                c = _ask("circle (CH5=%d, sel=%.3f) [+n|-n|=v|mark|abort]"
                         % (sel, sel / 255.0), "abort").lower()
                if c in ("abort", "a", ""):
                    print("circle aborted - nothing recorded.")
                    return
                if c in ("mark", "m"):
                    break
                if c.startswith("="):
                    sel = _clampi(c[1:], 0, 255)
                elif c.startswith("+") or c.startswith("-"):
                    step = _clampi(c[1:], 1, 255) if len(c) > 1 else 4
                    sel = max(0, min(255, sel + (step if c[0] == "+"
                                                 else -step)))
                else:
                    print("  +n / -n / =v / mark / abort")
                    continue
                for las in self.selected:
                    las.ch[las.PATTERN] = sel
        finally:
            for las in self.lasers:
                las.on(False)
        # Retag: circle_sel moves, the old geo:<byte> extent tag moves with
        # it (a circle is rotation-invariant, so it rides the table, not the
        # interim rotated-statement caps).
        old = _clampi(int(float(self.tags.get("circle_sel", 0.28)) * 255),
                      0, 255)
        self.tags.pop("geo:%d" % old, None)
        self.tags["circle_sel"] = round(sel / 255.0, 4)
        self.tags["circle_verified"] = True
        self.tags["geo:%d" % sel] = ("circle bench-verified - "
                                     "rotation-invariant, extent-safe")
        print("tagged circle_sel = %.4f (CH5 byte %d). Run 'tags' for the "
              "paste block." % (sel / 255.0, sel))

    def draw_test(self) -> None:
        """CH16 gradual-draw bands on the clone (M6 write-on): the manual
        claims 2-63 / 64-127 manual drawing and 128-153 auto-grow."""
        if not self._need_armed():
            return
        for las in self.selected:
            las.reset_defaults()
            las.color(FIXED_COLORS["green"], 0)
            las.pattern("geo", float(self.tags.get("circle_sel", 0.28)))
            las.size(0.5)
            las.pos(0.5, 0.75)
            las.on(True)
        try:
            for v in (0, 2, 16, 32, 48, 63, 64, 96, 127, 140, 153, 0):
                for las in self.selected:
                    las.draw(v)
                print("  CH16 = %d" % v)
                time.sleep(0.9)
        finally:
            for las in self.lasers:
                las.draw(0)
                las.on(False)
        a = _ask("Did 2-63 reveal the pattern GRADUALLY (partial drawing)? "
                 "[y/n]", "n")[:1].lower()
        self.tags["draw_verified"] = a == "y"
        if a == "y":
            lo = _clampi(_ask("lowest byte that visibly draws", "2"), 0, 255)
            hi = _clampi(_ask("highest manual-draw byte", "63"), lo, 255)
            self.tags["draw_manual_lo"] = lo
            self.tags["draw_manual_hi"] = hi
            print("tagged draw band %d-%d, verified." % (lo, hi))
        else:
            print("draw NOT verified - the write-on arrival (M6) stays on "
                  "the manual's 2-63 guess and reads as a plain pop if the "
                  "clone ignores it.")

    def yflip_test(self) -> None:
        """CH12 horizontal-flip cleanliness (M11 jump cut): the flip must be
        an instant mirror with NO intermediate frames."""
        if not self._need_armed():
            return
        for las in self.selected:
            las.reset_defaults()
            las.color(FIXED_COLORS["green"], 0)
            las.pattern("edge", 0.20)
            las.size(0.5)
            las.rotate_angle(0.10)
            las.pos(0.35, 0.70)
            las.on(True)
        try:
            print("Flipping CH12 six times - watch for tearing/travel:")
            for k in range(6):
                for las in self.selected:
                    las.yflip(1.0 if k % 2 == 0 else 0.0)
                time.sleep(0.7)
        finally:
            for las in self.lasers:
                las.yflip(0.0)
                las.on(False)
        a = _ask("Was every flip an INSTANT clean mirror? [y/n]", "n")
        clean = a[:1].lower() == "y"
        self.tags["yflip_clean"] = clean
        # yflip_clean has shipped as True since before anyone looked at the
        # fixture — it is the ASSUMPTION the legacy M11 cut rides. This is
        # the measurement, and the authored engine's T6 yflip lane stays
        # refused until it is True.
        self.tags["yflip_verified"] = clean
        print("tagged yflip_clean = %r, yflip_verified = %r" % (clean, clean))
        if not clean:
            print("CH12 stays REFUSED for the authored cue (T6 yflip cuts); "
                  "author yflip chops as X jump-cuts (T5) instead.")

    def whip_test(self) -> None:
        """M2 beam whip smoothness: CH13 eased across the travel in ~1 beat
        at 40 fps (~5 bytes/frame). If the eye catches stair-stepping, RB's
        fallback is to halve the travel to 0.30-0.70."""
        if not self._need_armed():
            return
        lo = float(self.tags.get("whip_x_lo", 0.15))
        hi = float(self.tags.get("whip_x_hi", 0.85))
        for las in self.selected:
            las.reset_defaults()
            las.color(FIXED_COLORS["green"], 0)
            las.pattern("edge", 0.20)
            las.size(0.45)
            las.pos(lo, 0.70)
            las.on(True)
        try:
            while True:
                print("whipping %.2f -> %.2f over one beat (0.48 s), 4 reps"
                      % (lo, hi))
                for _rep in range(4):
                    steps = 19                     # ~40 fps over one beat
                    for i in range(steps + 1):
                        t = i / steps
                        e = t * t * (3.0 - 2.0 * t)
                        for las in self.selected:
                            las.pos(lo + (hi - lo) * e, 0.70)
                        time.sleep(0.48 / steps)
                    time.sleep(0.4)
                    for las in self.selected:
                        las.pos(lo, 0.70)
                    time.sleep(0.3)
                a = _ask("Smooth sweep, no visible stair-step? [y/n/retry]",
                         "retry")[:1].lower()
                if a == "y":
                    break
                if a == "n":
                    if (lo, hi) != (0.30, 0.70):
                        lo, hi = 0.30, 0.70
                        print("halving the travel to 0.30-0.70 (RB fallback) "
                              "- watch again.")
                        continue
                    print("still stepping at the halved travel - keeping "
                          "0.30-0.70; the whip stays legal, just shorter.")
                    break
        finally:
            for las in self.lasers:
                las.on(False)
        self.tags["whip_x_lo"], self.tags["whip_x_hi"] = lo, hi
        print("tagged whip travel %.2f-%.2f" % (lo, hi))

    def seg_test(self) -> None:
        """RB2 bench items (a)+(b): do CH2 bytes 153/186/232 land in the
        8/16/32-segment bands on THIS clone, and how does each read on the
        line at the sizes the cues actually use? A band-edge miss lands in
        the neighbour count (ugly, never unsafe — colour bytes carry no
        motion). Ends by tagging seg16_color / seg32_color / seg_verified."""
        if not self._need_armed():
            return
        s16 = _clampi(self.tags.get("seg16_color", 186), 0, 255)
        s32 = _clampi(self.tags.get("seg32_color", 232), 0, 255)
        cases = [("8-seg (153, drop burst / colour chase)", 153, 0.55),
                 ("16-seg (%d, gradient_line A)" % s16, s16, 0.55),
                 ("16-seg (%d) small - expect blocks" % s16, s16, 0.40),
                 ("32-seg (%d, gradient_line B)" % s32, s32, 0.80),
                 ("32-seg (%d) SMALL - expect pastel wash" % s32, s32, 0.40)]
        try:
            for label, byte, size in cases:
                for las in self.selected:
                    las.reset_defaults()
                    las.color(byte, 40)            # forward flow, mid speed
                    las.pattern("geo", 0.03)       # the LINE
                    las.size(size)
                    las.rotate_angle(0.0)
                    las.pos(0.5, 0.62)
                    las.on(True)
                print("  %s at size %.2f - watch: smooth gradient / colour"
                      " blocks / washed-out?" % (label, size))
                _ask("Enter for the next case", "")
        finally:
            for las in self.lasers:
                las.on(False)
        a = _ask("Did 186 read as ~16 narrow bands and 232 as ~32 (smooth "
                 "at size 0.8)? [y/n]", "n")[:1].lower()
        if a == "y":
            self.tags["seg_verified"] = True
        else:
            s16 = _clampi(_ask("byte that gave ~16 segments", str(s16)),
                          0, 255)
            s32 = _clampi(_ask("byte that gave ~32 segments (or the "
                               "smoothest big gradient)", str(s32)), 0, 255)
            self.tags["seg_verified"] = _ask(
                "verified at those bytes? [y/n]", "n")[:1].lower() == "y"
        self.tags["seg16_color"], self.tags["seg32_color"] = s16, s32
        print("tagged seg16_color=%d seg32_color=%d verified=%r. Run 'tags' "
              "for the paste block." % (s16, s32, self.tags["seg_verified"]))

    def carrier_test(self) -> None:
        """RB2 C2 eyeball check: the beat_step carrier swap — the verified
        edge fan stepping the 4 mirrored (x, angle) pose marks with the
        accent pop, in the 2-seg statement colour. This is what replaced the
        geo 0.50 byte (the retired "weird shape"); if a pose mark reads
        badly in the room, the marks live in dmx/laser.py BeatStep.POSES."""
        if not self._need_armed():
            return
        poses = ((0.50, 0.06), (0.38, 0.10), (0.62, 0.10), (0.50, 0.14))
        print("Stepping the 4 pose marks, one bar each (~2 s), size pop on "
              "the 'beat' (2 Hz stand-in). Ctrl-style: Enter after each "
              "cycle, 'q' to stop.")
        try:
            while True:
                for x, ang in poses:
                    for k in range(4):             # 4 'beats' per pose
                        pop = 1.18 if k == 0 else 1.0
                        for las in self.selected:
                            las.color(102, 20)     # SEG2 + slow forward flow
                            las.pattern("edge", 0.20)
                            las.size(min(1.0, 0.55 * pop))
                            las.rotate_angle(ang)
                            las.pos(x, 0.65)
                            las.on(True)
                        time.sleep(0.5)
                if _ask("again? [Enter=yes / q=quit]", "").lower() == "q":
                    break
        finally:
            for las in self.lasers:
                las.on(False)
        print("carrier check done (nothing to tag - the marks are code).")

    def extent_test(self) -> None:
        """ROTATION EXTENT TEST (RB bench list c): how far does a rotated
        pattern reach BELOW its CH14 centre? For each rotation x size you
        walk the centre DOWN until the lowest lit point sits exactly at the
        safe-band floor you marked in ycal; the half-span is centre-height /
        size, in Y-band units. Produces the LASER_EXTENT_RULE rows. Opens
        the bands (cal_unlocked) because you cannot measure a ceiling you
        cannot exceed — output may reach below the show's floor, so clear
        the room exactly as for ycal."""
        if not self._need_armed():
            return
        ylo = _clampi(getattr(cfg, "LASER_Y_MIN", 70), 0, 127)
        yhi = _clampi(getattr(cfg, "LASER_Y_MAX", 127), 0, 127)
        if yhi <= ylo:
            print("LASER_Y_MIN/MAX degenerate - run ycal first.")
            return
        print("This opens the safe bands (like ycal) so oversize rotated")
        print("patterns can be commanded. The LOWEST LIT POINT may sweep")
        print("below the show floor while you measure.")
        if _ask("Room CLEAR downrange, beams on a wall? type YES",
                "no") != "YES":
            print("aborted (safe default).")
            return
        span = float(yhi - ylo)
        invert = bool(getattr(cfg, "LASER_Y_INVERT", False))
        cases = [(0.25, 0.35), (0.25, 0.60), (0.25, 1.00),
                 (0.50, 0.35), (0.50, 0.60), (0.50, 1.00)]
        meas: dict = {}
        for las in self.lasers:
            las.cal_unlocked = True
        try:
            for angle01, size in cases:
                dev = min(angle01 * 2.0, 2.0 - angle01 * 2.0) \
                    if angle01 <= 1.0 else 1.0
                for las in self.selected:
                    las.reset_defaults()
                    las.color(FIXED_COLORS["green"], 0)
                    las.pattern("geo", 0.03)       # the LINE - worst case
                    las.size(size)
                    las.rotate_angle(angle01)
                    las.on(True)
                cur = yhi if not invert else ylo   # start at the TOP
                self._set_y_raw_sel(cur)
                print("")
                print("angle %.2f (dev %.2f) size %.2f: walk the CENTRE down"
                      % (angle01, dev, size))
                print("until the LOWEST lit point touches the ycal floor.")
                print("  +n/-n nudge  =v jump  mark  skip  abort")
                res = None
                while True:
                    c = _ask("extent (CH14=%d) [+n|-n|=v|mark|skip|abort]"
                             % cur, "skip").lower()
                    if c in ("abort", "a"):
                        print("extent aborted - keeping what was measured.")
                        return self._extent_finish(meas)
                    if c in ("skip", "s", ""):
                        break
                    if c in ("mark", "m"):
                        res = cur
                        break
                    if c.startswith("="):
                        cur = _clampi(c[1:], 0, 127)
                    elif c.startswith("+") or c.startswith("-"):
                        step = _clampi(c[1:], 1, 127) if len(c) > 1 else 4
                        cur = max(0, min(127, cur + (step if c[0] == "+"
                                                     else -step)))
                    else:
                        continue
                    self._set_y_raw_sel(cur)
                if res is None:
                    continue
                yn = (res - ylo) / span
                if invert:
                    yn = 1.0 - yn
                hs = max(0.0, yn) / size           # centre height / size
                meas.setdefault(round(dev, 2), []).append(hs)
                print("  -> half-span %.3f of the band at dev %.2f"
                      % (hs, dev))
        finally:
            for las in self.lasers:
                las.on(False)
                las.cal_unlocked = False
                las.reset_defaults()
            print("extent test finished - bands re-locked, lasers dark.")
        self._extent_finish(meas)

    def _set_y_raw_sel(self, v: int) -> None:
        for las in self.selected:
            las.set_y_raw(v)
        time.sleep(0.15)

    def _extent_finish(self, meas: dict) -> None:
        if not meas:
            print("no extent rows measured.")
            return
        rows = [(0.15, 0.05)]                      # near-horizontal keeps the
        hs45 = max(meas.get(0.5, [0.0]))           # thin-line default
        hs90 = max(meas.get(1.0, meas.get(0.99, [0.0])))
        if hs45 > 0.0:
            rows.append((0.65, round(hs45 * 1.1, 3)))   # +10% margin
        if hs90 > 0.0:
            rows.append((1.01, round(hs90 * 1.1, 3)))
        self.extent_rows = rows
        print("measured extent rows (with 10%% margin): %r" % (rows,))
        print("run 'tags' for the config paste block.")

    # ── RL note-resolution bench session ──────────────────────────────
    def bench_status(self) -> None:
        """What the authored laser engine refuses RIGHT NOW, and why.

        No emission, so this is safe to run before arming — and it is the
        thing to run FIRST, because it tells you which of the sessions
        below is actually blocking the show you want to author."""
        try:
            import dmx.laser_authored as la
        except Exception as e:          # noqa: BLE001
            print("dmx.laser_authored unavailable (%s) - the authored cue "
                  "is not registered on this checkout." % e)
            return
        table = la.bench_table()
        print("=" * 70)
        print("BENCH GATE — dmx/laser_bench.json + config.LASER_PATTERN_TAGS")
        print("=" * 70)
        for section, resolver in (("patterns", None), ("colors", None),
                                  ("capabilities", None)):
            ents = table.get(section) or {}
            print("\n%s:" % section.upper())
            for name in sorted(ents):
                if section == "patterns":
                    _g, _s, ext, ok, why = la.resolve_pattern(name)
                    extra = " [%s]" % ext
                elif section == "colors":
                    byte, ok, why = la.resolve_color(name)
                    extra = " [CH2 %d]" % byte
                else:
                    ok, why, _e = la.capability(name)
                    extra = ""
                print("  %-16s %-9s%s" % (name, "OK" if ok else "REFUSED",
                                          extra))
                if not ok:
                    print("      %s" % why)
        print("\nUnlock after this session by editing DATA, never code:")
        print("  * paste 'tags' output over config.LASER_PATTERN_TAGS, or")
        print("  * set config.LASER_BENCH_VERIFIED (this tool prints it too)")
        print("=" * 70)

    def wheel_sweep(self, group: str = "") -> None:
        """FULL CH5 SWEEP of one graphics group — the highest-leverage hour
        of this whole session.

        We own FOUR pattern bytes out of a 768-value legal space (3 legal
        groups x 256 selects), and per-note pattern chopping is the defining
        primitive of a note-resolution show. Walk the wheel, name what you
        see, and every name becomes an authorable shape."""
        if not self._need_armed():
            return
        grp = (group or _ask("group [geo|edge|dots]", "geo")).strip().lower()
        if grp not in ("geo", "edge", "dots"):
            print("group must be geo, edge or dots (the anim groups are "
                  "contract-banned and blit() clamps CH4 below 192).")
            return
        found = dict(self.tags.get("wheel_%s" % grp) or {})
        sel = 0
        step = 4
        for las in self.selected:
            las.reset_defaults()
            las.color(FIXED_COLORS["green"], 0)
            las.pattern(grp, 0.0)
            las.size(0.55)
            las.pos(0.5, 0.75)
            las.on(True)
        print("Walking CH5 through the %s group. For every DISTINCT shape:" % grp)
        print("  name <word>   record this byte under that name")
        print("  + / -         step by %d      ++ / --   step by 1" % step)
        print("  =<v>          jump to byte v  list      what you have")
        print("  done          finish and tag")
        try:
            while True:
                for las in self.selected:
                    las.ch[las.PATTERN] = sel
                c = _ask("%s CH5=%d (%d named) [name X|+|-|++|--|=v|list|done]"
                         % (grp, sel, len(found)), "+").strip()
                low = c.lower()
                if low in ("done", "d", "abort"):
                    break
                if low == "list":
                    for nm in sorted(found):
                        print("    %-18s CH5 %d" % (nm, found[nm]))
                    continue
                if low.startswith("name "):
                    nm = c[5:].strip().replace(" ", "_").lower()
                    if nm:
                        found[nm] = sel
                        print("    recorded %s = CH5 %d" % (nm, sel))
                    continue
                if low.startswith("="):
                    sel = _clampi(low[1:], 0, 255)
                elif low in ("++", "+1"):
                    sel = min(255, sel + 1)
                elif low in ("--", "-1"):
                    sel = max(0, sel - 1)
                elif low.startswith("+"):
                    sel = min(255, sel + (_clampi(low[1:], 1, 255)
                                          if len(low) > 1 else step))
                elif low.startswith("-"):
                    sel = max(0, sel - (_clampi(low[1:], 1, 255)
                                        if len(low) > 1 else step))
                else:
                    print("  name X / + / - / ++ / -- / =v / list / done")
        finally:
            for las in self.lasers:
                las.on(False)
        if not found:
            print("nothing named - the wheel stays at the four "
                  "field-verified selects.")
            return
        self.tags["wheel_%s" % grp] = found
        print("tagged %d %s selects. 'tags' prints the paste block, "
              "INCLUDING the dmx/laser_bench.json entries." % (len(found), grp))
        print("Each one still needs an EXTENT CLASS before the authored cue "
              "will chop to it - run 'extent' with the shape selected, or "
              "hand-classify it in the json: fanlike (a flat beam FAN), "
              "tall (a closed or 2-D shape - the SAFE answer), line (one "
              "thin line or a row) or dot (a row of points).")

    def chop_test(self) -> None:
        """PATTERN-SWITCH GLITCH — the one unknown that decides whether the
        per-note pattern chop (T7 / envelope P1) is a primitive or a
        mistake. The scanner is mid-draw when the new CH5 byte lands; it
        either finishes the frame and redraws (fine) or tears (fatal)."""
        if not self._need_armed():
            return
        beat = 60.0 / 90.0                       # the Overthinker grid
        pairs = [("SAME extent class: edge fan <-> geo wide fan",
                  ("edge", 51), ("geo", 158)),
                 ("ACROSS extent classes: edge fan <-> geo LINE "
                  "(expect a size AND height jump - that is the rule, not a "
                  "glitch)", ("edge", 51), ("geo", 7))]
        clean = False
        try:
            for label, a, b in pairs:
                print("\n%s" % label)
                for note, div in (("1/4", 4.0), ("1/8", 8.0), ("1/16", 16.0)):
                    period = beat * 4.0 / div
                    print("  chopping at %s (%.0f ms) for 3 s" % (note,
                                                                  period * 1000))
                    t_end = time.perf_counter() + 3.0
                    k = 0
                    while time.perf_counter() < t_end:
                        grp, byte = a if k % 2 == 0 else b
                        for las in self.selected:
                            las.reset_defaults()
                            las.color(FIXED_COLORS["green"], 0)
                            las.pattern(grp, byte / 255.0)
                            las.size(0.55)
                            las.pos(0.5, 0.75)
                            las.on(True)
                        k += 1
                        time.sleep(period)
                for las in self.lasers:
                    las.on(False)
                time.sleep(0.5)
                if a[0] == "edge" and b[1] == 158:
                    ans = _ask("Did the SAME-CLASS chop switch cleanly at "
                               "every rate (no tearing, no half-drawn "
                               "frames)? [y/n]", "n")
                    clean = ans[:1].lower() == "y"
        finally:
            for las in self.lasers:
                las.on(False)
        self.tags["chop_verified"] = clean
        if clean:
            fastest = _ask("Fastest rate that stayed clean [1/4|1/8|1/16]",
                           "1/8")
            self.tags["chop_min_note"] = fastest.strip()
            print("tagged chop_verified = True at %s. Pattern chops are now "
                  "a TICK primitive inside one extent class." % fastest)
        else:
            print("chop_verified = False: T7 stays a STATEMENT-only "
                  "primitive and every CH4/CH5 change keeps its 1-beat dark "
                  "window (RL-BRIEF L8).")

    def gate_test(self) -> None:
        """CH1 legibility at 2 / 3 / 4 frames, through the REAL rate-limited
        gate_pulse() path — so what you see is exactly what the authored
        show's black stabs will look like, edge ceiling included."""
        if not self._need_armed():
            return
        fr = 1.0 / float(_TX_FPS)
        for las in self.selected:
            las.reset_defaults()
            las.color(FIXED_COLORS["green"], 0)
            las.pattern("edge", 0.20)
            las.size(0.55)
            las.pos(0.5, 0.75)
            las.on(True)
        best = 0
        try:
            for n in (2, 3, 4):
                print("\n%d-frame dark stab (%.0f ms) x 6, 0.8 s apart"
                      % (n, n * fr * 1000.0))
                for _rep in range(6):
                    now = time.perf_counter()
                    for las in self.selected:
                        if not las.gate_pulse(n * fr * 1000.0, now):
                            print("    (refused by the gate ceiling - too "
                                  "soon after the last pulse)")
                    time.sleep(0.8)
                a = _ask("Did you SEE every one of those six stabs? [y/n]",
                         "n")
                if a[:1].lower() == "y" and not best:
                    best = n
        finally:
            for las in self.lasers:
                las.on(False)
        if best:
            self.tags["gate_min_frames"] = best
            print("tagged gate_min_frames = %d (%.0f ms). The authoring "
                  "floor stands." % (best, best * fr * 1000.0))
        else:
            self.tags["gate_min_frames"] = 4
            print("nothing legible below 4 frames - tagged "
                  "gate_min_frames = 4; author black stabs at 100 ms.")

    def step_test(self) -> None:
        """CH13 / CH14 / CH10-angle STEPPING VISIBILITY at the show's frame
        rate. Every continuous laser gesture is a per-frame write, so these
        three numbers are the travel budgets for the wipe (P6), the flyover
        (P7) and the software angle sweep (P8) — the last of which is the
        only phase-lockable rotation the fixture has."""
        if not self._need_armed():
            return
        fr = 1.0 / float(_TX_FPS)
        beat = 60.0 / 90.0
        for las in self.selected:
            las.reset_defaults()
            las.color(FIXED_COLORS["green"], 0)
            las.pattern("edge", 0.20)
            las.size(0.45)
            las.pos(0.5, 0.70)
            las.on(True)
        results = {}
        try:
            for label, key, spans in (
                    ("CH13 X wipe, span per BEAT", "x_travel_max_span_per_beat",
                     (0.2, 0.4, 0.6, 1.0)),
                    ("CH14 Y flyover, span per BEAT", "y_travel_max_span_per_beat",
                     (0.3, 0.6, 1.0)),
                    ("CH10 angle sweep, half-turn over N BARS",
                     "angle_sweep_min_bars", (4.0, 2.0, 1.0, 0.5))):
                print("\n%s" % label)
                ok_val = None
                for span in spans:
                    if key.startswith("angle"):
                        dur = span * 4.0 * beat
                        print("  half turn over %.1f bars (%.1f s)"
                              % (span, dur))
                    else:
                        dur = beat
                        print("  %.2f span in one beat (%.1f bytes/frame)"
                              % (span, span * 127.0 * fr / beat))
                    steps = max(2, int(dur / fr))
                    for _rep in range(3):
                        for i in range(steps + 1):
                            t = i / float(steps)
                            for las in self.selected:
                                if key.startswith("x_"):
                                    las.pos(0.5 - span / 2 + span * t, 0.70)
                                elif key.startswith("y_"):
                                    las.pos(0.5, 0.35 + span * t * 0.6)
                                else:
                                    las.rotate_angle(t)
                            time.sleep(fr)
                        time.sleep(0.25)
                    a = _ask("    Smooth (no visible stair-step)? [y/n]", "n")
                    if a[:1].lower() == "y":
                        ok_val = span
                    else:
                        break
                results[key] = ok_val
                for las in self.selected:
                    las.rotate_angle(0.0)
                    las.pos(0.5, 0.70)
        finally:
            for las in self.lasers:
                las.on(False)
        for key, val in results.items():
            if val is None:
                print("%s: nothing was smooth - keeping the conservative "
                      "default." % key)
                continue
            self.tags[key] = val
            print("tagged %s = %s" % (key, val))
        if results.get("x_travel_max_span_per_beat"):
            self.tags["whiptest_verified"] = True
            print("whiptest_verified = True: config."
                  "LASER_X_TRAVEL_MAX_SPAN_PER_BEAT may go to %.2f."
                  % results["x_travel_max_span_per_beat"])

    def print_tags(self) -> None:
        """The paste block: LASER_PATTERN_TAGS (+ LASER_EXTENT_RULE when the
        extent session ran). Paste over the TEAM C block in config.py."""
        print("=" * 60)
        print("# paste into config.py (TEAM C - LASER MOMENTS block):")
        print("LASER_PATTERN_TAGS = {")
        for k in sorted(self.tags, key=str):
            print("    %r: %r," % (k, self.tags[k]))
        print("}")
        if self.extent_rows:
            print("LASER_EXTENT_RULE = [")
            for dev_hi, hs in self.extent_rows:
                print("    (%.2f, %.3f)," % (dev_hi, hs))
            print("]")
        else:
            print("# LASER_EXTENT_RULE: not measured this session - the")
            print("# conservative table in config.py stays in force.")
        # The authored engine's gate is DATA: this block is the whole unlock.
        unlock = {"patterns": {}, "colors": {}, "capabilities": {}}
        if self.tags.get("circle_verified"):
            unlock["patterns"]["cone"] = True
        if self.tags.get("seg_verified"):
            unlock["colors"]["seg16"] = True
            unlock["colors"]["seg32"] = True
        if self.tags.get("yflip_verified"):
            unlock["capabilities"]["yflip_cut"] = True
        if self.tags.get("draw_verified"):
            unlock["capabilities"]["draw_band1"] = True
        if self.tags.get("chop_verified"):
            unlock["capabilities"]["pattern_chop"] = True
        if self.tags.get("whiptest_verified"):
            unlock["capabilities"]["x_travel"] = True
        unlock = {k: v for k, v in unlock.items() if v}
        print("# ...and the authored-cue bench gate (dmx/laser_authored.py).")
        print("# Unlocking is a DATA edit; nothing below is a code change.")
        print("LASER_BENCH_VERIFIED = %r" % (unlock,))
        for grp in ("geo", "edge", "dots"):
            wheel = self.tags.get("wheel_%s" % grp)
            if not wheel:
                continue
            print("# new dmx/laser_bench.json \"patterns\" entries from "
                  "'wheel %s' - set extent_class yourself:" % grp)
            for nm in sorted(wheel):
                print('#   "%s": {"group": "%s", "sel_byte": %d, '
                      '"extent_class": "fanlike|tall|line|dot", '
                      '"verified": true, '
                      '"reason": "bench %s sweep"},'
                      % (nm, grp, wheel[nm], grp))
        print("=" * 60)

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
    # `python laser_test.py bench` (OVERTHINKER_TEST_NOTES): print the bench
    # gate and exit. No link is opened, no frame is sent, nothing is armed -
    # it is the same report the interactive 'bench' command prints.
    if sys.argv[1:] == ["bench"]:
        LaserBench.bench_status(None)
        return 0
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
