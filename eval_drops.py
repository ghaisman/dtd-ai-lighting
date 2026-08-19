"""
eval_drops.py — eval_drops-v2: the acceptance gate for drop detection.

WHAT CHANGED FROM v1 (2026-08-14, docs/DROP_DETECTION_PLAN.md Phase 1)
----------------------------------------------------------------------
v1 scored the structure tracker against the operator's *hand taps*. R3 measured
those at sd 3.83 s with three taps per drop and one negative offset — they
cannot define timing, and scoring against them is what produced the "the
detector fires 3-10 s late" belief. Hand taps mark the RISER CREST; the objective
event is the BASS SLAM, which lands a library-wide median 2.4 s later.

v2 therefore:
  * takes truth from `training_data/*/songbrain.json` `drops[]` with
    `confidence == "high"` — 946 slams from the R3-calibrated offline detector.
    Hand taps survive only as a separate sanity print.
  * is SPLIT-AWARE. `models/beatnet.pt` carries `val_sessions`; the NN drop head
    trained on everything else. Train and held-out are scored and printed
    SEPARATELY and the harness refuses to blend them — every in-sample NN number
    is inflated (F1 0.76 in-sample vs 0.49 held out), and `logs/eval_cache` is
    NOT a valid NN gate set because 11 of its 12 songs were trained on.
  * scores BOTH detectors on the same songs: an offline replay of `structure.py`
    (fire times are bit-identical to the live analyzer's `is_drop`) and the NN
    drop head, plus the causal loud-gate variants in front of each.
  * reports P / R / F1 / FP-per-MINUTE / median latency vs the slam, and a
    PAIRED BOOTSTRAP dF1 with a 95% CI against the heuristic baseline. FP/min is
    the number that matters most: §1.7 of the plan prices one false fire at a
    ~90 s bogus sustained arc.
  * writes `logs/eval_drops_v2.json` — the machine-readable gate artifact.

Matching window: a fire counts for a slam if it lands in [slam-4 s, slam+10 s],
greedy nearest, one fire per slam. The asymmetry is deliberate — the detector may
anticipate up to a bar, and a fire inside the drop's first phrase is still "that
drop".

SPEED: the per-frame Python FFT of the prototype took 170 s for 36 songs. This
version frames the signal once with `sliding_window_view` and calls a STRIDED
`np.fft.rfft` over blocks of frames, then reduces to the 16 log-spaced bands with
one matrix multiply. Signals are cached per song under `logs/eval_drops_cache/`,
keyed by feature params + model mtime, so re-scoring a config change costs only
the (cheap, pure-Python) StructureTracker replay.

Usage:
    python eval_drops.py                      # full split-aware run + JSON
    python eval_drops.py --limit 6            # smoke run
    python eval_drops.py --train-limit 0      # held-out only (faster)
    python eval_drops.py --refresh            # ignore the signal cache
    python eval_drops.py --taps               # + hand-tap sanity print
"""
from __future__ import annotations

import argparse
import glob
import hashlib
import json
import os
import sys
import time

import numpy as np

import config as cfg

# Windows consoles/redirects default to cp1252; song titles are UTF-8.
if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.abspath(__file__))
CACHE_DIR = os.path.join(ROOT, "logs", "eval_drops_cache")
JSON_OUT = os.path.join(ROOT, "logs", "eval_drops_v2.json")

SR = cfg.SAMPLE_RATE
HOP = cfg.HOP_SIZE
NFFT = cfg.FFT_CHUNK
NB = cfg.FFT_BANDS
FPS = SR / HOP

# The match window (plan §1.1). Early tolerance is a bar; late tolerance is the
# drop's first phrase.
EARLY, LATE = 4.0, 10.0

CACHE_VERSION = 2

# The acceptance candidate: whatever config.py currently asks the live analyzer
# to publish on the drop bus.
SHIPPED = "SHIPPED (config.py as it stands)"


# ──────────────────────────────────────────────────────────────────────
# Signal replay — the expensive half, cached
# ──────────────────────────────────────────────────────────────────────
def _band_matrix() -> np.ndarray:
    """[NB, n_bins] row-normalised mean over each log-spaced band — one matmul
    replaces the per-frame `sp[mask].mean()` loop."""
    edges = np.logspace(np.log10(40), np.log10(20000), NB + 1)
    freqs = np.fft.rfftfreq(NFFT, d=1.0 / SR)
    W = np.zeros((NB, freqs.size), dtype=np.float32)
    for b in range(NB):
        m = (freqs >= edges[b]) & (freqs < edges[b + 1])
        if m.any():
            W[b, m] = 1.0 / float(m.sum())
    return W


_W = _band_matrix()
_WIN = np.hanning(NFFT).astype(np.float32)


