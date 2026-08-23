"""RD-architecture render timing probe."""
import os, sys, time, json
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "logs", "gate", "wire_harness"))
import wire_drive as wd

wd.quiet_logs()
out = {}

# 1. load + expand cost
t = time.perf_counter()
show = wd.load_show("Overthinker")
out["load_show_s"] = round(time.perf_counter() - t, 3)
out["song"] = show.song
out["duration_s"] = show.duration_s
out["n_cues"] = len(show.cues)
out["n_source_cues"] = len(getattr(show, "source_cues", ()) or ())
out["n_expanded"] = len(getattr(show, "expanded", ()) or ())

t = time.perf_counter()
cached = wd.load_cached(show)
out["load_cached_s"] = round(time.perf_counter() - t, 3)

# 2. cold render, whole show
for tag, dur in (("warm10", 10.0), ("full", None)):
    t = time.perf_counter()
    wire, info = wd.render(show, cached, dur_s=dur, label=tag)
    el = time.perf_counter() - t
    out["render_%s_s" % tag] = round(el, 2)
    out["render_%s_frames" % tag] = int(wire.n)
    out["render_%s_dur_s" % tag] = round(info["dur_s"], 1)
    out["render_%s_xrealtime" % tag] = round(info["dur_s"] / el, 2)
    out["render_%s_ms_per_frame" % tag] = round(1000.0 * el / max(1, wire.n), 3)

# 3. a 30 s region (what an incremental re-render of an edited region costs
#    if you could start there; here it is measured from t=0 so it is the
#    PREFIX cost, which is the honest number for a resume-from-t0 design)
for dur in (16.0, 30.0, 60.0):
    t = time.perf_counter()
    wire, info = wd.render(show, cached, dur_s=dur, label="reg%d" % dur)
    el = time.perf_counter() - t
    out["render_prefix_%ds_s" % int(dur)] = round(el, 2)

# 4. laws + expand CLI cost
import subprocess
py = os.path.join(ROOT, ".venv", "Scripts", "python.exe")
for cmd in ("expand", "laws", "validate"):
    t = time.perf_counter()
    r = subprocess.run([py, "-m", "show.timecode", cmd,
                        r"docs\shows\inzo_overthinker.timecode.json"],
                       cwd=ROOT, capture_output=True)
    out["cli_%s_s" % cmd] = round(time.perf_counter() - t, 2)
    out["cli_%s_rc" % cmd] = r.returncode

# 5. wire array sizes
out["wire_bytes_las"] = int(wire.las.nbytes)
out["wire_las_shape"] = list(wire.las.shape)
print(json.dumps(out, indent=1))
