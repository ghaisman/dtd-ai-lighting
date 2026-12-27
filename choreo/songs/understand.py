"""From what learn.py wrote to what a show is drawn from (data/<song>.json, see tune.py).

    python -m choreo.songs.understand learned/rising-tides.zip rising_tides "Levity, Blanke" "Rising Tides"

Finds the steady grid, the bars, the parts and the notes. It prints what it is unsure of: read that,
look at the curves, and correct by hand (--bpm, --bar1) before a show is made.
"""
from __future__ import annotations

import argparse
import base64
import json
from pathlib import Path

import numpy as np

from listen.beat_net import FPS

from .measure import FAINT, MIDS, NOTES, RATE, load
from .tune import Time


class Clock(Time):
    def near(self, t):
        """The place on the grid (sixteenths, triplets and their halves) if it is within 12 ms, else t."""
        g = self.pos(round(self.beat(t) * 24) / 24)
        return g if abs(g - t) < 0.012 else t


def rises(db, back=3):
    """How much louder each band got within 15 ms, 0 when it didn't."""
    up = np.zeros_like(db)
    up[back:] = np.maximum(0, db[back:] - db[:-back])
    return up


def attacks(d):
    """One curve: how much starts at each moment (at RATE)."""
    fine = np.maximum(d["fine"], d["fine"].max() - 60)
    return rises(fine).mean(1)


def _line(curve, rate, period, seconds):
    """The best phase of beats with that period on the curve, and how much of it they catch."""
    t = np.arange(0, seconds - period, period)
    phases = np.arange(0, period, max(0.004, 1 / rate))
    at = ((t[None] + phases[:, None]) * rate)
    v = np.interp(at.ravel(), np.arange(len(curve)), curve).reshape(at.shape).mean(1)
    i = int(v.argmax())
    return v[i], phases[i]


def grid(d, bpm=None):
    """(bpm, time of a beat, score per tempo): one steady tempo for the whole song."""
    seconds = d["about"]["seconds"]
    beat = 1 / (1 + np.exp(-d["beat"][:, 0]))
    if bpm is None:
        tries = np.arange(64, 186, 0.1)
        got = np.array([_line(beat, FPS, 60 / b, seconds)[0] for b in tries])
        got *= np.exp(-0.5 * (np.log2(tries / 135) / 0.9) ** 2)            # of tempos in 2:1, the usual one
        bpm = tries[got.argmax()]
    fine = attacks(d)
    fine = np.minimum(fine, np.quantile(fine, 0.995))
    hear = np.interp(np.arange(len(fine)) / RATE * FPS, np.arange(len(beat)), beat)
    curve = fine * (0.05 + np.convolve(hear, np.ones(9) / 9, "same"))      # attacks where beats were heard
    tries = np.arange(bpm - 0.3, bpm + 0.3, 0.005)
    got = [_line(curve, RATE, 60 / b, seconds) for b in tries]
    i = int(np.argmax([g[0] for g in got]))
    return round(float(tries[i]), 3), got[i][1]


def bar(d, bpm, beat0, beats=4):
    """Seconds of the first downbeat at or after 0, and how clear it is (1 = no other beat comes close)."""
    down = 1 / (1 + np.exp(-d["beat"][:, 1]))
    p = 60 / bpm
    score = [_at(down, np.arange(beat0 + k * p, d["about"]["seconds"] - 0.1, beats * p)) for k in range(beats)]
    k = int(np.argmax(score))
    rest = sorted(score)[-2]
    return (beat0 + k * p) % (beats * p), 1 - rest / max(score[k], 1e-9)


def _at(curve, t):
    return float(np.interp(t * FPS, np.arange(len(curve)), curve).mean())


def peaks(curve, rate, least, apart):
    """Times of the peaks above `least`, no two closer than `apart` seconds (the stronger stays)."""
    i = np.flatnonzero((curve[1:-1] > curve[:-2]) & (curve[1:-1] >= curve[2:]) & (curve[1:-1] > least)) + 1
    keep, taken = [], np.zeros(len(curve) + 1, bool)
    w = int(apart * rate)
    for k in i[np.argsort(-curve[i])]:
        if not taken[max(0, k - w):k + w + 1].any():
            keep.append(k)
            taken[k] = True
    return np.array(sorted(keep), int)


