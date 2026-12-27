"""The catalogue: which distinct sounds a song is made of, and every place where each of them is heard.

Producers use the same sample again and again, so the same picture comes back, often under something else.
The most frequent sound is found first; what it explains is taken away, and what is left is looked at again.
Precision before completeness: an occurrence is listed only where the sound begins and looks the same.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from . import ears
from .song import HZ, RATE, ROWS, Song, db, hz, note, power

ALIKE, CONTAINS, LATER = .68, .74, .6                          # tuned on truth.py: higher splits sounds, lower mixes them


@dataclass
class Sound:
    layer: str
    t: np.ndarray                                   # seconds where it begins
    gain: np.ndarray                                # dB against its usual level
    sure: np.ndarray                                # 0..1
    looks: np.ndarray                               # its picture: dB, looks x rows of two semitones
    weight: np.ndarray                              # which cells of that are its own
    id: str = ""
    strokes: list = field(default_factory=list)     # later attacks inside it (a wobble): seconds
    lengths: np.ndarray = None
    about: dict = field(default_factory=dict)
    pic: np.ndarray = None                          # what it looks like, from 50 ms before it: looks x notes, dB
    kind: str = ""
    mass: float = 0.0                               # how much of the song it is


def _cluster(s, later=0.0):
    """[(places in looks, gain, score, levels, weights)] for one layer; s: rows of two semitones. later: how much
    of a sound's picture is what begins after it: nothing in a mix, where that is another instrument."""
    at, _ = ears.onsets(s)
    n = len(at)
    if n < 2:
        return at, [], np.zeros((n, 1, 1))
    views = [ears.patches(s, at, k) for k in (0, -1, 1)]
    p, before = views[0]
    left = ears.fresh(p, before, s.max())
    new = left[:, :5].max(1) > .15
    for e in range(n):                               # what a later start brings is that one's, not this one's
        for q in range(e + 1, n):
            lag = at[q] - at[e]
            if lag > ears.LOOK[-1]:
                break
            left[e][np.ix_(ears.LOOK[1:] > lag - 2, new[q])] *= later
    whole = left.sum((1, 2))
    looks = [(q.reshape(n, -1), (q - b[:, None]).reshape(n, -1)) for q, b in views]
    like = np.array([ears.alike(p[e], left[e], looks) for e in range(n)])
    out, spent = [], np.zeros(n, bool)
    for _ in range(90):
        mass = left.sum((1, 2))
        ok = (mass > .3 * whole) & (mass > 4) & ~spent
        near = (np.minimum(like, like.T) > ALIKE) & ok & ok[:, None]
        k = near.sum(1)
        e = int(np.argmax(np.minimum(k, 24) * np.sqrt(mass) * (k > 1)))
        if k[e] < 2:
            break
        g = np.flatnonzero(near[e])
        for _again in range(2):                      # its picture from all of them, then all places from its picture
            level = np.median(p[g], 0)
            w = np.median(left[g], 0) * np.exp(-(np.median(np.abs(p[g] - level), 0) / 3) ** 2)
            if w.sum() < 2:
                break
            score, gain, shift = ears.contains(level, w, looks)
            more = np.flatnonzero(score > CONTAINS)
            if len(more) < 2:
                break
            g = more
        spent[e] = e not in g
        if w.sum() < 2 or len(g) < 2:
            spent[e] = True
            continue
        out.append((g, gain[g], score[g], level, w))
        own = w > .03 * w.max()
        for q in g:                                  # take it away and look again at what is left
            u = np.clip(1 - 10 ** ((level + gain[q] + 2.5 - p[q]) / 10), 0, 1)
            left[q] *= np.where(own, np.where(u < .5, 0, u), 1)
            like[q] = ears.alike(p[q], left[q], looks) if left[q].sum() > 4 else 0
    return at, out, left


def _near(a, b, tol=.02):
    """For each of a: is one of b as close as tol?"""
    if not len(b):
        return np.zeros(len(a), bool)
    b = np.sort(b)
    i = np.clip(np.searchsorted(b, a), 1, max(1, len(b) - 1))
    return np.minimum(np.abs(a - b[i - 1]), np.abs(a - b[min(1, len(b) - 1) * i])) < tol


def _join(a, b):
    """b is a part or a copy of a: one sound, with the places of both."""
    new = ~_near(b.t, a.t, .03)
    t = np.r_[a.t, b.t[new]]
    o = np.argsort(t)
    use = b.weight * len(b.t) > a.weight * len(a.t) if new.mean() > .5 else b.weight > a.weight
    return Sound(a.layer, t[o], np.r_[a.gain, b.gain[new]][o], np.r_[a.sure, b.sure[new]][o], np.where(use, b.looks, a.looks), np.maximum(a.weight, b.weight))


