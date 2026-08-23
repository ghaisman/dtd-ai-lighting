"""Real frame-pack sizes + deflate ratios off a real render."""
import os, sys, time, json, zlib
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "logs", "gate", "wire_harness"))
import numpy as np, wire_drive as wd, config as cfg, dmx.show as dmx_show, eval_show as ev
from dmx.show import DMXShow
from show.director import Director
wd.quiet_logs()
show = wd.load_show("Overthinker"); cached = wd.load_cached(show)
ddt=1/100.; mdt=1/40.; base=1/wd.MASTER_HZ; T0=500000.0
d_every=2; m_every=5
import effects.led_show as led_show_mod, effects.triangle as triangle_mod
from effects.led_show import LedShow
from effects.triangle import TriangleRenderer
wd.reset_room_state(); dmx_show.ArtNetLink = wd.FakeLink
clock = ev._SongClock(T0)
shared = wd._Shared(); d = Director(shared); d.set_night_arc(0.5); d.arm_lasers(True)
d.attach_songlock(wd._Lock(T0, show.key, show.song)); d.attach_timecode([show])
dm = DMXShow(shared, director=d)
led_show_mod.time = clock; triangle_mod.time = clock
led = LedShow(ev.FakeWLED(), cfg); led.on_enter()
tri = TriangleRenderer(ev.FakeWLED(), cfg)
wire = ev.WireLog(dm.heads, dm.lasers, hz=40.0, label="pack")
DUR = float(min(cached.duration_s, show.duration_s))
N = int(DUR/base)
ceil_full, tri_full, mov_extra = [], [], []
prev_idx, st = -1, None
t=time.perf_counter()
for i in range(N):
    now=T0+i*base; song_t=i*base; clock.t=now
    if i % d_every == 0:
        st, prev_idx = cached.state_at(song_t, T0, prev_idx); shared.state=st; d._tick(st, now, ddt)
    if i % m_every == 0 and st is not None:
        f=d.snapshot(); dm._frame(st, f, now)
        led.set_show_frame(f); led.update(st); tri.update(st, f)
        wire.add(song_t, dm._buffers, f, cue_name=str(dm._active_cue_name or "off"),
                 mover_render=str(dm._render_mover_name or ""))
        ceil_full.append(led.wled.last); tri_full.append(tri.wled.last)
        row=[]
        for h in dm.heads:
            a=h.addr-1; buf=dm._buffers[h.universe]
            mid = not hasattr(h, "PAN_FINE")
            row.append([buf[a+h.COLOR], buf[a+h.GOBO], buf[a+h.PRISM]])
        mov_extra.append(row)
wire.trim()
el=time.perf_counter()-t
C=np.array(ceil_full, np.uint8); TR=np.array(tri_full, np.uint8); MX=np.array(mov_extra, np.uint8)
out={"render_full_with_led_s": round(el,2), "frames": int(wire.n), "dur_s": round(DUR,1)}
def rep(name, a, note=""):
    raw=int(a.nbytes); comp=len(zlib.compress(np.ascontiguousarray(a).tobytes(), 6))
    out[name]={"shape": list(a.shape), "raw_bytes": raw, "raw_mb": round(raw/1e6,2),
               "deflate_bytes": comp, "deflate_mb": round(comp/1e6,3),
               "ratio": round(raw/max(1,comp),1), "bytes_per_frame": round(raw/max(1,wire.n),1),
               "note": note}
rep("lasers", wire.las, "2 units x 16 ch")
rep("mover_dim", wire.mdim); rep("mover_strobe", wire.mstrobe)
rep("mover_pan16", wire.mpan); rep("mover_tilt16", wire.mtilt)
rep("mover_col_gobo_prism", MX)
rep("ceiling_full", C, "8 rows x 200 px x rgb")
rep("triangle_full", TR, "1014 px x rgb")
# downsampled
Cd = C.reshape(C.shape[0], 8, 20, 10, 3).max(axis=3)
TRd = TR.reshape(TR.shape[0], 1, 78, 13, 3).max(axis=3)[:, 0]
rep("ceiling_ds_8x20", Cd, "row-binned 200->20, max")
rep("triangle_ds_78", TRd, "1014->78 bins, max")
# scalars
S = np.stack([wire.master, wire.dim_lasers, wire.gain_ceiling, wire.gain_triangle], 1)
Sb = (np.clip(S,0,1)*255).astype(np.uint8); rep("scalars_u8", Sb)
ids = np.stack([wire.cue, wire.led, wire.mover_program, wire.moment], 1).astype(np.uint16)
rep("ids_u16", ids)
tot_raw = sum(out[k]["raw_bytes"] for k in ("lasers","mover_dim","mover_strobe","mover_pan16","mover_tilt16","mover_col_gobo_prism","ceiling_ds_8x20","triangle_ds_78","scalars_u8","ids_u16"))
tot_cmp = sum(out[k]["deflate_bytes"] for k in ("lasers","mover_dim","mover_strobe","mover_pan16","mover_tilt16","mover_col_gobo_prism","ceiling_ds_8x20","triangle_ds_78","scalars_u8","ids_u16"))
out["PACK_TOTAL"]={"raw_mb": round(tot_raw/1e6,2), "deflate_mb": round(tot_cmp/1e6,2),
                   "raw_bytes_per_frame": round(tot_raw/wire.n,1),
                   "deflate_kb_per_s_audio": round(tot_cmp/DUR/1e3,1)}
tot_full = tot_raw - out["ceiling_ds_8x20"]["raw_bytes"] - out["triangle_ds_78"]["raw_bytes"] + out["ceiling_full"]["raw_bytes"] + out["triangle_full"]["raw_bytes"]
out["PACK_TOTAL_FULLRES_LED_raw_mb"]=round(tot_full/1e6,1)
print(json.dumps(out, indent=1, default=str))
