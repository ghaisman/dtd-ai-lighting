"""Every beat and bar of a whole song, from the beat network's scores.

A song is known to its end here, so this can wait for proof: the strongest way through all steady lines of beats is
looked for at once, with both sides of every moment. The beat may glide or start afresh, but each costs something. The
exact times then come from the attacks of the drums, which are sharper than the network.
"""
from __future__ import annotations

import numpy as np

from choreo.songs.measure import RATE
from listen.beat_line import BIAS, CLIP, LATE, PERIODS, taste
from listen.beat_net import FPS

PHASES = 64
CHUNK = 2 * FPS             # frames in which the beat may change once
JUMP = 45.0                 # what it costs to start a new line of beats: about ten beats plainly heard
GLIDE = 0.6                 # for each step of tempo (0.2 %) the line bends
BENDS = np.array([-12, -8, -5, -3, -2, -1, 0, 1, 2, 3, 5, 8, 12])
SHIFT = 22.0                # what it costs to count the bar anew from some beat on
SNAP_S = 0.035              # how far from its beat an attack may be
STEADY_S = 0.012            # beats this close to one line: the song has one tempo


def track(beat, down, attack, seconds):
    """beat, down: the network's scores, FPS a second. attack: how much starts, RATE a second.
    -> (times of the beats, number of the first beat of a bar (mod 4) for each beat, how sure 0..1)"""
    path, lines = _way(np.clip(beat - BIAS, -CLIP, CLIP))
    beats, joined = _walk(path, lines, seconds)
    if len(beats) < 8:
        return beats, np.zeros(len(beats), int), 0.0
    beats = _exact(beats, joined, attack)
    at = np.clip(np.rint((beats - LATE) * FPS).astype(int), 1, len(beat) - 2)
    heard = np.max([beat[at - 1], beat[at], beat[at + 1]], 0)
    sure = float(np.clip((np.mean(np.clip(heard - BIAS, -CLIP, CLIP)) + 1) / 4, 0, 1))
    vote = np.max([down[at - 1], down[at], down[at + 1]], 0) - BIAS
    return beats, _bars(np.clip(vote, -CLIP, CLIP)), sure


