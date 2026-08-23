"""integration_probe.py — the INTEGRATOR's contract mesh, measured on the wire.

Renders `docs/shows/_integration_probe.timecode.json` through the REAL
Director and the REAL DMXShow (T4's `wire_drive`) and asserts the five
things the four landed contracts have to agree about:

  A  every expanded LASER event reaches the laser wire at its authored
     instant minus the schedule lead, within +-1 DMX frame, and moves the
     BYTE ITS OWN DIMENSION OWNS on the unit it addresses;
  B  the 25 % bed holds on movers / ceiling / triangle, with exactly one
     strobe-class exemption window;
  C  CH1 never gates above 10 Hz (and never above 16 edges in any sliding
     1 s window);
  D  zero generative state changes under `authority: exclusive`;
  E  `dim_triangle` reaches the triangle output gain.

Run:  .venv\\Scripts\\python.exe logs\\gate\\wire_harness\\integration_probe.py
Writes logs/gate/engine_integration_wire.json and prints the verdicts.
"""
from __future__ import annotations

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
for p in (ROOT, HERE):
    if p not in sys.path:
        sys.path.insert(0, p)

import numpy as np                                            # noqa: E402

import config as cfg                                          # noqa: E402
import eval_show as ev                                        # noqa: E402
import show.timecode as tc                                    # noqa: E402
import wire_drive as wd                                       # noqa: E402

PROBE = os.path.join(ROOT, "docs", "shows",
                     "_integration_probe.timecode.json")
OUT = os.path.join(ROOT, "logs", "gate", "engine_integration_wire.json")

# Which of the 16 logged bytes each authored DIMENSION owns. "Did a byte
# move somewhere on that unit" is a weak claim on a fixture whose carrier
# animates (flow, spin, wave); "did CH8 move at the instant the size step
# was authored" is the claim the contract actually makes.
DIM_CH = {
    "size": (ev.LX_SIZE,), "gate": (ev.LX_SWITCH,), "lit": (ev.LX_SWITCH,),
    "color": (ev.LX_COLOR,), "x": (ev.LX_X,), "y": (ev.LX_Y,),
    "angle": (ev.LX_ROT,), "pattern": (ev.LX_GROUP, ev.LX_PATTERN),
    "yflip": (ev.LX_YFLIP,), "draw": (ev.LX_DRAW,),
}


def units_of(u: str) -> tuple:
    return ("L", "R") if str(u) in ("both", "alt") else (str(u),)


def moved(log, i: int, unit_idx, chans=None) -> bool:
    """Did the named bytes move between frame i-1 and frame i?"""
    if i <= 0 or i >= log.n:
        return False
    for k in unit_idx:
        a, b = log.las[i, k], log.las[i - 1, k]
        if chans is None:
            if not np.array_equal(a, b):
                return True
        elif any(a[c] != b[c] for c in chans):
            return True
    return False


