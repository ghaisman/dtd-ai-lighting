"""
tests/test_sync.py - sim group "sync" (SONGBRAIN.md section 1, annex R1).

A synthetic click track with EXACT ground truth is pushed through the real
stack - the shipped Director, the shipped EffectRunner scheduler, a shipped
mover program, a shipped laser cue, a retrofitted LED effect and the booth
triangle - and every accent the room issues is timed against the grid instant
it was meant for.

The contract this asserts (section 1, "Regression"):

  * every surface's accent command is issued within +-1/2 frame of
    (grid beat - LEAD_surface), at 20, 50 and 72 fps;
  * the LED effects fire on 100% of beats at every one of those rates
    (v2 polled state.is_kick and saw 52-57% at 50 fps - R1);
  * no beat is ever fired twice;
  * with the grid untrusted the whole stack degrades to the v2 counter edge.

Why it is a plain script: same reason tests/test_show_sim.py is one - no
pytest in the runtime venv, and the show has to be checkable from a stage
laptop with nothing installed but its own requirements.

TIME IS SIMULATED. time.perf_counter is redirected at a sim clock for the
duration of a run so the effects (which read it themselves) live on the same
timeline as the Director and the analyzer; it is restored in a finally. Events
are dispatched from a small event loop at the analyzer's 86.13 Hz hop rate,
the Director's 100 Hz and the consumer's fps, so the STALENESS of every
reading is modelled the way the live process produces it.
"""
from __future__ import annotations

import logging
import math
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

# The Director narrates its look changes at INFO; 12 simulated runs of it would
# bury the scoreboard. Warnings and errors still surface.
logging.basicConfig(level=logging.WARNING)
logging.getLogger("director").setLevel(logging.WARNING)

import config as cfg                                        # noqa: E402
from effects.base import AudioState                         # noqa: E402
from effects.beat_flash import BeatFlash                    # noqa: E402
from effects.triangle import TriangleRenderer               # noqa: E402
from dmx.laser import LASER_BEAT_LEAD_S, BeatStep           # noqa: E402
from dmx.mover_programs import MOVER_BEAT_LEAD_S, MOVER_PROGRAMS   # noqa: E402
from show.director import Director                          # noqa: E402
from soundserver import EffectRunner                        # noqa: E402

# ── The click track ───────────────────────────────────────────────────
BPM = 128.0
PERIOD = 60.0 / BPM               # 0.46875 s
T0 = 1000.0                       # arbitrary perf_counter base
N_BEATS = 96                      # ~45 s of click track
WARMUP_BEATS = 4                  # priming: counters adopted, cadence learned
HOP_HZ = 86.1328125               # cfg.SAMPLE_RATE / cfg.HOP_SIZE, the analyzer
DIRECTOR_HZ = float(getattr(cfg, "DIRECTOR_FPS", 100))
FPS_LIST = (20, 50, 72)
LED_BEAT_LEAD_S = float(getattr(cfg, "LED_BEAT_LEAD_S",
                                getattr(cfg, "TRANSPORT_LATENCY_S", 0.030)))
TRIANGLE_BEAT_LEAD_S = float(getattr(cfg, "TRIANGLE_BEAT_LEAD_S", 0.040))
# Floating-point slack only. The claim is +-1/2 frame; this is 50 us of it.
EPS = 5e-5


def beat_t(k: int) -> float:
    return T0 + k * PERIOD


# ── Sim clock (the effects read time.perf_counter themselves) ─────────
class SimClock:
    now = T0

    @classmethod
    def perf_counter(cls) -> float:
        return cls.now


# ── Stubs ─────────────────────────────────────────────────────────────
class FakeWLED:
    """Absorbs every output call an Effect can make. The sync harness measures
    WHEN a surface decided to fire, not what it painted."""

    def __init__(self) -> None:
        self.frames = 0

    def set_pixels(self, pixels) -> None:
        self.frames += 1

    def set_all_segments_solid(self, colors) -> None:
        pass

    def set_power(self, on) -> None:
        pass

    def set_output_gain(self, master=1.0, blackout=False) -> None:
        pass


class StubShared:
    def __init__(self, state: AudioState) -> None:
        self.state = state

    def snapshot(self) -> AudioState:
        return self.state.snapshot()