def band_signals(audio: np.ndarray, block: int = 1024) -> dict:
    """Reconstruct the analyzer's per-frame raw band sums + RMS.

    `AudioAnalyzer._process` keeps a rolling FFT_CHUNK buffer and emits one
    frame per HOP: frame i is the rfft of the most recent NFFT samples, front
    zero-padded exactly like a freshly started analyzer. Framing that with
    `sliding_window_view` and running the rfft over BLOCKS of frames is the same
    arithmetic at ~100x the speed of the per-frame Python loop.
    """
    a = np.ascontiguousarray(audio, dtype=np.float32)
    n = len(a) // HOP
    if n <= 0:
        return dict(n=0)
    pad = np.concatenate([np.zeros(NFFT, np.float32), a])
    win = np.lib.stride_tricks.sliding_window_view(pad, NFFT)
    # frame i = pad[(i+1)*HOP : (i+1)*HOP + NFFT]
    frames = win[HOP:HOP * (n + 1):HOP]
    low = np.empty(n, np.float64)
    high = np.empty(n, np.float64)
    rms = np.empty(n, np.float64)
    for i0 in range(0, n, block):
        i1 = min(n, i0 + block)
        chunk = frames[i0:i1]
        sp = np.abs(np.fft.rfft(chunk * _WIN, n=NFFT, axis=1)).astype(np.float32)
        rb = sp @ _W.T                                  # [blk, NB] band means
        low[i0:i1] = rb[:, 0:3].sum(axis=1)
        high[i0:i1] = rb[:, 10:16].sum(axis=1)
        rms[i0:i1] = np.sqrt(np.mean(chunk.astype(np.float64) ** 2, axis=1))
    return dict(n=n, low=low, high=high, rms=rms)


class _Net:
    """The checkpoint, loaded once: kick/hat onsets for the tracker's
    `any_onset`, and the drop head's per-frame probability."""

    def __init__(self, path: str) -> None:
        import torch
        from beatnet.features import MelExtractor
        from beatnet.model import BeatTCN
        self._torch = torch
        ck = torch.load(path, map_location="cpu", weights_only=False)
        hp = ck["hparams"]
        self.model = BeatTCN(n_mels=ck["feature"]["n_mels"],
                             channels=hp["channels"], n_blocks=hp["n_blocks"],
                             kernel=hp["kernel"], n_out=hp["n_out"],
                             drop_head=hp["drop_head"])
        self.model.load_state_dict(ck["model_state"])
        self.model.eval()
        self.mean = np.asarray(ck["norm"]["mean"], np.float32)[None, :, None]
        self.std = np.asarray(ck["norm"]["std"], np.float32)[None, :, None]
        self.ext = MelExtractor.from_params(ck["feature"])
        self.ck = ck
        self.val_sessions = list(ck.get("val_sessions") or [])
        self.thresholds = dict(ck.get("thresholds") or {})
        self.trained_at = ck.get("trained_at", "?")
        self.has_drop = bool(hp.get("drop_head"))

    def probs(self, audio: np.ndarray) -> np.ndarray:
        mel = self.ext.melgram_from_audio(np.ascontiguousarray(audio,
                                                               np.float32)).T
        x = (mel[None].astype(np.float32) - self.mean) / self.std
        with self._torch.no_grad():
            logits = self.model(self._torch.from_numpy(x))[0].numpy()
        return 1.0 / (1.0 + np.exp(-logits))


def _cache_key(net: _Net) -> str:
    stamp = json.dumps([CACHE_VERSION, SR, HOP, NFFT, NB,
                        net.ck["feature"], net.trained_at,
                        cfg.NN_KICK_REFRACTORY_S, cfg.NN_HAT_REFRACTORY_S],
                       sort_keys=True, default=str)
    return hashlib.sha1(stamp.encode()).hexdigest()[:12]


def replay(lib, net: _Net, sid: str, key: str, refresh: bool) -> dict | None:
    """Per-song signals the detectors need. Cached — everything here is
    config-INDEPENDENT, so a threshold change re-scores for free."""
    path = os.path.join(CACHE_DIR, f"{sid}.{key}.npz")
    if not refresh and os.path.isfile(path):
        try:
            d = np.load(path)
            return {k: d[k] for k in d.files}
        except Exception:
            pass
    audio = lib.load_audio(sid)
    if audio is None:
        return None
    sig = band_signals(audio)
    if not sig.get("n"):
        return None
    from beatnet.dataset import peak_pick
    prob = net.probs(audio)
    m = min(int(sig["n"]), prob.shape[1])
    kick = np.zeros(m, bool)
    hat = np.zeros(m, bool)
    for j in peak_pick(prob[0, :m], net.thresholds.get("kick", 0.5),
                       max(1, int(cfg.NN_KICK_REFRACTORY_S * FPS))):
        kick[j] = True
    if prob.shape[0] > 1:
        for j in peak_pick(prob[1, :m], net.thresholds.get("hat", 0.5),
                           max(1, int(cfg.NN_HAT_REFRACTORY_S * FPS))):
            hat[j] = True
    drop_prob = (prob[2, :m] if (net.has_drop and prob.shape[0] > 2)
                 else np.zeros(m, np.float32))
    out = dict(
        low=sig["low"][:m].astype(np.float32),
        high=sig["high"][:m].astype(np.float32),
        rms=sig["rms"][:m].astype(np.float32),
        kick=kick, hat=hat,
        drop_prob=drop_prob.astype(np.float32),
        low_db=(10.0 * np.log10(sig["low"][:m] + 1e-9)).astype(np.float32),
        dur=np.float32(len(audio) / SR),
    )
    os.makedirs(CACHE_DIR, exist_ok=True)
    np.savez_compressed(path, **out)
    return out