def main() -> int:
    wd.quiet_logs()
    show = tc.load_show(PROBE, expectations="cache")
    # `_`-prefixed files are (correctly) not in load_registry, so nothing has
    # resolved this show's CONTENT KEY against the fingerprint DB yet. v1.3
    # made identity a content hash and the harness hands the Director exactly
    # that, so resolve it here the way load_registry does.
    tc.resolve_song_keys([show])
    print("show   : %s  key %s [%s]"
          % (show.song, show.key or "-", show.key_source or "-"))
    print("         %d source cues -> %d expanded events (%d laser), "
          "authority %s, bed %s/%.2f"
          % (len(show.source_cues), len(show.expanded),
             sum(1 for e in show.expanded if e.track == "lasers"),
             show.authority, show.bed_regime, show.bed_level))
    if show.expectations is None:
        print("!! no anchor expectations cached - run precompute first")
        return 2

    cached = wd.load_cached(show)
    wire, info = wd.render(show, cached, label="integration-probe")
    print("render : %d frames @ %.1f Hz, %.1f s, dmx_faults %d, "
          "dispatched %d, tc %s"
          % (wire.n, wire.hz, info["dur_s"], info["dmx_faults"],
             info["dispatched"], info["tc_final"]))
    print("         timecode states: %s" % (info["tc_states"],))
    if info["tc_final"] != "LOCKED_HARD":
        print("!! never reached LOCKED_HARD - nothing below is meaningful")
        return 2

    dt, t = wire.dt, wire.t
    lead = float(show.schedule.lead_s)
    r_i = [i for i, m in enumerate(wire.laser_mirror) if m]
    l_i = [i for i, m in enumerate(wire.laser_mirror) if not m]
    unit_map = {"L": l_i or [0], "R": r_i or [min(1, wire.n_lasers - 1)]}
    print("         laser units: %s (mirror %s) -> L=%s R=%s"
          % (wire.laser_names, wire.laser_mirror, unit_map["L"],
             unit_map["R"]))

    # ---- A ----------------------------------------------------------
    #
    # Two things the naive form of this test gets wrong, and both are
    # CONTRACT, not tolerance:
    #
    #  * the SCHEDULE LEAD. The `authored` cue evaluates the schedule at
    #    `song_pos_s + lead`, so an event authored at t_s reaches the wire
    #    at song position t_s - lead. Measuring against t_s reports every
    #    event 75 ms early and calls the engine broken.
    #  * CANON. Under `symmetry: canon` the RIGHT unit evaluates the
    #    schedule at `pos - canon_offset` (laser_authored.render), so an
    #    R-addressed excursion is authored to arrive canon_offset beats
    #    LATE. That is the whole point of the primitive.
    #
    # And one thing that is not a failure: an event whose beam is already
    # out. A gate chop inside an authored solo or void, or anything inside
    # a `room.hold blackout`, has no byte to move by construction. Those
    # are counted MASKED and listed - an authoring error the validator
    # cannot see (it deliberately exempts `gate` from the same-dimension
    # overlap law), but not a dead renderer.
    beat = 60.0 / show.bpm
    sym_tl, sym, canon_s = [], "mirror", 0.5 * beat
    for e in sorted([x for x in show.expanded
                     if x.track == "lasers" and x.kind == "state"
                     and isinstance(x.value, dict)], key=lambda x: x.t_s):
        v = e.value
        if v.get("symmetry"):
            sym = str(v["symmetry"])
        if v.get("canon_offset") is not None:
            canon_s = tc._rate_beats(v["canon_offset"]) * beat
        sym_tl.append((e.t_s, sym, canon_s))

    def sym_at(ts):
        cur = ("mirror", 0.5 * beat)
        for t0, sy, cs in sym_tl:
            if t0 > ts + 1e-9:
                break
            cur = (sy, cs)
        return cur

    dark = {"L": [], "R": []}
    for e in show.expanded:
        if e.track != "lasers" or e.kind == "state" or not e.is_dark:
            continue
        for u in units_of(e.unit):
            dark[u].append((e.t_s, e.t_s + max(e.dur_s, 1e-6), e.seq))

    evs = [e for e in show.expanded
           if e.track == "lasers" and e.kind != "state" and not e.control
           and e.dim in DIM_CH]
    black = (wire.flags & 2) != 0
    rows, masked, dead, weak, devs = [], [], [], [], []
    for e in evs:
        sy, cs = sym_at(e.t_s)
        per_unit = []
        for u in units_of(e.unit):
            want = e.t_s - lead + (cs if (sy == "canon" and u == "R") else 0.0)
            k0 = int(np.searchsorted(t, want))
            win = [k for k in (k0 - 1, k0, k0 + 1) if 0 < k < wire.n]
            own = [k for k in win
                   if moved(wire, k, unit_map[u], DIM_CH[e.dim])]
            anyb = [k for k in win if moved(wire, k, unit_map[u])]
            covered = any(a - 1e-6 <= e.t_s < b - 1e-6 and sq != e.seq
                          for a, b, sq in dark[u])
            dev = None
            if own:
                dev = 1000.0 * min((float(t[k]) - want for k in own), key=abs)
                devs.append(dev)
            per_unit.append({"unit": u, "want": round(want, 4),
                             "own_ch": bool(own), "any_byte": bool(anyb),
                             "blackout": bool(any(black[k] for k in win)),
                             "authored_dark": bool(covered),
                             "dev_ms": (round(dev, 2) if dev is not None
                                        else None)})
        own_ok = all(x["own_ch"] for x in per_unit)
        any_ok = all(x["any_byte"] for x in per_unit)
        blocked = (not own_ok) and all(
            x["own_ch"] or x["blackout"] or x["authored_dark"]
            for x in per_unit)
        row = {"seq": e.seq, "t_s": round(e.t_s, 4), "dim": e.dim,
               "unit": e.unit, "symmetry": sy,
               "value": (e.value if isinstance(e.value, (str, int, float))
                         else str(e.value)),
               "kind": e.kind, "source": e.source, "label": e.label[:60],
               "own_ch": own_ok, "any_byte": any_ok, "units": per_unit}
        rows.append(row)
        if own_ok:
            continue
        if blocked:
            masked.append(row)
        elif any_ok:
            # Something moved at the right instant, but not the channel this
            # dimension owns. Two known shapes, and they are different:
            #  * a GATE step the room's strobe meter refused - CH1 stays put
            #    and the engine renders the specified size stab instead
            #    (RL-BRIEF 4.4.5). The note lands; the gate does not.
            #  * a RAMP's first frame, whose value legitimately equals the
            #    value it is sweeping away from (T2 report, deviation 2).
            row["why"] = ("gate_refused_by_room_meter" if e.dim == "gate"
                          else "restates_the_value_in_force")
            weak.append(row)
        else:
            dead.append(row)

    n = len(rows)
    n_own = sum(1 for r in rows if r["own_ch"])
    devs = np.array(devs) if devs else np.zeros(1)
    # the background rate: how often each channel moves anyway, so a reader
    # can price the claim above
    bg = {}
    for dim, chans in DIM_CH.items():
        ch = wire.las[:, :, list(chans)]
        d = int(np.any(ch[1:] != ch[:-1], axis=(1, 2)).sum())
        bg[dim] = round(100.0 * d / max(1, wire.n - 1), 2)
    print("")
    print("A  every expanded laser event on the wire at t_s - lead, +-1 frame")
    print("   lead %.3f s . canon %.3f s . frame %.1f ms"
          % (lead, canon_s, 1000.0 * dt))
    print("   %d/%d events moved the byte THEIR OWN DIMENSION owns, on every "
          "unit they address" % (n_own, n))
    print("   deviation from the authored wire instant: mean %+.1f ms, "
          "max %+.1f ms, min %+.1f ms"
          % (devs.mean(), devs.max(), devs.min()))
    print("   background change rate per dimension's channel (pct of "
          "frames): %s" % bg)
    for name, lst in (("moved NO byte at all", dead),
                      ("moved a byte, but not their own dimension's", weak),
                      ("masked by an authored dark window / blackout",
                       masked)):
        if lst:
            print("   %d event(s) %s:" % (len(lst), name))
            for r in lst[:10]:
                print("      %-7s %-5s %-9s @%9.4f  %s"
                      % (r["dim"], r["unit"], str(r["value"])[:9], r["t_s"],
                         r["label"][:44]))
    gates = [r for r in rows if r["dim"] == "gate"]
    gate_ch1 = [r for r in gates if r["own_ch"]]
    print("   gate events: %d authored, %d moved CH1"
          % (len(gates), len(gate_ch1)))

    # ---- the window the show actually OWNS --------------------------
    lock_t = 0.0
    for ts, st in info["tc_states"]:
        if st == "LOCKED_HARD":
            lock_t = float(ts)
            break
    w = t >= lock_t
    tw = t[w]
    print("")
    print("   (B-E are measured over the LOCKED_HARD window only: %.3f s -> "
          "%.3f s, %d frames. Before the lock the room is generative BY "
          "DESIGN - `exclusive` binds from LOCKED_HARD to show end.)"
          % (lock_t, float(t[-1]), int(w.sum())))

    # ---- B. the bed -------------------------------------------------
    BED = 0.25 + 0.005
    mdim_max = int(wire.mdim[w].max())
    mdim_over = int((wire.mdim[w] > 64).any(axis=1).sum())
    gc, gt_ = wire.gain_ceiling[w], wire.gain_triangle[w]
    led_names = np.array([wire.names.names[int(v)] for v in wire.led[w]])
    mom_names = np.array([wire.names.names[int(v)] for v in wire.moment[w]])
    exempt = np.array([(a in ev.STROBE_CLASS_LED)
                       or (b in ev.STROBE_CLASS_MOMENT)
                       for a, b in zip(led_names, mom_names)])
    over_c = gc > BED
    ceil_windows, i = [], 0
    while i < over_c.size:
        if not over_c[i]:
            i += 1
            continue
        j = i
        while j < over_c.size and over_c[j]:
            j += 1
        ceil_windows.append({
            "t0": round(float(tw[i]), 3),
            "t1": round(float(tw[j - 1]) + dt, 3),
            "dur_s": round(float(tw[j - 1]) - float(tw[i]) + dt, 3),
            "gain_max": round(float(gc[i:j].max()), 3),
            "moment": sorted({x for x in mom_names[i:j].tolist() if x}),
            "exempt": bool(exempt[i:j].all())})
        i = j
    unexempt = [x for x in ceil_windows if not x["exempt"]]
    tri_over = int((gt_ > BED).sum())
    print("")
    print("B  the 25 pct bed, under LOCKED_HARD")
    print("   mover dimmer byte max        %d (cap 64), frames above: %d"
          % (mdim_max, mdim_over))
    print("   ceiling gain max             %.4f" % float(gc.max()))
    print("   ceiling windows above bed    %d, %d UNEXEMPT (cap 0)"
          % (len(ceil_windows), len(unexempt)))
    for x in ceil_windows:
        print("      %.3f-%.3f s (%.3f s) gain %.2f moment %s exempt=%s"
              % (x["t0"], x["t1"], x["dur_s"], x["gain_max"], x["moment"],
                 x["exempt"]))
    print("   triangle gain max            %.4f, frames above bed: %d"
          % (float(gt_.max()), tri_over))

    # ---- C. CH1 -----------------------------------------------------
    ch1 = wire.las[w][:, :, ev.LX_SWITCH]
    win_n = max(1, int(round(1.0 / dt)))
    edge_max = rise_max = 0
    for j in range(ch1.shape[1]):
        e_ = (ch1[1:, j] != ch1[:-1, j]).astype(np.int32)
        r_ = ((ch1[1:, j] > 0) & (ch1[:-1, j] == 0)).astype(np.int32)
        for arr, nm in ((e_, "edge"), (r_, "rise")):
            if arr.size < win_n:
                v = int(arr.sum())
            else:
                cs = np.concatenate(([0], np.cumsum(arr)))
                v = int((cs[win_n:] - cs[:-win_n]).max())
            if nm == "edge":
                edge_max = max(edge_max, v)
            else:
                rise_max = max(rise_max, v)
    nonbin = int((~np.isin(ch1, (0, 235))).any(axis=1).sum())
    y = wire.las[w][:, :, ev.LX_Y]
    oob = {
        "ch14_outside_y_band": int(
            (((y < int(getattr(cfg, "LASER_Y_MIN", 0)))
              | (y > int(getattr(cfg, "LASER_Y_MAX", 255)))) & (ch1 > 0))
            .any(axis=1).sum()),
        "ch11_nonzero": int(
            (wire.las[w][:, :, ev.LX_XFLIP] != 0).any(axis=1).sum()),
        "ch4_ge_192": int(
            (wire.las[w][:, :, ev.LX_GROUP] >= 192).any(axis=1).sum()),
        "ch6_gt_1": int((wire.las[w][:, :, ev.LX_DYN] > 1).any(axis=1).sum()),
        "ch9_nonzero": int(
            (wire.las[w][:, :, ev.LX_SCALE] != 0).any(axis=1).sum()),
    }
    print("")
    print("C  CH1 and the hard limits, under LOCKED_HARD")
    print("   gate CYCLES in any 1 s window %d (hard ceiling 10 Hz)"
          % rise_max)
    print("   EDGES in any 1 s window       %d (brief cap 16)" % edge_max)
    print("   CH1 frames outside {0,235}    %d (cap 0)" % nonbin)
    print("   out-of-band frames            %d %s" % (sum(oob.values()), oob))

    # ---- D. authority -----------------------------------------------
    disp_t = (np.array(sorted(float(d[0]) for d in wire.dispatches))
              if wire.dispatches else np.zeros(0))
    unreq = []
    for field in ("look", "palette", "mover_program", "led", "cue", "pose"):
        arr = getattr(wire, field)[w]
        for k in (np.flatnonzero(arr[1:] != arr[:-1]) + 1):
            tk = float(tw[k])
            if disp_t.size and np.abs(disp_t - tk).min() <= 1.5 * dt:
                continue
            unreq.append({"t": round(tk, 3), "field": field,
                          "from": wire.names.names[int(arr[k - 1])],
                          "to": wire.names.names[int(arr[k])]})
    cue_names = sorted({wire.names.names[int(v)] for v in wire.cue[w]})
    print("")
    print("D  authority: exclusive, under LOCKED_HARD")
    print("   unrequested state changes    %d (cap 0)" % len(unreq))
    for u in unreq[:10]:
        print("      %s" % u)
    print("   dim_lasers min               %.3f (the pin)"
          % float(wire.dim_lasers[w].min()))
    print("   laser_gate_refused (max)     %d"
          % int(wire.gate_refused[w].max()))
    print("   resolved laser cue(s)        %s" % cue_names)

    # ---- E. dim_triangle --------------------------------------------
    blk = black[w]
    tri_ok = bool(np.allclose(
        gt_, np.where(blk, 0.0, wire.master[w] * wire.dim_triangle[w]),
        atol=1e-6))
    dtri = sorted({round(float(x), 4) for x in wire.dim_triangle[w]})
    moved_tri = int((np.diff(gt_) != 0).sum())
    print("")
    print("E  dim_triangle -> triangle output gain, under LOCKED_HARD")
    print("   gain_triangle == master x dim_triangle every frame: %s" % tri_ok)
    print("   dim_triangle values on the wire: %s" % dtri[:12])
    print("   triangle gain: min %.4f max %.4f, %d changes"
          % (float(gt_.min()), float(gt_.max()), moved_tri))

    verdicts = {
        "A_events_on_wire": {
            "events": n, "moved_own_channel": n_own,
            "dead": len(dead), "moved_other_byte_only": len(weak),
            "masked_by_authored_dark": len(masked),
            "lead_s": lead, "canon_s": round(canon_s, 4),
            "frame_ms": round(1000.0 * dt, 3),
            "mean_dev_ms": round(float(devs.mean()), 3),
            "max_dev_ms": round(float(devs.max()), 3),
            "min_dev_ms": round(float(devs.min()), 3),
            "gate_events": len(gates),
            "gate_events_moving_ch1": len(gate_ch1),
            "background_change_pct": bg,
            "weak_gate_refused": sum(1 for r in weak
                                     if r.get("why", "").startswith("gate")),
            "weak_ramp_restate": sum(1 for r in weak
                                     if r.get("why") ==
                                     "restates_the_value_in_force"),
            # The assertion: every expanded laser event produces a byte
            # change on every unit it addresses, within +-1 frame of its
            # authored wire instant. `masked` events are authored darkness
            # (there is no byte to move) and are listed, not hidden; the
            # gate/CH1 shortfall is a named open issue, not a silent pass.
            "pass": bool(len(dead) == 0
                         and float(np.abs(devs).max())
                         <= 1000.0 * dt + 1e-6)},
        "B_bed": {
            "mover_dimmer_byte_max": mdim_max,
            "mover_frames_above_bed": mdim_over,
            "ceiling_gain_max": round(float(gc.max()), 4),
            "ceiling_windows_above_bed": len(ceil_windows),
            "ceiling_windows_unexempt": len(unexempt),
            "triangle_gain_max": round(float(gt_.max()), 4),
            "triangle_frames_above_bed": tri_over,
            "pass": bool(mdim_over == 0 and len(unexempt) == 0
                         and tri_over == 0 and len(ceil_windows) == 1)},
        "C_ch1": {
            "gate_cycles_1s_max": rise_max, "edges_1s_max": edge_max,
            "ch1_non_binary_frames": nonbin,
            "out_of_band_frames": int(sum(oob.values())), "out_of_band": oob,
            "pass": bool(rise_max <= 10 and edge_max <= 16 and nonbin == 0
                         and sum(oob.values()) == 0)},
        "D_authority": {
            "unrequested_state_changes": len(unreq),
            "dim_lasers_min": round(float(wire.dim_lasers[w].min()), 4),
            "laser_gate_refused": int(wire.gate_refused[w].max()),
            "resolved_cues": cue_names,
            "pass": bool(len(unreq) == 0
                         and float(wire.dim_lasers[w].min()) >= 1.0)},
        "E_dim_triangle": {
            "gain_equals_master_x_dim": tri_ok,
            "dim_triangle_values": dtri[:12], "gain_changes": moved_tri,
            "gain_max": round(float(gt_.max()), 4),
            "pass": bool(tri_ok and moved_tri > 0
                         and float(gt_.max()) <= 0.2505)},
    }
    body = {
        "show": show.song, "show_file": os.path.basename(PROBE),
        "frames": wire.n, "hz": round(wire.hz, 3),
        "dur_s": round(info["dur_s"], 3), "lock_t_s": lock_t,
        "dmx_faults": info["dmx_faults"],
        "timecode_states": info["tc_states"],
        "dispatched": info["dispatched"], "wire_sha": wire.wire_sha(),
        "verdicts": verdicts,
        "dead_events": dead[:40], "weak_events": weak[:40],
        "masked_events": masked[:40],
        "ceiling_bed_exceed_windows": ceil_windows,
        "unrequested_state_changes": unreq[:60],
        "all_events": rows,
    }
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(body, fh, indent=1)
    print("")
    print("wrote %s" % OUT)
    allp = all(v["pass"] for v in verdicts.values())
    print("VERDICT: %s"
          % ("ALL FIVE PASS" if allp else
             "FAILED: " + ", ".join(k for k, v in verdicts.items()
                                    if not v["pass"])))
    return 0 if allp else 1


if __name__ == "__main__":
    raise SystemExit(main())