class Ctx:
    """The DMX render context the movers and lasers read: ctx.show is the
    Director's ShowFrame, ctx.now the frame clock, ctx.lasers the fixtures
    (empty here - a cue with no fixtures still runs all of its own logic)."""

    def __init__(self) -> None:
        self.show = None
        self.state = None
        self.now = T0
        self.dt = 0.025
        self.lasers = []
        self.heads = []


# ── Analyzer: one hop of the click track ──────────────────────────────
def hop_state(t: float, prev_t: float, *, trusted: bool, n: int) -> AudioState:
    """The AudioState the analyzer would publish for the hop ending at `t`.

    The grid is exact by construction, so every error this harness reports is
    the SHOW's, not the tracker's. `is_kick` is set on the one hop containing
    the transient - the same 11.6 ms life the real flag has, which is what the
    v2 baseline poll below is measuring.
    """
    since = (t - T0) % PERIOD
    k = int(math.floor((t - T0) / PERIOD))
    last_beat = beat_t(k)
    is_kick = prev_t < last_beat <= t
    # A loud 4-on-the-floor: magnitude peaks on the beat, decays between.
    mag = 300.0 + 700.0 * math.exp(-since / 0.12)
    return AudioState(
        sample_raw=120.0, sample_smth=120.0,
        fft_magnitude=mag,
        is_kick=is_kick,
        is_beat=is_kick,
        beat_phase=(since / PERIOD) if trusted else 0.0,
        bpm=BPM,
        grid_confidence=0.9 if trusted else 0.1,
        next_beat_eta_s=(PERIOD - since) if trusted else -1.0,
        beat_in_bar=k % 4,
        bar_phase=since / PERIOD,
        last_pulse_t=last_beat,
        pulse_level=0.8, pulse_rate=BPM / 60.0,
        energy_low=140.0, energy_mid=110.0, energy_high=90.0,
        frame_counter=n & 0xFF,
    )


# ── One run: the whole stack on one click track at one consumer rate ──
def run_stack(fps: int, *, trusted: bool = True) -> dict:
    """Drive Director + mover + laser + LED effect + triangle over the click
    track. Returns the fire times (and the Director's grid publications)."""
    period = 1.0 / fps
    director = Director(StubShared(hop_state(T0, T0 - 1.0 / HOP_HZ,
                                             trusted=trusted, n=0)))
    mover = MOVER_PROGRAMS["line_wave"]()
    cue = BeatStep()
    wled = FakeWLED()
    led = BeatFlash(wled, cfg)
    triangle = TriangleRenderer(FakeWLED(), cfg)
    # The scheduler under test, without the constructor's device baggage: the
    # only state _schedule_beat owns is the dedup latch.
    runner = EffectRunner.__new__(EffectRunner)
    runner._last_sched_target = -1.0

    ctx = Ctx()
    out = {"mover": [], "laser": [], "led": [], "triangle": [],
           "v2_is_kick": [], "next_beat_err": [], "last_beat_err": [],
           "loud": [], "double_arm": 0}

    end_t = beat_t(N_BEATS)
    t_hop = T0
    t_dir = T0
    t_con = T0
    n_hop = 0
    prev_hop_t = T0 - 1.0 / HOP_HZ
    state = hop_state(T0, prev_hop_t, trusted=trusted, n=0)
    frame = director.snapshot()
    dir_prev = T0
    mover_entered = False
    prev_led_beat_t = 0.0
    prev_tri_beat_t = 0.0
    prev_pop_t = None
    seen_last_beat_t = 0.0

    old_perf = time.perf_counter
    time.perf_counter = SimClock.perf_counter
    try:
        while True:
            t = min(t_hop, t_dir, t_con)
            if t > end_t:
                break
            SimClock.now = t

            if t >= t_hop - 1e-12:            # ── analyzer hop (86.13 Hz) ──
                n_hop += 1
                state = hop_state(t, prev_hop_t, trusted=trusted, n=n_hop)
                prev_hop_t = t
                t_hop += 1.0 / HOP_HZ

            if t >= t_dir - 1e-12:            # ── Director tick (100 Hz) ──
                dt = max(1e-4, t - dir_prev)
                dir_prev = t
                director._tick(state, t, dt)
                frame = director.snapshot()
                t_dir += 1.0 / DIRECTOR_HZ
                out["loud"].append(frame.loud)
                if frame.beat_lead_ok and frame.next_beat_t > 0.0:
                    k = round((frame.next_beat_t - T0) / PERIOD)
                    out["next_beat_err"].append(frame.next_beat_t - beat_t(k))
                if frame.last_beat_t > seen_last_beat_t:
                    seen_last_beat_t = frame.last_beat_t
                    k = round((frame.last_beat_t - T0) / PERIOD)
                    out["last_beat_err"].append(frame.last_beat_t - beat_t(k))

            if t >= t_con - 1e-12:            # ── every render surface ──
                t_con += period
                ctx.show = frame
                ctx.state = state
                ctx.now = t
                ctx.dt = period

                # movers: the real _sync, which is where every render() starts
                if not mover_entered:
                    mover.enter(ctx)
                    cue.enter(ctx)
                    mover_entered = True
                mover._sync(ctx)
                if mover._accent:
                    out["mover"].append(t)

                # lasers: the real cue render (no fixtures patched - the whole
                # decision path still runs, only the DMX writes are absent)
                cue.render(ctx)
                if prev_pop_t is None:
                    prev_pop_t = cue._pop_t
                elif cue._pop_t != prev_pop_t:
                    prev_pop_t = cue._pop_t
                    out["laser"].append(t)

                # LED ceiling: the real EffectRunner scheduler feeding a real
                # retrofitted effect, on its own snapshot (as in run()).
                snap = state.snapshot()
                runner._schedule_beat(snap, frame, t, period)
                led.update(snap)
                if led._last_beat_t != prev_led_beat_t:
                    prev_led_beat_t = led._last_beat_t
                    out["led"].append(t)

                # booth triangle: scheduled-beat-only gate, its own lead
                triangle.update(snap, frame)
                if triangle._last_beat_t != prev_tri_beat_t:
                    prev_tri_beat_t = triangle._last_beat_t
                    out["triangle"].append(t)

                # v2 baseline: what a consumer polling the one-frame flag at
                # this same rate would have seen (R1's 52-57% number).
                if state.is_kick:
                    out["v2_is_kick"].append(t)
    finally:
        time.perf_counter = old_perf
    return out


