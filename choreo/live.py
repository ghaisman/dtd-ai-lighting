"""Runs a design on the real room, inside soundserver.py.

One `Stage` listens and conducts for all surfaces; each surface then asks for its own
light at its own rate, a little ahead of the music to make up for the way to the lamps:

    ceiling and triangle   soundserver.EffectRunner (every design is an entry in the effects list)
    heads                  dmx.show.DMXShow, before its speed limits, master and blackout
    LED screen             its own thread (screens/output.py), if config.MATRIX_IP says where to

The show steps back whenever an authored show plays or a person takes over a surface.

A premade show may have older versions (songs/versions.py): `prefer` says which one a song gets, from the very next
frame on, and `beside` draws the other one of the two for somebody who compares them. Nothing in this program sends that
one anywhere: only the visualizer asks for it (visualizer/second.py).

Every other song is learned while it plays (know/). From its second time on the conductor and the designs get its own
beat, parts and drops in place of what is heard live, as long as the sound proves that we are where we think we are.
"""
from __future__ import annotations

import base64
import copy
import logging
import math
import os
import threading
import time
from dataclasses import replace

import numpy as np

import config as cfg
from effects.base import Effect
from listen.types import Grid

from . import design
from .colors import PALETTES
from .desk import HITS, HOLDS, LEVELS, MOODS, Desk
from .music import Heard, Reader
from .room import Rig
from .score import Conductor, Score
from .screens.output import Guard, Screen, wire
from .songs.clock import SongClock
from .songs.show import SongShow
from .songs.show import names as song_names
from .songs.versions import versions

log = logging.getLogger("choreo")
LEAD = {"ceiling": cfg.TRANSPORT_LATENCY_S, "triangle": cfg.TRIANGLE_BEAT_LEAD_S, "movers": cfg.MOVER_BEAT_LEAD_S, "screen": cfg.TRANSPORT_LATENCY_S}
BEGUN_S = 25                  # a song this far in, or further, no longer needs to be introduced by name
EARLY = min(LEAD.values())    # a known drop has to leave here this long before it is heard; what is slower gets it as soon as the others
TICK_S = 0.008                # the music is read at most this often
HAND_BEATS = 16               # a drop fired by hand in a premade show is the design's, for this long
AUTO = "auto"                 # in place of a version: leave the song to the design
TODAY, AUTOMATIC = "Today's", "Automatic"          # what people read for "" and AUTO
MIX = "mix"                   # effect name for cfg.CHOREO with different designs per surface
current: "Stage | None" = None


def _shows() -> dict:
    """The premade shows. A broken one must not keep the others from playing, and its song gets the newest version that works."""
    shows = {}
    for n in song_names() if getattr(cfg, "SONG_SHOWS", True) else ():
        try:
            shows[n] = SongShow(n)
        except Exception:  # noqa: BLE001
            log.exception("The premade show %s can't be used.", n)
            older = list(_older(n).values())
            if older:
                shows[n] = older[-1][1]
                log.warning("%s: playing its %s instead.", n, older[-1][0].lower())
    return shows


def _older(slug: str) -> dict:
    """version -> (title, SongShow), oldest first. All are read when the program starts: reading one while the lights run would stall them."""
    out = {}
    for name, title in versions(slug):
        try:
            out[name] = title, SongShow(slug, name)
        except Exception:  # noqa: BLE001
            log.exception("The version %s of %s can't be used.", name, slug)
    return out


