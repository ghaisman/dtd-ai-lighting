"""wire_gate.py — the WIRE GATE. Emits logs/gate/wire_metrics.json.

    .venv\\Scripts\\python.exe logs\\gate\\wire_harness\\wire_gate.py
    .venv\\Scripts\\python.exe logs\\gate\\wire_harness\\wire_gate.py --loo lasers
    .venv\\Scripts\\python.exe logs\\gate\\wire_harness\\wire_gate.py --show Angst

Three things happen per show:

  1. ONE full render through the real Director + the real DMXShow at 40 Hz
     with the wire logger on (wire_drive.render), and every RL-BRIEF §5 row
     the wire can answer, computed off it (eval_show.wire_metrics).
  2. A COUNTERFACTUAL probe of every authored one-shot: re-render with the
     cue's moment NAME replaced by a name no renderer can know (its instant,
     surfaces and duration pinned identical), diff the wire over the
     gesture's own lifetime, and call the cue DEAD if the room was
     byte-identical without the name. See wire_drive.dead_event_probe for
     why plain leave-one-out is the wrong instrument here.
  3. A determinism check and, once, an AUTO control render with no show
     file attached — the generative room — so the byte-identity hash for
     non-timecoded sessions stays computable and the auto show is provably
     un-regressed by anything in this harness.

The section map is DERIVED, and says so in the JSON: the two shipped v1.x
files predate RL-BRIEF §4.2's `section` tag, so windows are cut at every
`look.look` cue and every `ceremony.drop` impact, and a window that opens
on an impact is a drop. When a show file carries `section` tags this
prefers them — that is the normative source and this is the stopgap.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import wire_drive as wd                                       # noqa: E402

ROOT = wd.ROOT
sys.path.insert(0, ROOT)

import eval_show as ev                                        # noqa: E402

OUT_JSON = os.path.join(ROOT, "logs", "gate", "wire_metrics.json")
OUT_TXT = os.path.join(ROOT, "logs", "gate", "wire_summary.txt")

# look name -> section kind, for the derived map. Only `drop` and `build`
# change a threshold; the rest are labels so a human reading the JSON knows
# which window a number came from.
LOOK_KIND = {
    "lift": "build", "groove": "groove", "peak": "groove", "auto": "groove",
    "deep": "breakdown", "idle": "outro", "afterglow": "outro",
    "impact": "drop", "": "groove",
}


def derive_sections(show, dur_s: float) -> list:
    """Section windows for a show file, preferring the header's `sections`
    (name + KIND + span — the normative buckets), then authored `section`
    tags, then the derived look/impact cuts."""
    # (revise_ot P2-5) a v2.0 file's section NAMES are `drop1`, `drop2b`,
    # `build1` ... and the kind lives in `sections[].kind`; keying the kind
    # off the tag's prefix never produced a `drop`, so every drop-scoped
    # §5.3 row came back None. The header table carries the kind outright.
    hdr = list(getattr(show, "sections", ()) or ())
    if hdr:
        out = []
        for sec in hdr:
            try:
                out.append({"name": str(sec.name), "kind": str(sec.kind),
                            "t0": round(float(sec.t0), 4),
                            "t1": round(float(sec.t1), 4),
                            "source": "header sections[] (kind verbatim)"})
            except AttributeError:
                out = []
                break
        if out:
            return out
    tagged = [c for c in show.cues if str(c.__dict__.get("section", "")
                                          or getattr(c, "section", ""))]
    if tagged:
        out, rows = [], sorted(
            ((c.t_s, str(getattr(c, "section", ""))) for c in tagged))
        for k, (t0, name) in enumerate(rows):
            t1 = rows[k + 1][0] if k + 1 < len(rows) else dur_s
            kind = name.split(":")[0].lower()
            out.append({"name": name, "kind": kind, "t0": round(t0, 4),
                        "t1": round(t1, 4), "source": "authored section tag"})
        return out

    impacts = sorted(c.t_s for c in show.cues
                     if c.track == "ceremony" and c.action == "drop")
    looks = sorted((c.t_s, str(c.params.get("name", "")))
                   for c in show.cues
                   if c.track == "look" and c.action == "look")
    cuts = sorted({0.0, float(dur_s)} | set(impacts) | {t for t, _ in looks})
    out = []
    seen_drop = False
    for k in range(len(cuts) - 1):
        a, b = cuts[k], cuts[k + 1]
        if b - a < 1e-3:
            continue
        look = ""
        for t, nm in looks:
            if t <= a + 1e-6:
                look = nm
            else:
                break
        is_impact = any(abs(a - t) < 1e-3 for t in impacts)
        if is_impact:
            kind, seen_drop = "drop", True
        else:
            kind = LOOK_KIND.get(look, "groove")
            if kind == "breakdown" and not seen_drop:
                kind = "intro"
        out.append({"name": "%s@%.3f" % (look or "-", a), "kind": kind,
                    "look": look, "t0": round(a, 4), "t1": round(b, 4),
                    "source": "derived: look.look cuts + ceremony.drop "
                              "impacts (show file predates §4.2 section "
                              "tags)"})
    return out


def metric_index(rep: dict) -> dict:
    """name -> {spec, floor, cap, unit} for every row this gate emits.

    Published so the validator can bind its thresholds to these names
    without a translation table, and so a row that disappears from a future
    build is visible as a missing key rather than a silent pass.
    """
    idx = {}
    for k, v in rep["metrics"].items():
        idx[k] = {kk: v[kk] for kk in ("spec", "floor", "cap", "unit")
                  if kk in v}
    return idx


def run_show(name: str, *, loo: str, horizon: float, verbose: bool,
             reuse: dict = None) -> dict:
    show = wd.load_show(name)
    cached = wd.load_cached(show)
    grid = {"bpm": show.bpm, "beats_per_bar": show.beats_per_bar,
            "downbeat0_s": show.downbeat0_s}
    print("\n== %s ==  %.1f BPM %d/4  bar %.4f s  %d cues  %d anchors"
          % (show.song, show.bpm, show.beats_per_bar, show.bar_s,
             len(show.cues), len(show.anchors)))
    t0 = time.perf_counter()
    wire, info = wd.render(show, cached, label=show.song)
    print("   render: %d frames @ %.0f Hz in %.1f s   timecode %s   faults %d"
          % (wire.n, wire.hz, time.perf_counter() - t0, info["tc_final"],
             info["dmx_faults"]))
    for t, s in info["tc_states"]:
        print("      %8.3f  -> %s" % (t, s or "(inert)"))

    sections = derive_sections(show, float(wire.t[-1]) + wire.dt)
    print("   sections (%s): %s"
          % (sections[0]["source"].split(":")[0] if sections else "-",
             " ".join("%s[%.0f-%.0f]" % (s["kind"][:5], s["t0"], s["t1"])
                      for s in sections)))

    events = []
    if reuse is not None:
        # Recompute the metrics from a probe that has already been paid
        # for. The probe is the expensive half (a full re-render per
        # one-shot) and it depends only on the show file and the audio, so
        # a metric edit must not cost another eight minutes.
        events = list((reuse.get("shows", {}).get(show.song, {})
                       or {}).get("events") or [])
        print("   reusing %d probed events from a previous run" % len(events))
    elif loo != "none":
        cues = wd.one_shot_cues(show, lasers_only=(loo == "lasers"))
        print("   counterfactual dead-event probe over %d one-shot cue(s), "
              "horizon %.0f s" % (len(cues), horizon))
        tp = time.perf_counter()
        events = wd.dead_event_probe(show, cached, wire, cues,
                                     horizon_s=horizon, verbose=verbose)
        print("   probe took %.1f s" % (time.perf_counter() - tp))

    rep = ev.wire_metrics(wire, grid=grid, sections=sections, events=events,
                          regime="A", label=show.song)
    rep["timecode"] = info["tc_final"]
    rep["timecode_states"] = info["tc_states"]
    rep["dmx_packets"] = info["packets"]
    rep["dispatches"] = len(wire.dispatches)
    rep["source_file"] = show.source_file
    rep["song_key"] = show.key
    rep["events"] = events
    rep["metric_index"] = metric_index(rep)
    return rep


def determinism(name: str, dur_s: float = 60.0) -> dict:
    """Two identical renders must produce one hash. The leave-one-out
    verdicts are only proof if this holds."""
    show = wd.load_show(name)
    cached = wd.load_cached(show)
    a, _ = wd.render(show, cached, dur_s=dur_s, label="det-a")
    b, _ = wd.render(show, cached, dur_s=dur_s, label="det-b")
    return {"song": show.song, "dur_s": dur_s, "sha_a": a.wire_sha(),
            "sha_b": b.wire_sha(), "identical": a.wire_sha() == b.wire_sha()}


def auto_control(name: str, dur_s: float = 120.0) -> dict:
    """The generative room over the same audio, with NO show file attached.

    This is the byte-identity handle for non-timecoded sessions: the auto
    show has to keep rendering exactly what it rendered before anything in
    this harness existed, and a hash is the only claim about that which
    cannot be argued with.
    """
    show = wd.load_show(name)
    cached = wd.load_cached(show)
    w, info = wd.render(show, cached, dur_s=dur_s, timecode=False,
                        label="auto-control")
    cues = sorted(((d, w.names.names[int(v)])
                   for v, _a, _b, _t0, d in w.runs(w.cue)), reverse=True)
    return {"song": show.song, "dur_s": dur_s, "sha": w.wire_sha(),
            "surfaces": w.surface_sha(), "frames": int(w.n),
            "timecode_state": info["tc_final"],
            "distinct_cues": len({c for _d, c in cues}),
            "top_cue_holds_s": [[c, round(d, 2)] for d, c in cues[:5]]}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--show", action="append", default=None,
                    help="show name substring (default: both INZO shows)")
    ap.add_argument("--loo", choices=("none", "lasers", "all"), default="all",
                    help="scope of the counterfactual dead-event probe")
    ap.add_argument("--horizon", type=float, default=24.0,
                    help="seconds after a cue the probe diffs the wire over")
    ap.add_argument("--json", default=OUT_JSON)
    ap.add_argument("--txt", default=OUT_TXT)
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--no-control", action="store_true")
    ap.add_argument("--reuse-events", metavar="PATH", default=None,
                    help="recompute the metrics from the dead-event probe "
                         "in a previous wire_metrics.json instead of "
                         "re-running it")
    args = ap.parse_args()

    wd.quiet_logs()
    names = args.show or ["Overthinker", "Angst"]
    out = {"generated": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "harness": "logs/gate/wire_harness/wire_gate.py",
           "brief": "docs/research/RL-BRIEF.md §4.9 + §5",
           "shows": {}}
    t0 = time.perf_counter()
    reuse = None
    if args.reuse_events:
        with open(args.reuse_events, encoding="utf-8") as fh:
            reuse = json.load(fh)
    for nm in names:
        rep = run_show(nm, loo=args.loo, horizon=args.horizon,
                       verbose=not args.quiet, reuse=reuse)
        out["shows"][rep["label"]] = rep
    if not args.no_control:
        out["determinism"] = determinism(names[0])
        out["auto_control"] = auto_control(names[0])
        print("\n   determinism: %s" % ("IDENTICAL"
                                        if out["determinism"]["identical"]
                                        else "DIVERGED - the dead-event "
                                             "verdicts are NOT sound"))
        print("   auto control (no show file): sha %s, %d distinct cues"
              % (out["auto_control"]["sha"][:16],
                 out["auto_control"]["distinct_cues"]))
    out["elapsed_s"] = round(time.perf_counter() - t0, 1)

    txt = []
    for _k, rep in out["shows"].items():
        txt.append(ev.wire_summary(rep))
        txt.append("")
    body = "\n".join(txt)
    print("\n" + body)
    os.makedirs(os.path.dirname(args.json), exist_ok=True)
    with open(args.json, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1, default=float)
    with open(args.txt, "w", encoding="utf-8") as fh:
        fh.write(body + "\n")
    print("wire metrics -> %s\nwire summary -> %s" % (args.json, args.txt))
    fails = sum(1 for rep in out["shows"].values()
                for v in rep["metrics"].values() if v.get("pass") is False)
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