def _copies(a, b):
    """The same sound, found twice because of what lay around it?"""
    wa, wb = a.weight * ears.WEIGH[:, None], b.weight * ears.WEIGH[:, None]
    both = np.sqrt(wa * wb)
    if both.sum() < .7 * min(wa.sum(), wb.sum()) or both.sum() < .4 * max(wa.sum(), wb.sum()):
        return False
    d = b.looks - a.looks
    m = both > .02 * both.max()
    d = d - np.clip(np.median(d[m]), -6, 6)
    return (np.exp(-(d / 4) ** 2) * both).sum() / both.sum() > .75


def _merge(found):
    """Joins what always sounds together (parts of one sound) and what is the same."""
    done = False
    while not done:
        done = True
        for i in range(len(found)):
            for j in range(i + 1, len(found)):
                a, b = found[i], found[j]
                if _near(b.t, a.t).sum() > .75 * max(len(a.t), len(b.t)) or _copies(a, b):
                    found[i] = _join(a, b)
                    del found[j]
                    done = False
                    break
            if not done:
                break
    return found


def _verify(found, s, again=True):
    """Listens again at every place with the finished picture, and keeps only where the sound is really there; then drops
    what no listener would notice: sounds far under what else sounds, and those that hardly rise."""
    out = []
    for f in found:
        at = np.round(f.t * RATE).astype(int)
        looks = [(q.reshape(len(at), -1), (q - b[:, None]).reshape(len(at), -1)) for q, b in (ears.patches(s, at, k) for k in (0, -1, 1))]
        score, gain, _ = ears.contains(f.looks, f.weight, looks)
        ok = score > max(CONTAINS, np.median(score) - .12) if again else np.ones(len(at), bool)
        if ok.sum() < 2:
            continue
        own = (f.weight > .15).any(0)
        p, b = ears.patches(s, at[ok], 0)
        ear = np.interp(np.log2(HZ[:-1:2]), np.log2([30, 60, 120, 1000, 2500, 5000, 12000]), [-9, -4, -1, 0, 3, 3, -2])
        mine, all_ = db(power(p[:, :10] + ear)[..., own].sum(2)).max(1), db(power(p[:, :10] + ear).sum(2)).max(1)
        rise = np.median(mine - db(power(b + ear)[:, own].sum(1)))
        stand, level = np.median(mine - all_), np.median(mine)
        if stand > -14 and rise > 3 and level > s.max() - 34:
            f.t, f.gain = f.t[ok], gain[ok]
            f.sure = score[ok] if again else f.sure
            f.about = {"stands": float(stand), "rises": float(rise), "level": float(level - s.max())}
            out.append(f)
    return out


def _inside(found, low, floor):
    """Attacks inside a sound that goes on (the strokes of a wobble) belong to it. low: dB of the bass over time."""
    rows = [np.clip((np.where(s.weight > 0, s.looks, -99).max(0) - floor) / 25, 0, 1) for s in found]
    wide = [np.clip((s.looks.max(0) - floor) / 25, 0, 1) for s in found]
    ev = sorted((t, k) for k, s in enumerate(found) for t in s.t)
    held = lambda t: low[max(0, int(t * RATE) - 14):int(t * RATE) + 2].min() > max(floor + 18, low[int(t * RATE) + 6:int(t * RATE) + 20].mean() - 4)      # noqa: E731
    inner, owner = {}, {}
    for i, (t, k) in enumerate(ev):
        for u, q in reversed(ev[max(0, i - 12):i]):
            if t - u > .32:
                break
            if t - u > .05 and held(t) and np.minimum(rows[k], wide[q]).sum() > .75 * rows[k].sum() and (q != k or inner.get((u, q))):
                inner[t, k], owner[t, k] = True, owner.get((u, q), (u, q))
                break
    keep = []
    for k, s in enumerate(found):
        if np.mean([(t, k) in inner for t in s.t]) < .8:
            keep.append(k)
    for k, s in enumerate(found):
        if k not in keep:
            for t in s.t:
                p = owner.get((t, k))
                if p and p[1] in keep:
                    found[p[1]].strokes.append((p[0], t))
    return [found[k] for k in keep]


@dataclass
class Voice:
    """Sounds of one kind: the same instrument on other notes. A choreographer gives a voice its light, a variant its place."""
    id: str
    sounds: list
    name: str = ""

    @property
    def t(self):
        return np.unique(np.concatenate([s.t for s in self.sounds]))