def sweeps(d, seen):
    """[[seconds, strength], ...] of kicks: a burst above 280 Hz that has fallen through 250 Hz to the sub 60 ms
    later. `seen` are the kicks heard by the ear, which also takes other things for one: they need a thump too."""
    fine, thump = np.maximum(d["fine"], d["fine"].max() - 55), np.maximum(d["kick"][:, 0], d["kick"].max() - 45)
    soon = lambda c, n: np.lib.stride_tricks.sliding_window_view(np.pad(c, (0, n)), n).max(1)[:len(c)]      # noqa: E731
    top = rises(fine[:, (MIDS > 280) & (MIDS < 700)].mean(1)[:, None], 2)[:, 0]
    mid = soon(rises(fine[:, (MIDS > 200) & (MIDS < 290)].mean(1)[:, None], 2)[:, 0], 6)
    low = soon(rises(thump[:, None], 4)[:, 0], 12)
    loud = soon(thump, 14) > thump.max() - 9
    i = peaks(np.where((top > 4) & (mid > 8) & (low > 6) & loud, top + mid + low, 0), RATE, 0, 0.12)
    v = (top + mid + low)[i]
    out = [[(k + 0.5) / RATE, float(min(1, x / np.quantile(v, 0.9)))] for k, x in zip(i, v)]
    at = np.array([t for t, _ in out] or [-9.0])
    ok = lambda k: 4 <= k < len(low) - 1 and low[k - 4:k + 2].max() > 6 and mid[k - 4:k + 2].max() > 3 and loud[k]      # noqa: E731
    return sorted(out + [[t, v] for t, v in seen if np.abs(at - t).min() > 0.12 and v > 0.45 and ok(int(t * RATE))])


def notes(d, clock):
    """{lane: [[seconds, strength], ...]}"""
    fine = d["fine"]
    up = rises(np.maximum(fine, fine.max() - 60))
    out = {}
    for lane, kind, band in (("kick", 0, MIDS < 160), ("snare", 1, MIDS > 1500)):
        h = d["hits"][d["hits"][:, 1] == kind]
        curve = d["kick"][:, 0] if lane == "kick" else None
        curve = rises(np.maximum(curve, curve.max() - 50)[:, None])[:, 0] if lane == "kick" else up[:, band].mean(1)
        t = []
        for a, _, v in h:                                   # the attack itself, within 30 ms of what the ear said
            i = int(a * RATE)
            lo = max(0, i - 6)
            t.append([(lo + int(curve[lo:i + 7].argmax()) - 1.5) / RATE if len(curve[lo:i + 7]) else a, float(v)])
        out[lane] = t
    out["kick"] = sweeps(d, out["kick"])
    kicks = np.array([t for t, _ in out["kick"]] or [-9.0])
    drums = np.array(sorted([t for k in ("kick", "snare") for t, _ in out[k]]) or [-9.0])
    # bass that isn't a drum: the low notes' own rise, kicks taken out
    low = up[:, (MIDS > 45) & (MIDS < 420)].mean(1)
    out["wub"] = _lane(low, 2.2, 0.09, kicks)
    # everything that sings or plays: new notes in the pitch picture, drums taken out
    n = d["notes"]
    n = np.maximum(n, n.max() - 55)
    new = np.maximum(0, n[2:] - n[:-2])
    tone = np.sort(new[:, (NOTES > 52) & (NOTES < 100)], 1)[:, -6:].mean(1)          # a few notes, not all of them
    fast = np.interp(np.arange(len(fine)) / RATE * FPS - 1, np.arange(len(tone)), tone)
    mid = up[:, (MIDS > 280) & (MIDS < 4200)].mean(1)
    out["lead"] = _lane(np.sqrt(mid * fast), 2.6, 0.09, drums)
    for lane, v in out.items():
        out[lane] = sorted([round(clock.near(t), 4), round(min(1.0, s), 2)] for t, s in v if t >= 0)
    return out | {"vocal": []}


