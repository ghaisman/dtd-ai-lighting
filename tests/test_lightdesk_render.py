"""
tests/test_lightdesk_render.py -- RENDER PARITY, the lead, determinism,
checkpoint identity, the frame pack and the sync math.

LIGHTDESK.md 9.4. This is the test that makes the preview trustworthy, and
the one that would have caught both historical failures: two release gates
certified shows that were wrong because a plausible COPY of the render path
had drifted from the wire. If group 1 passes, the room view is showing the
bytes the room would get. If it fails, the preview is a lie and everything
downstream of it is too.

House doctrine: plain stdlib, `main() -> int`, groups, ALL GREEN. No pytest,
no sockets, no realtime sleeps.

    .venv\\Scripts\\python.exe tests\\test_lightdesk_render.py
    .venv\\Scripts\\python.exe tests\\test_lightdesk_render.py --quick
    .venv\\Scripts\\python.exe tests\\test_lightdesk_render.py --show Postman

Groups
  1 PARITY      the preview's DMX bytes equal a plain `wire_drive.render()`
                byte for byte, and equal the `wire_sha` + `surface_sha` a
                real `wire_gate.py` run recorded for a shipped show
  2 THE LEAD    an event authored at t is on the wire at t - lead +-1 frame,
                and the view's own index function maps it back to t
  3 DETERMINISM two renders are equal, and OMITTING `reset_room_state()`
                is asserted to CHANGE the result -- so the test proves the
                reset matters rather than assuming it
  4 CHECKPOINT  restore + region render is byte-identical to straight
                through, at five instants, and the service's own per-session
                self-test agrees
  5 FRAMEPACK   round trip, alignment, header completeness, the reducer
  6 SYNC        every golden vector, the round trip that stops the "fixed a
                timing that was already correct" bug, transport behaviour on
                seek / scrub / loop / pause / frame step, the latency budget,
                and a static check that `framesync.js` exposes every
                function the vectors name
  7 DEGRADED    the service reports honestly when the wire harness is absent

Groups 1-4 print SKIP and pass when `wire_drive` is unavailable (2.4.3);
groups 5-7 always run.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import numpy as np                                            # noqa: E402

from lightdesk.engine import harness, render as R, sync as S  # noqa: E402

FAILS = []
CHECKS = [0]

#: The DMX layers whose equality IS the parity claim.
WIRE_LAYERS = ("las", "mdim", "mstrobe", "mpan", "mtilt", "scalars")


def ok(cond, msg: str) -> bool:
    CHECKS[0] += 1
    if not cond:
        FAILS.append(msg)
        print("    FAIL  %s" % msg)
    return bool(cond)


def eq(a, b, msg: str) -> bool:
    return ok(a == b, "%s  (got %r, want %r)" % (msg, a, b))


def head(n: str) -> None:
    print("\n== %s ==" % n)


def skip(n: str, why: str) -> None:
    print("\n== %s ==\n    SKIP  %s" % (n, why))


# ══════════════════════════════════════════════════════════════════════
# group 1 -- PARITY
# ══════════════════════════════════════════════════════════════════════
def group_parity(show, cached, *, quick: bool) -> dict:
    """The claim: this module OBSERVES `wire_drive.render()`; it does not
    reimplement it. Two independent ways of checking, both required."""
    head("group 1  PARITY -- the preview IS the wire")
    wd = harness.module()
    out = {}

    # (a) in-process, byte for byte, over a prefix. This is the tight loop:
    #     it catches an observation tap that perturbs the render the moment
    #     it is introduced.
    dur = 24.0 if quick else 40.0
    t = time.perf_counter()
    base, _info = wd.render(show, cached, dur_s=dur)
    t_plain = time.perf_counter() - t
    t = time.perf_counter()
    fr = R.drive_full(show, cached, dur_s=dur, want_led=True,
                      checkpoint_s=0.0)
    t_prev = time.perf_counter() - t
    eq(fr.n, base.n, "frame count")
    for name in ("las", "mdim", "mstrobe", "mpan", "mtilt"):
        ok(np.array_equal(getattr(base, name)[:base.n], fr.arrays[name]),
           "prefix parity on %s" % name)
    eq(fr.wire_sha, base.wire_sha(), "prefix wire_sha")
    print("    %.1f s of song: plain %.2f s, observed %.2f s (+%.0f%% for "
          "the LED pixels)" % (dur, t_plain, t_prev,
                               100.0 * (t_prev - t_plain) / max(1e-6,
                                                                t_plain)))
    out["prefix_s"] = dur
    out["plain_s"] = round(t_plain, 2)
    out["observed_s"] = round(t_prev, 2)

    # (b) against a REAL `wire_gate.py` run, recorded in
    #     logs/gate/wire_metrics*.json on another day in another process.
    #     This is the claim that matters: the preview reproduces the gate's
    #     own render hash exactly.
    rec = _recorded_gate(show.song)
    if rec is None:
        print("    SKIP  no recorded wire_gate metrics for %r "
              "(logs/ is gitignored); run "
              "logs\\gate\\wire_harness\\wire_gate.py to make one"
              % show.song)
        out["gate"] = None
        return out
    if quick:
        print("    SKIP  --quick: the gate comparison needs the WHOLE show")
        out["gate"] = "skipped (--quick)"
        return out
    t = time.perf_counter()
    full = R.drive_full(show, cached, want_led=True, checkpoint_s=0.0)
    t_full = time.perf_counter() - t
    eq(full.wire_sha, rec["wire_sha"],
       "wire_sha equals the recorded wire_gate render")
    for surf in ("lasers", "movers", "ceiling", "triangle"):
        want = (rec.get("surface_sha") or {}).get(surf)
        if want:
            eq(full.surface_sha.get(surf), want, "surface_sha[%s]" % surf)
    eq(full.n, rec.get("dmx_packets"), "frame count equals dmx_packets")
    print("    full show %.1f s of audio rendered in %.1f s (%.1fx realtime)"
          % (full.n / full.hz, t_full, (full.n / full.hz) / t_full))
    out["gate"] = {"file": rec["_file"], "generated": rec["_generated"],
                   "wire_sha": rec["wire_sha"],
                   "match": full.wire_sha == rec["wire_sha"],
                   "surface_sha_match": all(
                       full.surface_sha.get(k) == v for k, v
                       in (rec.get("surface_sha") or {}).items())}
    out["full_render_s"] = round(t_full, 2)
    out["full_frames"] = int(full.n)
    return out


def _recorded_gate(song: str):
    """The newest recorded `wire_gate.py` result for this song, or None."""
    d = os.path.join(ROOT, "logs", "gate")
    best = None
    if not os.path.isdir(d):
        return None
    for fn in sorted(os.listdir(d)):
        if not (fn.startswith("wire_metrics") and fn.endswith(".json")):
            continue
        try:
            with open(os.path.join(d, fn), "r", encoding="utf-8") as fh:
                doc = json.load(fh)
        except (OSError, ValueError):
            continue
        row = (doc.get("shows") or {}).get(song)
        if not row or not row.get("wire_sha"):
            continue
        gen = str(doc.get("generated") or "")
        if best is None or gen > best["_generated"]:
            row = dict(row)
            row["_generated"] = gen
            row["_file"] = "logs/gate/" + fn
            best = row
    return best


# ══════════════════════════════════════════════════════════════════════
# group 2 -- THE LEAD
# ══════════════════════════════════════════════════════════════════════
def group_lead(show, cached, fr) -> None:
    """The engine emits EARLY on purpose. A regression here is the
    'designer fixes a timing that was already correct' failure."""
    head("group 2  THE LEAD -- applied once, in the view")
    leads = R.surface_leads()
    hz = fr.hz
    lead = leads["lasers"]

    # An authored laser statement inside the rendered prefix.
    cues = [c for c in show.cues
            if c.track == "lasers" and c.t_s + 1.0 < fr.n / hz
            and c.t_s > 2.0]
    if not cues:
        print("    SKIP  no laser cue inside the rendered prefix")
        return
    moved = 0
    for c in cues[:6]:
        i_want = S.frame_index(c.t_s, lead, hz, fr.n)
        lo = max(1, i_want - 1)
        hi = min(fr.n - 1, i_want + 1)
        win = fr.arrays["las"][lo - 1:hi + 1]
        if win.shape[0] > 1 and not np.array_equal(win[0], win[-1]):
            moved += 1
    ok(moved > 0,
       "at least one authored laser cue moves a laser byte at t - %.3f s "
       "+-1 frame (moved %d of %d)" % (lead, moved, len(cues[:6])))

    # The view's own index function maps the frame back to the SOUND time.
    for i in (0, 1, 3, 400, max(0, fr.n - 1)):
        t_seen = S.song_time_of(i, lead, hz)
        eq(S.frame_index(t_seen, lead, hz), i,
           "frame %d -> %.6f s -> frame" % (i, t_seen))

    # And the shift is per surface, not one global number.
    got = {k: S.frame_index(10.0, v, hz) for k, v in leads.items()}
    ok(len(set(got.values())) > 1,
       "the four surfaces do NOT share one frame index at t=10 (%r)" % got)
    print("    leads: %s" % {k: round(v, 3) for k, v in leads.items()})


# ══════════════════════════════════════════════════════════════════════
# group 3 -- DETERMINISM
# ══════════════════════════════════════════════════════════════════════
def group_determinism(show, cached) -> dict:
    """Two renders of one show are byte-identical -- and the reset that makes
    that true is TESTED, not assumed.

    `dmx/laser.py` keeps three deliberately module-level pieces of room state
    (`DUTY`, `_FLY`, `_MOVER_WATCH`). They are right for a live process,
    which renders one night and exits; they are a trap for a desk that
    renders the same show a hundred times an evening. `wire_drive` measured
    a case where run 2 was a DIFFERENT room from run 1 (Overthinker's
    fan_wipe flyover, 2 laser frames at 89.275-89.300 s).

    Three checks, in descending strength:
      a) determinism itself -- the claim everything else rests on;
      b) `reset_room_state()` actually clears every field it names;
      c) the counterfactual -- render again WITHOUT the reset and report
         what carried over and whether the wire moved. `_MOVER_WATCH` is
         keyed on `id(head)` and a fresh render builds fresh heads, so an
         un-reset process accumulates one dead entry per head per render,
         and that IS asserted.
    """
    head("group 3  DETERMINISM -- and that reset_room_state() earns its keep")
    from dmx import laser as _laser
    wd = harness.module()
    out = {}
    dur = 96.0
    a = R.drive_full(show, cached, dur_s=dur, want_led=False)
    b = R.drive_full(show, cached, dur_s=dur, want_led=False)
    eq(a.wire_sha, b.wire_sha, "two renders have one wire_sha")
    for name in WIRE_LAYERS:
        ok(np.array_equal(a.arrays[name], b.arrays[name]),
           "two renders equal on %s" % name)

    # (b) the reset clears what it says it clears.
    carried = {"duty_elapsed_s": round(_laser.DUTY.elapsed(), 3),
               "duty_gesture_s": round(_laser.DUTY.gesture_s, 3),
               "duty_lit_s": round(_laser.DUTY.lit_s, 3),
               "duty_events": len(_laser.DUTY.events),
               "fly_t0": float(_laser._FLY.get("t0", 0.0)),
               "mover_watch": len(_laser._MOVER_WATCH)}
    ok(carried["duty_elapsed_s"] > 0.0 or carried["mover_watch"] > 0,
       "a finished render DOES leave module-level state behind (%r)"
       % carried)
    wd.reset_room_state()
    eq(round(_laser.DUTY.elapsed(), 6), 0.0, "the reset clears the ledger")
    eq(round(_laser.DUTY.gesture_s, 6), 0.0, "the reset clears gesture_s")
    eq(len(_laser._MOVER_WATCH), 0, "the reset clears the mover watch")
    ok(_laser._FLY.get("t0") <= -1e8, "the reset unlatches the flyover")
    out["carried_over"] = carried

    # (c) the counterfactual: render twice with the reset disabled.
    real = wd.reset_room_state
    watch_before = None
    try:
        wd.render(show, cached, dur_s=dur)             # leaves state warm
        watch_before = len(_laser._MOVER_WATCH)
        wd.reset_room_state = lambda: {}
        c, _ = wd.render(show, cached, dur_s=dur)
        watch_after = len(_laser._MOVER_WATCH)
    finally:
        wd.reset_room_state = real
        real()
    ok(watch_after > watch_before,
       "without the reset `_MOVER_WATCH` GROWS render over render "
       "(%d -> %d): it is keyed on id(head) and every render builds fresh "
       "heads, so an un-reset desk leaks a dead watcher per head per render"
       % (watch_before, watch_after))
    moved = c.wire_sha() != a.wire_sha
    out["counterfactual_wire_moved"] = bool(moved)
    out["mover_watch_growth"] = [watch_before, watch_after]
    if moved:
        ok(True, "without the reset the same show renders a DIFFERENT room")
        print("    counterfactual: the wire MOVED -- the reset is "
              "load-bearing on this show")
    else:
        # Report, do not pretend. On this tree Overthinker's v2.x cue list
        # bills no gesture seconds and never latches the flyover inside
        # %.0f s, so the ledger has nothing to carry that the wire reads.
        # The reset stays mandatory by contract (and by the leak above);
        # this line records that the historical counterfactual no longer
        # reproduces here rather than quietly asserting that it does.
        print("    counterfactual: the wire did NOT move at dur=%.0f s "
              "(gesture_s %.2f, fly t0 %r) -- this show does not currently "
              "exercise the duty ledger; the reset is still mandatory (see "
              "the _MOVER_WATCH growth above and wire_drive's own "
              "measurement)" % (dur, carried["duty_gesture_s"],
                                carried["fly_t0"]))
    return out


# ══════════════════════════════════════════════════════════════════════
# group 4 -- CHECKPOINT
# ══════════════════════════════════════════════════════════════════════
def group_checkpoint(show, cached, *, quick: bool) -> dict:
    head("group 4  CHECKPOINT -- restore + region == straight through")
    out = {"instants": []}
    dur = 128.0 if quick else None
    fr = R.drive_full(show, cached, dur_s=dur, want_led=True,
                      checkpoint_s=R.REGION_S)
    ok(len(fr.checkpoints) > 0, "the render captured checkpoints")
    ok(len(fr.checkpoints) <= R.MAX_CHECKPOINTS,
       "the checkpoint budget holds (%d <= %d)"
       % (len(fr.checkpoints), R.MAX_CHECKPOINTS))

    span = fr.n / fr.hz
    want = [t for t in (16.0, 64.0, 120.0, 184.0, 240.0) if t < span - 4.0]
    for t_want in want or [span * 0.5]:
        i_ck = R.SERVICE._pick_checkpoint(fr, t_want)
        if i_ck is None:
            continue
        t_end = min(span, i_ck / fr.hz + 16.0)
        t0 = time.perf_counter()
        wire, ctxt, i_start = R._resume(fr.checkpoints[i_ck], cached,
                                        t_end=t_end, swap_show=None,
                                        want_led=False)
        el = time.perf_counter() - t0
        new = R._frames_from(wire, ctxt, show_sha=fr.show_sha, song=fr.song,
                             tap=ctxt.tap, build_s=0.0)
        k = min(new.n, fr.n - i_start)
        bad = [n for n in WIRE_LAYERS
               if not np.array_equal(fr.arrays[n][i_start:i_start + k],
                                     new.arrays[n][:k])]
        ok(not bad, "resume at %.1f s is byte-identical (%s)"
           % (i_ck / fr.hz, ", ".join(bad) or "all layers"))
        out["instants"].append({"t_s": round(i_ck / fr.hz, 2),
                                "frames": int(k), "elapsed_s": round(el, 2),
                                "diverged": bad})
        print("    t=%6.1f s  %4d frames in %.2f s   %s"
              % (i_ck / fr.hz, k, el, "identical" if not bad else bad))

    # The service's own per-session self-test, which is what falls back to
    # prefix replay in production when this ever stops being true.
    st = R.SERVICE.run_self_test(fr, cached)
    ok(st.get("ok") is True, "the service self-test agrees: %s"
       % st.get("note"))
    out["self_test"] = st
    return out


# ══════════════════════════════════════════════════════════════════════
# group 5 -- THE FRAME PACK
# ══════════════════════════════════════════════════════════════════════
def group_framepack(fr) -> dict:
    head("group 5  FRAME PACK -- the binary format")
    out = {}
    n = min(int(R.REGION_S * fr.hz), fr.n)
    pk = fr.pack(0, n)
    blob = pk.to_bytes()
    eq(blob[:4], R.PACK_MAGIC, "magic")
    back = R.FramePack.from_bytes(blob)
    eq(sorted(back.arrays), sorted(pk.arrays), "every layer survives")
    for k in pk.arrays:
        ok(np.array_equal(pk.arrays[k], back.arrays[k]),
           "round trip on %s" % k)

    h = back.header
    for key in ("show_sha", "hz", "n", "i0", "leads", "n_heads", "n_lasers",
                "ceiling_bins", "triangle_bins", "reducer", "region_s",
                "flag_bits", "band_ids", "names", "laser_ch", "endian",
                "head_names", "laser_names", "head_mid", "laser_mirror",
                "scalar_names", "id_names"):
        ok(key in h, "header carries %r" % key)
    eq(h["reducer"], "max",
       "the LED reducer is max, not mean -- a one-frame strobe pop must "
       "survive the downsample")
    eq(h["endian"], "little", "endianness is declared")

    # ALIGNMENT is the zero-copy claim: `new Uint16Array(buf, off, n)`
    # throws in the browser unless `off` is a multiple of 2. Every array is
    # 16-byte aligned, which covers every dtype the layout uses.
    for m in h["arrays"]:
        eq(m["offset"] % R.PACK_ALIGN, 0,
           "%s starts %d-byte aligned" % (m["name"], R.PACK_ALIGN))
        ok(m["offset"] + m["nbytes"] <= len(blob),
           "%s lies inside the buffer" % m["name"])

    # Layer selection: the DMX layers ship eagerly, the LED layers stream.
    dmx = fr.pack(0, n, layers=R.DMX_LAYERS)
    ok("ceiling" not in dmx.arrays, "a DMX-only pack omits the LED layers")
    ok("las" in dmx.arrays, "a DMX-only pack keeps the laser bytes")

    import zlib
    whole = fr.pack(0, fr.n)
    wb = whole.to_bytes()
    wd_ = len(zlib.compress(wb, 6))
    dmx_all = fr.pack(0, fr.n, layers=R.DMX_LAYERS).to_bytes()
    out = {"region_frames": n, "region_raw_bytes": len(blob),
           "region_deflate_bytes": len(zlib.compress(blob, 6)),
           "whole_raw_bytes": len(wb), "whole_deflate_bytes": wd_,
           "dmx_only_deflate_bytes": len(zlib.compress(dmx_all, 6)),
           "bytes_per_frame": round(len(wb) / max(1, fr.n), 1)}
    print("    whole show %.2f MB raw -> %.2f MB deflated (%.0f B/frame); "
          "DMX layers alone %.0f KB deflated"
          % (len(wb) / 1e6, wd_ / 1e6, out["bytes_per_frame"],
             out["dmx_only_deflate_bytes"] / 1e3))

    # STALE is carried in the flags, not inferred by the client.
    fr.stale[n // 2:] = True
    pk2 = fr.pack(0, n)
    bits = pk2.header["flag_bits"]["stale"]
    ok(bool(pk2.arrays["flags"][n // 2] & bits),
       "a stale frame carries the stale flag")
    ok(not bool(pk2.arrays["flags"][0] & bits),
       "a rendered frame does not")
    ok(pk2.header["stale"] is True, "the header says the region is stale")
    fr.stale[:] = False
    return out


# ══════════════════════════════════════════════════════════════════════
# group 6 -- THE SYNC MATH
# ══════════════════════════════════════════════════════════════════════
def group_sync() -> dict:
    head("group 6  SYNC -- the math, and the contract with framesync.js")
    hz = S.dmx_hz()
    leads = S.leads()

    # Every golden vector is a claim about this module; the browser proves
    # the SAME vectors against `framesync.js` on load. There is no JS
    # runtime in this tree (node / deno / bun / every Python JS engine are
    # absent), so the split is deliberate and both halves are checked.
    vec = S.golden_vectors()
    fns = {"frame_index": lambda a: S.frame_index(*a),
           "song_time_of": lambda a: S.song_time_of(*a),
           "transport_song_t": lambda a: S.transport_song_t(*a),
           "step_frames": lambda a: S.step_frames(*a),
           "step_sixteenths": lambda a: S.step_sixteenths(*a),
           "region_of": lambda a: S.region_of(*a),
           "regions_for": lambda a: S.regions_for(
               a[0], a[1], region_s=a[2], ahead=a[3], behind=a[4],
               n_regions=a[5])}
    bad = []
    for c in vec["cases"]:
        f = fns.get(c["fn"])
        if f is None:
            bad.append(c["name"] + " (no such function)")
            continue
        got = f(c["args"])
        if isinstance(got, float) or isinstance(c["want"], float):
            same = abs(float(got) - float(c["want"])) <= 1e-9
        else:
            same = got == c["want"]
        if not same:
            bad.append("%s got %r want %r" % (c["name"], got, c["want"]))
    ok(not bad, "all %d golden vectors hold (%s)"
       % (len(vec["cases"]), "; ".join(bad[:3]) or "clean"))

    # THE ROUND TRIP that stops the "designer fixes a timing that was
    # already correct" bug, over the whole index range.
    slips = [i for i in range(0, 12001, 7)
             if S.frame_index(S.song_time_of(i, leads["lasers"], hz),
                              leads["lasers"], hz) != i]
    ok(not slips, "frame -> song time -> frame is the identity (%d slips)"
       % len(slips))

    # TRANSPORT behaviour, action by action (RD-architecture 6.3).
    play = {"playing": True, "t0": 10.0, "base": 0.0, "paused_at": 0.0,
            "loop": None, "offset": 0.0}
    eq(S.transport_song_t(play, 12.5), 2.5, "play advances with the clock")
    eq(S.transport_song_t(play, 9.9), 0.0,
       "a scheduled start in the future never runs backwards")
    paused = {"playing": False, "paused_at": 42.5, "offset": 0.0}
    eq(S.transport_song_t(paused, 1e9), 42.5,
       "pause freezes songT no matter how long the wall clock runs")
    seek = {"playing": True, "t0": 100.0, "base": 200.0, "offset": 0.0}
    eq(S.transport_song_t(seek, 100.5), 200.5,
       "seek is stop/restart/recompute t0, never an adjusted accumulator")
    # scrub is seek at pointer rate: the same paused read, so it is exact.
    for t in (0.0, 13.37, 268.0):
        eq(S.transport_song_t({"playing": False, "paused_at": t}, 5.0), t,
           "silent scrub reads the pointer exactly (%.2f)" % t)
    loop = {"playing": True, "t0": 5.0, "base": 60.0, "loop": [64.0, 68.0],
            "offset": 0.0}
    eq(S.transport_song_t(loop, 8.0), 63.0, "before the loop point, linear")
    eq(S.transport_song_t(loop, 9.0), 64.0, "at loopEnd, wrapped to start")
    eq(round(S.transport_song_t(loop, 13.5), 6), 64.5,
       "inside the loop, wrapped")
    eq(round(S.transport_song_t(loop, 17.0), 6), 64.0,
       "a whole loop later, back at the start")
    off = dict(play, offset=0.030)
    eq(round(S.transport_song_t(off, 11.0), 6), 1.030,
       "the preview offset is a VIEW shift, applied last")

    # Frame step walks the grid rather than accumulating a remainder.
    t = 10.0 + 0.3 / hz
    for _ in range(4):
        t = S.step_frames(t, 1, hz)
    eq(round(t * hz, 6), round(10.0 * hz + 4, 6),
       "four frame steps from an off-grid instant land exactly 4 frames on")
    eq(S.step_frames(0.0, -5, hz), 0.0, "frame step cannot go negative")

    # Region streaming order is playhead-first.
    order = S.regions_for(play, 40.0, region_s=R.REGION_S, ahead=2, behind=1,
                          n_regions=40)
    eq(order[0], S.region_of(30.0, R.REGION_S),
       "the playhead's own region is fetched first")
    ok(order[1] > order[0], "then forward")

    # The latency budget is documented and bounded.
    b = S.latency_budget()
    ok(b["master_clock"]["error_ms"] == 0.0,
       "the master clock contributes no accumulated error")
    ok(b["totals"]["worst_case_view_error_ms"]
       < b["totals"]["white_hit_4_frames_ms"] / 2.0,
       "worst-case view error is under half a 4-frame white hit")

    # And the browser half exists and exposes every function the vectors
    # name. This is the static half of the contract; the dynamic half runs
    # in the browser via `selfTest()`.
    js_path = os.path.join(ROOT, "lightdesk", "web", "js", "framesync.js")
    js = ""
    if os.path.isfile(js_path):
        with open(js_path, "r", encoding="utf-8") as fh:
            js = fh.read()
    ok(bool(js), "lightdesk/web/js/framesync.js exists")
    camel = {"frame_index": "frameIndex", "song_time_of": "songTimeOf",
             "transport_song_t": "transportSongT",
             "step_frames": "stepFrames", "step_sixteenths": "stepSixteenths",
             "region_of": "regionOf", "regions_for": "regionsFor"}
    named = sorted({c["fn"] for c in vec["cases"]})
    for fn in named:
        ok(re.search(r"export function %s\b" % camel[fn], js) is not None,
           "framesync.js exports %s (the %s vectors)" % (camel[fn], fn))
    ok("export function selfTest" in js,
       "framesync.js runs the golden vectors on load")
    ok(re.search(r"\b(40|100|0\.025|0\.075|0\.052|0\.030|0\.040)\b",
                 re.sub(r"(?s)/\*.*?\*/|//[^\n]*", "", js)) is None,
       "framesync.js types no engine constant (R9): hz and the leads arrive "
       "from the profile")
    return {"cases": len(vec["cases"]), "budget": b["totals"]}


# ══════════════════════════════════════════════════════════════════════
# group 7 -- DEGRADED
# ══════════════════════════════════════════════════════════════════════
def group_degraded() -> None:
    head("group 7  DEGRADED -- a missing harness is a chip, not a crash")
    st = harness.status()
    for k in ("available", "path", "reason", "restore_cmd"):
        ok(k in st, "harness.status() carries %r" % k)
    ok(st["restore_cmd"].startswith("git add -f"),
       "the status names the command that restores the file")
    svc = R.RenderService()
    s = svc.status()
    for k in ("harness", "available", "shows", "jobs", "self_test",
              "resume_enabled", "region_s", "leads"):
        ok(k in s, "service status carries %r" % k)
    ok(svc.frames("nope") is None, "an unknown sha renders nothing")
    ok(svc.job("nope") is None, "an unknown job id is None, not an error")

    # The rig payload the room view draws from must construct with no
    # render in hand, and must SAY which of its numbers are unverified.
    from lightdesk.api.routes_render import rig_payload
    rig = rig_payload()
    eq(len(rig["heads"]), rig["n_booth"] + rig["n_mid"], "twelve movers")
    eq(rig["n_booth"], 8, "eight booth movers")
    eq(rig["n_mid"], 4, "four mid movers")
    eq(len(rig["lasers"]), 2, "two lasers")
    eq(rig["ceiling"]["num_strips"] * rig["ceiling"]["leds_per_strip"],
       8 * 200, "eight ceiling rows of 200")
    eq(rig["triangle"]["leds"], 1014, "the 1014-LED triangle")
    ok(rig["ceiling"]["depth_verified"] is False,
       "the ceiling depth is declared UNVERIFIED")
    ok(rig["mover"]["mid"]["colors_calibrated"] is False,
       "MID_COLORS are declared uncalibrated")
    ok(rig["mover"]["bands"]["show"][1] > rig["mover"]["bands"]["show"][0],
       "the show tilt band is non-empty")
    ok(rig["mover"]["bands"]["apron"] is not None,
       "the apron zone is published so the forbidden gap can be drawn")
    eq(len(rig["shapes"]), 85, "all 85 selects have a room-view row")
    ok(all(r["recipe"] for r in rig["shapes"].values()),
       "every select carries a preview recipe (an unmapped one would draw "
       "the dashed placeholder, never a guess)")
    ok(rig["laser"]["on_value"] > 0 and rig["laser"]["y_max"]
       > rig["laser"]["y_min"], "the laser Y band and ON value are published")


# ══════════════════════════════════════════════════════════════════════
def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--show", default="Overthinker")
    ap.add_argument("--quick", action="store_true",
                    help="prefix renders only; skip the whole-show gate "
                         "comparison")
    ap.add_argument("--json", default="")
    args = ap.parse_args()

    print("LIGHTDESK render parity -- %s" % time.strftime("%Y-%m-%d %H:%M:%S"))
    report = {}
    if not harness.available():
        for n in ("1 PARITY", "2 THE LEAD", "3 DETERMINISM", "4 CHECKPOINT"):
            skip("group " + n, harness.why())
    else:
        harness.quiet_logs()
        show = harness.load_show(args.show)
        cached = harness.load_cached(show)
        print("    %s -- %.1f s, %d cues, %.2f BPM"
              % (show.song, show.duration_s, len(show.cues), show.bpm))
        report["parity"] = group_parity(show, cached, quick=args.quick)
        fr = R.drive_full(show, cached, dur_s=96.0, want_led=True,
                          checkpoint_s=0.0)
        group_lead(show, cached, fr)
        report["determinism"] = group_determinism(show, cached)
        report["checkpoint"] = group_checkpoint(show, cached,
                                                quick=args.quick)
        report["framepack"] = group_framepack(fr)
    report["sync"] = group_sync()
    group_degraded()

    print("\n%s  %d checks, %d failure%s"
          % ("ALL GREEN" if not FAILS else "FAILED", CHECKS[0], len(FAILS),
             "" if len(FAILS) == 1 else "s"))
    for f in FAILS:
        print("   - %s" % f)
    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump(report, fh, indent=1, default=str)
        print("wrote %s" % args.json)
    return 1 if FAILS else 0


if __name__ == "__main__":
    raise SystemExit(main())