def _way(e):
    """For each chunk of the song the (period, phase) of the best way through all of them."""
    n = len(e) // CHUNK + 1
    rows = np.arange(len(PERIODS))
    frames = (PERIODS * FPS / PHASES)[:, None]                  # frames in one step of the phase
    near = np.arange(-int(1 / frames.min()) - 1, int(1 / frames.min()) + 3)
    score = np.zeros((n, len(PERIODS), PHASES), np.float32)
    flat = rows[:, None] * PHASES
    for i, v in enumerate(e):
        at = (i / FPS + LATE) / PERIODS % 1 * PHASES
        cell = np.floor(at)[:, None].astype(int) + near
        w = np.maximum(0, 1 - np.abs(cell - at[:, None]) * frames)
        score[i // CHUNK].reshape(-1)[flat + cell % PHASES] += v * w
    score += (taste(PERIODS) * CHUNK / FPS)[:, None].astype(np.float32)
    best, back = score[0].copy(), []
    for k in range(1, n):
        t = k * CHUNK / FPS
        turns = t / PERIODS
        new = np.full(best.shape, best.max() - JUMP, np.float32)
        come = np.full(best.shape, -1, np.int32)
        for b in BENDS:
            src = rows + b
            ok = (src >= 0) & (src < len(rows))
            # the same place in the beat at time t, whatever the period: phase' = phase + t/p' - t/p, in turns
            roll = np.rint((turns[ok] - turns[src[ok]]) * PHASES).astype(int)
            j = (np.arange(PHASES)[None] - roll[:, None]) % PHASES
            v = best[src[ok][:, None], j] - GLIDE * abs(b)
            better = v > new[ok]
            new[ok] = np.where(better, v, new[ok])
            come[ok] = np.where(better, src[ok][:, None] * PHASES + j, come[ok])
        back.append((come, int(best.argmax())))
        best = new + score[k]
        best -= best.max()
    at = int(best.argmax())
    path = [at]
    joined = []
    for come, top in back[::-1]:
        c = int(come.flat[at])
        joined.append(c >= 0)
        at = c if c >= 0 else top
        path.append(at)
    path = np.array(path[::-1])
    return np.stack([PERIODS[path // PHASES], (path % PHASES) / PHASES], 1), [True] + joined[::-1]


def _walk(path, lines, seconds):
    """Beat by beat along the way. -> (times, does each follow from the one before)"""
    out, joined = [], []
    t = None
    for k, (p, phase) in enumerate(path):
        a, b = k * CHUNK / FPS, min((k + 1) * CHUNK / FPS, seconds)
        first = (np.ceil(a / p - phase) + phase) * p
        if t is not None and lines[k]:                      # go on from the last beat; a hair's difference is no new beat
            step = first - t
            first = first + p if step < 0.5 * p else first - p if step > 1.5 * p and first - p > t + 0.5 * p else first
        elif t is not None and first - t < 0.5 * p:
            first += p
        while first < b:
            joined.append(lines[k] or bool(len(out) and out[-1] >= a))
            out.append(first)
            t = first
            first += p
    return np.array(out), np.array(joined, bool)


def _exact(beats, joined, attack):
    """Puts the beats where the drums are. A stretch with one tempo becomes one straight line."""
    out = beats.copy()
    cuts = [0, *np.flatnonzero(~joined[1:]) + 1, len(beats)]
    w = int(SNAP_S * RATE)
    v = np.minimum(attack, np.quantile(attack, 0.997))
    smooth = np.convolve(v, [0.25, 0.5, 0.25], "same")
    for a, b in zip(cuts, cuts[1:]):
        x = beats[a:b]
        if len(x) < 4:
            continue
        k = np.arange(len(x))
        for reach in (w, w, w // 2):                         # closer and closer
            i = np.clip(np.rint(x * RATE).astype(int), reach, len(smooth) - reach - 1)
            near = smooth[i[:, None] + np.arange(-reach, reach + 1)]
            top = near.argmax(1)
            weight = np.clip(near.max(1) - np.median(near, 1), 0, None)
            weight = weight / max(1e-6, np.quantile(weight, 0.8))
            weight = np.clip(weight, 0, 1.5) * ((top > 0) & (top < 2 * reach))
            at = (i - reach + top) / RATE
            line = _line(k, at, weight)
            off = np.abs(at - line)[weight > 0.4]
            steady = len(off) > 6 and np.quantile(off, 0.6) < STEADY_S and np.abs(line - x).max() < 0.12
            x = line if steady else _bent(at, x, weight)
        out[a:b] = x
    return out


def _line(k, y, w):
    w = w.copy() + 1e-9
    for _ in range(8):
        A = np.stack([np.ones(len(k)), k], 1) * w[:, None]
        c = np.linalg.lstsq(A, y * w, rcond=None)[0]
        fit = c[0] + c[1] * k
        w = w / (1 + ((y - fit) / 0.006) ** 2) ** 0.5
        w = np.maximum(w, 1e-9)
    return fit


def _bent(y, x, w, stiff=30.0):
    """The smoothest line of beats near the attacks: no two neighbours differ much in length."""
    from scipy.linalg import solveh_banded
    n = len(y)
    w = w.copy()
    for _ in range(5):
        # minimize sum w (z - y)^2 + stiff * sum (second difference of z)^2, and a little pull to the old line
        d = np.zeros((3, n))
        c = np.zeros(n)
        c[:-2] += 1
        c[1:-1] += 4
        c[2:] += 1
        d[2] = w + 0.02 + stiff * c
        o1 = np.zeros(n)
        o1[1:-1] += -2
        o1[2:] += -2
        d[1] = stiff * o1
        o2 = np.zeros(n)
        o2[2:] = 1
        d[0] = stiff * o2
        z = solveh_banded(d, w * y + 0.02 * x)
        w = w / (1 + ((y - z) / 0.01) ** 2) ** 0.5
    return z


def _bars(vote):
    """For each beat the number (mod 4) of the beats that begin a bar around it. A cut in the song may shift them."""
    n = len(vote)
    best = np.zeros(4)
    back = np.empty((n, 4), int)
    for i in range(n):
        stay, top = best, int(best.argmax())
        jump = best[top] - SHIFT
        back[i] = np.where(stay >= jump, np.arange(4), top)
        best = np.maximum(stay, jump)
        best[i % 4] += vote[i]
    out = np.empty(n, int)
    s = int(best.argmax())
    for i in range(n - 1, -1, -1):
        out[i] = s
        s = back[i, s]
    return out
