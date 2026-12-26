"""The new listening engine's connection to the show: timing, gaps, crashes, beats
and bars as the lights see them, and authored shows that follow the music.

    python tests/test_listen_show.py
"""
from __future__ import annotations

import sys
import time
from pathlib import Path
from types import SimpleNamespace

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import config as cfg                                              # noqa: E402
from effects.base import AudioState                               # noqa: E402
from listen.bridge import SURE, TRUST, Bridge, trust              # noqa: E402
from listen.service import Clock, Listener                                  # noqa: E402
from listen.types import HOP, SR, Grid, Hit, Levels, PlayerInfo, Section, Song      # noqa: E402
from listen.worker import Worker                                  # noqa: E402
from show import timecode as tc                                   # noqa: E402
from show.director import Director, SongLockView                  # noqa: E402

fails = 0
STEP = HOP / SR


def check(name: str, ok: bool, detail: str = "") -> None:
    global fails
    fails += not ok
    print(f"{'PASS' if ok else 'FAIL'}  {name}{'  ' + detail if detail and not ok else ''}")


# ── clock ─────────────────────────────────────────────────────────────
rng, c, err = np.random.default_rng(0), Clock(), []
for i in range(20000):                      # sound card 0.01 % fast, blocks up to 30 ms late
    true = 50.0 + (i + 1) * STEP * 1.0001
    c.block(true + rng.exponential(0.004) + (0.03 if i % 40 == 0 else 0))
    err.append(c.t + c.offset - true)
check("the clock ignores late blocks and follows a drifting sound card",
      max(map(abs, err[500:])) < 0.004, f"{max(map(abs, err[500:])) * 1000:.1f} ms")
check("a missing stream shows up as missing audio", abs(c.stopped(true + 0.5) - 0.45) < 0.01)


def night(events, tail=5.0):
    """Plays through a sound card into the analyzer's loop; events {second: (seconds lost, player paused?)}.
    Returns how far off the clock is (ms) after each, minus = lights early."""
    ears, now, off = Listener(), 100.0, []
    ears.push = lambda x, now: None
    def feed(playing):
        for _ in range(ears.silence_due(now, playing)):
            ears.clock.fill() if ears._fill else ears.clock.block(now)
            ears._fill = max(0, ears._fill - 1)
    for lost, paused in events:
        for _ in range(int(tail / STEP)):
            now += STEP
            ears.clock.block(now + rng.exponential(0.002))
            feed(True)
        off.append((ears.clock.t + ears.clock.offset - now) * 1000)
        end = now + lost
        while paused and now + 0.05 < end:
            now += 0.05
            feed(False)
        now = end
    return off


off = night([(0.12, False), (0.3, False), (0.3, False), (0.03, False), (0.13, True), (3.0, True), (30.3, True), (600, True), (0, False)])
check("the lights stay on time after glitches and pauses", max(map(abs, off)) < 16, str(np.round(off)))

# ── beats as the lights see them ──────────────────────────────────────


class Ears:                                  # a Listener that already knows everything
    beats_alive = True

    def __init__(self):
        self.g, self.found, self.levels, self.s = Grid(), [], Levels(0.2, 0.5, 0.9, 0.6, 0.5, False), Section()

    def push(self, x, now):
        return self.found

    def grid(self):
        return self.g

    def section(self):
        return self.s


ears = Ears()
b, quiet, raw = Bridge(ears, STEP), np.zeros(HOP, np.float32), np.r_[np.full(3, 100.0), np.full(13, 1.0)]
beats, bars, etas, idx = [], [], [], 0
for i in range(int(8 / STEP)):
    now = 1000.0 + i * STEP
    # the tracker's answer is up to half a second old and wobbles by 3 ms
    k = max(0, int((now - 0.3 - 1000.0) / 0.5))
    ears.g = Grid(1000.0 + 0.5 * k + rng.normal(0, 0.003), 0.5, k, k % 4, 4, 0.95, 0.9, "live")
    st = b.fill(AudioState(), quiet, now, raw, False)
    if st.is_beat:
        beats.append(now)
        bars.append(st.beat_in_bar)
    etas.append(now + st.next_beat_eta_s)
