"""What a music app on this PC says it is playing, from the Windows media session
(the thing behind the media keys: Spotify, browsers, most players).

    player = PlayerWatcher(callback, clock)      # callback(PlayerInfo) runs on its own thread
    player.start()                        # False where there is no such thing

Needs `pip install winrt-Windows.Media.Control` on Windows. On a Mac it asks Spotify. Elsewhere it does nothing.

An app reports its position only now and then, with the wall clock time at which it was
true, and often says nothing when it is resumed or changes track. Reports turns that
into a position for right now, or -1 when only a stale one is known.

The sessions are polled: reading them is cheap, and change events would need handlers
added to and removed from every app that comes and goes.
"""
from __future__ import annotations

import asyncio
import atexit
import logging
import os
import signal
import sys
import threading
import time
from dataclasses import dataclass

from .types import PlayerInfo

log = logging.getLogger(__name__)

POLL_S = 0.25
REPEAT_S = 5.0              # say it again this often while playing
JUMP_S = 0.7                # position off by more than this from what was said: a seek


@dataclass(frozen=True)
class Shot:
    """One look at one app."""
    app: str = ""
    title: str = ""
    artist: str = ""
    playing: bool = False
    duration: float = 0.0
    position: float = 0.0       # as the app last reported it ...
    updated: float = 0.0        # ... at this wall clock time (s since 1970)
    rate: float = 1.0


class Reports:
    """Turns looks into news worth passing on."""

    def __init__(self):
        self.shot = None
        self.pos, self.at = -1.0, 0.0   # position at wall clock time `at`
        self.moved = -1e9               # when the app last reported a position
        self.sent = None                # (PlayerInfo, wall clock time)

    def look(self, shot, wall, t):
        """`shot` is None when no app has a session. Returns PlayerInfo or None."""
        if shot is None:
            shot = Shot()
        self._place(shot, wall)
        self.shot = shot
        pos = self.pos
        if not shot.title or shot.duration and pos > shot.duration + 2:
            pos = -1.0
        info = PlayerInfo(shot.title, shot.artist, shot.duration, pos, shot.playing, shot.app, t)
        if not self._news(info, shot.rate, wall):
            return None
        self.sent = info, wall
        return info

    def _place(self, shot, wall):
        old = self.shot
        same = old and (old.app, old.title, old.artist) == (shot.app, shot.title, shot.artist)
        if old and old.app == shot.app and (old.position, old.updated) == (shot.position, shot.updated):
            if old.playing and self.pos >= 0:
                self.pos += (wall - self.at) * old.rate
            if not same and self.pos > wall - self.moved + 2:
                self.pos = -1.0                         # still the last track's position
        else:
            age = wall - shot.updated
            if not 0 <= age < max(shot.duration, 1.0):  # some apps leave the time empty
                age = 0.0
            self.pos = shot.position + (age * shot.rate if shot.playing else 0.0)
            self.moved = wall
        self.at = wall

    def _news(self, info, rate, wall):
        if self.sent is None:
            return bool(info.title)
        old, then = self.sent
        what = [(i.app, i.title, i.artist, i.duration, i.playing, i.position >= 0) for i in (old, info)]
        if what[0] != what[1]:
            return True
        expected = old.position + (wall - then) * rate * old.playing
        return abs(info.position - expected) > JUMP_S or (info.playing and wall - then >= REPEAT_S)


def choose(sessions):
    """Which of [(playing, current)] to listen to: one that plays, else Windows' own pick."""
    best = max(range(len(sessions)), key=lambda i: (sessions[i][0], sessions[i][1]), default=None)
    return best if best is not None and any(sessions[best]) else None


