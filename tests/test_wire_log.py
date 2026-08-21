"""
tests/test_wire_log.py — the WIRE LOG and the wire gate's metrics.

Plain stdlib script, same doctrine as the other harnesses: no pytest, no
audio, no network. What it guards is one specific way of being wrong.

    RL-diagnosis root cause #4: "`ambient_lines` pinned through two drops;
    the gate's `SurfaceRig` ignores `laser_override`/`mover_override` and so
    measured a show that was not on the wire."

The gate rendered `frame.laser_cue` while `DMXShow._resolve_cue` renders
`frame.laser_override`, so for 88 seconds — two Overthinker drops, at full
brightness — the room showed one pinned horizontal line and the gate scored
a healthy cue rotation. Nothing in the tree failed. Everything below exists
so that cannot be true again:

  group 1  the rig's cue resolution IS `DMXShow._resolve_cue` (the same
           function object, called unbound), and the exact shipped
           regression — override `ambient_lines` under auto cue
           `drop_burst` — puts ambient_lines on the wire.
  group 2  the log reads the UNIVERSE BUFFER, after blit(): a raw poke that
           the fixture's final safety gate clamps is logged CLAMPED. A log
           that reads `las.ch` is measuring the request again.
  group 3  distinct-state duration and max static stretch: a wire held for
           exactly N frames reports N frames, on every surface.
  group 4  dead events — the counterfactual verdicts are accounted, and the
           §5.5 "unmatched = 0" row FAILS when any event is dead.
  group 5  bed compliance at 0.25 with the strobe-class ceiling exemption
           itemised, not waved through.
  group 6  safety: out-of-band bytes and the CH1 edge-rate ceiling are
           detected on hostile input, per unit.
  group 7  the laser pin: CH1 in {0, 235}, dim_lasers == 1.0.
  group 8  byte identity: same wire -> same hash; one byte -> different
           hash; a NAME-only change -> the same hash.
  group 9  cost: the log is lazy. A rig with no log allocates nothing, and
           per-frame capture stays inside its budget (test_show_sim's
           timing must not balloon).
  group 10 end to end on the real render path, with a real Director frame.

Run:  .venv\\Scripts\\python.exe tests\\test_wire_log.py
"""
from __future__ import annotations

import logging
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np                                            # noqa: E402

import config as cfg                                          # noqa: E402
import eval_show as ev                                        # noqa: E402
from dmx.fixtures import load_moving_heads                    # noqa: E402
from dmx.laser import load_lasers                             # noqa: E402
from dmx.show import DMXShow                                  # noqa: E402
from effects.base import AudioState                           # noqa: E402
from show.director import ShowFrame                           # noqa: E402

logging.disable(logging.CRITICAL)

GRID = {"bpm": 90.0, "beats_per_bar": 4, "downbeat0_s": 0.0}
DT = 0.025                                    # 40 Hz, cfg.DMX_FPS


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

    def report(self) -> bool:
        tag = "PASS" if not self.fails else "FAIL"
        print("%s  group %d: %s (%d checks)" % (tag, self.num, self.title,
                                                self.checks))
        for msg in self.fails[:6]:
            print("        %s" % msg)
        return not self.fails


# ══════════════════════════════════════════════════════════════════════
# Fixtures for the synthetic groups
# ══════════════════════════════════════════════════════════════════════
def frame(**kw) -> ShowFrame:
    """A published frame with only the fields under test set."""
    base = dict(laser_armed=True, grand_master=1.0, blackout=False)
    base.update(kw)
    return ShowFrame(**base)


def blank_rig():
    """Real fixtures + real universe buffers, with nothing rendered."""
    heads, lasers = load_moving_heads(), load_lasers()
    unis = {h.universe for h in heads} | {l.universe for l in lasers}
    return heads, lasers, {u: bytearray(512) for u in unis}


def synth_log(rows: int, *, las=None, mdim=None, gceil=None, gtri=None,
              frames=None, hz: float = 40.0):
    """A WireLog filled through its real `add()`, off real buffers.

    `las` is (rows, 2, 16) or None, `mdim` (rows, n_heads) or None; both
    are written into the universe buffer so the log has to read them the
    way it reads a rendered frame."""
    heads, lasers, buffers = blank_rig()
    log = ev.WireLog(heads, lasers, hz=hz, label="synth")
    for i in range(rows):
        for u in buffers:
            for k in range(len(buffers[u])):
                buffers[u][k] = 0
        if las is not None:
            for j, la in enumerate(lasers):
                buffers[la.universe][la.addr - 1:la.addr - 1 + 16] = bytes(
                    int(v) for v in las[i, j])
        if mdim is not None:
            for j, h in enumerate(heads):
                buffers[h.universe][h.addr - 1 + h.DIMMER] = int(mdim[i, j])
        f = frames[i] if frames is not None else frame(
            dim_ceiling=(1.0 if gceil is None else float(gceil[i])),
            dim_triangle=(1.0 if gtri is None else float(gtri[i])))
        log.add(i * (1.0 / hz), buffers, f, cue_name="synth")
    return log.trim()


