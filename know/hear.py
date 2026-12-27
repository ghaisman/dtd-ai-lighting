"""From a stretch of a song's sound to what is kept of it: no sound, only measurements.

    raw = blank(seconds)                    a song of which nothing is known yet
    add(raw, x, at)                         x: one channel, 44.1 kHz, that began `at` seconds into the song
    whole(raw)                              the same with its gaps filled, ready for whole.understand

raw: fine, kick (loudness, bytes), beat (the network's scores), heard ([[from, to], ...] seconds), and the spectral peaks by
which the song tracker knows it by ear (peaks_t, peaks_k). About a megabyte for a song.
"""
from __future__ import annotations

import numpy as np

from choreo.songs.measure import EDGES, FINE, FLOOR, FRAME, MIDS, RATE, SR, _bank, _bytes, _db, _power, loudness
from listen.beat_net import FPS, Mel, Net
from songbrain import fp

STEP = 97020                # samples after which all the looks below fall on the same moments again: 2.2 s
FP_FPS = fp.SR / fp.HOP
SCORE = 16.0                # the network's scores are kept as whole numbers, this many to one
EDGE_S = 0.3                # what was heard first and last in a stretch isn't trusted


def blank(seconds):
    n = int(seconds * RATE) + 1
    return {"fine": np.zeros((n, len(MIDS)), np.uint8), "kick": np.zeros((n, 1), np.uint8), "beat": np.full((int(seconds * FPS) + 1, 2), -4 * SCORE, np.int8),
            "heard": np.zeros((0, 2)), "peaks_t": np.zeros(0, np.uint16), "peaks_k": np.zeros(0, np.uint16), "gain": np.float32(0)}