# ──────────────────────────────────────────────────────────────────────
# Detectors
# ──────────────────────────────────────────────────────────────────────
def heuristic_fires(sig: dict, attack_db: float | None) -> list[float]:
    """Offline replay of `structure.py`, which is what the live analyzer runs.

    `attack_db` overrides STRUCT_DROP_ATTACK_DB for this replay (None = whatever
    config says; 0.0 = gate off = the pre-Phase-2 detector verbatim). Older
    trackers with no gate parameter simply ignore it.
    """
    from structure import StructureTracker
    try:
        st = StructureTracker(FPS, attack_db=attack_db)
    except TypeError:                       # pre-Phase-2 tracker
        st = StructureTracker(FPS)
    dt = 1.0 / FPS
    low, high, rms = sig["low"], sig["high"], sig["rms"]
    kick, hat = sig["kick"], sig["hat"]
    out: list[float] = []
    for i in range(low.shape[0]):
        k = bool(kick[i])
        if st.update(float(low[i]), float(high[i]), float(rms[i]),
                     k or bool(hat[i]), k, dt):
            out.append(i / FPS)
    return out


def nn_fires(prob: np.ndarray, thr: float, refr: float,
             mode: str = "peak") -> list[float]:
    """Fire times from the drop head.

    "peak" mirrors `beatnet/infer.py::_peak` — the LIVE decoder: fire on the
    previous frame once it is seen to be a local max over threshold, past the
    refractory. "edge" is the rising-threshold picker the plan's prototype used;
    kept so this harness reproduces the plan's published table.
    """
    p = np.asarray(prob, np.float64)
    n = p.shape[0]
    out: list[float] = []
    last = -1e9
    if mode == "edge":
        over = p >= thr
        rising = over & ~np.concatenate(([False], over[:-1]))
        for i in np.flatnonzero(rising):
            t = i / FPS
            if t - last >= refr:
                out.append(t)
                last = t
        return out
    for i in range(1, n - 1):
        if p[i] < thr:
            continue
        if p[i] >= p[i - 1] and p[i] >= p[i + 1]:
            t = i / FPS
            if t - last >= refr:
                out.append(t)
                last = t
    return out


def attack_db_at(sig: dict, t: float,
                 pre: tuple[float, float] = (2.5, 0.3),
                 post: float = 0.5) -> float:
    """Causal attack-normalized low-band jump at `t` — the gate that generalizes
    (plan §1.5): a difference the music makes, not a level the mix sits at."""
    ldb = sig["low_db"]
    n = ldb.shape[0]
    a0, a1 = max(0, int((t - pre[0]) * FPS)), max(1, int((t - pre[1]) * FPS))
    b0 = min(n - 1, int((t + 0.05) * FPS))
    b1 = min(n, int((t + 0.05 + post) * FPS))
    if a1 <= a0 or b1 <= b0:
        return -99.0
    return float(ldb[b0:b1].mean() - ldb[a0:a1].mean())


def gate_fires(sig: dict, fires, min_db: float) -> list[float]:
    """Apply the attack gate to a fire list AND pay its latency.

    `structure.AttackGate` cannot publish until the post window exists, so a
    confirmed fire lands POST_S + 0.05 s after the candidate. Modelling that
    here is what keeps the harness's median-latency column (gate G5) honest —
    a post-filter that kept the original timestamp would understate the shipped
    detector's lateness by half a second.
    """
    if not min_db or min_db <= 0.0:
        return list(fires)
    pre = tuple(getattr(cfg, "STRUCT_DROP_ATTACK_PRE_S", (2.5, 0.3)))
    post = float(getattr(cfg, "STRUCT_DROP_ATTACK_POST_S", 0.5))
    lag = 0.05 + post
    return [t + lag for t in fires
            if attack_db_at(sig, t, pre, post) >= min_db]


def drop_conf(sig: dict, fire_t: float, lag: float,
              ripen_s: float = 1.0) -> float:
    """The confidence the DIRECTOR actually sees for a fire at `fire_t`.

    `soundserver` latches the firing frame's probability and then keeps a
    running max for DROP_CONF_WINDOW_S of wall time; the Director may act on it
    only while the burst lasts, so `ripen_s` is deliberately the SHORTEST burst
    any profile has (1.2 s) rounded down — a conservative floor on the band.
    The attack interlock's `lag` is a blind spot: the analyzer does not publish
    (and so does not start accumulating) until the confirm lands.

    This matters because the firing frame's own probability separates nothing —
    at threshold 0.99 it never even reaches 0.995 — while the peak the run goes
    on to reach splits the fires into 0.63 and 0.81 precision. The plan's
    prototype banded on the peak over the 4 s AFTER the fire; this is the causal
    version of that number.
    """
    p = sig["drop_prob"]
    n = p.shape[0]
    pick = max(0, min(n - 1, int((fire_t - lag) * FPS)))
    i0 = max(0, min(n, int(fire_t * FPS)))
    i1 = max(i0, min(n, int((fire_t + ripen_s) * FPS)))
    conf = float(p[pick])
    if i1 > i0:
        conf = max(conf, float(p[i0:i1].max()))
    return conf


def rolling_pct(x: np.ndarray, win_s: float, q: float) -> np.ndarray:
    """Causal trailing percentile on a 4 Hz grid (what a live ring buffer would
    give). Kept because the plan REJECTS it — it looks excellent in-sample and
    collapses held out, and that failure has to stay visible in the harness."""
    step = max(1, int(FPS / 4))
    xs = np.asarray(x, np.float64)[::step]
    w = max(2, int(win_s * 4))
    out = np.empty_like(xs)
    for i in range(xs.shape[0]):
        out[i] = np.percentile(xs[max(0, i - w):i + 1], q)
    return np.repeat(out, step)[:x.shape[0]]


