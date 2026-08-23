import os, sys, copy, _thread, threading, io, socket, logging, queue, time, json, gc
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "logs", "gate", "wire_harness"))
import numpy as np, wire_drive as wd, config as cfg, dmx.show as dmx_show, eval_show as ev
from dmx.show import DMXShow
from show.director import Director
from dmx import laser as _laser
for T in (_thread.LockType, _thread.RLock, type(threading.RLock()),
          type(threading.Event()._cond), threading.Event, socket.socket,
          io.TextIOWrapper, io.BufferedWriter, io.BufferedReader,
          io.BufferedRandom, io.FileIO, logging.Logger, logging.Handler,
          logging.StreamHandler, logging.FileHandler, queue.Queue):
    try: copy._deepcopy_dispatch[T] = copy._deepcopy_atomic
    except Exception: pass

def deep_size(o, seen=None, depth=0):
    if seen is None: seen = set()
    i = id(o)
    if i in seen or depth > 25: return 0
    seen.add(i)
    s = sys.getsizeof(o, 0)
    if isinstance(o, np.ndarray): return o.nbytes
    if isinstance(o, dict):
        for k, v in list(o.items()): s += deep_size(k, seen, depth+1) + deep_size(v, seen, depth+1)
    elif isinstance(o, (list, tuple, set, frozenset)):
        for v in list(o): s += deep_size(v, seen, depth+1)
    elif hasattr(o, "__dict__"):
        s += deep_size(vars(o), seen, depth+1)
    elif hasattr(o, "__slots__"):
        for k in o.__slots__:
            s += deep_size(getattr(o, k, None), seen, depth+1)
    return s

wd.quiet_logs()
show = wd.load_show("Overthinker"); cached = wd.load_cached(show)
ddt = 1/100.; mdt = 1/40.; base = 1/wd.MASTER_HZ; T0 = 500000.0
wd.reset_room_state(); dmx_show.ArtNetLink = wd.FakeLink
shared = wd._Shared(); d = Director(shared); d.set_night_arc(0.5); d.arm_lasers(True)
d.attach_songlock(wd._Lock(T0, show.key, show.song)); d.attach_timecode([show])
dm = DMXShow(shared, director=d)
prev_idx, st = -1, None
for i in range(int(60.0/base)):
    now = T0+i*base; song_t = i*base
    if i % 2 == 0:
        st, prev_idx = cached.state_at(song_t, T0, prev_idx); shared.state = st; d._tick(st, now, ddt)
    if i % 5 == 0 and st is not None:
        f = d.snapshot(); dm._frame(st, f, now)
ck = copy.deepcopy({"shared": shared, "d": d, "dm": dm, "duty": _laser.DUTY,
                    "fly": dict(_laser._FLY), "watch": dict(_laser._MOVER_WATCH)})
out = {"checkpoint_deep_bytes": deep_size(ck),
       "director_deep_bytes": deep_size(ck["d"]),
       "dmxshow_deep_bytes": deep_size(ck["dm"])}
out["checkpoint_mb"] = round(out["checkpoint_deep_bytes"]/1e6, 3)
out["34_checkpoints_mb"] = round(34*out["checkpoint_deep_bytes"]/1e6, 1)
print(json.dumps(out, indent=1))
