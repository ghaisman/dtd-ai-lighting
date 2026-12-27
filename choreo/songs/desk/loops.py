"""Which bars repeat which, and what is new or missing in a repeat.

A bar is compared with the most similar bar before it: what that one doesn't have, not even a little earlier or
higher, is new, and what it has and this one lacks is missing. Where another similar bar had it, that is said.
"""
from __future__ import annotations

import numpy as np

from . import ears
from .paint import DIM, INK, PANEL, Canvas, heat
from .song import HZ, RATE, ROWS, Song, hz, note
from .sounds import catalogue

COLS = 128                                                  # looks at one bar of four beats: 1/32 of a beat
SAME = .55                                                  # of the usual difference between two bars


def _bars(song, layer):
    """(bars, COLS, rows of two semitones) dB, on the grid, also where the tempo bends."""
    s = ears.two(layer.sharp)
    s = np.maximum(s, s.max() - ears.FLOOR)
    out = np.full((song.bars, COLS, s.shape[1]), s.max() - ears.FLOOR, np.float32)
    for b in range(song.bars):
        t = np.array([song.clock.pos((b + k / COLS) * song.beats) for k in range(COLS + 1)]) * RATE
        i = np.clip(np.round(t).astype(int), 0, len(s))
        for k in range(COLS):
            if i[k + 1] > i[k]:
                out[b, k] = s[i[k]:i[k + 1]].mean(0)
    return out


def _spread(x, t=2, f=1, low=False):
    from scipy.ndimage import maximum_filter, minimum_filter
    size = (1,) * (x.ndim - 2) + (2 * t + 1, 2 * f + 1)
    return (minimum_filter if low else maximum_filter)(x, size, mode="nearest")


def compared(song: Song) -> dict:
    return song.cached("loops", lambda: _compared(song))