# ── Scoring ───────────────────────────────────────────────────────────
def score(fires: list, lead: float, fps: int) -> dict:
    """Match every fire to the grid beat it was meant for and measure the
    error against (beat - lead). Beats inside the warm-up are excluded; a fire
    landing on no beat at all is counted as a stray."""
    half = 0.5 / fps
    lo, hi = WARMUP_BEATS, N_BEATS - 1
    per_beat: dict = {}
    errs = []
    stray = 0
    for f in fires:
        k = int(round((f + lead - T0) / PERIOD))
        err = f - (beat_t(k) - lead)
        if k < lo or k > hi:
            continue
        if abs(err) > 0.5 * PERIOD:
            stray += 1
            continue
        per_beat.setdefault(k, []).append(err)
        errs.append(err)
    expected = hi - lo + 1
    doubles = sum(1 for v in per_beat.values() if len(v) > 1)
    return {
        "n": len(errs), "expected": expected, "hit": len(per_beat),
        "doubles": doubles, "stray": stray,
        "worst": max((abs(e) for e in errs), default=0.0),
        "mean": (sum(errs) / len(errs)) if errs else 0.0,
        "half": half,
    }


class Report:
    def __init__(self) -> None:
        self.fails = []
        self.checks = 0

    def check(self, ok: bool, msg: str) -> None:
        self.checks += 1
        if not ok:
            self.fails.append(msg)


