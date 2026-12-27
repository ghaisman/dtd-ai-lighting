"""The catalogue as text, as cards to look at, and as JSON for programs."""
from __future__ import annotations

from collections import defaultdict

import numpy as np

from .paint import DIM, HUES, INK, LINE, PANEL, Canvas, heat
from .song import HZ, ROWS, Song, hz, note
from .sounds import catalogue, words


def runs(bars):
    """[1, 2, 3, 7] -> "1-3 7" """
    out = []
    for b in sorted(set(bars)):
        if out and b == out[-1][1] + 1:
            out[-1][1] = b
        else:
            out.append([b, b])
    return " ".join(f"{a}" if a == b else f"{a}-{b}" for a, b in out)


def places(song, times, wide=150):
    """Every place, bars with the same beats together: "bars 14-16 19: beats 2, 4". """
    per = defaultdict(list)
    for t in times:
        bar, beat = song.place(t).split(":")
        per[int(bar)].append(beat)
    same = defaultdict(list)
    for bar, beats in per.items():
        same[" ".join(dict.fromkeys(beats))].append(bar)
    parts = [f"{runs(bars)}: {beats}" for beats, bars in sorted(same.items(), key=lambda x: min(x[1]))]
    lines, now = [], ""
    for p in parts:
        if now and len(now) + len(p) > wide:
            lines.append(now)
            now = ""
        now += (" | " if now else "") + p
    return lines + [now]


def text(song: Song, only=None, most=40) -> str:
    cat = catalogue(song)
    n = sum(len(v.t) for v in cat.voices)
    out = [f"{song.title}: {len(cat.voices)} voices, {len(cat.sounds)} sounds, heard {n} times" + (f", from {', '.join(song.stems)}" if song.stems else ", from the mix alone (an old recording: sounds that always come together count as one)"),
           "A letter is a voice (give it a light), the number a variant of it (another note, another ending). Places are bar: beats; beat 2.5 is the eighth after 2.",
           "Sorted by how much of the song they are. The kind is a guess, the numbers are measured. Only places where it surely sounds are listed.", ""]
    shown = 0
    for v in cat.voices:
        if only and only.upper() not in (v.id, *(f.id for f in v.sounds)):
            continue
        if not only and shown >= most:
            rest = [q.id for q in cat.voices[cat.voices.index(v):]]
            out.append(f"... and {len(rest)} quieter or rarer voices: {' '.join(rest)} (--all, or sounds {song.slug or 'SONG'} --only {rest[0]})")
            break
        out.append(f"{v.id}  {v.name.upper()}, {len(v.t)} times" + (f" ({v.sounds[0].layer})" if song.stems else ""))
        for f in v.sounds:
            if only and only.upper() not in (v.id, f.id):
                continue
            shown += 1
            what = "" if f.kind == v.name else f"{f.kind}: "
            out.append(f"  {f.id:4}{len(f.t):3} x  {what}{words(f, song)}")
            out += ["            " + x for x in places(song, f.t)]
            if len(f.strokes) > .3 * len(f.t):
                out.append(f"            swells or strikes again while it sounds ({len(f.strokes)} times in all)")
    if cat.glides and not only:
        out += ["", "GLIDES: lines that rise or fall by themselves"]
        for g in cat.glides:
            out.append(f"  {song.when(g['t0']):22}{'up  ' if g['to'] > g['from'] else 'down'} {note(g['from'])} to {note(g['to'])} ({hz(440 * 2 ** ((g['from'] - 69) / 12))} to {hz(440 * 2 ** ((g['to'] - 69) / 12))}) in {g['t1'] - g['t0']:.2f} s" + (", wide" if g["broad"] else "") + (f", {g['layer']}" if song.stems else ""))
    return "\n".join(out)


def _wrap(c, s, size, width):
    out, now = [], ""
    for w in s.split(" "):
        if c.width(f"{now} {w}", size) > width and now:
            out.append(now)
            now = w
        else:
            now = f"{now} {w}".strip()
    return out + [now]


