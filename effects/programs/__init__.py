"""
effects.programs — the LED ceiling's program registry (SONGBRAIN.md §4, R6).

Mirrors dmx.mover_programs: a dict the Director's Look rings select from by
name, plus a stable order for dashboards and tests. Programs render pixels
and never touch the wire; effects/led_show.py ("show") is the one host that
owns set_pixels.
"""
from .base import (LED_BEAT_LEAD_S, LED_PROFILES, LedContext, LedProgram,
                   PaletteMelt, arc_id, depth_positions, palette_lut,
                   resolve_profile, row_flip)
from .ambient import Breathe, Embers, RowTide, Starfield
from .waves import BeatBloom, DepthWave
from .peaks import Charge, StrobeWall
from .impact import AfterglowEmbers, Shockwave

LED_PROGRAMS = {
    p.name: p for p in (
        Breathe, Embers, DepthWave, RowTide, BeatBloom,
        Starfield, Charge, Shockwave, AfterglowEmbers, StrobeWall,
    )
}
LED_PROGRAM_ORDER = ["breathe", "embers", "depth_wave", "row_tide",
                     "beat_bloom", "starfield", "charge", "shockwave",
                     "afterglow_embers", "strobe_wall"]

__all__ = ["LED_PROGRAMS", "LED_PROGRAM_ORDER", "LedProgram", "LedContext",
           "PaletteMelt", "LED_PROFILES", "LED_BEAT_LEAD_S", "arc_id",
           "depth_positions", "row_flip", "palette_lut", "resolve_profile"]