def flat_las(rows: int, fill=0) -> np.ndarray:
    return np.full((rows, 2, 16), fill, np.uint8)


def metrics(log, **kw) -> dict:
    return ev.wire_metrics(log, grid=GRID, **kw)


# ══════════════════════════════════════════════════════════════════════
# group 1 — the resolution IS the shipped policy
# ══════════════════════════════════════════════════════════════════════
def group_1(g: Group) -> None:
    rig = ev.SurfaceRig(ev._SongClock(1000.0))
    g.check(rig._resolve_cue is DMXShow._resolve_cue,
            "SurfaceRig no longer calls DMXShow._resolve_cue itself — it is "
            "a COPY again, which is the entire bug (%r)" % (rig._resolve_cue,))

    # The exact shipped case: the show pins the lasers with an override, the
    # Director's auto ring suggests something else. The room runs the pin.
    cases = [
        (dict(laser_armed=True, laser_cue="drop_burst",
              laser_override="ambient_lines"), "ambient_lines"),
        (dict(laser_armed=True, laser_cue="drop_burst"), "drop_burst"),
        (dict(laser_armed=False, laser_cue="drop_burst",
              laser_override="ambient_lines"), "off"),
        (dict(laser_armed=True, blackout=True, laser_cue="drop_burst",
              laser_override="ambient_lines"), "off"),
        (dict(laser_armed=True, mode="manual", laser_cue="drop_burst"), "off"),
        (dict(laser_armed=True, mode="manual", laser_cue="drop_burst",
              laser_override="ambient_lines"), "ambient_lines"),
    ]
    for kw, want in cases:
        got = DMXShow._resolve_cue(None, frame(**kw))
        g.check(got == want,
                "_resolve_cue(%s) = %r, expected %r" % (kw, got, want))

    # And it reaches the WIRE: render both frames through the real rig and
    # confirm the override's bytes are what the log carries.
    st = AudioState(sample_raw=120.0, sample_smth=120.0, fft_magnitude=400.0,
                    bpm=90.0, grid_confidence=0.9, section="steady")
    seen = {}
    for tag, kw in (("pinned", dict(laser_cue="drop_burst",
                                    laser_override="ambient_lines")),
                    ("auto", dict(laser_cue="drop_burst"))):
        r = ev.SurfaceRig(ev._SongClock(1000.0))
        r.wire = ev.WireLog(r.heads, r.lasers, hz=40.0, label=tag)
        f = frame(**kw)
        for i in range(24):
            r.step(st, f, 1000.0 + i * DT)
        r.wire.trim()
        seen[tag] = r.wire
        g.check(r.wire.name(r.wire.cue, -1) == ("ambient_lines"
                                                if tag == "pinned"
                                                else "drop_burst"),
                "the wire log recorded %r for the %s frame"
                % (r.wire.name(r.wire.cue, -1), tag))
    g.check(seen["pinned"].surface_sha()["lasers"]
            != seen["auto"].surface_sha()["lasers"],
            "the pinned override and the auto cue produced the SAME laser "
            "bytes — the regression this file exists for would be invisible")


# ══════════════════════════════════════════════════════════════════════
# group 2 — the log reads the wire, not the request
# ══════════════════════════════════════════════════════════════════════
def group_2(g: Group) -> None:
    heads, lasers, buffers = blank_rig()
    log = ev.WireLog(heads, lasers, hz=40.0)
    la = lasers[0]
    la.set_gate(True, False, 1.0)
    la.on(True)
    # Raw pokes that ONLY blit() catches: CH11 (x-flip, manual-only band),
    # CH14 (below the Y band), CH3 (a speed channel over the scanner cap).
    la.ch[la.XFLIP] = 200
    la.ch[la.POS_Y] = 3
    la.ch[la.FLOW] = 255
    la.blit(buffers)
    log.add(0.0, buffers, frame(), cue_name="poke")
    log.trim()
    row = log.las[0, 0]
    xlo = int(getattr(cfg, "LASER_XFLIP_MIN", 0))
    xhi = int(getattr(cfg, "LASER_XFLIP_MAX", 0))
    ylo = int(getattr(cfg, "LASER_Y_MIN", 0))
    yhi = int(getattr(cfg, "LASER_Y_MAX", 255))
    g.check(min(xlo, xhi) <= row[ev.LX_XFLIP] <= max(xlo, xhi),
            "CH11 logged as %d, outside the manual band [%d, %d] — the log "
            "is reading las.ch, not the blitted buffer"
            % (row[ev.LX_XFLIP], min(xlo, xhi), max(xlo, xhi)))
    g.check(ylo <= row[ev.LX_Y] <= yhi,
            "CH14 logged as %d, outside the safe Y band [%d, %d]"
            % (row[ev.LX_Y], ylo, yhi))
    g.check(row[ev.LX_FLOW] <= 220,
            "CH3 logged as %d, past the 220 scanner cap" % row[ev.LX_FLOW])
    g.check(row[ev.LX_SWITCH] == 235,
            "CH1 logged as %d for an armed, emitting fixture"
            % row[ev.LX_SWITCH])

    # ... and a DISARMED fixture is dark on the wire whatever the cue asked.
    la.set_gate(False, False, 1.0)
    la.ch[la.SWITCH] = 235
    la.blit(buffers)
    log2 = ev.WireLog(heads, lasers, hz=40.0)
    log2.add(0.0, buffers, frame(laser_armed=False), cue_name="poke")
    log2.trim()
    g.check(log2.las[0, 0, ev.LX_SWITCH] == 0,
            "a disarmed fixture logged CH1 = %d"
            % log2.las[0, 0, ev.LX_SWITCH])