def roll_ok(sig: dict, t: float, roll: np.ndarray, delta: float) -> bool:
    n = sig["low_db"].shape[0]
    i = int(t * FPS)
    ref = float(roll[max(0, i - int(2.0 * FPS))])
    i0, i1 = max(0, int((t + 0.1) * FPS)), min(n, int((t + 0.6) * FPS))
    post = float(sig["low_db"][i0:i1].mean()) if i1 > i0 else -200.0
    return post >= ref - delta


# ──────────────────────────────────────────────────────────────────────
# Scoring
# ──────────────────────────────────────────────────────────────────────
def match(fires: list[float], slams: list[float],
          early: float = EARLY, late: float = LATE):
    """Greedy nearest, one fire per slam. Returns (pairs, fp_idx, fn_idx) where
    pairs are (fire_i, slam_i, latency)."""
    used_t: set[int] = set()
    used_f: set[int] = set()
    pairs = []
    for fi in sorted(range(len(fires)), key=lambda i: fires[i]):
        best, bd = None, 1e9
        for ti, tt in enumerate(slams):
            if ti in used_t:
                continue
            dl = fires[fi] - tt
            if -early <= dl <= late and abs(dl) < bd:
                best, bd = ti, abs(dl)
        if best is not None:
            used_t.add(best)
            used_f.add(fi)
            pairs.append((fi, best, fires[fi] - slams[best]))
    return (pairs,
            [i for i in range(len(fires)) if i not in used_f],
            [i for i in range(len(slams)) if i not in used_t])


def score(songs: list[dict], fire_fn) -> dict:
    """P / R / F1 / FP-per-min / median latency + the per-song vector the paired
    bootstrap resamples."""
    tp = fp = fn = nf = 0
    lat: list[float] = []
    per = []
    worst = ("", 0)
    for s in songs:
        ft = fire_fn(s)
        nf += len(ft)
        pairs, ufp, ufn = match(ft, s["slams"])
        tp += len(pairs)
        fp += len(ufp)
        fn += len(ufn)
        lat += [p[2] for p in pairs]
        per.append((len(pairs), len(ufp), len(ufn), s["dur"] / 60.0))
        if len(ufp) > worst[1]:
            worst = (s["name"], len(ufp))
    P = tp / max(1, tp + fp)
    R = tp / max(1, tp + fn)
    F = 2 * P * R / max(1e-9, P + R)
    minutes = sum(s["dur"] for s in songs) / 60.0
    return dict(fires=nf, tp=tp, fp=fp, fn=fn,
                precision=P, recall=R, f1=F,
                fp_per_min=fp / max(1e-9, minutes),
                median_latency=(float(np.median(lat)) if lat else None),
                max_fp_one_song=worst[1], worst_song=worst[0],
                per_song=per)


def paired_bootstrap(base: dict, cand: dict, n: int = 2000, seed: int = 0):
    """Resample SONGS with replacement; both detectors see the same resample, so
    the CI is on the DIFFERENCE and song difficulty cancels."""
    a = np.array(base["per_song"], float)
    b = np.array(cand["per_song"], float)
    if a.shape != b.shape or a.shape[0] == 0:
        return None
    rng = np.random.default_rng(seed)
    df, dfp = np.empty(n), np.empty(n)
    for k in range(n):
        idx = rng.integers(0, a.shape[0], a.shape[0])
        sa, sb = a[idx].sum(axis=0), b[idx].sum(axis=0)
        mins = max(1e-9, sa[3])

        def f1(s):
            P = s[0] / max(1e-9, s[0] + s[1])
            R = s[0] / max(1e-9, s[0] + s[2])
            return 2 * P * R / max(1e-9, P + R)
        df[k] = f1(sb) - f1(sa)
        dfp[k] = (sb[1] - sa[1]) / mins
    return dict(d_f1=float(cand["f1"] - base["f1"]),
                ci95=[float(np.percentile(df, 2.5)),
                      float(np.percentile(df, 97.5))],
                p_gt0=float((df > 0).mean()),
                d_fp_per_min=float(cand["fp_per_min"] - base["fp_per_min"]),
                d_fp_ci95=[float(np.percentile(dfp, 2.5)),
                           float(np.percentile(dfp, 97.5))],
                n_resamples=n)


