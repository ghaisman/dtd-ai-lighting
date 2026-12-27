"""What the eye finds in the sharp picture, as numbers: where something starts, what is new there, lines that glide,
holes, held notes and wobbles. All times in seconds, levels in dB, pitches as MIDI notes."""
from __future__ import annotations

import numpy as np

from .song import RATE, ROWS, db, power, smooth

LOOK = np.array([0, 1, 2, 3, 4, 5, 6, 8, 10, 12, 15, 18, 22, 26, 31, 37, 44, 52, 62, 74, 88])      # a sound is looked at finely at first, then coarser (looks of 5 ms)
FLOOR = 48                                          # dB below the loudest: silence
PAIRS = len(ROWS) // 2                              # two semitones are one row of a patch


def two(s):
    """Rows of two semitones."""
    return db(0.5 * (power(s[:, :PAIRS * 2:2]) + power(s[:, 1:PAIRS * 2:2]))).astype(np.float32)


def peaks(curve, least, apart):
    """Looks of the peaks above least (a number or a curve), no two closer than `apart` seconds."""
    from ..understand import peaks as p
    i = p(np.where(curve > least, curve, 0), RATE, 0, apart)
    return i[(curve > least)[i]] if len(i) else i


def onsets(s, apart=0.05):
    """[look, ...] where something starts, in any part of the spectrum. s: rows of two semitones."""
    x = np.maximum(s, s.max() - FLOOR)
    up = np.maximum(0, x[3:] - x[:-3])                 # within 15 ms
    up = np.pad(up, ((2, 1), (0, 0)))
    solid = np.clip((x - x.max() + FLOOR) / 25, 0, 1)
    up *= np.minimum(1, np.roll(solid, -3, 0))
    # a sound may live in a few rows only: every part of the spectrum has its own say
    parts = np.array_split(np.arange(x.shape[1]), 6)
    c = np.stack([up[:, p].mean(1) for p in parts], 1)
    c = np.maximum(c.max(1) * 0.75, c.mean(1) * 1.5)
    c = np.convolve(c, [.25, .5, .25], "same")
    local = smooth(c, RATE * 1.0)
    i = peaks(c, np.maximum(1.6, 1.5 * local), apart)
    return i, c[i]


# ── what begins at a moment, as a small picture: looks x rows of two semitones ─────────────────
LONG = np.diff(LOOK).astype(np.float32)
WEIGH = np.sqrt(LONG) / np.sqrt(LONG).mean()        # a later look covers more time, but is less sure


def patches(s, at, shift=0):
    """(level of each look and row, level before) at every place of `at`, as (places, cells) and (places, rows)."""
    x = np.maximum(s, s.max() - FLOOR)
    c = np.cumsum(np.vstack([np.zeros_like(x[:1]), x, np.repeat(x[-1:], LOOK[-1] + 5, 0)]).astype(np.float64), 0)
    a = np.clip(at + shift, 12, len(s) - 2)
    p = np.stack([(c[a + LOOK[k + 1]] - c[a + LOOK[k]]) / LONG[k] for k in range(len(LONG))], 1)
    return p.astype(np.float32), ((c[a - 2] - c[a - 9]) / 7).astype(np.float32)


def fresh(p, before, top):
    """0..1 for every cell: is this loud, and louder than before?"""
    return np.clip(p - before[:, None], 0, 20) / 20 * np.clip((p - top + FLOOR - 6) / 24, 0, 1)


def _cells(w, most=140):
    w = (w * WEIGH[:, None]).ravel()
    i = np.argsort(-w)[:most]
    i = i[w[i] > 0.02 * w.max()]
    return i, w[i]


def alike(t, w, looks):
    """How alike a sound (levels t, weights w) and each place are, 0..1. looks: [(cells of p, rises), ...] for small shifts."""
    i, w = _cells(w)
    best = 0
    for p, rise in looks:
        d = p[:, i] - t.ravel()[i]
        d -= np.clip(np.median(d[:, :48], 1), -6, 4)[:, None]
        hidden = (d > 5) & (rise[:, i] < 6)              # something louder was there already: says nothing
        seen = np.where(hidden, 0, w)
        s = (np.exp(-(d / 4) ** 2) * seen).sum(1) / np.maximum(1e-6, seen.sum(1))
        best = np.maximum(best, np.where(seen.sum(1) > w.sum() / 2, s, 0))
    return best


