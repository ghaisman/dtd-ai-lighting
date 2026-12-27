"""A whole song understood at once: `understand(d)` makes what the lights need from what measure.py measured.

    beats      [[seconds, beat], ...]: straight lines between them; the last tempo goes on. Beat 0 is the first "one"
    counts     [[beat, k], ...]: from that beat on, bars begin at beats k, k + 4, k + 8 ...
    drops      [{"at", "size", "sure"}]: size 0..1 next to the biggest one of the song
    parts      [[seconds, kind, energy]]: kind is "intro", "groove", "break", "build", "drop" or "outro"; energy 0..1
    holes      [[from, to]]: the music stops for a moment. walls: one sound stands, no drums
    energy     one number 0..100 for each bar
    end        when the last sound that matters is over

All in seconds from the beginning of the song.
"""
from __future__ import annotations

import json

import numpy as np
from scipy.ndimage import median_filter, uniform_filter1d

from choreo.songs.measure import RATE
from choreo.songs.understand import attacks

from .beats import track
from .moments import SURE, Judge, Song, choose

BUILD_BARS = 16             # a build is never longer
HOLE_S = 0.15
APART_S = 0.45              # and not more often than this
HOLE_DB = 16.0              # that much softer than what is around it
SPLIT = 4.0                 # bars: no part is shorter, but for what a drop cuts off
KINDS = ("intro", "groove", "break", "build", "drop", "outro")


def understand(d, judge=None) -> dict:
    seconds = float(d["about"]["seconds"])
    beats, first, sure = track(d["beat"][:, 0], d["beat"][:, 1], attacks(d), seconds)
    song = Song(d, (beats, first, sure))
    judge = judge or Judge.load()
    out = {"seconds": round(seconds, 3), "bpm": 0.0, "beats": [], "counts": [], "sure": round(sure, 2)}
    drops = []
    c = song.moments()
    if len(c):
        score = judge.score(song.evidence(c))
        drops = [(float(c[i] / RATE), float(score[i])) for i in choose(c / RATE, score)]
    ones = np.zeros(0)
    if len(beats) >= 16:
        zero = int(np.flatnonzero((np.arange(len(beats)) - first) % 4 == 0)[0])
        out["beats"] = [[round(float(t), 4), int(k - zero)] for t, k in _corners(beats)]
        change = [0, *(np.flatnonzero(np.diff(first)) + 1)]
        out["counts"] = [[int(k - zero), int((first[k] - zero) % 4)] for k in change]
        out["bpm"] = round(60 / float(np.median(np.diff(beats))), 2)
        ones = beats[(np.arange(len(beats)) - first) % 4 == 0]
    else:
        ones = np.arange(0, seconds, 2.0)               # no beat to speak of: two seconds do for a bar
    out["end"] = round(_end(song), 2)
    out["holes"], out["walls"] = _holes(song), _walls(song)
    proof = [1 / (1 + float(np.exp(SURE - s))) for _, s in drops]         # 0.5: just enough
    size = [v * (0.6 + 0.4 * p) for v, p in zip(_sizes(song, [t for t, _ in drops]), proof)]        # rather a small answer to a doubtful one
    out["drops"] = [{"at": round(t, 3), "size": round(float(v), 2), "sure": round(p, 2)} for (t, _), v, p in zip(drops, size, proof)]
    bars = _bars(song, ones, seconds)
    out["energy"] = [int(100 * e) for e in bars["energy"]]
    out["bars"] = [round(float(t), 3) for t in ones] if len(out["counts"]) > 1 or not out["beats"] else []
    out["parts"] = _parts(song, ones, bars, [t for t, _ in drops], out["end"], beats)
    return json.loads(json.dumps(out, default=float))       # plain numbers


def _corners(beats):
    """(time, number) of as few beats as will do: straight lines between them pass every beat within 4 ms."""
    keep, a = [0], 0
    n = len(beats)
    while a < n - 1:
        lo, hi = a + 1, n - 1

        def fits(b):
            line = np.interp(np.arange(a, b + 1), [a, b], beats[[a, b]])
            return np.abs(line - beats[a:b + 1]).max() < 0.004
        if fits(hi):
            lo = hi
        else:
            step = 1
            while lo + step < hi and fits(lo + step):
                lo, step = lo + step, step * 2
            while step > 1:
                step //= 2
                if lo + step < hi and fits(lo + step):
                    lo += step
        keep.append(lo)
        a = lo
    return [(beats[k], k) for k in keep]


def _end(song):
    loud = uniform_filter1d(song.power["all"] + song.power["low"], int(0.2 * RATE))
    on = np.flatnonzero(10 * np.log10(loud + 1e-10) > song.top["all"] - 26)
    return (on[-1] + 1) / RATE if len(on) else song.n / RATE


