# -*- coding: utf-8 -*-
"""gen_ot.py - builds docs/shows/inzo_overthinker.timecode.json (v2.1, exclusive).

The show is authored HERE as data + a few helpers so the cue list stays
auditable; the JSON is the deliverable the engine reads. Every instant is
either {bar, beat16} on the verified 90.000 BPM grid or a t_s copied from
the annex / the transcribed lanes (authored to the sound).

v2.1 (revise_ot, 2026-08-20) applies the critic's punch list
(logs/gate/critic_ot.md): the movers released at every slam, 100 ms white
hits with the bed dark under them, the first impact a real X, hot hues
inside the drops and cool hues in the approaches, a colour event per 4
bars, hero ducks that reach the wire, the tick generator's deletion rule
(per bar, never a loud note, never a hole), gestures sized to the
fixture's visibility floor (flyovers across the band, stairs >= 0.4 span,
x punches >= 0.15, wipes on bars 4 and 12), real 8 Hz bursts, a position
statement every 2 bars, pattern swaps inside the rests, and a different
bar-1 word per rank. The ride ticks now DECLARE the lane they answer
(`onsets`), so L7b prices them against the music instead of the bar grid.
"""
import json, os

ROOT = r"C:\Users\gmhai\Downloads\files"
OUT = os.path.join(ROOT, "docs", "shows", "inzo_overthinker.timecode.json")
PLAN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_build_inzo_overthinker_plan.json")

DB0 = 0.0013
BAR = 2.6665948
BEAT = BAR / 4.0
B16 = BAR / 16.0


def tb(bar, b16=0.0):
    return round(DB0 + bar * BAR + b16 * B16, 4)


CUES = []
BARS = {}


def plan(bar, **kw):
    row = BARS.setdefault(bar, {})
    for k, v in kw.items():
        if k in row and row[k] and v:
            row[k] = row[k] + " · " + v
        else:
            row[k] = v


def cue(at, label, track, action, params=None, **extra):
    c = {"at": at, "label": label, "track": track, "action": action, "params": params or {}}
    c.update(extra)
    CUES.append(c)
    return c


def B(bar, b16=0):
    return {"bar": bar, "beat16": b16}


def T(t):
    return {"t_s": round(float(t), 4)}


def tcue(c):
    a = c["at"]
    if "t_s" in a:
        return float(a["t_s"])
    return tb(a["bar"], a.get("beat16", 0))


# the statement in force: (t, x, symmetry) - the x punches read it (P1-1)
XBASE = []


def base_x(t):
    best = (0.28, "mirror")
    for t0, x, sym in XBASE:
        if t0 <= t + 1e-6:
            best = (x, sym)
    return best


def state(at, label, **p):
    c = cue(at, label, "lasers", "state", p)
    if "x" in p or "symmetry" in p:
        t = tcue(c)
        x0, sym0 = base_x(t)
        XBASE.append((t, float(p.get("x", x0)), p.get("symmetry", sym0)))
        XBASE.sort(key=lambda r: r[0])
    return c


def gesture(at, label, kind, **p):
    p = dict(p)
    p["kind"] = kind
    return cue(at, label, "lasers", "gesture", p)


def lstep(at, label, dim, value, dur_ms, unit="both", env=None, onsets=None):
    p = {"dim": dim, "value": value, "dur_ms": dur_ms, "unit": unit}
    if env:
        p["env"] = env
    if onsets:
        p["onsets"] = onsets
    return cue(at, label, "lasers", "step", p)


def size_stab(at, label, value, dur_ms=200, env=None, onsets=None):
    return lstep(at, label, "size", value, dur_ms, env=env or [0, 2, 6], onsets=onsets)


def size_instants(t0, t1):
    """Every authored size excursion start in [t0, t1] (hand stabs, gesture
    sizes) - so no two size excursions ever overlap (L5)."""
    out = []
    for c in CUES:
        if c["track"] != "lasers":
            continue
        t = tcue(c)
        if not (t0 - 0.3 <= t <= t1 + 0.3):
            continue
        if c["action"] == "step" and c["params"].get("dim") == "size":
            out.append(t)
        elif c["action"] == "gesture" and c["params"].get("kind") in ("white_hit", "rehit"):
            out.append(t)
    return sorted(out)


def hand_stabs(bar, items, why):
    """Bar-1 aperture ticks ON the transcribed onsets. `items` =
    [(slot, lane, size)]; each stab's length runs to 6 ms before the next
    size instant (min 50 ms), so the lane never overlaps itself."""
    ts = sorted((on(lane, bar, slot), lane, slot, sz) for slot, lane, sz in items)
    later = size_instants(tb(bar), tb(bar + 1))
    for k, (t, lane, slot, sz) in enumerate(ts):
        nxt = min([x for x in ([q[0] for q in ts[k + 1:]] + [x for x in later if x > t + 1e-6]) ] or [t + 0.150])
        dur = max(0.050, min(0.150, nxt - t - 0.006))
        frames = max(2, int(dur / 0.025))
        env = [0, 1, frames - 1] if frames < 6 else [0, 1, 5]
        size_stab(T(t), "tick bar %d slot %.2f: %s -> aperture stab %.2f (%s)" % (bar, slot, lane, sz, why), sz, round(dur * 1000.0, 1), env, onsets=lane)


def chop(at, label, unit="both", ms=50, onsets=None):
    p = {"dim": "gate", "value": "chop", "dur_ms": ms, "unit": unit}
    if onsets:
        p["onsets"] = onsets
    return cue(at, label, "lasers", "step", p)


def pattern(at, label, track, len_bars, repeat, lanes, grid=16, vary=None):
    p = {"len_bars": len_bars, "repeat": repeat, "grid": grid, "lanes": lanes}
    if vary:
        p["vary"] = vary
    return cue(at, label, track, "pattern", p)


def onset_lane(at, label, track, len_bars, lane_src, lanes):
    return pattern(at, label, track, len_bars, 1, lanes, grid={"onsets": lane_src, "quantize": 32})


def bars_str(*rows):
    for r in rows:
        assert len(r) == 16, (len(r), r)
    return list(rows)


def dim_state(at, surf, level, label):
    return cue(at, label, surf, "dim", {"level": level})


def accent(at, label, moment, surfaces, dur_ms, white=True):
    return cue(at, label, "accent", "hit", {"moment": moment, "surfaces": surfaces, "white": white, "dur_ms": dur_ms})


def burst(at, label, hz=8.0, ms=375):
    """P1-2: a burst that STROBES - 8 Hz x 0.375 s = 3 cycles (6 edges)."""
    return gesture(at, label, "strobe_burst", hz=hz, ms=ms)


def black(at, label, frames=2):
    return gesture(at, label, "black_stab", frames=frames)


# ══════════════════════════════════════════════════════════════════════
# THE TRANSCRIPTION + THE RIDE ENGINE
# ══════════════════════════════════════════════════════════════════════
TL = json.load(open(os.path.join(ROOT, "docs", "shows", "inzo_overthinker_timeline.json"), encoding="utf-8"))
DET = TL["lanes"]["detail"]
TOL = BEAT / 8.0


def onsets(lane, t0, t1):
    ts, lv = DET[lane]["t"], DET[lane]["lvl"]
    return [(float(t), float(l)) for t, l in zip(ts, lv) if t0 - 1e-6 <= t < t1 - 1e-6]


def on(lane, bar, slot, tol=0.095):
    """The transcribed onset of `lane` nearest grid slot (bar, slot) - the SOUND, not the grid."""
    want = tb(bar, slot)
    best = min(DET[lane]["t"], key=lambda t: abs(t - want))
    if abs(best - want) > tol:
        raise SystemExit("no %s onset near bar %d slot %.2f (%.3f); nearest %.3f" % (lane, bar, slot, want, best))
    return round(float(best), 4)


def in_any(t, spans):
    return any(a - 1e-6 <= t < b + 1e-6 for a, b in spans)


def clusters(t0, t1, win=0.080, exclude=()):
    """Greedy clusters of every kick/snare/wub onset in [t0, t1): one laser
    event per cluster, placed ON THE BASS NOTE when the cluster has one and
    every member stays inside +-1/32 of it (the aperture answers the bass,
    so the size lane's instants ARE the wub's), else on the latest member
    (so every member is inside L5's window)."""
    ons = []
    for lane in ("kick", "snare", "wub"):
        ons += [(t, lane, lv) for t, lv in onsets(lane, t0, t1) if not in_any(t, exclude)]
    ons.sort()
    out, i = [], 0
    while i < len(ons):
        a = ons[i][0]
        k = i
        while k + 1 < len(ons) and ons[k + 1][0] <= a + win:
            k += 1
        te, at_lane = ons[k][0], ons[k][1]
        j = k
        while j < len(ons) and ons[j][0] <= te + win:
            j += 1
        mem = ons[i:j]
        lanes = {m[1] for m in mem}
        for m in mem:
            if m[1] == "wub" and all(abs(q[0] - m[0]) <= TOL - 0.002 for q in mem):
                te, at_lane = m[0], "wub"
                break
        out.append({"t": round(te, 4), "lanes": lanes, "n": len(mem), "at_lane": at_lane,
                    "members": [m[0] for m in mem],
                    "lvl": max(m[2] for m in mem),
                    "wub": max([m[2] for m in mem if m[1] == "wub"] or [0.0]),
                    "kick": max([m[2] for m in mem if m[1] == "kick"] or [0.0]),
                    "snare": max([m[2] for m in mem if m[1] == "snare"] or [0.0])})
        i = j
    return out


# (gate 6) the fixture's gate_pulse() refuses a second CH1 pulse on the same
# unit inside 1/LASER_EDGE_MAX_HZ = 100 ms of WALL clock (dmx/laser.py; the
# 10 Hz house rule). The wire harness runs both threads on one phase-locked
# clock, the real server does not: a chop authored 107 ms after a black stab
# on the same unit was refused once on the real server (degraded to a size
# stab, gate 6 panic1 run). One DMX frame of margin on top of the period.
GATE_GAP = 0.100 + 0.025


def gate_instants(t0, t1):
    """(t, unit) of every authored CH1 pulse so far inside [t0, t1]: black
    stabs (both units) and step chops (their unit)."""
    out = []
    for c in CUES:
        if c["track"] != "lasers":
            continue
        if c["action"] == "gesture" and c["params"].get("kind") == "black_stab":
            u = "both"
        elif c["action"] == "step" and c["params"].get("dim") == "gate":
            u = str(c["params"].get("unit", "both"))
        else:
            continue
        t = tcue(c)
        if t0 - 0.5 <= t <= t1 + 0.5:
            out.append((t, u))
    return out


def gate_crowded(t, unit, gates):
    """Would a chop at t on `unit` arm gate_pulse inside GATE_GAP of another
    authored pulse on that unit?"""
    for g, gu in gates:
        if abs(g - t) < GATE_GAP and (gu == "both" or unit == "both" or gu == unit):
            return True
    return False


def laser_instants(t0, t1):
    """Every laser instant authored so far inside [t0, t1] (gestures,
    statements, hand steps) - the notes the gesture layer already answers."""
    out = []
    for c in CUES:
        if c["track"] != "lasers" or c["action"] in ("arm", "dim", "cue", "pattern", "state"):
            continue                      # a STATEMENT is not an answer (L5 counts excursions)
        if c["action"] == "gesture" and c["params"].get("kind") in ("canon", "freeze"):
            continue
        t = tcue(c)
        if t0 - 0.2 <= t <= t1 + 0.2:
            out.append(t)
    return sorted(out)


def emit_ride(name, t0, t1, sizes, x_busy=(), quiet_kick=0.0, quiet_wub=0.0, gate_start=0, win=0.080,
              budget=None, dark_spans=(), snare_cycle="c", merge_ms=0.0, gate_busy=(), punch=(0.18, -0.18, 0.22, -0.15)):
    """The TICK layer of one ride, derived from the transcription:
    wub -> aperture stab (level = the bass note's own loudness);
    snare without a wub -> 2-frame gate chop, alternating heads;
    a kick alone -> x punch >= 0.15 off the statement in force.
    `snare_cycle` spells what successive snare-only clusters get ("c" chop,
    "x" punch) - an uneven cycle so the chop lane is not a clock.
    Each tick DECLARES the lane whose role it plays (size answers the bass,
    the gate the crack, x the kick - the header's lane map), on the
    cluster's latest member so every member is inside +-1/32.
    A cluster the GESTURE layer already answers (every member within 1/32 of
    an authored laser instant) needs no tick. `budget` (P0-6): when the
    ride is over its share of the L4 cap, single notes go - quiet ones
    (lvl < 0.7) first, then (second pass, rolls only) notes under 0.9 -
    per bar and only from bars whose laser total is over 12, never where
    the removal opens a hole > 0.64 s, never two neighbours (a roll keeps
    its pulse at half rate), never a full-loudness note."""
    answered = laser_instants(t0, t1)
    cl = [c for c in clusters(t0, t1, win, exclude=dark_spans)
          if not (c["lanes"] == {"kick"} and c["kick"] < quiet_kick)
          and not (c["lanes"] == {"wub"} and c["wub"] < quiet_wub)]
    cl = [c for c in cl if not all(any(abs(m - a) <= TOL for a in answered) for m in c["members"])]
    if merge_ms > 0:
        out = []
        for c in cl:
            if out and out[-1]["lanes"] == {"wub"} and c["lanes"] == {"wub"} \
                    and c["t"] - out[-1]["t"] <= merge_ms / 1000.0 and not out[-1].get("merged"):
                a = out[-1]
                a["wub"] = max(a["wub"], c["wub"]); a["n"] += c["n"]; a["merged"] = True
                continue
            out.append(dict(c))
        cl = out
    if budget is not None and len(cl) > budget:
        def bar_of(t):
            return int((t - DB0) / BAR)
        fixed_t = [tcue(c) for c in CUES if c["track"] == "lasers" and c["action"] in ("state", "gesture", "step")
                   and t0 - 0.2 <= tcue(c) <= t1 + 0.2]
        gone = set()
        for ceiling in (0.7, 0.9):
            cand = sorted([k for k, c in enumerate(cl) if c["n"] == 1 and c["lvl"] < ceiling and not c.get("merged")],
                          key=lambda k: (cl[k]["lvl"], cl[k]["t"]))
            for k in cand:
                if len(cl) - len(gone) <= budget:
                    break
                if k in gone or (k - 1) in gone or (k + 1) in gone:
                    continue
                b = bar_of(cl[k]["t"])
                nbar = sum(1 for q, c in enumerate(cl) if q not in gone and bar_of(c["t"]) == b) \
                    + sum(1 for f in fixed_t if bar_of(f) == b)
                if nbar <= 12:
                    continue
                keep = sorted([c["t"] for q, c in enumerate(cl) if q not in gone and q != k] + answered)
                t = cl[k]["t"]
                prev = max([x for x in keep if x < t] or [t0 - 10.0])
                nxt = min([x for x in keep if x > t] or [t1 + 10.0])
                if nxt - prev > 0.64:
                    continue
                gone.add(k)
        cl = [c for k, c in enumerate(cl) if k not in gone]
        if len(cl) > budget:
            print("  NOTE %s: %d ticks over its budget %d (nothing more is removable without a loud note or a hole)" % (name, len(cl), budget))
    size_ts = sorted([c["t"] for c in cl if "wub" in c["lanes"]] + size_instants(t0, t1))
    gates = gate_instants(t0, t1)
    written = []
    gi, xi, si = gate_start, 0, 0
    for c in cl:
        t = c["t"]
        b = int((t - DB0) / BAR)
        slot = int(round((t - DB0 - b * BAR) / B16))
        who = "+".join(sorted(c["lanes"]))
        if "wub" in c["lanes"]:
            nxt = min([s for s in size_ts if s > t + 1e-6] or [t + 0.200])
            dur = min(0.200, nxt - t - 0.006)
            frames = max(2, int(dur / 0.025))
            env = [0, 1, frames - 1] if frames < 8 else [0, 2, 6]
            lvl = c["wub"]
            val = sizes[min(len(sizes) - 1, int(lvl * len(sizes)))]
            size_stab(T(t), "tick %s bar %d slot %d: %s -> aperture stab %.2f (bass lvl %.2f)" % (name, b, slot, who, val, lvl),
                      val, dur_ms=round(dur * 1000.0, 1), env=env, onsets="wub")
            written.append([t, "size", "both", None])
        elif gate_crowded(t, "L" if gi % 2 == 0 else "R", gates) and in_any(t, x_busy):
            # (gate 6) the gate is inside GATE_GAP of an authored pulse AND
            # x belongs to a gesture here: the note is answered by that
            # pulse; a tick would either be refused on the real server or
            # overlap the gesture's dimension (L5).
            if "snare" in c["lanes"]:
                si += 1
            print("  NOTE %s: tick at %.3f (%s) skipped - gate crowded by an authored pulse within %.0f ms and x busy"
                  % (name, t, who, GATE_GAP * 1000))
        elif (("snare" in c["lanes"] and not (snare_cycle[si % len(snare_cycle)] == "x" and not in_any(t, x_busy))) or in_any(t, x_busy)) \
                and not in_any(t, gate_busy) \
                and not gate_crowded(t, "L" if gi % 2 == 0 else "R", gates):
            if "snare" in c["lanes"]:
                si += 1
            unit = "L" if gi % 2 == 0 else "R"
            gi += 1
            c_ = chop(T(t), "tick %s bar %d slot %d: %s -> gate chop %s (2 frames)" % (name, b, slot, who, unit), unit=unit, onsets="snare")
            written.append([t, "gate", unit, c_])
        else:
            if "snare" in c["lanes"]:
                si += 1
            x0, sym = base_x(t)
            d = punch[xi % len(punch)]
            if sym == "unison":
                val = 0.5 + d
            else:
                val = x0 + d
                if val < 0.05 or val > 0.47:
                    val = x0 - d
                val = min(0.47, max(0.05, val))
            xi += 1
            lstep(T(t), "tick %s bar %d slot %d: %s -> x punch %.2f -> %.2f (%.0f bytes)"
                  % (name, b, slot, who if "snare" in c["lanes"] else "kick alone", x0, val, abs(val - x0) * 127),
                  "x", round(val, 3), 80, onsets="kick")
            written.append([t, "x", "both", None])
    return written


