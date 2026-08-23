# docs/design/probes — the measurements behind RD-architecture.md

Every timing, size and byte-identity claim in `docs/design/RD-architecture.md`
§4 and §7 came from one of these. They are self-contained: each one resolves
the repo root from its own path, imports `logs/gate/wire_harness/wire_drive.py`
(the shipped gate render path) and measures against the real
`INZO - Overthinker` show. Re-run them before trusting a number.

```
.venv\Scripts\python.exe docs\design\probes\rd_timing.py
.venv\Scripts\python.exe docs\design\probes\rd_ckpt3.py
.venv\Scripts\python.exe docs\design\probes\rd_edit.py
.venv\Scripts\python.exe docs\design\probes\rd_mem.py
.venv\Scripts\python.exe docs\design\probes\rd_wire.py
```

All five print one JSON object and exit 0. They render only — nothing sends
Art-Net (`wire_drive` swaps in `FakeLink`), nothing writes a show file.

| probe | answers | runtime |
|---|---|---|
| `rd_timing.py` | how long a cold full render takes, and the CLI cost of `expand` / `laws` / `validate` | ~30 s |
| `rd_ckpt3.py` | **is a checkpoint-resumed render byte-identical to a straight-through one?** Checkpoints every 8 s across the whole show, then resumes at t = 16 / 64 / 120 / 184 / 240 s and compares laser bytes, mover dimmer, pan, tilt and ceiling gain. `all_identical` must be `true` | ~40 s |
| `rd_edit.py` | **the incremental-render claim.** Edits 9 laser `size` steps inside DROP 2, then renders that region two ways — full prefix on the edited show vs. an un-edited checkpoint with the edited show swapped in via `TimecodePlayer.seek(reassert=True)` — and diffs them. `lasers_identical` must be `true` | ~25 s |
| `rd_mem.py` | how big one checkpoint is (recursive deep-size, numpy-aware) | ~10 s |
| `rd_wire.py` | the frame-pack budget: per-array raw bytes, deflate bytes and ratio for lasers, movers, ceiling and triangle at full and downsampled resolution | ~30 s |

**`rd_ckpt3.py` and `rd_edit.py` are the two that matter.** They are the
evidence for the interactive edit loop, and RD-architecture §4.4 asks the app
to run the same assertion once per session. If either ever reports a
difference, the checkpoint optimisation is unsound on this tree and the
designer must fall back to prefix replay — see the first row of §9.

Note on the deepcopy registrations at the top of `rd_ckpt3.py`, `rd_edit.py`
and `rd_mem.py`: `Director` and `DMXShow` are `threading.Thread` subclasses and
carry locks, file handles and sockets. Registering those types as
`copy._deepcopy_atomic` is a **harness-side** change to the copier's dispatch
table — no engine code is touched, and the resumed render is byte-identical,
which is the whole point of measuring it rather than assuming it.