def _holes(song):
    """Where the music is gone for a moment: also just before a drop, where the echo of the last sound still fades."""
    v = 10 * np.log10(song.power["all"] + song.power["low"] + 1e-10)
    soft = uniform_filter1d(v, 5)
    around = np.maximum(np.roll(uniform_filter1d(v, int(1.5 * RATE)), int(0.9 * RATE)), np.roll(uniform_filter1d(v, int(1.5 * RATE)), -int(0.9 * RATE)))
    top = max(song.top["all"], song.top["low"])
    gone = (soft < around - HOLE_DB) & (soft < top - HOLE_DB) & (around > top - 14)
    edge = np.flatnonzero(np.diff(np.r_[0, gone.astype(int), 0]))
    out = []
    for a, b in zip(edge[::2], edge[1::2]):
        while b < song.n - 1 and v[b] < v[min(b + 2, song.n - 1)] - 1.5:                 # up to where it is really back ...
            b += 1
        back = max(0, a - int(0.3 * RATE))                      # ... and from where it stopped, not where the echo is gone
        near = v[back:a + 1]
        loud = np.flatnonzero(near > np.quantile(v[max(0, a - int(RATE)):a + 1], 0.75) - 7)
        a = back + int(loud[-1]) + 1 if len(loud) else a
        a, b = a / RATE, b / RATE
        if b - a < HOLE_S:
            continue
        if out and a - out[-1][1] < 0.08:
            out[-1][1] = round(float(b), 3)
        else:
            out.append([round(float(a), 3), round(float(b), 3)])
    out = [h for h in out if h[1] - h[0] < 6 and h[0] > 1]
    # chopped sound is a rhythm and no row of blackouts: only the long holes in it count
    alone = lambda h: sum(abs(h[0] - o[0]) < 6 for o in out) <= 3 or h[1] - h[0] > 0.4        # noqa: E731
    out = [h for h in out if alone(h)]
    return [h for i, h in enumerate(out) if not i or h[0] - out[i - 1][0] > APART_S]


def _walls(song):
    """[from, to] where one sound stands at full weight and nothing strikes."""
    k = np.arange(0, song.n - 1, int(0.1 * RATE))
    full = (song.loud("low", k, 0, 0.1) > song.top["low"] - 5) & (song.loud("all", k, 0, 0.1) > song.top["all"] - 8)
    still = song.attack[np.minimum(k[:, None] + np.arange(int(0.1 * RATE)), song.n - 1)].max(1) < 0.25 * song.sharp
    on = median_filter((full & still).astype(int), 3)
    edge = np.flatnonzero(np.diff(np.r_[0, on, 0]))
    return [[round(float(k[a] / RATE), 2), round(float(k[min(b, len(k) - 1)] / RATE), 2)] for a, b in zip(edge[::2], edge[1::2]) if b - a >= 10]


def _sizes(song, drops):
    """How big each drop is next to the biggest: how loud, how much it adds, how long it lasts."""
    if not drops:
        return []
    k = np.rint(np.array(drops) * RATE).astype(int)
    loud = np.clip(song.loud("all", k, 0, 12) - song.top["all"], -12, 3) + np.clip(song.loud("low", k, 0, 12) - song.top["low"], -12, 3)
    adds = np.clip(song.loud("low", k, 0, 4) - song.loud("low", k, -6, -0.05), 0, 20) + np.clip(song.loud("all", k, 0, 4) - song.loud("all", k, -4, -0.05), 0, 12)
    lasts = np.array([np.mean(song.loud("low", c + (np.arange(24) * RATE).astype(int), 0, 1) > song.top["low"] - 9) for c in k])
    v = loud / 12 + adds / 32 + lasts
    return list(np.clip(1 - (v.max() - v) / 2, 0.3, 1))


def _bars(song, ones, seconds):
    """What each bar is like: low, all, high (dB below the song's full swing), busy (attacks), energy 0..1"""
    ends = np.r_[ones[1:], min(seconds, ones[-1] + (ones[-1] - ones[-2] if len(ones) > 1 else 2))] if len(ones) else ones
    k = np.rint(ones * RATE).astype(int)
    out = {}
    for b in ("low", "all", "hi", "air"):
        out[b] = np.array([song.loud(b, np.array([a]), 0, max(0.1, e - s))[0] for a, s, e in zip(k, ones, ends)]) - song.top[b]
    c = np.r_[0, np.cumsum(song.attack)] / RATE / song.sharp
    i, j = np.clip(k, 0, song.n), np.clip(np.rint(ends * RATE).astype(int), 0, song.n)
    out["busy"] = (c[j] - c[i]) / np.maximum(0.1, ends - ones)
    busy = out["busy"] / max(1e-6, np.quantile(out["busy"], 0.9)) if len(ones) else out["busy"]
    out["energy"] = np.clip(0.45 * (1 + np.clip(out["all"], -20, 0) / 20) + 0.35 * (1 + np.clip(out["low"], -15, 0) / 15) + 0.2 * np.clip(busy, 0, 1), 0, 1)
    return out


