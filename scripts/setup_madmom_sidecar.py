"""
setup_madmom_sidecar.py - build (or verify) the madmom sidecar venv.

madmom is the beat-grid REFEREE for SongBrain (R3): the cached beat_this grids
were built with `dbn=False` because beat_this's DBN post-processor imports
madmom, which was believed uninstallable. It is installable - just not in the
main venv, because madmom's compiled extensions need numpy<2 while the main
venv is on numpy 2.x for torch/librosa. So it lives in its own interpreter and
is driven over a subprocess boundary by songbrain/grids.py.

The recipe below is the one R3 MEASURED to work on this box (py3.12.9, Windows):

    python -m venv .venv-mm
    pip install "numpy==1.26.4" "scipy<1.14" "setuptools<81" Cython
    pip install --no-build-isolation git+https://github.com/CPJKU/madmom.git

Every pin is load-bearing:
  numpy==1.26.4   madmom's C extensions are built against the numpy 1.x ABI.
  scipy<1.14      scipy 1.14+ requires numpy>=2 and would drag numpy forward.
  setuptools<81   madmom still imports pkg_resources, removed in setuptools 81.
  Cython          needed at build time, and...
  --no-build-isolation   ...pip's isolated build env would not have it, and
                  would also resolve its own (numpy 2.x) build requirements.
  git master      the 0.16.1 PyPI release dies on py3.12 with
                  `cannot import name 'MutableSequence' from 'collections'`.

This venv is a maintenance liability by construction (unreleased git master,
pinned deps, needs a C toolchain). It is deliberately isolated: nothing in the
main venv imports madmom, and a `pip install -U` in here will break it.

Usage:
    python scripts/setup_madmom_sidecar.py            # build if missing
    python scripts/setup_madmom_sidecar.py --check    # verify only, no build
    python scripts/setup_madmom_sidecar.py --force    # rebuild from scratch
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
VENV = ROOT / ".venv-mm"
MARKER = VENV / "songbrain_sidecar_ok.txt"

PINS = ["numpy==1.26.4", "scipy<1.14", "setuptools<81", "Cython"]
MADMOM_URL = "git+https://github.com/CPJKU/madmom.git"

# Smoke test run INSIDE the sidecar: constructing the DBN processor is what
# grids.py actually needs, and it is also what fails loudly on an ABI mismatch.
VERIFY_SRC = (
    "import numpy, madmom;"
    "from madmom.features.downbeats import ("
    "RNNDownBeatProcessor, DBNDownBeatTrackingProcessor);"
    "p = DBNDownBeatTrackingProcessor(beats_per_bar=[4], fps=100,"
    " min_bpm=70, max_bpm=200);"
    "print('OK madmom', madmom.__version__, 'numpy', numpy.__version__)"
)


def venv_python(venv: Path) -> Path:
    """Interpreter path inside a venv (Windows layout first, POSIX fallback)."""
    win = venv / "Scripts" / "python.exe"
    return win if win.exists() else venv / "bin" / "python"


def run(cmd: list[str], what: str) -> bool:
    print(f"  $ {' '.join(str(c) for c in cmd)}", flush=True)
    t0 = time.time()
    try:
        r = subprocess.run(cmd, cwd=str(ROOT))
    except OSError as exc:
        print(f"  FAIL {what}: {exc}")
        return False
    dt = time.time() - t0
    if r.returncode != 0:
        print(f"  FAIL {what}: exit {r.returncode} after {dt:.0f}s")
        return False
    print(f"  ok   {what} ({dt:.0f}s)")
    return True


def verify(venv: Path = VENV) -> tuple[bool, str]:
    """Return (ok, message). Does not build anything."""
    py = venv_python(venv)
    if not py.exists():
        return False, f"no interpreter at {py}"
    try:
        r = subprocess.run([str(py), "-c", VERIFY_SRC],
                           capture_output=True, text=True, timeout=300)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return False, f"verify failed to run: {exc}"
    out = (r.stdout or "").strip() or (r.stderr or "").strip()
    return r.returncode == 0, out.replace("\r", "")


def build(force: bool) -> int:
    if force and VENV.exists():
        print(f"removing {VENV}")
        shutil.rmtree(VENV, ignore_errors=True)

    ok, msg = verify()
    if ok and not force:
        print(f"sidecar already good: {msg}")
        MARKER.write_text(msg + "\n", encoding="utf-8")
        return 0

    py = venv_python(VENV)
    if not py.exists():
        if not run([sys.executable, "-m", "venv", str(VENV)], "create venv"):
            return 1
    py = venv_python(VENV)
    if not py.exists():
        print(f"FAIL: venv created but {py} is missing")
        return 1

    pip = [str(py), "-m", "pip", "--disable-pip-version-check"]
    if not run(pip + ["install", "-U", "pip", "wheel"], "bootstrap pip"):
        return 1
    if not run(pip + ["install"] + PINS, "install pinned build deps"):
        return 1
    # --no-build-isolation is mandatory: with isolation pip builds madmom in a
    # throwaway env that has neither our Cython nor our numpy 1.26 pin.
    if not run(pip + ["install", "--no-build-isolation", MADMOM_URL],
               "install madmom (git master)"):
        return 1

    ok, msg = verify()
    print("-" * 68)
    if not ok:
        print("SIDECAR VERIFY FAILED")
        print(msg)
        return 1
    print(f"SIDECAR OK: {msg}")
    MARKER.write_text(msg + "\n", encoding="utf-8")
    print(f"interpreter: {venv_python(VENV)}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="build/verify the madmom sidecar venv")
    ap.add_argument("--check", action="store_true",
                    help="verify only; never build (exit 1 if unusable)")
    ap.add_argument("--force", action="store_true",
                    help="delete and rebuild the sidecar venv")
    args = ap.parse_args()

    print(f"sidecar venv: {VENV}")
    if args.check:
        ok, msg = verify()
        print(("OK: " if ok else "UNUSABLE: ") + msg)
        return 0 if ok else 1
    return build(args.force)


if __name__ == "__main__":
    raise SystemExit(main())