@dataclass
class Catalogue:
    voices: list                                    # Voice, the most noticeable first
    glides: list                                    # ears.glides, with "layer"
    loose: list                                     # [(seconds, layer, low Hz, high Hz, strength)]: starts that are none of them: heard once, or never twice alike

    @property
    def sounds(self):
        return [s for v in self.voices for s in v.sounds]


def catalogue(song: Song) -> Catalogue:
    return song.cached("sounds", lambda: _catalogue(song))


def _catalogue(song):
    out, lines, loose = [], [], []
    for name, layer in song.apart.items():
        s = ears.two(layer.sharp)
        at, got, left = _cluster(s, {"mix": 0, "drums": 0}.get(name, LATER))
        t = at / RATE
        found = [Sound(name, t[g], gain, score, level, w) for g, gain, score, level, w in got]
        found = _verify(_merge(_verify(found, s)), s, False)
        found = _inside(found, layer.level(0, 150), s.max() - ears.FLOOR)
        mine = [g | {"layer": name} for g in ears.glides(layer.sharp) + ears.glides(layer.sharp, True)]
        lines += mine
        starts = np.sort(at)
        for f in found:
            _describe(f, song, layer, starts, mine)
        out += found
        known = np.sort(np.r_[[x for f in found for x in f.t], [x for f in found for _, x in f.strokes], [-9.0]])
        for x, m in zip(t, left):
            if m.sum() > 12 and not _near(np.array([x]), known, .03)[0]:
                r = m.sum(0)
                c = np.cumsum(r) / r.sum()
                loose.append((float(x), name, *(float(HZ[2 * min(len(r) - 1, int(np.searchsorted(c, q)))]) for q in (.1, .9)), float(m.sum())))
    return Catalogue(_voices(out, song), sorted(lines, key=lambda g: g["t0"]), sorted(loose))


# ── what a sound is like ──────────────────────────────────────────────────────────────────────

def _describe(f, song, layer, starts, lines):
    """Everything here is measured; the words come later."""
    sharp, a = layer.sharp, f.about
    top = float(sharp.max())
    at = np.round(f.t * RATE).astype(int)
    mine = np.repeat((f.weight > .12 * f.weight.max()).any(0), 2)
    mine = np.r_[mine, mine[-1:]][:len(ROWS)]
    # its picture, from up to 24 of its places
    n = int(.7 * RATE)
    few = at[np.linspace(0, len(at) - 1, min(24, len(at))).astype(int)]
    few = few[few + n < len(sharp)] if (few + n < len(sharp)).any() else few[:0]
    pic = np.median([sharp[i - 10:i + n] for i in few if i >= 10] or [np.full((n + 10, len(ROWS)), top - 60)], 0)
    # how long: until its own rows have fallen 12 dB under their peak, are back where they were, or something new begins there
    long = []
    for i in at:
        e = db(power(sharp[i:i + 600, mine]).sum(1))
        if len(e) < 10:
            continue
        p = int(e[:60].argmax())
        gone = np.flatnonzero(e[p:] < e[p] - 12)
        end = p + (gone[0] if len(gone) else len(e) - p)
        k = np.searchsorted(starts, i + 12)
        while k < len(starts) and starts[k] < i + end:              # another start that lifts these rows cuts it off
            j = starts[k] - i
            if j + 8 < len(e) and e[j:j + 8].max() > e[max(0, j - 6):j].min() + 5 and not any(abs(starts[k] / RATE - s) < .02 for _, s in f.strokes):
                end = j
                break
            k += 1
        long.append(end / RATE)
    f.lengths = np.array(long)
    a["length"] = float(np.median(long)) if long else .05
    body = pic[10:10 + max(12, min(n, int(a["length"] * RATE)))]
    e = np.median([db(power(sharp[i - 4:i + 80, mine]).sum(1)) for i in at if i > 4 and i + 80 < len(sharp)] or [np.zeros(84)], 0)
    first = e[:4 + max(8, int(min(.25, a["length"]) * RATE))]
    hit = np.flatnonzero(first > first.max() - 3)[0] - 4
    a["attack"] = max(0.0, float(hit / RATE))
    # where in the spectrum: from the cells that are its own
    w = (f.weight * power(f.looks - f.looks.max()) ** .5 * ears.WEIGH[:, None]).sum(0)
    c = np.cumsum(w) / max(1e-9, w.sum())
    a["low"], a["high"] = (float(HZ[2 * min(len(w) - 1, int(np.searchsorted(c, q)))]) for q in (.08, .92))
    a["center"] = float(2 ** ((np.log2(HZ[:len(w) * 2:2]) * w).sum() / max(1e-9, w.sum())))
    # a tone or noise: do single notes above 520 Hz stand out of their neighbours?
    from scipy.ndimage import median_filter
    p = db(power(body[:, :84]).mean(0))
    d, l = p - median_filter(p, 9, mode="nearest"), (p > p.max() - 25) & mine[:84]
    a["tone"] = float(np.sqrt((d[44:][l[44:]] ** 2).mean())) if l[44:].sum() > 3 else float("nan")
    l = (p > p.max() - 14) & mine[:84] & (d > 4)
    a["notes"] = [int(ROWS[i]) for i in np.flatnonzero(l) if d[i] == d[max(0, i - 2):i + 3].max()][:6]
    # wobble and its rate, heard above the bass
    lev, got = layer.level(200, 6000), []
    for i, long_ in list(zip(at, f.lengths))[:40]:
        got.append(ears.wobble(lev, i + 4, i + int(long_ * RATE)))
    r = np.array(got or [(0, 0, 0)])
    good = r[(r[:, 2] > .5) & (r[:, 1] > 3)]
    a["wobble"] = float(np.median(good[:, 0])) if len(good) > .5 * len(r) and np.std(good[:, 0]) < .3 * np.median(good[:, 0]) else 0.0
    a["wobble_db"] = float(np.median(good[:, 1])) if a["wobble"] else 0.0
    # lines that glide while it sounds
    g = [x for t, long_ in zip(f.t, f.lengths) for x in lines if -.03 < x["t0"] - t < .15 + .3 * long_ and x["from"] > 36]
    a["glide"] = (float(np.median([x["from"] for x in g])), float(np.median([x["to"] for x in g]))) if len(g) > .4 * len(f.t) else None
    a["per_beat"] = a["wobble"] * song.beat_s(float(f.t[0]))
    if "width" in layer.extra:
        v = np.asarray(layer.extra["width"], float)
        k = len(v) / len(sharp)
        a["width"] = float(np.median([v[int(i * k):int((i + body.shape[0]) * k) + 1].mean() for i in at]))
    f.pic = pic[:, :].astype(np.float32)
    f.about = a


