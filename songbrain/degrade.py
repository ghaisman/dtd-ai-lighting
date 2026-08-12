"""Degradations that model a real DJ / loopback signal chain."""
import numpy as np, soxr
import scipy.signal as sig

SR = 8000

def varispeed(x, s):
    """Turntable-style: pitch AND tempo scale by s (s>1 = faster/higher)."""
    return soxr.resample(x, SR * s, SR, quality='HQ')

def timestretch(x, s):
    """Key-lock style: tempo scales by s, pitch preserved. Phase vocoder."""
    import torch, torchaudio
    n_fft, hop = 1024, 256
    t = torch.from_numpy(x.astype(np.float32))
    win = torch.hann_window(n_fft)
    spec = torch.stft(t, n_fft, hop, window=win, return_complex=True)
    phase_adv = torch.linspace(0, np.pi * hop, spec.shape[-2])[..., None]
    out = torchaudio.functional.phase_vocoder(spec[None], float(s), phase_adv)[0]
    y = torch.istft(out, n_fft, hop, window=win)
    return y.numpy()

def lowpass(x, fc):
    b, a = sig.butter(4, fc / (SR / 2), 'low')
    return sig.lfilter(b, a, x).astype(np.float32)

def highpass(x, fc):
    b, a = sig.butter(4, fc / (SR / 2), 'high')
    return sig.lfilter(b, a, x).astype(np.float32)

def gain(x, db):
    return (x * 10 ** (db / 20)).astype(np.float32)

def limiter(x, thr=0.5):
    """Crude master-bus limiting/clipping."""
    return np.tanh(x / thr).astype(np.float32) * thr

def blend(a, b, w):
    """Crossfade mix: w = weight of b."""
    n = min(len(a), len(b))
    return ((1 - w) * a[:n] + w * b[:n]).astype(np.float32)
