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

Groups 1-4 pin LOCK_MODE="auto" — the R2 state machine verbatim — because
that is the contract they were written against. Groups 5-9 cover the STICKY
mode that config.LOCK_MODE now defaults to:

  group 5  sticky holds a correct lock through a 60 s confidence famine:
           HOLDING, never SEARCHING/LOST, position still extrapolating, and
           the published confidence decaying honestly toward the floor
           without ever crossing it.
  group 6  sticky auto-releases once the extrapolated position runs past the
           song's own duration + the grace — and not one second earlier.
  group 7  a genuine NEW song still takes the hold, but only on
           switch_confirms (N_CONFIRM + 1) self-consistent confirms; two are
           a blend artefact and must not move it.
  group 8  request_relock() clears the hold and forces a fresh SEARCH.
  group 9  vote floors: an established, position-consistent incumbent is
           judged at V_MIN_TRACK even from a coast (the measured DRIFTING
           ratchet), while ADOPTING any new identity off the search grid
           still costs V_MIN_SEARCH. Plus the window-normalised confidence.

Run:  .venv\\Scripts\\python.exe tests\\test_songlock.py
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from songbrain.songlock import (DRIFT_S, FR, HOLD_CONF_FLOOR, JUMP_V_MULT,
                                LOST_S, N_CONFIRM, N_CONFIRM_JUMP,
                                RELEASE_GRACE_S, SongLock, V_MIN_SEARCH,
                                V_MIN_TRACK)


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


class FakeDB:
    """Just enough db for SongLock.duration(): the indexed song lengths."""

    def __init__(self, durs: dict) -> None:
        self.durs = durs


def make_lock(mode: str = "auto", durs: dict | None = None) -> SongLock:
    # db is only touched inside _probe and duration(); None = "no durations
    # known", which disables auto-release entirely.
    sl = SongLock(db=(FakeDB(durs) if durs else None), mode=mode)
    sl._next_rival = 1e9               # keep the rival cadence out of it
    return sl


def probe_at(sl: SongLock, t: float, sid, pos_at_t: float, votes: int,
             rival: bool = False):
    """One scripted probe at stream time `t`: the fingerprinter 'saw' `sid`
    playing such that the library position AT `t` is `pos_at_t`, with
    `votes` aligned hashes and no rival song in the result list. The
    scripted offset is expressed at the analysis-window start, exactly as
    the real lookup reports it.

    `rival=True` makes this tick a full RIVAL search (4 s window, search-grade
    adoption floor) — the only path on which a DIFFERENT song can ever appear
    while a lock is held."""
    searching = sl.state in ("SEARCHING", "LOST", "DRIFTING")
    sl._next_rival = t if rival else 1e9
    win = 4.0 if (searching or rival) else 6.0
    lib_pos = pos_at_t - win           # position at t_start = t - win

    def scripted(x, grid, keylock):
        return [(votes, sid, lib_pos * FR, 1.0)]

    sl._probe = scripted
    sl.filled = sl.buf.size            # window always full
    sl.t_end = t
    sl._next_query = t                 # due now
    return sl.tick()


def starve(sl: SongLock, t: float):
    """One tick at stream time `t` on which the fingerprinter finds NOTHING —
    a filter sweep, a quiet breakdown, a 50/50 crossfade (R2)."""
    sl._probe = lambda x, grid, keylock: []
    sl.filled = sl.buf.size
    sl.t_end = t
    sl._next_query = t
    return sl.tick()


def seed_lock(sl: SongLock, t0: float, sid=7, pos: float = 150.0) -> None:
    for i in range(N_CONFIRM):
        probe_at(sl, t0 + i, sid, pos + i, votes=200)
    assert sl.state == "LOCKED" and sl.sid == sid, "harness: seed failed"


def group_1(g: Group) -> None:
    sl = make_lock("auto")
    seed_lock(sl, 100.0, pos=150.0)
    g.check(sl.state == "LOCKED" and sl.sid == 7, "cold lock adopted")
    p = sl.position(105.0)             # continuous: 150 + (105 - 100)
    g.check(p is not None and abs(p - 155.0) < 1.0,
            "position extrapolates continuously (got %r)" % p)


def group_2(g: Group) -> None:
    sl = make_lock("auto")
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
    sl = make_lock("auto")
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
    sl = make_lock("auto")
    seed_lock(sl, 100.0, pos=150.0)
    probe_at(sl, 110.0, 9, 30.0, votes=60)
    probe_at(sl, 111.0, 9, 31.0, votes=60)
    g.check(sl.sid == 9 and sl.state == "LOCKED",
            "a different-song rival still adopts on N_CONFIRM=%d (sid %r)"
            % (N_CONFIRM, sl.sid))


