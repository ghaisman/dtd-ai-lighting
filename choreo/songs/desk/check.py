"""Light against sound: does the show answer what is heard?

The show is drawn 50 times a second and reduced to what an eye takes in: how much light, where, which color, and how much
of it changed. A sound is answered if the light changes more than it does anyway between 40 ms before and 100 ms after it.
"""
from __future__ import annotations

import hashlib
from collections import defaultdict
from pathlib import Path

import numpy as np

from . import ears, story
from .look import spectrum
from .paint import DIM, HUES, INK, Axis, Canvas
from .song import MIDS, RATE, Song, power
from .sounds import catalogue

FPS = 50
EARLY, LATE = .04, .1                                      # seconds around a sound in which a light belongs to it
GEL = dict(white=(1, 1, 1), red=(1, 0, 0), green=(0, 1, 0), blue=(0, .15, 1), magenta=(1, 0, .8), yellow=(1, .9, 0), orange=(1, .4, 0), cyan=(0, .9, 1))
SHARE = {"ceiling": .5, "triangle": .22, "movers": .28, "screen": .3}      # how much of the room each of them is


def seen(song: Song, show, start=0.0, end=None, say=print) -> dict:
    """What the show looks like over time: {ceiling (n, 8, 20, 3), triangle (n, 39, 3), movers (n, 12, 3), aim (n, 12, 2), screen}, 0..1 linear."""
    end = min(end or song.seconds, song.seconds, show.tune.seconds)
    own = bool(getattr(show.module, "SCREEN", False))
    want = ("ceiling", "triangle", "movers") + (("screen",) if own else ())
    mine = Path(getattr(show.module, "__file__", None) or __file__)
    files = [mine, *sorted(mine.parent.glob(f"{mine.stem}_*.py")), Path(__file__), *(Path(__file__).parents[1] / x for x in ("tune.py", "show.py", f"data/{show.tune.slug}.json")), Path(__file__).parents[2] / "screen.py"]
    key = hashlib.sha1(b"".join(Path(f).read_bytes() for f in files if f and Path(f).exists())).hexdigest()[:10]

    def make():
        n = int(end * FPS)
        out = {"ceiling": np.zeros((n, 8, 20, 3), np.float32), "triangle": np.zeros((n, 39, 3), np.float32), "movers": np.zeros((n, 12, 3), np.float32), "aim": np.zeros((n, 12, 2), np.float32), "strobe": np.zeros(n, bool)}
        if own:
            out["screen"] = np.zeros((n, 4, 32, 3), np.float32)
        first = int(start * FPS)
        for k in range(first, n):
            r = show.draw(k / FPS, want)
            out["ceiling"][k] = r.ceiling.reshape(8, 20, 10, 3).mean(2)
            out["triangle"][k] = r.triangle.reshape(39, 26, 3).mean(1)
            h = r.heads
            out["movers"][k] = np.array([GEL[c] for c in h.color]) * np.clip(h.dim, 0, 1)[:, None]
            out["aim"][k] = np.stack([h.az, h.dip], 1)
            out["strobe"][k] = r.strobe
            if own:
                out["screen"][k] = r.screen.reshape(4, 16, 32, 16, 3).mean((1, 3))
            if say and (k - first) % 2500 == 2499:
                say(f"  drawing the show: {k / FPS:.0f} of {end:.0f} s")
        return out
    return song.cached(f"seen-{show.tune.slug}-{key}-{start:.0f}-{end:.0f}", make)