def contains(t, w, looks):
    """(score, gain, shift): is this sound in each place, with other things on top or not? It has to begin there."""
    i, w = _cells(w, 220)
    out = []
    for p, rise in looks:
        d = p[:, i] - t.ravel()[i]
        g = np.clip(np.quantile(d, .4, axis=1), -6, 4)
        d -= g[:, None]
        seen = np.where(d > 5, 0, w)
        n = np.maximum(1e-6, seen.sum(1))
        s, new = (np.exp(-(d / 4) ** 2) * seen).sum(1) / n, ((rise[:, i] > 4) * seen).sum(1) / n
        out.append((np.where((n > .55 * w.sum()) & (new > .6), s, 0), g))
    s = np.array([o[0] for o in out])
    k = s.argmax(0)
    j = np.arange(s.shape[1])
    return s[k, j], np.array([o[1] for o in out])[k, j], k


def wobble(level, a, b):
    """(rate in Hz, depth in dB, clearness 0..1) of a regular up and down of a level (dB over time) between looks a and b."""
    x = level[a:b]
    if len(x) < 0.3 * RATE:
        return 0.0, 0.0, 0.0
    x = np.maximum(x, x.max() - 30)
    t = np.linspace(-1, 1, len(x))
    x = x - np.polyval(np.polyfit(t, x, 2), t)
    f = np.abs(np.fft.rfft(x * np.hanning(len(x)), 8192)) ** 2
    hz_ = np.arange(len(f)) * RATE / 8192
    ok = (hz_ > max(2.5, 2.4 * RATE / len(x))) & (hz_ < 26)
    if not ok.any() or f[1:].sum() < 1e-9:
        return 0.0, 0.0, 0.0
    k = int(np.argmax(np.where(ok, f, 0)))
    width = max(2, int(2.2 * 8192 / len(x)))
    clear = f[max(1, k - width):k + width].sum() + f[max(1, 2 * k - width):2 * k + width].sum()
    return float(hz_[k]), float(np.quantile(x, .9) - np.quantile(x, .1)), float(min(1, clear / f[1:].sum()))


def tonal(sharp):
    """dB by which the strongest line stands over its surroundings (three semitones to both sides), for every look."""
    x = sharp[:, :84]
    p = power(x)
    c = np.cumsum(np.pad(p, ((0, 0), (4, 3)), mode="edge"), 1)
    around = db((c[:, 7:] - c[:, :-7]) / 7)
    loud = np.clip((x - x.max(1, keepdims=True) + 20) / 10, 0, 1)
    return ((x - around) * loud).max(1)


def stretches(yes, least):
    """[(from, to), ...] in looks where yes holds for at least so many seconds."""
    d = np.flatnonzero(np.diff(np.r_[0, np.asarray(yes, int), 0]))
    return [(int(a), int(b)) for a, b in zip(d[::2], d[1::2]) if (b - a) / RATE >= least]


def around(level, seconds, q=.75):
    """The usual level near every moment: a quantile of `seconds` around it."""
    n, step = len(level), int(.1 * RATE)
    w = int(seconds / 2 * RATE)
    at = np.arange(0, n, step)
    return np.interp(np.arange(n), at, [np.quantile(level[max(0, i - w):i + w], q) for i in at])


def holes(layer, bar_s, least=.05):
    """[{t0, t1, deep, what}]: moments where the sound drops away and comes back. what: "all", or "bass" where only that is gone."""
    loud, low, out = layer.loud, layer.level(0, 150), []
    usual = around(loud, 2 * bar_s)
    solid = usual > loud.max() - 26
    for a, b in stretches((loud < usual - 13) & solid, least):
        out.append({"t0": a / RATE, "t1": b / RATE, "deep": float((usual - loud)[a:b].max()), "what": "all"})
    usual_low = around(low, 2 * bar_s)
    gone = (low < usual_low - 16) & (usual_low > low.max() - 14) & (loud > usual - 13)
    for a, b in stretches(gone, .25 * bar_s / 4):
        out.append({"t0": a / RATE, "t1": b / RATE, "deep": float((usual_low - low)[a:b].max()), "what": "bass"})
    return sorted(out, key=lambda h: h["t0"])


