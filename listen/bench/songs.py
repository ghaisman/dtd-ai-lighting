"""Scores song tracking on made-up DJ situations with a known answer.

    python -m listen.bench.songs CORPUS [--engine new|old|module:Class]
           [--only cut,seek] [--per N] [--split dev|holdout] [--jobs 2] [--each]
           [--named]

"straight" and its variants play every song from start to end and count what a show
would suffer from: jumps to another place, dropouts, wrong seconds.
--named gives the library real "Artist - Title.wav" file names, so that player news can
be matched; the corpus itself has none.

CORPUS holds db.npz (fingerprints of the library), queries/*.flac (44.1 kHz, full
length) and songs.json: {file stem: {key, split, title, artist, duration}} where
key "" means the song is NOT in the library.
"""
from __future__ import annotations

import argparse
import importlib
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from ..types import HOP, SR, PlayerInfo, Song


class Old:
    """The current SongLock, fed as soundserver.SongLockThread feeds it."""

    def __init__(self, db):
        import soxr
        from songbrain.match import DB
        from songbrain.songlock import SongLock
        self.db = DB(str(db))
        self.sl = SongLock(self.db)
        self.rs, self.buf, self.n = soxr.ResampleStream(SR, 8000, 1, dtype="float32"), [], 0
        self.song = Song()

    def player(self, info):
        pass

    def push(self, x, t):
        self.buf.append(self.rs.resample_chunk(x))
        self.n += len(x)
        if self.n < 0.25 * SR:
            return
        self.sl.push(np.concatenate(self.buf), t)
        self.buf, self.n = [], 0
        r = self.sl.tick()
        on = r["sid"] is not None and r["state"] in ("LOCKED", "HOLDING", "DRIFTING")
        self.song = Song("locked" if r["state"] == "LOCKED" else "holding", self.db.song_keys[r["sid"]],
                         position=r["pos"], rate=r["scale"], confidence=r["conf"], t=t) if on else Song(t=t)


def engine(name, db):
    if name == "old":
        return Old(db)
    if name == "new":
        name = "listen.song:SongTracker"
    mod, cls = name.split(":")
    return getattr(importlib.import_module(mod), cls)(db)


SURE = 0.5          # confidence above which the show starts what was made for the song


# ── situations ────────────────────────────────────────────────────────
# Each returns (audio, truth, players). truth: [t0, t1, key, position at t0, rate];
# key None = don't care (a blend), "" = nothing known is playing.
def _seg(x, a, s):
    return x[int(a * SR):int((a + s) * SR)]


def _speed(x, r):
    import soxr
    return soxr.resample(x, SR * r, SR)


def _lowpass(x, hz):
    from scipy.signal import butter, sosfilt
    return sosfilt(butter(6, hz, fs=SR, output="sos"), x).astype(np.float32)


def _player(meta, t, pos, playing=True, app="Spotify"):
    return PlayerInfo(meta["title"], meta["artist"], meta["duration"], pos, playing, app, t)


def cold(rng, a, b):
    s = rng.uniform(0.1, 0.6) * a["len"]
    return _seg(a["x"], s, 25), [(0, 25, a["key"], s, 1.0)], []


def pitched(rng, a, b):
    s, r = rng.uniform(0.1, 0.6) * a["len"], float(rng.choice([0.94, 0.97, 1.03, 1.06]))
    x = _speed(_seg(a["x"], s, 26 * r), r)[:25 * SR]
    return x, [(0, 25, a["key"], s, r)], []


def noisy(rng, a, b):
    s = rng.uniform(0.1, 0.6) * a["len"]
    x = _seg(a["x"], s, 25)
    n = np.cumsum(rng.standard_normal(len(x) + 1)).astype(np.float32)
    n = np.diff(_lowpass(n - n.mean(), 3000)) + 0.3 * rng.standard_normal(len(x))
    n *= x.std() * 0.5 / n.std()                                  # crowd at 6 dB below the music
    return (np.tanh(2 * x) * 0.4 + n * 0.4).astype(np.float32), [(0, 25, a["key"], s, 1.0)], []


def cut(rng, a, b):
    s, u = rng.uniform(0.1, 0.5) * a["len"], rng.uniform(0, 0.4) * b["len"]
    return (np.concatenate([_seg(a["x"], s, 25), _seg(b["x"], u, 25)]),
            [(0, 25, a["key"], s, 1.0), (25, 50, b["key"], u, 1.0)], [])


