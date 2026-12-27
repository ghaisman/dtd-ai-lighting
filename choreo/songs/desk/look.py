"""One moment of a song at any zoom: as a picture for eyes that read pictures, and in words and numbers."""
from __future__ import annotations

import numpy as np

from . import ears
from .paint import BACK, DIM, HUES, INK, LINE, Axis, Canvas, heat
from .song import HZ, RANGES, RATE, ROWS, Song, db, hz, note, power
from .sounds import catalogue

LEFT, WIDE = 190, 1540
EDGE = [90, 300, 2000, 7000]                                # between the ranges
NAMES = [r[0] for r in RANGES]


def spectrum(c, ax, layer, y0, y1, label=None, marks=True):
    """The sharp picture between y0 and y1."""
    a, b = int(max(0, ax.a) * RATE), int(ax.b * RATE) + 1
    s = layer.sharp[a:b]
    top = float(np.quantile(layer.sharp.max(1), .995))
    x0, x1 = float(ax.x(a / RATE)), float(ax.x((a + len(s)) / RATE))
    c.box(ax.x0, y0, ax.x1, y1)
    c.picture(heat(s.T[::-1], top - 46, top - 1), x0, y0, x1 - x0, y1 - y0)
    y = lambda f: y1 - (np.log2(f / HZ[0]) * 12 + .5) / len(ROWS) * (y1 - y0)      # noqa: E731
    if y1 - y0 > 260:
        for f in (50, 100, 200, 500, 1000, 2000, 5000, 10000):
            c.line(LEFT - 8, y(f), LEFT, y(f), color=DIM)
            c.text(LEFT - 12, y(f), f"{f // 1000}k" if f >= 1000 else f"{f}", 18, DIM, "rm")
        if marks:
            for n, lo, hi in ((n, max(33, lo), min(16000, hi)) for n, lo, hi in RANGES):
                c.text(10, (y(lo) + y(hi)) / 2, n, 22, INK, "lm")
                c.line(10, y(lo), 60, y(lo), color=LINE)
    if label:
        c.text(10, (y0 + y1) / 2, label, 24, INK, "lm") if y1 - y0 <= 260 else c.text(ax.x0 + 10, y0 + 8, label, 24, INK, back=BACK)
    ax.grid(y0, y1)


def loudness(c, ax, layer, y0, y1, label="loudness"):
    a, b = int(max(0, ax.a) * RATE), int(ax.b * RATE) + 1
    top = float(np.quantile(layer.loud, .995))
    v = 1 + (layer.loud[a:b] - top) / 36
    c.box(ax.x0, y0, ax.x1, y1)
    c.area(ax.x((a + np.arange(len(v))) / RATE), v, y0, y1, "#8f8f8f")
    c.text(10, y0 + 2, label, 22)
    for d in (12, 24):
        y = y0 + d / 36 * (y1 - y0)
        c.line(ax.x0, y, ax.x1, y, color="#3c3c3c")
        c.text(LEFT - 12, y, f"-{d} dB", 16, DIM, "rm")
    ax.grid(y0, y1)


def happening(song, a, b, stem=None):
    """[(label, [(t0, t1, text)])] of every voice heard between two times, then glides, then holes."""
    cat, rows = catalogue(song), []
    for v in cat.voices:
        got = [(t, t + n, f.id) for f in v.sounds for t, n in zip(f.t, f.lengths) if t < b and t + n > a and stem in (None, f.layer)]
        if got:
            rows.append((f"{v.id} {v.name}", sorted(got)))
    rows = sorted(sorted(rows, key=lambda r: -sum(min(b, y) - max(a, x) + .1 for x, y, _ in r[1]))[:12], key=lambda r: (len(r[0].split()[0]), r[0]))
    got = [(p, q, w) for p, q, w in song.words if p < b and q > a] if stem in (None, "vocals") else []
    if got:
        rows.append(("words", got))
    got = [(t, t + .03, "") for t, n, lo, hi, w in cat.loose if a <= t < b and w > 25 and stem in (None, n)]
    if got:
        rows.append(("other starts", got))
    got = [(g["t0"], g["t1"], f"{note(g['from'])} to {note(g['to'])}") for g in cat.glides if g["t0"] < b and g["t1"] > a and stem in (None, g["layer"])]
    if got:
        rows.append(("glides", got))
    got = [(h["t0"], h["t1"], "" if h["what"] == "all" else "bass only") for h in ears.holes(song.layers[stem or 'mix'], song.beats * song.beat_s(a)) if h["t0"] < b and h["t1"] > a]
    if got:
        rows.append(("holes", got))
    return rows


