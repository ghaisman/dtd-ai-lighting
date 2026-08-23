"""Checkpoint identity at several points + memory footprint."""
import os, sys, time, json, copy, _thread, threading, io, socket, logging, queue, pickle
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "logs", "gate", "wire_harness"))
import numpy as np
import wire_drive as wd
import config as cfg
import dmx.show as dmx_show
import eval_show as ev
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
SHOW = sys.argv[1] if len(sys.argv) > 1 else "Overthinker"
show = wd.load_show(SHOW)
cached = wd.load_cached(show)
ddt = 1.0 / float(getattr(cfg, "DIRECTOR_FPS", 100))
mdt = 1.0 / float(getattr(cfg, "DMX_FPS", 40))
base = 1.0 / wd.MASTER_HZ
d_every = max(1, int(round(ddt / base)))
m_every = max(1, int(round(mdt / base)))
T0 = 500000.0
CK_EVERY_S = 8.0

def build():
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

def snap(shared, d, dm, prev):
    return copy.deepcopy({"shared": shared, "d": d, "dm": dm,
                          "duty_el": _laser.DUTY.elapsed(),
                          "duty": _laser.DUTY,
                          "fly": dict(_laser._FLY),
                          "watch": dict(_laser._MOVER_WATCH),
                          "prev": prev})

def restore(ck):
    c = copy.deepcopy(ck)
    _laser.DUTY.__dict__.clear()
    _laser.DUTY.__dict__.update(c["duty"].__dict__)
    _laser._FLY.clear(); _laser._FLY.update(c["fly"])
    _laser._MOVER_WATCH.clear(); _laser._MOVER_WATCH.update(c["watch"])
    return c["shared"], c["d"], c["dm"], c["prev"]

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

# ---- FULL render with checkpoints every CK_EVERY_S
dur = float(min(cached.duration_s, show.duration_s or cached.duration_s))
N = int(dur / base)
shared, d, dm = build()
wFull = ev.WireLog(dm.heads, dm.lasers, hz=1.0 / mdt, label="full")
cks = {}
prev = (-1, None)
t_all = time.perf_counter()
ck_cost = 0.0
next_ck = 0.0
i = 0
ck_step = int(CK_EVERY_S / base)
while i < N:
    j = min(N, i + ck_step)
    tc = time.perf_counter()
    cks[round(i * base, 3)] = snap(shared, d, dm, prev)
    ck_cost += time.perf_counter() - tc
    prev = step(shared, d, dm, i, j, wFull, prev)
    i = j
wFull.trim()
out["full_render_plus_ckpt_s"] = round(time.perf_counter() - t_all, 2)
out["ckpt_total_cost_s"] = round(ck_cost, 2)
out["n_checkpoints"] = len(cks)
out["ckpt_every_s"] = CK_EVERY_S
out["full_frames"] = int(wFull.n)
out["full_sha"] = wFull.wire_sha()
try:
    out["ckpt_bytes_each"] = len(pickle.dumps(next(iter(cks.values())), -1))
except Exception as e:
    out["ckpt_bytes_each"] = "unpicklable(%s)" % type(e).__name__

# ---- resume at several points, render 16 s, compare against the full log
res = []
for t_edit in (16.0, 64.0, 120.0, 184.0, 240.0):
    key = max(k for k in cks if k <= t_edit)
    i0 = int(key / base)
    i1 = min(N, int((key + 16.0) / base))
    t = time.perf_counter()
    sh2, d2, dm2, prev2 = restore(cks[key])
    t_restore = time.perf_counter() - t
    w2 = ev.WireLog(dm2.heads, dm2.lasers, hz=1.0 / mdt, label="r%.0f" % t_edit)
    step(sh2, d2, dm2, i0, i1, w2, prev2)
    w2.trim()
    el = time.perf_counter() - t
    f0 = int(round(key / mdt))
    n = int(w2.n)
    same_las = bool(np.array_equal(wFull.las[f0:f0 + n], w2.las[:n]))
    same_md = bool(np.array_equal(wFull.mdim[f0:f0 + n], w2.mdim[:n]))
    same_pan = bool(np.array_equal(wFull.mpan[f0:f0 + n], w2.mpan[:n]))
    same_tilt = bool(np.array_equal(wFull.mtilt[f0:f0 + n], w2.mtilt[:n]))
    same_gain = bool(np.allclose(wFull.gain_ceiling[f0:f0 + n], w2.gain_ceiling[:n]))
    res.append({"t_edit": t_edit, "ckpt": key, "restore_s": round(t_restore, 3),
                "total_s": round(el, 2), "frames": n,
                "lasers_identical": same_las, "mover_dim_identical": same_md,
                "pan_identical": same_pan, "tilt_identical": same_tilt,
                "ceiling_gain_identical": same_gain})
cks.clear()
import gc; gc.collect()
out["resume"] = res
out["all_identical"] = all(r["lasers_identical"] and r["mover_dim_identical"]
                           and r["pan_identical"] and r["tilt_identical"]
                           and r["ceiling_gain_identical"] for r in res)
print(json.dumps(out, indent=1, default=str))
