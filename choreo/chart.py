"""A design over time in one picture: left to right is time, white ticks are bars.
Top to bottom: the LED screen (each column of it as one point), the eight ceiling rows (booth first), one ceiling row from left to right, the
triangle's ring, the twelve heads (color = wheel, brightness = dimmer), and where they point.

    python -m choreo.chart TRACE.npz DESIGN out.png [--from S] [--to S]
    python -m choreo.chart TRACE.npz DESIGN out.png --screen [--count N]      the LED screen's pictures, one after the other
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
    if len(r.get("screen", ())):
        lanes.insert(0, r["screen"]["lane"])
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


class Contact:
    """A sheet of the LED screen's pictures: left as the lamps have them, twice as large, right as they look from 4 metres.
    keep() takes the picture nearest to each of `times` out of a stream of them."""

    def __init__(self, times, fps=0.0):
        self.times, self.half, self.cells = list(times), 0.5 / fps if fps else 1e9, []

    def keep(self, t, picture, label="", gain=None):
        import config as cfg

        from .screen import seen
        if not self.times or t < self.times[0] - self.half:
            return
        self.times.pop(0)
        x = picture / (255 * (gain or cfg.MATRIX_BRIGHTNESS))
        show = lambda y: (np.clip(y, 0, 1) ** (1 / 2.2) * 255).astype(np.uint8)      # noqa: E731
        cell = np.full((134, 1024 + 16 + 512 + 8, 3), 34, np.uint8)
        cell[3:131, 4:1028] = np.repeat(np.repeat(show(x), 2, 0), 2, 1)
        cell[35:99, 1040:1552] = show(seen(x))
        self.cells.append((cell, f"{t:.2f} s   {label}"))

    def save(self, path):
        from PIL import Image, ImageDraw
        img = Image.fromarray(np.concatenate([c for c, _ in self.cells]))
        d = ImageDraw.Draw(img)
        for i, (_, label) in enumerate(self.cells):
            d.text((1040, i * 134 + 12), label, fill=(210, 210, 210), font_size=18)
        img.save(path)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("trace", type=Path)
    ap.add_argument("design")
    ap.add_argument("out", type=Path)
    ap.add_argument("--from", dest="start", type=float, default=0.0)
    ap.add_argument("--to", dest="end", type=float)
    ap.add_argument("--screen", action="store_true")
    ap.add_argument("--count", type=int, default=14)
    ap.add_argument("--name", default="", help='"Title - Artist"')
    a = ap.parse_args()
    from PIL import Image

    from .render import FPS, draw
    from .trace import Trace
    if a.screen:
        tr = Trace(a.trace)
        sheet = Contact(np.linspace(a.start, min(a.end or tr.seconds, tr.seconds), a.count, endpoint=False), FPS)
        draw(tr, a.design, a.start, a.end, keep=sheet.keep, song=a.name.partition(" - ")[::2] if a.name else None)
        return sheet.save(a.out)
    Image.fromarray(picture(draw(Trace(a.trace), a.design, a.start, a.end))).save(a.out)


if __name__ == "__main__":
    main()