def holds(layer, least):
    """[(t0, t1)]: something sounds and does not change for so many seconds, no attack, no wobble: the moment stands still."""
    s = smooth(two(layer.sharp), 9)
    loud = smooth(layer.loud, 9)
    lag = int(.12 * RATE)
    solid = np.clip((s - s.max() + 40) / 15, 0, 1)
    move = np.zeros(len(s))
    move[lag:] = (np.abs(s[lag:] - s[:-lag]) * solid[lag:]).sum(1) / np.maximum(1, solid[lag:].sum(1))
    still = (move < 2.6) & (loud > loud.max() - 30)
    still = np.convolve(still, np.ones(13), "same") > 8
    return [(a / RATE, b / RATE) for a, b in stretches(still, least)]


# ── lines that glide ──────────────────────────────────────────────────────────────────────────
STEP = 4                                            # looks: 20 ms
FINE_SPEEDS = (.1, .2, .35, .6, 1, 1.6, 2.5)        # rows a step: 5 to 125 semitones a second
BROAD = 16                                          # for slow and wide things, a riser of noise: 80 ms,
BROAD_SPEEDS = (.2, .35, .6, 1, 1.7)                # 2.5 to 21 semitones a second


def ridges(sharp, step=STEP, broad=False):
    """How far each note stands out of its surroundings, dB, every `step` looks."""
    from scipy.ndimage import median_filter, uniform_filter1d
    n = len(sharp) // step
    x = np.maximum(sharp[:n * step], sharp.max() - FLOOR).reshape(n, step, -1).mean(1)
    if broad:
        x = uniform_filter1d(uniform_filter1d(x, 7, axis=1, mode="nearest"), 5, axis=0, mode="nearest")
        r = (x - median_filter(x, (1, 49), mode="nearest")) * 1.6
    else:
        r = x - median_filter(x, (1, 21), mode="nearest")
    return np.clip(r, -6, 12) * np.clip((x - x.max() + 40) / 12, 0, 1)


def _longer(ridge, path):
    """Follows a line on at both of its ends as long as it can still be seen going the same way."""
    path = [(int(t), float(q)) for t, q in path]
    for back in (True, False):
        miss = 0
        while miss < 3:
            end, k = (path[0], path[min(len(path) - 1, 5)]) if back else (path[-1], path[max(0, len(path) - 6)])
            v = (end[1] - k[1]) / max(1, abs(end[0] - k[0]))
            t, q = end[0] + (-1 if back else 1), end[1] + v
            if not (0 <= t < len(ridge) and 2 <= q < ridge.shape[1] - 3) or abs(v) < .08:
                break
            i = int(round(q)) + np.arange(-1, 2)
            w = np.maximum(0, ridge[t, i]) + 1e-3
            miss = miss + 1 if w.max() < 3 else 0
            p = (t, .5 * q + .5 * float((i * w).sum() / w.sum()))
            path.insert(0, p) if back else path.append(p)
        path = path[miss:] if back else path[:len(path) - miss]
    path = np.array(path)
    return path, path[:, 0].astype(int)