def blend(rng, a, b):
    s, u = rng.uniform(0.1, 0.4) * a["len"], rng.uniform(0, 0.3) * b["len"]
    x, y = _seg(a["x"], s, 37).copy(), _seg(b["x"], u, 37)
    f = np.sqrt(np.linspace(0, 1, 12 * SR, dtype=np.float32))
    x[25 * SR:] = x[25 * SR:] * f[::-1][:len(x) - 25 * SR]
    out = np.zeros(62 * SR, np.float32)
    out[:len(x)] += x
    out[25 * SR:37 * SR] += y[:12 * SR] * f
    out[37 * SR:25 * SR + len(y)] += y[12 * SR:]
    return out, [(0, 25, a["key"], s, 1.0), (25, 37, None, 0, 1.0), (37, 62, b["key"], u + 12, 1.0)], []


def seek(rng, a, b):
    s = 0.1 * a["len"]
    u = s + 25 + rng.uniform(20, 60)
    return (np.concatenate([_seg(a["x"], s, 25), _seg(a["x"], u, 25)]),
            [(0, 25, a["key"], s, 1.0), (25, 50, a["key"], u, 1.0)], [])


def sweep(rng, a, b):
    s = rng.uniform(0.1, 0.4) * a["len"]
    x = _seg(a["x"], s, 45).copy()
    x[15 * SR:30 * SR] = _lowpass(x[15 * SR:30 * SR], 250)
    return x, [(0, 45, a["key"], s, 1.0)], []


def pause(rng, a, b):
    s = rng.uniform(0.1, 0.4) * a["len"]
    return (np.concatenate([_seg(a["x"], s, 20), np.zeros(8 * SR, np.float32), _seg(a["x"], s + 20, 20)]),
            [(0, 20, a["key"], s, 1.0), (20, 28, "", 0, 1.0), (28, 48, a["key"], s + 20, 1.0)], [])


def to_unknown(rng, a, b, unknown=None):
    s, u = rng.uniform(0.1, 0.4) * a["len"], rng.uniform(0.1, 0.4) * unknown["len"]
    return (np.concatenate([_seg(a["x"], s, 25), _seg(unknown["x"], u, 35)]),
            [(0, 25, a["key"], s, 1.0), (25, 60, "", 0, 1.0)], [])


def unknown(rng, a, b, unknown=None):
    u = rng.uniform(0.05, 0.4) * unknown["len"]
    return _seg(unknown["x"], u, 60), [(0, 60, "", 0, 1.0)], []


def player_cut(rng, a, b):
    """Spotify: skipping tracks. The player's news arrives late and its position is rough."""
    x, truth, _ = cut(rng, a, b)
    say = lambda m, tr, d: _player(m, tr[0] + d, tr[3] + d + rng.normal(0, 0.25))  # noqa: E731
    d1, d2 = rng.uniform(0.2, 1.2, 2)
    return x, truth, [say(a, truth[0], d1), say(b, truth[1], d2), say(b, truth[1], d2 + 5)]


def player_wrong(rng, a, b):
    """The player says one thing, the room hears another (paused app, other device)."""
    x, truth, _ = cold(rng, a, b)
    return x, truth, [_player(b, 0.5, 40.0)]


def straight(rng, a, b):
    """A whole song, and nothing else happens."""
    return a["x"], [(0, a["len"], a["key"], 0.0, 1.0)], []


def straight_other(rng, a, b):
    """The same from a mixer while a browser on the PC plays something else."""
    x, truth, _ = straight(rng, a, b)
    return x, truth, [PlayerInfo("Some Video", "Chan", 600.0, t, True, "chrome", t) for t in np.arange(0.5, a["len"], 5.0)]


def straight_player(rng, a, b):
    """The same from Spotify."""
    x, truth, _ = straight(rng, a, b)
    return x, truth, [_player(a, t, t) for t in np.arange(0.5, a["len"], 5.0)]


STRAIGHT = [straight, straight_other, straight_player]
SITUATIONS = [cold, pitched, noisy, cut, blend, seek, sweep, pause, to_unknown, unknown, player_cut, player_wrong]