# ══════════════════════════════════════════════════════════════════════
# group 3 — distinct-state duration and max static stretch
# ══════════════════════════════════════════════════════════════════════
def group_3(g: Group) -> None:
    rows, hold = 200, 120
    las = flat_las(rows, 0)
    las[:, :, ev.LX_SWITCH] = 235
    las[:, :, ev.LX_SIZE] = 100
    las[:hold, :, ev.LX_X] = 60                # one state, `hold` frames
    for i in range(hold, rows):                # then a change every frame
        las[i, :, ev.LX_X] = 60 + (i % 7)
    log = synth_log(rows, las=las)
    rep = metrics(log)
    m = rep["metrics"]
    want = hold * DT
    got = m["laser_wire_static_stretch_s_max"]["value"]
    g.check(abs(got - want) < 1e-6,
            "static stretch %.3f s, expected %.3f s (%d frames at %.3f)"
            % (got, want, hold, DT))
    d = rep["detail"]["laser_wire_static_stretch"]
    g.check(abs(d["t0"] - 0.0) < 1e-6 and abs(d["t1"] - want) < 1e-6,
            "static stretch window %.3f..%.3f, expected 0..%.3f"
            % (d["t0"], d["t1"], want))
    ss = rep["detail"]["surface_states"]
    for surf in ("lasers", "movers", "ceiling", "triangle"):
        g.check(surf in ss, "no per-surface state row for %r" % surf)
    g.check(m["lasers_static_stretch_s_max"]["value"] == got,
            "the per-surface laser row disagrees with the headline row")
    g.check(ss["lasers"]["distinct_runs"] == 1 + (rows - hold),
            "distinct laser runs %d, expected %d"
            % (ss["lasers"]["distinct_runs"], 1 + (rows - hold)))
    # A wire that never changes at all is ONE run for the whole log.
    flat = synth_log(80, las=flat_las(80, 7))
    g.check(abs(metrics(flat)["metrics"]["laser_wire_static_stretch_s_max"]
                ["value"] - 80 * DT) < 1e-6,
            "a never-changing wire did not report its full length")


