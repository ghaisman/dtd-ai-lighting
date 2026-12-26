"""A stand-in soundtrack: the measured notes of a song played by simple synthetic instruments.
Good enough to see whether lights sit on the music; the real recordings can't be shared."""
import numpy as np

from .tune import Tune

SR = 44100


def _tone(f, n, decay, wave="sine"):
    t = np.arange(n) / SR
    x = np.sin(2 * np.pi * f * t) if wave == "sine" else 2 * ((f * t) % 1) - 1
    return x * np.exp(-t / decay) * np.minimum(1, t / 0.002)


def sound(tune: Tune) -> np.ndarray:
    rng, n = np.random.default_rng(0), int((tune.seconds + 0.5) * SR)
    y = np.zeros(n + SR)
    t = np.arange(int(0.3 * SR)) / SR
    kick = (np.sin(2 * np.pi * (48 * t + 5 * (1 - np.exp(-t * 34)))) + 0.2 * rng.standard_normal(t.size) * np.exp(-t * 400)) * np.exp(-t * 9)
    noise = np.diff(rng.standard_normal(t.size + 1))
    snare = 0.6 * noise * np.exp(-t * 20) + 0.6 * np.sin(2 * np.pi * 190 * t) * np.exp(-t * 24)
    scale = [0, 3, 5, 7, 10, 12]
    for lane, gain in (("kick", 0.9), ("snare", 0.6), ("wub", 0.45), ("vocal", 0.16), ("lead", 0.14)):
        times, level = tune.lanes[lane]
        for k, (a, v) in enumerate(zip(times, level)):
            long = min(0.5, (times[k + 1] - a) if k + 1 < len(times) else 0.5)
            m = int(max(0.06, long) * SR)
            note = scale[(k * 5 + int(a)) % 6]
            x = (kick if lane == "kick" else snare if lane == "snare" else
                 _tone(41 * 2 ** (scale[k % 3] / 12), m, 0.25) + 0.5 * _tone(82 * 2 ** (scale[k % 3] / 12), m, 0.12, "saw") if lane == "wub" else
                 _tone(330 * 2 ** (note / 12), m, 0.2) if lane == "vocal" else _tone(440 * 2 ** (note / 12), m, 0.12, "saw"))
            i = max(0, int(a * SR))
            y[i:i + len(x)] += gain * (0.3 + 0.7 * v) * x
    return (0.9 * np.tanh(y[:n])).astype(np.float32)