def run(eng, x, players):
    n, rows, cpu, players = len(x) // HOP, [], 0.0, sorted(players, key=lambda p: p.t)
    for i in range(n):
        t = (i + 1) * HOP / SR
        while players and players[0].t <= t:
            eng.player(players.pop(0))
        c = time.process_time()
        eng.push(x[i * HOP:(i + 1) * HOP], t)
        cpu += time.process_time() - c
        if i % 8 == 0:
            s = eng.song
            rows.append((t, s.key, s.at(t), s.rate, s.confidence))
    return rows, cpu / (n * HOP / SR)


def judge(rows, truth):
    """Per stretch of truth: seconds until right, seconds wrong, position error."""
    out = []
    for t0, t1, key, pos, rate in truth:
        if key is None:
            continue
        rs = [r for r in rows if t0 < r[0] <= t1]
        dt = 8 * HOP / SR
        if key == "":                          # right = says nothing
            ok = [not r[1] for r in rs]
        else:
            err = [r[2] - (pos + rate * (r[0] - t0)) if r[1] == key else 99 for r in rs]
            ok = [abs(e) < 0.12 for e in err]  # a quarter beat at 125 BPM
        first = next((i for i in range(len(ok)) if all(ok[i:i + 8])), None)
        sure = [o and (key == "" or r[4] > SURE) for o, r in zip(ok, rs)]
        start = next((i for i in range(len(ok)) if all(sure[i:i + 8])), None)
        wrong = [r[4] for o, r in zip(ok, rs) if not o and r[1]]
        out.append({"known": bool(key), "switch": t0 > 0, "after": None if first is None else rs[first][0] - t0,
                    "sure_after": None if start is None else rs[start][0] - t0,
                    "wrong_s": len(wrong) * dt, "sure_wrong_s": sum(c > SURE for c in wrong) * dt, "held": float(np.mean(ok[first:])) if first is not None else 0.0,
                    "err_ms": float(np.median(np.abs([e for e, o in zip(err, ok) if o])) * 1000) if key and any(ok) else None})
    return out


def judge_straight(rows, truth):
    """After the first 5 s: jumps to a wrong place, dropouts, seconds wrong and silent, and
    what the confidence was when right and when wrong."""
    t0, t1, key, pos, rate = truth[0]
    right, last, jumps, drops, wrong, silent, sure = None, None, 0, 0, 0.0, 0.0, []
    for (t, k, p, _, conf), (t2, *_) in zip(rows, rows[1:]):
        now = "" if not k else "right" if k == key and abs(p - pos - rate * t) < 0.12 else round(p - rate * t, 1)
        if right is None and now == "right":
            right = t
        if now != "":
            sure.append((conf, now == "right"))
        if 5 < t < t1 - 6:
            jumps += now not in ("", "right") and now != last
            drops += now == "" and last not in ("", None)
            wrong += (now not in ("", "right")) * (t2 - t)
            silent += (now == "") * (t2 - t)
        last = now
    return {"right": right, "jumps": jumps, "drops": drops, "wrong_s": wrong, "silent_s": silent, "len": t1, "sure": sure}


def named(db):
    """db.npz again, beside the first, with "Artist - Title.wav" for the songs we know."""
    path = Path(db).with_name("db_named.npz")
    if not path.exists():
        songs = json.loads(Path(db).with_name("songs.json").read_text())
        name = {s["key"]: f"{s['artist']} - {s['title']}.wav" for s in songs.values() if s["key"]}
        z = dict(np.load(db, allow_pickle=False))
        z["files"] = np.array([name.get(str(k), str(f)) for k, f in zip(z["song_keys"], z["files"])])
        np.savez(path, **z)
    return path


def _job(job):
    corpus, db, eng, sit, na, nb, nu, seed = job
    import soundfile as sf
    songs = json.loads((Path(corpus) / "songs.json").read_text())

    def load(n):
        x, sr = sf.read(Path(corpus) / "queries" / f"{n}.flac", dtype="float32")
        assert sr == SR
        return {**songs[n], "x": x, "len": len(x) / SR}

    rng, fn = np.random.default_rng(seed), globals()[sit]
    kw = {"unknown": load(nu)} if sit in ("to_unknown", "unknown") else {}
    x, truth, players = fn(rng, load(na), load(nb), **kw)
    rows, cpu = run(engine(eng, db), np.ascontiguousarray(x, np.float32), players)
    return sit, (na, nb, nu), judge_straight(rows, truth) if fn in STRAIGHT else judge(rows, truth), cpu