def emit_rests(name, t0, t1, written, every_bars=2.0, solo_first="L", prefer_solo=False, avoid=()):
    """One laser rest per 2 bars, in the MUSIC'S OWN GAP: both heads out
    >= 1/8 where the rhythm leaves >= 0.42 s; else one head out half a
    beat (solo), with that head's chops handed to the other."""
    ons = sorted({t for lane in ("kick", "snare", "wub") for t, _ in onsets(lane, t0 - 0.5, t1 + 0.5)})
    fixed = laser_instants(t0, t1)
    k, s = 0, t0
    while s + every_bars * BAR <= t1 + 1e-3:
        e = s + every_bars * BAR
        best = None
        for i in range(len(ons) - 1):
            a, b = ons[i], ons[i + 1]
            if a < s or a >= e - 0.3 or in_any(a + 0.06, avoid) or in_any(b - 0.02, avoid):
                continue
            if any(abs(a + 0.06 - f) < 0.26 for f in fixed):
                continue
            if best is None or (b - a) > best[0]:
                best = (b - a, a, b)
        if best and best[0] >= 0.42 and not prefer_solo:
            dur = min(0.5 * BEAT + 0.002, best[0] - 0.10)
            at = best[1] + 0.06
            bar = int((at - DB0) / BAR)
            lstep(T(at), "REST %s bar %d: both heads out %.0f ms in the music's own gap (%.2f s of silence there)"
                  % (name, bar, dur * 1000, best[0]), "lit", 0, round(dur * 1000.0, 1))
        elif best:
            unit = solo_first if k % 2 == 0 else ("R" if solo_first == "L" else "L")
            other = "R" if unit == "L" else "L"
            at = best[1] + 0.06
            bar = int((at - DB0) / BAR)
            gesture(T(at), "REST %s bar %d: %s solo - %s out for half a beat (in the music's gap)" % (name, bar, unit, other), "solo", unit=unit, beats=0.505)
            for w in written:
                if w[1] == "gate" and w[2] == other and at <= w[0] < at + 0.505 * BEAT and w[3] is not None:
                    w[3]["params"]["unit"] = unit
                    w[2] = unit
        k += 1
        s = e


def swap_window(t_dark, dur, t_state, label, **st):
    """P1-5: a pattern swap hidden inside a >= 1-beat dark window - the
    dark starts ON a note, the new statement sits inside it 60-90 ms
    before the note the beams come back on (so that note is answered)."""
    lstep(T(t_dark), "HIDING WINDOW: beams out %.0f ms (the CH4/CH5 change hides here, >= 1 beat dark)" % (dur * 1000), "lit", 0, round(dur * 1000, 1))
    return state(T(t_state), label, lit=True, **st)


# ── the bed ───────────────────────────────────────────────────────────
def void_bed(t_void, t_slam, name):
    """P0-3: the bed is DARK for the whole void, as state (not a hold that
    releases a frame early): dims to 0 at the void start; the room hold
    ends >= 100 ms before the slam; the slam restores 0.25 (bar1_bed)."""
    dim_state(T(t_void), "movers", 0.0, "VOID %s: movers dark (state) for the whole void" % name)
    dim_state(T(t_void), "ceiling", 0.0, "VOID %s: ceiling dark (state)" % name)
    dim_state(T(t_void), "triangle", 0.0, "VOID %s: triangle dark (state)" % name)
    hold = t_slam - 0.110 - (t_void + 0.02)
    if hold > 0.1:
        cue(T(t_void + 0.02), "VOID %s: room blackout, released 110 ms BEFORE the slam so the white hit is 4 lit frames" % name,
            "room", "hold", {"carrier": "blackout"}, dur=round(hold, 3))


def bar1_bed(at_t, name, prog, led, pal=None, pop_ms=400, rest_ceiling=0.10):
    cue(T(at_t), "bed %s: movers %s at the slam - the bed's hit is the step out of the void" % (name, prog), "movers", "program", {"name": prog})
    cue(T(at_t), "bed %s: movers pose auto - the heads MOVE through the drop (P0-1)" % name, "movers", "pose", {"name": "auto"})
    dim_state(T(at_t), "movers", 0.25, "bed %s: movers 0 -> 0.25 (state) on the slam" % name)
    accent(T(at_t), "bed %s: ceiling WHITE POP on the impact (strobe-class exemption)" % name, "white_pop", ["ceiling"], pop_ms)
    cue(T(at_t), "bed %s: ceiling %s" % (name, led), "ceiling", "program", {"name": led})
    dim_state(T(at_t), "ceiling", 0.25, "bed %s: ceiling 0 -> 0.25 (state) on the slam" % name)
    dim_state(T(at_t), "triangle", 0.25, "bed %s: triangle 0 -> 0.25 (state) on the slam" % name)
    if pal:
        cue(T(at_t), "bed hue %s under the new laser colour" % pal, "look", "palette", {"name": pal})
    dim_state(T(at_t + 0.400), "ceiling", rest_ceiling, "bed %s: the ceiling RESTS at %.2f for the ride so its rhythm echo (hits to 0.25) is visible (P1-6)" % (name, rest_ceiling))
    cue(T(at_t + 8 * B16), "bed %s: triangle dip on beat 3 (the snare)" % name, "triangle", "step", {"dim": "dim", "value": 0.08, "dur_ms": 80})
    cue(T(at_t + 9 * B16), "bed %s: ... and back" % name, "triangle", "step", {"dim": "dim", "value": 0.25, "dur_ms": 80})
    cue(T(at_t + 12 * B16), "bed %s: movers dip on beat 4" % name, "movers", "step", {"dim": "dim", "value": 0.12, "dur_ms": 120})
    cue(T(at_t + 13 * B16), "bed %s: ... and back" % name, "movers", "step", {"dim": "dim", "value": 0.25, "dur_ms": 120})


# a bed `dim` step is a LEVEL (Director._tc_step -> set_dim) that holds until the next step, so every
# dip/hit is written as the pair "x_" - the excursion and its return - or the surface parks on it
MOVER_DIP = bars_str("..x_............", "..........x_....")
MOVER_DIP_B = bars_str("......x_........", "..x_............")
CEIL_PULSE = bars_str("x-------_.......", "....x---_.......")
TRI_BEAT = bars_str("x_..............", "8_..............")


def ride_bed(b0, nbars, follow="lead", mover=MOVER_DIP, tri=TRI_BEAT, ceil=CEIL_PULSE):
    """The rhythm echo under the beams. Movers rest at 0.25 and DIP to 0.06
    for a sixteenth on an off-beat 8th (one dip per bar, alternating
    position, re-phased every 3 beats = L7d's odd cycle); the ceiling rests
    at 0.10 and PULSES to 0.25 for a beat on 1 (even bars) / the and-of-2
    (odd bars); the triangle is the half-time heartbeat (a 16th on 1).
    Every hit carries its own return (`_`), so nothing parks."""
    if nbars >= 4:
        ln, reps = 2, int(round(nbars / 2.0))
        mv, mvb, tr, ce = bars_str(*mover), bars_str(*MOVER_DIP_B), bars_str(*tri), bars_str(*ceil)
    else:
        ln, reps = 1, max(1, int(nbars))
        mv, mvb, tr, ce = bars_str(mover[0]), bars_str(MOVER_DIP_B[0]), bars_str(tri[0]), bars_str(ceil[0])
    vary = {"cycle": ["A", "B", "A"], "B": {"lanes": {"dim": {"steps": mvb}}}}
    if reps > 1:
        vary["cycle_beats"] = 3
    pattern(B(b0), "bed: movers DIP 0.25 -> 0.06 for a 16th on an off-beat 8th%s" % (", re-phased every 3 beats (the odd cycle against the bar)" if reps > 1 else ""),
            "movers", ln, reps, {"dim": {"base": 0.25, "hit": 0.06, "steps": mv}}, vary=vary)
    pattern(B(b0), "bed: the ceiling PULSES 0.10 -> 0.25 for a beat on 1 / the and-of-2 (the rhythm echo the lasers do not play)",
            "ceiling", ln, reps, {"dim": {"base": 0.10, "hit": 0.25, "steps": ce}})
    pattern(B(b0), "bed: triangle heartbeat - a 16th on 1, the half-time skeleton",
            "triangle", ln, reps, {"dim": {"base": 0.06, "hit": 0.25, "steps": tr}})


def hero(b0, nbars, why, led=None, sparse=False):
    """P0-7: the bed DUCKS under a laser hero statement - as STATE on all
    three surfaces at the hero's first frame (ceiling 0.08, triangle 0.08,
    movers 0.10), restored at its last; the mover chase inside is dips
    0.10 -> 0.03, so nothing re-raises the bed."""
    t0, t1 = tb(b0), tb(b0 + nbars)
    dim_state(T(t0), "ceiling", 0.08, "HERO %s: ceiling ducks to 0.08 (state)" % why)
    dim_state(T(t0), "triangle", 0.08, "HERO %s: triangle ducks to 0.08 (state)" % why)
    dim_state(T(t0), "movers", 0.10, "HERO %s: movers duck to 0.10 (state)" % why)
    if led:
        cue(T(t0), "HERO %s: ceiling %s" % (why, led), "ceiling", "program", {"name": led})
    # `sparse`: one dip per hero instead of one per bar (drop 2 carries two heroes and the lasers must keep >= 60 % of its events)
    mv = ["..x_............"] + (["................"] if sparse else ["..x_............"]) * (nbars - 1)
    ce = (["................"] if sparse else ["........x_......"]) * (nbars - 1) + ["........x_......"]
    pattern(B(b0), "bed: %s - movers dip 0.10 -> 0.03 for a 16th on the and-of-1" % why, "movers", nbars, 1,
            {"dim": {"base": 0.10, "hit": 0.03, "steps": bars_str(*mv)}})
    pattern(B(b0), "bed: %s - the ceiling dips 0.08 -> 0.03 for a 16th on the 3 (the echo keeps breathing under the hero)" % why, "ceiling", nbars, 1,
            {"dim": {"base": 0.08, "hit": 0.03, "steps": bars_str(*ce)}})
    dim_state(T(t1), "ceiling", 0.10, "HERO %s ends: ceiling back to its ride rest 0.10" % why)
    dim_state(T(t1), "triangle", 0.25, "HERO %s ends: triangle back to 0.25" % why)
    dim_state(T(t1), "movers", 0.25, "HERO %s ends: movers back to 0.25" % why)


