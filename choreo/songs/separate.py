"""Takes a song apart: drums, bass, vocals and everything else, then the drums into kick, snare, hats and toms.

    separate(sound)         [samples, 2] at 44.1 kHz -> {"drums": [samples, 2], "bass": ..., "vocals": ..., "other": ...}
    split_drums(drums)      -> {"kick": ..., "snare": ..., "hats": ..., "toms": ...}

Two neural networks do it, both free (MIT licence): Meta's HT-Demucs and inagoy's DrumSep as tuned for electronic
drums by Gridshift. They run in onnxruntime, which the show uses anyway, on the processor. They are fetched once.
"""
from __future__ import annotations

import hashlib
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

from listen.types import SR

CACHE = Path(os.environ.get("DTD_CACHE") or Path.home() / ".cache" / "dtd-lighting")
HUB = "https://huggingface.co/{}/resolve/{}/{}"
SONG = (HUB.format("StemSplitio/htdemucs-onnx", "d54ed9eb60e258ea82131c6ee14578628816456a", "htdemucs_fp16weights.onnx"),
        165612636, "d05c269d0178d2a72ad484b10b11dd370193fc923201c3b27a99f848745db70a")
DRUMS = (HUB.format("b33zy/drumsep-v2-onnx", "592d7cc503b4adb75b6a9ef5514fe6bbe40367d3", "drumsep_v2_w10_f16w.onnx"),
         168050967, "b05779ea756870f3fe359c63ac501dd12caf3b24d66237b1404bb4dd5b32839a")
STEMS = ("drums", "bass", "other", "vocals")            # in the order the networks give them
PARTS = ("kick", "snare", "hats", "toms")
N, N_DRUMS = 343980, 441000                             # samples they take at a time
FFT, STEP = 4096, 1024                                  # DrumSep wants its spectrum made for it
SILENT = 1e-4


def fetch(what, say=print, folder=None):
    """The file, from the cache or the internet. what: (address, bytes, sha256)"""
    url, size, want = what
    to = (folder or CACHE) / url.rsplit("/", 1)[1]
    if to.exists() and to.stat().st_size == size:
        return to
    import requests
    to.parent.mkdir(parents=True, exist_ok=True)
    part, digest, got, shown = to.with_suffix(f".{os.getpid()}.part"), hashlib.sha256(), 0, 0
    try:
        with requests.get(url, stream=True, timeout=20) as r, open(part, "wb") as f:
            r.raise_for_status()
            for piece in r.iter_content(1 << 20):
                f.write(piece)
                digest.update(piece)
                got += len(piece)
                if got * 10 // size > shown and size > 1e7:
                    shown = got * 10 // size
                    say(f"  fetching {to.name}: {got / 1e6:.0f} of {size / 1e6:.0f} MB")
        if digest.hexdigest() != want:
            raise OSError(f"{to.name} did not arrive as expected")
        part.replace(to)
    finally:
        part.unlink(missing_ok=True)
    return to


