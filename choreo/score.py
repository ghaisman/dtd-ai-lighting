"""The conductor: decides what the whole room should be about, once per frame.

Ceiling, triangle and heads all read the same `Score`, so parts of different designs
can be combined and still share mood, colours and the moment things change.

When the song has been learned (`Music.story`), it plans instead of reacting: every drop gets colours of its own, chosen
when the song begins and the boldest for the biggest; phrases change where the song's parts do; smaller drops leave room
for the biggest; and where the music holds its breath, the room is dark.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from .colors import PALETTES, Palette, blend
from .music import NEVER, Music

PHRASE = 8                    # bars
DROP_BARS = 16                # how long the room treats what follows a drop as "the drop"
STROBE = 4.0                  # beats after a drop in which strobing is allowed
AGAIN = 8, 1.0                # and again at the end of every so many bars of it, for this many beats
GONE, BACK = 0.25, 0.6        # bass this low over the last seconds, then this high at once: it has landed
GONE_S = 1.2                  # what "the last seconds" means
REST = 32                     # beats for which the room then stays up
SOON = 2                      # beats before it may land again: a fill often comes just before the real thing
MELT = 1.5                    # seconds a change of colour takes when nothing special happens
CALM = ("dusk", "ocean", "aurora", "ember")
HARD = ("voltage", "ultra", "blood", "toxic", "ember", "ocean")
BOLD = ("ultra", "toxic", "voltage", "blood", "ember", "ocean")         # the same as HARD, the strongest first: for a known song's drops
FADE = 8                      # beats before the end of a known song from which the light goes down with it
LEVEL = {"rest": 0.12, "calm": 0.3, "groove": 0.55, "peak": 0.8, "build": 0.5, "drop": 1.0}


@dataclass(slots=True)
class Score:
    mood: str = "rest"           # "rest" (no music), "calm", "groove", "peak", "build" or "drop"
    since: float = 0.0           # beats since this mood began
    level: float = 0.1           # 0..1, how much light and movement fits now; glides
    tension: float = 0.0         # 0..1 rising toward a drop
    hush: float = 0.0            # 0..1: the last beat before a drop we know is coming: go dark
    colors: Palette = PALETTES["dusk"]
    turn: int = 0                # counts phrases: change your pattern when it changes
    turned: float = 0.0          # beats since it did
    size: float = 1.0            # 0.3..1: how big the drop that is on, or comes next, is next to the song's biggest; 1 when not known
    landed: float = NEVER        # beats since the bass came back after a while without: a drop, but not a sure one
    strobe: bool = False         # flashing faster than the beat is allowed only while this is true


class Conductor:
    def __init__(self, seed: int = 0):
        self.s, self.seed = Score(), seed
        self.start = 0.0                # bar at which this phrase began
        self.drops = 0
        self.old = self.new = PALETTES["dusk"]
        self.melt = 1.0
        self.held = 0                   # phrases in these colours
        self.pin = self.force = None    # colours and energy chosen at the desk
        self.build = False              # someone holds a build-up there: also right after a drop
        self.ready = False              # the drop's colours are already in place
        self.used = {True: seed, False: seed}
        self.busy = 0.0
        self.bass = 1.0                 # its level over the last seconds
        self.due = -1.0                 # a drop we know of may be this beat at the latest
        self.plan = "", []              # which known song, and the two palettes of each of its drops
        self.part = -1                  # number of the part it is in

    def read(self, m: Music) -> Score:
        s = self.s
        beats = m.dt * m.bpm / 60
        s.since += beats
        s.turned += beats
        dropped = m.drops != self.drops
        self.drops = m.drops
        s.landed += beats
        story = m.story
        s.size = story.size if story else 1.0
        self._prepare(story)
        fresh = s.landed > REST / 2
        if self._landed(m, dropped):
            s.landed = 0.0
        mood = self._mood(m, dropped)
        if mood != s.mood:
            sharp = "drop" in (mood, s.mood) or "build" in (mood, s.mood) or "rest" in (mood, s.mood)
            s.mood, s.since = mood, m.since_drop if mood == "drop" else 0.0
            if sharp and s.turned > 4 or mood == "drop":
                self._turn(m, fast=mood == "drop")
        elif dropped or (self._next_part(story) if story and story.exact else m.bar - self.start >= PHRASE):
            self._turn(m, fast=dropped)
        self.part = story.turn if story else -1
        if s.landed == 0:
            s.level = 1.0
            if fresh:                           # a new picture, unless it only follows a fill
                if s.turned > 0:
                    self._turn(m, fast=False)
                self._recolor(hard=True, fast=True)
        near = max(0.0, 1 - m.to_drop / 32) if m.to_drop < 32 else 0.0
        want = max(m.build if mood == "build" else 0.0, near if not (story and story.exact and story.part == "drop") else 0.0)
        s.tension += (want - s.tension) * (1 - math.exp(-m.dt / (0.3 if want > s.tension else 0.1)))
        if mood == "drop":
            s.tension = 0.0
        s.hush = min(1.0, max(0.0, 1.15 - m.to_drop) / 0.15) if 0 < m.to_drop < 1.15 else 0.0
        if story and story.exact:
            if story.dark:
                s.hush = 1.0                    # the music holds its breath, and so does the room
        elif m.to_drop < 1:
            self.due = m.beat + 0.5
        elif mood == "build" and m.beat < self.due:
            s.hush = 1.0                        # the count has run out: it is about to land
        if s.hush > 0 and m.to_drop < 8 and not self.ready:       # in the dark before the drop, so that the wheels have turned
            self._recolor(hard=True, fast=True, drop=story.number if story else None)
            self.ready = True
        level = LEVEL[mood] + 0.35 * s.tension
        if mood in ("groove", "peak"):
            level += 0.3 * ((story.energy if story and story.exact else m.energy) - 0.5)
        if mood == "drop":
            level *= 0.7 + 0.3 * s.size         # the biggest one is still to come, or was
        if story and story.exact and story.ends < FADE:
            level *= max(0.0, story.ends / FADE)
        level = min(1.0, max(0.0, level))
        s.level += (level - s.level) * (1 - math.exp(-m.dt / (0.05 if mood == "drop" else 0.7)))
        bar_in = m.since_drop / 4
        end = AGAIN[0] - (bar_in % AGAIN[0]) <= AGAIN[1] / 4
        s.strobe = mood == "drop" and m.since_drop < DROP_BARS * 4 and (m.since_drop < STROBE or end and s.size > 0.75)
        if self.pin and self.new.name != self.pin:
            self.old, self.new, self.melt, self.held = s.colors, PALETTES[self.pin], 0.7, 0
        self.melt = min(1.0, self.melt + m.dt / MELT)
        s.colors = blend(self.old, self.new, self.melt)
        return s

    def _landed(self, m, dropped):
        """A drop the listeners weren't sure about still brings the bass back from one moment to the next."""
        gone = self.bass < GONE
        self.bass += (m.bass - self.bass) * (1 - math.exp(-m.dt / GONE_S))
        ok = gone and m.bass > BACK and not dropped and m.to_drop > 64 and m.beat > 16 and not (m.story and m.story.exact)
        return ok and self.s.landed > SOON and m.since_drop > REST and self.s.mood != "rest"

    def _mood(self, m, dropped):
        now = self.s.mood
        if m.silent and m.loud < 0.08:
            return "rest"
        if self.build and not dropped:
            return "build"
        if m.story and m.story.exact:
            return self._told(m, m.story, now, dropped)
        if dropped or m.since_drop < DROP_BARS * 4 and now == "drop" and m.section != "breakdown":
            return "drop"
        if self.force and m.section != "build":
            return self.force
        if self.s.landed < 8 or self.s.landed < REST and self.bass > 0.15:
            return "peak"
        if m.section == "build" or m.to_drop < 16 or now == "build" and m.beat < self.due:
            return "build"
        if m.section == "breakdown":
            return "calm"
        busy = m.energy * (0.4 + 0.6 * m.loud)
        self.busy += (busy - self.busy) * (1 - math.exp(-m.dt / 2.0))
        if now == "peak":
            return "peak" if self.busy > 0.55 else "groove"
        if now == "calm" and self.s.since < 8 and self.busy < 0.45:
            return "calm"
        return "peak" if self.busy > 0.7 else "groove" if self.busy > (0.22 if now == "groove" else 0.3) else "calm"

    def _told(self, m, story, now, dropped):
        """The mood of a song that is known. It needs no doubt and no waiting."""
        if dropped or story.part == "drop" and m.since_drop < DROP_BARS * 4:
            return "drop"
        if self.force and story.part != "build":
            return self.force
        if story.part == "build" or m.to_drop < 16:
            return "build"
        if story.ends <= 0:
            return "rest" if m.loud < 0.2 else "calm"
        if story.part == "break":
            return "calm" if story.energy < 0.6 else "groove"
        up, down = (0.8, 0.45) if now not in ("peak", "calm") else (0.72, 0.45) if now == "peak" else (0.8, 0.52)
        return "peak" if story.energy > up else "groove" if story.energy > down else "calm"

    def _next_part(self, story):
        """Does a new phrase begin here? Phrases are counted from where the part began."""
        if self.part not in (-1, story.turn):
            return self.s.turned > 4
        return self.s.turned > 4 and story.since > PHRASE * 2 and story.since % (PHRASE * 4) < 2

    def _prepare(self, story):
        """A known song begins: which colours will its drops have?"""
        if story is None or story.id == self.plan[0]:
            return
        n, turn = story.drops, sum(map(ord, story.id)) + self.seed      # not every song the same ones
        top = max(range(n), key=lambda i: story.sizes[i], default=0)
        best = BOLD[turn % 3]                                       # the boldest are for the biggest drop alone
        rest = [p for p in BOLD[turn % 6:] + BOLD[:turn % 6] if p != best]
        first = [best if i == top else rest[(i - (i > top)) % len(rest)] for i in range(n)]
        plan = []
        for name in first:                            # and a second colour for its second half, warm against cold
            others = [p for p in BOLD if p != name and PALETTES[p].warm != PALETTES[name].warm] or [p for p in BOLD if p != name]
            taken = first + [p for pair in plan for p in pair]
            plan.append((name, min(others, key=taken.count)))
        self.plan = story.id, plan

    def _turn(self, m, fast):
        s = self.s
        s.turn += 1
        s.turned = 0.0
        self.start = float(round(m.bar))
        self.held += 1
        # new colours at drops and half way through them, otherwise about once a minute; calm and hard passages draw from different sets
        if s.mood == "drop":
            fast = True                     # the second half of a drop gets its own colours, with a snap
        if fast or self.held >= 4 or s.mood == "calm" and self.new.name not in CALM or s.mood == "peak" and self.new.name not in HARD:
            if not (fast and self.ready):
                known = m.story and s.mood == "drop"
                self._recolor(s.mood in ("drop", "peak", "build"), fast, drop=m.story.number - 1 if known else None, again=m.since_drop > 8)
        self.ready = False

    def next(self, m):
        """Another pattern now, please, and other colours unless they are pinned."""
        self._turn(m, fast=False)
        self._recolor(self.s.mood != "calm", fast=True)

    def _recolor(self, hard, fast, drop=None, again=False):
        """drop: number of a drop of a known song, counted from 0. again: it has been on for a while."""
        if self.pin:
            return
        plan = self.plan[1]
        if drop is not None and 0 <= drop < len(plan):
            first, other = (PALETTES[p] for p in plan[drop])
            new = other if again and self.new.name == first.name else first
            if new.name != self.new.name:
                self.old, self.new, self.held = self.s.colors, new, 0
                self.melt = 1.0 if fast else 0.0
            return
        pick = HARD if hard else CALM
        if plan and hard:                       # what the next drops will have isn't given away before
            pick = tuple(p for p in pick if p not in [d[0] for d in plan]) or pick
        for _ in pick:
            self.used[hard] += 1
            new = PALETTES[pick[self.used[hard] % len(pick)]]
            if new.name != self.new.name and (not fast or new.warm != self.new.warm):
                break
        self.old, self.new, self.held = self.s.colors, new, 0
        self.melt = 1.0 if fast else 0.0