def _show_straight(sit, mine, each):
    js = [r[2] for r in mine]
    hours, total = sum(j["len"] for j in js) / 3600, lambda k: sum(j[k] for j in js)
    if each:
        for r in mine:
            j = r[2]
            if j["jumps"] or j["drops"] or j["right"] is None or j["right"] > 3:
                print("  ", r[1][0], {k: round(float(v), 1) if v is not None else v for k, v in j.items() if k != "sure"})
    first = [99 if j["right"] is None else j["right"] for j in js]
    print(f"{sit:15s} {hours:.2f} h | per hour: false jumps {total('jumps') / hours:5.1f}  dropouts {total('drops') / hours:5.1f}  "
          f"wrong {total('wrong_s') / hours:6.1f} s  silent {total('silent_s') / hours:5.1f} s | songs with a jump "
          f"{sum(j['jumps'] > 0 for j in js)} of {len(js)} | first right: median {np.median(first):.1f} s  p90 "
          f"{np.percentile(first, 90):.1f} s | cpu {np.mean([r[3] for r in mine]):.0%}")
    c = np.array(sum((j["sure"] for j in js), []), float).reshape(-1, 2)
    parts = [(lo, c[(c[:, 0] >= lo) & (c[:, 0] < hi), 1]) for lo, hi in ((0, SURE), (SURE, 0.8), (0.8, 1.01))]
    print(" " * 16 + "right when confidence is " + ", ".join(
        f"from {lo}: {ok.mean():.1%} (of {len(ok) * 8 * HOP / SR:.0f} s)" for lo, ok in parts if len(ok)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("corpus")
    ap.add_argument("--engine", default="new")
    ap.add_argument("--only", default="")
    ap.add_argument("--per", type=int, default=10)
    ap.add_argument("--split", default="dev")
    ap.add_argument("--jobs", type=int, default=2)
    ap.add_argument("--each", action="store_true")
    ap.add_argument("--named", action="store_true")
    a = ap.parse_args()
    songs = json.loads((Path(a.corpus) / "songs.json").read_text())
    known = [n for n, s in sorted(songs.items()) if s["key"] and s["split"] == a.split]
    unk = [n for n, s in sorted(songs.items()) if not s["key"] and s["split"] == a.split]
    names = [f.__name__ for f in SITUATIONS + STRAIGHT if not a.only or f.__name__ in a.only.split(",")]
    db = Path(a.corpus) / "db.npz"
    db = named(db) if a.named else db
    whole = [f.__name__ for f in STRAIGHT]
    jobs = [(a.corpus, db, a.engine, s, known[i % len(known)], known[(i * 7 + 3) % len(known)] if known[(i * 7 + 3) % len(known)] != known[i % len(known)] else known[(i + 1) % len(known)],
             unk[i % len(unk)], 1000 * k + i) for k, s in enumerate(names)
            for i in range(len(known) if s in whole else a.per)]
    with ProcessPoolExecutor(a.jobs) as ex:
        rs = list(ex.map(_job, jobs))
    for s in names:
        mine = [r for r in rs if r[0] == s]
        if s in whole:
            _show_straight(s, mine, a.each)
            continue
        if a.each:
            for r in mine:
                print("  ", r[1], [{k: round(v, 2) if isinstance(v, float) else v for k, v in j.items()} for j in r[2]])
        segs = [j for r in mine for j in r[2] if j["switch"] or len(r[2]) == 1]      # the part the situation is about
        t = np.array([j["after"] if j["after"] is not None else 99 for j in segs])
        u = [99 if j["sure_after"] is None else j["sure_after"] for j in segs]
        e = [j["err_ms"] for j in segs if j["err_ms"] is not None]
        print(f"{s:13s} right after: median {np.median(t):5.1f} s  p90 {np.percentile(t, 90):5.1f} s  never {np.mean(t == 99):4.0%} | "
              f"and sure: {np.median(u):4.1f} s, {np.percentile(u, 90):4.1f} s | "
              f"wrong {np.mean([sum(j['wrong_s'] for j in r[2]) for r in mine]):4.1f} s per run, "
              f"when sure {np.mean([sum(j['sure_wrong_s'] for j in r[2]) for r in mine]):4.1f} s | then right {np.mean([j['held'] for j in segs]):4.0%} | "
              f"position off {np.median(e) if e else float('nan'):3.0f} ms | cpu {np.mean([r[3] for r in mine]):4.0%}")


if __name__ == "__main__":
    sys.exit(main())
