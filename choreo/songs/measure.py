"""What there is to know about a recording, without the recording: drum hits, where the beats are,
how loud each part of the spectrum is and which notes sound. A premade show is made from this.

    save(path, sound, about)        44.1 kHz mono; writes a small zip
    load(path)                      -> dict of arrays, with "about"
"""
from __future__ import annotations

import json

import numpy as np

from listen.beat_net import STEP as FRAME
from listen.beat_net import Mel, Net
from listen.hits import KINDS, HitDetector
from listen.types import HOP, SR

FINE = 220                      # samples between two looks at the spectrum's loudness: 5 ms
EDGES = np.geomspace(28, 17000, 34)       # its 32 bands
NOTES = np.arange(24, 108)      # MIDI: C1 (33 Hz) to B7
FLOOR = -100.0                  # dB, stored as 0; every step is 0.4 dB
BATCH = 2048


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


def _power(x, size, hop, bank):
    win = np.hanning(size + 1)[:-1].astype(np.float32)
    win /= win.sum() / 2
    return np.concatenate([np.abs(np.fft.rfft(w * win).astype(np.complex64)) ** 2 @ bank.T for w in _windows(x, size, hop)])


def measure(x: np.ndarray) -> dict:
    x = np.asarray(x, np.float32)
    x = x * (0.9 / max(1e-4, float(np.quantile(np.abs(x[::7]), 0.9995))))
    # the spectrum: quick for everything above 200 Hz, longer looks for the bass
    high, low = _power(x, 1024, FINE, _bank(1024, EDGES)), _power(x, 4096, FINE, _bank(4096, EDGES))
    n = min(len(high), len(low))
    bass = EDGES[1:-1] < 200
    fine = np.where(bass, low[:n], high[:n])
    kick = _power(x, 1024, FINE, _bank(1024, np.array([0, 60, 150.])))[:n]       # the bass again, vaguer but quick
    notes = _power(x, 8192, FRAME, _bank(8192, 440 * 2 ** ((np.arange(23, 109) - 69) / 12)))
    mel, net, score = Mel(), Net(), []
    frames = []
    for i in range(0, len(x), FRAME):
        for m in mel.push(x[i:i + FRAME]):
            frames.append(m)
            score.append(net.step(m))
    ears, hits = HitDetector(), []
    for k in range(len(x) // HOP):
        hits += [(h.t, KINDS.index(h.kind), h.strength) for h in ears.push(x[k * HOP:k * HOP + HOP], (k + 1) * HOP / SR)]
    db = lambda p: _bytes(10 * np.log10(p + 1e-12))      # noqa: E731
    return {"fine": db(fine), "kick": db(kick), "notes": db(notes), "mel": np.clip(np.array(frames) * 25, 0, 255).astype(np.uint8),
            "beat": np.array(score, np.float32).reshape(-1, 2), "hits": np.array(hits, np.float32).reshape(-1, 3)}


def save(path, x, about: dict) -> None:
    with open(path, "wb") as f:
        np.savez_compressed(f, about=np.array(json.dumps(about | {"seconds": len(x) / SR})), **measure(x))


def load(path) -> dict:
    with np.load(path) as z:
        d = {k: z[k] for k in z.files}
    d["about"] = json.loads(str(d["about"]))
    for k in ("fine", "kick", "notes"):
        d[k] = d[k].astype(np.float32) * 0.4 + FLOOR
    return d
