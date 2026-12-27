"""What a listener would tell about a song, from beginning to end: how it feels, where it changes, what surprises."""
from __future__ import annotations

import numpy as np

from . import ears, loops
from .paint import DIM, HUES, INK, Canvas
from .song import MIDS, RANGES, RATE, Song, note, power, smooth
from .sounds import catalogue

STEPS = 16                                                  # looks at a bar: sixteenths, in four


def heard(song: Song) -> dict:
    return song.cached("story", lambda: _heard(song))


def _grid(song, curve, q=.8):
    """(bars, sixteenths): a curve on the grid."""
    n = song.beats * 4
    out = np.full((song.bars, n), float(np.min(curve)), np.float32)
    for b in range(song.bars):
        for k in range(n):
            i, j = (int(song.clock.pos(b * song.beats + (k + e) / 4) * RATE) for e in (0, 1))
            if max(0, i) < min(len(curve), j):
                out[b, k] = np.quantile(curve[max(0, i):j], q)
    return out


def _heard(song):
    m = song.mix
    top = float(np.quantile(m.loud, .99))
    loud = _grid(song, m.loud) - top
    ranges = {n: _grid(song, m.level(lo, hi)) for n, lo, hi in RANGES}
    tops = {k: float(np.quantile(v, .97)) for k, v in ranges.items()}
    ranges = {k: v - tops[k] for k, v in ranges.items()}
    p = power(m.fine)
    ear = power(np.interp(np.log2(MIDS), np.log2([30, 60, 120, 1000, 2500, 5000, 12000]), [-9, -4, -1, 0, 3, 3, -2]))
    bright = (np.sqrt(p * ear) * np.log2(MIDS)).sum(1) / np.sqrt(p * ear).sum(1)       # octaves: the middle of what the ear hears
    bright = _grid(song, smooth(bright, 20), .5)
    at, force = ears.onsets(ears.two(m.sharp))
    beat = np.array([song.clock.beat(t / RATE) for t in at])
    dense = np.zeros((song.bars, song.beats))
    for b, f in zip(beat, force):
        if 0 <= b < song.bars * song.beats:
            dense[int(b // song.beats), int(b % song.beats)] += min(1.0, f / 4)
    n = song.bars
    lv = np.clip(1 + loud.mean(1) / 30, 0, 1)
    sub = np.clip(1 + ranges["sub"].mean(1) / 24, 0, 1)
    d = np.clip(dense.mean(1) / max(1e-6, np.quantile(dense.mean(1), .95)), 0, 1)
    hi = np.clip(1 + ranges["high"].mean(1) / 24, 0, 1)
    energy = .4 * lv ** 1.5 + .25 * sub + .2 * d + .15 * hi
    # tension: something climbs, or what belongs under the music is held back
    climb = np.zeros(n)
    for i in range(1, n):
        a = max(0, i - 3)
        x = np.arange(i - a + 1)
        slope = lambda v: np.polyfit(x, v[a:i + 1], 1)[0] if len(x) > 1 else 0      # noqa: E731, B023
        climb[i] = np.clip(slope(bright.mean(1)) / .25, 0, 1) + np.clip(slope(dense.mean(1)) / .8, 0, 1) + np.clip(slope(loud.mean(1)) / 2.5, 0, 1)
    up = np.zeros(n)
    for g in catalogue(song).glides:
        if g["to"] > g["from"] + 7 and g["t1"] - g["t0"] > .5:
            for b in range(max(0, int(song.clock.beat(g["t0"]) // song.beats)), min(n, int(song.clock.beat(g["t1"]) // song.beats) + 1)):
                up[b] = max(up[b], min(1, (g["t1"] - g["t0"]) / 2))
    held = np.clip(.75 - sub, 0, .75) * lv * (np.maximum.accumulate(sub) > .7)
    tension = np.clip(.3 * climb + .35 * up + .8 * held, 0, 1)
    out = {"loud": loud, "ranges": ranges, "bright": bright, "dense": dense, "energy": energy, "tension": tension, "sub": sub}
    out["holes"], out["holds"] = ears.holes(m, song.time(2) - song.time(1)), ears.holds(m, 1.4 * song.beat_s(song.seconds / 2))
    out["parts"] = _parts(song, out)
    out["surprises"], out["contrasts"] = _surprises(song, out), _contrasts(song, out)
    out["climbs"] = _climbs(song, out)
    return out


def _parts(song, h):
    """[(first bar, seconds, name)]: from the data file if a person named them there, else where the sound changes."""
    if song.tune and song.tune.parts:
        got = [(int(song.clock.beat(t + .02) // song.beats) + 1, float(t), n) for t, n in song.tune.parts]
        return [(max(1, b), t, n) for b, t, n in got]
    x = np.concatenate([h["ranges"][k].mean(1, keepdims=True) for k in h["ranges"]] + [h["dense"].mean(1, keepdims=True) * 3], 1)
    n, new = len(x), np.zeros(len(x))
    for i in range(2, n - 1):
        new[i] = np.sqrt(((x[max(0, i - 4):i].mean(0) - x[i:i + 4].mean(0)) ** 2).mean()) * (1.2 if i % 4 == 0 else 1)
    cut = [0]
    for i in np.argsort(-new):
        if new[i] > max(3.5, np.quantile(new, .7)) and min(abs(i - c) for c in cut) >= 3:
            cut.append(int(i))
    cut.sort()
    out, most = [], max(h["energy"][a:b].mean() for a, b in zip(cut, cut[1:] + [n]))
    for a, b in zip(cut, cut[1:] + [n]):
        e, low, rises = h["energy"][a:b].mean(), h["sub"][a:b].mean(), b - a > 2 and np.polyfit(np.arange(b - a), h["loud"][a:b].mean(1), 1)[0] * (b - a) > 4
        name = "full" if e > .85 * most and low > .4 else "building" if rises or h["tension"][a:b].mean() > .45 else "groove" if low > .5 and e > .6 * most else "calm" if e < .55 * most else "without bass" if low < .4 else "middle"
        out.append((a + 1, float(song.time(a + 1)), name))
    return out


def _surprises(song, h):
    """[{t, what, size}]: against what the same place did in the bars that should be alike."""
    c, L, S = loops.compared(song), h["loud"], h["ranges"]["sub"]
    n, k = L.shape
    out = []
    for b in range(4, n):
        # what one expects: the loop goes on as it did (after bars like the last one), and as it did 2 and 4 bars ago
        ref = [j for j in c["bars"][b - 1]["like"] if j < b][:2] + [b - 4, b - 2] + ([b - 8] if b >= 8 else [])
        exp, wide = np.median(L[ref], 0), np.ptp(L[ref], 0)
        exs = np.median(S[ref], 0)
        d, ds = L[b] - exp, S[b] - exs
        i = 0
        while i < k:
            for test, what in ((d[i] < -11 and exp[i] > -15 and wide[i] < 14, "stops"), (d[i] > 11 and L[b, i] > -9 and wide[i] < 14, "bursts in"),
                               (ds[i] < -17 and exs[i] > -8 and d[i] > -11, "bass gone"), (ds[i] > 17 and S[b, i] > -6 and d[i] < 11 and exs[i] < -20, "bass comes")):
                if test:
                    j = i
                    v = d if what in ("stops", "bursts in") else ds
                    while j + 1 < k and np.sign(v[j + 1]) == np.sign(v[i]) and abs(v[j + 1]) > .6 * abs(v[i]):
                        j += 1
                    out.append({"t": float(song.clock.pos(b * song.beats + i / 4)), "t1": float(song.clock.pos(b * song.beats + (j + 1) / 4)), "what": what,
                                "size": float(np.abs(v[i:j + 1]).mean() * (1 if what in ("stops", "bursts in") else .6) * min(2, 1 + (j - i) / 4))})
                    i = j
                    break
            i += 1
    for z in h["holes"]:                                     # short ones are lost between the sixteenths
        b, i = divmod(song.clock.beat(z["t0"]) * 4 + .3, k)
        b, i, dur = int(b), int(i), z["t1"] - z["t0"]
        ref = [j for j in c["bars"][b]["like"][:3] if 0 <= b < n] if 0 <= b < n else []
        there = [q for q in h["holes"] if q["what"] == z["what"] and any(abs(q["t0"] - song.clock.pos((j - 1) * song.beats + i / 4)) < .1 for j in ref)]
        if z["what"] == "all" and dur > .06 and not there:
            out.append({"t": z["t0"], "t1": z["t1"], "what": "stops", "size": z["deep"] * min(2, .4 + dur / .25) * float(np.clip(1.2 + L[b].max() / 20, .1, 1))})
    out = [s for s in out if s["t"] < song.time(n)]              # that the song ends is no surprise
    # the first of a row only: the second bar without bass is no surprise any more
    bar_s = song.time(2) - song.time(1)
    out = [s for s in out if not any(q["what"] == s["what"] != "stops" and .1 < s["t"] - q["t"] < 1.2 * bar_s for q in out)]
    out.sort(key=lambda s: -s["size"])
    keep = []
    for s in out:
        if all(abs(s["t"] - q["t"]) > .9 * song.beat_s(s["t"]) for q in keep):
            keep.append(s)
    return keep[:16]


def _contrasts(song, h):
    """[{t, size, loud, sub, dense, bright}]: the two beats before against the two after, at every beat."""
    L, S, B = h["loud"].reshape(-1), h["ranges"]["sub"].reshape(-1), h["bright"].reshape(-1)
    D = np.repeat(h["dense"].reshape(-1), 4)
    out = []
    for k in range(8, len(L) - 8, 4):
        a, b = slice(k - 8, k), slice(k, k + 8)
        q = lambda v, s: float(np.median(np.maximum(v[s], -40)))      # noqa: E731
        dl, ds = q(L, b) - q(L, a), np.clip(q(S, b), -30, 0) - np.clip(q(S, a), -30, 0)
        dd, db_ = float(D[b].mean() - D[a].mean()), q(B, b) - q(B, a)
        size = abs(dl) + .5 * abs(ds) + 2 * abs(dd) + 3 * abs(db_)
        out.append({"t": float(song.clock.pos(k / 4)), "size": size, "loud": dl, "sub": float(ds), "dense": dd, "bright": db_, "down": k % (4 * song.beats) == 0})
    out.sort(key=lambda c: -c["size"] * (1.1 if c["down"] else 1))
    keep = []
    for c in out:
        if all(abs(c["t"] - q["t"]) > 2.5 * song.beat_s(c["t"]) for q in keep):
            keep.append(c)
    return keep[:12]


def _climbs(song, h):
    """[(first bar, last bar, [what grows])]: over two to eight bars, steadily."""
    n, got = song.bars, []
    series = {"louder": (h["loud"].mean(1), 5, "dB"), "brighter": (h["bright"].mean(1), .8, "octaves"), "busier": (np.log2(h["dense"].mean(1) + .3), .9, "doublings")}
    for length in (8, 6, 4, 3):
        for a in range(0, n - length + 1):
            b = a + length
            if any(x < b and a < y for x, y, _ in got):
                continue
            up = []
            x = np.arange(length)
            for name, (v, least, unit) in series.items():
                k = np.polyfit(x, v[a:b], 1)[0] * (length - 1)
                if k > least and np.corrcoef(x, v[a:b])[0, 1] > .85:
                    up.append((name, float(k), unit))
            if len(up) >= 2 or up and up[0][1] > 2 * series[up[0][0]][1]:
                got.append((a, b, up))
    return sorted((a + 1, b, up) for a, b, up in got)


def _digits(v):
    s = "".join(str(int(np.clip(round(9 * x), 0, 9))) for x in v)
    return [s[a:a + 16] for a in range(0, len(s), 16)]


def _said(song, c):
    out = []
    if abs(c["loud"]) > 2.5:
        out.append(f"{abs(c['loud']):.0f} dB {'louder' if c['loud'] > 0 else 'quieter'}")
    if abs(c["sub"]) > 6:
        out.append("the bass comes" if c["sub"] > 0 else "the bass goes")
    if abs(c["dense"]) > .7:
        out.append("busier" if c["dense"] > 0 else "fewer hits")
    if abs(c["bright"]) > .35:
        out.append("brighter" if c["bright"] > 0 else "darker")
    return ", ".join(out) or "another sound"


def text(song: Song) -> str:
    h, cat, loop = heard(song), catalogue(song), loops.compared(song)
    n = song.bars
    out = [f"{song.title.upper()} as a listener hears it. {song.seconds:.0f} s, {n} bars, {60 / song.beat_s(song.seconds / 2):.1f} beats a minute"
           + ("" if song.clock.t is None else " (it bends)") + (f", heard as {', '.join(song.stems)}." if song.stems else ", heard as one mix (instruments can't be told apart surely)."),
           "Places are bar:beat. Energy and tension run from 0 to 9, one digit a bar. Tension = something climbs, or the bass is held back while the rest goes on.", ""]
    for a, (e, t) in enumerate(zip(_digits(h["energy"]), _digits(h["tension"]))):
        g = lambda s: " ".join(s[k:k + 4] for k in range(0, len(s), 4))      # noqa: E731
        out.append(f"  from bar {16 * a + 1:3}   energy {g(e):21}tension {g(t):21}bars alike {g(''.join(loop['letters'][16 * a:16 * a + 16]))}")
    out += ["", "THE BIGGEST CONTRASTS, in order (two beats before against two beats after)"]
    for i, c in enumerate(h["contrasts"][:8]):
        out.append(f"  {i + 1}. {song.when(c['t'])}: {_said(song, c)}")
    if h["surprises"]:
        out += ["", "SURPRISES, in order (against what the loop led you to expect)"]
        say = {"stops": "it breaks off where the loop would go on", "bursts in": "it bursts in where the loop is quiet", "bass gone": "the bass is missing where it always was", "bass comes": "bass where there never was any"}
        for i, s in enumerate(h["surprises"][:10]):
            out.append(f"  {i + 1}. {song.when(s['t'])}: {say[s['what']]}, for {s['t1'] - s['t']:.2f} s")
    big = sorted((g for g in cat.glides), key=lambda g: -abs(g["to"] - g["from"]) * g["stands"] * (g["t1"] - g["t0"]) ** .5)[:12]
    if big:
        out += ["", "LINES THAT RISE OR FALL, the clearest: " + "; ".join(f"{song.place(g['t0'])} {'up' if g['to'] > g['from'] else 'down'} {note(g['from'])}-{note(g['to'])} in {g['t1'] - g['t0']:.1f} s" for g in sorted(big, key=lambda g: g["t0"]))]
    out += ["", "BAR BY BAR (only where something happens)"]
    first = {v.id: float(v.t.min()) for v in cat.voices[:20]}
    parts = h["parts"] + [(n + 1, song.seconds, "")]
    middle = np.array([song.time(b + 1.5) for b in range(n)])
    for (a, t0, name), (b, t1, _) in zip(parts, parts[1:]):
        r = [i for i in range(n) if t0 <= middle[i] < t1]
        if not r:
            out.append(f"\n  {name.upper()}   {song.place(t0)} to {song.place(t1)}, {t0:.1f} to {t1:.1f} s")
            continue
        a, b = r[0] + 1, r[-1] + 2
        low, d = h["sub"][r].mean(), h["dense"][r].mean()
        here = [f"{v.id} {v.name}" for v in cat.voices if ((v.t >= t0 - .02) & (v.t < t1 - .02)).sum() >= max(2, len(r) // 2)][:7]
        out.append(f"\n  {name.upper()}   bars {a}{f'-{b - 1}' if b - 1 > a else ''}, {t0:.1f} to {t1:.1f} s")
        out.append(f"     {-h['loud'][r].mean():.0f} dB under the loudest, {'full bass' if low > .75 else 'some bass' if low > .4 else 'hardly any bass'}, {d:.1f} starts a beat" + (f"; heard: {', '.join(here)}" if here else ""))
        for i in r:
            say, x, y = [], song.time(i + 1), song.time(i + 2)
            if i:
                dl = h["loud"][i].mean() - h["loud"][i - 1].mean()
                if abs(dl) > 3.5:
                    say.append(f"{abs(dl):.0f} dB {'louder' if dl > 0 else 'quieter'} than the bar before")
                ds = h["sub"][i] - h["sub"][i - 1]
                if abs(ds) > .35:
                    say.append("the bass comes in" if ds > 0 else "the bass drops out")
                dd = (h["dense"][i].mean() + .3) / (h["dense"][i - 1].mean() + .3)
                if (dd > 1.7 or dd < .6) and max(h["dense"][i].mean(), h["dense"][i - 1].mean()) > 1.2:
                    say.append(f"{'busier' if dd > 1 else 'fewer hits'} ({h['dense'][i].mean():.1f} a beat)")
            for q in h["climbs"]:
                if q[0] == i + 1:
                    say.append(f"from here to the end of bar {q[1]} it climbs: " + ", ".join(f"{w} by {k:.1f} {u}" for w, k, u in q[2]))
            for z in h["holes"]:
                if x - .02 <= z["t0"] < y - .02 and z["t1"] - z["t0"] > (.07 if z["what"] == "all" else .3):
                    say.append(f"HOLE at {song.place(z['t0'])}" + (" (bass only)" if z["what"] == "bass" else "") + f", {z['t1'] - z['t0']:.2f} s")
            for p, q in h["holds"]:
                if x - .02 <= p < y - .02:
                    say.append(f"stands still from {song.place(p)} for {q - p:.1f} s")
            lines = [g for g in cat.glides if x - .02 <= g["t0"] < y - .02 and abs(g["to"] - g["from"]) >= 8]
            for g in sorted(sorted(lines, key=lambda g: -abs(g["to"] - g["from"]) * g["stands"])[:2], key=lambda g: g["t0"]):
                say.append(f"a line {'rises' if g['to'] > g['from'] else 'falls'} from {song.place(g['t0'])}, {note(g['from'])} to {note(g['to'])} in {g['t1'] - g['t0']:.1f} s")
            new = [f"{v} ({cat.voices[k].name})" for k, (v, t) in enumerate(first.items()) if x - .02 <= t < y - .02]
            if new and i:
                say.append("first time: " + ", ".join(new))
            for s in h["surprises"]:
                if x - .02 <= s["t"] < y - .02 and s["what"] in ("bursts in", "bass comes") and not any("comes in" in w or "louder" in w for w in say):
                    say.append(f"{'bursts in' if s['what'] == 'bursts in' else 'bass'} at {song.place(s['t'])}, unexpected")
            q = loop["bars"][i]
            if q["like"]:
                fresh = [g for g in q["new"] if g["weight"] > 350 and not g.get("as") and "glide" not in g][:1]
                gone = [g for g in q["gone"] if g["weight"] > 500 and not g.get("as")][:1]
                if fresh or gone:
                    say.append(f"like bar {q['like'][0]}" + "".join(f", but new: {loops.words(song, g)}" for g in fresh) + "".join(f", without {loops.words(song, g, True).split(': ')[0]}" for g in gone))
            sung = [w for p, q_, w in song.words if x - .02 <= p < y - .02]
            if sung:
                say.append("sung: \"" + " ".join(sung) + "\"")
            if say:
                out.append(f"     bar {i + 1:3} ({x:.1f} s): " + "; ".join(say))
    return "\n".join(out)


def picture(song: Song, path="story.png"):
    """The whole song on one page."""
    h, cat = heard(song), catalogue(song)
    left, w = 150, 1370
    voices = cat.voices[:12]
    c = Canvas(left + w + 20, 60 + 40 + 30 + 170 + 110 + 110 + 110 + len(voices) * 26 + 90)
    c.text(10, 10, f"{song.title}: the whole song", 32)
    x = lambda t: left + np.asarray(t) / song.seconds * w      # noqa: E731
    y = 64
    bars = [(b, float(x(song.time(b)))) for b in range(1, song.bars + 1)]
    for b, q in bars:
        if b % 8 == 1:
            c.text(q + 3, y, str(b), 20, INK if b % 16 == 1 else DIM)
    y += 28
    for k, (b, t, name) in enumerate(h["parts"]):
        q0, q1 = float(x(t)), float(x(h["parts"][k + 1][1] if k + 1 < len(h["parts"]) else song.seconds))
        c.box(q0, y, q1 - 2, y + 26, HUES[k % 2 * 6 if k % 2 else 0])
        s = name.split(",")[0]
        while s and c.width(s, 16) > q1 - q0 - 8:
            s = s[:-1]
        if len(s) > 2:
            c.text(q0 + 4, y + 13, s, 16, "#000000", "lm")
    y += 34
    at = np.array([song.clock.pos((k + .5) / 4) for k in range(song.bars * song.beats * 4)])
    at_bar = np.array([song.time(b + 1.5) for b in range(song.bars)])

    def panel(name, high, draw):
        nonlocal y
        c.box(left, y, left + w, y + high)
        draw(y, y + high)
        for b, q in bars:
            if b % 4 == 1:
                c.line(q, y, q, y + high, color="#6a6a6a" if b % 16 == 1 else "#333333")
        c.text(10, y + high / 2, name, 22, INK, "lm")
        y += high + 10
    dots = np.clip(1 + h["loud"].reshape(-1) / 36, 0, 1)
    panel("loudness", 120, lambda a, b: c.area(x(at), dots, a, b, "#8f8f8f"))
    panel("bass", 60, lambda a, b: c.area(x(at), np.clip(1 + h["ranges"]["sub"].reshape(-1) / 30, 0, 1), a, b, HUES[1]))
    panel("brightness", 60, lambda a, b: c.area(x(at), np.clip((h["bright"].reshape(-1) - np.quantile(h["bright"], .02)) / max(.1, np.ptp(np.quantile(h["bright"], (.02, .98)))), .02, 1), a, b, HUES[3]))
    panel("starts a beat", 70, lambda a, b: c.area(x(at_bar), h["dense"].mean(1) / h["dense"].mean(1).max(), a, b, HUES[2]))
    panel("tension", 60, lambda a, b: c.area(x(at_bar), h["tension"], a, b, HUES[4]))
    for k, v in enumerate(voices):
        c.box(left, y, left + w, y + 22)
        c.text(10, y + 11, f"{v.id} {v.name}"[:16], 17, INK, "lm")
        for t in v.t:
            q = float(x(t))
            c.line(q, y + 2, q, y + 20, color=HUES[k % 8], width=2)
        for b, q in bars:
            if b % 16 == 1:
                c.line(q, y, q, y + 22, color="#6a6a6a")
        y += 26
    c.text(10, y + 15, "holes", 20, INK, "lm")
    for z in h["holes"]:
        if z["what"] == "all" and z["t1"] - z["t0"] > .08:
            c.box(float(x(z["t0"])), y + 4, max(float(x(z["t0"])) + 3, float(x(z["t1"]))), y + 24, "#ffffff")
    y += 30
    c.im = c.im.crop((0, 0, c.w, y + 10))
    c.save(path)
    return path
