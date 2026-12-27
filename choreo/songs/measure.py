"""What there is to know about a recording, without the recording: drum hits, where the beats are,
how loud each part of the spectrum is and which notes sound. A premade show is made from this.

    save(path, sound, about, stems)         44.1 kHz, one or two channels; writes a small zip of the mix and of each
                                            instrument by itself (stems: name -> sound, see separate.py; none: the mix alone)
    load(path)                              -> dict of arrays, with "about" and "stem"

load(path)["stem"]["bass"] and so on are dicts of what `shape` measures; {} for zips made before 2027 (version 1).
"""
from __future__ import annotations

import json
import os

import numpy as np
from scipy.fft import irfft, rfft
from scipy.ndimage import uniform_filter1d
from scipy.signal import resample_poly

from listen.beat_net import FPS, Mel, Net
from listen.beat_net import STEP as FRAME
from listen.hits import KINDS, HitDetector
from listen.types import HOP, SR

VERSION = 2
STEMS, PARTS = ("drums", "bass", "vocals", "other"), ("kick", "snare", "hats", "toms")
FINE = 220                      # samples between two looks at the spectrum's loudness: 5 ms
RATE = SR / FINE
EDGES = np.geomspace(28, 17000, 34)       # its 32 bands
MIDS = EDGES[1:-1]
NOTES = np.arange(24, 108)      # MIDI: C1 (33 Hz) to B7
FLOOR = -100.0                  # dB, stored as 0; every step is 0.4 dB
FAINT = -76.0                   # dB: below this a stem holds only what leaked in
BATCH = 2048
# stems with a melody, its range (MIDI), and whether it is one voice or several at once
SINGS = {"bass": (22, 72, 1), "vocals": (40, 88, 1), "other": (48, 104, 2)}
# how the curves of a stem are kept in bytes: value = (byte - zero) * step
UNITS = {"level": (0.4, 250.0), "attack": (0.15, 0), "noise": (1 / 255, 0), "width": (1 / 255, 0), "side": (1 / 127, 128), "sure": (1 / 255, 0),
         "rate": (0.1, 0), "depth": (1 / 255, 0), "bright": (0.05, 0), "pitch": (0.01, 0)}


def _bytes(db):
    return np.clip((db - FLOOR) / 0.4, 0, 255).astype(np.uint8)


