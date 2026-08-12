"""
tests/test_songlock.py — the SongLock continuity guard (SONGBRAIN §3).

Plain stdlib script, same doctrine as the other harnesses: no pytest, no
audio, no fingerprint db. `SongLock._probe` is replaced with a scripted
per-tick result, so the state machine — and ONLY the state machine — is
exercised:

  group 1  cold lock: two consistent probes adopt (N_CONFIRM), and the
           position extrapolates between them.
  group 2  continuity guard, vote floor: with a lock held, same-song probes
           at a discontinuous position below JUMP_V_MULT x the vote floor
           are rejected outright — the timeline never jumps, however many
           arrive (the copy-paste-chorus wrong-repeat case, R2).
  group 3  continuity guard, confirm count: overwhelming-vote jump probes
           need N_CONFIRM_JUMP CONSECUTIVE confirms (not the ordinary 2),
           and an intervening consistent match clears the jump hypothesis —
           the confirms must be consecutive, not merely paired.
  group 4  a different-song rival (the incoming track in a DJ blend) still
           adopts on the ordinary N_CONFIRM: the guard is about jumps
           inside one song, never about blends.

Run:  .venv\\Scripts\\python.exe tests\\test_songlock.py
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from songbrain.songlock import (FR, JUMP_V_MULT, N_CONFIRM, N_CONFIRM_JUMP,
                                SongLock, V_MIN_TRACK)


class Group:
    def __init__(self, num: int, title: str) -> None:
        self.num, self.title = num, title
        self.fails: list = []
        self.checks = 0

    def check(self, cond, msg: str) -> bool:
        self.checks += 1
        if not cond:
            self.fails.append(msg)
            return False
        return True

    def report(self) -> bool:
        tag = "PASS" if not self.fails else "FAIL"
        print("%s  group %d: %s (%d checks)" % (tag, self.num, self.title,
                                                self.checks))
        for msg in self.fails[:6]:
            print("        %s" % msg)
        return not self.fails


def make_lock() -> SongLock:
    sl = SongLock(db=None)             # db is only touched inside _probe
    sl._next_rival = 1e9               # keep the rival cadence out of it
    return sl


def probe_at(sl: SongLock, t: float, sid, pos_at_t: float, votes: int):
    """One scripted probe at stream time `t`: the fingerprinter 'saw' `sid`
    playing such that the library position AT `t` is `pos_at_t`, with
    `votes` aligned hashes and no rival song in the result list. The
    scripted offset is expressed at the analysis-window start, exactly as
    the real lookup reports it."""
    win = 4.0 if sl.state in ("SEARCHING", "LOST", "DRIFTING") else 6.0
    lib_pos = pos_at_t - win           # position at t_start = t - win

    def scripted(x, grid, keylock):
        return [(votes, sid, lib_pos * FR, 1.0)]

    sl._probe = scripted
    sl.filled = sl.buf.size            # window always full
    sl.t_end = t
    sl._next_query = t                 # due now
    return sl.tick()


def seed_lock(sl: SongLock, t0: float, sid=7, pos: float = 150.0) -> None:
    for i in range(N_CONFIRM):
        probe_at(sl, t0 + i, sid, pos + i, votes=200)
    assert sl.state == "LOCKED" and sl.sid == sid, "harness: seed failed"


def group_1(g: Group) -> None:
    sl = make_lock()
    seed_lock(sl, 100.0, pos=150.0)
    g.check(sl.state == "LOCKED" and sl.sid == 7, "cold lock adopted")
    p = sl.position(105.0)             # continuous: 150 + (105 - 100)
    g.check(p is not None and abs(p - 155.0) < 1.0,
            "position extrapolates continuously (got %r)" % p)


def group_2(g: Group) -> None:
    sl = make_lock()
    seed_lock(sl, 100.0, pos=150.0)
    v = int(JUMP_V_MULT * V_MIN_TRACK) - 5      # strong, but not overwhelming
    for i in range(10):
        t = 110.0 + i
        probe_at(sl, t, 7, (150.0 + (t - 100.0)) - 64.0, votes=v)
    g.check(sl.state == "LOCKED" and sl.sid == 7, "lock survives")
    p = sl.position(125.0)
    g.check(p is not None and abs(p - 175.0) < 1.0,
            "ordinary-strength wrong-repeat hits never move the timeline "
            "(position %r, expected ~175)" % p)


def group_3(g: Group) -> None:
    sl = make_lock()
    seed_lock(sl, 100.0, pos=150.0)
    v = int(JUMP_V_MULT * V_MIN_TRACK) + 150    # overwhelming

    def jump_pos(t):                            # 64 s behind the truth
        return (150.0 + (t - 100.0)) - 64.0

    def true_pos(t):
        return 150.0 + (t - 100.0)

    probe_at(sl, 110.0, 7, jump_pos(110.0), votes=v)
    probe_at(sl, 111.0, 7, jump_pos(111.0), votes=v)
    p = sl.position(112.0)
    g.check(abs(p - true_pos(112.0)) < 1.0,
            "two overwhelming confirms are not enough (needs %d; pos %r)"
            % (N_CONFIRM_JUMP, p))
    # an intervening CONSISTENT match clears the jump hypothesis…
    probe_at(sl, 112.0, 7, true_pos(112.0), votes=200)
    g.check(sl._pending is None and sl._pending_n == 0,
            "a consistent confirm clears the same-song jump hypothesis")
    # …so two more jump confirms still do not adopt…
    probe_at(sl, 113.0, 7, jump_pos(113.0), votes=v)
    probe_at(sl, 114.0, 7, jump_pos(114.0), votes=v)
    p = sl.position(115.0)
    g.check(abs(p - true_pos(115.0)) < 1.0,
            "non-consecutive confirms never pair up across a good match")
    # …and a third CONSECUTIVE one finally does.
    probe_at(sl, 115.0, 7, jump_pos(115.0), votes=v)
    p = sl.position(115.0)
    g.check(abs(p - jump_pos(115.0)) < 1.5,
            "3 consecutive overwhelming confirms adopt the jump (pos %r, "
            "expected ~%r)" % (p, jump_pos(115.0)))


def group_4(g: Group) -> None:
    sl = make_lock()
    seed_lock(sl, 100.0, pos=150.0)
    probe_at(sl, 110.0, 9, 30.0, votes=60)
    probe_at(sl, 111.0, 9, 31.0, votes=60)
    g.check(sl.sid == 9 and sl.state == "LOCKED",
            "a different-song rival still adopts on N_CONFIRM=%d (sid %r)"
            % (N_CONFIRM, sl.sid))


def main() -> int:
    groups = [Group(1, "cold lock adopts on N_CONFIRM"),
              Group(2, "continuity guard: vote floor rejects wrong-repeats"),
              Group(3, "continuity guard: 3 CONSECUTIVE confirms to jump"),
              Group(4, "different-song rival unaffected by the guard")]
    group_1(groups[0])
    group_2(groups[1])
    group_3(groups[2])
    group_4(groups[3])
    ok = True
    for grp in groups:
        ok = grp.report() and ok
    print("RESULT: %s" % ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
