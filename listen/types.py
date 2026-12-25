"""What the listening side tells the lighting side. Everything here is plain data.

Time: every `t` is audio time in seconds, counted in samples since the stream
started, so results are the same live and offline. listen/service.py converts to
time.perf_counter() before anything leaves the process.
"""
from __future__ import annotations

from dataclasses import dataclass

SR = 44100          # what every push() receives: mono float32 at this rate
HOP = 512           # samples per push


@dataclass(frozen=True, slots=True)
class Grid:
    """The beat, as a line you can extend into the future.

    Beat k (k = 0, 1, ...) after the latest falls at t + k * period.
    `index` counts beats and never jumps backwards within a song; a phase or tempo
    correction moves `t`, it does not add or drop beats unless one was wrong.
    """
    t: float = 0.0              # time of the latest beat at or before now
    period: float = 0.0         # seconds per beat; 0 = no beat known
    index: int = 0              # running number of that beat
    beat_in_bar: int = 0        # 0 = downbeat
    beats_per_bar: int = 4
    confidence: float = 0.0     # 0..1, P(the next beat lands within 50 ms)
    bar_confidence: float = 0.0  # 0..1, P(beat_in_bar is right, given the beat is)
    source: str = ""            # "live", "song" (known song's own grid) or "tap"

    @property
    def bpm(self) -> float:
        return 60.0 / self.period if self.period > 0 else 0.0


@dataclass(frozen=True, slots=True)
class Hit:
    t: float                    # when the attack starts, not when it was noticed
    kind: str                   # "kick", "snare" or "hat"
    strength: float             # 0..1 against recent hits of the same kind


@dataclass(frozen=True, slots=True)
class Levels:
    """0..1, each measured against its own recent range, so a loud bass line
    does not push mids and highs down. True silence gives 0, not noise."""
    bass: float = 0.0           # below 150 Hz
    mid: float = 0.0            # 150 Hz to 4 kHz
    high: float = 0.0           # above 4 kHz
    loudness: float = 0.0       # overall, slower
    energy: float = 0.0         # how intense this passage is within the last minutes
    silent: bool = True


@dataclass(frozen=True, slots=True)
class Section:
    kind: str = "steady"        # "steady", "breakdown", "build" or "drop"
    since: float = 0.0          # when it began
    build: float = 0.0          # 0..1 progress while building
    drop_t: float = -1.0        # time of the latest drop, -1 = none yet
    drop_confidence: float = 0.0


@dataclass(frozen=True, slots=True)
class PlayerInfo:
    """What a music player on this PC says it is playing."""
    title: str = ""
    artist: str = ""
    duration: float = 0.0       # seconds, 0 = unknown
    position: float = -1.0      # seconds into the track at `t`, -1 = unknown
    playing: bool = False
    app: str = ""
    t: float = 0.0


@dataclass(frozen=True, slots=True)
class Song:
    status: str = "searching"   # "searching", "locked", "holding" (no fresh proof)
    key: str = ""               # library id (fingerprint index song_keys); "" = none
    title: str = ""
    position: float = -1.0      # seconds into the library file at `t`
    rate: float = 1.0           # library seconds per real second (pitch fader)
    confidence: float = 0.0
    confirmed_t: float = -1.0   # last time the audio itself proved it
    source: str = ""            # "audio", "player" or "both"
    t: float = 0.0

    def at(self, t: float) -> float:
        return self.position + self.rate * (t - self.t) if self.key else -1.0
