"""Synthesises the demo track, so there is always something legal to share.

    python -m visualizer.demo_song out.wav [bass]     also writes out.sections.json

A house track, or with "bass" a half-time bass track at 140.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

SR, BPM = 44100, 124
BEAT = 60 / BPM
rng = np.random.default_rng(4)
SECTIONS = [("Intro", 8), ("Groove", 8), ("Breakdown", 6), ("Build", 6),
            ("Drop", 16), ("Outro", 4)]                       # bars
CHORDS = [(45, 52, 57, 60, 64), (41, 48, 57, 60, 65),
          (48, 52, 55, 60, 67), (43, 50, 55, 59, 62)]         # Am F C G


def hz(n: float) -> float:
    return 440 * 2 ** ((n - 69) / 12)


def smooth(x: np.ndarray, cutoff) -> np.ndarray:
    """One-pole low-pass with a cutoff that may move, run in small blocks."""
    from scipy.signal import lfilter
    cutoff = np.broadcast_to(cutoff, x.shape)
    y, z = np.empty_like(x), 0.0
    for i in range(0, len(x), 256):
        a = np.exp(-2 * np.pi * cutoff[i] / SR)
        y[i:i + 256], s = lfilter([1 - a], [1, -a], x[i:i + 256], zi=[z])
        z = s[0]
    return y


def saw(f: float, n: int, phase: float = 0.0) -> np.ndarray:
    return 2 * ((np.arange(n) * f / SR + phase) % 1) - 1


def kick() -> np.ndarray:
    t = np.arange(int(.32 * SR)) / SR
    return (np.sin(2 * np.pi * (47 * t + 5.2 * (1 - np.exp(-t * 34)))) * np.exp(-t * 9)
            + .25 * rng.standard_normal(t.size) * np.exp(-t * 400))


def clap() -> np.ndarray:
    t = np.arange(int(.22 * SR)) / SR
    n = np.diff(rng.standard_normal(t.size + 1))
    return .5 * n * (np.exp(-t * 26) + .6 * np.exp(-np.abs(t - .012) * 500))


def hat(decay: float) -> np.ndarray:
    t = np.arange(int(.2 * SR)) / SR
    return .35 * np.diff(rng.standard_normal(t.size + 2), 2) * np.exp(-t * decay)


def build() -> tuple[np.ndarray, list]:
    bars = sum(b for _, b in SECTIONS)
    n = int(bars * 4 * BEAT * SR) + SR
    drums, bass, pad, lead, fx = (np.zeros(n) for _ in range(5))
    duck = np.ones(n)

    def put(buf, x, beat, gain=1.0):
        i = int(beat * BEAT * SR)
        m = min(len(x), n - i)
        if m > 0:
            buf[i:i + m] += gain * x[:m]

    K, C, H, O = kick(), clap(), hat(60), hat(18)
    dip = 1 - .85 * np.exp(-np.arange(int(BEAT * SR)) / SR * 9)
    marks, bar = [], 0
    for name, length in SECTIONS:
        marks.append([round(bar * 4 * BEAT, 2), name])
        for b in range(bar, bar + length):
            k, last = b - bar, b == bar + length - 1
            chord = CHORDS[(b // 2) % 4]
            full = name in ("Groove", "Drop")
            if name in ("Intro", "Groove", "Drop", "Outro"):
                for q in range(4):
                    if last and q == 3 and name != "Drop":
                        continue
                    put(drums, K, b * 4 + q)
                    i = int((b * 4 + q) * BEAT * SR)
                    duck[i:i + dip.size] = np.minimum(duck[i:i + dip.size], dip)
                    if full or (name == "Intro" and k >= 4):
                        put(drums, O, b * 4 + q + .5, .8)
                if full:
                    put(drums, C, b * 4 + 1, .9)
                    put(drums, C, b * 4 + 3, .9)
                    for s in range(16):
                        put(drums, H, b * 4 + s / 4, .35 + .25 * (s % 4 == 2))
                    ln = int(BEAT * .23 * SR)
                    env = np.exp(-np.arange(ln) / SR * 7)
                    for s in (2, 3, 6, 7, 10, 11, 14, 15) if name == "Drop" else (2, 6, 10, 14):
                        f = hz(chord[0] - 12 + (12 if s in (7, 15) else 0))
                        w = saw(f, ln) + saw(f * 1.006, ln) + np.sign(saw(f / 2, ln))
                        put(bass, smooth(w, 900 if name == "Drop" else 420) * env, b * 4 + s / 4, .5)
            if name == "Build":                       # roll: 1/4, 1/8, then 1/16
                div = 1 if k < 2 else 2 if k < 4 else 4
                for s in range(4 * div):
                    if last and s >= 3 * div:         # one beat of silence
                        break
                    put(drums, C, b * 4 + s / div, .35 + .6 * (k + s / (4 * div)) / length)
            if name != "Outro" or k < 2:
                ln = int(4 * BEAT * SR)
                w = sum(saw(hz(c) * d, ln, rng.random())
                        for c in chord[1:] for d in (.996, 1, 1.005))
                cut = {"Intro": 500, "Groove": 1100, "Breakdown": 900 + 260 * k,
                       "Build": 1500 + 900 * k, "Drop": 5200, "Outro": 500}[name]
                level = {"Intro": .5, "Groove": .6, "Breakdown": 1, "Build": 1,
                         "Drop": 1.15, "Outro": .5}[name]
                if last and name == "Build":
                    w[int(3 * BEAT * SR):] = 0
                put(pad, smooth(w, cut), b * 4, .05 * level)
            if name in ("Breakdown", "Drop"):
                for s, step in enumerate((0, 1.5, 3, 4.5, 6, 7) if b % 2 == 0 else (0, 1.5, 3, 5, 6.5)):
                    ln = int(BEAT * .7 * SR)
                    f = hz(chord[(s * 2 + b) % 4 + 1] + 12)
                    w = (saw(f, ln) + saw(f * 1.008, ln)) * np.exp(-np.arange(ln) / SR * 6)
                    put(lead, smooth(w, 4500 if name == "Drop" else 1800), b * 4 + step / 2,
                        .16 if name == "Drop" else .1)
        if name == "Build":
            ln = int((length * 4 - 1) * BEAT * SR)
            ramp = np.linspace(0, 1, ln)
            noise = rng.standard_normal(ln)
            put(fx, (noise - smooth(noise, 400 + 5000 * ramp)) * ramp ** 2, bar * 4, .16)
        if name == "Drop":
            t = np.arange(int(3 * SR)) / SR
            put(fx, rng.standard_normal(t.size) * np.exp(-t * 1.6), bar * 4, .22)
        bar += length
    mix = .85 * drums + .75 * bass * duck + pad * (.25 + .75 * duck) + lead * (.4 + .6 * duck) + fx
    echo = int(.75 * BEAT * SR)
    mix[echo:] += .28 * lead[:-echo]
    mix = np.tanh(1.15 * mix)
    fade = int(1.5 * SR)
    mix[-fade:] *= np.linspace(1, 0, fade)
    return .92 * mix / np.abs(mix).max(), marks


def build_bass() -> tuple[np.ndarray, list]:
    beat = 60 / 140
    parts = [("Intro", 4), ("Groove", 8), ("Breakdown", 4), ("Build", 8), ("Drop", 16), ("Outro", 2)]
    n = int(sum(b for _, b in parts) * 4 * beat * SR) + SR
    drums, bass, pad, fx = (np.zeros(n) for _ in range(4))
    duck = np.ones(n)

    def put(buf, x, at, gain=1.0):
        i = int(at * beat * SR)
        m = min(len(x), n - i)
        if m > 0:
            buf[i:i + m] += gain * x[:m]

    K, C, H = kick(), clap(), hat(55)
    snare = np.zeros(int(.3 * SR))
    snare[:C.size] += 1.3 * C
    t = np.arange(snare.size) / SR
    snare += .8 * np.sin(2 * np.pi * 190 * t) * np.exp(-t * 22)
    dip = 1 - .9 * np.exp(-np.arange(int(beat * SR)) / SR * 10)

    def growl(root, beats, rate, bright):
        """One bass note whose filter opens `rate` times a beat."""
        ln = int(beats * beat * SR * .96)
        q = np.arange(ln) / SR
        wob = .5 - .5 * np.cos(2 * np.pi * rate * q / beat)
        w = saw(hz(root), ln) + saw(hz(root) * 1.008, ln) + .8 * np.sign(saw(hz(root) * 2.003, ln))
        w = smooth(smooth(np.tanh(1.5 * w), 120 + bright * wob ** 2), 200 + 1.5 * bright * wob)
        edge = np.minimum(1, np.minimum(np.arange(ln), np.arange(ln)[::-1]) / (.004 * SR))
        return (w * .8 + np.sin(2 * np.pi * hz(root - 12) * q)) * edge

    talk = [[(0, 1.5, 2), (1.5, .5, 4), (2.5, 1.5, 3)], [(0, 1, 4), (1, 1, 2), (2.5, .5, 1), (3, 1, 6)],
            [(0, .75, 2), (.75, .75, 2), (1.5, .5, 4), (2.5, .75, 3), (3.25, .75, 3)], [(0, 2, 1), (2.5, .5, 4), (3, .5, 4), (3.5, .5, 8)]]
    marks, bar = [], 0
    for name, length in parts:
        marks.append([round(bar * 4 * beat, 2), name])
        for b in range(bar, bar + length):
            k, last, root = b - bar, b == bar + length - 1, (29, 29, 32, 27)[(b // 2) % 4]
            if name in ("Groove", "Drop", "Outro"):
                hits = [(0, K), (2, snare)] + ([(1.5, K)] if b % 2 else []) + ([(3.5, K)] if name == "Drop" and b % 4 == 3 else [])
                for q, x in hits:
                    put(drums, x, b * 4 + q)
                    i = int((b * 4 + q) * beat * SR)
                    m = min(dip.size, n - i)
                    duck[i:i + m] = np.minimum(duck[i:i + m], dip[:m])
                for e in range(16 if name == "Drop" else 8):
                    put(drums, H, b * 4 + e / (4 if name == "Drop" else 2), .5 if e % 4 == 2 else .28)
            if name == "Groove":
                put(bass, growl(root, 3.5, .5, 350), b * 4, .5)
            if name == "Drop":
                for at, beats, rate in talk[(b % 4 + (k // 8) * 2) % 4]:
                    put(bass, growl(root + (12 if rate >= 6 else 0), beats, rate, 3800), b * 4 + at, .75)
            if name == "Build":
                div = (1, 1, 1, 1, 2, 2, 4, 4)[k]
                for e in range(4 * div):
                    if last and e >= 3 * div:                     # one beat of silence
                        break
                    put(drums, snare, b * 4 + e / div, .3 + .6 * (k + e / (4 * div)) / length)
            if name in ("Intro", "Groove", "Breakdown", "Build"):
                ln = int(4 * beat * SR)
                w = sum(saw(hz(root + 24 + c) * d, ln, rng.random()) for c in (0, 7, 12, 15) for d in (.996, 1.004))
                if last and name == "Build":
                    w[int(3 * beat * SR):] = 0
                put(pad, smooth(w, {"Intro": 600, "Groove": 900, "Breakdown": 1500, "Build": 1500 + 700 * k}[name]), b * 4, .06)
        if name == "Build":
            ln = int((length * 4 - 1) * beat * SR)
            ramp = np.linspace(0, 1, ln)
            noise = rng.standard_normal(ln)
            put(fx, (noise - smooth(noise, 400 + 5000 * ramp)) * ramp ** 2, bar * 4, .16)
        if name == "Drop":
            q = np.arange(3 * SR) / SR
            put(fx, rng.standard_normal(q.size) * np.exp(-q * 1.6), bar * 4, .25)
        bar += length
    mix = np.tanh(1.2 * (.95 * drums + .6 * bass * (.3 + .7 * duck) + pad * duck + fx))
    fade = int(1.2 * SR)
    mix[-fade:] *= np.linspace(1, 0, fade)
    return .92 * mix / np.abs(mix).max(), marks


if __name__ == "__main__":
    import soundfile as sf
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "demo.wav")
    audio, marks = build_bass() if "bass" in sys.argv[2:] else build()
    sf.write(out, audio, SR, subtype="PCM_16")
    out.with_suffix(".sections.json").write_text(json.dumps(marks))
    print(f"{out}: {len(audio) / SR:.0f} s, {marks}")