# ══════════════════════════════════════════════════════════════════════
# HEADER
# ══════════════════════════════════════════════════════════════════════
HEADER = {
    "_README": [
        "INZO - Overthinker: v2.1 note-resolution, laser-forward timecode show,",
        "authored FROM SCRATCH against RL-BRIEF (the 16 laws), RL-lasershow (the",
        "craft), RL-diagnosis (what bored the user), AUTHORING.md, and revised",
        "against the adversarial critique (logs/gate/critic_ot.md). authority:",
        "exclusive - from LOCKED_HARD to the end nothing the show did not write",
        "may change the room. The lasers are pinned at 100 % (arm on + dim 1.0,",
        "never lower; darkness is a gate event or lit:false). Movers, ceiling",
        "and triangle rest at 0.25 HARD (bed regime A); the only exemption is a",
        "strobe-class ceiling event (white_pop) at the impacts and the 202.501",
        "pickup. The bed ducks to <= 0.10 under every laser hero statement and",
        "is DARK (state) through every void.",
        "",
        "Colour plan: COOL in the approaches (cyan/blue line and fans, the builds",
        "end blue then white), HOT at the drops (DROP 1 red, 1B pink/red split,",
        "DROP 2 green with the pink split, 2B red/yellow + the seg-8 gradient),",
        "one colour event per 4 bars inside every drop, two hues per instant.",
        "",
        "Three laser layers everywhere the music is dense: a STATEMENT",
        "(lasers.state - symmetry mode, pattern, colour, size, height, angle or",
        "spin) that changes every 2 bars in drops (position every 2 bars, the",
        "carrier every 4), a GESTURE lane (1-2 per bar: wipes through each other",
        "on bars 4 and 12, flyovers across the whole Y band, stairs >= 0.4 span,",
        "8 Hz bursts, black stabs, solos, angle sweeps) and a TICK lane that",
        "answers the transcribed kick / snare / wub onsets of",
        "docs/shows/inzo_overthinker_timeline.json: inside the drop rides every",
        "onset cluster (+-1/32) the gesture layer has not already answered gets",
        "ONE laser event placed ON the sound - a bass note moves the aperture",
        "(stab level = the note's own loudness), a crack without a bass note",
        "chops the gate on alternating heads, a kick alone punches the pair",
        ">= 0.15 off the statement in force. Each tick DECLARES the lane it",
        "answers (`onsets`) so the anti-periodicity law prices it against the",
        "music. Rests sit in the music's own gaps; the pattern swaps hide in",
        "the longest of them.",
        "",
        "Every drop executes the DROP TEMPLATE frame by frame: void (bed dark",
        "as state, room hold released 110 ms before the slam) -> white crossed",
        "hit, 4 LIT frames -> colour at +100 ms -> ticks on the sound -> a",
        "DIFFERENT beat-2 / beat-4 word per rank (r1 un-cross at once + stairs;",
        "r2 cross HELD the whole bar with the aperture pumping on the X and a",
        "colour stab on beat 4; r3 un-cross then L/R SOLO alternation on the wub",
        "pair; r4 the dragged onset, two 8 Hz syncopated stabs, canon from beat",
        "3) -> black stab on the and-of-4.",
        "",
        "KEEPERS verbatim: the crux (179.850 narrows -> 181.013 black on the",
        "lowpass gate -> 181.335 DROP 2), the 202.728 dragged slam with the",
        "202.501 pickup on the ceiling, the 128.001 arrival out of 13 s of",
        "laser silence, and the outro falling with the music at 227.950.",
        "",
        "Bar-by-bar cue sheet with a WHY column: docs/shows/inzo_overthinker_show.md.",
        "Built by a deterministic script (the tick layer is derived from the",
        "transcription); the JSON is the authority.",
    ],
    "song": "INZO - Overthinker",
    "source_file": "music/INZO - Overthinker.wav",
    "duration_s": 268.0,
    "notes": ("v2.1 revision of the from-scratch laser-forward rebuild (2026-08-20): the critic's P0/P1 list applied. "
              "authority exclusive, bed regime A at 0.25, lasers pinned 1.0. Four ranked drops (26 / 34 / 68 / 76), "
              "every impact a sequence with its own bar-1 word, >= 90 % of the kick/snare/wub onsets inside the drops "
              "answered by a laser parameter move within 1/32, a laser rest every 2 bars in the music's own gaps, "
              "a position statement every 2 bars, a colour event every 4, the bed dark through every void and ducked under every hero."),
    "profile": "dubstep_bass",
    "authority": "exclusive",
    "bed": {"regime": "A", "level": 0.25},
    "strobe_budget_s": 16.0,
    "laser_palettes": {
        "watts":   {"c1": "cyan",  "c2": "blue",   "bed_hue_deg": 225},
        "frost":   {"c1": "blue",  "c2": "cyan",   "bed_hue_deg": 200},
        "bloodmoon": {"c1": "red", "c2": "pink",   "bed_hue_deg": 20},
        "candy":   {"c1": "pink",  "c2": "red",    "bed_hue_deg": 18},
        "venom":   {"c1": "green", "c2": "pink",   "bed_hue_deg": 160},
        "inferno": {"c1": "red",   "c2": "yellow", "bed_hue_deg": 25},
    },
    "lanes_file": "inzo_overthinker_timeline.json",
    "lane_map": {
        "watts_intro": {"vocal": "size"},
        "sub_groove": {"wub": "size"},
        "build1_entry": {"kick": "size", "wub": "x"},
        "build1_fans": {"lead": "size", "wub": "x"},
        "build1_sheet": {"snare": "gate", "lead": "size", "wub": "x"},
        "build1_descent": {"snare": "y"},
        "drop1": {"wub": "size", "snare": "gate", "kick": "x"},
        "drop1b": {"wub": "size", "snare": "gate", "kick": "x"},
        "return": {"wub": "size"},
        "build2_entry": {"kick": "size", "wub": "x"},
        "build2_fans": {"lead": "size", "wub": "x"},
        "build2_pair": {"snare": "gate", "wub": "size", "lead": "x"},
        "drop2": {"wub": "size", "snare": "gate", "kick": "x"},
        "drop2b": {"wub": "size", "snare": "gate", "kick": "x"},
    },
    "grid": {
        "_": "Verbatim from the annex bpm block. 90.000 BPM constant, verified by 4 independent methods (phase slip 1.1 ms over 112 s).",
        "bpm": 90.0, "downbeat0_s": 0.0013, "beats_per_bar": 4, "constant": True,
    },
    "hard_lock": {
        "_": ["The annex's fingerprint_landmarks, verbatim (as shipped in v1.5 / gate5 READY).",
              "The 5.335 anchor is KEPT: without it the show arms at 26.667 and the intro line (5.334) and the speech bed never fire on a fresh play.",
              "precompute reports its live-publish skew at +52 ms (cap 40 ms; critic P2-7) - an engineering item: calibrate it (v1.2 per-anchor skew) rather than drop it.",
              "confirm_n 1: one strong confirm of an unambiguous anchor is the second independent verification."],
        "confirm_n": 1, "tol_ms": 60,
        "anchors": [
            {"t": 5.335, "feature_note": "pad/sub entry out of an a cappella opening: low band steps +71.8 dB in one frame - largest low-band step in the track by 50 dB"},
            {"t": 26.667, "feature_note": "sub-bass groove entry under continuing speech: bass stem +38.6 dB swell into the bar-10 line - the only groove onset under a voice"},
            {"t": 69.335, "feature_note": "first slam: drums 14.7 -> 40.9 dB and high band 17.5 -> 38.7 dB inside one 1.45 ms frame, after a 0.3 s starve"},
            {"t": 90.668, "feature_note": "DROP 1B's kick-driven slam: drums 20.3 -> 40.4 dB in one frame with the bass patch GONE (bass stem 31.2 -> 4.8 dB, low band holds 34.5) - the only slam whose sub is the kick alone"},
            {"t": 118.372, "feature_note": "speech re-entry with the rhythm section completely absent (drums -72.5 dB, bass -74.0 dB), vocal dominance -0.32 dB"},
            {"t": 138.295, "feature_note": "the interlude's last sustained word, 0.37 s before the +41.9 dB bass re-entry lands inside the signature's post-window - the only voice-to-bass handover in the track"},
            {"t": 159.997, "feature_note": "build 2's drum re-entry out of a drumless groove (drums +15.8 dB step over an established bass bed) - build 1's entry at 48.0 rises out of sub+speech instead"},
            {"t": 179.85, "feature_note": "the final spoken line OVER the build-2 climax (dominance -0.51 dB, drums at build level) - loud speech over a full riser occurs nowhere else"},
            {"t": 181.17, "feature_note": "the 0.32 s hard lowpass gate before DROP 2: high band pinned -29..-35 dB under a 29-35 dB broadband - nothing else in the track holds that split"},
            {"t": 202.728, "feature_note": "DROP 2B's dragged slam - 64 ms after its own bar line; the off-grid signature IS the fingerprint"},
            {"t": 227.95, "feature_note": "outro breakdown: the music falls away UNDER the already-speaking voice mid-bar (low band 32.1 -> 12.1 dB) - the only collapse under sustained speech"},
            {"t": 250.0, "feature_note": "deep in the lowpassed tail: 5-12 kHz at -60..-69 dB while the low band holds ~22 dB - the only passage with that spectral tilt"},
        ],
    },
    "sections": [
        {"name": "watts_intro", "kind": "speech", "from": B(0), "to": B(10), "note": "a cappella dark; one liquid cyan line under the pad from 5.334, resting through the middle sentences"},
        {"name": "sub_groove", "kind": "groove", "from": B(10), "to": B(18), "note": "sub-bass groove under the speech - the line turns blue and grows (the arrival is size + colour)"},
        {"name": "build1", "kind": "build", "from": B(18), "to": B(26), "note": "drums enter; cyan fans -> blue sheet descending on the snare roll -> white stabs; void on beats 3-4 of bar 25"},
        {"name": "drop1", "kind": "drop", "rank": 1, "from": B(26), "to": B(34), "note": "first slam - RED arrives; the full template, rank-1 vocabulary"},
        {"name": "drop1b", "kind": "drop", "rank": 2, "from": B(34), "to": B(43), "note": "kick-driven, bass-less; cross held a whole bar, canon for 4 bars, pink/red split, the two-plane sheet + gradient"},
        {"name": "breakdown", "kind": "breakdown", "from": B(43), "to": B(52), "note": "everything drops away; Watts a cappella 118.4-138.3; the 128.001 arrival"},
        {"name": "return", "kind": "groove", "from": B(52), "to": B(60), "note": "bass and groove return under the voice"},
        {"name": "build2", "kind": "build", "from": B(60), "to": T(181.013), "note": "drums re-enter on a WIDE fan; the pair converges over 64-66; the descent only in the gated bar 67; the crux"},
        {"name": "void2", "kind": "void", "from": T(181.013), "to": B(68), "note": "the song's own 0.32 s lowpass gate - everything dark (the bucket ends on the bar line, 1 ms before the slam)"},
        {"name": "drop2", "kind": "drop", "rank": 3, "from": B(68), "to": B(76), "note": "the main drop - GREEN arrives; pre-hit flash, solo alternation, scissor carrier, pink split, the wide-fan X"},
        {"name": "drop2b", "kind": "drop", "rank": 4, "from": B(76), "to": T(227.95), "note": "the dragged re-entry (202.728) - red/yellow, canon for 8 bars, the gradient callback, the counter-sweep, the four-stab exit"},
        {"name": "outro_speech", "kind": "speech", "from": T(227.95), "to": B(92), "note": "music falls away under the voice at 227.950 - lasers cut with it"},
        {"name": "tail", "kind": "ambient", "from": B(92), "to": T(268.0), "note": "lowpassed tail and the final swell - one line, ends dark"},
    ],
}

# ══════════════════════════════════════════════════════════════════════
# BAR 0 - THE PINS (never change)
# ══════════════════════════════════════════════════════════════════════
cue(B(0), "laser pin: arm", "lasers", "arm", {"on": True})
cue(B(0), "laser pin: dim 1.0 - a GATE, not a level (L3); never lower anywhere", "lasers", "dim", {"level": 1.0})
cue(B(0), "laser pin: the authored cue owns the beams for the whole show", "lasers", "cue", {"name": "authored"})
dim_state(B(0), "movers", 0.25, "bed: movers to 25 % HARD (the user's decision) - never higher")
dim_state(B(0), "ceiling", 0.25, "bed: ceiling to 25 % HARD - only strobe-class accents exempt")
dim_state(B(0), "triangle", 0.25, "bed: triangle to 25 % HARD")
cue(B(0), "floor: the look holds under exclusive authority; deep is the quietest", "look", "look", {"name": "deep"})
cue(B(0), "bed hue for the Watts cyan: voltage (blue, 45 deg off the cyan)", "look", "palette", {"name": "voltage"})

# ══════════════════════════════════════════════════════════════════════
# S0  WATTS INTRO  bars 0-10  (speech)   P1-9 / P2-1
# ══════════════════════════════════════════════════════════════════════
PAUSES_INTRO = (9.15, 12.16, 14.02, 17.52, 21.33)
state(T(5.334), "ATMOSPHERE (the base statement): the a cappella is dark; the pad + sub enter (5.334) and one S7 liquid line writes on low under the voice (cyan, wave 0.10, size 0.25)",
      unit="both", lit=True, pattern="line", color="c1", size=0.25, x=0.5, y=0.40, angle=0.0,
      wave=0.10, flow=0.0, symmetry="unison", palette="watts")
lstep(T(12.16), "the line RESTS through the middle sentences (12.16 -> 21.33, both real pauses): lasers dark > 50 % of the speech; it breathes back in at 21.33", "lit", 0, round((21.33 - 12.16) * 1000.0, 1))
cue(B(0), "bed: movers silhouette behind the booth (pose sky) while Watts speaks", "movers", "pose", {"name": "sky"})
cue(B(0), "bed: movers ambient wash under the pose", "movers", "program", {"name": "ambient_wash"})
cue(B(0), "bed: ceiling breathes", "ceiling", "program", {"name": "breathe"})
pattern(B(0), "bed: movers breathe 0.06-0.14 under the a cappella (a silhouette, not a look)",
        "movers", 2, 1, {"dim": {"base": 0.06, "hit": 0.14, "steps": bars_str("3---------------", "x---------------")}})
cue(B(2), "bed: pad + sub enter (5.334, +71.8 dB) - the movers open to the bed level once", "movers", "step",
    {"dim": "dim", "value": 0.25, "dur_ms": 600})
pattern(B(2), "bed: movers swell per 2 bars under the pad, echoing the sub on the bar line",
        "movers", 2, 4, {"dim": {"base": 0.08, "hit": 0.22, "steps": bars_str("x-------6-------", "8-------4-------")}},
        vary={"cycle": ["A", "B", "A", "B"], "B": {"lanes": {"dim": {"steps": bars_str("9-------5-------", "7-------x-------")}}}})
for k, tp in enumerate(PAUSES_INTRO):
    cue(T(tp - 0.05), "bed: the ceiling swells on the sentence pause at %.2f (the voice's real cadence, not a clock)" % tp,
        "ceiling", "step", {"dim": "dim", "value": 0.22, "dur_ms": 600})
onset_lane(B(2), "bed: the triangle flickers on one syllable in five (vocal lane)",
           "triangle", 8, "vocal", {"dim": {"base": 0.06, "hit": 0.20, "steps": "x...."}})
pattern(B(2), "bed: triangle pulses the sub on the bar line, every other bar",
        "triangle", 2, 4, {"dim": {"base": 0.05, "hit": 0.25, "steps": bars_str("x...............", "................")}})
for b in range(0, 10):
    plan(b, section="watts_intro",
         statement={0: "DARK (a cappella)", 2: "5.334: one cyan LIQUID line, low, size 0.25 (the pad/sub entry)", 4: "dark from 12.16 (the pause)", 8: "21.33: the line breathes back in (the pause)"}.get(b, "line held" if b in (3,) else "dark" if 4 <= b < 8 else "line held"),
         ticks="-", gestures={4: "rest from 12.16", 8: "re-entry at 21.33"}.get(b, "-"),
         bed="movers sky silhouette, 0.06-0.22 swells; ceiling swells on the 5 sentence pauses (9.15, 12.16, 14.02, 17.52, 21.33); triangle syllable flickers (1/5) + bar-line pulse",
         why="Speech: atmospheric (the user's choice for the Watts passages) - one liquid line under the pad, resting through the middle sentences so the lasers are dark > 50 % by law and the bed breathes on the voice's own pauses")

# ══════════════════════════════════════════════════════════════════════
# S1  SUB GROOVE  bars 10-18  (groove)  palette frost (c1 blue, c2 cyan) - COOL
# ══════════════════════════════════════════════════════════════════════
cue(B(10), "bed hue for the blue line: ocean (teal, analogous)", "look", "palette", {"name": "ocean"})
state(B(10), "ARRIVAL by colour + size: the line turns BLUE and lifts to y 0.62 as the sub-bass groove enters (26.667)",
      unit="both", lit=True, pattern="line", color="c1", size=0.22, y=0.62, wave=0.10, symmetry="unison", palette="frost")
pattern(B(10), "write-on substitute (CH16 is bench-blocked): the line grows over two beats",
        "lasers", 1, 1, {"size": {"unit": "both", "base": 0.22, "hit": 0.42, "env": [0, 4, 8], "steps": "3-5-7-x-........"}})
state(B(10, 8), "the line has grown: statement size 0.42 holds what the write-on drew", unit="both", size=0.42)
onset_lane(B(11), "tick: the sub owns the line's thickness - two bass notes in five",
           "lasers", 6, "wub", {"size": {"unit": "both", "base": 0.42, "hit": 0.64, "env": [0, 3, 8], "steps": "x..6."}})
state(B(13), "statement: the line lifts to y 0.92 (height is a statement variable) so the flyover has the whole band", unit="both", y=0.92)
gesture(B(13, 8), "gesture: FLYOVER - the line dives across the whole band (0.92 -> 0.05, 50 bytes) and back over 2 beats", "flyover", beats=2.0, to=0.05)
lstep(B(13, 12), "dark beat: one laser-dark beat per phrase", "lit", 0, 667)
state(B(14), "statement: cyan for the back half of the phrase, back to y 0.62", unit="both", color="c2", y=0.62)
state(B(16), "statement: blue, the line at y 0.74", unit="both", y=0.74, color="c1")
gesture(B(17, 4), "gesture: cyan stab (4 frames) on the 'and' the sub leans on", "color_snap", color="c2", frames=4)
lstep(B(17, 12), "dark beat + the hiding window for the bar-18 pattern change (line -> fans)", "lit", 0, 680)
cue(B(10), "bed: movers hand the aim back to the program - they keep moving", "movers", "pose", {"name": "auto"})
cue(B(10), "bed: movers lazy ballyhoo - slow, majestic, never a static bed", "movers", "program", {"name": "lazy_ballyhoo"})
cue(B(10), "bed: ceiling row tide under the line", "ceiling", "program", {"name": "row_tide"})
pattern(B(10), "bed: movers dip-chase on the off-beat 8ths (0.25 -> 0.08 and back) - the rhythm the lasers are NOT playing",
        "movers", 2, 4, {"dim": {"base": 0.25, "hit": 0.08, "steps": bars_str("..x_......6_....", "......x_......6_")}},
        vary={"cycle": ["A", "A", "B", "A"], "B": {"lanes": {"dim": {"steps": bars_str("..6_......x_....", "......6_......x_")}}}})
pattern(B(10), "bed: ceiling breathes on 1 and 3 (a beat each, then back)",
        "ceiling", 2, 4, {"dim": {"base": 0.06, "hit": 0.25, "steps": bars_str("x---_...5---_...", "7---_...x---_...")}})
pattern(B(10), "bed: triangle = the sub pulse, one per bar (two beats, then back)",
        "triangle", 4, 2, {"dim": {"base": 0.05, "hit": 0.25, "steps": bars_str("x-------_.......", "6-------_.......", "8-------_.......", "5-------_.......")}})
for b in range(10, 18):
    plan(b, section="sub_groove",
         statement={10: "the line turns BLUE (frost), y 0.62, grows over 2 beats", 13: "lifts to y 0.92", 14: "cyan, y 0.62", 16: "blue, y 0.74"}.get(b, "blue line held"),
         ticks="wub -> size (2 bass notes in 5)" if b >= 11 else "size write-on ladder",
         gestures={13: "FLYOVER across the band (b16 8) + dark beat (b16 12)", 17: "cyan stab (b16 4) + dark beat (b16 12)"}.get(b, "-"),
         bed="movers lazy_ballyhoo + off-beat 8th dip chase; ceiling row_tide breathing 1/3; triangle sub pulse",
         why="Groove: 1-4 laser ev/bar; COOL hues here so the drop's red reads as the arrival of colour; the bass thickens the line, the bed takes the off-beats")