class Stage:
    def __init__(self, listener, director=None, know=None):
        """know: know.knower.Knower, or None: songs aren't learned."""
        self.ears, self.director, self.know = listener, director, know
        self.lock = threading.Lock()
        self.reader, self.conductor = Reader(), Conductor(seed=int(time.time()))
        self.music, self.score = self.reader.m, self.conductor.s
        self.look, self.pick = None, ""
        self.drawn = dict.fromkeys(LEAD, 0.0)
        self.strobe = False           # may the heads flash fast right now
        self.rig = Rig()
        self.desk = Desk()
        self.sent = {}                # the latest light of each surface, for the picture on the dashboard
        self.hit_t = 0.0
        self.clock = SongClock(_shows())      # the songs with premade shows
        self.song = None              # (which, seconds in it at self.song_t) while one plays
        self.song_t = 0.0
        self.own = True               # play them; False: leave these songs to the design too
        self.older = {slug: _older(slug) for slug in self.clock.shows}
        self.choice = {}              # song -> version, "" or AUTO, until the program ends; not in it: today's
        self.against = {}             # song -> the one it was, or is, compared with
        self.twin = None              # a design of its own for the second room: they remember what they drew
        self.due = None               # when a drop we know of will land
        self.landed = -1.0            # when the last known one did
        self.moved = 0.0
        self.effect = ""              # the entry of the effects list that is on
        self.screen = None            # the thread that feeds the LED screen, if there is one
        self.guard = Guard()
        self.may = False              # may the LED screen flash fast right now
        self.named = ""               # the song whose name it knows

    def choose(self, pick: str) -> None:
        look = design.Look(pick)      # outside the lock: may load a module
        with self.lock:
            self.look, self.pick = look, pick
        log.info("Choreography: %s", pick)

    # ── what plays ────────────────────────────────────────────────────
    def _frame(self):
        return self.director.snapshot() if self.director is not None else None

    def _hear(self, now) -> Heard:
        g, sec, f = self.ears.grid(), self.ears.section(), self._frame()
        to_drop = math.inf
        if f is not None:
            if f.beat_reliable and f.timeline_conf >= 0.6 and f.bpm > 0:         # a song with its own beat grid
                g = Grid(f.last_beat_t, 60 / f.bpm, f.beat_count, f.beat_in_bar, 4, 0.98, 0.95, "song")
            if f.bars_to_drop >= 0:
                to_drop = f.bars_to_drop * 4
            drop_t = f.last_drop_t or -1.0                                       # heard, scheduled or pressed
            if to_drop < 8 and g.period > 0:
                self.due = now + to_drop * g.period
            elif self.due is not None:
                if abs(now - self.due) < 0.5:
                    self.landed = self.due                                       # the count ran out: this is the drop
                self.due = None
            if self.landed > 0 and -0.5 < drop_t - self.landed < 4:
                drop_t = self.landed                                             # and this its echo
            sec = replace(sec, drop_t=max(drop_t, self.landed))
        new = [h for h in list(self.ears.recent) if h.t > self.hit_t]
        if new:
            self.hit_t = max(h.t for h in new)
            self.clock.hear(new)
        return self._recall(now, f, Heard(g, self.ears.levels, sec, tuple(new), to_drop))

    def _recall(self, now, f, h) -> Heard:
        """What is known of the song that plays, in place of what is only heard. Should that ever fail, the show hears live."""
        if self.know is None:
            return h
        try:
            return self._known(now, f, copy.copy(h))
        except Exception:  # noqa: BLE001 - the lights must not stop
            log.exception("What is known of songs can't be used any more until the next start.")
            self.know = None
            return h

    def _known(self, now, f, h) -> Heard:
        place = self.know.place(now + EARLY) if not (f is not None and f.timecode == "HARD") else None
        if place is None:
            return h
        from know.story import tell
        h = tell(place, now + EARLY, h)
        if place.exact:
            self.due = None
            by_hand = getattr(self.director, "_manual_drop_t", 0.0)
            if by_hand > h.section.drop_t:
                h.section = replace(h.section, drop_t=by_hand)
        return h

    def _where(self, now) -> None:
        """Is one of our songs playing, and where is it?"""
        info = getattr(self.ears, "player", None)
        if info is not None and info is not self.clock.app:
            self.clock.player(info)
        was, self.song, self.song_t = self.song, self.clock.where(now, self.ears.song()), now
        if (was and was[0]) != (self.song and self.song[0]):
            log.info("Premade show: %s", self.clock.shows[self.song[0]].tune.title if self.song else "over")

    def draw(self, surface: str, now: float):
        """Light for one surface now. Safe to call from any thread."""
        with self.lock:
            if now - self.reader.m.t > TICK_S:
                self.desk.guide(self.conductor, self.music)
                self.music = self.reader.read(now, self.desk.hear(self._hear(now), now, self.music.beat))
                self.score = self.conductor.read(self.music)
                self._where(now)
            dt = min(0.25, now - self.drawn[surface]) if self.drawn[surface] else 0.0
            self.drawn[surface] = now
            m = self.music.ahead(max(0.0, now - self.music.t) + LEAD[surface], dt)
            s, show, at = self._plays(surface, now, self.version(self.song[0]) if self.song else AUTO, m)
            if at is None and surface == "screen":
                self._name(now)
            if surface != "screen":
                return self._sent(surface, *self._light(surface, m, s, show or self.look, at))
        return self._sent(surface, *self._light(surface, m, s, show or self.look, at))      # it takes longest: the others mustn't wait for it

    def _plays(self, surface, now, version, m=None):
        """(score, show, seconds in it) for a surface of a room that gets this version of the song; no show: the design has it."""
        by_hand = self.desk.on("build") or 0 <= now - self.desk.drop_t < HAND_BEATS * 60 / self.music.bpm
        if self.song and version != AUTO and not by_hand:
            return Score(colors=self.score.colors), self.show(self.song[0], version), self.song[1] + now - self.song_t + LEAD[surface]
        s = copy.copy(self.score)
        if m is not None and m.story and m.story.exact and m.to_drop >= 1.15 and not by_hand:
            s.hush = float(m.story.dark)             # to the hundredth of a second, for each surface at its own time
        self.desk.score(s)
        return s, None, None

    def _sent(self, surface, light, strobe):
        if surface == "screen":
            self.may = strobe
        else:
            self.strobe = strobe
        self.sent[surface] = light
        return light

    def _light(self, surface, m, s, show, at, room=""):
        """(light, may it flash fast). show: a SongShow, `at` seconds in it, or a Look. Changes nothing of the real room."""
        if at is None:
            light = show.draw(surface, m, s)
        else:
            r = show.draw(at, (surface,))
            s.strobe = r.strobe
            light = {"movers": r.heads, "ceiling": r.ceiling, "triangle": r.triangle, "screen": r.screen}[surface]
        return self.desk.paint(surface, light, m, s, room), s.strobe

    # ── versions of a premade show ────────────────────────────────────
    def show(self, slug: str, version: str) -> SongShow:
        return self.older[slug][version][1] if version else self.clock.shows[slug]

    def choices(self, slug: str) -> list[tuple[str, str]]:
        """(version, what people read), oldest first; the last is the design."""
        return [(v, title) for v, (title, _) in self.older.get(slug, {}).items()] + [("", TODAY), (AUTO, AUTOMATIC)]

    def version(self, slug: str) -> str:
        """Which one the song gets."""
        return self.choice.get(slug, "") if self.own else AUTO

    def other(self, slug: str) -> str:
        """The one to compare it with: chosen, or today's with the newest before it, or with the design."""
        now, all_ = self.version(slug), [v for v, _ in self.choices(slug)]
        order = [self.against.get(slug), "", *all_[-3::-1], AUTO]
        return next(v for v in order if v in all_ and v != now)

    def prefer(self, version: str | None = None, against: str | None = None) -> str:
        """Another version for the song that plays, from the next frame on; without a name the two of the comparison change places.
        against: what to compare with. Returns what is wrong, "" if nothing is."""
        with self.lock:
            if self.song is None:
                return "no song with a premade show is playing"
            slug = self.song[0]
            now, other, all_ = self.version(slug), self.other(slug), [v for v, _ in self.choices(slug)]
            if version is None:
                version = other if against is None or against == now else now
            if version not in all_ or against not in (None, *all_):
                return "no such version of this song"
            self.against[slug] = now if version == other and against is None else other if against in (None, version) else against
            self.choice[slug] = version
            if version != AUTO:
                self.own = True
        log.info("%s: %s", self.clock.shows[slug].tune.title, dict(self.choices(slug))[version])
        return ""

    def premade(self, on: bool) -> None:
        with self.lock:
            self.own = on
            if on and self.song and self.choice.get(self.song[0]) == AUTO:
                del self.choice[self.song[0]]

    def beside(self, surface: str, now: float, dt: float):
        """(light, may it flash fast) of the version that is not playing, at the same moment and with the same hand on the desk.
        None if there is nothing to compare."""
        with self.lock:
            song = self.song
            if song is None or not self.leads(self.effect):
                return None
            m = self.music.ahead(max(0.0, now - self.music.t) + LEAD[surface], dt)
            s, show, at = self._plays(surface, now, self.other(song[0]), m)
        if show is None:
            if self.twin is None or self.twin[0] != self.pick:
                self.twin = self.pick, design.Look(self.pick)
            show = self.twin[1]
        return self._light(surface, m, s, show, at, "beside")

    def _name(self, now) -> None:
        """Tells the design what the song is called, once, and only while it begins."""
        song, app = self.ears.song(), getattr(self.ears, "player", None)
        title = artist = ""
        if song.key and song.confidence >= 0.7:
            artist, _, title = song.title.rpartition(" - ")
            at = song.at(now)
        elif app is not None and app.playing and app.position >= 0:
            title, artist, at = app.title, app.artist, app.position + now - app.t
        if title and title != self.named:
            self.named = title
            if at < BEGUN_S:
                self.look.song(title, artist)

    def picture(self, now: float):
        """What the LED screen gets: finished bytes (64, 512, 3), black while something else has the room."""
        f = self._frame()
        if not self.leads(self.effect) or f is not None and f.blackout:
            return np.zeros((cfg.MATRIX_ROWS, cfg.MATRIX_COLS, 3), np.uint8)
        light = self.draw("screen", now)
        may = self.may or self.desk.on("strobe") or self.desk.on("strobe_fast")
        return wire(self.guard(light, now, may), cfg.MATRIX_BRIGHTNESS * (self.master(f) if f is not None else 1.0))

    # ── who is in charge ──────────────────────────────────────────────
    def leads(self, effect: str) -> bool:
        """Is this effect one of ours, and nothing with more right to the room playing?"""
        f = self._frame()
        return self.look is not None and effect in NAMES and not (f is not None and f.timecode == "HARD")

    def master(self, f) -> float:
        """The operator's master. The old show's own dimming before drops isn't ours, but the
        dark buttons are."""
        return float(f.operator_master) * (float(f.room_dim) if f.busk_hold else 1.0)

    def move(self, fixtures, now: float) -> bool:
        """Sets the heads for this frame, if the heads are ours. The caller finalizes and sends."""
        f = self._frame()
        if not self.leads(self.effect) or f is not None and (f.mode == "manual" or f.mover_override or f.blackout):
            return False
        heads = self.draw("movers", now)
        dt = min(0.25, now - self.moved)
        self.moved = now
        self.rig.apply(heads, fixtures, self.strobe, dt)
        return True


    # ── the desk ──────────────────────────────────────────────────────
    def one(self) -> None:
        with self.lock:
            self.reader.one()

    def state(self) -> dict:
        """Everything a dashboard shows, small enough to send thirty times a second."""
        f, m, s, song = self._frame(), self.music, self.score, self.ears.song()
        parts = dict(self.look.every) if self.look else {}
        due = m.to_drop if math.isfinite(m.to_drop) else None
        master, black = (self.master(f), bool(f.blackout)) if f is not None else (1.0, False)
        gain = 0.0 if black else master
        if not self.leads(self.effect):
            self.desk.expire(time.perf_counter())       # nobody else does while something else has the room
        return self.desk.state() | {
            "screen": self.screen is not None,
            "on": self.leads(self.effect), "authored": bool(f is not None and f.timecode == "HARD"),
            "premade": self._premade(), "know": self._knows(),
            "designs": parts, "colors": s.colors.name, "swatch": [_css(c) for c in (s.colors.main, s.colors.second, s.colors.accent)],
            "mood": s.mood, "turn": s.turn, "phrase": min(1.0, max(0.0, s.turned / 32)), "level": round(s.level, 2),
            "beat": round(m.beat % 4096, 3), "bar": round(m.bar % 1024, 4), "bpm": round(m.bpm, 1), "lock": round(m.lock, 2),
            "silent": bool(m.silent), "section": m.section, "build": round(m.build, 2), "drops": m.drops,
            "since_drop": round(min(m.since_drop, 9999), 1), "to_drop": None if due is None else round(due, 1),
            "bass": round(m.bass, 2), "mid": round(m.mid, 2), "high": round(m.high, 2), "loud": round(m.loud, 2),
            "song": {"title": song.title, "position": round(song.at(time.perf_counter()), 1), "sure": round(song.confidence, 2)} if song.key else None,
            "master": round(float(f.operator_master), 3) if f is not None else 1.0, "blackout": black, "picture": self._picture(gain)}

    def _knows(self) -> dict | None:
        """What the desk says about learning songs: a few words, and whether there is something to forget."""
        know = self.know
        k = know.state() if know is not None else None
        return k and {"text": k["text"], "id": k["id"], "songs": k["songs"], "title": k.get("title", "")}

    def _premade(self) -> dict | None:
        """The song with a premade show that plays, and which of its versions has the lights."""
        with self.lock:
            if self.song is None:
                return None
            slug, at = self.song
            v = self.version(slug)
            return {"song": slug, "title": self.clock.shows[slug].tune.title, "position": round(at, 1), "on": v != AUTO,
                    "version": v, "other": self.other(slug), "versions": self.choices(slug)}

    def _picture(self, gain) -> dict:
        """The lights as they are, in few pixels: 8 x 24 ceiling and 48 round the triangle as base64 RGB."""
        c, t, h = (self.sent.get(k) for k in ("ceiling", "triangle", "movers"))
        if c is None or t is None:
            return {}
        c = c[:, :192].reshape(8, 24, 8, 3).mean(2)
        t = t[:1008].reshape(48, 21, 3).mean(1)
        px = np.concatenate([c.reshape(-1, 3), t]) * gain
        out = {"leds": base64.b64encode((np.clip(px, 0, 1) ** (1 / 2.2) * 255).astype(np.uint8).tobytes()).decode()}
        if h is not None:
            out["heads"] = [[round(float(np.clip(d, 0, 1)) * gain, 2), k] for d, k in zip(h.dim, h.color)]
        return out


