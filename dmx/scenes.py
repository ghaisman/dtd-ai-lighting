"""
dmx.scenes — the moving-head cue list.

Each scene is a "look" you trigger; it modulates itself from the audio. All of
them lean on the ROBUST signals (never is_beat, which is unreliable):

    ctx.state.build_intensity   0..1 build-up ramp (very reliable)
    ctx.state.section           steady / build / drop / breakdown
    ctx.state.energy_low/mid/high, sample_smth   band + overall level
    ctx.pulse                   True on each fast amplitude pulse (beat-free)
    ctx.pulse_rate              pulses/sec (high in stutters)
    ctx.beat                    True on a grid beat ONLY when confident
    ctx.drop_age                seconds since the last drop (manual or detected)

Zones ("booth" = 8 over the DJ, "middle" = 4 in the room) are driven distinctly
so the rig reads as a coordinated show. Add scenes by subclassing Scene and
listing them in SCENES.
"""
from __future__ import annotations

import math
import random


def _lfo(now: float, hz: float, phase: float = 0.0) -> float:
    """Sine 0..1."""
    return 0.5 + 0.5 * math.sin(2 * math.pi * (now * hz + phase))


class Scene:
    name = "base"
    label = "Base"

    def enter(self, ctx) -> None:
        """Called once when the scene becomes active."""

    def render(self, ctx) -> None:
        raise NotImplementedError


# ──────────────────────────────────────────────────────────────────────
class Blackout(Scene):
    name, label = "blackout", "Blackout"

    def render(self, ctx):
        for h in ctx.heads:
            h.set_dimmer(0.0)
            h.set_strobe(0.0)


class AmbientWash(Scene):
    """Calm baseline: slow drifting pan, warm colour, dimmer follows volume."""
    name, label = "ambient_wash", "Ambient"

    def render(self, ctx):
        vol = ctx.state.sample_smth / 255.0
        for i, h in enumerate(ctx.heads):
            # Gentle wander on BOTH axes (pan + tilt at different rates) so the
            # beams drift in slow loops instead of only rotating.
            h.set_pan(0.5 + 0.18 * math.sin(ctx.now * 0.12 + i * 0.6))
            h.set_tilt(0.5 + 0.16 * math.sin(ctx.now * 0.09 + i * 0.9))
            h.set_dimmer(0.18 + 0.55 * vol)
            h.set_color("orange")
            h.set_gobo("open")


class BeamFan(Scene):
    """Booth fans symmetrically to the crowd; middle counter-sweeps. Colour steps
    per section. Dimmer rides mid energy."""
    name, label = "beam_fan", "Beam Fan"
    _section_colors = {"steady": "blue", "build": "magenta",
                       "drop": "white", "breakdown": "cyan"}

    def render(self, ctx):
        mid = ctx.state.energy_mid / 255.0
        color = self._section_colors.get(ctx.state.section, "blue")
        booth = ctx.zone("booth")
        n = max(1, len(booth))
        sweep = 0.12 * math.sin(ctx.now * 0.25)
        for i, h in enumerate(booth):
            spread = (i / (n - 1) - 0.5) if n > 1 else 0.0   # -0.5..0.5
            h.set_pan(0.5 + spread * 0.7 + sweep)
            # Tilt WAVE rolls along the row (phase offset per head) so the fan
            # also undulates up/down, not just spreads horizontally.
            h.set_tilt(0.6 + 0.2 * math.sin(ctx.now * 0.7 + i * 0.7))
            h.set_dimmer(0.35 + 0.55 * mid)
            h.set_color(color)
        for i, h in enumerate(ctx.zone("middle")):
            h.set_pan(0.5 - sweep * 2.0 + 0.1 * math.sin(ctx.now * 0.4 + i))
            h.set_tilt(0.45 + 0.2 * math.sin(ctx.now * 0.6 + i + 1.5))  # counter-wave
            h.set_dimmer(0.3 + 0.5 * mid)
            h.set_color(color)


class Sweep(Scene):
    """Searchlight Lissajous — slow and BIG (the v2 motion language: position
    moves slow and big; intensity does the fast dancing). Pan and tilt run at
    different fixed periods, both >= 8 s, so each beam traces a wide figure
    that never quite repeats and every commanded frame renders as authored.
    v1 scaled the RATE with build/energy, which just pinned the heads against
    the slew clamp; now the energy lives in the dimmer."""
    name, label = "sweep", "Sweep"

    def render(self, ctx):
        for i, h in enumerate(ctx.heads):
            ph = i / max(1, len(ctx.heads))
            # Periods 13 s / 8.3 s; swings 0.84 / 0.62 of the arc — peak
            # commanded rate ~0.24 arc/s, a sixth of the slew budget.
            h.set_pan(0.5 + 0.42 * math.sin(2 * math.pi * (ctx.now / 13.0 + ph)))
            h.set_tilt(0.55 + 0.31 * math.sin(2 * math.pi * (ctx.now / 8.3 + ph) + 0.6))
            h.set_dimmer(0.5 + 0.5 * (ctx.state.energy_mid / 255.0))
            h.set_color("white" if ctx.state.section == "drop" else "cyan")