async def _open_windows():
    """Returns an async function that takes a Shot of the app that matters."""
    from winrt.runtime import ApartmentType, init_apartment
    from winrt.windows.media.control import GlobalSystemMediaTransportControlsSessionManager as Manager
    from winrt.windows.media.control import GlobalSystemMediaTransportControlsSessionPlaybackStatus as Status

    init_apartment(ApartmentType.MULTI_THREADED)
    manager = await Manager.request_async()

    async def read():
        current = manager.get_current_session()
        current = current.source_app_user_model_id if current else None
        found = []
        for s in manager.get_sessions():
            app, info = s.source_app_user_model_id, s.get_playback_info()
            found.append((info.playback_status == Status.PLAYING, app == current, app, info, s))
        i = choose([f[:2] for f in found])
        if i is None:
            return None
        playing, _, app, info, s = found[i]
        media = await s.try_get_media_properties_async()
        line = s.get_timeline_properties()
        return Shot(app, media.title if media else "", media.artist if media else "", playing,
                    (line.end_time - line.start_time).total_seconds(),
                    (line.position - line.start_time).total_seconds(),
                    line.last_updated_time.timestamp(), info.playback_rate or 1.0)

    return read


# Spotify on a Mac answers questions from scripts. One script that keeps asking is far cheaper
# than one for each question. macOS asks once whether the terminal may control Spotify.
ASK_SPOTIFY = """
set sep to tab
repeat
  if application id "com.spotify.client" is running then
    tell application id "com.spotify.client"
      try
        log (name of current track) & sep & (artist of current track) & sep & (duration of current track) & sep & (player position) & sep & (player state as text)
      on error number n
        if n is -1743 then log "no permission"
        log "-"
      end try
    end tell
  else
    log "-"
  end if
  delay 0.4
end repeat"""


def shot_of(line: str):
    """One line of ASK_SPOTIFY as a Shot, None when nothing is loaded."""
    p = line.rstrip("\r\n").split("\t")
    if len(p) != 5:
        return None
    number = lambda s: float(s.replace(",", "."))  # noqa: E731 - some countries write 12,5
    return Shot("Spotify", p[0], p[1], p[4] == "playing", number(p[2]) / 1000, number(p[3]), time.time())


async def _open_mac():
    script = await asyncio.create_subprocess_exec("osascript", "-e", ASK_SPOTIFY, stdin=asyncio.subprocess.DEVNULL,
                                                  stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.PIPE)

    def close():
        atexit.unregister(close)
        if script.returncode is None:
            try:
                os.kill(script.pid, signal.SIGKILL)
            except OSError:
                pass

    atexit.register(close)

    async def read():
        line = await script.stderr.readline()
        if not line:
            raise RuntimeError("Spotify can't be asked (is it installed, and is the terminal allowed to control it?)")
        if line.startswith(b"no permission"):
            raise RuntimeError("allow it in System Settings > Privacy & Security > Automation: your terminal app, Spotify")
        return shot_of(line.decode("utf-8", "replace"))

    read.close = close
    return read


class PlayerWatcher(threading.Thread):
    def __init__(self, callback, clock=time.perf_counter, open_=_open_mac if sys.platform == "darwin" else _open_windows):
        super().__init__(daemon=True, name="PlayerWatcher")
        self.callback, self.clock, self.open = callback, clock, open_
        self._halt = threading.Event()

    def start(self):
        if self.open is _open_windows:
            try:
                import winrt.windows.media.control  # noqa: F401
            except ImportError as e:
                log.info("no news from music apps: %s", e)
                return False
        super().start()
        return True

    def stop(self):
        self._halt.set()

    def run(self):
        asyncio.run(self._run())

    async def _run(self):
        reports, read, failed = Reports(), None, 0
        while not self._halt.is_set():
            # Whatever goes wrong here, the night goes on: an app just closed, Windows is
            # busy, a part of the package is missing. Try again, ever more patiently.
            try:
                read = read or await _within(self.open(), 10)
                info = reports.look(await _within(read(), 3), time.time(), self.clock())
                if info:
                    self.callback(info)
                failed = 0
            except Exception as e:
                failed += 1
                if failed in (4, 40):
                    log.warning("no news from music apps: %r", e)
                if failed >= 4:
                    _close(read)
                    read = None                         # start over
            await asyncio.sleep(min(POLL_S * 2 ** failed, 30))
        _close(read)


def _close(read) -> None:
    getattr(read, "close", lambda: None)()


async def _within(call, seconds):
    """Like wait_for, but that waits on for a call that ignores being cancelled, and one
    hung app would silence all of them."""
    task = asyncio.ensure_future(call)
    done, _ = await asyncio.wait({task}, timeout=seconds)
    if not done:
        task.cancel()
        raise TimeoutError(f"no answer in {seconds} s")
    return task.result()