class Light:
    """The show as an eye sees it."""

    def __init__(self, frames):
        self.f = {k: np.sqrt(np.maximum(v, 0)) for k, v in frames.items() if k in SHARE}          # steps an eye takes as equal
        self.aim, self.strobe = frames["aim"], frames["strobe"]
        self.n = len(self.aim)
        self.parts = {}
        for k, v in self.f.items():
            x = v.reshape(self.n, -1)
            d = np.zeros(self.n, np.float32)
            d[1:] = np.abs(x[1:] - x[:-1]).mean(1)
            if k == "movers":                                # a spot that travels is a change too
                lit = v.max(2) > .05
                d[1:] += (np.abs(np.diff(self.aim, axis=0)).sum(2) * lit[1:] * lit[:-1]).mean(1) * .012
            self.parts[k] = d * SHARE[k]
        self.change = sum(self.parts.values())
        self.much = sum(SHARE[k] * v.reshape(self.n, -1).mean(1) for k, v in self.f.items()) / sum(SHARE[k] for k in self.f)
        # what jumps out: more change than there was just before
        c = np.maximum(self.change, np.r_[self.change[1:], 0] * .6)
        w = np.lib.stride_tricks.sliding_window_view(np.pad(self.change, (14, 0), mode="edge"), 12)[:self.n]
        self.jump = np.maximum(0, c - np.median(w, 1) * 1.5 - .0002)
        self.scale = max(1e-4, float(np.quantile(self.jump, .985)))
        # an eye gets used to the dark: where the room does little for seconds, little is seen
        near = np.array([np.quantile(self.jump[max(0, i - 4 * FPS):i + 4 * FPS], .96) for i in range(0, self.n, FPS // 2)])
        near = np.interp(np.arange(self.n), np.arange(0, self.n, FPS // 2), near)
        self.jump = self.jump / np.maximum(.08 * self.scale, .3 * self.scale + .7 * np.minimum(near, 1.4 * self.scale))

    def at(self, t):
        """(how strongly the light answers at t, when: seconds after t)."""
        a, b = int(round((t - EARLY) * FPS)), int(round((t + LATE) * FPS)) + 1
        a = max(0, a)
        x = self.jump[a:b]
        while len(x) > 2 and a + len(x) < self.n and x[-1] >= x[:-1].max() and self.jump[a + len(x)] > x[-1]:
            x = x[:-1]                                       # still rising at the edge: that belongs to what comes next
        if not len(x):
            return 0.0, 0.0
        k = int(np.argmax(x > .7 * x.max())) if x.max() > 0 else 0
        return float(x.max()), (a + k) / FPS - t

    def how(self, t):
        """What changed at t, as numbers that can be compared: where on which surface, in which color."""
        a, b = max(1, int((t - EARLY) * FPS)), min(self.n - 1, int((t + LATE) * FPS) + 1)
        if b <= a:
            return np.zeros(1)
        k = a + int(np.argmax(self.jump[a:b]))
        out = []
        for name, v in self.f.items():
            d = (v[min(self.n - 1, k + 1)] - v[max(0, k - 2)]) * SHARE[name]
            if name == "ceiling":
                out += [d.mean(1).ravel() * 1.4, d.reshape(8, 5, 4, 3).mean((0, 2)).ravel() * 1.4]
            elif name == "triangle":
                out.append(d.reshape(3, 13, 3).mean(1).ravel() * 1.6)
            elif name == "movers":
                out += [d[:8].mean(0) * 2, d[8:].mean(0) * 2]
            else:
                out.append(d.reshape(4, 4, 8, 3).mean((0, 2)).ravel())
        return np.concatenate(out)

    def mean(self, a, b):
        i, j = max(0, int(a * FPS)), max(1, int(b * FPS))
        return np.concatenate([v[i:j].mean(0).reshape(-1) * SHARE[k] for k, v in self.f.items()]) if i < self.n else np.zeros(1)


def moments(song: Song) -> list:
    """[{t, weight, what, voice, id}]: everything that starts, by how much a listener notices it."""
    return song.cached("moments", lambda: _moments(song))


def _moments(song):
    cat, m = catalogue(song), song.mix
    at, force = ears.onsets(ears.two(m.sharp))
    top = float(np.quantile(m.loud, .99))
    near = np.maximum(m.loud, top - 40)
    owner = [(float(t), v, f) for v in cat.voices for f in v.sounds for t in f.t]
    when = np.array([o[0] for o in owner] or [-9.0])
    t = at / RATE
    out, count = [], defaultdict(list)
    for x, f in zip(t, force):
        i = int(x * RATE)
        loud = near[i:i + 16].max()
        rise = loud - near[max(0, i - 12):max(1, i - 2)].mean()
        mine = [owner[k][1:] for k in np.flatnonzero(np.abs(when - x) < .03)]
        best = max(mine, key=lambda o: o[1].mass / len(o[1].t) ** .7, default=None)
        w = 10 ** ((loud - top) / 20) * np.clip(rise / 10, .15, 1.3) * (.5 + .5 * min(1, f / 12))
        out.append({"t": float(x), "weight": float(w), "rise": float(rise), "voice": best[0].id if best else None, "id": best[1].id if best else None, "kind": best[1].kind if best else None})
        count[best[0].id if best else None].append(x)
    for o in out:                                            # what was not heard for a while is noticed more, the tenth in a row less
        if any(o["t"] - .19 < q["t"] < o["t"] - .02 and q["weight"] > .5 * o["weight"] for q in out[max(0, out.index(o) - 4):out.index(o)]):
            o["weight"] *= .5                                # one stroke of a fast row: heard as the row
        lately = sum(o["t"] - 4 * song.beat_s(o["t"]) * 2 < x < o["t"] - .02 for x in count[o["voice"]]) if o["voice"] else 2
        o["weight"] *= 1.35 if lately == 0 and o["voice"] else 1.0 if lately < 6 else .8
        b = song.clock.beat(o["t"])
        o["weight"] *= 1.15 if abs(b - round(b)) < .06 and round(b) % song.beats == 0 else 1
    usual = float(np.quantile([o["weight"] for o in out], .97)) if out else 1.0
    for o in out:
        o["weight"] = min(1.5, o["weight"] / usual)
    return out


def _named(song, o):
    """A moment in words."""
    m = song.mix
    a = int(o["t"] * RATE)
    p = power(m.fine[a:a + 14]).mean(0) - power(m.fine[max(0, a - 14):max(1, a - 2)]).mean(0)
    p = np.maximum(p, 0) * power(np.interp(np.log2(MIDS), np.log2([30, 60, 120, 1000, 2500, 5000, 12000]), [-9, -4, -1, 0, 3, 3, -2]))
    c = np.cumsum(p) / max(1e-9, p.sum())
    mid = MIDS[min(len(MIDS) - 1, int(np.searchsorted(c, .5)))]
    where = "low" if mid < 200 else "middle" if mid < 2000 else "bright"
    size = "very loud" if o["weight"] > .9 else "loud" if o["weight"] > .55 else "clear" if o["weight"] > .25 else "soft"
    return f"{size} {o['kind']} ({o['id']})" if o["id"] else f"{size} {where} sound"


def against(song: Song, show, start=0.0, end=None, say=print) -> dict:
    """Everything the report and the pictures are made of."""
    frames = seen(song, show, start, end, say)
    li, h = Light(frames), story.heard(song)
    a, b = start + .3, li.n / FPS - .3
    ev = [o for o in moments(song) if a < o["t"] < b and o["weight"] > .06]
    for o in ev:
        o["light"], o["off"] = li.at(o["t"])
    rng = np.random.default_rng(1)
    chance = np.array([li.at(t)[0] for t in rng.uniform(a, b, 3000)])
    bar = max(.12, float(np.quantile(chance, .6)))
    dark = li.much < .04 * max(1e-6, np.quantile(li.much, .95))
    # deliberate stillness: nothing moves for two beats and more
    calm = ears.stretches(np.repeat(li.change < .03 * li.scale + 2e-5, int(round(RATE / FPS))), 0)          # looks of the sound's rate, roughly
    still = [(x / int(round(RATE / FPS)) / FPS, y / int(round(RATE / FPS)) / FPS) for x, y in calm]
    still = [(x, y) for x, y in still if y - x > 2 * song.beat_s(x) and y > start]
    for o in ev:
        o["still"] = any(x < o["t"] < y - .05 for x, y in still)
        o["yes"] = o["light"] > bar
    t, w = np.array([o["t"] for o in ev] or [0.0]), np.array([o["weight"] for o in ev] or [0.0])
    yes = np.array([o["yes"] for o in ev] or [False])

    def moved(shift):
        got = np.array([li.at((x - a + shift) % (b - a) + a)[0] > bar for x in t])
        return (got * w).sum() / max(1e-9, w.sum()), got.mean()
    beat = song.beat_s((a + b) / 2)
    free = np.array([moved(s) for s in rng.uniform(5, b - a - 5, 16)]).mean(0)
    grid = np.array([moved(k * song.beats * beat)[0] for k in (4, 8, 12, 16, -4, -8)]).mean()
    out = {"light": li, "events": ev, "bar": bar, "still": still, "dark": dark, "from": start, "to": li.n / FPS,
           "answered": float((yes * w).sum() / max(1e-9, w.sum())), "chance": float(free[0]), "other bars": float(grid)}
    out["ranges"] = _ranges(song, li, bar, chance, a, b)
    out["missed"] = _missed(song, li, h, ev, a, b, out)
    out["reasonless"] = _reasonless(song, li, a, b)
    out["voices"] = _voices(song, li, ev)
    out["same"] = _same(song, out["voices"])
    out["follows"] = _follows(song, li, h, start, a, b)
    return out


def _ranges(song, li, bar, chance, a, b):
    """[(range, how many strong starts, answered, chance)]"""
    out = []
    names = [("sub and bass", 0, 300), ("mid", 300, 2000), ("high and air", 2000, 2e4)]
    f = np.maximum(song.mix.fine, song.mix.fine.max() - 50)
    up = np.zeros_like(f)
    up[3:] = np.maximum(0, f[3:] - f[:-3])
    for n, lo, hi in names:
        c = up[:, (MIDS >= lo) & (MIDS < hi)].mean(1)
        i = ears.peaks(c, float(np.quantile(c, .95)), .1)
        i = [k for k in i if a < k / RATE < b]
        if i:
            v = c[i]
            big = [k for k, x in zip(i, v) if x >= np.median(v)]
            out.append((n, len(big), float(np.mean([li.at(k / RATE)[0] > bar for k in big])), float(np.mean(chance > bar))))
    return out


def _missed(song, li, h, ev, a, b, out):
    """What a listener hears and nobody in the room sees, the most noticeable first: [{t, weight, say}]"""
    miss = []
    for o in ev:
        if not o["yes"]:
            w = o["weight"] * (1 - .6 * min(1, o["light"] / out["bar"])) * (.35 if o["still"] else 1)
            miss.append({"t": o["t"], "weight": w, "say": f"{_named(song, o)}, " + ("the room stands still on purpose?" if o["still"] else "hardly any light changes" if o["light"] > .3 * out["bar"] else "no light changes"), "voice": o["voice"]})
    much = li.much
    lit = float(np.quantile(much, .9))
    at = lambda t: int(np.clip(t * FPS, 0, li.n - 1))      # noqa: E731
    for z in h["holes"]:                                     # silence: does the room go dark, or at least stop?
        if a < z["t0"] < b and (z["what"] == "all" and z["t1"] - z["t0"] > .09):
            i, j = at(z["t0"] - .02), at(z["t1"] + .06) + 1
            before = much[max(0, i - 15):max(1, i)].mean()
            if min(much[i:j].min(), before) > .6 * before and before > .15 * lit:
                miss.append({"t": z["t0"], "weight": min(1.5, .3 + z["deep"] / 40 + (z["t1"] - z["t0"]) * 2), "say": f"a hole in the sound ({z['t1'] - z['t0']:.2f} s, {z['deep']:.0f} dB deep), the light goes on through it", "voice": "hole"})
    for g in catalogue(song).glides:                         # a line that rises: does anything travel or grow with it?
        if a < g["t0"] < b and abs(g["to"] - g["from"]) >= 9 and g["t1"] - g["t0"] < 4:
            r = _along(li, g)
            if r < .75:
                w = min(1.2, .8 * abs(g["to"] - g["from"]) / 24 * g["stands"] / 8 * (.6 + min(1, g["t1"] - g["t0"])))
                miss.append({"t": g["t0"], "weight": w, "say": f"a line {'rises' if g['to'] > g['from'] else 'falls'} for {g['t1'] - g['t0']:.2f} s ({abs(g['to'] - g['from']):.0f} semitones), nothing in the light travels or swells with it", "voice": "glide"})
    usual = [np.abs(li.mean(t, t + 1) - li.mean(t - 1, t)).mean() for t in np.linspace(a + 1, b - 1, 120)]
    for c in h["contrasts"]:                                 # the big turns of the song: does the room look different after them?
        if a + 1 < c["t"] < b - 1:
            d = 2 * song.beat_s(c["t"])
            x = np.abs(li.mean(c["t"], c["t"] + d) - li.mean(c["t"] - d, c["t"])).mean()
            if x < np.quantile(usual, .55):
                miss.append({"t": c["t"], "weight": .7 + c["size"] / 50, "say": f"one of the song's biggest turns ({story._said(song, c)}), the room looks much as before", "voice": "turn"})
    miss.sort(key=lambda m: -m["weight"])
    return miss


def _along(li, g):
    """0..1: how well some movement of the light follows a gliding line."""
    i, j = max(0, int(g["t0"] * FPS)), min(li.n, int(g["t1"] * FPS) + 2)
    if j - i < 5:
        return 1.0
    p = np.interp(np.arange(i, j) / FPS, [t for t, _ in g["path"]], [q for _, q in g["path"]])
    c = li.f["ceiling"][i:j].mean(3)
    w = c.sum((1, 2)) + 1e-6
    t = li.f["triangle"][i:j].mean(2)
    series = [li.much[i:j] * 3, (c.sum(2) * np.arange(8)).sum(1) / w / 7, (c.sum(1) * np.linspace(0, 1, 20)).sum(1) / w, (c.sum(1) * np.abs(np.linspace(-1, 1, 20))).sum(1) / w,
              (t * np.linspace(0, 1, 39)).sum(1) / (t.sum(1) + 1e-6)]
    for k in ("ceiling", "triangle"):                        # its color: from one to another
        v = li.f[k][i:j].reshape(j - i, -1, 3).mean(1)
        series += [v[:, q] / (v.sum(1) + 1e-6) for q in range(3)]
    if "screen" in li.f:
        s = li.f["screen"][i:j].mean(3)
        series += [(s.sum(1) * np.linspace(0, 1, 32)).sum(1) / (s.sum((1, 2)) + 1e-6), s.mean((1, 2)) * 3]
    best = 0.0
    for s in series:
        if np.ptp(s) > .05 and np.ptp(p) > 0:
            best = max(best, abs(float(np.corrcoef(s, p)[0, 1])))
    return best


def _reasonless(song, li, a, b):
    """Lights that jump though nothing starts: [{t, size, say}]"""
    at, force = ears.onsets(ears.two(song.mix.sharp))
    at = at[force > 1.5] / RATE
    more = np.array([h["t1"] for h in story.heard(song)["holes"]] + [h["t0"] for h in story.heard(song)["holes"]] + [-9.0])
    j = li.jump
    i = np.flatnonzero((j[1:-1] >= j[:-2]) & (j[1:-1] > j[2:]) & (j[1:-1] > .9)) + 1
    out = []
    for k in i:
        t = k / FPS
        if not a < t < b or li.strobe[k] or np.abs(at - t).min() < .1 or np.abs(more - t).min() < .1:
            continue
        x = song.clock.beat(t)
        on = abs(x * 2 - round(x * 2)) < .12
        where = max(li.parts, key=lambda n: li.parts[n][max(0, k - 1):k + 2].sum())
        out.append({"t": t, "size": float(min(3, j[k]) * (.5 if on else 1)), "say": f"the {where} jump{'s' if where != 'movers' else ''}, nothing starts there" + (" (but it is on the beat)" if on else f"; the nearest sound is {1000 * (at[np.abs(at - t).argmin()] - t):+.0f} ms away")})
    out.sort(key=lambda o: -o["size"])
    keep = []
    for o in out:
        if all(abs(o["t"] - q["t"]) > .3 for q in keep):
            keep.append(o)
    return keep


def _voices(song, li, ev):
    """[{id, name, n, answered, ms, spread, how, alike}] for every voice that is heard often enough."""
    cat, out = catalogue(song), []
    for v in cat.voices:
        mine = [o for o in ev if o["voice"] == v.id]
        if len(mine) < 4:
            continue
        yes = [o for o in mine if o["yes"]]
        hows = [li.how(o["t"]) for o in yes]
        unit = [x / (np.linalg.norm(x) + 1e-9) for x in hows]
        mean = np.mean(unit, 0) if unit else np.zeros(1)
        off = np.array([o["off"] for o in yes]) * 1000
        surf = {k: float(np.mean([li.parts[k][max(0, int((o["t"] - EARLY) * FPS)):int((o["t"] + LATE) * FPS) + 1].max() for o in yes])) for k in li.parts} if yes else {}
        # late only counts if the light has one clear moment
        out.append({"id": v.id, "name": v.name, "n": len(mine), "answered": len(yes) / len(mine), "ms": float(np.median(off)) if len(off) else 0.0, "how": mean, "alike": float(np.linalg.norm(mean)),
                    "weight": float(np.mean([o["weight"] for o in mine])), "where": max(surf, key=surf.get) if surf else "", "misses": [o["t"] for o in mine if not o["yes"]], "times": [o["t"] for o in mine]})
    return out


def _same(song, voices):
    """[(a, b, likeness)]: different sounds, the same light."""
    out = []
    use = [v for v in voices if v["answered"] > .5 and v["n"] * v["answered"] >= 5 and v["alike"] > .35]
    for i, a in enumerate(use):
        for b in use[:i]:
            if a["name"] == b["name"] or np.mean([min(abs(x - y) for y in b["times"]) < .05 for x in a["times"]]) > .3:
                continue                                     # they sound together: of course they share it
            c = float(a["how"] @ b["how"] / (np.linalg.norm(a["how"]) * np.linalg.norm(b["how"]) + 1e-9))
            if c > .85:
                out.append((b["id"], a["id"], c))
    return sorted(out, key=lambda x: -x[2])


def _follows(song, li, h, start, a, b):
    """How the amount of light goes with loudness, energy and tension; and the places where it does the opposite."""
    bars = [i for i in range(song.bars) if song.time(i + 1) >= a - .5 and song.time(i + 2) <= b + .5]
    m = lambda v: np.array([v[max(0, int(song.time(i + 1) * FPS)):int(song.time(i + 2) * FPS)].mean() for i in bars])      # noqa: E731
    much, move = m(li.much), m(li.change)
    out = {"bars": len(bars)}
    if len(bars) < 6:
        return out
    r = lambda x, y: float(np.corrcoef(x, y)[0, 1]) if np.std(x) > 1e-9 and np.std(y) > 1e-9 else 0.0      # noqa: E731
    e, t, loud = h["energy"][bars], h["tension"][bars], h["loud"][bars].mean(1)
    out |= {"loudness and light": r(loud, much), "energy and light": r(e, much), "energy and movement": r(e, np.log(move + 1e-5)), "tension and movement": r(t, np.log(move + 1e-5)), "tension and light": r(t, much)}
    rank = lambda x: np.argsort(np.argsort(x)) / (len(x) - 1)      # noqa: E731
    d = (rank(much) + rank(move)) / 2 - rank(e)
    odd = []
    for k in np.argsort(-np.abs(d)):
        if abs(d[k]) > .45 and all(abs(k - q) > 2 for q, _ in odd):
            odd.append((int(k), float(d[k])))
    out["odd"] = [(bars[k] + 1, x) for k, x in odd[:6]]
    return out


def _span(song, times):
    """"bars 14-27" for a list of times."""
    b = sorted({int(song.clock.beat(t + .02) // song.beats) + 1 for t in times})
    from .show_sounds import runs
    s = runs(b)
    return f"bar{'s' if len(b) > 1 else ''} {s if len(s) < 60 else s[:57] + '...'}"


def text(song: Song, show, start=0.0, end=None, most=25, say=print) -> str:
    c = against(song, show, start, end, say)
    n = len(c["events"])
    out = [f"{song.title}: the show against the sound, {c['from']:.0f} to {c['to']:.0f} s.",
           f"Answered: {100 * c['answered']:.0f}% of what is heard ({n} starts, the noticeable ones count more).",
           f"  The same show against the song shifted at random: {100 * c['chance']:.0f}%. Shifted by whole bars, so that only the beat fits: {100 * c['other bars']:.0f}%.",
           "  " + ("The lights know this song." if c["answered"] > c["other bars"] + .12 and c["answered"] > c["chance"] + .2 else "The lights follow the beat more than this song." if c["answered"] > c["chance"] + .1 else "The lights fit the song hardly better than by chance."),
           "  The strong starts by range: " + "; ".join(f"{r} {100 * x:.0f}% of {k} (chance {100 * y:.0f}%)" for r, k, x, y in c["ranges"]) + "."]
    f = c["follows"]
    if "energy and light" in f:
        out.append(f"  Bar by bar (1 = goes along exactly, 0 = not at all, below 0 = the opposite): energy and light {f['energy and light']:+.2f}, energy and movement {f['energy and movement']:+.2f}, tension and light {f['tension and light']:+.2f}, tension and movement {f['tension and movement']:+.2f}.")
    out += ["", "HEARD AND NOT SEEN, the most noticeable first"]
    shown, seen_ = 0, defaultdict(list)
    for m in c["missed"]:
        if shown >= most or m["weight"] < .3:
            break
        if m["voice"] not in ("glide", "turn", None) and any(abs(m["t"] - q) < 4 * song.beats * song.beat_s(m["t"]) for q in seen_[m["voice"]]):
            continue                                         # the same sound again: told below, once for all
        if m["voice"] is None and any(abs(m["t"] - q) < 1.5 * song.beat_s(m["t"]) for q in seen_[None]):
            continue
        seen_[m["voice"]].append(m["t"])
        shown += 1
        out.append(f"  {shown:2}. bar {song.place(m['t'])}, {m['t']:.1f} s: {m['say']}")
    if not shown:
        out.append("  nothing worth telling")
    out += ["", "VOICE BY VOICE (how often, answered, when its light comes, on what, how much it is the same light each time)"]
    for v in sorted(c["voices"], key=lambda v: -v["weight"] * v["n"] ** .5)[:14]:
        out.append(f"  {v['id']:3}{v['name']:22}{v['n']:4} x  {100 * v['answered']:4.0f}%  {v['ms']:+4.0f} ms  {v['where']:9} {'always the same' if v['alike'] > .75 else 'mostly the same' if v['alike'] > .5 else 'a different light each time'}"
                   + (f"; not in {_span(song, v['misses'])}" if .25 < v["answered"] < .95 and v["misses"] else ""))
    late = [v for v in c["voices"] if abs(v["ms"]) > 45 and v["answered"] > .6 and v["n"] > 5]
    if late:
        out += ["", "LATE OR EARLY: " + "; ".join(f"{v['id']} {v['name']} {abs(v['ms']):.0f} ms {'late' if v['ms'] > 0 else 'early'}" for v in late)]
    if c["same"]:
        name = {v["id"]: v["name"] for v in c["voices"]}
        out += ["", "THE SAME LIGHT FOR DIFFERENT SOUNDS: " + "; ".join(f"{a} {name[a]} and {b} {name[b]}" for a, b, _ in c["same"][:6])]
    if c["reasonless"]:
        out += ["", f"LIGHT WITHOUT A SOUND ({len(c['reasonless'])} in all), the most striking"]
        out += [f"  bar {song.place(o['t'])}, {o['t']:.1f} s: {o['say']}" for o in c["reasonless"][:10]]
    if f.get("odd"):
        out += ["", "AGAINST THE SONG'S ENERGY: " + "; ".join(f"bar {b} ({song.time(b):.0f} s) has {'more' if d > 0 else 'less'} light and movement than its sound" for b, d in f["odd"]) + ". Fine if it is meant."]
    if c["still"]:
        t = sorted(c["still"], key=lambda s: s[0] - s[1])[:8]
        out += ["", "THE ROOM STANDS STILL (counted mildly above): " + "; ".join(f"{song.place(a)} for {b - a:.1f} s{' in the dark' if c['dark'][int((a + b) / 2 * FPS)] else ''}" for a, b in sorted(t))]
    return "\n".join(out)


def strips(c, ax, li, frames, y):
    """The show over time: eight ceiling rows, one row across, the triangle, the heads, the screen; returns where it ends."""
    i, j = max(0, int(ax.a * FPS)), min(li.n, int(ax.b * FPS) + 1)
    x0, x1 = float(ax.x(i / FPS)), float(ax.x(j / FPS))
    rows = [("ceiling, booth", frames["ceiling"][i:j].mean(2), 16), ("ceiling across", frames["ceiling"][i:j].mean(1), 3.6), ("triangle", frames["triangle"][i:j], 1.6), ("heads", frames["movers"][i:j], 7)]
    if "screen" in frames:
        rows.append(("screen across", frames["screen"][i:j].mean(1), 2.2))
    for name, v, high in rows:
        h = int(v.shape[1] * high)
        rgb = (np.clip(v, 0, 1) ** (1 / 2.2) * 255).astype(np.uint8).transpose(1, 0, 2)
        c.picture(rgb, x0, y, x1 - x0, h, soft=False)
        c.text(10, y + (4 if name.startswith("ceiling, ") else h / 2), name, 19, INK, "la" if name.startswith("ceiling, ") else "lm")
        if name.startswith("ceiling, "):
            c.text(10, y + h - 4, "to back wall", 19, INK, "ls")
        ax.grid(y, y + h)
        y += h + 6
    return y


def picture(song: Song, show, bar, bars=2.0, start=0.0, end=None, path="check.png", say=print):
    """Sound above, light below, and between them what was answered."""
    k = against(song, show, start, end, say)
    frames = seen(song, show, start, end, None)
    li = k["light"]
    a, b = song.time(bar), song.time(bar + bars)
    c = Canvas(1540, 1500)
    ax = Axis(c, song, a, b, 190, 1528)
    c.text(10, 10, f"{song.title}: sound and light, from bar {bar:g}", 32)
    y = ax.ruler(56) + 4
    spectrum(c, ax, song.mix, y, y + 330)
    y += 340
    # the starts: height = how noticeable, color = answered
    c.box(190, y, 1528, y + 84)
    c.text(10, y + 6, "what starts", 22)
    c.box(10, y + 38, 24, y + 52, HUES[2])
    c.text(30, y + 45, "answered", 18, DIM, "lm")
    c.box(10, y + 62, 24, y + 76, HUES[1])
    c.text(30, y + 69, "not seen", 18, DIM, "lm")
    for o in k["events"]:
        if a <= o["t"] < b:
            q, h = float(ax.x(o["t"])), 10 + min(1.5, o["weight"]) / 1.5 * 70
            c.box(q - 2, y + 84 - h, q + 3, y + 84, HUES[2] if o["yes"] else HUES[1])
            if not o["yes"] and o["weight"] > .5 or o["weight"] > .8:
                c.text(q + 6, y + 84 - h, o["id"] or "?", 17, INK)
    y += 94
    c.box(190, y, 1528, y + 84)
    c.text(10, y + 6, "how the light", 22)
    c.text(10, y + 32, "jumps", 22)
    i, j = max(0, int(a * FPS)), min(li.n, int(b * FPS) + 1)
    c.area(ax.x(np.arange(i, j) / FPS), np.sqrt(np.clip(li.jump[i:j] / 2.5, 0, 1)), y, y + 84, "#d8d8d8")
    z = y + 84 - np.sqrt(min(1, k["bar"] / 2.5)) * 84
    c.line(190, z, 1528, z, color=HUES[2])
    ax.grid(y, y + 84, False)
    y += 94
    y = strips(c, ax, li, frames, y)
    c.box(190, y, 1528, y + 70)
    c.text(10, y + 6, "light in all", 22)
    c.area(ax.x(np.arange(i, j) / FPS), li.much[i:j] / max(1e-6, li.much.max()), y, y + 70, HUES[3])
    ax.grid(y, y + 70, False)
    c.im = c.im.crop((0, 0, 1540, y + 82))
    c.save(path)
    return path


def overview(song: Song, show, start=0.0, end=None, path="check.png", say=print):
    """The whole song: energy above, light below, and where something is heard and not seen."""
    k, h = against(song, show, start, end, say), story.heard(song)
    li = k["light"]
    c = Canvas(1540, 760)
    left, w = 170, 1355
    x = lambda t: left + np.asarray(t, float) / song.seconds * w      # noqa: E731
    c.text(10, 10, f"{song.title}: {100 * k['answered']:.0f}% answered (by chance {100 * k['chance']:.0f}%)", 32)
    y = 64
    bars = [(b, float(x(song.time(b)))) for b in range(1, song.bars + 1)]
    for b, q in bars:
        if b % 8 == 1:
            c.text(q + 3, y, str(b), 20, INK if b % 16 == 1 else DIM)
    y += 30
    mid = np.array([song.time(b + 1.5) for b in range(song.bars)])
    at = np.arange(0, li.n, 10)
    n10 = lambda v: v[:len(v) // 10 * 10].reshape(-1, 10).mean(1)      # noqa: E731
    share = []
    for b in range(song.bars):
        e = [o for o in k["events"] if song.time(b + 1) <= o["t"] < song.time(b + 2)]
        share.append(sum(o["weight"] for o in e if o["yes"]) / max(1e-6, sum(o["weight"] for o in e)) if e else 0)
    for name, xs, v, color, high in (("energy", x(mid), h["energy"], "#8f8f8f", 100), ("tension", x(mid), h["tension"], HUES[4], 60), ("light in all", x(at[:len(li.much) // 10] / FPS), n10(li.much) / max(1e-6, li.much.max()), HUES[3], 100),
                                     ("light moves", x(at[:len(li.much) // 10] / FPS), np.sqrt(n10(li.change) / max(1e-9, n10(li.change).max())), "#d8d8d8", 80), ("answered", x(mid), np.array(share), HUES[2], 80)):
        c.box(left, y, left + w, y + high)
        c.area(xs, v, y, y + high, color)
        for b, q in bars:
            if b % 4 == 1:
                c.line(q, y, q, y + high, color="#6a6a6a" if b % 16 == 1 else "#333333")
        c.text(10, y + high / 2, name, 22, INK, "lm")
        y += high + 10
    c.text(10, y + 12, "not seen", 22, INK, "lm")
    c.text(10, y + 40, "(place in the list)", 17, DIM, "lm")
    top = [m for m in k["missed"] if m["weight"] > .3][:25]
    for i, m in enumerate(sorted(top, key=lambda m: m["t"])):
        q = float(x(m["t"]))
        c.line(q, y, q, y + 24, color=HUES[1], width=3)
        c.text(min(1470, q), y + 28 + i % 3 * 20, str(top.index(m) + 1), 17, DIM, "ma")
    c.im = c.im.crop((0, 0, 1540, y + 100))
    c.save(path)
    return path