# ──────────────────────────────────────────────────────────────────────
# Detector stacks
# ──────────────────────────────────────────────────────────────────────
def build_stacks(nn_mode: str, nn_thr: float, nn_refr: float,
                 nn_attack: float):
    """(label, fire_fn) for everything the report scores.

    "BASELINE heuristic (raw, no gate)" is the pre-Phase-2 detector, verified
    bit-identical to the live analyzer by `--validate` — it is the acceptance
    gate's comparison point. "SHIPPED" is what config.py currently asks the live
    analyzer to publish: the drop bus has ONE owner, the trained head while it
    is armed and the heuristic otherwise. Their union is scored too, under
    "(rejected)", because that is the option this design rules out and the row
    is the receipt.
    """
    def heur_raw(s):
        return s["heur_raw"]

    def heur_cfg(s):
        return s["heur_cfg"]

    def nn(s, thr=nn_thr, refr=nn_refr, atk=nn_attack):
        return gate_fires(s, nn_fires(s["drop_prob"], thr, refr, nn_mode), atk)

    def union(s):
        """What soundserver would publish if BOTH detectors owned the bus.
        Scored so the decision to give the head exclusive ownership stays
        auditable — the plan rejected the hybrid and this row is the receipt."""
        return sorted(set(heur_cfg(s)) | set(nn(s)))

    stacks = [
        ("BASELINE heuristic (raw, no gate)", heur_raw),
        ("heuristic + attack>=4dB", lambda s: gate_fires(s, s["heur_raw"], 4.0)),
        ("heuristic + attack>=6dB", lambda s: gate_fires(s, s["heur_raw"], 6.0)),
        ("heuristic + attack>=8dB", lambda s: gate_fires(s, s["heur_raw"], 8.0)),
        ("heuristic + roll90p75-3dB",
         lambda s: [t for t in s["heur_raw"]
                    if roll_ok(s, t, s["roll90p75"], 3.0)]),
        ("heuristic + roll60p75-3dB",
         lambda s: [t for t in s["heur_raw"]
                    if roll_ok(s, t, s["roll60p75"], 3.0)]),
        ("heuristic AS CONFIGURED", heur_cfg),
    ]
    for thr, refr in ((0.95, 12.0), (0.97, 12.0), (0.98, 12.0),
                      (0.99, 16.0), (0.995, 16.0)):
        stacks.append((f"NN {thr}/{refr:.0f}",
                       lambda s, t=thr, q=refr: nn_fires(s["drop_prob"], t, q,
                                                         nn_mode)))
    stacks.append((f"NN {nn_thr}/{nn_refr:.0f} + attack>={nn_attack:.0f}dB", nn))
    stacks.append(("(rejected) union heur|NN on one bus", union))
    # The shipped bus has ONE owner: the head when it is armed, the heuristic
    # otherwise (soundserver._process). This row IS the acceptance candidate.
    stacks.append((SHIPPED, nn if nn_thr <= 1.0 else heur_cfg))
    return stacks


def graduated_bands(songs: list[dict], nn_mode: str, arc_thr: float,
                    thr: float, refr: float, attack: float):
    """Precision per confidence band — the evidence for the graduated response
    (plan option (e)). Only the top band may start a 90 s sustained arc, so its
    precision carries its own gate (>= 0.70).

    The band is the probability OF THE FRAME THAT FIRED, which is exactly what
    soundserver latches into `last_drop_conf` and the Director grades on. (The
    plan's prototype banded on the peak in the 4 s window after the fire; that
    is a different, slightly more generous number and not one the live path can
    know, because the 4 s have not happened yet.)"""
    rows = []
    minutes = sum(s["dur"] for s in songs) / 60.0
    lag = (0.0 if not attack or attack <= 0.0
           else 0.05 + float(getattr(cfg, "STRUCT_DROP_ATTACK_POST_S", 0.5)))
    # Mirror the Director exactly: below the arc threshold is SOFT, at or above
    # it is the full path. The lower band opens at 0 rather than at `thr` so a
    # fire whose ripened confidence rounds a frame under the firing threshold
    # still lands somewhere — every fire must be in exactly one band.
    for lo, hi in ((0.0, arc_thr), (arc_thr, 1.01)):
        tp = fp = nf = 0
        for s in songs:
            sel = []
            for t in gate_fires(s, nn_fires(s["drop_prob"], thr, refr,
                                            nn_mode), attack):
                if lo <= drop_conf(s, t, lag) < hi:
                    sel.append(t)
            nf += len(sel)
            pairs, ufp, _ = match(sel, s["slams"])
            tp += len(pairs)
            fp += len(ufp)
        rows.append(dict(band=[lo, hi], fires=nf, tp=tp, fp=fp,
                         precision=tp / max(1, tp + fp),
                         fires_per_min=nf / max(1e-9, minutes),
                         response="SOFT impact" if hi <= arc_thr + 1e-9
                         else "full arc"))
    return rows


# ──────────────────────────────────────────────────────────────────────
# Report
# ──────────────────────────────────────────────────────────────────────
def print_table(title: str, rows: list[tuple[str, dict]]) -> None:
    print(f"=== {title} ===")
    print(f"  {'detector':44} {'fire':>4} {'TP':>4} {'FP':>4} {'FN':>4} "
          f"{'P':>6} {'R':>6} {'F1':>6} {'FP/min':>7} {'medlat':>7} {'maxFP':>5}")
    for name, m in rows:
        ml = "  n/a " if m["median_latency"] is None else f"{m['median_latency']:+7.2f}"
        print(f"  {name:44} {m['fires']:4d} {m['tp']:4d} {m['fp']:4d} "
              f"{m['fn']:4d} {m['precision']:6.3f} {m['recall']:6.3f} "
              f"{m['f1']:6.3f} {m['fp_per_min']:7.2f} {ml} "
              f"{m['max_fp_one_song']:5d}")
    print()


