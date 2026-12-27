"""Drawing for readers that see a picture once and at about 1500 pixels: big type, few things."""
from __future__ import annotations

from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFont

BACK, PANEL, INK, DIM, LINE = "#191919", "#101010", "#f2f2f2", "#a8a8a8", "#5a5a5a"
# one color per meaning, the same in every picture
HUES = ("#338ced", "#e76624", "#00a888", "#d28e05", "#e24d8b", "#0aac23", "#9887ef", "#eb6263")
_HEAT = np.array([[0, 0, 4], [24, 15, 62], [69, 16, 119], [114, 31, 129], [159, 47, 127], [205, 64, 113], [241, 96, 93], [253, 149, 103], [254, 202, 141], [252, 253, 191]], float)


@lru_cache(None)
def font(size):
    return ImageFont.load_default(size)


def heat(x, lo, hi):
    """Numbers to colors, dark to bright."""
    u = np.clip((np.asarray(x, float) - lo) / (hi - lo), 0, 1) * (len(_HEAT) - 1)
    i = np.minimum(u.astype(int), len(_HEAT) - 2)
    return (_HEAT[i] + (_HEAT[i + 1] - _HEAT[i]) * (u - i)[..., None]).astype(np.uint8)


class Canvas:
    def __init__(self, w, h):
        self.im = Image.new("RGB", (w, h), BACK)
        self.d = ImageDraw.Draw(self.im)
        self.w, self.h = w, h

    def text(self, x, y, s, size=20, color=INK, anchor="la", back=None):
        f = font(size)
        if back:
            b = self.d.textbbox((x, y), s, font=f, anchor=anchor)
            self.d.rectangle((b[0] - 4, b[1] - 3, b[2] + 4, b[3] + 3), fill=back)
        self.d.text((x, y), s, font=f, fill=color, anchor=anchor)

    def width(self, s, size=20):
        return self.d.textlength(s, font=font(size))

    def line(self, *xy, color=LINE, width=1):
        self.d.line(xy, fill=color, width=width)

    def box(self, x0, y0, x1, y1, color=PANEL, outline=None, width=1):
        self.d.rectangle((x0, y0, max(x0, x1), max(y0, y1)), fill=color, outline=outline, width=width)

    def picture(self, rgb, x, y, w, h, soft=True):
        """rgb: rows from the top."""
        self.im.paste(Image.fromarray(np.ascontiguousarray(rgb)).resize((max(1, int(w)), max(1, int(h))), Image.BILINEAR if soft else Image.NEAREST), (int(x), int(y)))

    def area(self, xs, v, y0, y1, color):
        """A filled curve, v 0..1, from the bottom y1 to the top y0."""
        ys = y1 - np.clip(v, 0, 1) * (y1 - y0)
        self.d.polygon([(xs[0], y1), *zip(xs, ys), (xs[-1], y1)], fill=color)

    def curve(self, xs, v, y0, y1, color, width=2):
        self.d.line([(a, y1 - float(np.clip(b, 0, 1)) * (y1 - y0)) for a, b in zip(xs, v)], fill=color, width=width)

    def save(self, path):
        self.im.save(path)


class Axis:
    """The horizontal axis of time, shared by all panels of a picture."""

    def __init__(self, c: Canvas, song, a, b, x0, x1):
        self.c, self.song, self.a, self.b, self.x0, self.x1 = c, song, a, b, x0, x1

    def x(self, t):
        return self.x0 + (np.asarray(t) - self.a) / (self.b - self.a) * (self.x1 - self.x0)

    def beats(self):
        """[(time, bar, beat, part)]: part 0 on a beat, 1..3 sixteenths between."""
        s = self.song
        k0, k1 = int(np.ceil(s.clock.beat(self.a) * 4 - 0.01)), int(np.floor(s.clock.beat(self.b) * 4 + 0.01))
        return [(s.clock.pos(k / 4), k // (4 * s.beats) + 1, k // 4 % s.beats + 1, k % 4) for k in range(k0, k1 + 1)]

    def ruler(self, y, seconds=True, sixteenths=None):
        """Bars, beats and seconds above the panels; returns where the panels begin."""
        c, got = self.c, self.beats()
        per = (self.x1 - self.x0) / max(1e-6, len(got) / 4)          # pixels per beat
        for t, bar, beat, part in got:
            x = float(self.x(t))
            if part == 0 and beat == 1 and x < self.x1 - 40:
                c.text(x + 5, y, f"bar {bar}" if per * self.song.beats > 90 else f"{bar}", 26 if per * self.song.beats > 60 else 18, INK)
            if part == 0 and per > 34 and x < self.x1 - 8:
                c.text(x + 5, y + 32, f"{beat}", 20, INK if beat == 1 else DIM)
            if part and per > 170 and x < self.x1 - 8:
                c.text(x + 5, y + 35, (".25", ".5", ".75")[part - 1], 16, DIM)
        step = next(s for s in (0.1, 0.25, 0.5, 1, 2, 5, 10, 20, 60) if s / (self.b - self.a) * (self.x1 - self.x0) > 85)
        y2 = y + (60 if per > 34 else 32)
        if seconds:
            for k in range(int(np.ceil(self.a / step)), int(self.b / step) + 1):
                x = float(self.x(k * step))
                if x < self.x1 - 50:
                    c.line(x, y2 + 2, x, y2 + 18, color=DIM)
                    c.text(x + 4, y2, f"{k * step:g} s", 16, DIM)
            y2 += 22
        return y2

    def grid(self, y0, y1, ticks=True):
        """Lines through a panel: bars strong, beats thin, sixteenths as ticks at its edges."""
        got = self.beats()
        per = (self.x1 - self.x0) / max(1e-6, len(got) / 4)
        for t, bar, beat, part in got:
            x = float(self.x(t))
            if part == 0 and beat == 1:
                self.c.line(x, y0, x, y1, color="#ffffff", width=2)
            elif part == 0 and per > 14:
                self.c.line(x, y0, x, y1, color="#8a8a8a")
            elif part and per > 60 and ticks:
                self.c.line(x, y0, x, y0 + 7, color="#8a8a8a")
                self.c.line(x, y1 - 7, x, y1, color="#8a8a8a")