def glides(sharp, broad=False):
    """[{t0, t1, from, to, path, stands}]: lines that rise or fall, a laser, a riser, a voice that slides.
    The best path through the picture whose slope changes only gradually; it may bend, not jump."""
    step, speeds = (BROAD, BROAD_SPEEDS) if broad else (STEP, FINE_SPEEDS)
    speeds = np.r_[-np.array(speeds[::-1]), speeds]
    ridge, worth = ridges(sharp, step, broad), 3.2                 # what a step has to stand out by to be worth it
    n, rows = ridge.shape
    k = len(speeds)
    away = np.clip(np.round(3 / np.abs(speeds)), 2, 25).astype(int)      # so many steps earlier or later a line of that speed is elsewhere; a held note is not
    pad = np.pad(np.maximum(0, ridge), ((25, 25), (0, 0)))
    at = np.arange(rows)[:, None] - speeds[None]
    lo = np.clip(np.floor(at).astype(int), 0, rows - 2)
    u = np.clip(at - lo, 0, 1).astype(np.float32)
    out_of = (at < 0) | (at > rows - 1)
    near = np.array([[max(0, j - 1), j, min(k - 1, j + 1)] for j in range(k)])
    near[k // 2 - 1, 2], near[k // 2, 0] = k // 2 - 1, k // 2          # up stays up
    best, came = np.zeros((n, rows, k), np.float32), np.zeros((n, rows, k), np.int8)
    s = np.zeros((rows, k), np.float32)
    col = np.arange(k)[None]
    for t in range(n):
        o = s[:, near]                                         # rows x speeds x 3 ways to get there
        c = o.argmax(2)
        o = np.take_along_axis(o, c[..., None], 2)[..., 0]
        p = o[lo, col] * (1 - u) + o[lo + 1, col] * u
        came[t] = near[col, c[np.where(u > .5, lo + 1, lo), col]]
        held = np.maximum(pad[t + 25 - away], pad[t + 25 + away]).T
        s = np.clip(np.where(out_of, 0, p) + ridge[t][:, None] - held - worth, 0, 120)      # no credit for later: a line that is gone is over
        best[t] = s
    used, out = np.zeros((n, rows), bool), []
    high = best.max(2)
    ends = [(t, i) for t in range(n - 1, -1, -1) for band in np.array_split(np.arange(rows), 9) if high[t, i := band[high[t, band].argmax()]] > 19]
    for t1, i in ends:                                         # from the end of the song: so every line is met at its own end first
        if used[t1, i]:
            continue
        j = int(best[t1, i].argmax())
        path, t, q = [], t1, float(i)
        while t >= 0 and best[t, int(round(q)), j] > 0:
            path.append((t, q))
            q2 = q - speeds[j]
            j = came[t, int(round(q)), j]
            q, t = q2, t - 1
            if not 0 <= q <= rows - 1:
                break
        path = np.array(path[::-1])
        tt, qq = path[:, 0].astype(int), np.clip(np.round(path[:, 1]).astype(int), 0, rows - 1)
        if used[tt, qq].mean() > .3:
            continue
        for d in range(-3, 4):
            used[tt, np.clip(qq + d, 0, rows - 1)] = True
        g = np.max([ridge[tt, np.clip(qq + d, 0, rows - 1)] for d in (-1, 0, 1)], 0)
        good = np.flatnonzero(g > 3)
        if len(good) < 6:
            continue
        a, b = good[0], good[-1] + 1                            # begins and ends where it really stands out
        move, dur = abs(path[b - 1, 1] - path[a, 1]), (b - a) * step / RATE
        gap = max((len(z) for z in "".join("." if v else "x" for v in g[a:b] > 2.5).split(".")), default=0)
        # from note to note is no glide: a line has no holes
        if dur < (1.5 if broad else .16) or move < (12 if broad else 6) or g[a:b].mean() < 5 or (g[a:b] > 2.5).mean() < .82 or gap * step / RATE > max(.06, .12 * dur):
            continue
        # does what is around the line move with it, or do the same notes stand there a moment later? Then it's crossing held notes
        lag = int(np.clip(np.ceil(2.5 * (b - a) / move), 1, max(1, (b - a) // 2)))
        i0, i1 = np.arange(a, b - lag), np.arange(a + lag, b)
        rows_at = lambda i, q: pad[25 + tt[i][:, None], np.clip(q[:, None] + np.arange(-4, 5), 0, rows - 1)]      # noqa: E731
        now, moved, stayed = rows_at(i0, qq[i0]), rows_at(i1, qq[i1]), rows_at(i1, qq[i0])
        if (now * moved).sum() / np.sqrt((moved ** 2).sum() + 1) < 1.12 * (now * stayed).sum() / np.sqrt((stayed ** 2).sum() + 1):
            continue
        path, tt = _longer(ridge, path[a:b])
        a, b = 0, len(path)
        out.append({"t0": float(tt[a] * step / RATE), "t1": float((tt[b - 1] + 1) * step / RATE), "from": float(ROWS[0] + path[a, 1]), "to": float(ROWS[0] + path[b - 1, 1]),
                    "path": [(round(float(x * step / RATE), 3), round(float(ROWS[0] + y), 1)) for x, y in path[a:b]], "stands": float(g[a:b].mean()), "broad": broad})
    keep = []                                                   # overtones run along with their line: one line
    for g in sorted(out, key=lambda g: -g["stands"] * (g["t1"] - g["t0"])):
        v = lambda x: (x["to"] - x["from"]) / (x["t1"] - x["t0"])      # noqa: E731
        if not any(min(g["t1"], q["t1"]) - max(g["t0"], q["t0"]) > .5 * (g["t1"] - g["t0"]) and .4 < v(g) / v(q) < 2.5 for q in keep):
            keep.append(g)
    return sorted(keep, key=lambda g: g["t0"])
