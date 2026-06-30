"""
beatnet.align — snap hand labels onto the real audio transient.

When you tap along to a track you are not on the beat: there's audio-output
latency, then human reaction time (typically +50–200 ms, but anticipation can
push it negative), then keypress/WebSocket latency. Left uncorrected, the net
would learn to predict onsets *late and smeared* — the worst possible target.

Fix: for each tapped kick/hat, search a short window of the matching band's
spectral flux and snap the label to the strongest transient inside it. The
window (±~160 ms) is wide enough to absorb reaction time yet narrower than a
half-beat at club tempos, so a kick can't accidentally snap onto its neighbour.

The band flux here is the mel-domain analogue of soundserver's
SpectralFluxOnsetDetector: half-wave-rectified, summed over the band's mel bins.
"""
from __future__ import annotations

import numpy as np

import config as cfg
from .features import MelExtractor


def band_flux(melgram: np.ndarray, bins: np.ndarray) -> np.ndarray:
    """Half-wave-rectified spectral flux summed over `bins` → [n_frames]."""
    if melgram.shape[0] == 0 or bins.size == 0:
        return np.zeros(melgram.shape[0], dtype=np.float32)
    sub = melgram[:, bins]
    diff = np.diff(sub, axis=0, prepend=sub[:1])
    return np.maximum(0.0, diff).sum(axis=1).astype(np.float32)


def snap_frames(flux: np.ndarray, frames: list[int], window: int) -> list[int]:
    """Pull each frame onto the argmax of `flux` within ±window frames."""
    n = flux.shape[0]
    out: list[int] = []
    for f in frames:
        lo = max(0, f - window)
        hi = min(n, f + window + 1)
        if hi <= lo:
            out.append(int(np.clip(f, 0, max(0, n - 1))))
            continue
        out.append(lo + int(np.argmax(flux[lo:hi])))
    return out


def align_session(melgram: np.ndarray, extractor: MelExtractor,
                  kick_times: list[float], hat_times: list[float],
                  window_ms: float = 160.0) -> dict[str, list[int]]:
    """
    Convert tapped event *times* into snapped frame indices.

    Returns {"kick": [...], "hat": [...]} as sorted, de-duplicated frame lists.
    """
    n_frames = melgram.shape[0]
    window = max(1, int(round(window_ms / 1000.0 * extractor.sr / extractor.hop)))

    kick_flux = band_flux(melgram, extractor.band_bins(cfg.KICK_FREQ_LO,
                                                       cfg.KICK_FREQ_HI))
    hat_flux = band_flux(melgram, extractor.band_bins(cfg.HAT_FREQ_LO,
                                                      cfg.HAT_FREQ_HI))

    kick_frames = [extractor.time_to_frame(t) for t in kick_times]
    hat_frames = [extractor.time_to_frame(t) for t in hat_times]

    snapped_kick = snap_frames(kick_flux, kick_frames, window)
    snapped_hat = snap_frames(hat_flux, hat_frames, window)

    def clean(frames: list[int]) -> list[int]:
        return sorted({int(np.clip(f, 0, max(0, n_frames - 1))) for f in frames})

    return {"kick": clean(snapped_kick), "hat": clean(snapped_hat)}