def main() -> int:
    rep = Report()
    print("sync harness: %.1f BPM click track, %d beats, "
          "leads mover %.0f / laser %.0f / led %.0f / triangle %.0f ms"
          % (BPM, N_BEATS, MOVER_BEAT_LEAD_S * 1e3, LASER_BEAT_LEAD_S * 1e3,
             LED_BEAT_LEAD_S * 1e3, TRIANGLE_BEAT_LEAD_S * 1e3))
    print("")
    surfaces = (("mover", MOVER_BEAT_LEAD_S), ("laser", LASER_BEAT_LEAD_S),
                ("led", LED_BEAT_LEAD_S), ("triangle", TRIANGLE_BEAT_LEAD_S))

    for fps in FPS_LIST:
        r = run_stack(fps)
        nb = r["next_beat_err"]
        lb = r["last_beat_err"]
        print("--- %d fps (half frame = %.2f ms) ---" % (fps, 500.0 / fps))
        print("  director next_beat_t err: mean %+.3f ms, worst %+.3f ms (n=%d)"
              % (1e3 * sum(nb) / max(1, len(nb)),
                 max(nb, key=abs) * 1e3 if nb else 0.0, len(nb)))
        print("  director last_beat_t err: mean %+.3f ms, worst %+.3f ms (n=%d)"
              % (1e3 * sum(lb) / max(1, len(lb)),
                 max(lb, key=abs) * 1e3 if lb else 0.0, len(lb)))
        rep.check(bool(nb), "%d fps: Director never published a trusted "
                            "next_beat_t" % fps)
        rep.check(max((abs(e) for e in nb), default=1.0) <= 0.012,
                  "%d fps: next_beat_t off by %.1f ms (> one analyzer hop)"
                  % (fps, 1e3 * max((abs(e) for e in nb), default=1.0)))
        rep.check(max((abs(e) for e in lb), default=1.0) <= 0.012,
                  "%d fps: last_beat_t is not the grid instant (%.1f ms off)"
                  % (fps, 1e3 * max((abs(e) for e in lb), default=1.0)))

        for name, lead in surfaces:
            s = score(r[name], lead, fps)
            print("  %-9s fires %3d/%3d beats  err mean %+.2f ms  "
                  "worst %.2f ms  doubles %d  stray %d"
                  % (name, s["hit"], s["expected"], s["mean"] * 1e3,
                     s["worst"] * 1e3, s["doubles"], s["stray"]))
            rep.check(s["hit"] == s["expected"],
                      "%d fps: %s fired on %d of %d beats (100%% required)"
                      % (fps, name, s["hit"], s["expected"]))
            rep.check(s["doubles"] == 0,
                      "%d fps: %s double-fired on %d beat(s)"
                      % (fps, name, s["doubles"]))
            rep.check(s["stray"] == 0,
                      "%d fps: %s issued %d accent(s) on no beat at all"
                      % (fps, name, s["stray"]))
            rep.check(s["worst"] <= s["half"] + EPS,
                      "%d fps: %s worst accent error %.2f ms exceeds half a "
                      "frame (%.2f ms)"
                      % (fps, name, s["worst"] * 1e3, s["half"] * 1e3))

        # The headline v2 number, measured on the same track at the same rate.
        v2 = score(r["v2_is_kick"], 0.0, fps)
        seen = 100.0 * v2["hit"] / max(1, v2["expected"])
        led_seen = 100.0 * score(r["led"], LED_BEAT_LEAD_S, fps)["hit"] \
            / max(1, v2["expected"])
        print("  v2 baseline (polling state.is_kick at %d fps): %.1f%% of "
              "beats seen -> retrofit: %.1f%%" % (fps, seen, led_seen))
        rep.check(led_seen >= seen,
                  "%d fps: retrofit sees fewer beats (%.1f%%) than the v2 "
                  "is_kick poll (%.1f%%)" % (fps, led_seen, seen))
        lo = min(r["loud"]) if r["loud"] else -1.0
        hi = max(r["loud"]) if r["loud"] else -1.0
        rep.check(0.0 <= lo <= hi <= 1.0,
                  "%d fps: loud left 0..1 (%.3f..%.3f)" % (fps, lo, hi))
        print("  loud published in [%.3f, %.3f]" % (lo, hi))
        print("")

    # ── Fallback doctrine: no grid trust -> exactly the v2 counter edge ──
    r = run_stack(50, trusted=False)
    pulses = N_BEATS - WARMUP_BEATS
    print("--- untrusted grid (grid_confidence 0.1, no eta) ---")
    for name in ("mover", "laser", "led", "triangle"):
        n = len([f for f in r[name] if f >= beat_t(WARMUP_BEATS)])
        print("  %-9s %3d accents against %d pulse events" % (name, n, pulses))
        rep.check(abs(n - pulses) <= 1,
                  "untrusted grid: %s fired %d times, expected the %d v2 "
                  "pulse edges" % (name, n, pulses))
    rep.check(not r["next_beat_err"],
              "untrusted grid: Director still advertised beat_lead_ok")
    print("  beat_lead_ok never asserted: %s" % (not r["next_beat_err"]))
    print("")

    if rep.fails:
        for m in rep.fails:
            print("FAIL  %s" % m)
        print("RESULT: FAIL (%d of %d checks)" % (len(rep.fails), rep.checks))
        return 1
    print("RESULT: PASS (%d checks)" % rep.checks)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