# ══════════════════════════════════════════════════════════════════════
# S2  BUILD 1  bars 18-26  (build)   architectural: width -> depth, cool -> white
# ══════════════════════════════════════════════════════════════════════
state(B(17, 14), "statement: FAN PAIR, mirror, CYAN - the drums enter at bar 18 (pattern change inside the dark beat)",
      unit="both", lit=True, pattern="fan", color="c2", size=0.55, x=0.25, y=0.70, angle=0.0, wave=0.0, symmetry="mirror")
onset_lane(B(18), "tick: the drum-entry roll (48.03-48.97) AND the bar-25 kicks - every kick an aperture stab (the lane carries the whole build so its gap histogram is the kick's own)",
           "lasers", 7.6, "kick", {"size": {"unit": "both", "base": 0.55, "hit": 0.90, "env": [0, 2, 5], "steps": "x7x8x7x"}})
onset_lane(B(18), "tick: the bass nudges the pair in and out (wub -> x steps >= 0.16, mirror = converge/diverge) - bars 18-20; bar 21 is the wipe's",
           "lasers", 3.0, "wub", {"x": {"unit": "both", "range": [0.20, 0.40], "steps": "f00f"}})
onset_lane(B(18, 8), "tick: the LEAD thickens the fans where the kicks are silent (lead -> size, two in three) - from the bar-18 lead at slot 11.8",
           "lasers", 3.25, "lead", {"size": {"unit": "both", "base": 0.55, "hit": 0.78, "env": [0, 2, 5], "steps": "x7."}})
state(B(19), "statement: the fans lift to y 0.92 for the flyover", unit="both", y=0.92)
gesture(B(19, 8), "gesture: FLYOVER - the fans dive across the band (0.92 -> 0.05) and return", "flyover", beats=2.0, to=0.05)
state(B(20), "statement: BLUE (desaturating toward the white of bar 25), y 0.70", unit="both", color="c1", y=0.70)
gesture(B(20, 8), "gesture: the fans tilt to 40 deg over a bar (angle sweep, phase-locked)", "angle_sweep", bars=1.0, to=0.22)
state(B(21), "statement: the tilt holds at 40 deg - geometry tightening", unit="both", angle=0.22)
gesture(B(21, 4), "gesture: WIPE - the pair travels THROUGH each other (0.4 span) on beat 2 (the bass is silent there)", "wipe_through", beats=1.0, span=0.4)
lstep(B(21, 14), "dark beat: hides the change to the sheet (bar 22)", "lit", 0, 680)
state(B(21, 15), "statement: the SHEET (line, unison, high, BLUE) - one plane; it will descend on the snare roll",
      unit="both", lit=True, pattern="line", color="c1", size=0.52, x=0.5, y=0.80, angle=0.0, symmetry="unison")
# P0-5: the descent is authored on the SNARE ROLL's own onsets (it accelerates with the music) - not on even 8ths
_sn = [t for t, _ in onsets("snare", tb(22), tb(26))]
_ld = [t for t, _ in onsets("lead", tb(22), tb(24, 15.5))]
_ystr = "".join("%x" % (15 - int(round(15.0 * i / (len(_sn) - 1)))) for i in range(len(_sn)))
_sstr = "".join(("x" if i == 0 else "%d" % max(1, 9 - int(round(9.0 * i / (len(_ld) - 1))))) for i in range(len(_ld)))
onset_lane(B(22), "build: the sheet DESCENDS y 0.80 -> 0.35 ON THE SNARE ROLL through bar 25 beat 2 (%d cracks; the roll accelerates, so does the descent)" % len(_sn),
           "lasers", 4, "snare", {"y": {"unit": "both", "range": [0.35, 0.80], "steps": _ystr}})
onset_lane(B(22), "build: the aperture shrinks 0.52 -> 0.30 on the LEAD's 8ths (%d notes)" % len(_ld),
           "lasers", 2.97, "lead", {"size": {"unit": "both", "base": 0.30, "hit": 0.52, "env": [0, 3, 6], "steps": _sstr}})
onset_lane(B(22), "tick: the snare roll chops the gate (2 cracks in 3), alternating heads",
           "lasers", 2.9, "snare", {"gate": {"unit": "alt", "ms": 50, "steps": "x.x"}})
onset_lane(B(22), "tick: the bass shifts the sheet sideways (wub -> x, 0.16)",
           "lasers", 3, "wub", {"x": {"unit": "both", "range": [0.42, 0.58], "steps": "f.0."}})
state(B(23), "statement: colour desaturates one step (cyan) on the way to the white stabs", unit="both", color="c2")
burst(B(25, 0), "bar -1: 16th burst 1 (6 Hz, 0.5 s) on the snare run - it STROBES", hz=6.0, ms=500)
lstep(B(25, 0), "bar -1: white stab (4 frames) under burst 1", "color", "white", 100)
size_stab(B(25, 2), "bar -1: the last aperture step down", 0.38)
burst(B(25, 4), "bar -1: 16th burst 2 (6 Hz, 0.5 s)", hz=6.0, ms=500)
lstep(B(25, 4), "bar -1: white stab (4 frames) under burst 2", "color", "white", 100)
size_stab(B(25, 5), "bar -1: aperture to 0.30 - the room is as small as it gets", 0.30, 150, [0, 1, 4])
T1 = tb(26)
V1 = tb(25, 8)
lstep(T(V1), "THE VOID: lasers out for beats 3-4, ending 10 ms before the impact", "lit", 0, round((T1 - V1 - 0.010) * 1000, 1))
void_bed(V1, T1, "drop1")
cue(B(18), "bed: movers crossover - the pair of beams trade sides under the fans", "movers", "program", {"name": "crossover"})
cue(B(18), "bed: ceiling charge (the riser)", "ceiling", "program", {"name": "charge"})
cue(B(18), "bed hue voltage under the cyan/blue build", "look", "palette", {"name": "voltage"})
pattern(B(18), "bed: movers dip the 8th off-beats (and back), densifying per 2 bars",
        "movers", 2, 2, {"dim": {"base": 0.25, "hit": 0.08, "steps": bars_str("..x_............", "......6_..x_....")}})
pattern(B(22), "bed: movers freeze pose (focus) over bars 22-25 - one fast voice: the lasers (released at the slam)",
        "movers", 1, 1, {"pose": {"tokens": {"f": "focus"}, "steps": "f..............."}})
pattern(B(22), "bed: movers dim steps down 0.25 -> 0.10 as the sheet descends (the approach subtracts)",
        "movers", 4, 1, {"dim": {"base": 0.10, "hit": 0.25, "steps": bars_str("x-------8-------", "6-------5-------", "4-------2-------", "1---------------")}})
pattern(B(18), "bed: ceiling rhythm echo on 1 (a beat, then back), thinning", "ceiling", 2, 2,
        {"dim": {"base": 0.06, "hit": 0.25, "steps": bars_str("x---_...........", "8-------_.......")}})
pattern(B(22), "bed: ceiling steps 0.25 -> 0.10 over the last 4 bars, holds 0.10 for the void",
        "ceiling", 4, 1, {"dim": {"base": 0.10, "hit": 0.25, "steps": bars_str("x---------------", "7---------------", "4---------------", "1---------------")}})
pattern(B(18), "bed: triangle sub-follow decays with the starved low band (levels; the first hit returns)", "triangle", 4, 2,
        {"dim": {"base": 0.04, "hit": 0.25, "steps": bars_str("x-------_.......", "8---------------", "6---------------", "4---------------")}})
for b in range(18, 26):
    plan(b, section="build1",
         statement={18: "FAN PAIR mirror CYAN, x 0.25 y 0.70 (drums enter)", 19: "y 0.92", 20: "BLUE, y 0.70", 21: "tilt holds 40 deg",
                    22: "SHEET (line, unison, y 0.80, blue) begins its descent ON THE SNARE ROLL", 23: "cyan sheet, descending",
                    24: "the roll accelerates, the descent with it; size -> 0.30", 25: "bar -1: 2 x 0.5 s bursts + white stabs, then VOID beats 3-4 (bed dark as state)"}.get(b, "held"),
         ticks=("kick roll -> size; wub -> x converge/diverge (0.16)" if b == 18 else "lead -> size; wub -> x" if b < 22 else
                "snare roll -> y descent + alt gate chops; lead -> size ladder; wub -> x shifts" if b < 25 else "kick lane answers the bar-25 kicks; hand-authored"),
         gestures={19: "FLYOVER across the band (b16 8)", 20: "angle sweep 0 -> 40 deg", 21: "WIPE through each other + dark beat", 25: "strobe bursts x2 (0.5 s), white stabs x2, VOID"}.get(b, "-"),
         bed=("movers crossover + 8th dip chase; ceiling charge; triangle sub decay" if b < 22 else
              "movers FROZEN on focus, dims 0.25 -> 0.10; ceiling 0.25 -> 0.10; triangle decays; void = all three dark (state) + blackout"),
         why="Build: architectural - width (fans) then depth (the sheet), cool hues desaturating to white, the descent authored on the snare roll's own accelerating onsets (musical, and it is the roll's histogram, not a metronome's); the void is the contrast the slam is made of")

# ══════════════════════════════════════════════════════════════════════
# DROP 1  bars 26-34  rank 1   palette bloodmoon (c1 red, c2 pink) - the ARRIVAL of heat
# ══════════════════════════════════════════════════════════════════════
SZ1 = [0.74, 0.80, 0.86, 0.92, 0.97]
state(T(T1 - B16), "DROP 1 scene, built BEHIND the void: CROSSED fan pair (x 0.25 -> L 0.75 / R 0.25, a real X), pink, size 0.62 (the CH4/CH5 change hides here)",
      unit="both", lit=True, pattern="fan", color="c2", size=0.62, x=0.25, y=0.60, angle=0.0, wave=0.0, flow=0.0,
      symmetry="crossed", palette="bloodmoon")
gesture(B(26, 0), "IMPACT DROP 1 (69.333): WHITE crossed hit, 4 LIT frames, size 1.0 (L/R x 95/32 on the wire)", "white_hit", frames=4, crossed=True, size=1.0)
state(T(T1 + 0.100), "+100 ms: COLOUR SNAP - RED arrives (the approach was cyan/blue/white; the slam is an accent, the red is the colour)", unit="both", color="c1")
gesture(T(T1 + 0.270), "r1: the cross is NOT held - UN-CROSS from +270 ms over 0.65 beat (0.47 span)", "uncross", beats=0.65, span=0.47)
state(T(T1 + 0.720), "the un-cross lands: MIRROR x 0.28 (matches the ramp's end, no jump)", unit="both", symmetry="mirror", x=0.28)
gesture(T(on("kick", 26, 5.15)), "beat 2 (the kick at slot 5.15): STAIRS - the pair walks in 0.06 -> 0.46 (51 bytes, mirror converge-scan) over 1.5 beats", "stairs", beats=1.5, steps=8, **{"from": 0.06, "to": 0.46})
burst(T(on("snare", 26, 8)), "beat 3 - THE SNARE: 8 Hz gate stab for 375 ms (3 cycles) on the held fans")
lstep(T(on("kick", 26, 12)), "beat 4: x JUMP 0.28 -> 0.46 (the yflip-cut substitute until CH12 is benched), on the kick", "x", 0.46, 150, onsets="kick")
black(T(on("snare", 26, 14)), "and-of-4: BLACK STAB, 2 frames, on the snare")
hand_stabs(26, [(3.8, "wub", 0.92), (5.15, "wub", 0.86), (6.3, "kick", 0.86), (10.1, "wub", 0.97), (13.9, "wub", 0.92), (16, "snare", 0.80)],
           "bar 1 of DROP 1: the bass owns the aperture from beat 2 (the wub at slot 0.5 is answered by the colour snap)")
bar1_bed(T1, "drop1", "crossover", "shockwave", pal="dusk")
# the ride: statements + gestures first (they answer notes), then the ticks fill in
state(T(on("kick", 27, 0)), "statement: CARRIER A - the fans wide and HIGH (x 0.25, y 0.92, size 0.70) for the flyover", unit="both", size=0.70, y=0.92, x=0.25)
gesture(T(on("snare", 27, 8)), "gesture bar 2: FLYOVER - the fans dive across the band (0.92 -> 0.05 -> 0.92, 50 bytes each way) over 2 beats, on the snare", "flyover", beats=2.0, to=0.05)
state(T(on("kick", 28, 4)), "statement bar 3 (on the kick): the pair narrows to x 0.36, y 0.70, size 0.60 (position every 2 bars)", unit="both", x=0.36, y=0.70, size=0.60)
gesture(T(on("snare", 29, 8)), "gesture bar 4: WIPE-THROUGH - L and R travel through each other (0.4 span, crossing at centre on the half-beat)", "wipe_through", beats=1.0, span=0.4)
black(T(on("kick", 29, 12)), "bar 4 beat 4: black stab hides the wipe's snap back to the statement")
state(T(on("kick", 30, 0)), "statement bar 5: COLOUR EVENT - PINK; the pair NARROWS to x 0.42 (position every 2 bars), y 0.55", unit="both", color="c2", x=0.42, y=0.55, size=0.56)
state(T(on("kick", 30, 8)), "statement bar 5 beat 3: the fans tilt to 40 deg (angle 0.22) - geometry tightening into the hero bar", unit="both", angle=0.22)
SWH = on("snare", 30, 16)
swap_window(SWH, 0.680, tb(31, 3.55), "HERO BARS 31-32 (inside the dark): the CROSSED X on the WIDE FAN (geo 158 - the drop's pattern swap), red, size 0.74, y 0.92 - arrives WITH the bass roll (31.3.92); bed ducks",
            pattern="wide_fan", symmetry="crossed", x=0.25, y=0.92, size=0.74, color="c1", angle=0.0)
burst(T(on("snare", 31, 12)), "gesture bar 6: the hero bar's one snare gets the 8 Hz stab")
FRZ1 = 86.290
gesture(T(FRZ1), "FREEZE: the vocal break inside drop 1 (86.29) - hold the shape, no tick, no gesture, for 0.8 s", "freeze", beats=(87.10 - FRZ1) / BEAT)
state(T(on("kick", 33, 0)), "statement bar 8 (fill): MIRROR x 0.30, size 0.62, y 0.60 - the X opens for the fill (still the wide fan)", unit="both", symmetry="mirror", x=0.30, size=0.62, y=0.60)
gesture(T(on("kick", 33, 0)), "fill bar 33: STAIRS 0.06 -> 0.46 over beats 1-2.5 under the snare fill (mirror converge scan)", "stairs", beats=2.5, steps=8, **{"from": 0.06, "to": 0.46})
W = emit_ride("drop1", tb(27), FRZ1, sizes=SZ1, x_busy=[(on("snare", 29, 8), tb(29, 12))],
              quiet_kick=0.35, budget=56, snare_cycle="cxxc", punch=(0.18, -0.18),
              gate_busy=[(on("snare", 31, 12), on("snare", 31, 12) + 0.40)],
              dark_spans=[(SWH, SWH + 0.68)])
emit_rests("drop1", tb(27), tb(33), W, solo_first="L", avoid=[(SWH - 0.1, SWH + 0.8), (FRZ1 - 0.1, 87.2)])
W = emit_ride("drop1-fill", 87.10, tb(33, 12), sizes=SZ1, x_busy=[(tb(33, 0), tb(33, 10))], gate_start=1, punch=(0.18, -0.18))
V1B = tb(33, 12)
T1B = tb(34)
lstep(T(V1B), "VOID before 1B: beams out for beat 4 (the black on the last 8th IS the void), ending 10 ms before the slam", "lit", 0, round((T1B - V1B - 0.010) * 1000, 1))
void_bed(V1B, T1B, "drop1b")
ride_bed(27, 4)
hero(31, 2, "HERO bars 31-32 under the crossed X", led="depth_wave")
pattern(B(33), "bed: fill bar - movers freeze on the bar line (one fast voice)", "movers", 1, 1, {"dim": {"base": 0.25, "hit": 0.10, "steps": "x---------------"}})
cue(B(30), "bed: movers ping-pong for the second half", "movers", "program", {"name": "ping_pong"})
cue(B(28), "bed: ceiling row_tide (program change every <= 4 bars)", "ceiling", "program", {"name": "row_tide"})
plan(26, section="drop1 (r1)", statement="scene CROSSED pink fans (behind the void) -> WHITE crossed 4 LIT fr -> RED at +100 ms -> un-cross at once (r1) -> mirror x 0.28",
     ticks="hand-authored ON the transcribed wub/kick/snare: slots 0.5, 3.8, 5.2, 6.3, 10.1, 13.9, 16 (declared lanes)",
     gestures="white_hit, UN-CROSS (+270 ms, 0.65 beat), STAIRS 0.06 -> 0.46 (the kick at 5.15), 8 Hz stab (beat 3), x jump 0.28 -> 0.46 (beat 4), black stab (and-of-4)",
     bed="void dark as state -> movers 0.25 + crossover + pose AUTO (they move); ceiling WHITE POP + shockwave, rests at 0.10 from +400 ms; triangle 0.25 + dips; hue dusk",
     why="THE DROP TEMPLATE bar 1: void -> white X (a real X now: the scene is crossed) -> colour -> ticks -> geometry on beat 2 -> snare stab -> cut -> black; r1's word is the un-held cross")