def gates(held: dict, base: dict, cand: dict, boot, bands) -> list[dict]:
    """The plan's acceptance gates (§3), evaluated on held-out data only."""
    arc = bands[-1] if bands else None
    g = [
        dict(id="G1", rule="precision >= heuristic + 0.15",
             need=round(base["precision"] + 0.15, 3),
             got=round(cand["precision"], 3),
             ok=cand["precision"] >= base["precision"] + 0.15),
        dict(id="G2", rule="recall >= heuristic x 1.5",
             need=round(base["recall"] * 1.5, 3), got=round(cand["recall"], 3),
             ok=cand["recall"] >= base["recall"] * 1.5),
        dict(id="G3", rule="FP/min <= heuristic",
             need=round(base["fp_per_min"], 3),
             got=round(cand["fp_per_min"], 3),
             ok=cand["fp_per_min"] <= base["fp_per_min"] + 1e-9),
        dict(id="G4", rule="paired bootstrap dF1 CI excludes 0",
             need=0.95, got=(round(boot["p_gt0"], 3) if boot else None),
             ok=bool(boot and boot["p_gt0"] >= 0.95 and boot["ci95"][0] > 0)),
        dict(id="G5", rule="|median latency vs slam| <= 1.0 s", need=1.0,
             got=(round(cand["median_latency"], 3)
                  if cand["median_latency"] is not None else None),
             ok=bool(cand["median_latency"] is not None
                     and abs(cand["median_latency"]) <= 1.0)),
        dict(id="G6", rule="no held-out song with > 2 false fires", need=2,
             got=cand["max_fp_one_song"], ok=cand["max_fp_one_song"] <= 2),
        dict(id="G7", rule="gate set >= 30 songs and >= 90 high-conf slams",
             need="30/90", got=f"{held['songs']}/{held['slams']}",
             ok=held["songs"] >= 30 and held["slams"] >= 90),
        dict(id="ARC", rule="arc band precision >= 0.70 (only band that may "
                            "start a 90 s sustain)", need=0.70,
             got=(round(arc["precision"], 3) if arc else None),
             ok=bool(arc and arc["precision"] >= 0.70)),
    ]
    return g


