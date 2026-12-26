"""Turns a measured timeline (docs/shows/*_timeline.json) into the short form shows are drawn from.

    python -m choreo.songs.convert docs/shows/levity_pop_off_timeline.json pop_off "Levity, GRiZ" "Pop Off"

Two more numbers, seconds from and to, name a stretch that leaves the song's tempo: there the notes stay as they were
measured. (overthinker 202.6 227: its last drop runs at 85 bpm, not 90.)
"""
import json
import sys
from pathlib import Path

LANES = ("kick", "snare", "wub", "vocal", "lead")


def convert(d: dict, artists: str, title: str, free=(0.0, 0.0)) -> dict:
    b, lanes = d["bpm"], d["lanes"]
    parts = d.get("sections") or [{"name": c["section"], "t0": c["t0"], "t1": c["t1"]} for c in lanes["coverage"]]
    out = {"title": title, "artists": [a.strip() for a in artists.split(",")], "seconds": round(d["duration_s"], 3),
           "bpm": b["value"], "beat": b["beat_period_s"], "bar1": b["downbeat0_s"], "beats": b["beats_per_bar"],
           "parts": [[round(s["t0"], 3), s["name"]] for s in parts],
           "marks": [[round(x["t"], 4), x["name"], x.get("kind", "")] for x in d["landmarks"]],
           "phrases": [[p["t0"], p["t1"]] for p in lanes.get("vocal_phrases", [])],
           "wobble": [[w["t0"], w["t1"], w["rate"]] for w in lanes.get("wub_lfo", [])], "lanes": {}}
    for k in LANES:
        x = lanes["detail"][k]
        # measured onsets sit within a few ms of the grid; the grid is where the music was made
        t = [round(t - (r if abs(r) < 40 and not o and not free[0] <= t < free[1] else 0) / 1000, 4) for t, r, o in zip(x["t"], x["sub_res_ms"], x["offgrid"])]
        out["lanes"][k] = sorted([a, round(min(1.0, v), 2)] for a, v in zip(t, x["lvl"]))
    return out


if __name__ == "__main__":
    src, slug, artists, title = sys.argv[1:5]
    to = Path(__file__).with_name("data") / f"{slug}.json"
    to.write_text(json.dumps(convert(json.loads(Path(src).read_text(encoding="utf-8")), artists, title, tuple(map(float, sys.argv[5:7])) or (0.0, 0.0)), ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(to)