for b in range(27, 34):
    plan(b, section="drop1 (r1)",
         statement={27: "CARRIER A: fans wide + HIGH (y 0.92, 0.70)", 28: "pair narrows x 0.36, y 0.70", 30: "PINK (colour event); pair narrows x 0.42; beat 3: tilt 40 deg",
                    31: "HERO: CROSSED X on the WIDE FAN (the swap, in the dark), red, y 0.92, bed 0.10 - arrives with the bass roll", 33: "mirror x 0.30 (fill)"}.get(b, "held"),
         ticks=("every unanswered kick/snare/wub cluster: wub -> size stab (5 levels), snare -> alt chop, kick -> x punch >= 0.15" if b < 33 else "the snare fill -> chops, stairs under it"),
         gestures={27: "FLYOVER across the band (snare, beat 3)", 28: "-", 29: "WIPE-THROUGH (beat 3) + black stab (beat 4)", 30: "-",
                   31: "8 Hz stab (the one snare)", 32: "FREEZE at 86.29 (vocal break), 0.8 s", 33: "STAIRS 0.06 -> 0.46 under the snare-fill chops, VOID beat 4"}.get(b, "-") + " · rest in the music's gap (1 per 2 bars)",
         bed=("movers off-beat DIP chase (3-beat cycle) + crossover/ping_pong; ceiling rests 0.10, follows the LEAD to 0.25; triangle heartbeat" if b not in (31, 32, 33) else
              "bed DUCKED (state): ceiling 0.08 / triangle 0.08 / movers 0.10 under the hero X" if b in (31, 32) else "movers frozen on the bar line; void = all three dark (state)"),
         why={27: "ride: every bass note moves the aperture, the crack chops, the kick punches the pair >= 19 bytes - on the sound; the flyover uses the whole band",
              28: "change SOMETHING every 2 bars: a position statement", 29: "bar 4 = the wipe: the two-head signature, fans travel THROUGH each other",
              30: "the 4-bar colour event (pink) + a position statement + the tilt - the second half must not repeat the first", 31: "crossed is reserved for impacts and HERO bars; the wide fan is the largest visible change this fixture has, hidden in the music's own gap - the bed ducks on the wire now",
              32: "speech break inside the drop: silence in the loudest voice is the accent", 33: "fill bar: stairs + chops + the void that makes the 1B hit land"}.get(b, ""))

# ══════════════════════════════════════════════════════════════════════
# DROP 1B  bars 34-43  rank 2   palette candy (c1 pink, c2 red)
# ══════════════════════════════════════════════════════════════════════
SZ1B = [0.74, 0.80, 0.86, 0.92, 0.97]
state(T(T1B - B16), "DROP 1B scene behind the void: CROSSED and HELD the whole bar (r2 word), red WIDE fans (the carrier drop 1 left), size 0.66",
      unit="both", lit=True, pattern="wide_fan", color="c2", size=0.66, x=0.25, y=0.60, angle=0.0, symmetry="crossed", palette="candy")
gesture(B(34, 0), "IMPACT DROP 1B (90.668): WHITE crossed hit, 4 LIT frames; the X HOLDS through the whole bar", "white_hit", frames=4, crossed=True, size=1.0)
state(T(T1B + 0.100), "+100 ms: colour snap - PINK (1B is drop 1 turned inside out); the X stays", unit="both", color="c1")
hand_stabs(34, [(0.68, "kick", 0.92), (3.17, "wub", 0.86), (4.06, "kick", 0.97), (5.54, "snare", 0.92), (6.83, "kick", 0.80),
                (8.67, "kick", 0.92), (9.49, "kick", 0.77), (10.81, "kick", 0.86)],
           "the aperture PUMPS on the held X - the kick IS the sub in 1B")
burst(T(on("snare", 34, 8)), "beat 3 - THE SNARE: 8 Hz gate stab, 375 ms, on the X")
gesture(T(on("kick", 34, 12)), "beat 4 word (r2): a RED colour stab (4 frames) on the kick - the X is not disturbed by geometry", "color_snap", color="c2", frames=4)
black(T(on("kick", 34, 13.27)), "and-of-4: BLACK STAB on the kick at slot 13.3")
bar1_bed(T1B, "drop1b", "scatter_chase", "beat_bloom", pal="ember")
gesture(T(on("snare", 34, 16)), "the pickup snare (34.15.97): UN-CROSS - the X opens into parallel fans over one beat (0.40 span) into bar 35", "uncross", beats=1.0, span=0.40)
state(T(on("snare", 35, 4)), "bar 35 beat 2: the un-cross lands - MIRROR x 0.35, y 0.92 (high for the flyover)", unit="both", symmetry="mirror", x=0.35, y=0.92)
black(T(on("kick", 35, 12.05)), "bar 35: black stab on the kick at 12.05")
state(T(on("kick", 36, 0)), "statement bars 36-39: CANON for 4 bars (r2 word) - R answers L an 8th late on every tick; fans widen x 0.28, size 0.72, pink", unit="both",
      symmetry="canon", canon_offset="1/8", x=0.28, y=0.92, size=0.72, color="c1")
gesture(T(on("snare", 36, 8)), "gesture bar 3: FLYOVER (r2 word) - the fans dive across the band (0.92 -> 0.05) and return over 2 beats", "flyover", beats=2.0, to=0.05)
SW1B = on("wub", 37, 4)
swap_window(SW1B, 0.680, tb(37, 7.55), "statement bar 4 (inside the 99.3 gap): the FAN PAIR (edge 51), still canon, x 0.28, y 0.62 - the swap lands on beat 3",
            pattern="fan", x=0.28, y=0.62, size=0.62, color="c1")
gesture(T(on("kick", 37, 10.6)), "gesture bar 4: WIPE-THROUGH on the pushed kick (slot 10.6) - L and R travel through each other", "wipe_through", beats=1.0, span=0.4)
black(T(on("snare", 37, 14.64)), "bar 4: black stab on the snare hides the wipe's snap back")
state(T(on("kick", 38, 1)), "statement bar 5: COLOUR EVENT - RED, and the pair narrows to x 0.40 (position every 2 bars)", unit="both", color="c2", x=0.40, y=0.70)
pattern(B(38), "r2 L/R SPLIT FLIP: L goes pink for 2 beats in every 4 against R red (T4, per 2 beats) - bars 38-39", "lasers", 1, 2,
        {"color": {"unit": "L", "tokens": {"a": "c1"}, "steps": "..a-------......"}})
burst(T(on("snare", 38, 8)), "gesture bar 5: 8 Hz stab on the snare under the split")
state(T(on("kick", 39, 0)), "statement bar 6: the bass roll - the pair narrows further to x 0.44, size 0.66 (the room tightens with the roll)", unit="both", x=0.44, size=0.66)
SW1B2 = on("snare", 39, 16)
swap_window(SW1B2, 0.680, tb(40, 3.55), "HERO bars 40-41 (inside the dark): CARRIER B - the SHEET (line) MIRRORED at two x positions (0.35/0.65 = two planes, not a stack), y 0.76, with the seg-8 GRADIENT flowing (r2 word)",
            pattern="line", symmetry="mirror", x=0.35, y=0.76, size=0.50, color="seg8", flow=0.28, angle=0.0)
gesture(T(on("snare", 40, 8)), "gesture bar 7: STAIRS - the two planes scan 0.15 -> 0.55 over 2 beats (converge and cross)", "stairs", beats=2.0, steps=8, **{"from": 0.15, "to": 0.55})
state(T(on("kick", 41, 0)), "statement bar 8: the planes drop to y 0.40 - depth by height alternation", unit="both", y=0.40)
burst(T(on("snare", 41, 8)), "gesture bar 8: 8 Hz stab on the snare")
black(T(on("snare", 41, 14.66)), "bar 8: 2-frame black stab on the last 8th before the exit")
state(B(42), "statement: the tail bar - one plane at centre (unison), pink, small, the gradient stops", unit="both", symmetry="unison", x=0.50, color="c1", flow=0.0, size=0.34)
pattern(B(42), "tail bar 42: four quarter-note gate stabs as the music thins", "lasers", 1, 1, {"gate": {"unit": "both", "ms": 50, "steps": "x...x...x...x..."}})
pattern(B(42), "tail bar 42: the aperture steps down between the stabs", "lasers", 1, 1,
        {"size": {"unit": "both", "base": 0.20, "hit": 0.34, "env": [0, 4, 8], "steps": "..x.......4....."}})
W = emit_ride("drop1b", tb(35), tb(42), sizes=SZ1B,
              x_busy=[(on("snare", 34, 16), tb(35, 4)), (on("kick", 37, 10.6), tb(37, 14.6)), (on("snare", 40, 8), tb(40, 16))],
              quiet_kick=0.25, quiet_wub=0.10, gate_start=1, budget=58, snare_cycle="cxc", punch=(0.18, -0.18, 0.22),
              dark_spans=[(SW1B, SW1B + 0.68), (SW1B2, SW1B2 + 0.68)],
              gate_busy=[(on("snare", 38, 8), on("snare", 38, 8) + 0.40), (on("snare", 41, 8), on("snare", 41, 8) + 0.40)])
emit_rests("drop1b", tb(35), tb(41), W, solo_first="R", prefer_solo=True, avoid=[(SW1B - 0.1, SW1B + 0.8), (SW1B2 - 0.1, SW1B2 + 0.8)])
ride_bed(35, 5, follow="lead")
hero(40, 2, "under the two-plane gradient hero", led="depth_wave")
cue(B(38), "bed: movers line wave under the canon", "movers", "program", {"name": "line_wave"})
cue(B(38), "bed: ceiling starfield (program change every <= 4 bars)", "ceiling", "program", {"name": "starfield"})
pattern(B(42), "bed: tail bar - the bed decays with the music", "movers", 1, 1, {"dim": {"base": 0.03, "hit": 0.18, "steps": "x...7...4...2..."}})
pattern(B(42), "bed: ceiling decays", "ceiling", 1, 1, {"dim": {"base": 0.03, "hit": 0.18, "steps": "x...6...3......."}})
pattern(B(42), "bed: triangle decays", "triangle", 1, 1, {"dim": {"base": 0.03, "hit": 0.18, "steps": "x.......4......."}})
plan(34, section="drop1b (r2)", statement="scene CROSSED red WIDE fans (behind the void) -> WHITE crossed 4 LIT fr -> PINK at +100 ms -> the X HELD the WHOLE bar, aperture pumping on the kicks",
     ticks="hand-authored ON the kicks: slots 0.7, 3.2(wub), 4.1, 5.5, 6.8, 8.7, 9.5, 10.8 - the kick is the sub (the 14.17 kick and the 12.05 colour stab share the beat-4 word)",
     gestures="white_hit, 8 Hz stab (beat 3), RED colour stab (beat 4 - the r2 word keeps the X), black stab (13.3), UN-CROSS begins on the pickup snare",
     bed="void dark (state) -> movers 0.25 + scatter_chase + pose auto; ceiling WHITE POP + beat_bloom, rests 0.10; triangle 0.25 + dips; hue ember",
     why="Rank 2's bar-1 word is the HELD cross: nothing moves the X for a whole bar, the aperture pumps on it, beat 4 is a colour stab instead of a jump; the un-cross is bar 2's first beat")
for b in range(35, 43):
    plan(b, section="drop1b (r2)",
         statement={35: "UN-CROSS (from the pickup) -> MIRROR x 0.35 y 0.92 on beat 2", 36: "CANON (R an 8th late) for 4 bars, x 0.28, pink", 37: "beat 3: FAN PAIR (swap in the 99.3 gap), y 0.62", 38: "RED (colour event), x 0.40; L/R split flip per 2 beats (38-39)",
                    39: "x 0.44, size 0.66 (the roll tightens the room)", 40: "HERO: two-plane SHEET (line mirror 0.35/0.65) + seg-8 gradient (swap in the dark)", 41: "planes drop to y 0.40", 42: "tail: one plane, pink, small"}.get(b, "held"),
         ticks=("every unanswered cluster on the sound: wub -> size (5 levels), snare -> chop (an uneven cycle), kick -> x punch >= 0.15; R an 8th late under canon" if b < 42 else "4 quarter gate stabs + aperture steps down"),
         gestures={35: "black stab (kick 12.05)", 36: "FLYOVER across the band (beat 3)", 37: "hiding window in the gap (99.35), WIPE-THROUGH (pushed kick), black stab", 38: "8 Hz stab (beat 3)", 39: "the hiding window opens on the last snare",
                   40: "STAIRS 0.15 -> 0.55 (beat 3)", 41: "8 Hz stab, black stab (last 8th)", 42: "-"}.get(b, "-") + (" · rest in the gap" if b < 41 else ""),
         bed=("movers DIP chase (3-beat cycle) + scatter_chase/line_wave; ceiling rests 0.10, follows the LEAD; triangle heartbeat" if b < 40 else "bed DUCKED (state) under the gradient hero" if b < 42 else "bed decays with the music"),
         why={35: "the kick-driven variant: the aperture answers the kick because the bass patch is gone; the X opens on bar 2's downbeat", 36: "canon is the pair's signature rhythmic move, reserved for rank >= 2 - FOUR bars of it, measurable",
              37: "the fan pair is the drop's visible 'something changed', hidden in the music's own gap; bar 4 = the wipe", 38: "the 4-bar colour event + the per-2-beat split (r2 word)", 39: "the roll tightens the geometry",
              40: "depth after width: two planes, not one stack - and the gradient, one bank, drop body only; the bed ducks", 42: "exit: four quarter stabs then the cut on the downbeat of 43"}.get(b, "change something every 2 bars"))

# ══════════════════════════════════════════════════════════════════════
# BREAKDOWN  bars 43-52   (P2-1: the breaths on the real pauses)
# ══════════════════════════════════════════════════════════════════════
T43, T48 = tb(43), tb(48)
lstep(B(43), "EXIT: the music cuts (114.665) - lasers cut to black ON the downbeat and stay out 13.3 s (the silence the arrival needs)",
      "lit", 0, round((T48 - T43 + 0.03) * 1000.0, 1))
cue(B(43), "bed hue voltage under the coming cyan", "look", "palette", {"name": "voltage"})
cue(B(43), "bed: movers silhouette (sky) for the Watts passage", "movers", "pose", {"name": "sky"})
cue(B(43), "bed: movers breakdown drift", "movers", "program", {"name": "breakdown_drift"})
cue(B(43), "bed: ceiling embers", "ceiling", "program", {"name": "embers"})
dim_state(B(43), "ceiling", 0.25, "bed: ceiling dim back to 0.25 after the drop (the pattern below holds it dark 2 beats)")
pattern(B(43), "bed: movers hold 2 beats dark with the cut, then a low bed", "movers", 1, 1, {"dim": {"base": 0.0, "hit": 0.12, "steps": "0-------x-------"}})
pattern(B(43), "bed: ceiling dark 2 beats, then embers at 0.10", "ceiling", 1, 1, {"dim": {"base": 0.0, "hit": 0.10, "steps": "0-------x-------"}})
onset_lane(B(44), "bed: the triangle is the voice - one syllable in four", "triangle", 8, "vocal", {"dim": {"base": 0.04, "hit": 0.22, "steps": "x.6."}})
for tp in (119.58, 122.67, 128.0, 134.86, 138.39):
    cue(T(tp - 0.05), "bed: movers swell on the sentence pause at %.2f (the real cadence)" % tp, "movers", "step", {"dim": "dim", "value": 0.20, "dur_ms": 700})