# ── from the instruments by themselves (zips of version 2) ────────────────

# lane: the stem; how much its spectrum has to jump, in dB, and as a share of the song's big ones; how far below the stem's loudest
# it still counts, dB; seconds between two; the shortest that isn't a leak, seconds; how far below everything else it is still heard, dB;
# how much louder the stem has to get, dB (drums leak into the others as clicks that change nothing)
LANES = {
    "kick": ("kick", 4.0, 0.22, 13, 0.09, 0.0, 14, 3.0), "snare": ("snare", 4.0, 0.35, 14, 0.08, 0.0, 22, 0.0), "hat": ("hats", 2.0, 0.2, 20, 0.05, 0.0, 40, 0.0),
    "tom": ("toms", 4.0, 0.3, 12, 0.08, 0.03, 12, 0.0), "wub": ("bass", 3.0, 0.42, 16, 0.09, 0.05, 16, 1.5),
    "vocal": ("vocals", 2.4, 0.2, 18, 0.10, 0.05, 16, 1.5), "lead": ("other", 2.2, 0.2, 18, 0.08, 0.05, 20, 1.5)}


def onsets(stem, mix, least, share, below, apart, short, hidden, louder, steps=()):
    """[seconds, strength, length] of everything that starts in a stem: its spectrum jumps up, more than it did just
    before. steps: moments that count too, though nothing jumps (a melody that goes to its next note)."""
    a, level = stem["attack"], stem["level"]
    n = min(len(a), len(level), len(mix["level"]))
    a, level = a[:n], level[:n]
    ahead = lambda v: np.lib.stride_tricks.sliding_window_view(np.pad(v, (0, 11), constant_values=-100), 12).max(1)         # noqa: E731 - 55 ms from here on
    soon = ahead(level)
    if (soon > FAINT).sum() < 20:
        return np.zeros((0, 3))
    top = np.quantile(soon[soon > FAINT], 0.98)
    usual = np.convolve(a, np.ones(41) / 41, "same")
    sharp = a + 0.5 * np.minimum(np.r_[a[1:], 0], np.r_[0, a[:-1]])
    loud = (soon > max(top - below, FAINT + 10)) & (soon > ahead(mix["level"][:n]) - hidden)
    curve = np.where((sharp > least) & (sharp > 1.8 * usual) & loud, sharp, 0)
    if louder:
        curve[soon - np.minimum(level, np.minimum(np.roll(level, 3), np.roll(level, 6))) < louder] = 0
    some = curve[peaks(np.r_[0, curve, 0], RATE, 0, apart) - 1] if curve.any() else curve[:1]
    curve[curve < share * np.quantile(some, 0.9)] = 0
    for t in steps:
        k = int(t * RATE)
        if k < n and loud[k:k + 24].any() and not curve[max(0, k - 10):k + 11].any():
            curve[k] = max(least, 0.01 + share * np.quantile(some, 0.9))
    i = peaks(np.r_[0, curve, 0], RATE, 0, apart) - 1
    out = []
    for k, j in zip(i, list(i[1:]) + [n]):
        peak = level[k:min(j, k + 30)].max()                # what comes up softly is at its height after 0.15 s
        gone = np.flatnonzero((level[k:j] < peak - 12) & (np.arange(j - k) > level[k:min(j, k + 30)].argmax()))
        long = (gone[0] if len(gone) else j - k) / RATE
        if long >= short:
            out.append([(k - 0.4) / RATE, float(np.clip(1 - (top - peak) / 24, 0.05, 1)), long])
    return np.array(out).reshape(-1, 3)


def swells(stem, least=9.0):
    """Seconds where a sound comes up softly, over 60 ms: a syllable needs no sharp attack."""
    v = np.maximum(stem["level"], stem["level"].max() - 36)
    w = np.lib.stride_tricks.sliding_window_view(np.pad(v, (6, 8), "edge"), 15)
    up = w[:, 9:].mean(1) - w[:, :7].min(1)
    i = peaks(np.r_[0, np.where(up > least, up, 0), 0], RATE, 0, 0.1) - 1
    return [(k - 6 + int((w[k, :12] > w[k, :7].min() + 4).argmax())) / RATE for k in i]            # where it begins