def lanes(c, ax, rows, y, high=30):
    """Rows of labelled bars; returns where they end."""
    for k, (label, got) in enumerate(rows):
        color = "#d8d8d8" if label in ("holes", "other starts") else HUES[k % len(HUES)]
        c.box(ax.x0, y, ax.x1, y + high - 4)
        size = 20
        while c.width(label, size) > LEFT - 22 and size > 13:
            size -= 1
        c.text(10, y + high / 2 - 2, label, size, INK, "lm")
        ax.grid(y, y + high - 4, False)
        bars = []
        for t0, t1, text in got:
            x0, x1 = float(np.clip(ax.x(t0), ax.x0, ax.x1)), float(np.clip(ax.x(t1), ax.x0, ax.x1))
            if x1 - x0 >= 1 or x0 < ax.x1 - 2:
                bars.append((x0, max(x0 + 4, x1 - 2), text))
        for x0, x1, _ in bars:
            c.box(x0, y + 3, x1, y + high - 7, color=color)
        for k2, (x0, x1, text) in enumerate(bars):                      # its name inside if it fits, else behind it if there is room
            free = bars[k2 + 1][0] if k2 + 1 < len(bars) else ax.x1
            w = c.width(text, 18) + 9
            if text and w < min(x1, free) - x0:
                c.text(x0 + 5, y + high / 2 - 2, text, 18, "#000000", "lm")
            elif text and w < free - x1:
                c.text(x1 + 4, y + high / 2 - 2, text, 18, INK, "lm")
        y += high
    return y


def picture(song: Song, bar, bars=2.0, stem=None, path="look.png", sounds=True):
    """Draws it and says where it is."""
    a, b = song.time(bar), song.time(bar + bars)
    if a > song.seconds or b < 0:
        raise SystemExit(f"{song.title} has bars 1 to {song.bars}.")
    if stem and stem not in song.layers:
        raise SystemExit(f"This recording has {', '.join(song.layers)}, no '{stem}'.")
    layers = [song.layers[stem]] if stem else list(song.stems.values()) or [song.mix]
    rows = happening(song, a, b, stem) if sounds else []
    each = 560 if len(layers) == 1 else 200
    high = 150 + len(layers) * (each + 12) + 130 + len(rows) * 30 + 40
    c = Canvas(WIDE, high)
    ax = Axis(c, song, a, b, LEFT, WIDE - 12)
    c.text(10, 10, f"{song.title}: {span(song, bar, bars)}" + (f", only the {stem}" if stem else ""), 32)
    c.text(WIDE - 12, 18, f"{a:.2f} to {b:.2f} s", 24, DIM, "ra")
    y = ax.ruler(56) + 4
    for la in layers:
        spectrum(c, ax, la, y, y + each, None if la.name == "mix" else la.name)
        y += each + 12
    loudness(c, ax, song.layers[stem or "mix"], y, y + 90)
    y += 102
    y = lanes(c, ax, rows, y)
    c.im = c.im.crop((0, 0, WIDE, int(y + 12)))
    c.save(path)
    return path


def span(song, bar, bars):
    last = bar + bars
    if bar == int(bar) and last == int(last):
        return f"bar {bar:g}" if bars == 1 else f"bars {bar:g} to {last - 1:g}"
    t0, t1 = song.time(bar), song.time(last)
    return f"{song.place(t0)} to {song.place(t1)}"