gaps = np.diff(beats)
check("one beat per beat, never doubled or skipped", len(beats) in (15, 16) and abs(gaps - 0.5).max() < 0.03, str(np.round(gaps, 3)))
check("the bar counts 0 1 2 3", all((y - x) % 4 == 1 for x, y in zip(bars, bars[1:])), str(bars))
check("the next beat is announced ahead of time", max(abs((e * 2 + 0.5) % 1 - 0.5) for e in etas[50:]) < 0.05)
check("bass does not flatten the other bands", st.fft_bands.min() > 200 or st.fft_bands[3:].min() > 25, str(st.fft_bands))
check("'sure' means trusted, 'unsure' means not", trust(SURE) >= TRUST > trust(SURE - 0.01) and trust(1.0) == 1.0)

ears.g, ears.found = Grid(), [Hit(now - 0.01, "snare", 0.7)]
st = b.fill(AudioState(), quiet, now, raw, False)
check("no beat known: hits still count, no made-up tempo", st.is_beat and st.is_snare and not st.is_kick and st.bpm == 0 and st.next_beat_eta_s < 0)
check("hit strength reaches the lights", st.snare_strength == 0.7 and st.snapshot().snare_strength == 0.7)

ears.found, ears.s = [], Section("drop", now, 0.0, now, 0.95)
a1 = b.fill(AudioState(), quiet, now, raw, False)
ears.s = Section("drop", now, 0.0, now + 2e-6, 0.95)            # the clock was corrected a little
a2 = b.fill(AudioState(), quiet, now + STEP, raw, False)
check("a drop fires once", a1.is_drop and not a2.is_drop and a2.last_drop_t == now)
check("and gets the full effect", a2.last_drop_conf == 0.0)

ears.levels = Levels()
check("silence is dark", b.fill(AudioState(), quiet, now, raw, False).fft_bands.max() == 0)

# ── tapped beats belong to one song ───────────────────────────────────
ears, asked = Listener("no.npz"), []
ears.beats.call = lambda name, *a: asked.append(name)
ears._on_grid(Grid(0.0, 0.5, source="tap"))
for key in ("a", "a", "", "a"):
    ears._on_song(Song(key=key))
same_song = list(asked)
ears._on_song(Song(key="b"))
ears.songs.ready = True
known = ears.song().key
ears.songs.ready = False                                        # its process died ...
ears.song()
ears.songs.ready = True                                         # ... and is back
check("a restarted song tracker does not bring the old song back", known == "b" and not ears.song().key)
check("a tapped beat is dropped when another song starts, not before", not same_song and asked == ["reset"], str(asked))

asked.clear()
for title, playing in (("a", True), ("a", True), ("a", False), ("b", False), ("b", True), ("b", True)):
    ears._on_song(PlayerInfo(title, "x", playing=playing, app="Spotify"))
check("a skip in the player tells the beat tracker, once", asked == ["next_song"], str(asked))

# ── a listener process that dies comes back ───────────────────────────
got = []
w = Worker(["beats"], got.append)
w.start()


def wait(cond, s=25):
    end = time.monotonic() + s
    while not cond() and time.monotonic() < end:
        time.sleep(0.02)
    return cond()