def pitch_steps(stem, least=0.7):
    """Seconds where a melody goes to another note: steady before, steady after, quick between. Glides aren't steps."""
    p = stem["pitch"]
    w = np.lib.stride_tricks.sliding_window_view(np.pad(p, (7, 9)), 17)            # 10 ms each: 7 before, now, 9 after
    before, after = w[:, :6], w[:, 9:]
    still = (before.min(1) > 0) & (after.min(1) > 0) & (np.ptp(before, 1) < 0.6) & (np.ptp(after, 1) < 0.6)
    step = np.where(still, np.abs(np.median(after, 1) - np.median(before, 1)), 0)
    return list((peaks(np.r_[0, np.where(step > least, step, 0), 0], 100, 0, 0.07) - 1) / 100)


def is_stab(stem, t, strength, long):
    """A short loud chord or blast, not a note of a melody: much of the spectrum at once, and over soon."""
    k = int(t * RATE)
    if long > 0.32 or strength < 0.8 or stem["attack"][max(0, k - 2):k + 5].max(initial=0) < 8 or stem["noise"][int(t * FPS) + 1:int(t * FPS) + 4].mean() > 0.88:
        return False
    n = stem["notes"][int(t * FPS) + 1:int(t * FPS) + 5, NOTES > 40]
    return len(n) > 0 and int((n.max(0) > n.max() - 14).sum()) >= 24


def more_snares(s, out):
    """The network that takes the drums apart puts some snares and claps with the toms or the hats. The live show's ear
    knows them: what it calls a snare is one too if it cracks nearly as loud as the big ones do. What cracks far less is a leak."""
    got, fine, tom = out["snare"], s["drums"]["fine"], out["tom"]
    crack = 10 * np.log10((10 ** (fine[:, (MIDS > 900) & (MIDS < 8000)] / 10)).sum(1))
    loud = lambda t: crack[int(t * RATE):int(t * RATE) + 8].max(initial=-100)         # noqa: E731
    said = [(t, v) for t, kind, v in s["drums"]["hits"] if kind == 1 and v > 0.3]
    if len(tom) > 8 and len(said) and np.mean([min(abs(t - a) for a, _ in said) < 0.03 for t in tom[:, 0]]) > 0.4:
        got = np.array(sorted([*got.tolist(), *[x for x in tom.tolist() if not len(got) or np.abs(got[:, 0] - x[0]).min() > 0.04]]))        # these toms are the snare
        out["tom"] = tom[:0]
    big = np.quantile([loud(t) for t, _ in said] + [loud(t) for t in got[:, 0]] or [0], 0.9)
    got = got[np.array([loud(t) > big - 9 for t in got[:, 0]], bool)]
    add = []
    starts = np.array(sorted(t for lane in ("tom", "hat", "kick") for t in out[lane][:, 0]) or [-9.0])
    for t, v in said:
        if (not len(got) or np.abs(got[:, 0] - t).min() > 0.06) and v > 0.5 and loud(t) > big - 5.5:
            near = starts[np.abs(starts - t).argmin()]
            add.append([near if abs(near - t) < 0.03 else t, v, 0.1])
    return np.array(sorted([*got.tolist(), *add])).reshape(-1, 3)