def _drum(f, song):
    """Which drum jumps up where this sounds, if the drums were measured one by one."""
    if f.layer != "drums" or not song.drums:
        return None
    i = np.round(f.t * RATE).astype(int)
    up = {}
    for k, v in song.drums.items():
        v = np.maximum(v, -60)
        p = np.pad(v, (12, 24), mode="edge")
        up[k] = float(np.median([p[j + 12:j + 24].max() - p[j + 2:j + 9].min() + .5 * p[j + 12:j + 24].max() for j in np.minimum(i, len(v) - 1)]))
    return {"hats": "hat", "toms": "tom"}.get(best := max(up, key=up.get), best)


def kind(f, drum_=None) -> str:
    """The nearest everyday word, from the measurements alone; the layer decides where there is one."""
    a, name = f.about, f.layer
    if drum_:
        return "open hat or cymbal" if drum_ == "hat" and a["length"] > .13 else drum_
    rng = a["high"] / max(1, a["low"])
    if name == "vocals":
        return "voice"
    drum = name in ("drums", "mix") and a["attack"] < .035
    fall = f.pic[10:18].argmax(1).mean() - f.pic[24:36].argmax(1).mean()
    if drum and a["low"] < 130 and fall > 4:
        return "kick" if name == "drums" or a["high"] < 2500 and a["length"] < .4 else "hit with bass" if a["length"] > .35 else "kick with something on top"
    if name == "bass":
        return "bass note" if a["high"] < 260 else "growl" if a["wobble"] or a["high"] > 900 else "bass with grit"
    if drum and a["low"] > 3500 and not a["tone"] > 3:
        return "hat" if a["length"] < .13 else "open hat or cymbal"
    if drum and a["high"] > 1500 and rng > 5 and a["length"] < .7 and not a["tone"] > 3.5 and a["rises"] > 6 and a["low"] > 120:
        return "snare or clap" if a["low"] < 330 else "noise burst"
    if a["glide"] and abs(a["glide"][1] - a["glide"][0]) > 9:
        return "laser" if a["glide"][0] > 60 else "slide"
    if a["high"] < 260:
        return "bass note"
    if a["wobble"]:
        return "wobble"
    if not a["tone"] > 2.5 and a["low"] < 450 and a["high"] > 1500:
        return "growl"
    if a["tone"] > 3:
        return "note" if rng < 6 else "chord or bright note"
    return "stroke" if a["length"] < .3 else "texture"