check("the beat process starts", wait(lambda: w.ready))
click = np.zeros(SR // 2, np.float32)
click[:2000] = np.sin(np.arange(2000) * 0.01) * np.exp(-np.arange(2000) / 400)
for i in range(int(6 / STEP)):
    w.send(click.take(range(i * HOP, (i + 1) * HOP), mode="wrap"), (i + 1) * STEP)
    time.sleep(0.004)
check("and answers", wait(lambda: any(g.period > 0 for g in got), 10))
w._proc.kill()
wait(lambda: not w.ready)
check("it is restarted when it dies", wait(lambda: w.ready))
w.stop()

# ── authored shows follow the music ───────────────────────────────────
show = tc.load_show(str(ROOT / "docs/shows/inzo_overthinker.timecode.json"))


class Tracker:
    def __init__(self):
        self.song, self.pos, self.t, self.rate, self.state = "", -1.0, 0.0, 1.0, "SEARCHING"

    def play(self, now, pos, rate=1.0, song="abc", state="LOCKED"):
        self.song, self.pos, self.t, self.rate, self.state = song, pos, now, rate, state

    def at(self, now):
        return self.pos + self.rate * (now - self.t)

    def view(self, now):
        if not self.song:
            return SongLockView(follow=True)
        return SongLockView(self.state, self.song, show.song if self.song == "abc" else "Other", 0.9, self.at(now),
                            self.rate, 0.1, follow=True)


cfg.TIMECODE_ENABLED = True
heard = AudioState(sample_smth=120.0)
shared = SimpleNamespace(snapshot=lambda: heard)
d, tr = Director(shared), Tracker()
d.attach_songlock(tr)
d.attach_timecode([show])
now = 5000.0


def run(seconds):
    global now
    worst = 0.0
    for _ in range(int(seconds * 100)):
        now += 0.01
        d._tick(heard, now, 0.01)
        if d._tc_state == "LOCKED_HARD" and tr.song == "abc":
            worst = max(worst, abs(d._tc_position(now) - tr.at(now)))
    return worst


run(1)
tr.play(now, 40.0)
run(0.05)
check("the show starts as soon as the song is known", d._tc_state == "LOCKED_HARD")
check("and runs on its position", run(5) < 0.02)
tr.play(now, tr.at(now) + 0.03, 1.04)
run(2)
w_ = run(10)
check("it follows the pitch fader", w_ < 0.01, f"{w_:.3f} s")
tr.play(now, 120.0)
run(0.05)
check("it follows a seek", abs(d._tc_position(now) - tr.at(now)) < 0.02 and d._tc_state == "LOCKED_HARD")
tr.play(now, tr.at(now), state="HOLDING")
run(3)
check("it keeps going through a quiet part", d._tc_state == "LOCKED_HARD")
was = tr.at(now)
tr.song = ""
run(0.4)
tr.song = "abc"
gap = run(0.05)
check("it plays on through a moment of doubt", d._tc_state == "LOCKED_HARD" and gap < 0.02)
was = tr.at(now)
tr.song = ""
run(0.8)
check("it stops when the song is gone", d._tc_state == "")
run(3)
tr.play(now, was)
run(0.05)
check("and resumes right after a pause", d._tc_state == "LOCKED_HARD")
tr.play(now, 10.0, song="xyz")
run(0.05)
check("it stops when another song plays", d._tc_state == "")

# ── song confidence ───────────────────────────────────────────────────
from soundserver import SteadyConfidence                           # noqa: E402


def song_at(t, pos, conf, key="abc"):
    return Song("locked", key, position=pos, confidence=conf, t=t)


sc = SteadyConfidence()
sc(song_at(10.0, 50.0, 0.95), 10.0)
check("a moment of doubt barely shows", sc(song_at(10.1, 50.1, 0.4), 10.1) > 0.9)
for i in range(1, 60):
    c_ = sc(song_at(10.1 + i / 20, 50.1 + i / 20, 0.4), 10.1 + i / 20)
check("lasting doubt does", c_ == 0.4, str(c_))
sc(song_at(20.0, 60.0, 0.95), 20.0)
check("another place counts at once", sc(song_at(20.1, 90.0, 0.4), 20.1) == 0.4)
sc(song_at(21.0, 61.0, 0.95), 21.0)
check("another song too", sc(song_at(21.1, 61.1, 0.4, "xyz"), 21.1) == 0.4)
check("and no song", sc(Song(), 21.2) == 0.0)

print(f"\n{'ALL PASS' if not fails else f'{fails} FAILED'}")
sys.exit(bool(fails))
