"""The words that are sung, spoken or shouted, and when. Whisper listens to the voice alone (see separate.py).

    sung(vocals, mix)       [[start, end, word, how sure 0..1], ...] in seconds; [] where nobody sings

They stay in learned/<song>.zip on the owner's computer; what goes into the repository are times and lengths only.
Needs `pip install faster-whisper`. Whisper invents words when it hears none, so it only gets to hear the places
where a voice stands out, and what it isn't sure of is left out.
"""
from __future__ import annotations

import numpy as np
from scipy.signal import resample_poly

from listen.types import SR

from .separate import CACHE, fetch, threads

HUB = "https://huggingface.co/Systran/faster-whisper-small/resolve/536b0662742c02347bc0e980a01041f333bce120/"
MODEL = ((HUB + "config.json", 2370, "b55496ac7940a7ae47d2c01eab40edfd8701feec1229d9cce3b40014383fb828"),
         (HUB + "tokenizer.json", 2203239, "fb7b63191e9bb045082c79fd742a3106a12c99513ab30df4a0d47fa6cb6fd0ab"),
         (HUB + "vocabulary.txt", 459861, "34ce3fe1c5041027b3f8d42912270993f986dbc4bb34cf27f951e34a1e453913"),
         (HUB + "model.bin", 483546902, "3e305921506d8872816023e4c273e75d2419fb89b24da97b4fe7bce14170d671"))
RATE = 16000                    # what Whisper hears
STEP = 441                      # samples between two looks at the loudness: 10 ms
STANDS_OUT = 16.0               # dB: a voice further below the whole mix than this is a leak, not a voice
FAINT = -38.0                   # dB under the loudest moment of the mix
MOST = 13.0                     # seconds it hears at a time
TWISTED = 3.5                   # text that packs better than this is a loop it got stuck in; "I bet, I bet, I bet" has 2.5
LEAST = 1.0                     # seconds of voice in the whole song: less is not worth asking
JOIN, EDGE, PAUSE = 0.7, 0.25, 0.5      # seconds: shorter gaps are part of it; kept around it; silence between two places
PHANTOMS = ("thank you", "thanks for watching", "thank you for watching", "you", "bye", "subtitles by", "please subscribe", "amara.org", "music")


def ready(say=print):
    """Fetches what is needed. False, having said why, where words can't be had."""
    try:
        import faster_whisper  # noqa: F401
    except ImportError as e:
        say(f"Words will be left out ({e}). To have them: pip install faster-whisper")
        return False
    for f in MODEL:
        fetch(f, say, CACHE / "whisper-small")
    return True


def _loud(x):
    p = np.convolve(x * x, np.ones(4 * STEP, np.float32) / (4 * STEP), "same")[::STEP]
    return 10 * np.log10(p + 1e-10)


def places(vocals, mix):
    """[(start, end)] in seconds where a voice stands out of the mix."""
    v, m = _loud(vocals), _loud(mix)
    m = np.maximum(m, np.convolve(m, np.ones(50) / 50, "same"))
    on = np.flatnonzero((v > m - STANDS_OUT) & (v > m.max() + FAINT)) * STEP / SR
    if len(on) * STEP / SR < LEAST:
        return []
    cut = np.flatnonzero(np.diff(on) > JOIN)
    a, b = on[np.r_[0, cut + 1]], on[np.r_[cut, len(on) - 1]]
    return [(max(0.0, s - EDGE), min(len(v) * STEP / SR, e + EDGE)) for s, e in zip(a, b) if e - s > 0.12]


def sung(vocals, mix, say=print):
    vocals, mix = (np.asarray(y, np.float32) if y.ndim == 1 else y.mean(1) for y in (vocals, mix))
    where = places(vocals, mix)
    if not where or not ready(say):
        return []
    from faster_whisper import WhisperModel
    voice = resample_poly(vocals, 160, 441).astype(np.float32)
    voice *= 0.9 / max(1e-4, float(np.quantile(np.abs(voice), 0.9999)))
    net = WhisperModel(str(CACHE / "whisper-small"), device="cpu", compute_type="int8", cpu_threads=threads())
    level, out = _loud(vocals), []
    bits = [voice[int(s * RATE):int(e * RATE)] for s, e in where]
    language, sure, _ = net.detect_language(np.concatenate(bits), language_detection_segments=4)
    language = language if sure > 0.5 else "en"
    packs = _packs(where, level)
    for i, pack in enumerate(packs):
        # the places one after the other with short pauses, so that it neither waits nor dreams through the instrumental parts
        sound, starts, at = [], [], 0
        for s, e in pack:
            sound += [voice[int(s * RATE):int(e * RATE)], np.zeros(int(PAUSE * RATE), np.float32)]
            starts.append(at / RATE)
            at += len(sound[-2]) + len(sound[-1])
        found, _ = net.transcribe(np.concatenate(sound), language=language, word_timestamps=True, condition_on_previous_text=False, temperature=(0.0, 0.3), vad_filter=False,
                                  repetition_penalty=1.1, no_repeat_ngram_size=8, max_new_tokens=120, compression_ratio_threshold=TWISTED)     # it likes to get stuck
        for s in found:
            text = s.text.lower().strip(" .!?,♪*[]()")
            unsure = s.avg_logprob < -1.0 or s.compression_ratio > TWISTED or (s.no_speech_prob > 0.6 and s.avg_logprob < -0.7)
            if unsure or not text or any(text == p or (len(p) > 8 and p in text) for p in PHANTOMS):
                continue
            for w in s.words or ():
                k = max(0, int(np.searchsorted(starts, w.start + 0.05, "right")) - 1)
                a, b = (pack[k][0] + t - starts[k] for t in (w.start, w.end))
                b = min(b, pack[k][1])
                if w.probability < 0.3 or b - a < 0.02:
                    continue
                a = _start(level, a, b, out[-1][0] + 0.09 if out else 0.0)
                out.append([round(a, 3), round(max(b, a + 0.05), 3), w.word.strip(), round(w.probability, 2)])
        if (i + 1) * 4 // len(packs) > i * 4 // len(packs) and len(packs) > 3:
            say(f"  listening for words: {(i + 1) * 4 // len(packs) * 25}%")
    return sorted(out)


def _packs(where, level):
    """The places in portions of at most 13 seconds: given half a minute at once it often stops listening after the
    first lines. A longer place is cut where the voice is quietest."""
    cut = []
    for s, e in where:
        while e - s > MOST:
            i, j = int((s + MOST / 2) * SR / STEP), int((s + MOST) * SR / STEP)
            at = (i + int(np.convolve(level[i:j], np.ones(7) / 7, "same")[3:-3].argmin()) + 3) * STEP / SR
            cut.append((s, at))
            s = at
        cut.append((s, e))
    packs = [[cut[0]]]
    for s, e in cut[1:]:
        if sum(b - a + PAUSE for a, b in packs[-1]) + e - s > MOST:
            packs.append([])
        packs[-1].append((s, e))
    return packs


def _start(level, a, b, after):
    """Whisper is off by a tenth: the word starts where the voice gets louder nearby."""
    i = int(a * SR / STEP)
    lo, hi = max(3, i - 12, int(after * SR / STEP)), min(len(level) - 3, i + 15, int(b * SR / STEP))
    if hi <= lo:
        return max(a, after)
    rise = level[lo + 2:hi + 2] - level[lo - 2:hi - 2]
    k = int(rise.argmax())
    return (lo + k) * STEP / SR if rise[k] > 6 else max(a, after)