def _parts(song, ones, bars, drops, end, beats):
    """[[seconds, kind, energy], ...]"""
    n = len(ones)
    if n < 4:
        return [[0.0, "groove", 0.5]]
    look = np.stack([np.clip(bars["low"], -24, 3), np.clip(bars["all"], -24, 3), 0.7 * np.clip(bars["hi"], -24, 3), 0.5 * np.clip(bars["air"], -24, 3), 12 * bars["busy"] / max(1e-6, bars["busy"].max())], 1)
    period = float(np.median(np.diff(ones)))
    drop_bar = [int(np.argmin(np.abs(ones - t))) for t in drops]
    # where it changes: the bars before against the bars after, at the places of the phrases
    new = np.zeros(n)
    for i in range(2, n - 1):
        new[i] = np.sqrt(((look[max(0, i - 4):i].mean(0) - look[i:i + 4].mean(0)) ** 2).mean()) + 0.5 * np.sqrt(((look[i - 1] - look[i]) ** 2).mean())
    phase = np.bincount(np.arange(n) % 8, new, 8)
    base = int(np.argmax([phase[k] + 0.7 * phase[(k + 4) % 8] for k in range(8)]))
    if drop_bar:                                                    # drops know best where phrases begin
        votes = np.bincount(np.array(drop_bar) % 8, minlength=8)
        base = int(np.argmax(votes + 1e-3 * np.array([phase[k] for k in range(8)])))
    near = (np.arange(n) - base) % 8
    new *= np.where(near == 0, 1.35, np.where(near == 4, 1.2, np.where(near % 2 == 0, 1.0, 0.8)))
    cuts = {0} | set(drop_bar)
    for i in np.argsort(-new):
        if new[i] < 2.6:
            break
        if all(abs(int(i) - c) >= SPLIT for c in cuts):
            cuts.add(int(i))
    bass = bars["low"] > -10
    full = bars["energy"]
    starts = []
    for i in sorted(cuts):
        starts.append([i, ""])
    for d in drop_bar:                                              # what leads up to a drop is a build, as far back as it grows
        a = _build(bars, d)
        if a < d and not any(a < c < d for c in drop_bar):
            starts = [s for s in starts if not a < s[0] < d and not (s[0] == a)] + [[a, "build"]]
    starts = sorted(starts)
    out = []
    for (i, kind), nxt in zip(starts, [s[0] for s in starts[1:]] + [n]):
        e = float(full[i:nxt].mean())
        low = bass[i:nxt].mean() > 0.5
        since = next((d for d in drop_bar[::-1] if d <= i), None)
        if i in drop_bar:
            kind = "drop"
        elif not kind and out and out[-1][1] == "drop" and since is not None and low and i - since < 32 and e > 0.85 * out[-1][2] and nxt - i >= 2:
            kind = "drop"                                           # its second half
        elif not kind:
            kind = "groove" if low else "break"
        out.append([float(ones[i]), kind, e])
    if drops:                                                       # a drop is where it is, on the bar line or not
        for p in out:
            t = min(drops, key=lambda x: abs(x - p[0]))
            if p[1] == "drop" and abs(t - p[0]) < period * 0.6:
                p[0] = t
    if out and out[0][1] in ("break", "groove") and (len(out) > 1 and out[0][2] < 0.8 * max(p[2] for p in out)):
        out[0][1] = "intro"
    if len(out) > 1 and out[-1][1] in ("break", "groove") and out[-1][2] < 0.8 * max(p[2] for p in out):
        out[-1][1] = "outro"
    out[0][0] = 0.0
    return [[round(t, 3), kind, round(e, 2)] for t, kind, e in out if t < end or t == 0]


def _build(bars, d):
    """The bar where the way up to the drop at bar d begins."""
    best, where = 0.0, d
    for a in (4, 8, 12, 16):
        i = d - a
        if i < 1 or a > BUILD_BARS:
            break
        inside = slice(i, d)
        if (bars["low"][inside] > -5).mean() > 0.6 and bars["all"][inside].mean() > -3:
            break                                                   # that is still in full swing: another part
        x = np.arange(a) - (a - 1) / 2
        tilt = lambda v: float((x * np.clip(v[inside], -24, 3)).sum() / (x * x).sum() * a)      # noqa: E731 - dB gained on the way
        grows = max(tilt(bars["hi"]), tilt(bars["air"]), 0) + 10 * float((x * bars["busy"][inside]).sum() / (x * x).sum() * a)
        step = abs(np.clip(bars["all"], -24, 3)[max(0, i - 2):i].mean() - np.clip(bars["all"], -24, 3)[i:i + 2].mean())
        v = grows + 0.7 * step + (1.0 if a == 8 else 0)
        if v > best + 0.5:
            best, where = v, i
    return where if best > 1.5 else max(0, d - 4) if d >= 5 and bars["low"][d - 4:d].mean() < -5 else d