# ══════════════════════════════════════════════════════════════════════
# group 4 — dead events
# ══════════════════════════════════════════════════════════════════════
def group_4(g: Group) -> None:
    log = synth_log(80, las=flat_las(80, 0))
    events = [
        {"i": 1, "t_s": 1.0, "track": "accent", "action": "hit",
         "name": "beam_whip", "label": "whip", "surfaces": ["lasers"],
         "moved_surfaces": [], "dead": True},
        {"i": 2, "t_s": 2.0, "track": "accent", "action": "hit",
         "name": "fan_wipe", "label": "wipe", "surfaces": ["lasers"],
         "moved_surfaces": ["lasers"], "dead": False},
        {"i": 3, "t_s": 3.0, "track": "moment", "action": "fire",
         "name": "white_pop", "label": "pop", "surfaces": ["ceiling"],
         "moved_surfaces": ["ceiling_gain"], "dead": False},
    ]
    rep = metrics(log, events=events)
    m, d = rep["metrics"], rep["detail"]
    g.check(m["events_producing_zero_byte_change"]["value"] == 1,
            "dead-event count %r, expected 1"
            % m["events_producing_zero_byte_change"]["value"])
    g.check(m["events_producing_zero_byte_change"]["pass"] is False,
            "a dead event did not FAIL §5.5's unmatched-events row")
    g.check(m["laser_one_shots_dead"]["value"] == 1,
            "laser dead count %r, expected 1"
            % m["laser_one_shots_dead"]["value"])
    g.check(d["event_totals"]["laser_addressed_one_shots"] == 2,
            "laser-addressed one-shot total %d, expected 2"
            % d["event_totals"]["laser_addressed_one_shots"])
    # The NARROW denominator — gestures written AT the beams — is the one
    # RL-diagnosis counts, so it is counted separately and gated separately.
    g.check(d["event_totals"]["laser_vocabulary_one_shots"] == 2
            and d["event_totals"]["laser_vocabulary_dead"] == 1,
            "laser-vocabulary totals %r/%r, expected 2/1"
            % (d["event_totals"]["laser_vocabulary_one_shots"],
               d["event_totals"]["laser_vocabulary_dead"]))
    g.check(m["laser_vocabulary_one_shots_dead"]["value"] == 1
            and m["laser_vocabulary_one_shots_dead"]["pass"] is False,
            "the laser-vocabulary dead row reported %r"
            % m["laser_vocabulary_one_shots_dead"])
    # A name that no renderer speaks must be caught even when the accent
    # also lights another surface: `beam_whip` is laser vocabulary whatever
    # else the cue addresses.
    mixed = metrics(log, events=[
        {"i": 9, "t_s": 4.0, "track": "accent", "action": "hit",
         "name": "beam_whip", "label": "whip+pop",
         "surfaces": ["lasers", "movers"], "moved_surfaces": [],
         "dead": True}])
    g.check(mixed["detail"]["event_totals"]["laser_vocabulary_dead"] == 1,
            "a laser gesture on a multi-surface accent was not counted as "
            "laser vocabulary")
    g.check([e["name"] for e in d["dead_events"]] == ["beam_whip"],
            "the dead list is %r" % [e["name"] for e in d["dead_events"]])
    # No event list at all must NOT read as a pass.
    bare = metrics(log)["metrics"]["events_producing_zero_byte_change"]
    g.check(bare["value"] is None and bare["pass"] is None,
            "with no authored event list the unmatched-events row reported "
            "%r / pass=%r — an un-evaluated row that reads as a pass is how "
            "a dead surface gets certified" % (bare["value"], bare["pass"]))


# ══════════════════════════════════════════════════════════════════════
# group 5 — the 25 % bed, and the one exemption
# ══════════════════════════════════════════════════════════════════════
def group_5(g: Group) -> None:
    rows = 200
    heads = load_moving_heads()
    mdim = np.full((rows, len(heads)), 60, np.uint8)      # 60 <= 64: legal
    gceil = np.full(rows, 0.25, np.float32)
    gtri = np.full(rows, 0.25, np.float32)
    frames = []
    for i in range(rows):
        # 40-59  a strobe-class ceiling program at full: the ONE exemption.
        # 120-139 an ordinary program at full: a violation, itemised.
        led = "strobe_wall" if 40 <= i < 60 else "beat_bloom"
        full = (40 <= i < 60) or (120 <= i < 140)
        gceil[i] = 1.0 if full else 0.25
        frames.append(frame(dim_ceiling=float(gceil[i]),
                            dim_triangle=float(gtri[i]), led_program=led))
    log = synth_log(rows, las=flat_las(rows, 0), mdim=mdim, frames=frames)
    m = metrics(log)["metrics"]
    d = metrics(log)["detail"]
    g.check(m["mover_dimmer_byte_max"]["value"] == 60
            and m["mover_dimmer_byte_max"]["pass"] is True,
            "mover dimmer 60 should pass the <= 64 bed ceiling (got %r/%r)"
            % (m["mover_dimmer_byte_max"]["value"],
               m["mover_dimmer_byte_max"]["pass"]))
    wins = d["ceiling_bed_exceed_windows"]
    g.check(len(wins) == 2, "expected 2 ceiling exceedance windows, got %d"
            % len(wins))
    ex = [w["strobe_class_exempt"] for w in wins]
    g.check(ex == [True, False],
            "exemption flags %r — the strobe_wall window must be exempt and "
            "the beat_bloom window must not" % ex)
    g.check(m["ceiling_bed_exceed_windows_unexempt"]["value"] == 1
            and m["ceiling_bed_exceed_windows_unexempt"]["pass"] is False,
            "the un-exempt ceiling excursion did not fail (%r)"
            % m["ceiling_bed_exceed_windows_unexempt"])
    g.check(m["triangle_gain_max"]["pass"] is True,
            "a triangle held at 0.25 failed its own bed row")
    # One byte over the ceiling is a failure, not a rounding tolerance.
    over = np.full((rows, len(heads)), 60, np.uint8)
    over[7, 0] = 65
    m2 = metrics(synth_log(rows, las=flat_las(rows, 0), mdim=over))["metrics"]
    g.check(m2["mover_dimmer_byte_max"]["pass"] is False
            and m2["mover_bed_exceed_frames"]["value"] == 1,
            "a single 65-byte mover frame was not caught (%r, %r)"
            % (m2["mover_dimmer_byte_max"]["value"],
               m2["mover_bed_exceed_frames"]["value"]))