def _windows(x, size, hop):
    """Frames of that size around every hop-th sample."""
    x = np.pad(x, (size // 2, size))
    n = (len(x) - size - size // 2) // hop + 1
    v = np.lib.stride_tricks.sliding_window_view(x, size)[::hop][:n]
    return (v[i:i + BATCH] for i in range(0, n, BATCH))


def _bank(size, edges):
    f = np.fft.rfftfreq(size, 1 / SR)
    lo, mid, hi = edges[:-2, None], edges[1:-1, None], edges[2:, None]
    b = np.maximum(0, np.minimum((f - lo) / (mid - lo), (hi - f) / (hi - mid)))
    for row, m in zip(b, mid[:, 0]):                   # a band narrower than the spectrum's own steps
        if row.sum() < 0.5:
            row[np.abs(f - m).argmin()] = 1
    return b.astype(np.float32)


def _look(x, size, hop):
    """Batches of power spectra."""
    win = np.hanning(size + 1)[:-1].astype(np.float32)
    win /= win.sum() / 2
    return (np.abs(rfft(w * win)) ** 2 for w in _windows(x, size, hop))


def _power(x, size, hop, bank):
    return np.concatenate([p @ bank.T for p in _look(x, size, hop)])


_db = lambda p: 10 * np.log10(p + 1e-12)       # noqa: E731
_steps = lambda name, v: np.clip(np.round(v / UNITS[name][0] + UNITS[name][1]), 0, 255).astype(np.uint8)       # noqa: E731


def loudness(x):
    """What the sound is multiplied by before anything is measured: the mix peaks at 0.9."""
    mono = x if x.ndim == 1 else x.mean(1)
    return 0.9 / max(1e-4, float(np.quantile(np.abs(mono[::7]), 0.9995)))


def measure(x: np.ndarray) -> dict:
    """The mix, as one channel."""
    x = np.asarray(x, np.float32)
    x = (x if x.ndim == 1 else x.mean(1)) * loudness(x)
    # the spectrum: quick for everything above 200 Hz, longer looks for the bass
    high, low = _power(x, 1024, FINE, _bank(1024, EDGES)), _power(x, 4096, FINE, _bank(4096, EDGES))
    n = min(len(high), len(low))
    fine = np.where(MIDS < 200, low[:n], high[:n])
    kick = _power(x, 1024, FINE, _bank(1024, np.array([0, 60, 150.])))[:n]       # the bass again, vaguer but quick
    notes = _power(x, 8192, FRAME, _bank(8192, _keys()))
    mel, net, score = Mel(), Net(), []
    frames = []
    for i in range(0, len(x), FRAME):
        for m in mel.push(x[i:i + FRAME]):
            frames.append(m)
            score.append(net.step(m))
    return {"fine": _bytes(_db(fine)), "kick": _bytes(_db(kick)), "notes": _bytes(_db(notes)), "mel": np.clip(np.array(frames) * 25, 0, 255).astype(np.uint8),
            "beat": np.array(score, np.float32).reshape(-1, 2), "hits": drum_hits(x)}


def drum_hits(x):
    """[seconds, kind (0 kick, 1 snare, 2 hat), strength] as the live show's ear hears them (listen/hits.py)."""
    ears, hits = HitDetector(), []
    for k in range(len(x) // HOP):
        hits += [(h.t, KINDS.index(h.kind), h.strength) for h in ears.push(x[k * HOP:k * HOP + HOP], (k + 1) * HOP / SR)]
    return np.array(hits, np.float32).reshape(-1, 3)


def _keys():
    return 440 * 2 ** ((np.arange(23, 109) - 69) / 12)


def shape(x: np.ndarray, sings=None, picture=True) -> dict:
    """One instrument, [samples, 2] or one channel, already at the loudness of the mix.

    200 times a second (RATE):  fine    its spectrum, dB in 32 bands
                                level   its loudness, dB
                                attack  how much starts, dB by which the spectrum jumped up within 5 ms
                                bright  where in the spectrum it sits, octaves above 20 Hz
    50 times a second (FPS):    noise   0 = a clear tone, 1 = hiss
                                width   0 = one channel, 0.5 = left and right have nothing in common
                                side    -1 = left, 1 = right
    with sings=(low, high, voices):   notes   dB of each semitone (NOTES), 50 times a second
                                pitch   its melody 100 times a second, MIDI with cents, 0 = none; sure: 0..1
                                rate, depth     its wobble, 50 times a second: Hz, and 0..1 how strong and regular
    """
    x = np.asarray(x, np.float32)
    x = np.stack([x, x], 1) if x.ndim == 1 else x
    same = np.array_equal(x[:, 0], x[:, 1])
    ears = [x[:, 0]] if same else [x[:, 0], x[:, 1]]
    both = lambda f: sum(f(e) for e in ears) / len(ears)         # noqa: E731 - power of the two channels: what is out of phase counts too
    # one look for three things: the bands, 45 to 140 Hz again for what starts there, and everything together
    bank = np.vstack([_bank(1024, EDGES), _bank(1024, np.array([20, 45, 80, 140, 240.])), np.full((1, 513), 0.67, np.float32)])
    look = both(lambda e: _power(e, 1024, FINE, bank))
    fine, thump, total = look[:, :len(MIDS)], look[:, len(MIDS):-1], _db(look[:, -1])
    bass = MIDS < 200
    fine[:, bass] = both(lambda e: _deep(e, len(fine)))
    out, on = {}, total > FAINT
    fine_db = _db(fine)
    if picture:
        out["fine"] = np.where(fine_db > FAINT, _bytes(fine_db) & 254, 0)          # steps of 0.8 dB: a smaller file
    out["level"] = np.where(on, _steps("level", total), 0)
    # what starts: a short look, so that the moment is sharp
    quick = _db(both(lambda e: _power(e, 256, FINE, _bank(256, np.geomspace(90, 18000, 14)))))
    slow = _db(thump)
    up = lambda q, back: np.maximum(0, q - np.maximum(np.roll(q, back, 0), np.roll(q, back + 1, 0)))       # noqa: E731
    floor = max(float(quick.max()), float(slow.max())) - 50
    jump = up(np.maximum(quick, floor), 1).mean(1) + 0.5 * up(np.maximum(slow, floor), 3).mean(1)
    jump[:4] = 0
    out["attack"] = _steps("attack", jump)
    a = np.sqrt(fine)
    bright = a @ np.log2(MIDS / 20) / np.maximum(a.sum(1), 1e-9)
    out["bright"] = np.where(on, _steps("bright", bright), 0)
    # slower things
    n = len(x) // FRAME + 1
    on = on[np.minimum((np.arange(n) * FRAME / FINE).astype(int), len(on) - 1)]
    out["noise"] = np.where(on, _steps("noise", _hiss(ears, n)), 0)
    l, r = x[:, 0], x[:, -1]
    soft = lambda v: np.add.reduceat(np.pad(v, (FRAME, FRAME)), np.arange(n) * FRAME) + np.add.reduceat(np.pad(v, (0, 2 * FRAME)), np.arange(n) * FRAME)       # noqa: E731
    ll, rr, lr = soft(l * l), soft(r * r), soft(l * r)
    out["width"] = np.where(on, _steps("width", (ll + rr - 2 * lr) / np.maximum(2 * (ll + rr), 1e-9)), 0)
    out["side"] = np.where(on, _steps("side", (rr - ll) / np.maximum(ll + rr, 1e-9)), 128)
    if sings:
        notes = _db(both(lambda e: _power(e, 8192, FRAME, _bank(8192, _keys()))))
        out["notes"] = np.where(notes > FAINT, _bytes(notes) & 254, 0)
        low, high, voices = sings
        pitch, sure = melody(x.mean(1), low, high) if voices == 1 else topline(ears, low, high)
        quiet = total[np.minimum((np.arange(len(pitch)) * (SR // 100) / FINE).astype(int), len(total) - 1)] < max(FAINT, total.max() - 45)
        out["pitch"] = np.where((sure < (0.5 if voices == 1 else 0.4)) | quiet, 0, np.round(pitch * 100)).astype(np.uint16)
        out["sure"] = np.where(quiet, 0, _steps("sure", sure))
        soft = uniform_filter1d(uniform_filter1d(fine, 5, axis=0), 5, axis=0)       # a low note's own vibration is no wobble
        a = np.sqrt(soft)
        rate, depth = wobble(_db(soft[:, ~bass].sum(1)), a @ np.log2(MIDS / 20) / np.maximum(a.sum(1), 1e-9), n)
        out["rate"], out["depth"] = np.where(on, _steps("rate", rate), 0), np.where(on, _steps("depth", depth), 0)
    return out


def _deep(x, n):
    """The bands below 200 Hz: a look of 93 ms, taken of a slower copy of the sound."""
    x = resample_poly(x, 1, 16).astype(np.float32)
    w = np.lib.stride_tricks.sliding_window_view(np.pad(x, (128, 512)), 256)
    bank = _bank(4096, EDGES)[MIDS < 200, :129]
    win = np.hanning(257)[:-1].astype(np.float32)
    return np.abs(rfft(w[np.minimum(np.round(np.arange(n) * FINE / 16).astype(int), len(w) - 1)] * win / win.sum() * 2)) ** 2 @ bank.T


def _hiss(ears, n):
    """How flat the spectrum is within each band: a tone is a peak, noise is not. Weighted by the bands' power;
    below 190 Hz everything counts as a tone."""
    cut = np.searchsorted(np.fft.rfftfreq(4096, 1 / SR), np.geomspace(190, 16000, 21))
    wide, flat, all_ = np.diff(cut), 0, 0
    for e in ears:
        got = [(np.exp(np.add.reduceat(np.log(p + 1e-14), cut, 1)[:, :-1] / wide) @ wide, p.sum(1)) for p in _look(e, 4096, FRAME)]
        flat, all_ = flat + np.concatenate([a for a, _ in got])[:n], all_ + np.concatenate([b for _, b in got])[:n]
    return np.clip(flat / np.maximum(all_, 1e-12) / 0.56, 0, 1)         # noise itself measures 0.56


def melody(x, low, high, fps=100):
    """(MIDI with cents, how sure 0..1) of the one voice that leads: at which shift the sound repeats itself (YIN),
    and the smoothest way through that."""
    down = 8 if high < 76 else 4                        # enough for its harmonics
    whole, x = x, resample_poly(x, 1, down).astype(np.float32)
    rate, hop = SR / down, SR // fps
    grid = np.arange(low, high + 0.01, 0.25)            # MIDI
    lag = rate / (440 * 2 ** ((grid - 69) / 12))
    most = int(lag[0]) + 2
    size = max(int(rate * 0.04), int(1.5 * most))
    n = len(x) * down // hop + 1
    at = np.round(np.arange(n) * hop / down).astype(int)
    pad = np.pad(x, (size // 2 + most // 2, size + 2 * most))
    m = int(2 ** np.ceil(np.log2(size + most)))
    cost = np.empty((n, len(grid)), np.float32)
    i0 = lag.astype(int)
    part = (lag - i0).astype(np.float32)
    for i in range(0, n, BATCH):
        w = pad[at[i:i + BATCH, None] + np.arange(size + most)]
        same = irfft(rfft(w, m) * np.conj(rfft(w[:, :size], m)), m)[:, :most]
        power = np.concatenate([np.zeros((len(w), 1), np.float32), np.cumsum(w * w, 1, dtype=np.float64)], 1)
        d = np.maximum(power[:, size:size + 1] + power[:, size:size + most] - power[:, :most] - 2 * same, 0)
        d = d[:, 1:] * np.arange(1, most) / np.maximum(np.cumsum(d[:, 1:], 1), 1e-9)
        d = np.concatenate([np.ones((len(d), 1)), d], 1)
        cost[i:i + BATCH] = d[:, i0] * (1 - part) + d[:, np.minimum(i0 + 1, most - 1)] * part
    # twice the period fits as well as the period. So: rather the shorter one, and a note that can be seen in the spectrum
    db = _on_grid([whole], low, high, grid, fps)[:n]
    unseen = np.clip((db.max(1, keepdims=True) - db - 15) / 20, 0, 1) * 0.25
    pitch, _ = _smoothest(cost + unseen + 0.05 / 12 * (high - grid), grid)
    k = np.clip(np.round((pitch - low) * 4).astype(int), 0, len(grid) - 1)
    return pitch, np.clip(1 - cost[np.arange(n), k], 0, 1)


def _on_grid(ears, low, high, grid, fps):
    """dB of the spectrum at these pitches."""
    bank = _bank(8192, 440 * 2 ** ((np.arange(low - 0.5, high + 1.51, 0.5) - 69) / 12))        # half semitones, read in between
    db = _db(sum(_power(e, 8192, SR // fps, bank) for e in ears))
    k = np.clip((grid - low) * 2, 0, db.shape[1] - 1.001)
    i, part = k.astype(int), k - k.astype(int)
    return db[:, i] * (1 - part) + db[:, i + 1] * part


def topline(ears, low, high, fps=100):
    """The same for sounds that play several notes at once: the line that stands out most in the spectrum."""
    grid = np.arange(low, high + 0.01, 0.25)
    db = _on_grid(ears, low, high, grid, fps)
    out = np.clip((db - np.median(db, 1, keepdims=True)) / 40, 0, 1)            # 40 dB above the rest: as clear as can be
    return _smoothest((1 - out).astype(np.float32), grid)


def _smoothest(cost, grid):
    """The cheapest way through [time, pitch], where jumps cost extra. -> (pitch, 1 - cost)"""
    n = len(cost)
    way, best = np.empty(cost.shape, np.int16), cost[0].copy()
    rows, shifts = np.arange(len(grid)), np.arange(-6, 7)
    price = 0.03 * np.abs(shifts)
    index = np.clip(rows[:, None] + shifts, 0, len(grid) - 1)
    for k in range(1, n):
        near = best[index] + price
        j = near.argmin(1)
        v, frm = near[rows, j], index[rows, j]
        i = int(best.argmin())
        far = best[i] + 0.35
        way[k] = np.where(v <= far, frm, i)
        best = np.minimum(v, far) + cost[k]
        best -= best.min()
    path = np.empty(n, int)
    path[-1] = best.argmin()
    for k in range(n - 1, 0, -1):
        path[k - 1] = way[k, path[k]]
    c = lambda o: cost[np.arange(n), np.clip(path + o, 0, len(grid) - 1)]       # noqa: E731
    a, b, d = c(-1), c(0), c(1)
    bend = np.clip(0.5 * (a - d) / np.maximum(a - 2 * b + d, 1e-6), -0.5, 0.5)
    return grid[path] + bend * 0.25, np.clip(1 - b, 0, 1)


def wobble(growl, bright, n):
    """(Hz, depth 0..1), 50 times a second: whether the loudness above 200 Hz (dB) or the brightness (octaves) go up
    and down evenly, 1.8 to 15 times a second. Depth 1 is 12 dB or an octave and a half, as even as can be."""
    growl = np.maximum(growl, growl.max() - 40)
    hz, depth = np.zeros(n), np.zeros(n)
    for every, size, slow, fast in ((1, 104, 3.8, 20), (2, 110, 1.8, 8)):       # half a second for the quick ones: notes are short
        rate = RATE / every
        lags = np.arange(int(rate / fast), int(rate / slow) + 1)
        tilt = np.linspace(-1, 1, size, dtype=np.float32)
        for v, unit in ((growl, 12.0), (bright, 1.5)):
            v = v[:len(v) // every * every].reshape(-1, every).mean(1).astype(np.float32) / unit
            at = np.minimum((np.arange(n) / FPS * rate).astype(int), len(v))
            w = np.lib.stride_tricks.sliding_window_view(np.pad(v, (size // 2, size), "edge"), size)
            for i in range(0, n, BATCH):
                q = w[at[i:i + BATCH]]
                q = q - q.mean(1, keepdims=True)
                q -= (q @ tilt / (tilt @ tilt))[:, None] * tilt
                same = np.fft.irfft(np.abs(np.fft.rfft(q, 2 * size)) ** 2)[:, :lags[-1] + 2]
                same = same / np.maximum(same[:, :1], 1e-9) * size / (size - np.arange(same.shape[1]))
                s = same[:, lags]
                s = np.where((s >= same[:, lags - 1]) & (s >= same[:, lags + 1]), np.minimum(s, 1), 0)
                top = s.max(1)
                j = (s >= 0.75 * top[:, None]).argmax(1)
                got = np.clip(top, 0, 1) ** 2 * np.clip(2 * np.sqrt(2) * q.std(1), 0, 1)
                better = got > 1.15 * depth[i:i + BATCH]         # twice the period fits as well: the quick one stays
                hz[i:i + BATCH] = np.where(better, rate / lags[j], hz[i:i + BATCH])
                depth[i:i + BATCH] = np.where(better, got, depth[i:i + BATCH])
    return hz, depth


class Notes:
    """What is measured so far; can be written at any time, so that nothing is lost when a later step fails."""

    def __init__(self, x, about):
        x = np.asarray(x, np.float32)
        self.gain, self.one = loudness(x), x.ndim == 1
        self.about = about | {"seconds": len(x) / SR, "version": VERSION, "channels": x.ndim, "stems": []}
        self.out = measure(x) | {f"mix.{k}": v for k, v in shape(x * self.gain, picture=False).items()}

    def stem(self, name, y):
        y = y.mean(1) if self.one and y.ndim == 2 else y
        got = shape(y * self.gain, SINGS.get(name), name not in PARTS)        # of the drums one by one: their curves say it all
        self.out |= {f"{name}.{k}": v for k, v in got.items()}
        if name == "drums":                             # a second opinion on what the drums are
            mono = y if y.ndim == 1 else y.mean(1)
            self.out["drums.hits"] = drum_hits(mono * loudness(mono) if np.abs(mono).max(initial=0) * self.gain > 0.05 else mono)
        self.about["stems"].append(name)

    def write(self, path):
        with open(f"{path}.part", "wb") as f:           # whole or not at all
            np.savez_compressed(f, about=np.array(json.dumps(self.about, ensure_ascii=False)), **self.out)
        os.replace(f"{path}.part", path)


def save(path, x, about: dict, stems=None) -> None:
    n = Notes(x, about)
    for name, y in (stems or {}).items():
        n.stem(name, y)
    n.write(path)


def load(path) -> dict:
    with np.load(path) as z:
        flat = {k: z[k] for k in z.files}
    d = {k: v for k, v in flat.items() if "." not in k}
    d["about"] = {"version": 1, "stems": []} | json.loads(str(d["about"]))
    for k in ("fine", "kick", "notes"):
        d[k] = d[k].astype(np.float32) * 0.4 + FLOOR
    d["stem"] = {}
    for k, v in flat.items():
        name, _, what = k.partition(".")
        if what:
            v = v.astype(np.float32)
            if what == "hits":
                d["stem"].setdefault(name, {})[what] = v
                continue
            d["stem"].setdefault(name, {})[what] = v * 0.4 + FLOOR if what in ("fine", "notes") else (v - UNITS[what][1]) * UNITS[what][0]
    return d
