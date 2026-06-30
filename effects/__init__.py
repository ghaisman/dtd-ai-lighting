"""Effect registry. Import each effect class and register by name."""
from .base import Effect, AudioState
from .beat_flash import BeatFlash
from .freq_bars import FreqBars
from .cascade import Cascade
from .bass_kick import BassKick
from .rainbow_rain import RainbowRain
from .dual_pulse import DualPulse
from .build_drop import BuildDrop
from .strobe_drop import StrobeDrop
from .drop_wave import DropWave
from .build_strobe import BuildStrobe
from .note_fall import NoteFall
from .jam import Jam
from .stutter_pulse import StutterPulse
from .auto_pilot import AutoPilot

EFFECTS = {
    "auto_pilot": AutoPilot,
    "beat_flash": BeatFlash,
    "freq_bars": FreqBars,
    "cascade": Cascade,
    "bass_kick": BassKick,
    "rainbow_rain": RainbowRain,
    "dual_pulse": DualPulse,
    "note_fall": NoteFall,
    "build_drop": BuildDrop,
    "strobe_drop": StrobeDrop,
    "drop_wave": DropWave,
    "build_strobe": BuildStrobe,
    "jam": Jam,
    "stutter_pulse": StutterPulse,
}

__all__ = ["Effect", "AudioState", "EFFECTS"]