pattern(B(44), "bed: ceiling breathes once per bar under the monologue", "ceiling", 2, 4,
        {"dim": {"base": 0.04, "hit": 0.12, "steps": bars_str("x---------------", "6---------------")}})
state(B(48), "KEEPER (shape): 128.001 - after 13 s of laser silence one cyan line arrives, thin (0.21) and low; the palette turns to Watts cyan",
      unit="both", lit=True, pattern="line", color="c1", size=0.21, x=0.5, y=0.40, angle=0.0, wave=0.10, flow=0.0, symmetry="unison", palette="watts")
pattern(B(48), "the arrival is a write-on: size 0.10 -> 0.40 over two beats (CH16 is bench-blocked, so the aperture draws it)",
        "lasers", 1, 1, {"size": {"unit": "both", "base": 0.21, "hit": 0.40, "env": [0, 6, 12], "steps": ".3-6--x-........"}})
state(B(48, 8), "the arrival has drawn in: statement size 0.40 holds it", unit="both", size=0.40)
lstep(T(134.86), "breath: the line thins on the sentence pause at 134.86 (the real pause, not 131.6)", "size", 0.24, 900, env=[4, 20, 12])
lstep(T(138.0), "handover: the beams out for the last word (138.0 -> 138.70, the 138.39 pause) - hides the change to fans", "lit", 0, 700)
for b in range(43, 52):
    plan(b, section="breakdown",
         statement={43: "CUT to black on the downbeat; dark 13.3 s", 48: "ARRIVAL 128.001: cyan LINE, y 0.40, draws in over 2 beats"}.get(b, "dark" if b < 48 else "cyan line held"),
         ticks="-", gestures={50: "breath at 134.86 (size dip on the real sentence pause)", 51: "beams out for the last word (138.0)"}.get(b, "-"),
         bed="movers sky silhouette + breakdown_drift, swells on the 5 real pauses (119.58, 122.67, 128.0, 134.86, 138.39); ceiling embers breathing; triangle = the voice (vocal 1/4)",
         why="Breakdown/speech: <= 1 laser ev/bar by law; the laser silence is what makes the arrival an event; the bed is choreographed to the Watts sentences' real pauses, not a clock")

# ══════════════════════════════════════════════════════════════════════
# RETURN  bars 52-60  (groove)  palette watts
# ══════════════════════════════════════════════════════════════════════
state(B(52), "statement: the music returns (138.664) - FAN PAIR mirror, cyan, small, y 0.62", unit="both",
      lit=True, pattern="fan", color="c1", size=0.42, x=0.26, y=0.62, angle=0.0, wave=0.0, symmetry="mirror")
onset_lane(B(52), "tick: the bass thickens the fans (wub -> size, two notes in five)", "lasers", 7.75, "wub",
           {"size": {"unit": "both", "base": 0.42, "hit": 0.66, "env": [0, 3, 8], "steps": "x..6."}})
state(B(54), "statement: the fans lift to y 0.92 for the flyover", unit="both", y=0.92)
gesture(B(54, 8), "gesture: FLYOVER across the band (0.92 -> 0.05)", "flyover", beats=2.0, to=0.05)
lstep(B(55, 12), "dark beat per phrase", "lit", 0, 667)
state(B(56), "statement: blue, the pair narrows to x 0.32, y 0.62", unit="both", color="c2", x=0.32, y=0.62)
gesture(B(57, 8), "gesture: cyan stab (4 frames)", "color_snap", color="c1", frames=4)
gesture(B(58, 12), "gesture: STAIRS - the pair walks in 0.06 -> 0.46 over 2 beats", "stairs", beats=2.0, steps=8, **{"from": 0.06, "to": 0.46})
lstep(B(59, 12), "dark beat before the build (hides the change to the wide fan)", "lit", 0, 667)
cue(B(52), "bed: movers back to the program (pose auto)", "movers", "pose", {"name": "auto"})
cue(B(52), "bed: movers phrase fan", "movers", "program", {"name": "phrase_fan"})
cue(B(52), "bed: ceiling starfield", "ceiling", "program", {"name": "starfield"})
pattern(B(52), "bed: movers off-beat dip chase (and back)", "movers", 2, 4,
        {"dim": {"base": 0.25, "hit": 0.08, "steps": bars_str("..x_......6_....", "......x_......6_")}},
        vary={"cycle": ["A", "B", "A", "B"], "B": {"lanes": {"dim": {"steps": bars_str("..4_......x_....", "......4_......x_")}}}})
pattern(B(52), "bed: ceiling on 1 and 3 (a beat each)", "ceiling", 2, 4, {"dim": {"base": 0.06, "hit": 0.25, "steps": bars_str("x---_...6---_...", "7---_...x---_...")}})
pattern(B(52), "bed: triangle sub pulse (two beats, then back)", "triangle", 4, 2,
        {"dim": {"base": 0.05, "hit": 0.25, "steps": bars_str("x-------_.......", "6-------_.......", "8-------_.......", "5-------_.......")}})
for b in range(52, 60):
    plan(b, section="return", statement={52: "FAN PAIR mirror cyan 0.42 (music returns)", 54: "y 0.92", 56: "blue, x 0.32, y 0.62"}.get(b, "held"),
         ticks="wub -> size (2/5)", gestures={54: "FLYOVER across the band (b16 8)", 55: "dark beat", 57: "cyan stab", 58: "STAIRS 0.06 -> 0.46", 59: "dark beat"}.get(b, "-"),
         bed="movers phrase_fan + off-beat dip chase; ceiling starfield 1/3; triangle sub pulse",
         why="Groove: 1-4 ev/bar; the pair returns with the bass; the second groove differs from the first (fans vs line, cyan vs blue)")

# ══════════════════════════════════════════════════════════════════════
# BUILD 2  bars 60-67.88   a DIFFERENT shape: wide-fan carrier -> the pair converges -> descends only in the gated bar
# ══════════════════════════════════════════════════════════════════════
state(B(59, 15), "statement: build 2 opens on a WIDE FAN (geo 158) - not build 1's fan pair - blue, x 0.25, y 0.70 (the swap hides in the dark beat)",
      unit="both", lit=True, pattern="wide_fan", size=0.52, x=0.25, y=0.70, color="c2", angle=0.0, symmetry="mirror")
onset_lane(B(60), "tick: the drum re-entry roll (bar 60) - five of its seven kicks a stab, and the gated kick of bar 67 (so the lane's gap histogram is the kick's own, not a clock's)", "lasers", 7.05, "kick",
           {"size": {"unit": "both", "base": 0.52, "hit": 0.88, "env": [0, 2, 5], "steps": "x.x.xxxx"}})
onset_lane(B(60), "tick: the bass nudges the fan (wub -> x, 0.2 steps) through the roll", "lasers", 0.6, "wub", {"x": {"unit": "both", "range": [0.20, 0.40], "steps": "0ff0"}})
onset_lane(B(61), "tick: the bass nudges the fan again in bars 61-63 (wub -> x)", "lasers", 2.7, "wub", {"x": {"unit": "both", "range": [0.20, 0.40], "steps": "f00f"}})
gesture(B(60, 10), "gesture: WIPE-THROUGH into bar 61 (the hole after the roll is filled by the two heads crossing)", "wipe_through", beats=1.0, span=0.4)
black(B(60, 14), "bar 60: black stab hides the wipe's snap back")
onset_lane(B(61), "tick: the LEAD thickens the fan (lead -> size, three notes in four) - build 2 adds the lead", "lasers", 2.75, "lead",
           {"size": {"unit": "both", "base": 0.52, "hit": 0.78, "env": [0, 2, 5], "steps": "x77."}})
gesture(B(61, 0), "gesture: angle sweep to 40 deg over a bar - the wide fan ARRIVES tilted on bar 62", "angle_sweep", bars=1.0, to=0.22)
state(B(62), "statement: the tilt holds, CYAN, y 0.92", unit="both", angle=0.22, color="c1", y=0.92)
gesture(B(62, 8), "gesture: FLYOVER across the band (the OTHER build's gesture, now 50 bytes)", "flyover", beats=2.0, to=0.05)
state(B(63), "statement: blue again, y 0.70 - the counter-tilt over bar 63", unit="both", color="c2", y=0.70)
gesture(B(63, 0), "gesture: the tilt sweeps back toward flat over bar 63 (arrives flat for the pair)", "angle_sweep", bars=1.0, to=0.03)
lstep(B(63, 12), "dark beat: hides the change to the fan pair", "lit", 0, 680)
state(B(63, 14), "statement: the FAN PAIR (edge 51), mirror, x 0.25, y 0.80, flat, blue - it will CONVERGE over bars 64-66 to a vertical pair",
      unit="both", lit=True, pattern="fan", color="c2", size=0.55, x=0.25, y=0.80, angle=0.0, symmetry="mirror")
onset_lane(B(64), "tick: snare roll -> alternating gate chops (2 in 3)", "lasers", 3, "snare", {"gate": {"unit": "alt", "ms": 50, "steps": "x.x"}})
onset_lane(B(64), "tick: the bass thickens the pair (wub -> size)", "lasers", 2, "wub", {"size": {"unit": "both", "base": 0.55, "hit": 0.82, "env": [0, 2, 6], "steps": "x.9"}})
onset_lane(B(64), "tick: the lead shifts the pair sideways (lead -> x, 0.16, one note in three) - bar 64; bar 65 is the stairs'", "lasers", 0.95, "lead",
           {"x": {"unit": "both", "range": [0.25, 0.41], "steps": "f.0."}})
state(B(65), "statement: the pair converges - x 0.33 (bar -3: 0.25 -> 0.35 over the bar, the brief's convergence)", unit="both", x=0.33)
gesture(B(65, 0), "gesture: STAIRS - the pair steps in 0.08 -> 0.48 over 2 beats (mirror converge scan, 51 bytes)", "stairs", beats=2.0, steps=8, **{"from": 0.08, "to": 0.48})
state(B(65, 12), "statement: colour desaturates - CYAN; x 0.38", unit="both", color="c1", x=0.38)
pattern(B(66), "bar -2: the pair thins 0.55 -> 0.40 on the off-beats", "lasers", 1, 1,
        {"size": {"unit": "both", "base": 0.40, "hit": 0.55, "env": [0, 3, 6], "steps": "..x...7...4...1."}})
state(B(66, 8), "statement: x 0.44 - nearly vertical, the pair is one narrow V", unit="both", x=0.44)
pattern(B(67), "KEEPER bar 67 (178.663, bass gated): the pair DESCENDS 0.80 -> 0.35 per 8th over beats 1-2",
        "lasers", 1, 1, {"y": {"unit": "both", "range": [0.35, 0.80], "steps": "f.c.9.6.3......."}})
burst(B(67, 0), "bar -1: 16th burst 1 (6 Hz, 0.5 s) - it STROBES", hz=6.0, ms=500)
burst(B(67, 4), "bar -1: 16th burst 2 (6 Hz, 0.5 s)", hz=6.0, ms=500)
lstep(B(67, 0), "bar -1: white stab (4 frames) under burst 1", "color", "white", 100)
lstep(B(67, 4), "bar -1: white stab (4 frames) under burst 2", "color", "white", 100)
state(T(179.850), "KEEPER 179.850: the beams NARROW for the last spoken line (size 0.24, blue) - the emotional pivot", unit="both", size=0.24, color="c2")
lstep(T(180.45), "r3 PRE-HIT FLASH: 2 frames of white just before the laser void", "color", "white", 50)
V2 = 180.585
T2 = 181.335
lstep(T(V2), "the laser void: beams out from 180.585 to 181.325 (> 1 beat); the bar-68 scene hides inside it", "lit", 0, round((T2 - V2 - 0.010) * 1000, 1))
dim_state(T(V2), "movers", 0.0, "the void: movers dark (state) from the laser void on")
dim_state(T(V2), "ceiling", 0.0, "the void: ceiling dark (state)")
dim_state(T(V2), "triangle", 0.0, "the void: triangle dark (state)")
cue(T(181.013), "KEEPER 181.013: the 0.32 s hard lowpass gate - the ROOM goes black on it (the instant is the keeper; the hold releases 100 ms before the slam)", "room", "hold", {"carrier": "blackout"}, dur=0.22)
cue(B(60), "bed: movers prism rake", "movers", "program", {"name": "prism_rake"})
cue(B(60), "bed: ceiling charge (the riser program carries the ceiling; no echo lane in build 2)", "ceiling", "program", {"name": "charge"})
pattern(B(60), "bed: movers off-beat dip chase (and back)", "movers", 2, 2, {"dim": {"base": 0.25, "hit": 0.08, "steps": bars_str("..x_............", "......6_..x_....")}})
pattern(B(64), "bed: movers freeze on focus for the last 4 bars (released at the slam)", "movers", 1, 1, {"pose": {"tokens": {"f": "focus"}, "steps": "f..............."}})
pattern(B(64), "bed: movers step down 0.25 -> 0.12 (the approach subtracts)", "movers", 3, 1,
        {"dim": {"base": 0.12, "hit": 0.25, "steps": bars_str("x-------8-------", "6-------4-------", "2-------1-------")}})
pattern(B(64), "bed: ceiling 0.25 -> 0.08 over the last 4 bars", "ceiling", 3, 1,
        {"dim": {"base": 0.08, "hit": 0.25, "steps": bars_str("x---------------", "6---------------", "3---------------")}})
pattern(B(60), "bed: triangle decays with the starved low band (levels; the first hit returns)", "triangle", 4, 2,
        {"dim": {"base": 0.03, "hit": 0.25, "steps": bars_str("x-------_.......", "8---------------", "6---------------", "4---------------")}})
cue(T(179.850), "KEEPER 179.850: movers dim to 0.12 for the last line", "movers", "dim", {"level": 0.12})
cue(T(179.850), "KEEPER 179.850: ceiling dims to 0.08", "ceiling", "dim", {"level": 0.08})
cue(T(179.850), "KEEPER 179.850: triangle out - the voice alone", "triangle", "dim", {"level": 0.0})
for b in range(60, 68):
    plan(b, section="build2",
         statement={60: "WIDE FAN mirror blue x 0.25 y 0.70 (drums re-enter; a different carrier from build 1)", 62: "tilt 40 deg, cyan, y 0.92", 63: "blue, y 0.70, tilt sweeps back flat; beat 4: FAN PAIR y 0.80",
                    65: "the pair CONVERGES: x 0.33 -> 0.38, cyan", 66: "x 0.44 - one narrow V", 67: "bar 67: the pair DESCENDS; 179.850 narrows to 0.24"}.get(b, "held"),
         ticks=("kick roll -> size; wub -> x (0.2)" if b == 60 else "lead -> size; wub -> x" if b < 64 else "snare roll -> alt gate; wub -> size; lead -> x shifts" if b < 67 else "hand-authored"),
         gestures={60: "WIPE-THROUGH (b16 10) + black stab", 61: "angle sweep to 40 deg", 62: "FLYOVER across the band", 63: "counter angle sweep back to flat + dark beat", 65: "STAIRS 0.08 -> 0.48 (converge)", 66: "size thinning",
                   67: "2 x 0.5 s bursts + white stabs, pre-hit flash 180.45, VOID 180.585 (bed dark as state), blackout 181.013 (0.22 s)"}.get(b, "-"),
         bed=("movers prism_rake + dip chase; ceiling charge; triangle decays" if b < 64 else "movers frozen on focus, dims 0.25 -> 0.12; ceiling -> 0.08; at 179.850 dims 0.12/0.08/0 (KEEPER); 180.585 all dark"),
         why="Build 2 is a different SHAPE: a wide-fan carrier that tilts and flies, then a fan pair that CONVERGES to a narrow V over 64-66 and descends only in the gated bar 67; the crux (179.850 -> 181.013 -> 181.335) is kept verbatim; the r3 pre-hit flash is the saved word")

# ══════════════════════════════════════════════════════════════════════
# DROP 2  181.335 -> bar 76  rank 3   palette venom (c1 green, c2 pink) - TOXIC, not the build's blue
# ══════════════════════════════════════════════════════════════════════
SZ2 = [0.72, 0.76, 0.80, 0.84, 0.88, 0.92, 0.95, 0.98]
state(T(181.168), "DROP 2 scene, built BEHIND the dark window: CROSSED fans (held through beat 1), PINK, size 0.70, palette venom",
      unit="both", lit=True, pattern="fan", color="c2", size=0.70, x=0.25, y=0.60, angle=0.0, wave=0.0, flow=0.0, symmetry="crossed", palette="venom")
