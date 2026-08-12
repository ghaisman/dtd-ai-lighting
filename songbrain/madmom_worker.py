"""
madmom_worker.py - runs INSIDE the .venv-mm sidecar, never in the main venv.

madmom needs numpy<2; the main venv is on numpy 2.x for torch/librosa, so the
two interpreters can only talk over a subprocess boundary. This file is that
boundary and is therefore deliberately dependency-free: stdlib + numpy +
madmom, no config.py, no songbrain imports, nothing from the main venv.

Protocol
    python madmom_worker.py jobs.json
where jobs.json is [{"audio": "<wav>", "out": "<result.json>"}, ...].
One result file per job:
    {"ok": true,  "beats": [[t, beat_in_bar], ...], "fps": 100,
     "madmom": "0.17.dev0", "secs": 12.3}
    {"ok": false, "error": "..."}
Progress goes to stdout as "JOB <i> <ok|err> <path>" so the parent can stream
it into a log. A job that throws is recorded and the batch continues - one
corrupt WAV must never take a library pass down.

The processor settings are R3's measured recipe:
    DBNDownBeatTrackingProcessor(beats_per_bar=[4], fps=100,
                                 min_bpm=70, max_bpm=200)
beats_per_bar=[4] because this library is 4/4 throughout; the 70..200 window
is what lets the DBN find 140 where the cached beat_this grid found 70.
"""
from __future__ import annotations

import json
import os
import sys
import time
import traceback

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

FPS = 100
BEATS_PER_BAR = [4]
MIN_BPM = 70
MAX_BPM = 200


def main() -> int:
    if len(sys.argv) < 2:
        print("usage: madmom_worker.py jobs.json")
        return 2
    with open(sys.argv[1], "r", encoding="utf-8") as f:
        jobs = json.load(f)

    import numpy as np
    import madmom
    from madmom.features.downbeats import (RNNDownBeatProcessor,
                                           DBNDownBeatTrackingProcessor)

    version = getattr(madmom, "__version__", "?")
    # Both are built once and reused: the RNN carries the model weights and
    # the DBN builds its transition model at construction, which is the bulk
    # of the per-process startup cost.
    rnn = RNNDownBeatProcessor()
    dbn = DBNDownBeatTrackingProcessor(beats_per_bar=BEATS_PER_BAR, fps=FPS,
                                       min_bpm=MIN_BPM, max_bpm=MAX_BPM)
    print(f"WORKER madmom {version} numpy {np.__version__} jobs {len(jobs)}",
          flush=True)

    for i, job in enumerate(jobs):
        audio, out = job["audio"], job["out"]
        t0 = time.time()
        try:
            act = rnn(audio)
            beats = dbn(act)
            res = {
                "ok": True,
                "audio": audio,
                "beats": [[round(float(t), 4), int(b)] for t, b in beats],
                "fps": FPS, "beats_per_bar": BEATS_PER_BAR,
                "min_bpm": MIN_BPM, "max_bpm": MAX_BPM,
                "madmom": str(version),
                "secs": round(time.time() - t0, 2),
            }
            status = "ok"
        except Exception as exc:                       # noqa: BLE001
            res = {"ok": False, "audio": audio,
                   "error": f"{type(exc).__name__}: {exc}",
                   "traceback": traceback.format_exc()[-2000:],
                   "secs": round(time.time() - t0, 2)}
            status = "err"
        tmp = out + ".tmp"
        os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(res, f)
        os.replace(tmp, out)
        print(f"JOB {i} {status} {res['secs']}s {os.path.basename(audio)}",
              flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