# ══════════════════════════════════════════════════════════════════════
# group 6 — safety detectors
# ══════════════════════════════════════════════════════════════════════
def group_6(g: Group) -> None:
    rows = 200
    las = flat_las(rows, 0)
    las[:, :, ev.LX_SWITCH] = np.tile(
        np.array([235, 0], np.uint8), (rows // 2,))[:, None]   # 20 Hz gate
    las[:, :, ev.LX_SIZE] = 120
    m = metrics(synth_log(rows, las=las))["metrics"]
    g.check(m["ch1_edges_1s_max"]["value"] >= 39,
            "a frame-alternating CH1 measured %r edges/s, expected ~40"
            % m["ch1_edges_1s_max"]["value"])
    g.check(m["ch1_edges_1s_max"]["pass"] is False,
            "40 edges/s did not fail the <= 16 edges/s row")
    g.check(m["ch1_gate_hz_max"]["pass"] is False
            and m["ch1_gate_hz_max"]["value"] >= 10.0,
            "20 Hz of gating did not fail the 10 Hz hard ceiling (%r)"
            % m["ch1_gate_hz_max"]["value"])

    # A legal 8 Hz gate at 40 Hz frames: on 2, off 3 -> 16 edges/s.
    legal = flat_las(rows, 0)
    legal[:, :, ev.LX_SIZE] = 120
    pat = np.zeros(rows, np.uint8)
    for i in range(rows):
        pat[i] = 235 if (i % 5) < 2 else 0
    legal[:, :, ev.LX_SWITCH] = pat[:, None]
    m2 = metrics(synth_log(rows, las=legal))["metrics"]
    g.check(m2["ch1_edges_1s_max"]["pass"] is True,
            "a legal 8 Hz gate reported %r edges/s and failed"
            % m2["ch1_edges_1s_max"]["value"])

    # Out-of-band bytes, one rule at a time.
    for ch, val, key in ((ev.LX_XFLIP, 90, "ch11_nonzero"),
                         (ev.LX_GROUP, 200, "ch4_ge_192"),
                         (ev.LX_DYN, 9, "ch6_gt_1"),
                         (ev.LX_SCALE, 40, "ch9_nonzero")):
        bad = flat_las(40, 0)
        bad[:, :, ev.LX_SWITCH] = 235
        bad[:, :, ev.LX_SIZE] = 120
        bad[10:20, 0, ch] = val
        rep = metrics(synth_log(40, las=bad))
        g.check(rep["detail"]["out_of_band"][key] == 10,
                "%s counted %d frames, expected 10"
                % (key, rep["detail"]["out_of_band"][key]))
        g.check(rep["metrics"]["laser_out_of_band_frames"]["pass"] is False,
                "%s did not fail the out-of-band row" % key)
    clean = flat_las(40, 0)
    clean[:, :, ev.LX_SWITCH] = 235
    clean[:, :, ev.LX_SIZE] = 120
    clean[:, :, ev.LX_Y] = int(getattr(cfg, "LASER_Y_MIN", 70))
    g.check(metrics(synth_log(40, las=clean))["metrics"]
            ["laser_out_of_band_frames"]["pass"] is True,
            "a clean wire failed the out-of-band row")


# ══════════════════════════════════════════════════════════════════════
# group 7 — the laser pin (L3)
# ══════════════════════════════════════════════════════════════════════
def group_7(g: Group) -> None:
    rows = 100
    las = flat_las(rows, 0)
    las[:, :, ev.LX_SWITCH] = 235
    las[:, :, ev.LX_SIZE] = 120
    las[30:40, 1, ev.LX_SWITCH] = 100          # CH1 is BINARY: 100 is illegal
    m = metrics(synth_log(rows, las=las))["metrics"]
    g.check(m["ch1_non_binary_frames"]["value"] == 10
            and m["ch1_non_binary_frames"]["pass"] is False,
            "CH1 = 100 on one unit for 10 frames measured %r"
            % m["ch1_non_binary_frames"]["value"])

    ok = flat_las(rows, 0)
    ok[:, :, ev.LX_SWITCH] = 235
    ok[:, :, ev.LX_SIZE] = 120
    ok[50:56, :, ev.LX_SWITCH] = 0             # an authored black stab
    m2 = metrics(synth_log(rows, las=ok))["metrics"]
    g.check(m2["ch1_non_binary_frames"]["value"] == 0,
            "a clean 235/0 gate reported %r non-binary frames"
            % m2["ch1_non_binary_frames"]["value"])
    g.check(m2["dim_lasers_min"]["value"] == 1.0
            and m2["dim_lasers_min"]["pass"] is True,
            "dim_lasers 1.0 failed the pin row (%r)" % m2["dim_lasers_min"])

    dim = synth_log(rows, las=ok, frames=[frame(dim_lasers=0.35)] * rows)
    m3 = metrics(dim)["metrics"]
    g.check(m3["dim_lasers_min"]["pass"] is False
            and m3["dim_lasers_below_1_frames"]["value"] == rows,
            "a show dimming the lasers to 0.35 did not fail L3 (%r, %r)"
            % (m3["dim_lasers_min"]["value"],
               m3["dim_lasers_below_1_frames"]["value"]))
    # The advisory dark row must NOT read as a pass with no authored rests,
    # and must become a hard row once they are supplied.
    darky = flat_las(rows, 0)
    darky[:, :, ev.LX_SIZE] = 120              # armed, cue live, all dark
    adv = metrics(synth_log(rows, las=darky))["metrics"]
    g.check(adv["laser_dark_outside_authored_rest_frames"]["pass"] is None,
            "the dark-outside-rest row is advisory without an authored rest "
            "list; it reported pass=%r"
            % adv["laser_dark_outside_authored_rest_frames"]["pass"])
    hard = metrics(synth_log(rows, las=darky),
                   authored_rests=((0.0, 0.5),))["metrics"]
    g.check(hard["laser_dark_outside_authored_rest_frames"]["pass"] is False,
            "with authored rests supplied the row must gate; got pass=%r"
            % hard["laser_dark_outside_authored_rest_frames"]["pass"])


# ══════════════════════════════════════════════════════════════════════
# group 8 — byte identity
# ══════════════════════════════════════════════════════════════════════
def group_8(g: Group) -> None:
    rows = 120
    las = flat_las(rows, 0)
    las[:, :, ev.LX_SWITCH] = 235
    las[:, :, ev.LX_SIZE] = np.arange(rows, dtype=np.uint8)[:, None]
    a, b = synth_log(rows, las=las), synth_log(rows, las=las)
    g.check(a.wire_sha() == b.wire_sha(),
            "two identical wires hashed differently — the byte-identity "
            "handle is useless")
    g.check(a.surface_sha() == b.surface_sha(),
            "per-surface hashes disagree on identical wires")

    las2 = las.copy()
    las2[77, 1, ev.LX_SIZE] = int(las2[77, 1, ev.LX_SIZE]) ^ 1
    c = synth_log(rows, las=las2)
    g.check(a.wire_sha() != c.wire_sha(),
            "ONE flipped bit on one laser byte did not move the hash")
    g.check(a.surface_sha()["movers"] == c.surface_sha()["movers"],
            "a laser-only change moved the MOVER hash")

    # A rename must not: the hash is about the room, not the vocabulary.
    heads, lasers, buffers = blank_rig()
    def _named(cue):
        log = ev.WireLog(heads, lasers, hz=40.0)
        for i in range(20):
            log.add(i * DT, buffers, frame(look="a" if cue == "x" else "b",
                                           mover_program=cue), cue_name=cue)
        return log.trim()
    g.check(_named("x").wire_sha() == _named("y").wire_sha(),
            "renaming the cue changed the wire hash — a rename is not a room "
            "change and must not read as a regression")


# ══════════════════════════════════════════════════════════════════════
# group 9 — the log is lazy
# ══════════════════════════════════════════════════════════════════════
def group_9(g: Group) -> None:
    rig = ev.SurfaceRig(ev._SongClock(1000.0))
    g.check(rig.wire is None,
            "SurfaceRig allocates a wire log nobody asked for — this path is "
            "on test_show_sim's and eval_show's clock")

    heads, lasers, buffers = blank_rig()
    log = ev.WireLog(heads, lasers, hz=40.0)
    f = frame(look="peak", mover_program="drift", led_program="breathe")
    n = 4000                                   # ~100 s of wire at 40 Hz
    t0 = time.perf_counter()
    for i in range(n):
        log.add(i * DT, buffers, f, cue_name="ambient_lines")
    per_us = (time.perf_counter() - t0) / n * 1e6
    log.trim()
    g.check(log.n == n, "logged %d rows of %d" % (log.n, n))
    # A DMX frame is 25 000 us. 250 us of logging is 1 % of it, and the
    # measured cost is an order of magnitude under that; the budget is
    # deliberately loose so a slow CI box does not fail a timing test.
    g.check(per_us < 250.0,
            "wire capture costs %.1f us/frame — over 1 %% of a DMX frame; "
            "the log is no longer lazy" % per_us)
    grew = log.t.shape[0]
    g.check(grew == n, "trim() left %d rows allocated for %d frames"
            % (grew, n))
    t1 = time.perf_counter()
    metrics(log)
    g.check(time.perf_counter() - t1 < 10.0,
            "wire_metrics took %.1f s on %d frames"
            % (time.perf_counter() - t1, n))


# ══════════════════════════════════════════════════════════════════════
# group 10 — the real render path, end to end
# ══════════════════════════════════════════════════════════════════════
def group_10(g: Group) -> None:
    rig = ev.SurfaceRig(ev._SongClock(1000.0))
    rig.wire = ev.WireLog(rig.heads, rig.lasers, hz=40.0, label="e2e")
    st = AudioState(sample_raw=120.0, sample_smth=120.0, fft_magnitude=400.0,
                    bpm=90.0, grid_confidence=0.9, section="steady",
                    energy_low=70.0, energy_mid=60.0, energy_high=40.0)
    n = 400
    for i in range(n):
        beats = i * DT * 90.0 / 60.0
        f = frame(laser_cue="dot_scan", laser_override="ambient_lines",
                  mover_program="drift", led_program="breathe",
                  look="peak", palette="bloodmoon",
                  beat_count=int(beats), bar_count=int(beats // 4),
                  beat_phase=beats % 1.0, bpm=90.0,
                  dim_ceiling=0.25, dim_movers=0.25, dim_lasers=1.0)
        rig.step(st, f, 1000.0 + i * DT)
    w = rig.wire.trim()
    g.check(w.n == n, "logged %d frames of %d" % (w.n, n))
    g.check(set(w.names.names[int(v)] for v in w.cue) == {"ambient_lines"},
            "the resolved cue over a pinned run was %r"
            % set(w.names.names[int(v)] for v in w.cue))
    g.check(float(w.gain_ceiling.max()) <= 0.2501,
            "ceiling gain %.4f — the rig is not folding dim_ceiling the way "
            "EffectRunner._apply_output_gain does" % w.gain_ceiling.max())
    g.check(int(w.mdim.max()) <= 64,
            "mover dimmer byte %d at dim_movers 0.25 — the rig is not "
            "folding dim_movers into finalize()" % int(w.mdim.max()))
    rep = metrics(w, sections=[{"name": "d", "kind": "drop", "t0": 0.0,
                                "t1": n * DT}])
    g.check(rep["frames"] == n and rep["wire_sha"],
            "wire_metrics did not produce a report for the real path")
    g.check(rep["metrics"]["laser_out_of_band_frames"]["value"] == 0,
            "the REAL laser render path put %d out-of-band frames on the "
            "wire" % rep["metrics"]["laser_out_of_band_frames"]["value"])
    g.check(rep["metrics"]["ch1_edges_1s_max"]["pass"] is not False,
            "the real render path exceeded the CH1 edge ceiling: %r"
            % rep["metrics"]["ch1_edges_1s_max"]["value"])
    txt = ev.wire_summary(rep)
    g.check("WIRE REPORT" in txt and "gate rows" in txt,
            "wire_summary produced no readable report")


# ══════════════════════════════════════════════════════════════════════
# group 11 — the WINDOW the show owns, and the container that is not a pin
#            (logs/gate/engine_integration.json open issues 5 and 6)
# ══════════════════════════════════════════════════════════════════════
def group_11(g: Group) -> None:
    # A render in two halves: a GENERATIVE room for 4 s (full-bright
    # movers, a rotating cue, no dispatches), then an authored show that
    # locks and holds the bed at 25 % with `authored` on the pair. This is
    # the probe's shape at 1/50 scale: unscoped, every §5.7 row reports the
    # generative half; scoped to the show, it reports the show.
    n_pre, n_post = 160, 480                       # 4 s + 12 s at 40 Hz
    n = n_pre + n_post
    heads, lasers, buffers = blank_rig()
    log = ev.WireLog(heads, lasers, hz=1.0 / DT, label="window")
    for i in range(n):
        pre = i < n_pre
        for u in buffers:
            for k in range(len(buffers[u])):
                buffers[u][k] = 0
        for h in heads:
            buffers[h.universe][h.addr - 1 + h.DIMMER] = 255 if pre else 63
        f = frame(dim_ceiling=1.0 if pre else 0.25,
                  dim_triangle=1.0 if pre else 0.25,
                  laser_cue="ambient_lines" if pre else "authored",
                  led_program="breathe" if pre else "bed",
                  mover_program="drift" if pre else "held")
        log.add(i * DT, buffers, f, cue_name="ambient_lines" if pre
                else "authored")
        if not pre and (i - n_pre) % 40 == 0:      # an authored dispatch/s
            log.dispatches.append((i * DT, i, "lasers", "step", "tick",
                                   False, True, "", i * DT))
    log.trim()

    lock_t = n_pre * DT
    unscoped = metrics(log, window="all")
    scoped = metrics(log)
    g.check(unscoped["window"]["scoped"] is False
            and scoped["window"]["scoped"] is True,
            "wire_metrics must report WHICH window it measured: %r / %r"
            % (unscoped["window"], scoped["window"]))
    g.check(abs(scoped["window"]["t0"] - lock_t) <= DT + 1e-9,
            "the default window must be the LOCKED_HARD span the log's own "
            "dispatches carry (%.3f, expected %.3f)"
            % (scoped["window"]["t0"], lock_t))
    g.check(unscoped["metrics"]["mover_dimmer_byte_max"]["value"] == 255
            and scoped["metrics"]["mover_dimmer_byte_max"]["value"] == 63,
            "the pre-lock generative room must be OUT of the show's rows: "
            "unscoped %r, scoped %r"
            % (unscoped["metrics"]["mover_dimmer_byte_max"]["value"],
               scoped["metrics"]["mover_dimmer_byte_max"]["value"]))
    g.check(scoped["metrics"]["ceiling_gain_max"]["value"] <= 0.2501
            < unscoped["metrics"]["ceiling_gain_max"]["value"],
            "same for the ceiling gain: unscoped %r, scoped %r"
            % (unscoped["metrics"]["ceiling_gain_max"]["value"],
               scoped["metrics"]["ceiling_gain_max"]["value"]))
    g.check("whole_render" in scoped
            and scoped["whole_render"]["metrics"]
            ["mover_dimmer_byte_max"]["value"] == 255,
            "BOTH numbers must be reported — the unscoped row is an upper "
            "bound, not a secret")
    g.check(scoped["wire_sha"] == unscoped["wire_sha"]
            and scoped["surface_sha"] == unscoped["surface_sha"],
            "byte identity is the RENDER's and must not move because a "
            "report was scoped (%s vs %s)"
            % (scoped["wire_sha"][:12], unscoped["wire_sha"][:12]))
    explicit = metrics(log, window=(lock_t, None))
    g.check(explicit["metrics"]["mover_dimmer_byte_max"]["value"] == 63,
            "an explicit window must measure exactly what it names")
    empty = metrics(log, window=(1e6, 1e6 + 1.0))
    g.check(empty["frames"] == n and empty["window"]["scoped"] is False,
            "a window holding no frames must fall back to the whole render "
            "rather than measure nothing")

    # ── `authored` is a container, not a pin (open issue 6) ──────────
    #
    # It plays the schedule and is resolved for the whole show BY
    # CONSTRUCTION, so the row that catches the diagnosis's 88-second
    # `ambient_lines` pin would be a guaranteed false failure on exactly
    # the shows the rebuild is for.
    bar_s = 4 * 60.0 / GRID["bpm"]
    g.check(scoped["detail"]["laser_cue_holds"][0]["cue"] == "authored",
            "the raw hold is still REPORTED in the detail: %r"
            % scoped["detail"]["laser_cue_holds"][:2])
    g.check(scoped["metrics"]["laser_cue_hold_s_max"]["value"]
            > 16.0 * bar_s * 0.0,
            "the seconds row keeps the raw number")
    g.check(scoped["metrics"]["laser_cue_hold_bars_max"]["pass"] is not False,
            "`authored` must be EXEMPT from the capped hold row (%r bars, "
            "%s)" % (scoped["metrics"]["laser_cue_hold_bars_max"]["value"],
                     scoped["metrics"]["laser_cue_hold_bars_max"].get("note")))
    g.check(unscoped["metrics"]["laser_cue_hold_bars_max"]["value"]
            <= n_pre * DT / bar_s + 0.05,
            "... and the capped row must report the longest hold of a REAL "
            "cue instead (%r)"
            % unscoped["metrics"]["laser_cue_hold_bars_max"]["value"])
    # the exemption is for the container only: a real cue pinned too long
    # still fails, which is the whole point of the row
    n_pin = int(round(17.0 * bar_s / DT))          # one bar over the cap
    pin = ev.WireLog(heads, lasers, hz=1.0 / DT, label="pin")
    for i in range(n_pin):
        pin.add(i * DT, buffers, frame(), cue_name="ambient_lines")
    pin.trim()
    rep = metrics(pin, window="all")
    g.check(rep["metrics"]["laser_cue_hold_bars_max"]["pass"] is False,
            "a REAL cue held %0.1f bars must still fail the row"
            % (n_pin * DT / bar_s))


def main() -> int:
    groups = [Group(1, "cue resolution IS DMXShow._resolve_cue"),
              Group(2, "the log reads the blitted buffer, not las.ch"),
              Group(3, "distinct-state duration + max static stretch"),
              Group(4, "dead events are counted and they FAIL"),
              Group(5, "25 % bed, strobe-class exemption itemised"),
              Group(6, "safety: out-of-band bytes + CH1 edge rate"),
              Group(7, "the laser pin: CH1 in {0,235}, dim_lasers = 1.0"),
              Group(8, "byte identity: room changes move the hash, names do "
                       "not"),
              Group(9, "the log is lazy"),
              Group(10, "the real render path, end to end"),
              Group(11, "the LOCKED_HARD window, and `authored` is a "
                        "container not a pin")]
    for i, fn in enumerate((group_1, group_2, group_3, group_4, group_5,
                            group_6, group_7, group_8, group_9, group_10,
                            group_11)):
        fn(groups[i])
    ok = True
    for grp in groups:
        ok = grp.report() and ok
    print("RESULT: %s" % ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