def measure(x, rest=lambda: None):
    """What there is to know of the sound itself. rest() is called every now and then: it may wait."""
    size = 20 * STEP
    fine, kick = [], []
    low, high, thump = _bank(4096, EDGES), _bank(1024, EDGES), _bank(1024, np.array([0, 60, 150.]))
    for a in range(0, len(x), size):                                        # 44 s at a time: little memory, and room to rest
        rest()
        lead = min(a, 10 * FINE)                                            # looks reach back and ahead
        part = x[a - lead:a + size + 10 * FINE]
        k = slice(lead // FINE, (lead + min(size, len(x) - a)) // FINE)
        both = _power(part, 1024, FINE, np.vstack([high, thump]))[k]
        slow = _power(part, 4096, FINE, low)[k]
        n = min(len(both), len(slow))
        fine.append(np.where(MIDS < 200, slow[:n], both[:n, :len(MIDS)]))
        kick.append(both[:n, len(MIDS):])
    mel, net, score = Mel(), Net(), []
    for i in range(0, len(x), FRAME):
        if i % (25 * FRAME) == 0:
            rest()
        score += [net.step(m) for m in mel.push(x[i:i + FRAME])]
    rest()
    t, k = prints(x)
    return {"fine": _bytes(_db(np.concatenate(fine))), "kick": _bytes(_db(np.concatenate(kick))),
            "beat": np.clip(np.rint(np.array(score).reshape(-1, 2) * SCORE), -127, 127).astype(np.int8), "peaks_t": t, "peaks_k": k}


def prints(x):
    """(frame, bin) of the peaks that songbrain.fp makes its index of."""
    import soxr
    t, k = fp.peaks(fp.logspec(np.asarray(soxr.resample(x, SR, fp.SR, quality="HQ"), np.float32)))
    return t.astype(np.uint16), k.astype(np.uint16)


def add(raw, x, at, rest=lambda: None):
    """Takes in a stretch of the song; what was heard before stays. raw is changed."""
    x = np.asarray(x, np.float32)
    x = np.pad(x, (int(round(at * SR)), 0)) if 0 <= at < 0.5 else x[max(0, int(round(-at * SR))):]          # from the very beginning
    begin = 0 if at < 0.5 else int(np.ceil(at * SR / STEP)) * STEP
    if at >= 0.5:
        x = x[begin - int(round(at * SR)):]
    if len(x) < 4 * SR:
        return raw
    gain = float(raw["gain"]) or loudness(x)                                # all stretches of a song as loud as the first
    raw["gain"] = np.float32(gain)
    got = measure(x * gain, rest)
    a, b = begin / SR + (EDGE_S if begin else 0), min((begin + len(x)) / SR - EDGE_S, (len(raw["fine"]) - 1) / RATE)
    known = lambda t: np.any([(t >= u) & (t < v) for u, v in raw["heard"]] or [np.zeros(len(t), bool)], 0)         # noqa: E731
    for name, rate in (("fine", RATE), ("kick", RATE), ("beat", FPS)):
        i0, new = int(round(begin / SR * rate)), got[name]
        i = np.arange(len(new)) + i0
        ok = (i < len(raw[name])) & (i / rate >= a) & (i / rate < b)
        ok &= ~known(i / rate)
        raw[name][i[ok]] = new[ok]
    t = got["peaks_t"].astype(int) + int(round(begin / SR * FP_FPS))
    ok = (t / FP_FPS >= a) & (t / FP_FPS < b) & (t < 65535) & ~known(t / FP_FPS)
    t, k = np.r_[raw["peaks_t"], t[ok]].astype(np.uint16), np.r_[raw["peaks_k"], got["peaks_k"][ok]].astype(np.uint16)
    order = np.lexsort((k, t))
    raw["peaks_t"], raw["peaks_k"] = t[order], k[order]
    raw["heard"] = join([*raw["heard"].tolist(), [a if begin else 0.0, b]])
    return raw


def join(spans, gap=0.7):
    """Stretches of time that touch or overlap become one."""
    out = []
    for a, b in sorted(s for s in spans if s[1] > s[0]):
        if out and a <= out[-1][1] + gap:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return np.array(out, float).reshape(-1, 2)


def whole(raw):
    """As measure.load gives it. What wasn't heard is like what is next to it, so that nothing seems to happen at the edges."""
    n = min(len(raw["fine"]), len(raw["kick"]))
    d = {k: raw[k][:n].astype(np.float32) * 0.4 + FLOOR for k in ("fine", "kick")}
    d["beat"] = raw["beat"].astype(np.float32) / SCORE
    t = np.arange(n) / RATE
    heard = np.any([(t >= a) & (t < b) for a, b in raw["heard"]] or [np.zeros(n, bool)], 0)
    if heard.any() and not heard.all():
        edge = np.flatnonzero(np.diff(np.r_[True, heard, True].astype(int)))
        for a, b in zip(edge[::2], edge[1::2]):
            near = np.r_[max(0, a - int(6 * RATE)):a, b:min(n, b + int(6 * RATE))]
            near = near[heard[near]]
            for k in ("fine", "kick"):
                d[k][a:b] = 10 * np.log10((10 ** (d[k][near] / 10)).mean(0) + 1e-10) if len(near) else FLOOR
    d["about"] = {"seconds": n / RATE, "heard": raw["heard"].tolist()}
    return d


def of_zip(d):
    """raw from a zip that learn.py made (measure.load): the mix. By ear it can't be recognised until it has been heard here once."""
    raw = blank(d["about"].get("duration") or d["about"]["seconds"])
    for k in ("fine", "kick"):
        n = min(len(raw[k]), len(d[k]))
        raw[k][:n] = np.clip(np.rint((d[k][:n] - FLOOR) / 0.4), 0, 255)
    n = min(len(raw["beat"]), len(d["beat"]))
    raw["beat"][:n] = np.clip(np.rint(d["beat"][:n] * SCORE), -127, 127)
    raw["heard"] = np.array([[0.0, d["about"]["seconds"]]])
    raw["gain"] = np.float32(0)
    return raw