def group_5(g: Group) -> None:
    """A 60 s confidence famine — five times LOST_S. Sticky holds; auto does
    not. This is the operator's report ('acquires a CORRECT lock then drops
    it mid-song') reduced to its state-machine core."""
    sl = make_lock("sticky", durs={7: 400.0})
    seed_lock(sl, 100.0, pos=150.0)
    seen, confs = set(), []
    for i in range(1, 61):             # t = 102 .. 161
        starve(sl, 101.0 + i)
        seen.add(sl.state)
        confs.append(sl.conf)
    g.check("LOST" not in seen and "SEARCHING" not in seen,
            "sticky never demotes on a famine (saw %s)" % sorted(seen))
    g.check(sl.state == "HOLDING", "famine ends in HOLDING (got %r)" % sl.state)
    p = sl.position(161.0)
    g.check(p is not None and abs(p - 211.0) < 1.0,
            "position keeps coasting through the famine (got %r, want ~211)" % p)
    g.check(min(confs) >= HOLD_CONF_FLOOR - 1e-9,
            "coasting confidence never publishes below the floor %.2f "
            "(min %.3f)" % (HOLD_CONF_FLOOR, min(confs)))
    g.check(confs[-1] < confs[0] and confs[-1] < 0.75,
            "coasting confidence decays honestly toward the floor "
            "(%.3f -> %.3f)" % (confs[0], confs[-1]))
    # the same famine in AUTO mode is tonight's behaviour, unchanged
    au = make_lock("auto")
    seed_lock(au, 100.0, pos=150.0)
    for i in range(1, 61):
        starve(au, 101.0 + i)
    g.check(au.state == "LOST" and au.sid is None,
            "auto mode still goes LOST after %.0fs (got %r)" % (LOST_S, au.state))


def group_6(g: Group) -> None:
    """Auto-release: the ONLY automatic way out of a hold that is not a
    positive ID of something else. Not one second early."""
    sl = make_lock("sticky", durs={7: 200.0})
    seed_lock(sl, 100.0, pos=195.0)    # 5 s from the end of a 200 s song
    # coast to just inside duration + grace: pos(t) = 195 + (t - 100)
    for t in range(102, 115):          # pos 197 .. 209, limit is 210
        starve(sl, float(t))
    g.check(sl.state == "HOLDING" and sl.sid == 7,
            "held while the extrapolation is still inside duration + %.0fs "
            "grace (state %r)" % (RELEASE_GRACE_S, sl.state))
    for t in range(115, 121):           # pos 210 .. 215 — past the limit
        starve(sl, float(t))
    g.check(sl.state == "SEARCHING" and sl.sid is None,
            "auto-releases past duration + grace and resumes SEARCHING "
            "(state %r, sid %r)" % (sl.state, sl.sid))
    # with no duration in the index there is nothing to release against
    nd = make_lock("sticky")
    seed_lock(nd, 100.0, pos=195.0)
    for t in range(102, 140):
        starve(nd, float(t))
    g.check(nd.state == "HOLDING" and nd.sid == 7,
            "an index without durations simply never auto-releases (%r)"
            % nd.state)


def group_7(g: Group) -> None:
    """A genuine NEXT TRACK takes the hold — on switch_confirms, not on two."""
    sl = make_lock("sticky", durs={7: 400.0, 9: 400.0})
    seed_lock(sl, 100.0, pos=150.0)
    for t in (110.0, 111.0):
        starve(sl, t)
    need = sl.switch_confirms
    g.check(need == N_CONFIRM + 1,
            "a sticky switch costs N_CONFIRM+1 = %d confirms (got %d)"
            % (N_CONFIRM + 1, need))
    # N_CONFIRM self-consistent confirms of a DIFFERENT song: a blend artefact
    for i in range(N_CONFIRM):
        probe_at(sl, 112.0 + i, 9, 30.0 + i, votes=200, rival=True)
    g.check(sl.sid == 7,
            "%d confirms of a different song do NOT take a sticky hold "
            "(sid %r)" % (N_CONFIRM, sl.sid))
    # one more CONSECUTIVE confirm and it is the next track
    probe_at(sl, 112.0 + N_CONFIRM, 9, 30.0 + N_CONFIRM, votes=200, rival=True)
    g.check(sl.sid == 9 and sl.state == "LOCKED",
            "%d consecutive confirms switch to the new song (sid %r, %r)"
            % (need, sl.sid, sl.state))
    # ... and an inconsistent rival never accumulates at all
    sl2 = make_lock("sticky", durs={7: 400.0})
    seed_lock(sl2, 100.0, pos=150.0)
    for i in range(8):
        probe_at(sl2, 112.0 + i, 9, 30.0 + 40.0 * i, votes=200, rival=True)
    g.check(sl2.sid == 7,
            "self-INconsistent rival positions never accumulate a switch "
            "(sid %r)" % sl2.sid)


def group_8(g: Group) -> None:
    """The manual re-search is always available and always immediate."""
    sl = make_lock("sticky", durs={7: 400.0})
    seed_lock(sl, 100.0, pos=150.0)
    for t in range(102, 120):
        starve(sl, float(t))
    g.check(sl.state == "HOLDING", "holding before the re-search")
    sl.request_relock()                # the /show/relock + WS path
    starve(sl, 120.0)
    g.check(sl.state == "SEARCHING" and sl.sid is None and sl.conf == 0.0,
            "relock clears the hold and forces SEARCHING (%r, sid %r, "
            "conf %.2f)" % (sl.state, sl.sid, sl.conf))
    g.check(sl.position() is None, "and the coasted position is gone")
    # a fresh lock is possible immediately afterwards
    for i in range(N_CONFIRM):
        probe_at(sl, 121.0 + i, 3, 10.0 + i, votes=200)
    g.check(sl.sid == 3 and sl.state == "LOCKED",
            "and identification restarts from scratch (sid %r)" % sl.sid)