def validate_replay(lib, net: _Net, key: str, refresh: bool,
                    n_songs: int = 6) -> list[dict]:
    """Prove the offline replay IS the live detector.

    `logs/eval_cache/*.npz` holds `is_drop` as the real `AudioAnalyzer`
    published it. Replaying `structure.py` with the gate forced off must
    reproduce those fire times exactly — if it does not, every heuristic number
    in this report is measuring something the room never does. (The NN half has
    no such witness: that is gate G8, and it needs a live sweep, not this.)

    A sweep taken while the drop head was ARMED cannot witness the heuristic at
    all — the head owns the bus there and `is_drop` is its fires, not the
    tracker's. Those caches are skipped rather than reported as mismatches.
    """
    out = []
    for f in sorted(glob.glob(os.path.join(ROOT, "logs", "eval_cache",
                                           "*.npz")))[:n_songs]:
        sid = os.path.basename(f)[:-4]
        try:
            d = np.load(f, allow_pickle=True)
            if "last_drop_conf" in d.files and float(
                    np.max(d["last_drop_conf"])) > 0.0:
                continue                     # NN-era sweep: not a witness
            cached = [round(float(i) / float(d["fps"]), 2)
                      for i in np.flatnonzero(d["is_drop"])]
        except Exception:
            continue
        sig = replay(lib, net, sid, key, refresh)
        if sig is None:
            continue
        rep = [round(t, 2) for t in heuristic_fires(sig, 0.0)]
        out.append(dict(session=sid, cached=cached, replay=rep,
                        identical=(cached == rep)))
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="eval_drops-v2 — drop-detection "
                                             "acceptance gate")
    ap.add_argument("--data-dir", default=cfg.TRAINING_DATA_DIR)
    ap.add_argument("--model", default=cfg.NN_MODEL_PATH)
    ap.add_argument("--limit", type=int, default=0,
                    help="cap held-out songs (0 = all)")
    ap.add_argument("--train-limit", type=int, default=36,
                    help="in-sample songs to score for contrast (0 = skip). "
                         "The checkpoint stores no train list, so this is a "
                         "deterministic sample of everything not held out.")
    ap.add_argument("--refresh", action="store_true",
                    help="recompute the signal cache")
    ap.add_argument("--nn-mode", choices=["peak", "edge"], default="peak",
                    help="peak = the live infer.py decoder; edge = the "
                         "rising-threshold picker the plan's prototype used")
    ap.add_argument("--bootstrap", type=int, default=2000)
    ap.add_argument("--taps", action="store_true",
                    help="print the hand-tap sanity comparison")
    ap.add_argument("--validate", action="store_true",
                    help="check the structure.py replay against the cached "
                         "live analyzer traces before scoring anything")
    ap.add_argument("--json", default=JSON_OUT)
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()

    import logging
    logging.disable(logging.INFO)
    from beatnet.library import Library

    model_path = os.path.join(ROOT, args.model)
    if not os.path.isfile(model_path):
        print(f"No checkpoint at {model_path}")
        return 1
    net = _Net(model_path)
    if not net.val_sessions:
        print("Checkpoint has no val_sessions — a split-aware eval is "
              "impossible and a blended number would be a lie. Refusing.")
        return 1
    if not net.has_drop:
        print("Checkpoint has no drop head; only the heuristic can be scored.")

    lib = Library(args.data_dir)
    key = _cache_key(net)
    val = set(net.val_sessions)

    # Truth: high-confidence artifact slams.
    avail = []
    for p in sorted(glob.glob(os.path.join(args.data_dir, "*",
                                           "songbrain.json"))):
        sid = os.path.basename(os.path.dirname(p))
        try:
            sb = json.load(open(p, encoding="utf-8"))
        except Exception:
            continue
        hi = [float(d["t"]) for d in (sb.get("drops") or [])
              if d.get("confidence") == "high"]
        if not hi:
            continue
        avail.append((sid, sb.get("name", sid), hi, sid in val))

    held_ids = [a for a in avail if a[3]]
    train_ids = [a for a in avail if not a[3]]
    if args.limit:
        held_ids = held_ids[:args.limit]
    if args.train_limit > 0:
        step = max(1, len(train_ids) // args.train_limit)
        train_ids = train_ids[::step][:args.train_limit]
    else:
        train_ids = []

    struct_attack = float(getattr(cfg, "STRUCT_DROP_ATTACK_DB", 0.0) or 0.0)
    nn_thr = getattr(cfg, "NN_DROP_THRESHOLD", None)
    nn_refr = float(getattr(cfg, "NN_DROP_REFRACTORY_S", 8.0))
    nn_attack = float(getattr(cfg, "NN_DROP_ATTACK_DB", 0.0) or 0.0)
    arc_thr = float(getattr(cfg, "NN_DROP_ARC_THRESHOLD", 0.995) or 0.995)
    # The stack tables always show the plan's operating point; when the head is
    # disabled the SHIPPED union simply has no NN half (thr 1.1 fires nothing).
    probe_thr = 1.1 if nn_thr is None else float(nn_thr)

    print(f"eval_drops-v2  model={os.path.basename(model_path)} "
          f"({net.trained_at})  cache={key}")
    print(f"  truth = songbrain.json drops[] confidence=high; "
          f"window [-{EARLY:.0f}s, +{LATE:.0f}s]")
    print(f"  live config: NN_DROP_THRESHOLD={nn_thr} "
          f"refractory={nn_refr:.0f}s arc={arc_thr} "
          f"NN_DROP_ATTACK_DB={nn_attack:.1f} "
          f"STRUCT_DROP_ATTACK_DB={struct_attack:.1f}  nn_mode={args.nn_mode}")
    print()

    def load_split(ids, label):
        songs = []
        t0 = time.time()
        for sid, name, hi, _ in ids:
            sig = replay(lib, net, sid, key, args.refresh)
            if sig is None:
                continue
            s = dict(sig)
            s["sid"] = sid
            s["name"] = name
            s["slams"] = sorted(hi)
            s["dur"] = float(sig["dur"])
            s["roll90p75"] = rolling_pct(sig["low_db"], 90, 75)
            s["roll60p75"] = rolling_pct(sig["low_db"], 60, 75)
            s["heur_raw"] = heuristic_fires(sig, 0.0)
            s["heur_cfg"] = (s["heur_raw"] if struct_attack <= 0.0
                             else heuristic_fires(sig, struct_attack))
            songs.append(s)
            if not args.quiet:
                print(f"  [{label}] {name[:44]:44} slams={len(hi):2d} "
                      f"heur={len(s['heur_raw']):2d}")
        if songs:
            print(f"  {label}: {len(songs)} songs, "
                  f"{sum(s['dur'] for s in songs)/60.0:.1f} min, "
                  f"{sum(len(s['slams']) for s in songs)} slams "
                  f"({time.time()-t0:.0f}s)\n")
        return songs

    fidelity = []
    if args.validate:
        fidelity = validate_replay(lib, net, key, args.refresh)
        print("=== replay fidelity vs the LIVE analyzer's cached is_drop ===")
        for r in fidelity:
            print(f"  {'OK ' if r['identical'] else 'DIFF'} "
                  f"{r['session'][:52]:52}")
            if not r["identical"]:
                print(f"       cached={r['cached']}")
                print(f"       replay={r['replay']}")
        print(f"  {sum(r['identical'] for r in fidelity)}/{len(fidelity)} "
              f"bit-identical\n")

    held = load_split(held_ids, "held-out")
    train = load_split(train_ids, "train")
    if not held:
        print("No held-out songs with high-confidence slams — cannot gate.")
        return 1

    stacks = build_stacks(args.nn_mode, probe_thr, nn_refr, nn_attack)
    report = {}
    for label, songs in (("held_out", held), ("train", train)):
        if not songs:
            continue
        rows = [(name, score(songs, fn)) for name, fn in stacks]
        title = ("HELD OUT (genuinely unseen by the drop head)" if
                 label == "held_out" else
                 "TRAIN (IN-SAMPLE — inflated, contrast only, NEVER a gate)")
        print_table(title, rows)
        report[label] = dict(
            songs=len(songs),
            minutes=round(sum(s["dur"] for s in songs) / 60.0, 1),
            slams=sum(len(s["slams"]) for s in songs),
            session_ids=[s["sid"] for s in songs],
            detectors={name: {k: v for k, v in m.items() if k != "per_song"}
                       for name, m in rows},
            _rows=rows,
        )

    # ── paired bootstrap vs the baseline, held-out only ────────────────
    rows = dict(report["held_out"]["_rows"])
    base = rows["BASELINE heuristic (raw, no gate)"]
    print("=== PAIRED BOOTSTRAP vs BASELINE heuristic, held-out "
          f"({args.bootstrap} resamples over songs) ===")
    print(f"  {'stack':44} {'dF1':>7} {'95% CI':>18} {'P(d>0)':>7} "
          f"{'dFP/min':>8}")
    boots = {}
    for name, m in report["held_out"]["_rows"]:
        if name == "BASELINE heuristic (raw, no gate)":
            continue
        b = paired_bootstrap(base, m, args.bootstrap)
        if b is None:
            continue
        boots[name] = b
        print(f"  {name:44} {b['d_f1']:+7.3f} "
              f"[{b['ci95'][0]:+6.3f},{b['ci95'][1]:+6.3f}] {b['p_gt0']:7.3f} "
              f"{b['d_fp_per_min']:+8.3f}")
    print()

    bands = graduated_bands(held, args.nn_mode, arc_thr, probe_thr, nn_refr,
                            nn_attack)
    print("=== GRADUATED RESPONSE BANDS, held-out (band = the confidence the "
          "Director sees: firing frame, ripened 1 s) ===")
    print(f"  {'band':18} {'fires':>6} {'TP':>4} {'FP':>4} {'precision':>10} "
          f"{'fires/min':>10}  response")
    for r in bands:
        print(f"  [{r['band'][0]:.3f},{r['band'][1]:.3f})  {r['fires']:6d} "
              f"{r['tp']:4d} {r['fp']:4d} {r['precision']:10.3f} "
              f"{r['fires_per_min']:10.2f}  {r['response']}")
    print()

    # ── gates ─────────────────────────────────────────────────────────
    shipped_name = SHIPPED
    cand = rows[shipped_name]
    gate_rows = gates(report["held_out"], base, cand,
                      boots.get(shipped_name), bands)
    print("=== ACCEPTANCE GATES (held-out only) — candidate = "
          f"{shipped_name} ===")
    for g in gate_rows:
        print(f"  {g['id']:4} {'PASS' if g['ok'] else 'FAIL'}  "
              f"need {str(g['need']):>8}  got {str(g['got']):>8}  {g['rule']}")
    ship_f1 = cand["f1"] > base["f1"]
    ship_fp = cand["fp_per_min"] <= base["fp_per_min"] + 1e-9
    print()
    print(f"  SHIP RULE (plan §3 fallback): F1 beats baseline={ship_f1}, "
          f"FP/min beats-or-ties baseline={ship_fp}  ->  "
          f"{'SHIP AS CONFIGURED' if (ship_f1 and ship_fp) else 'FALL BACK'}")
    print()

    if args.taps:
        # ONLY `raw_events` are real operator taps. `labels.drop` on an auto
        # session was written by the same offline slam detector that supplies
        # the truth here, so comparing the two would score the truth against
        # itself and print a triumphant 0.00 s.
        print("=== hand-tap sanity (NOT a gate — R3 measured sd 3.83 s, three "
              "taps per drop, one negative offset; taps mark the CREST) ===")
        # Scanned over the WHOLE library, not the scored split: there are only
        # ~7 hand-recorded sessions and a stratified sample will miss them.
        rows = paired = 0
        all_ids = [(sid, name, hi) for sid, name, hi, _ in avail]
        have = {sid for sid, _, _ in all_ids}
        for sid in sorted(os.listdir(args.data_dir)):
            if sid not in have:
                all_ids.append((sid, sid, []))
        for sid, name, hi in all_ids:
            meta = lib.load_meta(sid) or {}
            taps = sorted(float(e["t"]) for e in (meta.get("raw_events") or [])
                          if e.get("label") == "drop")
            if not taps:
                continue
            rows += 1
            head = f"  {name[:40]:40} taps={len(taps):2d} slams={len(hi):2d}"
            if not hi:
                print(f"{head}  (no analyzed artifact — no slam truth here)")
                continue
            paired += 1
            # signed offset from each tap to its nearest slam; negative = the
            # tap came FIRST, which is the crest-before-slam lead
            near = [min((t - x for x in hi), key=abs) for t in taps]
            print(f"{head} tap-slam median={np.median(near):+.2f}s "
                  f"(p10 {np.percentile(near, 10):+.2f}, "
                  f"p90 {np.percentile(near, 90):+.2f})")
        if not rows:
            print("  (no session in the library carries operator drop taps)")
        elif not paired:
            print(f"  {rows} hand-recorded session(s), 0 of them analyzed into "
                  f"a songbrain artifact — so there is no session where a tap "
                  f"and a slam can even be compared.")
            print("  That is the whole reason eval_drops v1 could not gate "
                  "anything: its truth set and the detector's truth set do "
                  "not overlap on a single song.")
        print()

    for label in report:
        report[label].pop("_rows", None)
    out = dict(
        schema="eval_drops_v2",
        generated_at=time.strftime("%Y-%m-%dT%H:%M:%S"),
        model=dict(path=args.model, trained_at=str(net.trained_at),
                   thresholds=net.thresholds,
                   n_val_sessions=len(net.val_sessions)),
        truth=dict(source="songbrain.json drops[] confidence=high",
                   window_early_s=EARLY, window_late_s=LATE),
        live_config=dict(NN_DROP_THRESHOLD=nn_thr,
                         NN_DROP_REFRACTORY_S=nn_refr,
                         NN_DROP_ARC_THRESHOLD=arc_thr,
                         NN_DROP_ATTACK_DB=nn_attack,
                         STRUCT_DROP_ATTACK_DB=struct_attack,
                         nn_decoder=args.nn_mode),
        replay_fidelity=fidelity,
        splits=report,
        baseline="BASELINE heuristic (raw, no gate)",
        candidate=shipped_name,
        bootstrap_vs_baseline=boots,
        graduated_bands=bands,
        gates=gate_rows,
        ship_rule=dict(f1_beats_baseline=bool(ship_f1),
                       fp_min_beats_baseline=bool(ship_fp),
                       verdict=("SHIP AS CONFIGURED" if (ship_f1 and ship_fp)
                                else "FALL BACK")),
    )
    os.makedirs(os.path.dirname(args.json), exist_ok=True)
    with open(args.json, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2, default=float)
    print(f"wrote {args.json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