gesture(T(T2), "IMPACT DROP 2 (181.335, the biggest slam): WHITE crossed hit, 4 LIT frames, size 1.0", "white_hit", frames=4, crossed=True, size=1.0)
state(T(T2 + 0.100), "+100 ms: colour snap - GREEN arrives (the build was blue/cyan/white: this is the arrival of a NEW colour)", unit="both", color="c1")
gesture(T(tb(68, 4)), "beat 2: UN-CROSS over one beat (0.40 span)", "uncross", beats=1.0, span=0.40)
size_stab(T(on("wub", 68, 0.9)), "tick: wub 9 (slot 0.9) under the X", 0.93, 150, [0, 1, 5], onsets="wub")
size_stab(T(on("wub", 68, 5.5)), "tick: wub x (slot 5.5)", 0.97, 150, [0, 1, 5], onsets="wub")
size_stab(T(on("wub", 68, 6.8)), "tick: wub x (slot 6.8)", 0.99, 150, [0, 1, 5], onsets="wub")
state(T(tb(68, 8)), "beat 3: the un-cross lands - MIRROR x 0.35", unit="both", symmetry="mirror", x=0.35)
gesture(T(on("wub", 68, 8.2)), "beat 3 word (r3): L SOLO on the first wub of the pair (R dark half a beat) - bar 68 has no snare, so the stab is an alternation", "solo", unit="L", beats=0.5)
size_stab(T(on("wub", 68, 8.2)), "tick: wub 7 (slot 8.2) - on L alone", 0.81, 150, [0, 1, 5], onsets="wub")
size_stab(T(on("wub", 68, 9.4)), "tick: wub x (slot 9.4)", 0.985, 150, [0, 1, 5], onsets="wub")
gesture(T(on("wub", 68, 10.8)), "... R SOLO on the wub at 10.8 (L dark half a beat)", "solo", unit="R", beats=0.5)
size_stab(T(on("wub", 68, 10.8)), "tick: wub x (slot 10.8) - on R alone", 0.965, 150, [0, 1, 5], onsets="wub")
lstep(T(on("wub", 68, 12.2)), "beat 4: x JUMP 0.35 -> 0.17 outward on the wub (the yflip substitute)", "x", 0.17, 150, onsets="wub")
size_stab(T(on("wub", 68, 12.2)), "tick: wub 7 (slot 12.2) with the jump", 0.825, 150, [0, 1, 5], onsets="wub")
black(T(on("wub", 68, 14.1)), "and-of-4: BLACK STAB on the wub")
size_stab(T(on("wub", 68, 14.1)), "tick: wub x (slot 14.1) under the black", 0.945, 150, [0, 1, 5], onsets="wub")
bar1_bed(T2, "drop2", "down_matrix", "shockwave", pal="aurora")
state(T(on("wub", 69, 2.1)), "statement bar 2: CARRIER A on the first bass note - fans wide and HIGH (x 0.25, y 0.92, 0.72), green", unit="both", x=0.25, y=0.92, size=0.72, color="c1")
gesture(T(on("wub", 69, 8.5)), "gesture bar 2: FLYOVER across the band (0.92 -> 0.05 -> 0.92) on the wub", "flyover", beats=2.0, to=0.05)
state(T(on("kick", 70, 0.7)), "statement bars 70-71: CARRIER C - the SCISSOR (opposed, spin 0.10), size 0.66, y 0.60, x 0.30 - the r3 hero; bed ducks", unit="both",
      symmetry="opposed", spin={"v": 0.10, "ccw": False}, size=0.66, y=0.60, x=0.30)
burst(T(on("snare", 70, 8)), "gesture bar 3: 8 Hz stab on the snare under the scissor")
gesture(T(on("wub", 70, 5.53)), "bar 3: R SOLO on the wub at 5.53 (L dark a third of a beat) under the scissor", "solo", unit="R", beats=0.34)
gesture(T(on("snare", 71, 8)), "gesture bar 4: WIPE-THROUGH - the blades travel through each other", "wipe_through", beats=1.0, span=0.4)
black(T(on("snare", 71, 12)), "bar 4 beat 4: black stab hides the wipe's snap back")
gesture(T(on("snare", 71, 14.65)), "bar 4: PINK stab (4 frames) on the pushed snare (slot 14.65)", "color_snap", color="c2", frames=4)
state(T(on("kick", 72, 0)), "statement bar 5: COLOUR EVENT - PINK; MIRROR, spin off, wide fans 0.74 at y 0.60, x 0.22", unit="both",
      symmetry="mirror", spin={"v": 0.0, "ccw": False}, angle=0.0, size=0.74, y=0.60, x=0.22, color="c2")
gesture(T(on("kick", 72, 4)), "gesture bar 5: STAIRS - the pair scans 0.06 -> 0.46 over 2 beats", "stairs", beats=2.0, steps=8, **{"from": 0.06, "to": 0.46})
SW2 = on("kick", 74, 0) - 0.02
swap_window(SW2, 0.680, tb(74, 3.55), "HERO bars 74-75 (inside the dark): the CROSSED X on the WIDE FAN (geo 158), green, size 0.76, y 0.92 - the downbeat is dark, the X slams on the 2",
            pattern="wide_fan", symmetry="crossed", x=0.25, y=0.92, size=0.76, color="c1", angle=0.0)
burst(T(on("snare", 74, 8)), "gesture bar 7: hero-bar snare stab, 8 Hz")
black(T(on("kick", 74, 16)), "bar 7: black stab on the last kick before the break")
FRZ2 = 200.477
gesture(T(FRZ2), "FREEZE: the vocal break inside drop 2 (200.477) - the diagnosis's dead laser_dark becomes a real freeze, 0.82 s; the snare fill pulls the beams back", "freeze", beats=(201.30 - FRZ2) / BEAT)
W = emit_ride("drop2", tb(69), FRZ2, sizes=SZ2,
              x_busy=[(on("snare", 71, 8), tb(71, 12)), (on("kick", 72, 4), tb(72, 12))],
              quiet_kick=0.30, quiet_wub=0.35, gate_start=0, budget=48, snare_cycle="xcxxc", punch=(0.18, -0.18, 0.22, -0.15, -0.20),
              gate_busy=[(on("snare", 70, 8), on("snare", 70, 8) + 0.40), (on("snare", 74, 8), on("snare", 74, 8) + 0.40)],
              dark_spans=[(SW2, SW2 + 0.68)])
emit_rests("drop2", tb(69), tb(73), W, solo_first="L", prefer_solo=True, avoid=[(SW2 - 0.1, SW2 + 0.8)])
W = emit_ride("drop2-fill", 201.30, 202.20, sizes=SZ2, x_busy=[], gate_start=0)
lstep(T(202.20), "VOID before 2B: the beams hold their breath (202.20 -> 202.727, 2 sixteenths+); the 2B scene is the wide fan already, so the void is the music's own last gap", "lit", 0, 517)
accent(T(202.501), "KEEPER 202.501: the pickup 16th - the ceiling answers while the beams are out (0.3 s, so the pickup + slam pops stay inside one 0.6 s exemption)", "white_pop", ["ceiling"], 300)
dim_state(T(202.20), "movers", 0.0, "VOID before 2B: movers dark (state)")
dim_state(T(202.20), "triangle", 0.0, "VOID before 2B: triangle dark (state)")
dim_state(T(202.20), "ceiling", 0.0, "VOID before 2B: ceiling dark (state) - the 202.501 pop is the exemption")
ride_bed(69, 1)
hero(70, 2, "SCISSOR hero bars 70-71", sparse=True)
ride_bed(72, 2)
hero(74, 2, "hero X bars 74-75", led="starfield", sparse=True)
cue(B(72), "bed: movers centre bloom for the two-colour ride", "movers", "program", {"name": "center_bloom"})
cue(B(72), "bed: ceiling beat_bloom (program change every <= 4 bars)", "ceiling", "program", {"name": "beat_bloom"})
pattern(T(200.477), "bed: the vocal break - the ceiling takes the snare fill the lasers froze on (one fast voice)", "ceiling", 1, 1,
        {"dim": {"base": 0.08, "hit": 0.25, "steps": "....x_.........."}})
plan(68, section="drop2 (r3)", statement="scene CROSSED pink fans (behind the gate) -> pre-hit flash 180.45 -> WHITE crossed 4 LIT fr at 181.335 -> GREEN +100 ms -> un-cross beat 2 -> mirror beat 3",
     ticks="hand-authored ON the wub roll: slots 0.9, 5.5, 6.8, 8.2 (L solo), 9.4, 10.8 (R solo), 12.2 (jump), 14.1 (black)",
     gestures="white_hit, UN-CROSS, L/R SOLO alternation on the wub pair (beat 3 - the r3 word; bar 68 has no snare), x jump outward (beat 4), black stab (and-of-4)",
     bed="void dark (state) from 180.585 -> movers 0.25 + down_matrix + pose auto; ceiling WHITE POP + shockwave, rests 0.10; triangle 0.25; hue aurora",
     why="Rank 3: the pre-hit flash, the held cross and the solo alternation - strictly more events and primitives than 1B; GREEN out of a blue build is the arrival of colour")
for b in range(69, 76):
    plan(b, section="drop2 (r3)",
         statement={69: "CARRIER A: fans wide + HIGH (y 0.92), green", 70: "CARRIER C: SCISSOR (opposed spin 0.10), bed 0.10", 72: "PINK (colour event); MIRROR wide 0.74 x 0.22", 73: "held (pink)",
                    74: "HERO: CROSSED X on the WIDE FAN, y 0.92 (swap in the dark downbeat), bed 0.10"}.get(b, "held"),
         ticks="every unanswered cluster on the sound: wub -> size (8 levels), snare -> chop (an uneven cycle), kick -> x punch >= 0.15" if b < 75 else "ticks to 200.477, FREEZE 0.82 s, the snare fill pulls the beams back (201.3-202.2)",
         gestures={69: "FLYOVER across the band (wub 8.5)", 70: "8 Hz stab, R solo (5.53)", 71: "WIPE-THROUGH (beat 3) + black stab (beat 4), pink stab (14.65)", 72: "STAIRS 0.06 -> 0.46", 73: "-", 74: "8 Hz stab, black stab (last kick)",
                   75: "FREEZE 200.477; VOID 202.20 (bed dark as state); pickup pop 202.501 (ceiling)"}.get(b, "-") + (" · rest in the gap" if b < 75 else ""),
         bed=("bed DUCKED (state) under the scissor" if b in (70, 71) else "bed DUCKED (state) under the hero X" if b in (74, 75) else "movers DIP chase (3-beat cycle) + down_matrix/center_bloom; ceiling rests 0.10, follows the LEAD; triangle heartbeat"),
         why={70: "the scissor is the between-drops wow, reserved for rank 3; the bed ducks so the blades read", 71: "bar 4 = the wipe, through the scissor", 72: "carrier order rotated vs drop 1; the 4-bar colour event: PINK after four bars of green (the r3 two-colour ride: green 68-71, pink 72-73, green X 74)",
              74: "hero X before the break, on the WIDE fan (the drop's pattern swap) - the dark downbeat makes the X an arrival on the 2", 75: "speech break: freeze, the fill as the pickup, then the void the dragged slam needs"}.get(b, "ride: change something every 2 bars"))

# ══════════════════════════════════════════════════════════════════════
# DROP 2B  bar 76 (202.663) / slam 202.728  rank 4   palette inferno (c1 red, c2 yellow) - the RED callback
# ══════════════════════════════════════════════════════════════════════
T2B = 202.728
SZ2B = [0.71, 0.75, 0.79, 0.83, 0.87, 0.90, 0.93, 0.96, 0.99]
state(B(76), "DROP 2B scene, built behind the void: WIDE FAN (geo 158), CROSSED, yellow, size 0.80 - palette inferno",
      unit="both", lit=True, pattern="wide_fan", color="c2", size=0.80, x=0.25, y=0.55, angle=0.0, wave=0.0, flow=0.0, symmetry="crossed", palette="inferno")
gesture(T(T2B), "KEEPER 202.728: DROP 2B - the DRAGGED slam, 65 ms behind bar 76, WHITE crossed hit ON THE SOUND", "white_hit", frames=4, crossed=True, size=1.0)
state(T(T2B + 0.100), "+100 ms: colour snap - RED (the callback to drop 1's arrival)", unit="both", color="c1")
size_stab(T(on("wub", 76, 3.4)), "tick: wub 7 (slot 3.4)", 0.905, 150, [0, 1, 5], onsets="wub")
gesture(T(on("snare", 76, 4.6)), "beat 2 (on the syncopated snare 4.59): UN-CROSS over one beat", "uncross", beats=1.0, span=0.40)
burst(T(on("snare", 76, 4.6)), "tick: kick x + snare x (slot 4.6) - the FIRST 8 Hz stab, on the syncopated snare")
size_stab(T(on("wub", 76, 6.1)), "tick: wub x (slot 6.1)", 0.975, 150, [0, 1, 5], onsets="wub")
lstep(T(on("kick", 76, 6.5)), "tick: kick 7 (slot 6.5) - a chop on L (x is the un-cross's)", "gate", "chop", 50, unit="L", onsets="kick")
size_stab(T(on("wub", 76, 7.5)), "tick: wub x (slot 7.5)", 0.995, 150, [0, 1, 5], onsets="wub")
state(T(on("snare", 76, 8.8)), "beat 3 (on the second syncopated snare): the un-cross lands - CANON from here (r4: R replays L an 8th late), x 0.35", unit="both", symmetry="canon", canon_offset="1/8", x=0.35)
burst(T(on("snare", 76, 8.8)), "tick: kick x + snare x (slot 8.8) - the SECOND 8 Hz stab")
gesture(T(on("snare", 76, 8.8)), "tick: YELLOW stab (4 frames) under the second gate stab", "color_snap", color="c2", frames=4)
size_stab(T(on("wub", 76, 10.3)), "tick: wub x (slot 10.3)", 0.955, 150, [0, 1, 5], onsets="wub")
state(T(on("kick", 76, 10.8)), "split on the kick (slot 10.8): L yellow against R red", unit="L", color="c2")
size_stab(T(on("wub", 76, 11.7)), "tick: wub x (slot 11.7)", 0.985, 150, [0, 1, 5], onsets="wub")
lstep(T(on("snare", 76, 13.05)), "beat 4 (on the snare 13.05): x JUMP 0.35 -> 0.17 outward", "x", 0.17, 120, onsets="snare")
lstep(T(on("kick", 76, 14.3)), "and-of-4: the jump flips back in (x 0.47) under the black stab", "x", 0.47, 120, onsets="kick")
black(T(on("kick", 76, 14.3)), "and-of-4: BLACK STAB on the ghost kick")
size_stab(T(on("wub", 76, 15.3)), "tick: wub x (slot 15.3)", 0.965, 150, [0, 1, 5], onsets="wub")
bar1_bed(T2B, "drop2b", "ballyhoo", "shockwave", pal="ember", pop_ms=340)
state(T(on("snare", 77, 1.3)), "statement bar 2 (on the pushed snare): CANON holds; fans wide and HIGH (x 0.30, y 0.92, 0.70), red both", unit="both", size=0.70, color="c1", x=0.30, y=0.92)
burst(T(on("snare", 77, 5.5)), "gesture bar 2: 8 Hz stab on the syncopated snare (slot 5.5)")
black(T(on("kick", 77, 14.03)), "bar 2: black stab on the kick at 14.03")
gesture(T(on("wub", 77, 7.03)), "bar 2: YELLOW stab on the wub at 7.03 (both heads, 4 frames)", "color_snap", color="c2", frames=4)
pattern(B(78), "r4 L/R SPLIT FLIP: L goes yellow for 2 beats in 4 against R red - bars 78-79 (the 4-bar colour event)", "lasers", 1, 2,
        {"color": {"unit": "L", "tokens": {"a": "c2"}, "steps": "........a-------"}})
gesture(T(on("snare", 78, 2.25)), "gesture bar 3: FLYOVER across the band (0.92 -> 0.05) on the snare", "flyover", beats=2.0, to=0.05)
gesture(T(on("snare", 78, 6.46)), "bar 3: L SOLO on the snare at 6.46 (R dark a third of a beat)", "solo", unit="L", beats=0.34)
SW2B = on("snare", 78, 14.94)
swap_window(SW2B, 0.700, tb(79, 2.75), "statement bar 4 (inside the dark): the FAN PAIR (edge 51), still canon, x 0.34, y 0.62, yellow - lands on the bar-79 kick at slot 3.1",
            pattern="fan", x=0.34, y=0.62, size=0.66, color="c2")
