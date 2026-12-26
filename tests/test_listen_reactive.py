"""Hits, levels and sections on made-up audio with known answers. Needs no music files.

    python tests/test_listen_reactive.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from listen.bench.mixes import synth                        # noqa: E402
from listen.hits import HitDetector                         # noqa: E402
from listen.levels import LevelMeter                        # noqa: E402
from listen.sections import SectionTracker                  # noqa: E402
from listen.types import HOP, SR, Grid                      # noqa: E402

BEAT = 60 / 128


def blocks(x):
    x = np.asarray(x, np.float32)
    for i in range(len(x) // HOP):
        yield x[i * HOP:(i + 1) * HOP], (i + 1) * HOP / SR


def beat(bars, kick=True, bass=True, drums=True, seed=1):
    """Kick on every beat, snare on 2 and 4 with a ghost note before 4, hats between, a bass line."""
    rng = np.random.default_rng(seed)
    n = int(bars * 4 * BEAT * SR)
    y, t = 0.003 * rng.standard_normal(n), np.arange(n) / SR
    y += 0.06 * np.sin(2 * np.pi * 440 * t) + 0.05 * np.sin(2 * np.pi * 554 * t)
    if bass:
        y += 0.12 * np.sin(2 * np.pi * 55 * t) * ((t / BEAT) % 1 > 0.3)
    k, s, h, hits = synth("kick", rng), synth("snare", rng), synth("hat", rng), []

    def put(kind, v, at, loud):
        a = int(at * BEAT * SR)
        y[a:a + len(v)] += (v * loud)[:max(0, n - a)]
        hits.append((at * BEAT, kind, loud))
    for b in range(bars * 4):
        if kick:
            put("kick", k, b, 0.6)
        if drums:
            put("hat", h, b + 0.5, 0.12)
            if b % 2:
                put("snare", s, b, 0.4)
            if b % 4 == 2:
                put("snare", s, b + 0.75, 0.07)
    return y, hits


def heard(x):
    d = HitDetector()
    return [(t, h) for b, t in blocks(x) for h in d.push(b, t)]


def test_hits_are_found_quickly_and_in_place():
    """Four different drum kits: one odd snare may be missed, not more."""
    delay = {"kick": [], "snare": [], "hat": []}
    for seed in range(1, 5):
        x, hits = beat(8, seed=seed)
        got = heard(x)
        for t, kind, loud in hits:
            if t > 4 and loud > 0.1:
                delay[kind].append(min((r - t for r, h in got if h.kind == kind and abs(h.t - t) < 0.02), default=1.0))
    for kind, share, late in (("kick", 0.9, 0.025), ("snare", 0.75, 0.025), ("hat", 0.9, 0.02)):
        d = np.array(delay[kind])
        assert np.mean(d < 1) >= share, (kind, np.mean(d < 1))
        assert np.median(d[d < 1]) <= late, (kind, np.median(d[d < 1]))


def test_ghost_notes_are_dim():
    x, hits = beat(8)
    snares = [h for _, h in heard(x) if h.kind == "snare" and h.t > 4]
    near = lambda t: [h.strength for h in snares if abs(h.t - t) < 0.03]  # noqa: E731
    loud = [v for t, k, a in hits if k == "snare" and a > 0.1 and t > 4 for v in near(t)]
    ghost = [v for t, k, a in hits if k == "snare" and a < 0.1 and t > 4 for v in near(t)]
    assert np.mean(loud) > 0.7, loud
    assert not ghost or np.mean(ghost) < 0.45, ghost


def test_hits_do_not_depend_on_volume():
    x, _ = beat(8)
    loud, quiet = heard(x), heard(x * 0.01)
    count = lambda got, k: sum(h.kind == k and t > 4 for t, h in got)  # noqa: E731
    for k in ("kick", "snare", "hat"):
        assert abs(count(loud, k) - count(quiet, k)) <= 2, k


def noise(seconds, hiss=-65, hum=-55):
    t = np.arange(int(seconds * SR)) / SR
    return 10 ** (hiss / 20) * np.random.default_rng(0).standard_normal(len(t)) + 10 ** (hum / 20) * 1.4 * np.sin(2 * np.pi * 50 * t)


def test_noise_is_silence():
    x, _ = beat(4)
    for lead in (np.zeros(0), x):
        m, hits = LevelMeter(), HitDetector()
        n = 0
        for b, t in blocks(np.concatenate([lead, noise(8)])):
            m.push(b, t)
            found = hits.push(b, t)
            if t > len(lead) / SR + 3:
                n += len(found)
                assert m.levels.silent and max(m.levels.bass, m.levels.mid, m.levels.high) == 0, t
        assert n == 0


def levels(x):
    m, out = LevelMeter(), []
    for b, t in blocks(x):
        m.push(b, t)
        out.append((m.levels.bass, m.levels.mid, m.levels.high))
    return np.array(out)


def test_levels_follow_a_volume_change():
    x, _ = beat(16)
    y, half = x.copy(), len(x) // 2
    y[half:] *= 0.03
    a, b = levels(x), levels(y)
    late = (half + 2 * SR) // HOP
    assert np.abs(a - b)[late:].mean() < 0.05


def test_heavy_bass_leaves_the_highs_alone():
    x, _ = beat(12)
    t = np.arange(len(x)) / SR
    plain, heavy = levels(x), levels(x + 0.8 * np.sin(2 * np.pi * 45 * t))
    s = 5 * SR // HOP
    assert plain[s:, 2].max() > 0.8 and np.abs(plain - heavy)[s:, 2].mean() < 0.05


def drops(x, grid=Grid()):
    s, out = SectionTracker(), []
    for b, t in blocks(x):
        s.push(b, t, grid)
        if s.section.drop_t >= 0 and (not out or s.section.drop_t != out[-1]):
            out.append(s.section.drop_t)
    return out, s.section


def test_a_drop_is_flagged_on_its_first_beat():
    full, away = beat(8)[0], beat(8, kick=False, bass=False, drums=False)[0]
    got, _ = drops(np.concatenate([full, away, full]))
    want = (len(full) + len(away)) / SR
    assert len(got) == 1 and -0.03 <= got[0] - want <= 0.05, (got, want)


def test_one_missing_bar_is_no_drop():
    full, away = beat(8)[0], beat(1, kick=False, bass=False)[0]
    assert drops(np.concatenate([full, away, full, away, full]))[0] == []


def test_pause_and_volume_are_no_drop():
    full = beat(8)[0]
    assert drops(np.concatenate([full, np.zeros(4 * SR), full]))[0] == []
    assert drops(np.concatenate([0.1 * full, full]))[0] == []


def test_a_drop_after_a_pause_is_still_found():
    full, away = beat(8)[0], beat(8, kick=False, bass=False, drums=False)[0]
    for gap in (np.zeros(5 * SR), noise(5, hiss=-60, hum=-90)):
        x = np.concatenate([full, gap, full, away, full])
        got, _ = drops(x)
        want = (len(x) - len(full)) / SR
        assert len(got) == 1 and -0.03 <= got[0] - want <= 0.05, (got, want)


def test_levels_are_normal_after_a_pause():
    x, _ = beat(16)
    half = len(x) // 2 // HOP * HOP
    for gap in (np.zeros(5 * SR // HOP * HOP), noise(5, hiss=-60, hum=-90)[:5 * SR // HOP * HOP]):
        a, b = levels(x), levels(np.concatenate([x[:half], gap, x[half:]]))
        a, b = a[(half + 2 * SR) // HOP:], b[(half + len(gap) + 2 * SR) // HOP:]
        assert np.abs(a[:3 * SR // HOP] - b[:3 * SR // HOP]).mean() < 0.05


def test_a_quieter_song_is_not_a_breakdown():
    full = beat(32)[0]
    s = SectionTracker()
    for b, t in blocks(np.concatenate([full[:len(full) // 2], full * 0.25])):
        s.push(b, t, Grid())
    assert s.section.kind == "steady"


def test_lost_audio_makes_no_hits():
    x, _ = beat(8)
    y = x.copy()
    gaps = np.arange(5.1, 14, 1.3)
    for t in gaps:
        y[int(t * SR):int((t + 0.12) * SR)] = 0
    known = [(h.t, h.kind) for _, h in heard(x)]
    new = [h for _, h in heard(y) if (np.abs(h.t - gaps - 0.12) < 0.08).any() and not any(k == h.kind and abs(t - h.t) < 0.05 for t, k in known)]
    assert not new, new


def test_strength_follows_a_volume_cut():
    x, _ = beat(12)
    y, half = x.copy(), len(x) // 2
    y[half:] *= 0.05
    late = lambda got: np.mean([h.strength for _, h in got if h.kind == "kick" and half / SR + 2 < h.t < half / SR + 6])  # noqa: E731
    assert abs(late(heard(x)) - late(heard(y))) < 0.15


def test_breakdown_is_shown():
    full, away = beat(8)[0], beat(6, kick=False, bass=False)[0]
    assert drops(np.concatenate([full, away]))[1].kind == "breakdown"


if __name__ == "__main__":
    for name, f in list(globals().items()):
        if name.startswith("test_"):
            f()
            print("ok", name)
