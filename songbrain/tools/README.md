# songbrain/tools — measurement harnesses (not part of the show)

These are the harnesses that produced R2's numbers. Nothing in `songbrain/`
proper imports them, and the live path never touches them; they are kept
because every fingerprint constant in `fp.py` is a *measurement*, and a
measurement you cannot re-run is a guess with a nice docstring.

| file | what it measures |
|---|---|
| `degrade.py` | the degradation models: EQ moves, limiter, gain, varispeed vs key-lock tempo shift, crossfades |
| `eval3.py` | clean identification accuracy and position error vs clip length |
| `eval4.py` | robustness sweeps (lowpass/highpass/limiter/gain) and tempo-shift recovery |
| `eval5.py` | impostor / false-lock safety on unindexed audio — the 0/124 number |
| `bench.py` | per-stage CPU cost of the SEARCH and TRACK paths |
| `simset.py` | end-to-end DJ-set simulation through `SongLock` (lock latency, wrong-repeat locks) |

Run them from the repo root with the main venv, e.g.

    .venv/Scripts/python.exe songbrain/tools/eval5.py

They expect an index built by `python -m songbrain.build_db`.

Two of R2's open items live here rather than in the module docstrings, because
they are re-measurements, not code changes:

* **Key-lock retention is the biggest unverified number.** It was proxied with
  WSOLA (38% vote retention) and phase vocoders (6-9%); real Serato/rekordbox
  key lock could land anywhere in that spread. Record 60 s of loopback at +6%
  with key lock ON and again OFF and run it through `simset.py`.
* **The continuity guard against wrong-repeat locks is designed but not
  measured.** `simset.py` is where that measurement goes.