gesture(T(on("snare", 79, 7.4)), "gesture bar 4: WIPE-THROUGH on the snare (slot 7.4) - the pair travels through each other (0.42 span)", "wipe_through", beats=1.0, span=0.42)
black(T(on("snare", 79, 11.66)), "bar 4: black stab on the snare hides the snap back")
burst(T(on("snare", 79, 13.85)), "bar 4: 8 Hz stab on the snare at 13.85 into bar 80")
burst(T(on("snare", 80, 1.3)), "gesture bar 5: 8 Hz stab on the bar-80 double snare")
lstep(T(214.73), "REST bar 80: both heads out 345 ms in the music's own gap (214.72-215.42, bar 80 beats 2-3)", "lit", 0, 345)
state(T(215.30), "statement bar 5 (after the rest): CARRIER A' callback - the FANS at half size with the seg-8 GRADIENT flowing, still canon, x 0.26, y 0.58 - on beat 3.5 of bar 80",
      unit="both", color="seg8", flow=0.28, size=0.46, x=0.26, y=0.58)
state(T(on("kick", 81, 0.8)), "statement bar 6: the gradient fans lift to y 0.70, x 0.30 (position every 2 bars)", unit="both", y=0.70, x=0.30)
gesture(T(on("kick", 81, 0.8)), "gesture bar 6 (P2-4): COUNTER angle sweep to 40 deg over the bar under the gradient (mirror = counter-sweep; re-keyed probe)", "angle_sweep", bars=1.0, to=0.22)
burst(T(on("snare", 81, 9.3)), "gesture bar 6: 8 Hz stab on the snare")
SW2B2 = on("snare", 82, 6) + 0.02
lstep(T(SW2B2), "REST bar 82: both heads out 345 ms in the music's own gap (6.0 -> 10.2)", "lit", 0, 345)
state(T(on("kick", 82, 10.2)), "HERO bars 82-83 (on the kick after the rest): the gradient fans at x 0.22, y 0.60, size 0.52, flat - wide and low under the duck", unit="both", x=0.22, y=0.60, size=0.52, angle=0.0)
black(T(on("snare", 82, 14.47)), "bar 7: black stab on the pushed snare")
gesture(T(on("wub", 83, 1.40)), "gesture bar 8 (on the wub at 1.40): STAIRS - the gradient fans scan 0.08 -> 0.48 over 2 beats", "stairs", beats=2.0, steps=8, **{"from": 0.08, "to": 0.48})
black(T(on("snare", 83, 15.42)), "bar 8: black stab on the last 8th before the exit")
burst(T(on("snare", 83, 11.19)), "bar 8: 8 Hz stab on the snare at 11.19")
gesture(T(on("wub", 83, 4.22)), "bar 8: YELLOW stab (4 frames) on the wub at 4.22, over the gradient", "color_snap", color="c2", frames=4)
state(B(84), "statement: the EXIT - mirror, RED, size 0.50, the gradient stops (the fans stay - no pattern change without a dark)", unit="both", symmetry="mirror", color="c1", flow=0.0, size=0.50, x=0.28)
for k, (lane, slot) in enumerate((("snare", 0.83), ("wub", 3.08), ("snare", 5.08), ("kick", 8.06))):
    black(T(on(lane, 84, slot)), "r4 FOUR-STAB EXIT %d/4: 2-frame cut on the %s (bar 84 slot %.1f)" % (k + 1, lane, slot))
for lane, slot, sz in (("snare", 2.24, 0.44), ("snare", 3.65, 0.40), ("wub", 6.47, 0.32), ("kick", 8.98, 0.28)):
    size_stab(T(on(lane, 84, slot)), "exit: the aperture steps down to %.2f between the stabs (slot %.1f)" % (sz, slot), sz, 120, [0, 1, 3], onsets=lane)
W = emit_ride("drop2b", tb(77), tb(84), sizes=SZ2B,
              x_busy=[(on("snare", 79, 7.4), tb(79, 11.6)), (on("wub", 83, 1.40), tb(83, 9.6))],
              quiet_kick=0.30, quiet_wub=0.35, gate_start=1, budget=52, snare_cycle="cxxcx", punch=(0.18, -0.18, 0.22, -0.15, -0.20, 0.16),
              dark_spans=[(SW2B, SW2B + 0.70), (214.73, 215.08), (SW2B2, SW2B2 + 0.345)],
              gate_busy=[(on("snare", b_, s_), on("snare", b_, s_) + 0.40) for b_, s_ in ((77, 5.5), (79, 13.85), (80, 1.3), (81, 9.3), (83, 11.19))])
emit_rests("drop2b", tb(77), tb(85), W, solo_first="R", prefer_solo=True, avoid=[(SW2B - 0.1, SW2B + 0.8), (214.60, 215.50), (SW2B2 - 0.1, SW2B2 + 0.5)])
state(B(85), "bar 85 (226.662): the outro speech begins over the tail - the beams narrow to 0.24", unit="both", size=0.24)
size_stab(T(on("kick", 85, 2)), "the last two kicks under the voice (226.99)", 0.36, 150, [0, 1, 5], onsets="kick")
size_stab(T(on("kick", 85, 5)), "... and 227.46", 0.32, 150, [0, 1, 5], onsets="kick")
T88 = tb(88)
lstep(T(227.950), "KEEPER 227.950: the music falls away under the voice - the lasers fall with it (dark until bar 88)", "lit", 0, round((T88 - 227.950 + 0.03) * 1000.0, 1))
ride_bed(77, 5, follow="lead")
hero(82, 2, "under the gradient callback", led="row_tide")
cue(B(80), "bed: movers prism rake under the gradient", "movers", "program", {"name": "prism_rake"})
cue(B(80), "bed: ceiling depth_wave (program change every <= 4 bars)", "ceiling", "program", {"name": "depth_wave"})
pattern(B(84), "bed: exit - movers decay with the last hits", "movers", 1, 1, {"dim": {"base": 0.04, "hit": 0.22, "steps": ".x.8.6..4......."}})
pattern(B(84), "bed: exit - ceiling decays", "ceiling", 1, 1, {"dim": {"base": 0.04, "hit": 0.20, "steps": ".x...6..3......."}})
pattern(B(84), "bed: exit - triangle decays", "triangle", 1, 1, {"dim": {"base": 0.03, "hit": 0.20, "steps": ".x......4......."}})
plan(76, section="drop2b (r4)", statement="scene WIDE FAN CROSSED yellow (behind the void) -> WHITE crossed 4 LIT fr ON THE SOUND 202.728 -> RED +100 ms -> un-cross on the syncopated snare (4.6) -> CANON from the second snare (8.8) -> L yellow split (10.8)",
     ticks="hand-authored ON the syncopated kick/wub/snare: slots 3.4, 4.6 (burst), 6.1, 6.5 (chop), 7.5, 8.8 (burst + yellow), 10.3, 11.7, 13.05 (jump), 14.3 (flip-back + black), 15.3",
     gestures="white_hit, UN-CROSS, TWO 8 Hz stabs on the syncopated snares, yellow stab, x jump + flip-back, black stab",
     bed="void dark (state) -> movers 0.25 + ballyhoo + pose auto; ceiling WHITE POP + shockwave (the 202.501 pickup pop was the call), rests 0.10; triangle 0.25; hue ember",
     why="Rank 4: the hit is authored to the dragged onset, not the grid; the canon begins inside bar 1; two real bursts on the syncopation; more events and primitives than drop 2")
for b in range(77, 86):
    plan(b, section="drop2b (r4)",
         statement={77: "CANON holds; fans wide + HIGH (y 0.92), red", 78: "L yellow 2 beats in 4 against R red (78-79, the colour event)", 79: "FAN PAIR canon x 0.34 y 0.62 yellow (swap in the dark)", 80: "beat 3.5: CARRIER A' callback - fans + seg-8 gradient, half size (change hidden in the 214.7 gap)",
                    81: "y 0.70, x 0.30", 82: "HERO: the gradient fans wide and low (x 0.22, y 0.60), bed 0.10", 84: "EXIT: mirror red 0.50", 85: "226.662 the voice: beams narrow to 0.24; 227.950 CUT"}.get(b, "held"),
         ticks=("every unanswered cluster on the sound: wub -> size (9 levels), snare -> chop (an uneven cycle), kick -> x punch >= 0.15 - R an 8th late under canon" if b < 84 else
                "THE FOUR-STAB EXIT: 2-frame cuts on the music's last four hits, the aperture stepping down between them" if b == 84 else "two last kicks as small stabs"),
         gestures={77: "8 Hz stab (slot 5.5), yellow stab (wub 7.03), black stab (kick 14.03)", 78: "FLYOVER across the band, L solo (6.46), hiding window from the snare 14.94", 79: "WIPE-THROUGH (slot 7.4) + black stab, 8 Hz stab (13.85)", 80: "8 Hz stab (the double snare), rest in the gap (214.73)", 81: "COUNTER angle sweep to 40 deg, 8 Hz stab",
                   82: "rest in the gap, black stab", 83: "STAIRS 0.08 -> 0.48 (wub 1.40), yellow stab (wub 4.22), 8 Hz stab (11.19), black stab (last 8th)", 84: "THE EXIT (4 cuts + 4 aperture steps)", 85: "the cut at 227.950 (KEEPER)"}.get(b, "-") + (" · rest in the gap" if b < 83 else ""),
         bed=("bed DUCKED (state) under the gradient" if b in (82, 83) else "decays with the music" if b >= 84 else "movers DIP chase (3-beat cycle) + ballyhoo/prism_rake; ceiling rests 0.10, follows the LEAD; triangle heartbeat"),
         why={77: "canon for 8 bars is the r4 reserved word - on a triplet-leaning syncopated section the echo IS the rhythm", 79: "bar 4 = the pattern swap + the wipe", 80: "the callback carrier with the gradient, hidden in the music's own gap - nothing shared with drop 2 for more than 4 bars",
              81: "the lost word: a counter-sweep under the gradient (P2-4)", 84: "the exit: the rig says goodbye on the music's last hits, then hands to the voice", 85: "the outro falls with the music at 227.950 - an omission as a gesture, kept"}.get(b, "ride: the syncopation is answered on its own onsets"))

# ══════════════════════════════════════════════════════════════════════
# OUTRO SPEECH  227.950 -> bar 92
# ══════════════════════════════════════════════════════════════════════
cue(T(227.950), "bed: the music falls away - movers to the silhouette", "movers", "pose", {"name": "sky"})
cue(T(227.950), "bed: movers breakdown drift", "movers", "program", {"name": "breakdown_drift"})
cue(T(227.950), "bed: ceiling embers", "ceiling", "program", {"name": "embers"})
cue(T(227.950), "bed hue voltage for the cyan line", "look", "palette", {"name": "voltage"})
dim_state(T(227.950), "ceiling", 0.25, "bed: ceiling dim back to the bed level for the speech (the patterns keep it low)")
pattern(T(227.950), "bed: movers fall with the music over one bar, then a low bed", "movers", 1, 1, {"dim": {"base": 0.06, "hit": 0.20, "steps": "x...6...3...1..."}})
onset_lane(B(86), "bed: the triangle is the voice again (vocal lane, one syllable in four)", "triangle", 6, "vocal", {"dim": {"base": 0.04, "hit": 0.22, "steps": "x.6."}})
for tp in (229.18, 234.03, 237.32, 240.41, 242.16):
    cue(T(tp - 0.05), "bed: movers swell on the sentence pause at %.2f" % tp, "movers", "step", {"dim": "dim", "value": 0.18, "dur_ms": 700})
pattern(B(86), "bed: ceiling breathes per bar", "ceiling", 2, 3, {"dim": {"base": 0.04, "hit": 0.12, "steps": bars_str("x---------------", "6---------------")}})
state(B(88), "bar 88 (234.662): one cyan LIQUID line arrives low under the voice (the line change hid in the dark)",
      unit="both", lit=True, pattern="line", color="c1", size=0.24, x=0.5, y=0.38, angle=0.0, wave=0.12, flow=0.0, symmetry="unison", palette="watts")
lstep(T(242.16), "breath: the line swells on the last sentence pause (242.16, the real one)", "size", 0.36, 1500, env=[6, 30, 20])
for b in range(86, 92):
    plan(b, section="outro_speech", statement={88: "cyan LIQUID line arrives, y 0.38, wave 0.12"}.get(b, "dark" if b < 88 else "line held"),
         ticks="-", gestures={90: "breath at 242.16"}.get(b, "-"),
         bed="movers sky + breakdown_drift, swells on the 5 real pauses; ceiling embers breathing; triangle = the voice (vocal 1/4)",
         why="Outro speech: the lasers fell with the music at 227.950; one line returns for the last sentences; the bed is authored to the voice")

# ══════════════════════════════════════════════════════════════════════
# TAIL  bar 92 (245.328) -> 268.0  (ambient)
# ══════════════════════════════════════════════════════════════════════
state(B(92), "245.328: the monologue ends, the lowpassed tail begins - the line turns blue, wave 0.14, y 0.34", unit="both", color="c2", size=0.26, y=0.34, wave=0.14)
cue(B(92), "bed: movers drift", "movers", "program", {"name": "drift"})
cue(B(92), "bed: movers pose auto", "movers", "pose", {"name": "auto"})
cue(B(92), "bed: ceiling breathe", "ceiling", "program", {"name": "breathe"})
pattern(B(92), "bed: movers breathe per 2 bars, low", "movers", 2, 3, {"dim": {"base": 0.05, "hit": 0.16, "steps": bars_str("x---------------", "5---------------")}})
pattern(B(92), "bed: ceiling breathes", "ceiling", 2, 3, {"dim": {"base": 0.04, "hit": 0.12, "steps": bars_str("x---------------", "6---------------")}})
pattern(B(94), "bed: triangle follows the 1/4 wub in bars 94-95", "triangle", 2, 1, {"dim": {"base": 0.04, "hit": 0.16, "steps": bars_str("x...6...x...6...", "x...6...x...6...")}})
state(T(255.99), "bar 96: the swell begins (255.6 -> 264.0, +21 dB) - the line thickens to 0.34", unit="both", size=0.34)
state(T(263.994), "bar 99 (263.994) CREST: the filter opens - the line widens to 0.62 and lifts to 0.50", unit="both", size=0.62, y=0.50)
pattern(B(99), "bed: the crest - movers rise to the level once", "movers", 1, 1, {"dim": {"base": 0.06, "hit": 0.25, "steps": "x-------6-------"}})
pattern(B(99), "bed: ceiling on the crest", "ceiling", 1, 1, {"dim": {"base": 0.05, "hit": 0.25, "steps": "x-------5-------"}})
pattern(B(99), "bed: triangle on the crest", "triangle", 1, 1, {"dim": {"base": 0.04, "hit": 0.25, "steps": "x-------5-------"}})
lstep(B(100), "the end: lasers out at bar 100 (266.66) - the show ENDS DARK", "lit", 0, 1340)
cue(B(100), "the end: movers fade out", "movers", "step", {"dim": "dim", "value": 0.0, "dur_ms": 1340})
cue(B(100), "the end: ceiling out", "ceiling", "step", {"dim": "dim", "value": 0.0, "dur_ms": 1340})
cue(B(100), "the end: triangle out", "triangle", "step", {"dim": "dim", "value": 0.0, "dur_ms": 1340})
for b in range(92, 101):
    plan(b, section="tail", statement={92: "blue liquid line y 0.34", 96: "size 0.34 (the swell begins)", 99: "CREST 263.994: widens to 0.62, y 0.50", 100: "OUT - ends dark"}.get(b, "held"),
         ticks="-", gestures="-", bed="movers drift breathing; ceiling breathe; triangle on the 1/4 wub (94-95); crest at 99; all out at 100",
         why="Ambient tail: <= 0.5 laser ev/bar; one line rides the filter to the crest and the show ends dark")

# ══════════════════════════════════════════════════════════════════════
# WRITE
# ══════════════════════════════════════════════════════════════════════
show = dict(HEADER)
show["cues"] = CUES
with open(OUT, "w", encoding="utf-8") as fh:
    json.dump(show, fh, indent=1, ensure_ascii=False)
with open(PLAN, "w", encoding="utf-8") as fh:
    json.dump(BARS, fh, indent=1, ensure_ascii=False)
print("wrote", OUT, len(CUES), "cues")