def threads():
    """The fast cores: a Mac's slow ones hold the others up."""
    try:
        return int(subprocess.run(["sysctl", "-n", "hw.perflevel0.physicalcpu"], capture_output=True, text=True, check=True).stdout)
    except (OSError, ValueError, subprocess.SubprocessError):
        return max(1, min(8, int(os.environ.get("OMP_NUM_THREADS") or (os.cpu_count() or 2) // 2)))


def _open(path):
    import onnxruntime as ort
    o = ort.SessionOptions()
    o.intra_op_num_threads = threads()
    o.enable_cpu_mem_arena = False                      # 1.4 GB instead of 2.1, for little time
    o.log_severity_level = 3
    # working out the constants beforehand would take 6.5 GB for a moment, and saves nothing
    return ort.InferenceSession(str(path), o, providers=["CPUExecutionProvider"], disabled_optimizers=["ConstantFolding"])


def _in_pieces(x, size, run, count, say, name):
    """run(piece [2, size]) -> [count, 2, size], over the whole sound [samples, 2] with overlap."""
    n, step = len(x), size - size // 4
    fade = np.minimum(np.arange(1, size + 1), np.arange(size, 0, -1)) / (size // 4)
    fade = np.clip(fade, 0, 1).astype(np.float32)
    out, weight = np.zeros((count, 2, n), np.float32), np.zeros(n, np.float32)
    starts, shown = range(0, max(1, n - size // 4), step), 0
    for k, a in enumerate(starts):
        piece = x[a:a + size].T
        m = piece.shape[1]
        if np.abs(piece).max(initial=0) > SILENT:
            y = run(np.pad(piece, ((0, 0), (0, size - m))).astype(np.float32))
            if not np.isfinite(y).all():
                raise ArithmeticError("the network gave nonsense")
            out[:, :, a:a + m] += y[:, :, :m] * fade[:m]
        weight[a:a + m] += fade[:m]
        if (k + 1) * 4 // len(starts) > shown:
            shown = (k + 1) * 4 // len(starts)
            say(f"  {name}: {shown * 25}%")
    out /= weight
    lost = float(np.sqrt(np.mean((out.sum(0) - x.T) ** 2)) / max(1e-9, np.sqrt(np.mean(x ** 2))))
    if lost > 0.35:                                     # the parts have to add up to the whole
        raise ArithmeticError(f"the parts are not the whole ({lost:.2f})")
    return out.transpose(0, 2, 1)


def separate(x, say=print):
    net = _open(fetch(SONG, say))
    return dict(zip(STEMS, _in_pieces(x, N, lambda p: net.run(["stems"], {"mix": p[None]})[0][0], 4, say, "taking it apart")))


def split_drums(x, say=print):
    from scipy.fft import irfft, rfft
    net = _open(fetch(DRUMS, say))
    win = np.hanning(FFT + 1)[:-1].astype(np.float32)
    frames, pad = -(-N_DRUMS // STEP), STEP // 2 * 3

    def spectrum(p):
        """[2, samples] -> [4, 2048, frames]: as Demucs makes it, without the highest frequency"""
        p = np.pad(p, ((0, 0), (pad, pad + frames * STEP - N_DRUMS)), "reflect")
        p = np.pad(p, ((0, 0), (FFT // 2, FFT // 2)), "reflect")
        w = np.lib.stride_tricks.sliding_window_view(p, FFT, 1)[:, ::STEP][:, 2:2 + frames]
        z = rfft(w * win, axis=2)[:, :, :-1].transpose(0, 2, 1) / np.sqrt(FFT)
        return np.stack([z[0].real, z[0].imag, z[1].real, z[1].imag]).astype(np.float32)

    def sound(s):
        """and back: [4, 2048, frames] -> [2, samples]"""
        z = np.zeros((2, frames, FFT // 2 + 1), np.complex64)
        z[0, :, :-1], z[1, :, :-1] = (s[0] + 1j * s[1]).T, (s[2] + 1j * s[3]).T
        w = irfft(z, FFT, axis=2) * win * np.sqrt(FFT)
        total = (frames + 5) * STEP + FFT
        out, norm = np.zeros((2, total), np.float32), np.zeros(total, np.float32)
        for k in range(frames):
            a = (k + 2) * STEP
            out[:, a:a + FFT] += w[:, k]
            norm[a:a + FFT] += win ** 2
        a = FFT // 2 + pad
        return out[:, a:a + N_DRUMS] / np.maximum(norm[a:a + N_DRUMS], 1e-3)

    def run(p):
        f, t = net.run(["freq_out", "time_out"], {"mix": p[None], "mag": spectrum(p)[None]})
        return np.stack([sound(s) for s in f[0]]) + t[0]
    return dict(zip(PARTS, _in_pieces(x, N_DRUMS, run, 4, say, "the drums")))


if __name__ == "__main__":
    import soundfile as sf                              # for trying it out: a file in, eight files out
    x, rate = sf.read(sys.argv[1], dtype="float32", always_2d=True)
    assert rate == SR
    s = separate(np.repeat(x, 2, 1)[:, :2] if x.shape[1] == 1 else x[:, :2])
    for name, y in (s | split_drums(s["drums"])).items():
        sf.write(f"{Path(sys.argv[2]) / name}.wav", y, SR)
