"""Which files could a music player's title and artist mean?

File names are "Artist, Artist - Title (Some Mix).wav". Players say "Title - Some Mix",
browsers "Artist - Title (Official Video)" with a channel for the artist. The answer may
hold several versions of one song: the audio decides between them.
"""
from __future__ import annotations

import re
import unicodedata

_EXT = re.compile(r"\.(wav|mp3|flac|m4a|ogg|opus|aiff?)$", re.I)
_BRACKET = re.compile(r"[(\[{]([^)\]}]*)[)\]}]")
_FEAT = re.compile(r"\b(feat|ft|featuring)\b.*", re.I)
_DASH = re.compile(r"\s+[-–—|]\s+")
_VERSION = set("remix mix edit version vip live acoustic instrumental remaster remastered bootleg rework dub cover "
               "slowed sped extended radio original flip mashup club".split())
_EMPTY = set("official video audio lyric lyrics visualizer visualiser music hd hq 4k the a and explicit clean original "
             "mix version radio edit remaster remastered topic vevo".split())


def _words(text):
    text = unicodedata.normalize("NFKD", text).casefold()
    text = "".join(c for c in text if not unicodedata.combining(c)).replace("'", "").replace("’", "")
    return re.findall(r"\w+", text)


def _title(text):
    """(words of the title itself, words that tell versions apart)"""
    extra = _BRACKET.findall(text)
    text = _BRACKET.sub(" ", text)
    core, *tail = _DASH.split(text.strip())
    for part in tail:
        if _VERSION & set(_words(part)):        # Spotify: "Title - Someone Remix"
            extra.append(part)
        else:
            core += " " + part
    core = _words(_FEAT.sub("", core)) or [w for e in extra for w in _words(e)]    # "(Intro)"
    extra = {w for e in extra if not _FEAT.match(e.strip()) for w in _words(e)} - _EMPTY
    return frozenset(core), extra


def _split(text):
    """(artist, title) of "Artist - Title"."""
    parts = _DASH.split(text, maxsplit=1)
    return parts if len(parts) == 2 else ("", text)


def _artist(text):
    words = {w for w in _words(text)}
    return (words | {w[:-4] for w in words if w.endswith("vevo")}) - _EMPTY


class Titles:
    def __init__(self, files, durs):
        self.songs = []
        for f, d in zip(files, durs):
            artist, title = _split(_EXT.sub("", f))
            self.songs.append((_artist(artist), *_title(title), float(d)))

    def find(self, title, artist="", duration=0.0, most=4):
        """Row numbers of the songs that fit, best first."""
        said = [(_artist(artist), *_title(title))]
        a, t = _split(title)
        if a:
            said.append((_artist(a) | _artist(artist), *_title(t)))
        found = {}
        for who, core, extra in said:
            if not core:
                continue
            for i, (who2, core2, extra2, dur) in enumerate(self.songs):
                same = len(core & core2) / max(len(core | core2), 1)
                if same < 0.75:
                    continue
                close = duration > 0 and abs(duration - dur) < 3
                artist_ok = bool(who & who2)
                if not (artist_ok or close or not who or not who2):
                    continue
                score = same + artist_ok + 0.5 * close
                score += 0.5 if extra == extra2 else -0.25 * bool(extra ^ extra2)
                found[i] = max(found.get(i, 0), score)
        return sorted(found, key=lambda i: (-found[i], i))[:most]
