"""Which of our songs is playing, and where in it are we, to a few hundredths of a second.

Two sources say so: the song tracker, which knows songs from the library by ear and is exact, and
the music app (Spotify), which knows every song but is off by up to a few tenths. What we hear
settles the rest: the kicks and snares of the recording are on record, so the drums heard in the
last seconds fit at one place only.
"""
from __future__ import annotations

import re
from collections import deque

import numpy as np

from .show import SongShow

HEARD_S = 12.0          # drums looked at
REACH_S = 1.6           # how wrong the app may be
STEP_S = 0.005
SHARP_S = 0.018         # how well a heard drum has to sit
ENOUGH = 10             # drums needed
NEAR_S = 0.3             # how wrong the app usually is, at most
AGAIN = 3                # so often in a row another place must win once we know ours
CLEAR = 1.12            # how much better the best place must be than any other
LOOK_S = 0.7            # how often to look
SEEK_S = 0.8            # the app says something else by more than this: it was moved
SURE = 0.5              # confidence the song tracker needs


def plain(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())


def same_song(tune, title: str, artist: str, seconds: float) -> bool:
    if not title or plain(tune.title) not in plain(title):
        return False
    if seconds > 0 and abs(seconds - tune.seconds) > 4:
        return False                    # a remix or an edit
    return any(plain(a) in plain(artist + title) for a in tune.artists)


class SongClock:
    def __init__(self, shows: dict[str, SongShow]):
        self.shows, self.app = shows, None
        self.slug, self.off, self.known = "", 0.0, False       # off: what to add to the app's position; known: from the drums
        self.drums = deque(maxlen=200)
        self.looked = 0.0
        self.elsewhere, self.other = 0, 0.0         # how often in a row the drums fitted another place, and which

    # ── what is reported ──────────────────────────────────────────────
    def player(self, info) -> None:
        """listen.types.PlayerInfo, t on the same clock as `now` below."""
        old, self.app = self.app, info
        slug = next((k for k, t in self.shows.items() if same_song(t.tune, info.title, info.artist, info.duration)), "")
        moved = old is not None and old.position >= 0 and info.position >= 0 and abs(info.position - (old.position + (info.t - old.t) * old.playing)) > SEEK_S
        if slug != self.slug or moved:
            self.slug, self.off, self.known, self.elsewhere = slug, 0.0, False, 0
            self.drums.clear()

    def hear(self, hits) -> None:
        self.drums.extend((h.t, h.kind, h.strength) for h in hits if h.kind != "hat")

    # ── the answer ────────────────────────────────────────────────────
    def where(self, now: float, song=None):
        """(slug, seconds) or None. song: listen.types.Song."""
        if song is not None and song.key and song.confidence >= SURE:
            artist, _, title = song.title.rpartition(" - ")
            for slug, show in self.shows.items():
                if same_song(show.tune, title or song.title, artist or song.title, 0):
                    return slug, song.at(now)
            return None                 # the ear knows better than the app
        a = self.app
        if not self.slug or a is None or not a.playing or a.position < 0:
            return None
        if now - self.looked > LOOK_S:
            self.looked = now
            self._listen(now)
        return self.slug, a.position + now - a.t + self.off

    def _listen(self, now) -> None:
        while self.drums and self.drums[0][0] < now - HEARD_S:
            self.drums.popleft()
        if len(self.drums) < ENOUGH:
            return
        tune, base = self.shows[self.slug].tune, self.app.position - self.app.t
        t = np.array([d[0] for d in self.drums]) + base
        reach = np.arange(-REACH_S, REACH_S + 1e-9, STEP_S)
        fit = np.zeros(len(reach))
        for kind in ("kick", "snare"):
            mine = np.array([d[1] == kind for d in self.drums])
            notes = tune.ear[kind]
            if not mine.any() or len(notes) < 2:
                continue
            at = t[mine][None] + reach[:, None]
            i = np.clip(np.searchsorted(notes, at), 1, len(notes) - 1)
            away = np.minimum(np.abs(at - notes[i - 1]), np.abs(at - notes[i]))
            fit += (np.exp(-0.5 * (away / SHARP_S) ** 2) * np.array([d[2] for d in self.drums])[mine]).sum(1)
        # when in doubt, where we are: beats look alike, and the app is rarely off by a whole one
        fit *= 0.6 + 0.4 * np.exp(-0.5 * ((reach - self.off) / (0.08 if self.known else NEAR_S)) ** 2)
        best = int(fit.argmax())
        rival = fit[np.abs(reach - reach[best]) > 0.06].max()
        if fit[best] < 0.35 * len(self.drums) or fit[best] < CLEAR * rival:
            return
        near = slice(max(0, best - 4), best + 5)
        to = float((reach[near] * fit[near] ** 4).sum() / (fit[near] ** 4).sum())
        gap = to - self.off
        if self.known and abs(gap) > 0.08:                  # plainly elsewhere: believed when it stays so
            self.elsewhere = self.elsewhere + 1 if abs(to - self.other) < 0.03 else 1
            self.other = to
            if self.elsewhere < AGAIN:
                return
        self.elsewhere = 0
        self.off += gap if not self.known or abs(gap) > 0.08 else np.clip(gap, -0.01, 0.01)       # else glide
        self.known = True