def _css(c) -> str:
    return "#%02x%02x%02x" % tuple(int(255 * min(1.0, max(0.0, float(v))) ** (1 / 2.2)) for v in c)


def catalogue() -> dict:
    """What can be chosen at the desk. Doesn't change while the program runs."""
    return {"designs": [{"name": n, "title": design.load(n).NAME, "about": design.load(n).ABOUT} for n in NAMES if n != MIX],
            "palettes": [{"name": p.name, "swatch": [_css(c) for c in (p.main, p.second, p.accent)]} for p in PALETTES.values()],
            "moods": list(MOODS), "holds": list(HOLDS), "hits": list(HITS), "levels": list(LEVELS)}


NAMES: dict[str, str] = {}            # effect name -> pick


def _effect(name: str):
    class Choreo(Effect):
        def __init__(self, wled, config):
            super().__init__(wled, config)
            from effects.led_show import LedShow
            self.authored = LedShow(wled, config)     # draws the ceiling of authored shows

        def set_show_frame(self, frame):
            self.authored.set_show_frame(frame)

        def on_enter(self):
            current.effect = self.name
            if current.pick != NAMES[self.name]:
                current.choose(NAMES[self.name])

        def on_exit(self):
            current.effect = ""

        def update(self, state):
            if not current.leads(self.name):
                return self.authored.update(state)
            light = current.draw("ceiling", time.perf_counter())
            self.wled.set_pixels((light * 255 + 0.5).astype(np.uint8))
    Choreo.name = name
    return Choreo