def heard(d, clock):
    """({lane: [[seconds, strength], ...]}, {lane: [length, ...]}) from the stems."""
    s, out = d["stem"], {}
    for lane, (name, *how) in LANES.items():
        steps = (swells(s[name]) if lane in ("wub", "vocal") else []) + (pitch_steps(s[name]) if lane in ("wub", "lead") else [])
        out[lane] = onsets(s[name], s["mix"], *how, steps) if name in s else np.zeros((0, 3))
    if len(out["kick"]):                                        # a kick comes down from above; a sub that swells back doesn't
        fine = np.maximum(s["drums"]["fine"], s["drums"]["fine"].max() - 55)
        burst = rises(fine[:, (MIDS > 180) & (MIDS < 700)].mean(1)[:, None])[:, 0]
        falls = lambda t: burst[max(0, int(t * RATE) - 3):int(t * RATE) + 6].max(initial=0)       # noqa: E731
        kicks, level = [x for x in out["kick"].tolist() if falls(x[0]) > 5 or x[0] < 0.02], s["kick"]["level"]
        for t, kind, v in s["drums"].get("hits", ()):           # quick ones run into each other: there the live show's ear is better
            k = int(t * RATE)
            if kind == 0 and v > 0.5 and falls(t) > 8 and level[k:k + 12].max(initial=-100) > np.quantile(level, 0.98) - 8 and all(abs(t - x[0]) > 0.06 for x in kicks):
                kicks.append([t, v, 0.1])
        out["kick"] = np.array(sorted(kicks)).reshape(-1, 3)
    if "snare" in s and "hits" in s["drums"]:
        out["snare"] = more_snares(s, out)
    stab = np.array([is_stab(s["other"], *row) for row in out["lead"]], bool)
    out["stab"], out["lead"] = out["lead"][stab], out["lead"][~stab]
    lanes, lengths = {}, {}
    for lane, rows in out.items():
        rows = [(clock.near(t), v, long) for t, v, long in rows if t >= 0]
        lanes[lane] = [[round(t, 4), round(v, 2)] for t, v, _ in rows]
        if lane in ("wub", "vocal", "lead", "stab"):
            lengths[lane] = [round(long, 3) for _, _, long in rows]
    return lanes, lengths


def phrases(d):
    """[[from, to], ...] where a voice is there, breaths left out."""
    from .words import STANDS_OUT
    voice, mix = d["stem"]["vocals"]["level"], d["stem"]["mix"]["level"]
    n = min(len(voice), len(mix))
    slow = lambda v: np.convolve(v[:n], np.ones(21) / 21, "same")      # noqa: E731
    on = np.flatnonzero((slow(voice) > slow(mix) - STANDS_OUT) & (voice[:n] > mix.max() - 32)) / RATE
    if not len(on):
        return []
    cut = np.flatnonzero(np.diff(on) > 0.5)
    return [[round(float(a), 3), round(float(b), 3)] for a, b in zip(on[np.r_[0, cut + 1]], on[np.r_[cut, len(on) - 1]]) if b - a > 0.15]


NAMES = ((1, "1/4"), (4 / 3, "1/4T"), (2, "1/8"), (3, "1/8T"), (4, "1/16"), (6, "1/16T"), (8, "1/32"))


def wobbles(d, bpm):
    """[[from, to, "1/8"], ...]: stretches where the bass goes up and down evenly, and how fast in this tempo."""
    low, high, out = d["stem"]["bass"], d["stem"]["other"], []              # the upper half of a growl often lands in "other"
    n = min(len(low["rate"]), len(high["rate"]))
    here = lambda x: x["level"][np.minimum((np.arange(n) / FPS * RATE).astype(int), len(x["level"]) - 1)]      # noqa: E731
    upper = high["depth"][:n] * (here(low) > here(d["stem"]["mix"]) - 20)                     # and an arpeggio without a bass isn't one
    depth = np.maximum(low["depth"][:n], upper)
    per_beat = np.where(low["depth"][:n] >= upper, low["rate"][:n], high["rate"][:n]) * 60 / bpm
    kind = np.array([int(np.argmin([abs(np.log2(max(x, 0.01) / k)) for k, _ in NAMES])) for x in per_beat])
    fits = np.array([abs(np.log2(max(x, 0.01) / NAMES[k][0])) < 0.2 for x, k in zip(per_beat, kind)])
    kind = np.where(fits & (depth > 0.4), kind, -1)
    a = 0
    for k in range(1, len(kind) + 1):
        if k == len(kind) or kind[k] != kind[a]:
            if kind[a] >= 0 and k - a >= 0.24 * FPS and (k - a) / FPS * bpm / 60 * NAMES[kind[a]][0] >= 1:
                out.append([round(a / FPS, 2), round(k / FPS, 2), NAMES[kind[a]][1]])
            a = k
    return out