class PulseHits(Scene):
    """Beat-free: every fast amplitude pulse flashes the heads (dimmer envelope),
    alternating booth/middle for a call-and-response. Positions drift slowly.
    Ideal when beat detection is weak — it rides transients + stutters."""
    name, label = "pulse_hits", "Pulse Hits"

    def enter(self, ctx):
        self._env = {id(h): 0.0 for h in ctx.heads}
        self._flip = 0

    def render(self, ctx):
        # Alternate only across zones that actually have fixtures — with just
        # the booth patched, every pulse flashes it (no dead alternation).
        zones = [z for z in (ctx.zone("booth"), ctx.zone("middle")) if z]
        if not zones:
            return
        if ctx.pulse:
            self._flip = (self._flip + 1) % len(zones)
        for zi, zone in enumerate(zones):
            hit = ctx.pulse and (zi == self._flip)
            for i, h in enumerate(zone):
                e = self._env.get(id(h), 0.0)
                if hit:
                    e = max(0.5, ctx.state.pulse_level)   # flash full on the hit frame
                # Beams punch UP on a hit (tilt jumps with the flash), then
                # settle — so the movement reads the pulse, not just the dimmer.
                h.set_pan(0.5 + 0.22 * math.sin(ctx.now * 0.25 + i))
                h.set_tilt(0.62 - 0.32 * e)
                h.set_dimmer(0.05 + 0.95 * e)
                h.set_color("white")
                self._env[id(h)] = e * 0.72              # decay for next frame


class BuildRiser(Scene):
    """Rides build_intensity: tilt lifts, movement + dimmer intensify as the build
    climbs; on the drop, snap tilt down + white strobe. Pure structure signal."""
    name, label = "build_riser", "Build/Riser"

    def render(self, ctx):
        b = ctx.state.build_intensity
        dropping = ctx.state.section == "drop" or ctx.drop_age < 0.4
        for i, h in enumerate(ctx.heads):
            if dropping:
                h.set_tilt(0.5)
                h.set_pan(0.5 + 0.3 * math.sin(ctx.now * 3.0 + i))
                h.set_dimmer(1.0)
                h.set_strobe(0.9)
                h.set_color("white")
            else:
                h.set_strobe(0.0)
                h.set_tilt(0.2 + 0.55 * b)          # rises with the build
                h.set_pan(0.5 + (0.1 + 0.25 * b) * math.sin(ctx.now * (0.3 + 2.0 * b) + i))
                h.set_dimmer(0.25 + 0.7 * b)
                # heat the colour as it climbs
                h.set_color("blue" if b < 0.4 else "magenta" if b < 0.8 else "white")


class DropStrobe(Scene):
    """The big moment — ONE FROZEN WALL OF LIGHT. A wide symmetric fan held
    perfectly still at full dimmer, with the strobe and the prism carrying all
    the speed, in white. v1 swept pan at 6 Hz and tilt at 4 Hz — physically
    impossible under the slew limit, so the overlay read as a buzz instead of
    a wall (CHOREOGRAPHY.md section 3, legacy pass). Strobe rate sits at the
    house cap. Trigger manually at a drop (or the D button drives the show's
    drop overlay)."""
    name, label = "drop_strobe", "Drop Strobe"

    def render(self, ctx):
        n = len(ctx.heads)
        for i, h in enumerate(ctx.heads):
            spread = (i / (n - 1) - 0.5) if n > 1 else 0.0   # -0.5..0.5
            h.set_pan(0.5 + spread * 0.85)     # widest fan INSIDE the arc
            h.set_tilt(0.58)
            h.set_dimmer(1.0)
            h.set_strobe(0.5)                  # house cap: <=0.5 (~<10 Hz)
            h.set_prism(True, rotate=0.8)
            h.set_color("white")


class ColorCycle(Scene):
    """Slow wash that steps the colour wheel — on the grid beat when confident,
    else on a timer. Dimmer follows volume. Gentle drift."""
    name, label = "color_cycle", "Colour Cycle"
    _wheel = ("red", "orange", "yellow", "green", "cyan", "blue", "magenta")

    def enter(self, ctx):
        self._i = 0
        self._t = 0.0

    def render(self, ctx):
        step = ctx.beat if ctx.state.grid_confidence >= 0.4 else False
        self._t += ctx.dt
        if step or self._t > 1.2:
            self._i = (self._i + 1) % len(self._wheel)
            self._t = 0.0
        vol = ctx.state.sample_smth / 255.0
        color = self._wheel[self._i]
        for i, h in enumerate(ctx.heads):
            h.set_pan(0.5 + 0.15 * math.sin(ctx.now * 0.1 + i))
            h.set_tilt(0.55 + 0.18 * math.sin(ctx.now * 0.07 + i * 1.2))  # slow tilt drift
            h.set_dimmer(0.3 + 0.6 * vol)
            h.set_color(color)


def list_get(seq, i):
    return seq[i % len(seq)]


# Registry — order defines the dashboard/Shift+digit ordering.
SCENES = {
    s.name: s for s in (
        Blackout, AmbientWash, BeamFan, Sweep,
        PulseHits, BuildRiser, DropStrobe, ColorCycle,
    )
}
SCENE_ORDER = ["ambient_wash", "beam_fan", "sweep", "pulse_hits",
               "build_riser", "drop_strobe", "color_cycle", "blackout"]