def text(song: Song, bar, bars=1.0, stem=None, step=4) -> str:
    """The same, sixteenth by sixteenth. step: parts of a beat."""
    la = song.layers[stem or "mix"]
    a, b = song.time(bar), song.time(bar + bars)
    cat = catalogue(song)
    ranges = [la.level(lo, hi) for _, lo, hi in RANGES]
    tops = [np.quantile(r, .99) for r in ranges]
    loud, top = la.loud, np.quantile(la.loud, .99)
    starts = sorted((t, f.id, f.kind) for f in cat.sounds for t in f.t if stem in (None, f.layer) or not song.stems)
    n0, n1 = int(round(song.clock.beat(a) * step)), int(round(song.clock.beat(b) * step))
    tone = ears.tonal(la.sharp[max(0, int(a * RATE)):int(b * RATE) + 1])
    out = [f"{song.title}, {span(song, bar, bars)}, {a:.2f} to {b:.2f} s" + (f", only the {stem}" if stem else ""),
           "loud: dB under the song's loudest. sub/bass/mid/high/air: 9 = as loud as this range gets, 0 = 36 dB less or silent, a dash = lower still.",
           "place     time    loud  s b m h a  what happens"]
    glides = [g for g in cat.glides if g["t1"] > a and g["t0"] < b and stem in (None, g["layer"])]
    holes = [h for h in ears.holes(la, song.beats * song.beat_s(a)) if h["t1"] > a and h["t0"] < b]
    seen, before = set(), None
    for k in range(n0, n1):
        t0, t1 = song.clock.pos(k / step), song.clock.pos((k + 1) / step)
        i, j = max(0, int(t0 * RATE)), max(1, int(t1 * RATE))
        if i >= len(loud):
            break
        lv = [np.quantile(r[i:j], .8) - q for r, q in zip(ranges, tops)]
        digits = " ".join("-" if v < -38 else str(int(np.clip(round(9 + v / 4), 0, 9))) for v in lv)
        now = float(np.quantile(loud[i:j], .8) - top)
        say = [f"{d} ({kd})" + ("" if abs(t - t0) < .025 else f" at +{(t - t0) * 1000:.0f} ms") for t, d, kd in starts if t0 - .02 <= t < t1 - .02]
        say += [f"another sound starts ({hz(lo)} to {hz(hi)})" for t, n, lo, hi, w in cat.loose if t0 - .02 <= t < t1 - .02 and w > 25 and stem in (None, n)]
        for g in glides:
            if t0 - .02 <= g["t0"] < t1 - .02 or (g["t0"] < a and k == n0):
                say.append(f"glide {'up' if g['to'] > g['from'] else 'down'} {note(g['from'])} to {note(g['to'])}, {g['t1'] - g['t0']:.2f} s")
        say += [f'"{w}"' for p, q, w in song.words if t0 - .02 <= p < t1 - .02 and stem in (None, "vocals")]
        for h in holes:
            if t0 - .02 <= h["t0"] < t1 - .02 or (h["t0"] < a and k == n0):
                say.append(f"HOLE{' in the bass' if h['what'] == 'bass' else ''}, {(h['t1'] - h['t0']) * 1000:.0f} ms, {h['deep']:.0f} dB deep")
        if before is not None and now - before > 6 and not say:
            say.append(f"louder by {now - before:.0f} dB")
        if before is not None and now - before < -6 and not any("HOLE" in x for x in say):
            say.append(f"drops {before - now:.0f} dB")
        x = la.sharp[i:j]
        q = db(power(x[:, 24:84]).mean(0))
        m = i - max(0, int(a * RATE))
        if np.median(tone[m:m + j - i]) > 7 and q.max() > x.max() - 20:
            p = int(ROWS[24 + int(q.argmax())])
            if p not in seen:
                say.append(f"note {note(p)}")
            seen = {p}
        before = now
        part = (k / step) % 1
        out.append(f"{song.place(t0, step):8}{t0:8.2f}{now:7.0f}  {digits}  {'; '.join(say)}" if part == 0 or say else f"{'  ' + format(part, 'g')[1:]:8}{t0:8.2f}{now:7.0f}  {digits}")
    return "\n".join(out)
