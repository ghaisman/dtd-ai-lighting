"""A design over time in one picture: left to right is time, white ticks are bars.
Top to bottom: the eight ceiling rows (booth first), one ceiling row from left to right, the
triangle's ring, the twelve heads (color = wheel, brightness = dimmer), and where they point.

    python -m choreo.chart TRACE.npz DESIGN out.png [--from S] [--to S]
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np

from .check import heads_of
from .room import AZ_MAX, HEADS, ROOM

GEL = dict(white=(1, 1, 1), red=(1, 0, 0), green=(0, 1, 0), blue=(0, .15, 1), magenta=(1, 0, .8), yellow=(1, .9, 0), orange=(1, .4, 0), cyan=(0, .9, 1))


def picture(r, width=1600):
    n = len(r["dmx"])
    k = max(1, width // n)
    c, t = r["ceiling"] / 255.0, r["triangle"] / 255.0
    lanes = [np.repeat(c.mean(2), 12, 1), np.repeat(c[:, 3].reshape(n, 50, 4, 3).mean(2), 2, 1), np.repeat(t[:, :1014 // 13 * 13].reshape(n, -1, 13, 3).mean(2), 1, 1)]
    pan, tilt, dim, strobe = heads_of(r["dmx"])
    first = ROOM["dmx_window"]["first"]
    heads = np.zeros((n, HEADS, 3))
    where = np.zeros((n, 90, 3))
    for i, m in enumerate(ROOM["movers"]):
        p = ROOM["profiles"][m["profile"]]
        names, vals = zip(*p["colors"].items())
        wheel = r["dmx"][:, m["address"] - first + p["color"]].astype(int)
        gel = np.array([GEL[q] for q in names])[np.abs(wheel[:, None] - np.array(vals)).argmin(1)]
        heads[:, i] = gel * dim[:, i, None]
        az = np.clip((pan[:, i] - m["forward_pan"] * p["pan_deg"]) / AZ_MAX, -1, 1)
        where[np.arange(n), np.clip((az + 1) * 44.5, 0, 89).astype(int)] += gel * dim[:, i, None]
    lanes += [np.repeat(heads, 9, 1), where]
    gap = np.full((n, 5, 3), 0.25)
    bars = np.floor([x[2] for x in r["log"]])
    tick = np.zeros((n, 8, 3))
    tick[1:][np.diff(bars) > 0] = 1
    tick[[x[7] for x in r["log"]], 5:] = (1, 0, 0)          # strobing allowed
    img = np.concatenate([tick] + [z for lane in lanes for z in (np.clip(lane, 0, 1) ** (1 / 2.2), gap)], 1)
    return np.repeat((img.transpose(1, 0, 2) * 255).astype(np.uint8), k, 1)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("trace", type=Path)
    ap.add_argument("design")
    ap.add_argument("out", type=Path)
    ap.add_argument("--from", dest="start", type=float, default=0.0)
    ap.add_argument("--to", dest="end", type=float)
    a = ap.parse_args()
    from PIL import Image

    from .render import draw
    from .trace import Trace
    Image.fromarray(picture(draw(Trace(a.trace), a.design, a.start, a.end))).save(a.out)


if __name__ == "__main__":
    main()