def words(f, song) -> str:
    """One line a person would say about it."""
    a = f.about
    out = [f"{hz(a['low'])} to {hz(a['high'])}"]
    out.append("starts at once" if a["attack"] < .02 else f"swells in {a['attack'] * 1000:.0f} ms" if a["attack"] > .06 else f"soft start ({a['attack'] * 1000:.0f} ms)")
    beats = a["length"] / song.beat_s(float(f.t[0]))
    lo, hi = np.quantile(f.lengths, (.1, .9)) if len(f.lengths) else (0, 0)
    out.append(f"{a['length'] * 1000:.0f} ms long ({beats:.2g} beats)" + (f", from {lo * 1000:.0f} to {hi * 1000:.0f}" if hi > 1.6 * lo + .05 else ""))
    if a["tone"] == a["tone"]:
        out.append("tone" if a["tone"] > 3 else "between tone and noise" if a["tone"] > 1.8 else "noise")
    if a["notes"] and not a["tone"] < 1.8:
        out.append("notes " + " ".join(note(n) for n in a["notes"][:4]))
    if a["glide"]:
        out.append(f"glides {'up' if a['glide'][1] > a['glide'][0] else 'down'} from {note(a['glide'][0])} to {note(a['glide'][1])}")
    if a["wobble"]:
        out.append(f"wobbles {a['wobble']:.1f} times a second ({a['per_beat']:.1f} a beat), {a['wobble_db']:.0f} dB deep")
    if "width" in a:
        out.append("wide" if a["width"] > .5 else "a little wide" if a["width"] > .2 else "in the middle")
    out.append("the loudest thing there" if a["stands"] > -1.5 else "clearly heard" if a["stands"] > -5 else "under other sounds")
    return ", ".join(out)


# ── which sounds are one voice ────────────────────────────────────────────────────────────────

def _voices(found, song):
    if not found:
        return []
    from scipy.cluster.hierarchy import fcluster, linkage
    from scipy.ndimage import gaussian_filter
    for f in found:
        f.kind = kind(f, _drum(f, song))
        b = f.about
        f.mass = len(f.t) ** .7 * 10 ** ((b["level"] + b["stands"]) / 20) * (.5 + min(1.5, b["length"] * 2)) * min(1.5, b["rises"] / 8)
    looks = []
    for f in found:                                 # its picture without its exact pitch or loudness
        x = np.clip(f.looks - f.looks.max() + 30, 0, 30) * (f.weight > 0)
        x = gaussian_filter(np.pad(x, 4), (1.0, 2.2))[4:-4, 4:-4] * ears.WEIGH[:, None]
        looks.append(x / np.sqrt((x ** 2).sum() + 1e-6))
    group = {"kick with something on top": "kick", "hit with bass": "kick", "growl": "stroke", "noise burst": "stroke", "open hat or cymbal": "hat", "chord or bright note": "note", "texture": "stroke"}
    n = len(found)
    d = np.zeros((n, n))
    for i in range(n):
        for j in range(i):
            best = max((looks[i][:, max(0, k):54 + min(0, k)] * looks[j][:, max(0, -k):54 + min(0, -k)]).sum() for k in range(-3, 4))      # up to half an octave apart
            a, b = found[i], found[j]
            far = 1 - best + .15 * abs(np.log2((a.about["length"] + .05) / (b.about["length"] + .05))) + .12 * abs(np.log2(a.about["center"] / b.about["center"]))
            far += .15 * (group.get(a.kind, a.kind) != group.get(b.kind, b.kind)) + (2 if a.layer != b.layer else 0) + (.4 if (a.about["glide"] is None) != (b.about["glide"] is None) else 0)
            if group.get(a.kind, a.kind) == group.get(b.kind, b.kind) in ("kick", "snare", "snare or clap"):
                far -= .35 if "kick" in a.kind + b.kind else .06                              # what lies over a drum makes it look different; it stays the drum
            d[i, j] = d[j, i] = max(0, far)
    if n > 1:
        from scipy.spatial.distance import squareform
        g = fcluster(linkage(squareform(d, checks=False), "average"), .42, "distance")
    else:
        g = np.array([1])
    voices = [[found[i] for i in np.flatnonzero(g == k)] for k in np.unique(g)]
    voices.sort(key=lambda v: -sum(f.mass for f in v))
    out = []
    for k, v in enumerate(voices):
        v.sort(key=lambda f: -f.mass)
        id = (chr(65 + k) if k < 26 else chr(65 + k // 26 - 1) + chr(65 + k % 26))
        for i, f in enumerate(v):
            f.id = f"{id}{i + 1}"
        out.append(Voice(id, v, v[0].kind))
    return out