def stem_curves(d):
    """Curves of the instruments by themselves, for Now.level(name): as `curves`, 50 a second in base64."""
    s, out = d["stem"], {}
    n = int(d["about"]["seconds"] * FPS)
    at = lambda v, rate: v[np.clip((np.arange(n) / FPS * rate).round().astype(int), 0, len(v) - 1)]      # noqa: E731
    top = np.quantile(s["mix"]["level"], 0.98) - 24             # a stem that never gets louder than this is a leak, and stays low
    for name, stem in (("drums", "drums"), ("bassline", "bass"), ("voice", "vocals"), ("music", "other"), ("kicks", "kick"), ("snares", "snare"), ("hats", "hats")):
        if stem not in s:
            continue
        v = s[stem]
        level = np.convolve(v["level"], np.ones(3) / 3, "same")
        out[name] = np.clip((at(level, RATE) - max(top, np.quantile(level, 0.98))) / 36 + 1, 0, 1)
        if stem in ("bass", "vocals", "other"):
            out[name + ".bright"] = np.clip(np.convolve(at(v["bright"], RATE), np.ones(3) / 3, "same") / 10, 0, 1)      # octaves above 20 Hz, 10 = 1
            out[name + ".pitch"] = at(v["pitch"], 100) * 2 / 255                    # as "pitch": half semitones
        if stem == "bass":
            out[name + ".wobble"] = at(v["depth"], FPS)
        if d["about"]["channels"] == 2:
            out[name + ".wide"] = np.clip(at(v["width"], FPS) * 2, 0, 1)
    return {k: base64.b64encode(np.round(v * 255).astype(np.uint8).tobytes()).decode() for k, v in out.items()}


def _lane(curve, least, apart, without):
    smooth = np.convolve(curve, [0.25, 0.5, 0.25], "same")
    local = np.convolve(smooth, np.ones(int(RATE)) / int(RATE), "same")
    i = peaks(smooth, RATE, 0, apart)
    i = i[smooth[i] > np.maximum(least, 1.8 * local[i])]
    t = (i - 1.5) / RATE
    ok = np.array([np.abs(without - x).min() > 0.035 for x in t], bool) if len(t) else np.zeros(0, bool)
    top = np.quantile(smooth[i], 0.95) if len(i) else 1.0
    return [[float(a), float(v / top)] for a, v in zip(t[ok], smooth[i][ok])]


def parts(d, bpm, bar1, beats=4):
    """[(seconds, name)]: where the sound changes at a bar line, named by what is heard."""
    b = 60 / bpm * beats
    fine = d["fine"]
    starts = np.arange(bar1, d["about"]["seconds"] - b * 0.6, b)
    look = np.array([fine[int(s * RATE):int((s + b) * RATE)].mean(0) for s in starts])
    low, all_ = look[:, MIDS < 120].mean(1), look.mean(1)
    top_low, top = np.quantile(low, 0.9), np.quantile(all_, 0.9)
    novelty = np.zeros(len(look))
    for i in range(2, len(look) - 1):
        a, c = look[max(0, i - 4):i].mean(0), look[i:i + 4].mean(0)
        novelty[i] = np.sqrt(((a - c) ** 2).mean()) * (1.15 if i % 4 == 0 else 1)
    cut = [0] + [int(i) for i in peaks(novelty, 1, max(3.0, np.quantile(novelty, 0.7)), 3)]
    out = []
    for i, j in zip(cut, cut[1:] + [len(look)]):
        bass, loud = low[i:j].mean() > top_low - 7, all_[i:j].mean() > top - 5
        rising = j - i > 2 and all_[j - 2:j].mean() - all_[i:i + 2].mean() > 3
        out.append([round(float(starts[i]), 3), "drop" if bass and loud else "groove" if bass else "build" if loud or rising else "calm"])
    return out