def group_9(g: Group) -> None:
    """The two measured defects behind the drop, at the state-machine level."""
    # (a) an established, position-CONSISTENT incumbent keeps the TRACK floor
    #     even on a search-grade tick. Old code judged it at V_MIN_SEARCH on a
    #     shrunken window the moment it sagged — the ratchet that walked a
    #     4 s filter sweep all the way to LOST.
    sl = make_lock("sticky", durs={7: 400.0})
    seed_lock(sl, 100.0, pos=150.0)
    for t in range(102, 112):
        starve(sl, float(t))
    assert sl.state == "HOLDING", "harness: expected a hold"
    probe_at(sl, 112.0, 7, 162.0, votes=V_MIN_TRACK, rival=True)
    g.check(sl.state == "LOCKED",
            "a consistent incumbent re-confirms at V_MIN_TRACK=%d votes even "
            "on a search-grade tick (state %r)" % (V_MIN_TRACK, sl.state))
    # (b) ADOPTING a new identity off the search grid still costs V_MIN_SEARCH.
    #     The rival path used to adopt at V_MIN_TRACK, spending R2's measured
    #     false-lock margin on the one probe shape that needs it most.
    sl2 = make_lock("sticky", durs={7: 400.0})
    seed_lock(sl2, 100.0, pos=150.0)
    weak = V_MIN_SEARCH - 5            # >= V_MIN_TRACK, < V_MIN_SEARCH
    for i in range(8):
        probe_at(sl2, 112.0 + i, 9, 30.0 + i, votes=weak, rival=True)
    g.check(sl2.sid == 7,
            "a rival below V_MIN_SEARCH=%d never adopts, however many times "
            "it repeats (sid %r, votes %d)" % (V_MIN_SEARCH, sl2.sid, weak))
    # (c) confidence is votes PER SECOND OF WINDOW, so the 4 s rival probe and
    #     the 6 s track probe agree instead of sawtoothing 2:1 against each
    #     other every RIVAL_PERIOD.
    a = make_lock("auto")              # no sticky floor in the way
    seed_lock(a, 100.0, pos=150.0)
    probe_at(a, 110.0, 7, 160.0, votes=60)                 # 6 s window
    track_conf = a.conf
    probe_at(a, 111.0, 7, 161.0, votes=40, rival=True)     # 4 s window
    rival_conf = a.conf
    g.check(abs(track_conf - 0.5) < 1e-6,
            "60 votes over 6 s reads 0.50 (got %.3f)" % track_conf)
    g.check(abs(rival_conf - track_conf) < 1e-6,
            "the same vote DENSITY over a 4 s rival window reads the same "
            "(%.3f vs %.3f)" % (rival_conf, track_conf))
    # (d) sticky floors the published confidence for the WHOLE hold, coast or
    #     weak-confirm alike: the number describes the timeline, not the vote
    #     count, and it must not close the ceremony gate on a filter sweep.
    b = make_lock("sticky", durs={7: 400.0})
    seed_lock(b, 100.0, pos=150.0)
    probe_at(b, 110.0, 7, 160.0, votes=V_MIN_TRACK + 4)    # a very weak confirm
    g.check(b.state == "LOCKED" and b.conf >= HOLD_CONF_FLOOR - 1e-9,
            "a weak-but-consistent confirm still publishes >= the hold floor "
            "%.2f (got %.3f)" % (HOLD_CONF_FLOOR, b.conf))
    g.check(b.conf < 0.9,
            "...and still sits below GASP_MIN_CONF, so the gasp cannot fire "
            "on it (got %.3f)" % b.conf)


def main() -> int:
    groups = [Group(1, "cold lock adopts on N_CONFIRM"),
              Group(2, "continuity guard: vote floor rejects wrong-repeats"),
              Group(3, "continuity guard: 3 CONSECUTIVE confirms to jump"),
              Group(4, "different-song rival unaffected by the guard"),
              Group(5, "sticky holds through a 60 s confidence famine"),
              Group(6, "sticky auto-releases past duration + grace"),
              Group(7, "sticky switches only on a genuine new song"),
              Group(8, "relock forces an immediate fresh search"),
              Group(9, "vote floors + window-normalised confidence")]
    group_1(groups[0])
    group_2(groups[1])
    group_3(groups[2])
    group_4(groups[3])
    group_5(groups[4])
    group_6(groups[5])
    group_7(groups[6])
    group_8(groups[7])
    group_9(groups[8])
    ok = True
    for grp in groups:
        ok = grp.report() and ok
    print("RESULT: %s" % ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