def cards(song: Song, path, only=None, most=12, start=0):
    """One card per sound: its picture (from 50 ms before to 700 ms after it starts), what it is like, where in the song it is."""
    cat = catalogue(song)
    got = [f for v in cat.voices for f in v.sounds if not only or only.upper() in (v.id, f.id)]
    if not only:                                              # every voice shows its main sound first
        got = [v.sounds[0] for v in cat.voices] + [f for v in cat.voices for f in v.sounds[1:]]
    got = got[start:start + most]
    if not got:
        return None
    cols, w, h = 3, 510, 268
    rows = -(-len(got) // cols)
    c = Canvas(cols * w + 10, 60 + rows * h)
    c.text(10, 10, f"{song.title}: its sounds, by weight (each picture is 0.75 s)" + (f", {start + 1} to {start + len(got)}" if start or len(got) == most else ""), 32)
    names = {f.id: i for i, f in enumerate(cat.sounds)}
    for k, f in enumerate(got):
        x, y = 10 + k % cols * w, 60 + k // cols * h
        c.box(x, y, x + w - 10, y + h - 10, "#232323")
        px, py, pw, ph = x + 48, y + 8, 180, 186
        top = f.pic.max()
        c.picture(heat(f.pic.T[::-1], top - 34, top), px, py, pw, ph)
        at = lambda q: py + ph - (np.log2(q / HZ[0]) * 12 + .5) / len(ROWS) * ph      # noqa: E731
        for q in (50, 200, 1000, 5000):
            c.text(px - 6, at(q), f"{q // 1000}k" if q >= 1000 else str(q), 16, DIM, "rm")
        for q in (f.about["low"], f.about["high"]):             # what belongs to it
            c.line(px, at(q), px + 8, at(q), color=INK, width=2)
            c.line(px + pw - 8, at(q), px + pw, at(q), color=INK, width=2)
        c.text(px + pw + 12, y + 4, f.id, 32)
        c.text(px + pw + 20 + c.width(f.id, 32), y + 15, f"{len(f.t)} x", 20, DIM)
        yy = y + 44
        for line in _wrap(c, f.kind, 22, w - pw - 80):
            c.text(px + pw + 12, yy, line, 22, INK)
            yy += 25
        for line in _wrap(c, words(f, song).rsplit(", ", 1)[0], 16, w - pw - 80)[:7]:
            c.text(px + pw + 12, yy, line, 16, DIM)
            yy += 19
        # the whole song from left to right: where it sounds
        y2, sx, sw = y + h - 60, x + 10, w - 30
        c.box(sx, y2, sx + sw, y2 + 22, PANEL)
        for b in range(1, song.bars + 1, 8):
            q = sx + song.time(b) / song.seconds * sw
            c.line(q, y2 + 22, q, y2 + 27, color=LINE)
            if b % 16 == 1:
                c.text(q, y2 + 26, str(b), 14, DIM, "ma" if b > 1 else "la")
        for t in f.t:
            q = sx + t / song.seconds * sw
            c.line(q, y2 + 2, q, y2 + 20, color=HUES[names[f.id] * 0], width=2)
    c.save(path)
    return path


def data(song: Song) -> dict:
    """For a program: every place in seconds."""
    cat = catalogue(song)
    return {"title": song.title, "voices": [{"id": v.id, "kind": v.name, "sounds": [
        {"id": f.id, "kind": f.kind, "layer": f.layer, "like": words(f, song), "times": [round(float(t), 3) for t in f.t], "lengths": [round(float(x), 3) for x in f.lengths],
         "strokes": [round(b, 3) for _, b in sorted(f.strokes)]} for f in v.sounds]} for v in cat.voices],
        "glides": [{k: g[k] for k in ("t0", "t1", "from", "to", "layer")} for g in cat.glides]}