def curves(d):
    """Loudness of five parts of the spectrum and the melody's pitch, 50 times a second, as bytes in base64."""
    fine = d["fine"]
    n = int(len(fine) / RATE * FPS)
    at = np.clip((np.arange(n)[:, None] / FPS * RATE + np.arange(-2, 3)).astype(int), 0, len(fine) - 1)
    out = {}
    for name, lo, hi in (("sub", 0, 90), ("bass", 90, 300), ("mid", 300, 2000), ("high", 2000, 7000), ("air", 7000, 2e4)):
        db = 10 * np.log10((10 ** (fine[:, (MIDS >= lo) & (MIDS < hi)] / 10)).sum(1))
        out[name] = np.clip((db - np.quantile(db, 0.98)) / 36 + 1, 0, 1)[at].mean(1) * 255       # 36 dB below the loudest is 0
    m = d["notes"][:, (NOTES >= 55) & (NOTES <= 98)]
    m = m - np.array([np.median(r) for r in m])[:, None]
    m = np.apply_along_axis(lambda c: np.convolve(c, np.ones(3) / 3, "same"), 0, m)
    best = m.argmax(1)
    out["pitch"] = np.where(m.max(1) > 14, (best + 55) * 2, 0)[:n]
    return {k: base64.b64encode(v.astype(np.uint8).tobytes()).decode() for k, v in out.items()}


def ear(d):
    """The kicks and snares as the live ear heard them, for finding the place in the song (clock.py)."""
    return {name: [round(float(t), 3) for t, k, _ in d["hits"] if int(k) == i and t >= 0] for i, name in enumerate(("kick", "snare"))}


def understand(d, title, artists, bpm=None, bar1=None, bends=()):
    bpm, beat0 = grid(d, bpm)
    first, clear = bar(d, bpm, beat0) if bar1 is None else (bar1, 1.0)
    clock = Clock(first, 60 / bpm, bends)
    out = {"title": title, "artists": artists, "seconds": round(d["about"].get("duration") or d["about"]["seconds"], 3), "bpm": bpm, "beat": 60 / bpm, "bar1": round(float(first), 4),
           "beats": 4, "parts": parts(d, bpm, first), "marks": [], "phrases": [], "wobble": [], "bends": bends, "curves": curves(d), "ear": ear(d)}
    if not {"bass", "vocals", "other", "drums"} <= set(d.get("stem", ())):          # only the mix was measured
        return out | {"lanes": notes(d, clock)}, clear
    lanes, lengths = heard(d, clock)
    if "kick" not in d["stem"]:                                 # the drums could not be taken apart: from the mix as before
        lanes |= {k: v for k, v in notes(d, clock).items() if k in ("kick", "snare")}
    # where words begin and how long they last. Which words stays with the owner of the zip
    said = d["about"].get("words") or []
    lanes["word"], lengths["word"] = [[round(clock.near(a), 4), 1.0] for a, _, _, _ in said], [round(b - a, 3) for a, b, _, _ in said]
    return out | {"phrases": phrases(d), "wobble": wobbles(d, bpm), "curves": out["curves"] | stem_curves(d), "lanes": lanes, "lengths": lengths}, clear


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", type=Path)
    ap.add_argument("slug")
    ap.add_argument("artists")
    ap.add_argument("title")
    ap.add_argument("--bpm", type=float)
    ap.add_argument("--bar1", type=float)
    ap.add_argument("--hand", type=Path, help="JSON with what a person found: parts, marks, phrases, bends (default: data/hand/<slug>.json)")
    a = ap.parse_args()
    by_hand = a.hand or Path(__file__).with_name("data") / "hand" / f"{a.slug}.json"
    hand = json.loads(by_hand.read_text(encoding="utf-8")) if by_hand.exists() else {}
    out, clear = understand(load(a.file), a.title, [x.strip() for x in a.artists.split(",")], a.bpm, a.bar1, hand.get("bends", ()))
    out |= hand
    to = Path(__file__).with_name("data") / f"{a.slug}.json"
    to.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{to}\n{out['bpm']} bpm, bar 1 at {out['bar1']} s" + ("" if clear > 0.25 else "   ! which beat starts the bar is unclear"))
    print("heard:", "each instrument by itself" if out.get("lengths") else "the mix only")
    print("notes:", {k: len(v) for k, v in out["lanes"].items()})
    print("parts:", *[f"{t:.1f} {n}" for t, n in out["parts"]], sep="\n  ")


if __name__ == "__main__":
    main()
