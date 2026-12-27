"""Look at the show of a song without the song.

    python -m choreo.songs list
    python -m choreo.songs render pop_off [--from S] [--to S] [--out FOLDER]    for the visualizer, and checked
                         ... --version first                                    an older version (versions.py), to compare there
    python -m choreo.songs chart pop_off out.png [--from S] [--to S]            as one picture
    python -m choreo.songs contact pop_off out.png [--from S] [--to S] [--count N]    the LED screen: pictures one after the other,
                                                                                as they are, and as they look from 4 metres
    python -m choreo.songs guide pop_off out.wav                                the stand-in soundtrack
"""
from __future__ import annotations

import argparse
import shutil
import time
from pathlib import Path

import numpy as np

from .show import ALL, SongShow, names
from .versions import versions

FPS = 40
MOODS = (("drop", "drop"), ("hook", "drop"), ("build", "build"), ("riser", "build"), ("starve", "build"), ("void", "rest"), ("kill", "rest"), ("full stop", "rest"),
         ("verse", "groove"), ("groove", "groove"), ("intro", "calm"), ("break", "calm"), ("outro", "calm"), ("tail", "calm"), ("act", "calm"))


def mood(part: str) -> str:
    part = part.lower()
    return next((m for word, m in MOODS if word in part), "peak")


def draw(show: SongShow, start=0.0, end=None, fps=FPS, screen=True, keep=None):
    """As choreo.render.draw: frames and a log for the check. screen=False is a lot quicker."""
    from dmx.fixtures import load_moving_heads

    from ..render import Pictures
    from ..room import ROOM, Rig
    surfaces, pictures = ALL + ("screen",) * screen, Pictures(keep)
    first, count = ROOM["dmx_window"]["first"], ROOM["dmx_window"]["count"]
    rig, fixtures, tune = Rig(), load_moving_heads(), show.tune
    end = min(end or tune.seconds, tune.seconds)
    out, log, cost = {"ceiling": [], "triangle": [], "dmx": []}, [], dict.fromkeys(surfaces, 0.0)
    for k in range(int(max(0.0, start - 2) * fps), int(end * fps)):          # two seconds of run-up for the heads
        t = k / fps
        r = show.draw(t, surfaces)
        rig.apply(r.heads, fixtures, r.strobe, 1 / fps)
        buf = {0: bytearray(512)}
        for f in fixtures:
            f.finalize(1 / fps)
            f.blit(buf)
        if screen:
            pictures.add(r.screen, t, r.strobe, t >= start)
        if t < start:
            continue
        out["ceiling"].append((r.ceiling * 255 + 0.5).astype(np.uint8))
        out["triangle"].append((r.triangle * 255 + 0.5).astype(np.uint8))
        out["dmx"].append(np.frombuffer(bytes(buf[0][first - 1:first - 1 + count]), np.uint8))
        m = tune.at(t)
        part = next((n for a, n in reversed(tune.parts) if a <= t + 0.01), "intro")
        log.append((t, m.beat, m.bar, 1.0, tune.bpm, mood(part), 1.0, r.strobe, show.scene(m.bar), "", 999.0))
    for want in surfaces:                                                          # what each surface costs when asked for alone
        c = time.perf_counter()
        for t in np.linspace(start, end, 100):
            show.draw(float(t), (want,))
        cost[want] = (time.perf_counter() - c) * 10
    return {k: np.array(v) for k, v in out.items()} | {"log": log, "fps": fps, "ms": cost, "screen": pictures.result()}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=("list", "render", "chart", "contact", "guide"))
    ap.add_argument("song", nargs="?")
    ap.add_argument("to", nargs="?", type=Path)
    ap.add_argument("--from", dest="start", type=float, default=0.0)
    ap.add_argument("--to", dest="end", type=float)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--version", default="", help="an older version of the show, see versions.py")
    ap.add_argument("--count", type=int, default=14)
    a = ap.parse_args()
    if a.what == "list":
        return print("\n".join(names()))
    if a.what == "guide":
        import soundfile as sf

        from .tune import Tune
        return sf.write(a.to, __import__("choreo.songs.guide", fromlist=["sound"]).sound(Tune(a.song)), 44100, subtype="PCM_16")
    kept = dict(versions(a.song))
    if a.version and a.version not in kept:
        ap.error(f"{a.song} has no version {a.version!r}, only: {', '.join(kept) or 'none'}")
    show = SongShow(a.song, a.version)
    if a.what == "contact":
        from ..chart import Contact
        times = np.linspace(a.start, min(a.end or show.tune.seconds, show.tune.seconds), a.count, endpoint=False)
        sheet = Contact(times)
        for t in times:
            sheet.keep(t, (show.draw(t, ("screen",)).screen * 255 + 0.5).astype(np.uint8), f"bar {show.tune.at(t).bar:.2f}", 1.0)
        return sheet.save(a.to)
    from ..render import screen_writer
    pictures = screen_writer(a.what != "render")
    r = draw(show, a.start, a.end, keep=pictures and (lambda t, p: pictures.add(p)))
    if a.what == "chart":
        from PIL import Image

        from ..chart import picture
        return Image.fromarray(picture(r)).save(a.to)
    from visualizer import recording

    from ..check import report
    frames = [r["ceiling"][i].tobytes() + r["triangle"][i].tobytes() + r["dmx"][i].tobytes() for i in range(len(r["dmx"]))]
    root = a.out or recording.RECORDINGS
    name = f"{a.song} {a.version}".strip()
    shutil.rmtree(root / recording.slug(name), ignore_errors=True)
    marks = [[round(max(0.0, t - a.start), 2), n[:28]] for t, n in show.tune.parts if (a.end or 1e9) > t >= a.start]
    print("saved", recording.save(frames, name, (1600, 1014), sections=marks, root=root, note=show.module.ABOUT,
                                  song=show.tune.title, design=kept.get(a.version, "Today's"), **{"screen": pictures} if pictures else {}))
    report(r)
    on = np.array([x[7] for x in r["log"]])
    print(f"strobing allowed for {on.sum() / FPS:.1f} s of {len(on) / FPS:.0f}")


if __name__ == "__main__":
    main()