def triangle(renderer) -> None:
    light = current.draw("triangle", time.perf_counter())
    renderer.wled.set_pixels((light[None] * 255 + 0.5).astype(np.uint8))


def stop() -> None:
    if current is not None and current.screen is not None:
        current.screen.stop()


def _knower(listener):
    """Learns songs, unless config.py says no or a part of it is missing."""
    if not getattr(cfg, "LEARN_SONGS", True) or not hasattr(listener, "attach"):
        return None
    try:
        from know.book import FOLDER
        from know.knower import Knower
        elsewhere = os.environ.get("KNOWN_SONGS_DIR", "")           # for tests, which mustn't touch what is known
        know = Knower(listener, elsewhere or None, None if elsewhere else FOLDER.parent / "learned")
        listener.attach(know)
        log.info("Songs are learned while they play; %d are known.", len(know.book.songs))
        return know
    except Exception:  # noqa: BLE001 - the show hears live, as before
        log.exception("Songs can't be learned.")
        return None


def start(listener, director, effects: dict) -> str:
    """Adds every design to the effects list. Returns the one config.py asks for, "" for none."""
    global current
    current = Stage(listener, director, _knower(listener))
    want = str(getattr(cfg, "CHOREO", "") or "").replace(" ", "")
    NAMES.update({n: n for n in design.names() if n != "plain" or want == "plain"})
    if cfg.MATRIX_IP:
        current.screen = Screen(current.picture)
        current.screen.start()
    NAMES[MIX] = want if "," in want else ",".join([want or "forge"] * 4)
    for n in NAMES:
        effects[n] = _effect(n)
        cfg.EFFECT_HTTP_FPS[n] = 72
    if want and "," not in want and want not in NAMES:
        log.error("config.CHOREO is %r, but the designs are %s", want, ", ".join(NAMES))
        return ""
    return MIX if "," in want else want
