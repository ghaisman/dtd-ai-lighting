"""The simplest thing that works: the yardstick for the real designs, and an example."""
import numpy as np

from ..room import BOOTH, MID, TRI_ON, U, V

NAME, ABOUT = "Plain", "Everything breathes together on the beat. An example, not a contender."


class Ceiling:
    def draw(self, m, s):
        wave = np.clip(1 - np.abs(V - m.phase(4) * 1.4 + 0.2) / 0.3, 0, 1)       # one crest a bar, booth to back
        light = s.level * (0.15 + 0.5 * m.pulse() + 0.5 * wave)
        return s.colors.mix(np.abs(U) * 0.6) * light[..., None]


class Triangle:
    def draw(self, m, s):
        light = s.level * (0.2 + 0.8 * m.pulse(0.5, every=2, at=1) * (1 - TRI_ON * 0.5))
        return s.colors.accent * light[:, None]


class Movers:
    def draw(self, m, s, heads):
        fan = np.linspace(-1, 1, 8)
        heads.az[BOOTH] = fan * 60 * np.cos(2 * np.pi * m.phase(32))
        heads.dip[BOOTH] = 5
        heads.az[MID] = np.linspace(-35, 35, 4)
        heads.dip[MID] = 3
        heads.dim[:] = s.level * m.pulse(0.6)
        heads.paint(BOOTH, s.colors.heads[0])
        heads.paint(MID, s.colors.heads[1])
        if s.strobe:
            heads.strobe[:] = 0.4
            heads.dim[:] = 1
