"""THE claim: restore an OLD-show checkpoint, swap in the EDITED show,
seek(reassert), render the region -> byte-identical to a full render of the
edited show over that region."""
import os, sys, time, json, copy, _thread, threading, io, socket, logging, queue
import dataclasses
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "logs", "gate", "wire_harness"))
import numpy as np
import wire_drive as wd
import config as cfg
import dmx.show as dmx_show
import eval_show as ev
import show.timecode as tc
from dmx.show import DMXShow
from show.director import Director
from dmx import laser as _laser

for T in (_thread.LockType, _thread.RLock, type(threading.RLock()),
          type(threading.Event()._cond), threading.Event, socket.socket,
          io.TextIOWrapper, io.BufferedWriter, io.BufferedReader,
          io.BufferedRandom, io.FileIO, logging.Logger, logging.Handler,
          logging.StreamHandler, logging.FileHandler, queue.Queue):
    try:
        copy._deepcopy_dispatch[T] = copy._deepcopy_atomic
    except Exception:
        pass

wd.quiet_logs()
out = {}
base_show = wd.load_show("Overthinker")
cached = wd.load_cached(base_show)
ddt = 1.0 / float(getattr(cfg, "DIRECTOR_FPS", 100))
mdt = 1.0 / float(getattr(cfg, "DMX_FPS", 40))
base = 1.0 / wd.MASTER_HZ
d_every = max(1, int(round(ddt / base)))
m_every = max(1, int(round(mdt / base)))
T0 = 500000.0
CK = 8.0
T_EDIT = 200.0          # inside DROP 2
REGION = 16.0

# ---- the EDIT: move every laser 'size' step in 200..208 s to a new value
n_ed = 0
new_cues = []
for c in base_show.cues:
    if (200.0 <= c.t_s < 208.0 and c.track == "lasers"
            and c.action == "step" and c.params.get("dim") == "size"):
        p = dict(c.params)
        p["value"] = round(min(0.5, float(p.get("value", 0.5)) * 0.5), 4)
        new_cues.append(dataclasses.replace(c, params=p))
        n_ed += 1
    else:
        new_cues.append(c)
edited = dataclasses.replace(base_show, cues=tuple(new_cues))
out["cues_edited"] = n_ed

def build(show):
    wd.reset_room_state()
    dmx_show.ArtNetLink = wd.FakeLink
    shared = wd._Shared()
    d = Director(shared)
    d.set_night_arc(0.5)
    d.arm_lasers(True)
    d.attach_songlock(wd._Lock(T0, show.key, show.song))
    d.attach_timecode([show])
    dm = DMXShow(shared, director=d)
    return shared, d, dm

def step(shared, d, dm, i0, i1, wire, prev):
    prev_idx, st = prev
    for i in range(i0, i1):
        now = T0 + i * base
        song_t = i * base
        if i % d_every == 0:
            st, prev_idx = cached.state_at(song_t, T0, prev_idx)
            shared.state = st
            d._tick(st, now, ddt)
        if i % m_every == 0 and st is not None:
            f = d.snapshot()
            dm._frame(st, f, now)
            if wire is not None:
                wire.add(song_t, dm._buffers, f,
                         cue_name=str(dm._active_cue_name or "off"),
                         mover_render=str(dm._render_mover_name or ""))
    return (prev_idx, st)

dur = float(min(cached.duration_s, base_show.duration_s))
N = int(dur / base)
i_ck = int((T_EDIT // CK) * CK / base)
t_ck = (T_EDIT // CK) * CK
i_end = min(N, int((t_ck + REGION) / base))

# ---- A: full render of the EDITED show, keep the region
sh, d, dm = build(edited)
wA = ev.WireLog(dm.heads, dm.lasers, hz=1.0 / mdt, label="A")
t = time.perf_counter()
prev = step(sh, d, dm, 0, i_ck, None, (-1, None))
step(sh, d, dm, i_ck, i_end, wA, prev)
wA.trim()
out["A_full_prefix_s"] = round(time.perf_counter() - t, 2)
out["A_frames"] = int(wA.n)

# ---- B: render the ORIGINAL show to the checkpoint, snapshot, swap in the
#         edited show, seek(reassert), render the region
sh, d, dm = build(base_show)
t = time.perf_counter()
prev = step(sh, d, dm, 0, i_ck, None, (-1, None))
ck = copy.deepcopy({"shared": sh, "d": d, "dm": dm, "duty": _laser.DUTY,
                    "fly": dict(_laser._FLY),
                    "watch": dict(_laser._MOVER_WATCH), "prev": prev})
out["B_prefix_s"] = round(time.perf_counter() - t, 2)

t = time.perf_counter()
c = copy.deepcopy(ck)
_laser.DUTY.__dict__.clear(); _laser.DUTY.__dict__.update(c["duty"].__dict__)
_laser._FLY.clear(); _laser._FLY.update(c["fly"])
_laser._MOVER_WATCH.clear(); _laser._MOVER_WATCH.update(c["watch"])
sh2, d2, dm2, prev2 = c["shared"], c["d"], c["dm"], c["prev"]
# --- swap the show in, the way the engine does on a late hard lock
d2._tc_show = edited
d2._tc_player = tc.TimecodePlayer(edited, d2,
                                  tick_s=getattr(d2._tc_player, "tick_s", 0.01))
d2._tc_player.seek(t_ck, T0 + i_ck * base, reassert=True, why="editor region")
wB = ev.WireLog(dm2.heads, dm2.lasers, hz=1.0 / mdt, label="B")
step(sh2, d2, dm2, i_ck, i_end, wB, prev2)
wB.trim()
out["B_region_s"] = round(time.perf_counter() - t, 3)
out["B_frames"] = int(wB.n)

n = min(wA.n, wB.n)
las_diff = np.flatnonzero((wA.las[:n] != wB.las[:n]).any(axis=(1, 2)))
out["laser_frames_differing"] = int(las_diff.size)
out["laser_first_diff_t"] = (round(float(wA.t[las_diff[0]]), 3)
                             if las_diff.size else None)
out["mover_dim_identical"] = bool(np.array_equal(wA.mdim[:n], wB.mdim[:n]))
out["pan_identical"] = bool(np.array_equal(wA.mpan[:n], wB.mpan[:n]))
out["tilt_identical"] = bool(np.array_equal(wA.mtilt[:n], wB.mtilt[:n]))
out["ceiling_identical"] = bool(np.allclose(wA.gain_ceiling[:n], wB.gain_ceiling[:n]))
out["lasers_identical"] = bool(las_diff.size == 0)
if las_diff.size:
    k = int(las_diff[0])
    out["sample_A"] = wA.las[k].tolist()
    out["sample_B"] = wB.las[k].tolist()
    out["diff_channels"] = sorted({int(ch) + 1 for fr in las_diff[:200]
                                   for u in range(wA.las.shape[1])
                                   for ch in np.flatnonzero(
                                       wA.las[fr, u] != wB.las[fr, u])})
print(json.dumps(out, indent=1, default=str))