def _compared(song):
    x = _bars(song, song.mix)
    n = len(x)
    small = x.reshape(n, COLS // 4, 4, -1).mean(2)
    small = small[:, :, :small.shape[2] // 2 * 2].reshape(n, COLS // 4, -1, 2).mean(3)
    top = x.max()
    far = np.zeros((n, n))
    for i in range(n):                                       # loud cells count, small differences don't
        w = np.clip((np.maximum(small, small[i]) - top + 38) / 20, 0, 1)
        far[i] = (np.clip(np.abs(small - small[i]) - 2.5, 0, 14) * w).sum((1, 2)) / np.maximum(8, w.sum((1, 2)))
    lines = _ridges(song)
    usual = np.median(far[np.triu_indices(n, 1)])
    far /= usual
    out = []
    for i in range(n):
        near = [j for j in np.argsort(far[i, :i]) if far[i, j] < SAME][:4] if i else []
        out.append({"like": [int(j) + 1 for j in near], "far": [float(far[i, j]) for j in near], "new": [], "gone": []})
        if not near:
            near = [int(np.argmin(far[i, :i]))] if i and far[i, :i].min() < .8 else []      # roughly alike: the big differences are still worth telling
            out[-1]["roughly"] = near[0] + 1 if near else None
        if near:
            refs = x[near]
            new, gone = x[i] - _spread(refs, 3, 2), _spread(refs, 3, 2, low=True) - x[i]
            out[-1]["new"] = _things(song, i, new, x[i], top, 1, near)
            new = lines[i] - _spread(lines[near], 5, 1)                 # a line may be new without being louder than what was there
            out[-1]["new"] = _lines(song, i, new, near, lines[i], out[-1]["new"])
            out[-1]["gone"] = _things(song, i, gone, refs[0], top, -1, near)
    letters = _letters(far)
    return {"bars": out, "far": far, "letters": letters}


def _ridges(song):
    """(bars, COLS, notes): what stands out as a line, on the grid."""
    r = np.maximum(0, ears.ridges(song.mix.sharp))
    out = np.zeros((song.bars, COLS, r.shape[1]), np.float32)
    for b in range(song.bars):
        t = np.array([song.clock.pos((b + (k + .5) / COLS) * song.beats) for k in range(COLS)]) * RATE / ears.STEP - .5
        a = np.clip(t.astype(int), 0, len(r) - 2)
        u = np.clip(t - a, 0, 1)[:, None]
        out[b] = r[a] * (1 - u) + r[a + 1] * u
    return out


def _lines(song, bar, all_, near, now, known):
    """Adds glides and held notes that the other bars don't have at this place."""
    from scipy.ndimage import label
    cat, t0, t1 = catalogue(song), song.time(bar + 1), song.time(bar + 2)
    out, d = [], all_[0]
    for g in cat.glides:
        if not t0 - .05 <= g["t0"] < t1 - .1 or abs(g["to"] - g["from"]) < 8 or g["t1"] - g["t0"] > 1.5 * (t1 - t0):
            continue
        p = np.array([((song.clock.beat(t) - bar * song.beats) / song.beats * COLS, q - ROWS[0]) for t, q in g["path"]])
        p = p[(p[:, 0] >= 0) & (p[:, 0] < COLS)].astype(int)
        if len(p) < 5:
            continue
        q = np.clip(p[:, 1], 0, now.shape[1] - 1)
        # do the others have a line that goes the same way? Follow this one's path in them, give or take a sixteenth
        along = lambda j, s: np.mean(np.minimum(8, np.max([_ahead(song, j, p[:, 0], s)[np.arange(len(q)), np.clip(q + e, 0, now.shape[1] - 1)] for e in (-1, 0, 1)], 0)))      # noqa: E731, B023
        has = [max(along(j, s) for s in range(-6, 7, 2)) > .7 * along(bar, 0) for j in near]
        if not has[0]:
            f = lambda m: float(440 * 2 ** ((m - 69) / 12))      # noqa: E731
            lo, hi = sorted((g["from"], g["to"]))
            out.append({"t0": g["t0"], "t1": g["t1"], "low": f(lo), "high": f(hi), "db": g["stands"], "glide": (f(g["from"]), f(g["to"])), "ids": [], "as": [j + 1 for j, h in zip(near, has) if h],
                        "weight": 60 * g["stands"] * (hi - lo) ** .5 * (g["t1"] - g["t0"]) ** .5})
    lab, n = label(d > 5, np.ones((3, 3)))
    for k in range(1, n + 1):
        ti, fi = np.nonzero(lab == k)
        if ti.max() - ti.min() < COLS / song.beats * .4 or fi.max() - fi.min() > 4:
            continue
        a, b = (song.clock.pos((bar + v / COLS) * song.beats) for v in (ti.min(), ti.max() + 1))
        m = int(np.median(fi))
        w = float(d[lab == k].sum()) * 1.2
        if w > 150:
            out.append({"t0": float(a), "t1": float(b), "low": float(HZ[max(0, m - 1)]), "high": float(HZ[min(len(HZ) - 1, m + 1)]), "db": float(d[lab == k].mean()), "note": int(ROWS[m]), "ids": [], "weight": w,
                        "as": [j + 1 for j, o in zip(near[1:], all_[1:]) if o[lab == k].mean() < .4 * d[lab == k].mean()]})
    same = lambda a, b: min(a["t1"], b["t1"]) - max(a["t0"], b["t0"]) > 0 and a["low"] < b["high"] * 1.1 and b["low"] < a["high"] * 1.1      # noqa: E731
    known = [g for g in known if not any("glide" in q and same(g, q) for q in out)]
    out = [q for q in out if "glide" in q or not any(same(g, q) for g in known + [z for z in out if "glide" in z])]
    return sorted(known + out, key=lambda g: -g["weight"] * (1.8 if "glide" in g else 1))[:6]


_CACHE = {}


def _ahead(song, bar, cols, shift):
    if _CACHE.get("song") is not song:
        _CACHE.clear()
        _CACHE.update(song=song, lines=_ridges(song))
    return _CACHE["lines"][bar][np.clip(cols + shift, 0, COLS - 1)]


def _things(song, bar, all_, level, top, sign, near):
    """Connected patches of a difference as [{t0, t1, low, high, db, weight, what}], the biggest first."""
    from scipy.ndimage import label
    d = all_[0]
    yes = (d > 4) & (level > top - 34)
    lab, n = label(_spread(yes.astype(np.uint8), 1, 1) > 0, np.ones((3, 3)))
    cat, out = catalogue(song), []
    for k in range(1, n + 1):
        m = (lab == k) & yes
        if m.sum() < 24 or sign < 0 and np.ptp(np.nonzero(m)[0]) < COLS / song.beats * .15:
            continue
        ti, fi = np.nonzero(m)
        w = float((d * m * np.clip((level - top + 38) / 20, 0, 1)).sum())
        a, b = np.quantile(ti, (.03, .97))
        t0, t1 = (song.clock.pos((bar + q / COLS) * song.beats) for q in (a, b + 1))
        lo, hi = (int(np.quantile(fi, q)) for q in (.05, .95))
        g = {"t0": float(t0), "t1": float(t1), "low": float(HZ[2 * lo]), "high": float(HZ[min(len(HZ) - 1, 2 * hi + 1)]), "db": float(d[m].mean()), "weight": w}
        g["as"] = [j + 1 for j, o in zip(near[1:], all_[1:]) if o[m].mean() < .4 * d[m].mean()]
        g["weight"] *= 1 - .6 * len(g["as"]) / max(1, len(near) - 1)
        # does it lean? the middle of each column against time
        cols = np.unique(ti)
        if t1 - t0 > .25:
            mid = np.array([np.average(fi[ti == c], weights=d[c, fi[ti == c]]) for c in cols])
            move = np.polyval(np.polyfit(cols, mid, 1), [cols[0], cols[-1]])
            if abs(move[1] - move[0]) > 5 and abs(np.corrcoef(cols, mid)[0, 1]) > .75:
                g["glide"] = (float(HZ[int(np.clip(2 * move[0], 0, len(HZ) - 1))]), float(HZ[int(np.clip(2 * move[1], 0, len(HZ) - 1))]))
        if sign > 0:
            line = [q for q in cat.glides if min(q["t1"], t1) - max(q["t0"], t0) > .5 * (q["t1"] - q["t0"]) and g["low"] < 440 * 2 ** ((max(q["from"], q["to"]) - 66) / 12) and g["high"] > 440 * 2 ** ((min(q["from"], q["to"]) - 72) / 12)]
            if line:
                q = max(line, key=lambda q: abs(q["to"] - q["from"]))
                g["glide"] = tuple(float(440 * 2 ** ((q[z] - 69) / 12)) for z in ("from", "to"))
                g["t0"], g["t1"] = q["t0"], q["t1"]
        g["ids"] = [f.id for f in cat.sounds if np.abs(f.t - t0).min() < .04 and f.about["high"] > g["low"] and f.about["low"] < g["high"]] if sign > 0 else []
        out.append(g)
    out.sort(key=lambda g: -g["weight"] * (1.8 if "glide" in g else 1))
    return [g for g in out if g["weight"] > 180][:5]


def _letters(far):
    """A letter for every bar: the same letter, the same bar."""
    names, first = [], []
    for i in range(len(far)):
        j = min(first, key=lambda j: far[i, j], default=None)
        if j is not None and far[i, j] < SAME:
            names.append(names[j])
        else:
            first.append(i)
            k = len(first) - 1
            names.append(chr(65 + k) if k < 26 else chr(97 + k - 26) if k < 52 else "*")
    return names


def _also(g):
    return f", as in bar {' and '.join(map(str, sorted(g['as'])[:2]))}" if g.get("as") else ""


def words(song, g, gone=False):
    """One patch in words."""
    span = g["t1"] - g["t0"]
    where = f"{song.place(g['t0'])}, {hz(g['low'])} to {hz(g['high'])}"
    if gone:
        return f"{where}, {span:.2f} s: not there this time ({g['db']:.0f} dB less)" + _also(g)
    if "glide" in g:
        a, b = g["glide"]
        what = f"a line gliding {'up' if b > a else 'down'} from {hz(a)} to {hz(b)}"
    elif "note" in g:
        what = f"a held note, {note(g['note'])}"
    elif g["high"] < 150:
        what = "more bass"
    elif span < .12:
        what = "a hit"
    elif g["low"] > 2500:
        what = "something bright" if span < .7 else "a bright layer"
    else:
        what = "a sound" if span < .7 else "a long sound"
    return f"{where}: {what}, {span:.2f} s, " + (f"stands out {g['db']:.0f} dB" if "note" in g or "glide" in g else f"{g['db']:.0f} dB over the loop") + (f" ({', '.join(g['ids'][:3])})" if g["ids"] else "") + _also(g)


def runs(c):
    """[(first, last, first of the original)]: stretches of at least two bars that come again."""
    n, out, used = len(c["bars"]), [], set()
    for i in range(1, n):
        if i in used:
            continue
        best = None
        for j in range(i):
            k = 0
            while i + k < n and j + k < i and c["far"][i + k, j + k] < SAME:
                k += 1
            if k >= 2 and (best is None or k > best[0]):
                best = (k, j)
        if best:
            out.append((i + 1, i + best[0], best[1] + 1))
            used.update(range(i, i + best[0]))
    return out


def text(song: Song, bar=None) -> str:
    c = compared(song)
    out = [f"{song.title}: {song.bars} bars. The same letter is the same bar (what differs is listed below); lines of 16, a bar line every 4."]
    if bar is None:
        for a in range(0, song.bars, 16):
            out.append(f"  bar {a + 1:3}  " + "  ".join("".join(c["letters"][k:k + 4]) for k in range(a, min(a + 16, song.bars), 4)))
        got = runs(c)
        if got:
            out += ["", "Comes again:  " + ";  ".join(f"{a}-{b} is {j}-{j + b - a}" for a, b, j in got)]
        out += ["", "What is new or missing, bar by bar (against the most similar bar before, the first one named):"]
    for i, b in enumerate(c["bars"]):
        if bar is not None and i + 1 != int(bar):
            continue
        like = f"like {', '.join(map(str, b['like'][:3]))} ({'almost the same' if b['far'][0] < .2 else 'the same with changes' if b['far'][0] < .4 else 'similar'})" if b["like"] else f"new; nearest is {b['roughly']}" if b.get("roughly") else "new"
        if not b["like"] and bar is None:
            out.append(f"bar {i + 1:3}  {like}")
            continue
        out.append(f"bar {i + 1:3}  {like}" + ("" if b["new"] or b["gone"] else ": nothing new"))
        out += [f"           + {words(song, g)}" for g in b["new"][:4]]
        out += [f"           - {words(song, g, True)}" for g in b["gone"][:3]]
    return "\n".join(out)


def picture(song: Song, bar=None, path="loops.png"):
    c = compared(song)
    if bar is None:
        n, px = song.bars, max(8, 1100 // song.bars)
        z = Canvas(110 + n * px + 20, 100 + n * px + 20)
        z.text(10, 10, f"{song.title}: which bars are alike (bright = the same)", 30)
        z.picture(heat(-c["far"], -1.1, -.1), 100, 90, n * px, n * px, soft=False)
        for b in range(0, n, 4):
            q = b * px
            z.text(94, 90 + q, str(b + 1), 18, INK if b % 16 == 0 else DIM, "ra")
            z.text(102 + q, 66, str(b + 1), 18, INK if b % 16 == 0 else DIM) if b % 8 == 0 else None
            if b % 16 == 0:
                z.line(100 + q, 90, 100 + q, 90 + n * px, color="#ffffff")
                z.line(100, 90 + q, 100 + n * px, 90 + q, color="#ffffff")
        z.save(path)
        return path
    i = int(bar) - 1
    b = c["bars"][i]
    ref = b["like"][0] if b["like"] else b.get("roughly")
    x = _bars(song, song.mix)
    top = x.max()
    rows = [(f"bar {i + 1}", x[i], None)]
    if ref:
        refs = x[[ref - 1]]
        new = np.clip(x[i] - _spread(refs, 3, 2).max(0), 0, None) * (x[i] > top - 34)
        gone = np.clip(_spread(refs, 3, 2, low=True).min(0) - x[i], 0, None) * (refs.min(0) > top - 34)
        rows = [(f"bar {ref}, the bar it repeats", x[ref - 1], None), rows[0], (f"new in bar {i + 1}", new, b["new"]), (f"missing in bar {i + 1}", gone, b["gone"])]
    h, w, left = 300, 1380, 90
    z = Canvas(left + w + 16, 60 + len(rows) * (h + 44))
    z.text(10, 10, f"{song.title}, bar {i + 1} ({song.time(i + 1):.2f} s)", 32)
    y = 60
    for name, im, marks in rows:
        z.text(left, y + 4, name, 24)
        y += 38
        z.picture(heat(im.T[::-1], top - 46, top - 1) if marks is None else heat(im.T[::-1], 0, 16), left, y, w, h)
        at = lambda f: y + h - (np.log2(f / HZ[0]) * 6 + .5) / x.shape[2] * h      # noqa: E731, B023
        for f in (50, 200, 1000, 5000):
            z.text(left - 10, at(f), f"{f // 1000}k" if f >= 1000 else str(f), 18, DIM, "rm")
        for k in range(song.beats):
            q = left + k * w / song.beats
            z.line(q, y, q, y + h, color="#ffffff" if k == 0 else "#8a8a8a")
            z.text(q + 5, y - 22, f"beat {k + 1}" if marks is None and k else "", 18, DIM)
        for g in (marks or [])[:4]:
            if "glide" in g or "note" in g:
                line = min((z for z in catalogue(song).glides), key=lambda z: abs(z["t0"] - g["t0"]) + abs(z["t1"] - g["t1"]), default=None) if "glide" in g else None
                pts = line["path"] if line and abs(line["t0"] - g["t0"]) < .02 else [(g["t0"], 69 + 12 * np.log2(f / 440)) for f in g["glide"]] if "glide" in g else [(g["t0"], g["note"]), (g["t1"], g["note"])]
                if len(pts) == 2:
                    pts = [pts[0], (g["t1"], pts[1][1])]
                z.d.line([(left + (song.clock.beat(t) - i * song.beats) / song.beats * w, at(440 * 2 ** ((p - 69) / 12))) for t, p in pts], fill="#00d8c0", width=4)
            q = left + (song.clock.beat(g["t0"]) - i * song.beats) / song.beats * w
            z.text(max(left + 4, q), max(y + 4, at(g["high"]) - 26), words(song, g).split(": ")[1].split(",")[0] if name.startswith("new") else "gone", 20, INK, back=PANEL)
        y += h + 6
    z.save(path)
    return path
