"""Levity & Lhasa Petik, "Rising Tides": the sea comes into the room, and her voice is the only warm light in it.

The eight strips are a tide gauge, the triangle is a lamp that hangs over the water, and that lamp is her: amber, single, high notes at
the crowd's right, low ones left, dark where she breathes. The LED screen under it (rising_tides_screen.py) is the place where one looks
through the surface: from above while the song is dry, cut in half at the water line in drop 1, from below in drop 2, and at the
end up through it into the sun.
The first drop is a storm seen from land. Then the tide goes out, comes again higher, and draws back while the tempo bends: eight
chords, eight strips, until all of it is one white line at the back wall. In the last drop there is no dry land; the light that comes
through the surface, rose and then gold, is hers.

WHAT IS HEARD (read off the sharp pictures of the desk; the tables below are its notes, place by place)
    her         phrases with real gaps between them, s and t like spray, long notes that slide (18:3, 149:3), breaths (36:4.5). Bars 65 to 88
                are one 8 bar loop of her in pieces; in 80, 84 and 88 its last note is held over the bar.
    the wall    one chord that they cut with scissors. It is eight voices, F3 to D7, and each beats at its own speed: most of them in eighths (4.8 Hz),
                D6 in sixteenths (9.6), A5 slowly (1.7). In the drops only the cuts make the rhythm, and they change every bar: WALL.
    its kin     o a short narrow scrap of it, c the same chord without air, g with noise, r a wah that opens, f one that falls shut.
    glass       57:2 and 57:4: high, thin, ringing out into silence (m)
    zips        60 ms long, from the top to the bottom of the spectrum (z): two in bar 56, seven in bar 114
    lines       a lone tone over the void before each kick (l), a whistle that trembles in 32nds after one low tom (t, v: 54, 112, 136)
    hey         her, one torn syllable on E6, on beat 4 after the first snares: 50, 108, 124, 128 (h)
    drums       kick: a blow into the sub. Snare on 3. In 57, 115 and 131 it repeats eight times in 32nds and dies; in 58 it falls: F4, C4, F3.
    sub         under everything, or cut off with the snare. The climbs 64:3 and 138:3 (75 to 110 Hz) are answered by the falls 65 and 139 (83 to 40 Hz).
What comes back changed: 59 is 51 with two scraps cut out; 110 has zips where 52 had chords; 114 is 56 torn to shreds; 116 answers with six chords
in triplets where 58 had falling snares; 111 has the bass cut away; 125, 129 and 133 have hats in 32nds and hold the chord that was chopped.
Outside the drops: a muffled kick on 1 and 3.5 and a soft snare from 67 on and again from 141 to the end, the pulse of the tide far out.

WHO IS WHO
    sub, bass   the body of the water: how far it reaches, how much it glows
    wall        strands of light in it, one voice a strip; where the chord is cut, they are gone and only the deep glow of the sub is left
    kick        a breaker from the back wall over the crowd to the booth edge of the triangle
    snare       white: foam on the line in the grooves, lightning in the storm, a tear in the surface in drop 2
    voice       amber
Rows count from the booth (0) to the back (7). SCENES at the end is the whole song.
"""
from __future__ import annotations

from functools import lru_cache
from math import cos, exp, floor, pi, sin

import numpy as np

from choreo.room import BOOTH, LEDS, MID, STRIPS, TRI_RING, TRI_SIDE, TRI_TIP, TRI_X, X as _X
from choreo.songs.tune import Tune

ABOUT = "The sea rises strip by strip over your heads, draws back, and comes for good; her voice is the only warm light, and in the end it is the sun."
SCREEN = True

T = Tune("rising_tides", "second")
TAU = 2 * pi

# ── colours: one sea at a time ────────────────────────────────────────────────────────────
c3 = lambda *x: np.array(x, np.float32)  # noqa: E731
AMBER, CANDLE = c3(1, .30, .03), c3(1, .58, .2)            # her light, and the heart of it
FOAM, GLARE = c3(.70, .90, 1), c3(1, .74, .42)             # what breaks: by night, and in the sun


def _ramp(*stops):
    """The colours of one sea, by height: 0 black, 1 as bright as it is colourful, 1.3 foam."""
    at = [s[0] for s in stops]
    return np.stack([np.interp(np.linspace(0, 1.3, 256), at, [s[1][i] for s in stops]) for i in range(3)], 1).astype(np.float32)


JADE = _ramp((0, (0, 0, 0)), (.2, (0, .02, .022)), (.45, (0, .14, .11)), (.75, (0, .55, .36)), (1, (.0, .95, .56)), (1.13, (.3, 1, .7)), (1.3, FOAM))
NIGHT = _ramp((0, (0, 0, 0)), (.2, (0, .003, .035)), (.45, (0, .02, .25)), (.75, (0, .08, .8)), (1, (0, .22, 1)), (1.13, (.3, .55, 1)), (1.3, FOAM))
STORM = _ramp((0, (0, 0, 0)), (.2, (.012, 0, .035)), (.45, (.07, 0, .26)), (.75, (.21, 0, .85)), (1, (.30, 0, 1)), (1.13, (.5, .3, 1)), (1.3, FOAM))
DEEP = _ramp((0, (0, 0, 0)), (.2, (0, .008, .05)), (.45, (0, .05, .28)), (.75, (0, .27, .78)), (1, (0, .54, 1)), (1.13, (.12, .78, 1)), (1.3, FOAM))
ROSE = _ramp((0, (0, 0, 0)), (.2, (.04, 0, .015)), (.45, (.28, 0, .09)), (.75, (.85, .01, .26)), (1, (1, .04, .30)), (1.13, (1, .3, .35)), (1.3, c3(1, .85, .66)))
GOLD = _ramp((0, (0, 0, 0)), (.2, (.04, .004, .002)), (.45, (.3, .045, .012)), (.75, (.9, .17, .035)), (1, (1, .30, .055)), (1.13, (1, .5, .2)), (1.3, c3(1, .85, .6)))


def dye(h, sea, other=None, u=0.0):
    """Height to light, in the colours of a sea, or part of the way from it to another."""
    if other is not None and u > 0:
        sea = sea + (other - sea) * min(u, 1.0)
    return sea[(np.clip(h, 0, 1.3) * (255 / 1.3)).astype(np.int32)]


# ── the score, 1: her. beat/length note, or note>note where she slides; lengths in beats ──────
HER = """
1   1.15/.8 F5   2.09/1.8 D5   4.02/.6 D5>F5   4.74/.4 F5
2   1.1/.7 D5   1.82/.75 D5>E5   3.13/.4 C5   3.63/.35 A5   4.01/.3 D5   4.38/.2 D5   4.6/1.6 F5>A5
3   2.03/1.6 B5>F5
4   3.0/.4 C5   3.5/.5 D5>E5   4.01/.42 C5   4.48/.45 D5
5   1.0/.95 F5   2.08/2.2 A5
6   2.8/.2 C5   3.04/.28 C5   3.34/.4 D5   4.12/.3 C5   4.66/.3 D5   4.99/.8 F5
7   2.02/3.6 A5
8   4.03/.9 D5>F5
9   1.09/1.2 B5>C6   2.55/1.2 C5>D5   4.11/1.5 F5
10  1.68/.3 D5   2.02/.6 F5   3.03/.45 F5   3.52/1.4 D5>F5
11  1.02/.2 B5   1.22/.9 B5>C6   2.73/.58 D5   3.32/.5 C5   4.12/1.4 C5>G5
12  3.44/.7 E5>D5   4.5/.5 D5
13  1.23/.8 C6   2.5/.9 D5   4.04/1.3 F5
14  1.43/.6 D5   2.12/.45 F5   2.57/.5 D5   3.06/.55 F5   3.65/.55 C5   4.5/.6 D5>F5
15  1.2/.9 F5   2.5/.8 G4>A#4   3.65/.22 G5   3.89/1.8 G5
16  1.71/.7 C6>G5   2.6/1.1 F5
17  3.08/.34 A4>C5   3.77/.3 A4   4.58/2.4 A4
18  3.02/.55 A4   3.6/.95 A#4>F4   4.65/.35 F4
19  2.5/.25 G4   3.12/.36 A4>C5   3.82/.34 A4   4.62/.75 A#4>A4
20  1.85/1.3 A4   3.62/.8 G#4>A4
21  3.13/.5 C5   3.65/1.7 A4
22  1.6/.8 A4>A#4   2.42/.5 A#4>G4   3.59/.5 A4   4.1/.7 D5>F4
23  1.03/.55 F4   2.06/.45 G#4>A#4   2.98/.45 F4   3.99/.5 A4>C5   4.55/.4 C5
24  1.0/1.4 F5   2.44/.4 D5   3.0/.5 G5   3.6/.5 D5   4.5/.45 D5
25  1.23/.5 F5   1.98/1.1 D5
26  2.98/.45 C5   3.55/.4 D5   3.98/.5 G5   4.48/.25 D5   4.73/.3 A4
27  1.99/1.5 A5
28  2.98/.45 C5   3.47/.45 D5   3.98/.3 C5   4.72/.25 F5
29  1.2/.45 F5   1.99/.8 D5
30  2.98/.45 C5   3.73/.24 C5   3.98/.45 D5   4.73/.5 D5
31  1.67/.3 G#4   1.98/1.2 A5
32  3.98/.7 D5   4.73/.5 A5
33  1.23/.6 F5   2.26/.7 D5   3.99/.75 F5   4.76/.5 E5
34  1.52/.4 D5>F5   1.99/.45 F5   2.49/.45 D5   2.99/.45 E5   3.47/.4 D5   3.98/.5 F5   4.51/.4 D5
35  1.05/.5 A5   1.28/.5 E5   2.48/.8 D5   3.99/2.0 G5
36  1.28/.4 C5   3.49/.45 C5   4.47/.5 D5>F5
37  1.23/.6 F5   2.51/.8 D5   3.99/1.3 F5
38  1.38/.4 A#4   1.99/.5 F5   3.02/.45 F5   3.75/.4 C5   4.45/.5 D5
39  1.25/.75 A4   2.32/.8 C5   3.98/.8 G5
40  1.27/.6 G5>C6   2.04/2.8 C6
41  1.0/2.5 C6   4.04/.9 D6
42  1.05/1.0 G5>A5   2.05/.7 A5   3.0/.7 D5   4.04/.85 G5
43  1.05/1.2 E5   2.31/.5 E5   3.02/.7 A5   4.0/.6 D5>E5
44  1.01/.6 D5>F5   2.19/.4 E5   3.0/1.2 A5   4.45/.4 D5
45  1.25/.7 F5   2.49/.8 D5   3.99/1.3 F5
46  1.55/.4 D5   2.07/.5 F5   2.99/.7 F5   4.06/.4 C5   4.55/.4 D5
47  1.05/.8 A4   2.3/.8 C5   3.2/.6 C5   4.07/.9 G5
48  1.2/.5 A5>C6   1.7/3.2 C6
65  2.0/.3 F5   3.01/.4 E5   3.49/.4 F5   3.99/.4 F5
66  2.4/.6 A5   3.33/.3 F5   3.7/.4 F5   4.31/.6 A5
67  1.0/.85 C6>C5   2.0/.6 C5   2.61/.35 D5   3.01/.4 D5>F5   3.49/.4 E5   4.0/.4 C5   4.5/.4 F5
68  1.0/.75 A5>D5   2.01/.6 C5   3.1/.3 D5   3.5/.4 F5   3.96/.5 E5   4.53/.45 F5
69  1.0/1.0 B5>A5   2.0/.75 D5   2.94/.5 D5   3.6/.35 C5   4.0/.9 C5>A5
70  1.05/.45 D5   2.0/.6 A5   2.91/.45 E5   3.4/.4 F5   4.0/.6 E5
71  1.02/.5 E5>D5   2.01/.7 D5   3.0/.5 D5   3.5/.35 C5   4.0/.95 C5>E5
72  1.2/.7 F5   2.39/.5 D5   3.0/.45 F5   3.5/.4 A5
80  1.0/3.7 A5   4.99/.1 C5
84  1.24/.6 D5   2.75/2.2 G5
88  1.24/.5 D5   2.4/2.5 G5
89  1.0/1.4 G5>C5   3.25/.5 G5
90  3.0/.7 F4>A4   4.0/1.0 D4
91  1.1/.8 F4   1.99/1.4 A4>D4
92  3.3/.35 D4   3.64/.6 C4>D4   4.4/.5 D4
93  1.07/.7 F4   2.15/1.8 D5
94  3.0/.45 C5   3.65/.5 C5>D5   4.65/.7 G5>C5
95  1.99/3.4 A4
96  3.91/.5 F5>D5   4.48/.4 D5   4.96/1.0 F5
97  2.2/.4 F5   2.66/.7 D5   3.67/.4 E5   4.16/2.5 F5
98  2.98/.5 D6   3.49/.5 D5   3.99/.45 F5   4.6/.4 D5
99  1.15/.8 C6   2.48/.5 D5   3.98/2.6 G5>C6
100 2.5/.7 G5   3.3/.6 A4   4.41/.5 D4
101 1.24/.8 F5   2.66/.9 D5   3.92/1.4 F5
102 1.9/.9 F5   3.2/.5 D5   3.98/.8 C5
103 1.1/.8 A4   2.35/1.2 A4>C5   4.12/.9 G5
104 1.2/.5 A5>C6   1.7/3.2 C6
131 2.0/.5 A4>G4
139 1.07/1.2 F5   3.15/2.7 D5>F5
140 3.0/.9 F5>C5   4.4/.5 D5
141 1.3/.9 C5   3.1/.8 E5   4.6/.35 G5
142 1.05/1.1 G5   3.2/.6 F5   4.1/.6 D5>C#4   4.7/.3 G5
143 1.0/1.2 F5   3.25/.5 D5
144 1.0/.8 D5   2.42/.6 D5   3.1/.9 F5
145 1.2/.7 F5   3.0/.6 A#4
146 1.2/.6 D6   2.76/.25 C5   3.1/1.0 C6
147 1.05/.8 D5   3.15/1.8 F5
148 3.02/.7 A#4>D5   3.9/.55 C5>G4   4.5/1.9 G5>A5
149 2.5/.45 A5   3.0/1.6 A5>B3   4.6/.4 E4
150 3.0/.6 E5   4.02/.4 A5   4.64/.4 G5
151 1.0/1.3 F5   3.25/.7 D5   4.68/.4 D5
152 2.5/.5 D5   3.01/.5 E5   4.26/.9 G5
153 1.0/1.0 C5   2.76/.6 F4   3.6/.6 D5
154 1.21/.75 D6>A5   2.4/.3 A4
"""
# her consonants and breaths: noise between 5 and 12 kHz that no drum makes. beat/length
SIGHS = """
1 1/.18   2 2.66/.45   3 1.53/.32 2.06/.17   4 3/.2 4.76/.25   5 1.73/.4   7 1.43/.46   9 1.7/.45 3.76/.23   11 3.9/.23   16 3.84/.33
17 2.6/.1 3.38/.3   18 3.0/.12   19 1.87/.35 2.95/.1 3.42/.26 4.38/.2   20 1.7/.1 3.45/.2   21 1.86/.43 2.7/.45   22 3.01/.32 3.47/.37   23 1.64/.28 3.56/.25   24 4.75/.25
26 2.73/.44   27 1.47/.35   28 4.74/.18   29 1.62/.47   31 1.3/.49   33 3.68/.18   35 1.98/.55 3.77/.33   36 2.96/.35 4.47/.5   42 4.29/.32   46 1.9/.1
70 3.76/.24 4.67/.33   72 3.5/.2 4.2/.35   78 3.77/.35 4.73/.27   83 1.85/.2   87 1.85/.2   95 1.2/.6 2.4/.3   97 3.7/.2   103 2.4/1.0
142 3/.1   143 1/.12 3.1/.15   144 3/.1   145 1/.1 3/.1   150 4.4/.3   156 1/.1
"""
_STEP = dict(C=0, D=2, E=4, F=5, G=7, A=9, B=11)


def _midi(n):
    return _STEP[n[0]] + ("#" in n) + 12 * (int(n[-1]) + 1)


def _notes():
    """[(start, end, from, to)], seconds and places across the room."""
    rows = {}
    for r in HER.split("\n"):
        if r.strip():
            p = r.split()
            rows[int(p[0])] = [(float(a.split("/")[0]), float(a.split("/")[1]), *(_midi(x) for x in (n.split(">") * 2)[:2])) for a, n in zip(p[1::2], p[2::2])]
    for bar in range(65, 73):                              # the loop: her in pieces, three times over
        for again in (8, 16):
            rows.setdefault(bar + again, rows[bar])
    out = []
    for bar in sorted(rows):
        for b, n, p, q in rows[bar]:
            out.append((T.time(bar, b), T.time(bar, b + n), *(float(np.clip((x - 73) / 11, -1, 1)) * 1.12 for x in (p, q))))
    return np.array(sorted(out))


def _sighs():
    out, bar = [], 0
    for p in SIGHS.split():
        if "/" in p:
            b, n = map(float, p.split("/"))
            out.append((T.time(bar, b), T.time(bar, b + n)))
        else:
            bar = int(p)
    return np.array(out)


NOTES, SPRAY = _notes(), _sighs()
FPS = 100


def _lamp():
    """Where the lamp is and how bright, 100 times a second. She is there at once and goes softly; between two phrases the lamp waits in the dark."""
    n = int(T.seconds * FPS) + 100
    t = np.arange(n) / FPS
    x, on = np.zeros(n), np.zeros(n)
    for k, (a, b, p, q) in enumerate(NOTES):
        b = min(b, NOTES[k + 1, 0]) if k + 1 < len(NOTES) else b
        i = int(a * FPS)
        u = np.clip((t[i:] - a) / max(.05, b - a), 0, 1)
        x[i:] = p + (q - p) * u * u * (3 - 2 * u)
        env = np.minimum(1, (t[i:] - a + .012) / .024) * np.where(t[i:] < b, .62 + .38 * np.exp(-(t[i:] - a) / .16), .64 * np.exp(-(t[i:] - b) / .10))
        on[i:] = np.maximum(env, on[i:] * np.where(t[i:] < a + .03, 1, 0)) if i else env
    k = np.exp(-np.linspace(-2, 2, 7) ** 2)
    return np.convolve(np.pad(x, 3, "edge"), k / k.sum(), "valid"), on


LAMP_X, LAMP_ON = _lamp()

# ── the score, 2: the wall in the drops. A sign is a 32nd, a letter starts something, - it sounds on, . it is cut off ──
#    w wall  o scrap  c without air  g with noise  r opens  f falls  m glass  z zip  l lone tone  v whistle  t tom  h hey
WALL = {
    49: ".w------ -------- -------- --------", 50: "-------- -------. ........ h---h---",
    51: "....w--- w---w--- ----w--- w---w---", 52: "w--...w- ..w-w--. ..o-w--- ..o-w---",
    53: "..w----- -------- ----w--. w--.w--.", 54: "w--w-w-w ..o-w--. ----w--. t---v---",
    55: "....w--- w---w--- ----w--- l-------", 56: "w--...w- .w--w--. ..z.z... h---h---",
    57: "........ m-----.. ........ m-------", 58: "m------. ..m-.... ........ ........",
    59: "....w--- ..o-w--- ---...o- w--.w--.", 60: "..o-..o- ..o-w--. ..o-w--. r-------",
    61: "..w----- w--...o- ..g----- w--.w--.", 62: "w--...o- ..w-w--. ..z.w--- .l------",
    63: "..w----- w---w--. ..g----- w---w---", 64: "w--..... ...w---- r------- --------",
    107: ".w------ -------- -------- --------", 108: "-------- -------- ..z..... h---h---",
    109: "....w--- w---w--- ----w--- w---w---", 110: "w--...w- ..w-w-w- ..z.z.z. w-w-w---",
    111: "..c----- -------- ....w--. ..w-w-w-", 112: "w--w-w-w ..w----. ..o-w-o- t-v-----",
    113: "....w--- w---w--- ----w--- l-------", 114: "z.z...w- .w--w--. ..z.z.z. z.z.w---",
    115: "........ m-----.. ........ m-------", 116: "m------. ..m-.... c--c-c-- c--c-f--",
    117: "....w--- ..o-w--- ---...o- w--.w--.", 118: "..o-..o- ..o-w--. ..o-w--. r-------",
    119: "..w----- w--...o- ..g----- w--.w--.", 120: "w--...o- ..w-w--. ..z.w--- .l------",
    121: "..c----- c---c--. ..g----- w---w---", 122: "w------. ...w---. ..o-w--- ..o-w---",
    123: "..w-w-.. w---.... w----... ..w-....", 124: "w---.... w---.... ..z.w-w- h-------",
    125: "....w--- -------- w------- --------", 126: "w--...w- ..o-w--. ..w-w-w- w---w---",
    127: "....w--- ..w----- ..o-w--. ..w-w--.", 128: "..w--.o- w--.w--. w---w-o- h-------",
    129: "...ow--- w---w--- ----w--- w---..w-", 130: "w--...w- .w--w--. ...l---- ----l---",
    131: "..o-f--- ----.... ........ r-------", 132: "-------- ..m-.... .c------ ----f---",
    133: "....w--- -------- w------- --------", 134: "w--...w- .o--w--. ..o-w--. ..o-w---",
    135: "..o-w--- w--...o- ..g----- w---w---", 136: "w--...w- ..o-w--. ..o-w--. v-------",
    137: "..c----- -------- w------- --------", 138: "w--..... .w------ r------- --------",
}
KICKS = (0, 6.5, 8, 12.5, 13, 16, 21, 24, 28.5, 29, 32, 37, 40, 44.5, 45, 48, 49.5, 52.5, 53, 56, 60.5, 61)                      # beats of the drop
SNARES = (6, 7, 10, 14, 22, 26, 30, 34, 38, 38.5, 39.2, 42, 46, 50, 54, 58, 62)
KICKS2 = (0, 6.5, 8, 12.5, 13, 16, 19, 21, 24, 28.5, 29, 32, 37, 40, 44.5, 45, 48, 49.5, 52.5, 53, 56, 60.5, 61,
          64, 64.75, 65.5, 66, 66.75, 67.5, 68, 68.75, 69.5, 72, 76.5, 77, 80, 82, 83, 84, 88, 91.5, 92.5, 93, 96, 101, 104, 108.5, 109, 112, 113.5, 116.5, 117, 120, 124.5, 125)
SNARES2 = (6, 7, 10, 14, 18, 22, 26, 30, 34, 38, 42, 46, 50, 54, 58, 62, 70, 71, 74, 78, 86, 90, 94, 98, 102, 106, 110, 114, 118, 122, 126)
DROP1, DROP2 = 49, 107                                     # bars
ECHO = (57, 115, 131)                                      # bars whose snare repeats in 32nds
TICKS = tuple((bar - 1) * 4 + b for bar in (63, 111, 121, 137) for b in (.5, .75, 1, 1.5))                                      # four dry hats alone over a hole
TRILL = ((125, 126), (129, 129.4), (133, 134))          # hats in 32nds
HEAVE = tuple(sorted((bar - 1) * 4 + b for bar in (61, 119, 135) for b in (2.1, 2.6, 3.1, 3.6, 4.1)))                            # the sub pushes from below
# the drums outside the drops, bar: beats
SOFT_KICKS = {41: (1, 2, 4), 42: (2, 4), 43: (1, 2, 4), 44: (2, 4), 65: (3.5,), 66: (1, 3.5), 67: (3.5,), 68: (1, 3.5), 69: (1, 3.5), 70: (1, 3.5), 71: (1, 3.5), 72: (1, 3.5),
              141: (3.5,), 142: (1.5, 2, 3.5), 143: (1, 3.5), 144: (1, 2, 3.5), 145: (1, 3.5), 146: (1, 3.5), 147: (1, 3.5), 148: (1, 2, 3.5, 4.5), 149: (1.1, 3.5),
              150: (1, 1.5, 2, 3.5), 151: (1, 3.5), 152: (1, 2, 3.5), 153: (1, 3.5), 154: (1,)}
SOFT_SNARES = {bar: (2, 4) for bar in range(65, 73)} | {bar: (3,) for bar in range(139, 154)}
at_beats = lambda table: tuple((bar - 1) * 4 + b - 1 for bar, bs in sorted(table.items()) for b in bs)  # noqa: E731
FAR_KICKS, FAR_SNARES = at_beats(SOFT_KICKS), at_beats(SOFT_SNARES)


def _chops():
    """(starts, ends, kinds) of everything in WALL, in beats of the song."""
    out, open_ = [], None
    for bar, row in WALL.items():
        for k, c in enumerate(row.replace(" ", "")):
            b = (bar - 1) * 4 + k / 8
            if open_ and c != "-":
                out.append((*open_[:1], b, open_[1]))
                open_ = None
            if c not in "-.":
                open_ = (b, c)
        if open_ and bar + 1 not in WALL:
            out.append((open_[0], bar * 4.0, open_[1]))
            open_ = None
    return np.array([o[0] for o in out]), np.array([o[1] for o in out]), "".join(o[2] for o in out)


CHOP_AT, CHOP_END, CHOP_KIND = _chops()


class Chop:
    """What the wall does right now: kind ("" while it is cut off), age in seconds, u 0..1 through it, n its number, last: the kind before the cut, gone: seconds since that,
    loud: how bright a cut shows it, hard at first; and where one piece is glued to the next, the scissors are seen for a blink."""
    __slots__ = ("kind", "age", "u", "n", "last", "gone", "beats", "loud")

    def __init__(self, beat):
        i = int(np.searchsorted(CHOP_AT, beat + .02, "right")) - 1          # 8 ms early rather than a frame late
        self.n, self.kind, self.last, self.age, self.u, self.gone, self.beats = i, "", "", 9.0, 1.0, 9.0, 0.0
        if i >= 0:
            a, b, k = CHOP_AT[i], CHOP_END[i], CHOP_KIND[i]
            self.last, self.age, self.gone, self.beats = k, max(0.0, beat - a) * T.beat_s, max(0.0, beat - b) * T.beat_s, b - a
            self.u = min(1.0, max(0.0, (beat - a) / (b - a)))
            if beat < b - .02:
                self.kind = k
        glued = self.kind and i + 1 < len(CHOP_AT) and CHOP_AT[i + 1] - CHOP_END[i] < .01 and b - beat < .08
        self.loud = (.84 + .46 * exp(-self.age / .08)) * (.45 if glued else 1.0)


# ── places ────────────────────────────────────────────────────────────────────────────────
ROW = np.arange(STRIPS, dtype=np.float32)[:, None]
X = _X[0].astype(np.float32)[None]                        # metres across; + is the crowd's right when they face the booth
W = X / X.max()
AW = np.abs(W)
VEE = TRI_SIDE != 0                                        # the two sides that reach over the crowd; side 0 is the booth edge
EDGE = ~VEE
RNG = np.random.default_rng(143)
CHANCE = RNG.random((8, 256)).astype(np.float32)
GRAIN = np.stack([np.convolve(RNG.random(LEDS + 8), np.ones(9) / 9, "valid") for _ in range(STRIPS * 2)]).astype(np.float32)
GRAIN = ((GRAIN - GRAIN.min()) / np.ptp(GRAIN)).reshape(2, STRIPS, LEDS)          # soft flecks, a hand wide
FAR_OUT = np.hypot(W * 1.05, (ROW - 3.4) / 3.9)            # from the middle of the ceiling: 1 at the walls
RATE = c3(4.64, 9.57, 1.66, 4.88, 3.71, 4.98, 4.88, 1.46)[:, None]          # the eight voices of the wall, top one at the booth: how fast each beats (Hz) ...
RIBS = c3(21, 17, 13, 10.5, 8.5, 7, 5.5, 4)[:, None]                        # ... and how fine it is


def ease(x, a=0.0, b=1.0):
    x = min(1.0, max(0.0, (x - a) / (b - a)))
    return x * x * (3 - 2 * x)


def soft(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def put(canvas, k, color):
    """Lay light over what is there instead of adding to it: amber and jade together would be mud."""
    k = np.clip(k, 0, 1)[..., None]
    canvas *= 1 - k
    canvas += k * color


def since(beat, hits):
    """(number, seconds since) of the last hit at or before this beat."""
    i = int(np.searchsorted(hits, beat + .01, "right")) - 1
    return (i, max(0.0, beat - hits[i]) * T.beat_s) if i >= 0 else (-1, 99.0)


def drop(m):
    """Where we are in a drop: beat, last kick, last snare."""
    second = m.bar >= DROP2 - .01
    b = m.beat - ((DROP2 if second else DROP1) - 1) * 4
    return b, since(b, KICKS2 if second else KICKS), since(b, SNARES2 if second else SNARES)


# ── her: the lamp, its light on the water, spray ──────────────────────────────────────────

def at100(curve, t):
    x = t * FPS
    i = int(x)
    return float(curve[i] + (curve[i + 1] - curve[i]) * (x - i)) if 0 <= x < len(curve) - 1 else 0.0


def sung(t):
    """(number, seconds since it began, its place) of the note she sings or sang last."""
    i = int(np.searchsorted(NOTES[:, 0], t + .004, "right")) - 1
    return (i, max(0.0, t - NOTES[i, 0]), NOTES[i, 2]) if i >= 0 else (-1, 99.0, 0.0)


def spray(t):
    """0..1: she hisses. (how much, number)"""
    i = int(np.searchsorted(SPRAY[:, 0], t + .01, "right")) - 1
    if i < 0:
        return 0.0, 0
    a, b = SPRAY[i]
    return (min(1.0, (t - a + .02) / .03) if t < b else exp(-(t - b) / .06)), i


def lamp(m, r, gain=1.0, size=1.0, pool=0.0, still=False, rest=.16):
    """Her light on the triangle, and a pool of it on the first strips behind. Each syllable lands with a small ring that runs up and down the sides;
    where she breathes there is only an ember (rest). still: at the tip, where the drops leave it."""
    t, on = m.pos, at100(LAMP_ON, m.pos)
    x, g = (-.1 if still else at100(LAMP_X, t)), gain * (rest + (1 - rest) * on)
    n, age, _ = sung(t)
    if "triangle" in r.want:
        d = np.abs(TRI_X - x)
        s = size * (1 + .5 * on)
        k = np.where(VEE, np.maximum(np.exp(-d / (.15 * s)), .4 * np.exp(-np.abs(TRI_X - (x if still else at100(LAMP_X, t - .25))) / (.2 * size))) * .8, 0.0) * g
        if age < .5 and not still:
            k = np.maximum(k, VEE * np.exp(-((d - .1 - 2.2 * age) / (.05 + .1 * age)) ** 2) * exp(-age / .16) * .8 * gain)
        put(r.triangle, k, AMBER)
        r.triangle += (CANDLE - AMBER) * (np.where(VEE, np.exp(-(d / (.085 * s)) ** 2), 0.0) * g)[:, None]
        hiss, j = spray(t)
        if hiss > .05:                                            # spray along the edge under her
            put(r.triangle, EDGE * (np.sin(TRI_X * 47 + j * 5 + 9 * t) > .72) * hiss * .7 * gain, FOAM * .8)
    if pool and "ceiling" in r.want:
        k = np.exp(-((X - x) / (.3 * size)) ** 2) * np.exp(-ROW / .9) * pool * g
        if age < .6:                                              # the ring goes on over the first strips
            k = np.maximum(k, np.exp(-((np.hypot(X - x, ROW * .55) - .12 - 2.2 * age) / .12) ** 2) * exp(-age / .2) * .8 * pool * gain)
        put(r.ceiling, k, AMBER)


def road(m, r, gain, first=0, last=7, width=.2, late=.09):
    """Her light on the water, a moonlit road over everybody's heads. The far end hears each note later, so the melody runs down it."""
    if "ceiling" not in r.want:
        return
    t = m.pos
    k = np.zeros((STRIPS, LEDS), np.float32)
    for i in range(first, last + 1):
        on = at100(LAMP_ON, t - i * late)
        x = at100(LAMP_X, t - i * late) + .09 * sin(t * 1.9 + i * 2.1)
        w = width * (1 + .13 * i) * (.7 + .45 * on)
        k[i] = np.exp(-((X[0] - x) / w) ** 2) * (.12 + .88 * on)
    glint = .55 + .45 * np.sin(X * 17 + ROW * 2.4 + .8 * np.sin(t * 1.3 + ROW))
    put(r.ceiling, k * glint * gain, AMBER)
    r.ceiling += (CANDLE - AMBER) * (np.maximum(0, k * glint - .72) * 2.2 * gain)[..., None]


# ── the sea ───────────────────────────────────────────────────────────────────────────────

def depth(wet, t, rough=.35):
    """How far each place is behind the water line, in rows, with that many rows under water. The line comes in tongues, like on a beach."""
    tongue = rough * (np.sin(W * 3.1 + t * .7) + .6 * np.sin(W * 7.3 - t * 1.1))
    return ROW - (7.5 - wet) + tongue


def body(d, near=.85, far=.3, reach=3.0):
    """Water by depth: bright and shallow at the line, darker further out."""
    return np.clip(d + .5, 0, 1) * (far + (near - far) * np.exp(-np.maximum(d, 0) / reach))


def lip(d, width=.55):
    return np.exp(-(d / width) ** 2)


def net(t, k=1.0):
    """Sunlight on the bottom of the sea, and the surface from below: bright seams that wander."""
    a = W * 3.3 * k + .9 * np.sin(ROW * .9 + t * .5)
    b = ROW * 1.05 + 1.2 * np.sin(W * 2.6 * k - t * .4)
    return (1 - np.abs(np.sin(a + .7 * np.sin(b)))) ** 2 * .6 + (1 - np.abs(np.sin(b - .6 * np.sin(a * 1.3)))) ** 2 * .4


def rows_of(m, curve, late=.053):
    """A measured loudness as it was a moment ago, further back by the row: what the bass does travels over the crowd, trembling and all."""
    return np.array([m.level(curve, late * k) for k in range(8)], np.float32)[:, None]


def breaker(age, run=.26, tail=2.6, fade=.22):
    """A wave `age` seconds after it left the back wall; it is over the booth after `run`."""
    if age < 0 or age > run + 6 * fade:
        return 0.0
    d = ROW - (7.5 - 8.5 * age / run) - .8 * W ** 2
    return np.where(d < 0, np.exp(-(d / .6) ** 2), np.exp(-np.maximum(d, 0) / tail)) * (exp(-max(0.0, age - run) / fade) * 1.3)


def splash(m, r, age, gain=1.0, color=FOAM, run=.26):
    """... and there it hits the booth edge of the triangle and runs up its sides."""
    a = age - run
    if "triangle" in r.want and 0 <= a < .9:
        up = np.where(VEE, soft((.2 + a * 3.0 - TRI_TIP) * 4) * exp(-a / .12) * .7, exp(-a / .2))
        put(r.triangle, up * gain, color)


def dust(r, m, k, gain, side=0, many=3):
    """Hats: a few hard points of light on the dry strips, each time somewhere else."""
    if "ceiling" in r.want and gain > .03:
        for j in range(many):
            row = int(CHANCE[1, (k * 5 + j) % 256] * 3) + side
            x = (CHANCE[2, (k * 7 + 3 * j) % 256] - .5) * 1.9
            r.ceiling[row] = np.maximum(r.ceiling[row], (np.exp(-((W[0] - x) / .016) ** 2) * gain)[:, None] * FOAM)


@lru_cache(64)
def zigzag(n):
    """Where lightning n goes: its x at the 9 borders between the strips from the booth to the back, and where its branch leaves and goes."""
    rng = np.random.default_rng(1000 + n)
    x = [rng.uniform(-.75, .75)]
    for _ in range(STRIPS):
        x.append(float(np.clip(x[-1] + rng.choice([-1, 1]) * rng.uniform(.18, .62), -.95, .95)))
    start = int(rng.integers(2, 5))
    y = [x[start + 1]]
    for _ in range(start, STRIPS):
        y.append(float(np.clip(y[-1] + rng.choice([-1, 1]) * rng.uniform(.18, .62), -.95, .95)))
    return x, start, y


@lru_cache(64)
def _bolt(n):
    """... drawn on the strips: core and glow."""
    core, glow = np.zeros((STRIPS, LEDS), np.float32), np.zeros((STRIPS, LEDS), np.float32)
    x, start, y = zigzag(n)
    for part, (xs, first) in enumerate(((x, 0), (y, start))):
        for k in range(first, STRIPS):
            a, b = xs[k - first], xs[k - first + 1]
            d = np.maximum(np.maximum(min(a, b) - W[0], W[0] - max(a, b)), 0)
            core[k] = np.maximum(core[k], np.exp(-(d / .03) ** 2) * (1 if part == 0 else .6))
            glow[k] = np.maximum(glow[k], np.exp(-d / .16))
    return core, glow


def bolt(m, r, n, age, gain=1.0, color=STORM, rows=(0, 7)):
    """Lightning strikes, and once more a moment later. rows: only between these."""
    if "ceiling" in r.want and 0 <= age < .6:
        core, glow = _bolt(n % 64)
        if rows != (0, 7):
            on = (ROW >= rows[0]) & (ROW <= rows[1])
            core, glow = core * on, glow * on
        r.ceiling *= 1 - .85 * exp(-(age / .10) ** 2)                                        # it needs a dark sky
        a = max(exp(-age / .07), .8 * exp(-(age - .1) / .13) if age > .1 else 0.0) * gain
        r.ceiling = np.maximum(r.ceiling, dye(glow * a, color))
        put(r.ceiling, core * a, FOAM)


def echoes(m, r, n, age, color=STORM):
    """The snare that repeats eight times in 32nds and dies: the lightning comes apart strip by strip, from the booth to the back, never twice in one place."""
    k = int(age / (T.beat_s / 8))
    if k == 0:
        bolt(m, r, n, age, 1.25, color)
        return
    if "ceiling" in r.want and k < 9:
        core, glow = _bolt(n % 64)
        a = (age / (T.beat_s / 8) - k)
        row = np.exp(-((ROW - (k - 1)) / .45) ** 2)
        fall = .76 ** k
        r.ceiling = np.maximum(r.ceiling, dye((glow * .5 + .75) * row * fall * (1.2 - .5 * a), color))
        put(r.ceiling, core * row * fall * (1 - .5 * a), FOAM)
    if "triangle" in r.want and k < 9:
        put(r.triangle, (np.abs(TRI_RING * 8 - (k - 1) - .5) < .5) * .76 ** k * .8, FOAM)


# ── heads: the lighthouse, the moon, and spray on the walls ───────────────────────────────

def beam_at(beat, beats=8.0, reach=64.0):
    """Where the lighthouse looks, in degrees: always the same way round, once in so many beats."""
    return -reach + 2 * reach * ((beat / beats) % 1)


def lighthouse(m, r, beats=8.0, gain=.7, reach=64.0):
    """One white beam that goes round the walls over people's heads, always the same way: two heads take turns, and swing back in the dark."""
    h = r.heads
    turn = m.beat / beats
    for k, one in enumerate((3, 4)):
        u = (turn + k) % 2
        a = u if u < 1 else 1 - ease(u, 1.05, 1.9)
        h.az[one] = -reach + 2 * reach * a
        h.dim[one] = gain * min(1.0, 8 * u, 8 * (1 - u)) if u < 1 else 0
    h.dip[BOOTH] = 3.0


def moon(m, r, gain, y=2.62, color="orange"):
    """One warm spot on the wall behind the booth, over the triangle, that leans with her melody and comes and goes with her voice."""
    h = r.heads
    x = .35 * at100(LAMP_X, m.pos - .2)
    h.aim(MID, [(x + d, y, -.3) for d in (.9, 0.0, 0.0, -.9)])
    h.dim[9] = min(1.0, gain * (.35 + 1.1 * at100(LAMP_ON, m.pos)))
    h.paint(MID, color)


FAN = np.array([-66, -48, -30, -11, 11, 30, 48, 66.0])


def brief(c, age):
    """A snare that is followed by nothing is short: its age, running faster where the wall is cut."""
    return age if c.kind or age < .06 else .06 + 2.4 * (age - .06)


def fan(m, r, kick, snare, colors, dip=3.0):
    """Drops: the outer and inner halves of the fan answer kick and snare; each head keeps its colour for a phrase."""
    h = r.heads
    h.az[BOOTH], h.dip[BOOTH] = FAN, dip
    h.dim[[0, 2, 5, 7]], h.dim[[1, 3, 4, 6]] = kick, snare
    h.paint([0, 2, 5, 7], colors[0])
    h.paint([1, 3, 4, 6], colors[1])
    h.aim(MID, [(x, 2.62, -.3) for x in (1.5, .55, -.5, -1.5)])
    h.dim[[8, 11]], h.dim[[9, 10]] = kick, snare
    h.paint([8, 11], colors[0])
    h.paint([9, 10], colors[1])


# ── the wall and everything they cut out of it ────────────────────────────────────────────

def strands(t, comb=0.0, deep=.34):
    """The chord as eight strings, one voice a strip, each trembling at the speed that voice beats at in the recording. comb: every cut shows them shifted."""
    return 1 - deep + deep * np.cos(RIBS * W + comb * (1.7 + .35 * ROW)) * np.cos(TAU * RATE * t + ROW)


def wall(m, c, comb=None):
    """How bright the chord makes every place at this moment, 0 where it is cut."""
    if not c.kind or c.kind in "zlvth":
        return 0.0
    k, t = c.kind, m.pos
    comb = c.n if comb is None else comb
    hit = c.loud
    if k == "m":                                                                       # glass: five thin columns, wall to wall
        ring = exp(-c.age / .55)
        return sum(np.exp(-((W - x) / (.02 + .02 * ring + .06 * exp(-c.age / .05))) ** 2) for x in (-.8, -.42, .04, .38, .77)) * (.5 + .85 * ring) * (1 + .1 * np.sin(40 * t + ROW))
    s = strands(t, comb)
    if k == "o":
        return s * soft((.62 - AW) * 5) * hit                                          # a scrap: only the middle
    if k == "c":
        return (.72 + .16 * np.cos(W * 3 + comb * 2.1 + ROW * .8)) * hit              # no air: broad and smooth
    if k == "g":
        return (.42 * s + .95 * np.maximum(0, np.roll(GRAIN[int(t * 20) % 2], 41 * int(t * 20), 1) - .35)) * hit             # noise: it boils
    if k == "r":
        return s * (soft((ROW - 7.6 + 8.6 * c.u) * .9 + .5) * (.75 + .4 * c.u) + .55 * exp(-c.age / .12))         # opens from the back to the booth
    if k == "f":
        return s * soft((ROW + .6 - 8.6 * c.u ** 1.3) * .9 + .5)                      # falls shut: from the booth to the back
    return s * hit


def scraps(m, r, c, sea):
    """What stands alone in the holes: zips, the lone tone, the tom and its whistle, hats, heaves of light."""
    k, hard = c.last, FOAM if m.bar < 124 else GLARE
    ceil = "ceiling" in r.want
    if k == "z" and c.age < .22:                                                       # from the top of the spectrum to the bottom: one drop falls through the room
        x = (CHANCE[3, c.n % 256] - .5) * 1.7
        if ceil:
            e = ROW - (-.5 + 9 * c.age / .1)
            r.ceiling = np.maximum(r.ceiling, dye(np.where(e < 0, np.exp(e / 4.0), np.exp(-(e / .5) ** 2)) * np.exp(-((W - x) / .22) ** 2) * 1.3 * exp(-c.age / .09), sea))
            put(r.ceiling, np.exp(-((W - x) / .3) ** 2 - ROW / 2.5) * exp(-c.age / .035), hard)
        if "triangle" in r.want:
            put(r.triangle, np.exp(-((TRI_X / X.max() - x * .7) / .2) ** 2) * exp(-c.age / .06), hard)
    if c.kind == "l":                                                                  # a lone tone: one white line from the booth to the back, the way nothing else goes
        siren(m, r, c.u, sea)
    if c.kind == "v" or (k == "v" and c.gone < .02):                                   # the whistle: the nearest strip and the triangle in dashes that jump in 32nds
        j = int(m.beat * 8)
        if ceil:
            on = (np.sin(W[0] * 34 + j * pi * .5) > .1)
            r.ceiling[0] = np.maximum(r.ceiling[0], on[:, None] * hard)
            r.ceiling[1] = np.maximum(r.ceiling[1], dye(on * .5, sea))
        if "triangle" in r.want:
            put(r.triangle, (np.sin(TRI_RING * TAU * 18 + j * pi * .5) > .2) * .95, hard)
    if k == "t" and c.age < .5 and ceil:                                               # one low tom at the far end
        r.ceiling = np.maximum(r.ceiling, dye(np.exp((ROW - 7) / 1.1) * 1.2 * exp(-c.age / .13) + 0 * W, sea))
    i, a = since(m.beat, TICKS)
    if a < .12:                                                                        # four dry hats
        if "triangle" in r.want:
            put(r.triangle, np.exp(-((TRI_X - (-1.05 + .7 * (i % 4))) / .06) ** 2) * EDGE * exp(-a / .05), hard)
        if ceil:
            r.ceiling[0] = np.maximum(r.ceiling[0], (np.exp(-((X[0] - (-1.05 + .7 * (i % 4))) / .07) ** 2) * exp(-a / .05))[:, None] * hard)
    if any(p <= m.bar < q for p, q in TRILL) and "triangle" in r.want:                 # hats in 32nds glitter round the triangle
        j = int(m.beat * 8 + .05)
        put(r.triangle, (np.abs((TRI_RING * 32 + CHANCE[4, j % 256] * 32) % 6.4 - 1) < .3) * .9, hard)


def siren(m, r, u, sea):
    if 0 <= u <= 1:
        if "ceiling" in r.want:
            r.ceiling = np.maximum(r.ceiling, dye(np.exp(-((ROW - (-.5 + 8 * u)) / .55) ** 2) * 1.3 + 0 * W, sea))
        if "triangle" in r.want:
            put(r.triangle, np.exp(-((TRI_TIP - u) / .1) ** 2) * VEE * .9, FOAM)


def heave(m):
    """0..1: the sub pushes once more from below."""
    return exp(-since(m.beat, HEAVE)[1] / .13)


def cry(m, r, c, gain=1.0, over=None):
    """The one torn syllable of hers in the drops: the lamp flares, and amber falls over the dry strips; under water (over) it is the sun behind the surface."""
    if c.last != "h" or c.age > .9 or (c.gone > .05 and c.beats < 1):
        return
    k = exp(-c.age / .2) * gain if not c.kind else (.62 + .5 * exp(-c.age / .09)) * gain
    if "triangle" in r.want:
        put(r.triangle, np.where(VEE, .35 + .65 * TRI_TIP, .3) * k, CANDLE if c.age < .06 else AMBER)
    if "ceiling" in r.want:
        r.ceiling *= 1 - .9 * min(1.0, k)
        shape = np.exp(-ROW / 1.1) * soft((1.05 - AW) * 3) if over is None else soft((over - FAR_OUT) * 6 + .3)
        put(r.ceiling, shape * k, AMBER)


def white(r, age, gain=1.0, fall=.05, color=FOAM):
    """Impact: everything at once, for a blink."""
    k = gain * exp(-age / fall)
    if k > .02:
        r.ceiling = r.ceiling * (1 - k) + color * k
        r.triangle = r.triangle * (1 - k) + color * k


def flashing(c, kick, crack):
    """The moments of a drop where light may jump faster than the beat."""
    return kick < .06 or crack < .09 or c.age < .045


# ══ 1. dry land ═══════════════════════════════════════════════════════════════════════════

def gleam(q, m, r):
    """0:00. Black, her lamp, and far behind the crowd one cold line, a finger wide. Each syllable is a ring on the first strips; each hiss glitters on the line,
    so far away, and under the lamp. With each chord (every two bars) the line widens and thinks about coming in."""
    t, u = m.pos, max(0.0, q.beat - 1) / 32
    if "ceiling" in r.want:
        chord = (q.beat - .8) % 8
        breath = ease(chord, 0, 1.5) * exp(-chord / 5)
        wide = .25 + .75 * u + .15 * breath
        line = np.exp(-(W / wide) ** 4) * (.45 + .35 * np.sin(W * 9 + t * .6) * np.sin(W * 4 - t * .35))
        hiss, j = spray(t)
        rise = ease(q.beat, 26.8, 32)                              # 8:4, air and noise: the line knows first
        h = np.zeros((STRIPS, LEDS), np.float32)
        h[7] = line[0] * (.5 + .4 * u + .5 * breath) * ease(t, .3, 2.5) * (1 - .3 * rise) + hiss * .8 * (np.roll(GRAIN[0, 0], j * 31) > .62) + rise * .5 * GRAIN[int(t * 14) % 2, 1]
        h[6] = line[0] * .55 * breath * u + .5 * rise * rise * line[0]
        r.ceiling = dye(h, JADE)
    away = 1 - .7 * ease(t, 13.9, 14.9)                            # she steps back for what comes
    lamp(m, r, 1.0 * ease(t, 1.45, 1.6) * away, .9, pool=.85)
    moon(m, r, .35 * ease(t, 3, 8) * away)


def laps(q, m, r):
    """0:15. The sub enters, four notes of two bars. Each is a wave on the beach: it runs up in half a second, a strip further than the one before, and drains as the note dies.
    Her hiss is spray off the line. The last note glides up an octave, and the water with it."""
    i, b = int(q.beat // 8), q.beat % 8
    rest, high = (.7, 1.3, 1.8, 2.3, 2.3)[i], (2.6, 3.4, 4.0, 4.6, 4.6)[i]
    rush = ease(b, 0, .9)
    if "ceiling" in r.want:
        sub = m.level("sub") / .75
        up = rush * ease(sub, .1, 1.0)
        old = (.7, .7, 1.3, 1.8, 2.3)[i]
        glide = ease(q.beat, 30.9, 32)
        wet = old + (rest - old) * rush + (high - rest) * up + 1.8 * glide
        d = depth(wet, m.pos)
        h = body(d, .45 + .42 * up + .15 * exp(-b / .8), .16, 2.2) * (.8 + .35 * net(m.pos, .8))
        hiss, j = spray(m.pos)
        h += lip(d - .2) * ((.75 * exp(-b / 1.1) + .1 + .4 * glide) * (.4 + .9 * GRAIN[0]) + 1.1 * hiss * (np.roll(GRAIN[1], j * 31, 1) > .6))
        r.ceiling = dye(h, JADE)
    lamp(m, r, .95, .9, pool=.8)
    moon(m, r, .4)


def mirror(q, m, r):
    """0:28. She is alone. The water stops dead, two dark strips of it, and shows her: a road of light from the booth to the back wall that narrows to nothing when she breathes.
    Her long note holds it still; when it slides down (31 s), the whole road slides."""
    if "ceiling" in r.want:
        d = depth(2 + .5 * ease(q.beat, 24, 31), m.pos * .4, .12)
        rise = ease(m.pos, 39.4, 41.75)
        hiss, j = spray(m.pos)
        h = body(d, .34 + .3 * rise, .24, 3) + lip(d, .4) * ((.12 + .8 * rise ** 2) * (.5 + .7 * GRAIN[1]) + hiss * (np.roll(GRAIN[0], j * 37, 1) > .6))
        r.ceiling = dye(h, JADE)
        road(m, r, .8 * ease(q.beat, 0, 2) * (1 - .6 * rise), width=.17)
    lamp(m, r, 1.0, 1.0, pool=.5, rest=.08)
    moon(m, r, .5)


# ══ 2. the water comes in ═════════════════════════════════════════════════════════════════

def shallows(q, m, r):
    """0:42. Jade water to the knees. The bass ripples through it from the line outward, each clap is hard foam on the line: left, right, left, right; the hats
    behind it are drops on the dry strips. With every second bar another half strip is gone."""
    b = q.beat
    wet = 3.0 + .55 * (b // 8) + .55 * ease(b % 8, 0, 1)
    if "ceiling" in r.want:
        d = depth(wet, m.pos, .28)
        h = body(d, 1.05, .58, 3.5) * (.42 + .62 * rows_of(m, "bass") ** 1.5) * (.82 + .4 * net(m.pos))
        side = 1 if int(b) % 2 else -1
        clap = exp(-(b % 1) * T.beat_s / .11) * (b > .9)
        h += lip(d, .5) * (.12 + 1.25 * clap * soft(W * side * 2.5 + .4) * (.55 + .6 * GRAIN[int(b) % 2]))
        h += .9 * exp(-(m.pos - 41.87) / .3) * (d > 0) * (m.pos > 41.85) * (b < 3)
        r.ceiling = dye(h, JADE)
        s = b % 1
        if b > 3 and s >= .5:
            dust(r, m, int(b * 4), .9 * exp(-(s % .25) * T.beat_s / .05))
    lamp(m, r, .95, .9, pool=.7)
    moon(m, r, .45)


def breakers(q, m, r):
    """0:55. A kick on 1 and 3, and the bass begins to tremble in sixteenths. A wave leaves the back wall a whole beat earlier, passes over the heads and breaks at the booth
    exactly on the kick; the tremble runs over the crowd as eight bars of light behind one another."""
    b = q.beat
    wet = 5.2 + .9 * q.u
    if "ceiling" in r.want:
        d = depth(wet, m.pos, .3)
        shake = np.maximum(rows_of(m, "sub", .026), rows_of(m, "bass", .026))
        h = body(d, .98, .62, 4) * (.25 + .85 * shake ** 2.2) * (.82 + .4 * net(m.pos))
        h += lip(d, .8) * (b % 2 >= 1) * exp(-(b % 1) * T.beat_s / .1) * soft(W * (1 if b % 4 < 2 else -1) * 1.5 + .7) * (.8 + .5 * GRAIN[int(b) % 2])      # claps on 2 and 4
        u = (b % 2) - 1                                        # 0..1: the wave on its way to the next kick
        e = ROW - (8.0 - 8.2 * max(0.0, u) ** 1.2) - .7 * W ** 2
        h += (u > 0) * np.where(e < 0, np.exp(-(e / .5) ** 2), np.exp(-np.maximum(e, 0) / 1.1)) * .75
        h += exp(-(b % 2) * T.beat_s / .16) * np.exp(-ROW / 1.7) * 1.2                        # broken
        r.ceiling = dye(h, JADE)
    lamp(m, r, .95, .9)
    splash(m, r, (b % 2) * T.beat_s, 1.0, JADE[215], run=0.0)
    moon(m, r, .45)


def nothing(q, m, r):
    """1:01.6. Everything stops for a beat: the sea is gone, black, and then one breath of hers, that opens the lamp from nothing."""
    k = ease(m.pos, 61.74, 62.0)
    if "triangle" in r.want:
        d = np.abs(TRI_X)
        put(r.triangle, VEE * np.exp(-(d / (.08 + .5 * k)) ** 2) * k * .9, AMBER)
        put(r.triangle, EDGE * (np.sin(TRI_X * 47 + m.pos * 30) > .8) * k * .5, FOAM * .7)
    moon(m, r, 0.0)


def swell(q, m, r):
    """1:02. A kick on every beat, and every kick pumps the water up: six strips, seven, the last one. The tremble gets coarser, claps answer on 2 and 4.
    It turns from jade to violet: weather is coming. In the last bar the bass falls away (67.6 s) and air rises over it."""
    b, u = q.beat, q.u
    kick, dark = exp(-(b % 1) * T.beat_s / .15), ease(u, .35, 1)
    if "ceiling" in r.want:
        wet = 6.0 + 1.9 * u + .35 * kick
        d = depth(wet, m.pos * 1.4, .3)
        shake = np.maximum(rows_of(m, "sub", .026), rows_of(m, "bass", .026))
        h = body(d, .95, .58 + .2 * u, 4) * (.22 + .72 * shake ** 2) * (.85 + .35 * net(m.pos * 1.5))
        p = 7.5 - 8 * ((b / 1) % 1)                              # one crest a beat, twice from bar 39 on
        for k in (0, 1) if b >= 8 else (0,):
            h += .5 * np.exp(-((((ROW - p + 4 * k) + 4) % 8 - 4) / .8) ** 2)
        h *= .72 + .1 * u + .3 * kick
        h += lip(d, .5) * kick * (.6 + .6 * GRAIN[int(b) % 2]) * (1.0 if int(b) % 2 else .55)
        r.ceiling = dye(h, JADE, NIGHT, dark * 2) if dark < .5 else dye(h, NIGHT, STORM, dark * 2 - 1)      # by way of blue: green and violet make grey
    lamp(m, r, .95, .9 + .5 * u)
    splash(m, r, (b % 1) * T.beat_s, .45 + .4 * u, JADE[190] * (1 - dark) + STORM[190] * dark, run=0.0)
    moon(m, r, .45)


def far_drums(m):
    """The drums outside the drops: number and age of the last kick, number and age of the last snare."""
    i, a = since(m.beat, FAR_KICKS)
    j, c = since(m.beat, FAR_SNARES)
    return i, a, j, c


def soar(q, m, r):
    """1:08.7. The bass leaves and she goes up. The sea is still there, all eight strips of it, but black: only she is on it, wall to wall, at her widest so far.
    The kicks go on without their bottom, 1 2 4, 2 4: rings that run out from under her and get no further than the place they can still be heard from."""
    b = q.beat
    i, kick, _, _ = far_drums(m)
    if "ceiling" in r.want:
        far = exp(-b / 6)
        h = (.2 + .5 * far * m.level("sub")) * (.5 + .7 * net(m.pos * .5)) + .05
        reach = 8 - 5.5 * q.u
        ring = np.exp(-((ROW - 14 * kick) / .8) ** 2) * (ROW < reach) * exp(-kick / .3) * (1.0 - .45 * q.u)
        r.ceiling = dye(np.maximum(h, ring * soft((1.3 - AW) * 2)), STORM)
        road(m, r, .95 * ease(b, 0, 3), width=.17 + .17 * ease(b, 0, 14), late=.11)
    if "triangle" in r.want:
        r.triangle += STORM[180] * (EDGE * exp(-kick / .12) * .9)[:, None]
    lamp(m, r, 1.0, 1.4)
    moon(m, r, .6)


def gather(q, m, r):
    """1:15.4. The wave gathers. Rolls in eighths, then sixteenths: a crest jumps one strip nearer with each note, never on the same place twice, and the triangle counts along, a third for each beat.
    Far out there is lightning without thunder. The last bar is the trough before it: the dark spreads from the booth to the back, and everything that shines is behind them, her held note as well."""
    b = q.beat
    fast = b >= 8
    n = floor((b - 8) * 4 + .03 if fast else b * 2 + .03)
    f = ((b * 4) if fast else b * 2) % 1
    if "ceiling" in r.want:
        h = .2 + .18 * q.u + .16 * net(m.pos * 2)
        for k in range(2):
            e = (ROW - 8 + n + 4 * k + ease(f, 0, .3)) % 8                # it moves with the stroke, not before it
            e = np.where(e > 4, e - 8, e)
            h = h + (.6 + .35 * q.u) * np.where(e < 0, np.exp(-(e / .5) ** 2), np.exp(-e / .9))
        trough = ease(b, 11.8, 15.2)
        dry = soft((7.6 - 8.2 * (1 - trough) - ROW) * 1.2 + .5) if trough > 0 else 0.0
        h = h * (1 - dry) * (.75 + .25 * ease(b, 0, 8))
        h = h + (ROW == 7) * trough * (.6 + .65 * trough) * (.75 + .35 * GRAIN[int(b * 4) % 2])
        r.ceiling = dye(h, STORM)
        for k, w in enumerate((3.0, 6.5, 9.0, 10.5)):                 # silent and far away: the back half only
            if 0 <= b - w < 1:
                _, glow = _bolt(40 + k)
                r.ceiling = np.maximum(r.ceiling, dye(glow * (ROW > 3.5) * 1.1 * exp(-(b - w) * T.beat_s / .12), STORM))
    if b > 15.75:
        r.ceiling *= 0
        r.triangle *= 0
        moon(m, r, 0.0)
        return
    lamp(m, r, 1 - .5 * ease(b, 8, 15.5), 1.4 - .8 * ease(b, 4, 15))
    if "triangle" in r.want:
        put(r.triangle, (np.floor(TRI_RING * 24) % 3 == n % 3) * (.12 + .5 * q.u) * exp(-f / .5) * EDGE, STORM[215])
    moon(m, r, .5 * (1 - ease(b, 10, 14)))


# ══ 3. drop 1: the storm, seen from land ══════════════════════════════════════════════════
CREST = {49: 2.0, 50: 2.0, 51: 2.0, 52: 2.0, 53: 1.0, 54: 1.0, 55: 0.0, 56: 0.0}          # where the wave stands: nearer with every phrase


def standing(m, c, crest, sub, comb=None):
    """A wave that stands still over the crowd: strands up its face, one trembling voice a strip, hard foam along the crest, fingers of it hanging over the dry strips in front.
    Where the chord is cut the strands are gone, and only the sub glows down there."""
    d = ROW - crest + .3 * heave(m)
    in_ = np.clip(d + .5, 0, 1)
    v = wall(m, c, comb)
    if isinstance(v, float):
        return dye(in_ * (.46 * sub * sub + .3 * heave(m)) + 0 * W, STORM)
    h = in_ * np.minimum(1.12, v * (1.02 - .04 * np.maximum(d, 0)) + .06 * sub)
    foam = v / (.6 + v)
    h = np.maximum(h, lip(d, .6) * (1.12 + .2 * GRAIN[0]) * np.minimum(1, foam * 1.9))
    h = np.maximum(h, lip(d + 1, .4) * soft((np.sin(W * 13 + 1 + c.n) + np.sin(W * 21)) * .8 - .3) * 1.05 * np.minimum(1, foam * 1.9))
    return dye(h, STORM)


def rim(r, gain, sea=STORM):
    if "triangle" in r.want:
        r.triangle += sea[190] * gain


def storm(q, m, r):
    """1:22.15. One held wall: the wave stands over their heads for two and a half seconds and does not fall, but all of its eight strings are trembling. The booth is still dry, her lamp is still lit.
    The snare is the first crack in it; black; on the next kick it comes down, and with the snare after that her own voice, torn off. From then on it is cut and stands again, cut and stands again,
    every bar cut another way, and every other bar a strip nearer. In bar 54 four panes of it, a tom, a whistle; in 55 the bass is gone and a line climbs away; in 56 two drops and nothing."""
    b, (k, kick), (n, crack) = drop(m)
    c, sub = Chop(m.beat), m.level("sub")
    crest = CREST[min(56, int(m.bar + 1e-6))] - .35 * ease(b, 1, 6) * (b < 6)
    if "ceiling" in r.want:
        s = standing(m, c, crest, sub, 0 if b < 6 else None)
        duck = 1 - .8 * exp(-max(0.0, kick - .03) / .09) * (b > 6.4)                          # the wave needs dark in front of it
        r.ceiling = np.maximum(s * duck, dye(breaker(kick) * (b > .5), STORM))
        if 22.95 < b < 24.05 or c.kind == "l":
            r.ceiling *= .25
    lit = c.kind not in ("", "z")
    rim(r, (.5 if b < 6 else .12 + .3 * sub + .25 * lit * exp(-c.age / .2)) if lit or sub > .3 else 0)
    lamp(m, r, 1.0 if b < 6 else .5, .7, still=True) if b < 6 or lit else None
    scraps(m, r, c, STORM)
    bolt(m, r, n, crack, 1.2 * (bool(c.kind) or crack < .1))
    if "triangle" in r.want and crack < .4:
        put(r.triangle, VEE * exp(-crack / .06) * .9, FOAM)
    splash(m, r, kick) if b > .5 else None
    cry(m, r, c)
    white(r, kick, 1.0 if k == 0 else .75 if KICKS[k] in (6.5, 16, 24) else .4, .06 if k == 0 else .04)
    r.strobe = flashing(c, kick, crack)
    fan(m, r, .8 if b < 6 else exp(-kick / .2), exp(-brief(c, crack) / .16), ("magenta", "white"))


def thunder(q, m, r):
    """1:35.6. The bottom drops out: the room is black, and each sound is one thing in it. A boom rolls slowly in from the sea; glass, five columns of it, rings out into silence; the snare is lightning that
    breaks into eight pieces on its way out; and in the second bar three snares fall down the stairs, near, further, far."""
    b, (k, kick), (n, crack) = drop(m)
    c, b = Chop(m.beat), b - 32
    if "ceiling" in r.want:
        sub = m.level("sub")
        h = 0 * ROW * W + breaker(kick, run=.6, tail=1.8, fade=.2) * .95 * (b < 6)
        h = np.maximum(h, np.exp((ROW - 7) / 2.4) * .8 * sub * (.6 + .5 * GRAIN[int(m.pos * 16) % 2]))                       # it rumbles out there
        h = np.maximum(h, wall(m, c) * (1.0 if kick > .7 or b > 4 else .6) * (1.1 if c.kind == "m" else 1))
        r.ceiling = dye(h, STORM)
    if 2 <= b < 3.4:
        echoes(m, r, 21, crack)
    elif b >= 6:
        bolt(m, r, 33 + n, crack, 1.25 * (crack < .11), rows=((0, 2), (2, 5), (5, 7))[0 if b < 6.45 else 1 if b < 7.1 else 2])
        if "triangle" in r.want:
            put(r.triangle, (TRI_SIDE == (1, 2, 0)[0 if b < 6.45 else 1 if b < 7.1 else 2]) * exp(-crack / .1), FOAM)
    splash(m, r, kick, .8, STORM[200], run=.55) if b < 6 else None
    if "triangle" in r.want and c.kind == "m":
        put(r.triangle, (np.sin(TRI_RING * TAU * 15) > .93) * exp(-c.age / .5), FOAM)
    white(r, kick, .8, .05)
    r.strobe = flashing(c, kick, crack) or 2 <= b < 2.5
    fan(m, r, exp(-kick / .25) * (b < 6), exp(-crack / .12) if b < 6 else 0, ("magenta", "white"))
    if b >= 6:                                                 # the fall goes over the walls as well
        r.heads.dim[(3, 4) if b < 6.45 else (1, 6) if b < 7.1 else (0, 7), ] = exp(-crack / .16) * (crack < .12)


def rolling(q, m, r):
    """1:39. The room is a ship. The sea leans over to one wall and slams against it on the kick, over to the other for the snare: heavy, two beats a side. The chord is 51 again, but with holes in it: there the slope is
    only its white edge over the deep. Bar 60 ends with a wah that opens; in 61 the sub pushes five times from below, off the beat; 62 ends on one lone tone."""
    b, (k, kick), (n, crack) = drop(m)
    c, sub = Chop(m.beat), m.level("sub")
    lean = cos(TAU * (b % 4) / 4)
    lean = (1 if lean > 0 else -1) * abs(lean) ** .6
    if "ceiling" in r.want:
        slope = W * (1.35 * lean) + .28 * lean * (ROW - 3.5) / 3.5 + .22 * heave(m) * np.where(ROW % 2 > .5, 1, -1)
        d = (slope + .12) * 3
        full = np.clip(d + .5, 0, 1)
        h = full * np.maximum(.44 * sub * sub, wall(m, c) * 1.03 * (.86 + .3 * heave(m))) + 0 * W
        h = np.maximum(h, lip(d, .42) * (.95 + .35 * GRAIN[1]) * (1 if c.kind else .85 if sub > .3 else .3))                 # the edge of it, white
        h = np.maximum(h, breaker(kick) * (.55 if b > 41 else .95))
        if c.kind == "l":
            h = h * .15
        r.ceiling = dye(h, STORM)
    rim(r, .06 + .3 * sub + .22 * bool(c.kind) * exp(-c.age / .2))
    lamp(m, r, .75, .7, still=True) if c.kind or sub > .3 else None
    scraps(m, r, c, STORM)
    bolt(m, r, n + 7, crack, 1.1 * (bool(c.kind) or crack < .1))
    if "triangle" in r.want and crack < .4:
        put(r.triangle, VEE * exp(-crack / .06) * .9, FOAM)
    splash(m, r, kick)
    white(r, kick, .7 if KICKS[k] in (40, 48) else .35, .04)
    r.strobe = flashing(c, kick, crack)
    fan(m, r, exp(-kick / .2), exp(-brief(c, crack) / .16), ("magenta", "white"))


def brink(q, m, r):
    """1:45.6. A kick, and the bottom is cut away while the chord opens like an eye in three blinks, four dry hats over it; the snare boils; the bass is back on beat four. Then the sub climbs from 75 to 110 Hz,
    and the water with it, over the booth, up the triangle, up through the word on the screen ..."""
    b, (k, kick), (n, crack) = drop(m)
    c, sub = Chop(m.beat), m.level("sub")
    rise = min(1.0, max(0.0, (b - 62) / 2))
    if "ceiling" in r.want:
        v = wall(m, c)
        if b < 58:
            wide = .10 + .95 * ease(b, 56.3, 57.9)
            h = soft((wide - AW) * 5 + .5) * v + np.exp(-((AW - wide) / .05) ** 2) * .7 * bool(c.kind)
        elif c.kind == "r":
            p = 7.8 - 9 * rise
            h = strands(m.pos * (1 + rise), c.n) * (.55 - .2 * rise) + 1.1 * np.exp(-np.maximum(ROW - p, 0) / 1.5) * (ROW > p)
        else:
            h = np.maximum(v, .42 * sub * sub)
        r.ceiling = dye(np.maximum(h + 0 * W, breaker(kick)), STORM)
        bolt(m, r, n + 9, crack, 1.1)
    rim(r, .06 + .35 * sub)
    if "triangle" in r.want and b >= 62:
        put(r.triangle, soft((rise * 1.3 - TRI_TIP) * 5) * .8, STORM[205])
    lamp(m, r, .75, .7, still=True)
    scraps(m, r, c, STORM)
    splash(m, r, kick)
    white(r, kick, .5, .04)
    r.strobe = flashing(c, kick, crack)
    fan(m, r, exp(-kick / .2), exp(-brief(c, crack) / .16), ("magenta", "white"))


# ══ 4. low water ══════════════════════════════════════════════════════════════════════════

def low_tide(m, bar):
    """1..0: how high the falling sub still is, from 83 Hz at beat 1.3 of this bar to 40 at beat 2.5 two bars on. It is a straight line, and so is the tide."""
    b = m.beat - (bar - 1) * 4
    return min(1.0, max(0.0, 1 - (b - .3) / 9.4))


def tide_out(m, r, high, sea):
    """The sea runs off the way it came, booth first, and the last foam stays on the sand for a moment."""
    if "ceiling" in r.want:
        wet = .2 + 8.2 * high
        d = depth(wet, m.pos, .45)
        sand = (d < 0) * np.exp(np.minimum(d, 0) / 1.3) * np.maximum(0, GRAIN[1] - .45) * .9          # just uncovered: glints
        h = body(d, .85, .5, 4) * (.75 + .4 * net(m.pos)) * (.6 + .4 * high) + lip(d, .5) * .35 * GRAIN[0] + sand
        r.ceiling = np.maximum(r.ceiling, dye(h, sea))


ORDER = (5, 2, 6, 3, 1, 4, 7, 0)


def pools_of(t, live=1.5):
    """Her last notes, each a pool in the sand: [(number, row, place, age, how much is left)]."""
    j = int(np.searchsorted(NOTES[:, 0], t + .004, "right"))
    out = []
    for i in range(max(0, j - 9), j):
        a = float(t - NOTES[i, 0])
        if a < live:
            out.append((i, ORDER[i % 8], float(NOTES[i, 2]) * .85, max(0.0, a), (1 - max(0.0, a) / live) ** 1.5))
    return out


def puddles(m, r, gain=1.0, live=1.5):
    """The sea left pools on the sand, and in each of them stands her light: every chopped note one pool, at the place of its pitch, never on the strip of the last one."""
    if "ceiling" not in r.want:
        return
    k = np.zeros((STRIPS, LEDS), np.float32)
    for i, row, x, a, left in pools_of(m.pos, live):
        w = .17 + .24 * ease(a, 0, .6)
        k[row] = np.maximum(k[row], np.exp(-((X[0] - x) / w) ** 4) * (.6 + .8 * exp(-a / .1)) * left)
    put(r.ceiling, k * gain, AMBER)
    r.ceiling += (CANDLE - AMBER) * (np.maximum(0, k - .75) * 2 * gain)[..., None]


def pulse(m, r, sea, gain=1.0, clap=1.0):
    """The muffled drums: a kick lifts the last strips, a snare is one dry gleam on the booth edge."""
    i, kick, j, crack = far_drums(m)
    if "ceiling" in r.want:
        a = exp(-kick / .24) * gain
        r.ceiling = np.maximum(r.ceiling, dye(np.exp((ROW - 7) / (.5 + .9 * a)) * a * (.8 + .3 * GRAIN[i % 2]), sea))
    if "triangle" in r.want and crack < .5:
        put(r.triangle, EDGE * np.exp(-((TRI_X + .1 + .5 * (-1) ** j) / .6) ** 2) * exp(-crack / .1) * clap, FOAM if sea is NIGHT else GLARE)


def ebb(q, m, r):
    """1:49. The tide goes out exactly as fast as the sub falls. What stays is a wet black floor, her voice in pieces, and her light in every pool.
    Under it, already from bar 67, the next tide: a muffled kick on 1 and 3.5 that gets its bottom back bar by bar, a soft snare on 2 and 4."""
    b = q.beat
    tide_out(m, r, low_tide(m, 65), STORM)
    puddles(m, r, 1.0 * ease(b, .5, 3))
    pulse(m, r, NIGHT, .4 + .6 * ease(b, 8, 31), .6 + .4 * ease(b, 0, 20))
    lamp(m, r, .95, 1.0)
    if b > 31.2:                                               # 72:4.25: everything slides down into the kick
        r.ceiling *= 1 - .8 * ease(b, 31.2, 31.9)
    moon(m, r, .55 * ease(b, 3, 8))


VERSE_KICKS = tuple(8 * n + k for n in range(4) for k in (0, 2.5, 4, 6.5))
HATS = (.5, .75)


def side_of(b):
    """Which wall the clap comes from: +1, -1 in turn."""
    return 1 if int((b + 1) // 2) % 2 else -1


def tidewater(q, m, r):
    """2:02. The same shore, at night and with a big slow beat. The water is deep blue now. Kicks are breakers that stop at the line and push it on, claps are foam, hats drops, and a lighthouse
    goes round: someone out there is looking for us. The sub has holes, and in them the water goes black under its foam. Bars 76 and 84 end on a high bass note: there the water stands up in light blue.
    From 78 to 80 there is no sub at all, only kicks: the sea draws a breath, and her long note lies on it from wall to wall. From bar 81 it is over the booth strips."""
    b = m.beat - 72 * 4                                     # both halves count on
    fuller = b >= 32
    k, kick = since(b % 32, VERSE_KICKS)
    clap = exp(-((b - 1) % 2) * T.beat_s / .13)
    sub = max(m.level("sub") if kick > .16 or b % 4 > 3.4 else 0, .75 * exp(-kick / .1))
    high = ((b % 32) >= 15) * ((b % 32) < 16)
    bare = ease(b, 21, 22) * (b < 32)
    again = exp(-((b % 8) - 3.5) * T.beat_s / .1) if b % 8 >= 3.5 and not 20 < b < 32 and sub > .3 else 0          # the sub is back an eighth before the bar
    if "ceiling" in r.want:
        wet = 3.0 + 4.6 * ease(b / 64, 0, .92) + .45 * exp(-kick / .3) + 1.2 * high
        d = depth(wet, m.pos, .3)
        h = body(d, .95, .42, 3.5) * (.16 + .88 * sub) * (.8 + .45 * net(m.pos))
        if high:
            h = body(d, 1.0, .75, 5) * (.8 + .25 * np.sin(W * 6 + ROW * .8 - 9 * m.pos))
        h = np.maximum(h, breaker(kick, run=.42, tail=1.6, fade=.18) * soft(d + .8) * (.95 if fuller else .85))
        side = side_of(b)
        h += lip(d, .55 + .5 * clap) * (clap * 1.35 * soft(W * side * 1.6 + .75) * (.6 + .6 * GRAIN[int(b) % 2]) + .16 + .25 * bare) + .45 * again * np.clip(d, 0, 1) + clap * np.clip(d, 0, 1) * (.10 + .75 * np.maximum(0, np.roll(GRAIN[int(b) % 2], int(b) * 23, 1) - .45))
        r.ceiling = dye(h, NIGHT, DEEP, high)
        s = b % 1
        if .5 <= s or (fuller and s >= .25):
            dust(r, m, int(b * 4), .8 * exp(-(s % .25) * T.beat_s / .045))
        if b % 2 < .25:                                          # the open ones on 1 and 3: a handful
            dust(r, m, int(b) * 11, exp(-(b % 2) * T.beat_s / .09), many=9)
        road(m, r, max(.8 * fuller, .95 * ease(b, 28, 29) * (b < 32.5), .9 * (b % 32 >= 29.7)), width=.15 + .1 * (b % 32 > 28))
    lamp(m, r, .95, 1.1, pool=0.0 if fuller else .8)
    splash(m, r, kick, .5 + .4 * fuller, NIGHT[200], run=.36)
    if "triangle" in r.want and clap > .05:
        put(r.triangle, EDGE * soft(TRI_X * side_of(b) * .8 + .7) * clap * .75, FOAM)
    lighthouse(m, r, 8, .7)
    moon(m, r, 0.0)


# ══ 5. the sea draws back ═════════════════════════════════════════════════════════════════

def packed(b):
    """(which of the eight chords, beats into it, 0..1 how much of the sea is gone)."""
    i = min(7, int(b // 8))
    return i, b - 8 * i, (i + ease(b - 8 * i, 0, 1.0)) / 8


def drawback(q, m, r):
    """2:29. The tempo itself bends, 143 down to 133, up to 160, and the sea does what it does before the worst wave. Eight chords, eight strips: each chord takes one strip away from the booth side,
    and its light goes into the ones that are left, so the edge gets brighter, whiter and further away. The hats are sand that runs in 32nds after it, dead weed is dragged once a beat, and the beam goes round with
    the bar: all of it hangs on the bent grid, so the room itself slows down and then can't stop. A low line falls through the room in bar 100. On the naked ground: her, once a choir (152 s), and alone in the end."""
    b = q.beat
    i, c, pack = packed(b)
    speed = ease(m.bpm, 134, 158)
    if "ceiling" in r.want:
        front = i - 1.5 + ease(c, 0, 1.2) + .5
        d = ROW - front + .18 * np.sin(W * 5 + m.pos)
        full = np.clip(d + .5, 0, 1)
        pull = exp(-(b % 1) / .45)
        tick = np.sin(W * 26 + (pi / 2) * floor(b * 4 + .03) * np.where(ROW % 2 > 0, 1, -1)) * (.6 + 1.3 * exp(-((b * 4 + .03) % 1) / .25)) + .4 * np.sin(W * 41 - (pi / 2) * floor(b * 8))
        h = full * (.42 + .62 * pack ** 1.2 + .20 * pull + (.07 + .09 * speed) * tick + .35 * exp(-c / .5)) * (.7 + .4 * m.level("sub") * (i < 7) + (.4 + .35 * ease(c, 0, 8)) * (i == 7))
        h = h * (.75 + .35 * net(m.pos * .7)) if i < 4 else h
        h += lip(d, .4) * full * .45 * exp(-c / 1.5)
        n = int(b)                                              # what the undertow drags along, once a beat
        e = ROW - (-1.5 + 10 * (b % 1) ** .8)
        weed = np.where(e > 0, np.exp(-(e / .5) ** 2), np.exp(e / 1.3)) * (np.roll(GRAIN[n % 2], 37 * n, 1) > .52)
        h = np.maximum(h, weed * (.5 + .25 * speed) * (1 - full))
        if 45.4 <= b < 48:                                        # C3 falls to G1
            h = np.maximum(h, np.exp(-((ROW - 8 * (b - 45.5) / 2.4) / .6) ** 2) * .9)
        r.ceiling = dye(h, NIGHT, STORM, ease(pack, .3, .75))
        choir = ease(b, 5.8, 6.4) * (1 - ease(b, 12, 15))
        road(m, r, (.45 + .45 * ease(b, 8, 40)), 0, max(1, i - 1), width=.2 + .12 * pack + .2 * choir)
    lamp(m, r, .85 + .15 * pack, 1.0 + .8 * ease(b, 24, 56))
    lighthouse(m, r, 8 if b < 32 else 4, .6 + .4 * speed)
    if b > 60:                                                # the last bar: the beam is gone too
        r.heads.dim[:] = 0
    moon(m, r, 0.0)


BOOMS = (0, .2, .38, 1.08, 1.5, 3.05)                         # the boom of bar 105 stumbles down the stairs


def silence(q, m, r):
    """2:56. The boom: the line at the back wall bursts, takes her with it, stumbles on a few times and dies away with the sound to nothing. Half a second of real black."""
    a, left = m.pos - 175.962, m.level("mid")
    k, last = since(m.beat - 104 * 4, BOOMS)
    if "ceiling" in r.want:
        h = np.exp((ROW - 7) / (.7 + 3 * exp(-a / .35))) * (1.25 * exp(-a / .5) + .65 * left + .7 * exp(-last / .1) * exp(-a / 1.0)) * (.6 + .6 * net(m.pos)) * min(1.0, left * 3)
        if m.bar >= 106:                                       # the bottom is gone: what is left of it is one strip
            h = h * (ROW == 7) * .8
        r.ceiling = dye(h, STORM)
    if "triangle" in r.want:
        r.triangle += STORM[170] * (left * exp(-a / .6)) * (m.bar < 106)
    white(r, a, .9, .07)
    if m.pos > 178.3:
        r.ceiling, r.triangle = r.ceiling * 0, r.triangle * 0
    fan(m, r, 0, 0, ("cyan", "white"))


LEAPS = ((.10, 4.6), (.40, 2.0), (.58, -1.0))                 # bar 106, beats after 4, and how far the water comes


def comes(q, m, r):
    """2:58.95. It comes, in three leaps, as the noise does: to the middle of the room, over their heads, over the booth. Behind it there is only water."""
    b = m.beat - (105 * 4 + 3)
    front, hit, prev = 9.0, 9.0, 8.0
    for at, to in LEAPS:
        if b >= at - .02:
            hit = (b - at) * T.beat_s
            front, prev = prev + (to - prev) * (1 - exp(-max(0.0, hit) / .03)), to
    if "ceiling" in r.want:
        d = ROW - front - .4 * W ** 2
        gone = .25 if .3 < b < .38 else 1                                                   # it stops for a blink between the first and the second
        r.ceiling = dye(np.where(d < 0, np.exp(-(d / .5) ** 2), .35 + .95 * np.exp(-np.maximum(d, 0) / 1.2) * exp(-max(0.0, hit) / .12)) * gone * (b > .06), DEEP)
    if "triangle" in r.want and b > .56:
        put(r.triangle, .9 * exp(-hit / .1) * np.ones_like(TRI_X), FOAM)
    r.strobe = b > .06
    fan(m, r, 0, 0, ("cyan", "white"))


# ══ 6. drop 2: under water ════════════════════════════════════════════════════════════════

def pressed(m, c, sub, open_, ring, comb=None, floor_=.66):
    """The surface from below: every strip is full, the eight voices of the chord tremble in it as seams of light, and in the middle is the round window through which one sees the sky. Cut the chord, and only the deep is left.
    open_ how wide the window is, ring: how far the last blow has run outward from it."""
    v = wall(m, c, comb)
    if isinstance(v, float):
        h = .40 * sub * sub + 0 * ROW * W
    else:
        h = v * (floor_ + .30 * net(m.pos * .8 + (c.n if comb is None else comb) * 1.7) + .14 * sub)
        h = h + .22 * soft((open_ - FAR_OUT) * 4 + .5) * (open_ > 0)
    if ring < 2:
        h = h + .6 * np.exp(-((FAR_OUT - ring) / .16) ** 2) - .45 * soft((ring - FAR_OUT) * 3) * exp(-ring)
    return h


def drown(r, m, sea, gain):
    """The triangle has gone under as well."""
    if "triangle" in r.want:
        r.triangle += sea[(np.clip((.75 + .35 * np.sin(TRI_RING * TAU * 6 + 1.5 * np.sin(TRI_RING * TAU * 2 - m.pos)) * np.sin(m.pos * .9 + TRI_RING * 20)) * gain, 0, 1.3) * 196).astype(int)]


def tear(m, r, age, size, rim_, heart=FOAM, gain=1.0):
    """The snare rips the surface open from above: hard light through the window, that closes again. First it is only daylight; from bar 117 there is something warm at its edge,
    and it is wider each time the song comes back to it."""
    if "ceiling" in r.want and 0 <= age < .37:
        w = size * 1.2 * (1 - ease(age, .1, .34))                                            # it closes, it doesn't fade: half amber on blue is mud
        k, inner = soft((w - FAR_OUT) * 6 + .3), soft((w * .62 - FAR_OUT) * 6 + .3) * exp(-age / .13)
        r.ceiling *= 1 - .92 * gain * (1 - ease(age, .15, .36))
        put(r.ceiling, k * gain, rim_)
        put(r.ceiling, inner * gain, heart)
    if "triangle" in r.want and age < .6:
        put(r.triangle, VEE * exp(-age / .09) * gain * (.4 + .6 * TRI_TIP), heart)
        put(r.triangle, VEE * np.exp(-((1 - TRI_TIP) / .5) ** 2) * exp(-age / .2) * gain, rim_)


COLD = c3(.10, .62, 1)


def under(q, m, r):
    """2:59.32. No dry land left: all eight strips, the triangle, the walls. Again one held wall, but this time we are inside it, and it comes from all sides: all eight voices tremble around us. A zip where drop 1 had silence.
    Then the kicks are blows on the surface, rings that run out from the window to the walls, and the snares rip it open. Where she cries out (182.2 s) it is amber up there for the first time. In 111 the bottom is cut away and the chord
    stands without air, with four hats on it; 112 breaks into panes, tom, whistle; 114 is torn to shreds, seven zips."""
    b, (k, kick), (n, crack) = drop(m)
    c, sub = Chop(m.beat), m.level("sub")
    held = b < 6
    if "ceiling" in r.want:
        ring = 9 if held else kick / .24
        h = pressed(m, c, sub, .35 if held else .25, ring, 0 if held else None, .74 + .12 * ease(b, 0, 6) if held else .66)       # it presses down
        if c.kind == "l":
            h = h * .2 + 0 * ROW
        elif b < 24 and b >= 16 and c.kind == "c":                                           # muffled: we sink
            h = (.5 + .3 * np.sin(ROW * .9 - 2.5 * m.pos + W * 2)) * soft((1.25 - FAR_OUT) * 2)
        r.ceiling = dye(h, DEEP)
    drown(r, m, DEEP, 1.12 + .12 * ease(b, 0, 6) if held else .12 + .45 * sub + .3 * bool(c.kind) * exp(-c.age / .2)) if c.kind or sub > .3 else None
    lamp(m, r, .6, .8, still=True) if held else None
    scraps(m, r, c, DEEP)
    splash(m, r, kick, 1.0, run=.1)
    tear(m, r, brief(c, crack), .42, COLD) if n != 1 else None
    cry(m, r, c, over=.62)
    white(r, kick, 1.0 if k in (0, 2, 8) else .55, .065 if k == 0 else .05)
    r.strobe = flashing(c, kick, crack)
    fan(m, r, 1 if held else exp(-kick / .22), exp(-crack / .18), ("cyan", "white"))


def pressure(q, m, r):
    """3:12.7. The stutters again, at the bottom of the sea. A boom closes the ring instead of opening it: from the walls to the middle, until it is a point. Glass; the snare that breaks into eight. But where three snares fell in the storm,
    the chord now answers in triplets, five times, each time two strips nearer, and the sixth falls out of the room."""
    b, (k, kick), (n, crack) = drop(m)
    c, b, sub = Chop(m.beat), b - 32, m.level("sub")
    if "ceiling" in r.want:
        close = 1.35 - 1.25 * ease(kick, 0, .62)
        h = np.exp(-((FAR_OUT - close) / .2) ** 2) * 1.2 * exp(-max(0.0, kick - .5) / .12) + (.45 * soft((close - FAR_OUT) * 3) + .25 * sub) * exp(-kick / .3)
        if c.kind == "c":
            j = CHOP_KIND[:c.n].rfind("m")
            at = 7 - 1.55 * (c.n - j - 1)
            h = np.exp(-((ROW - at) / 1.0) ** 2) * (1.0 + .3 * exp(-c.age / .06)) * (.8 + .2 * np.cos(W * 9 + c.n)) + .12
        elif c.kind == "f":
            h = np.exp(-((ROW - (.6 + 8.5 * c.u ** 1.4)) / 1.0) ** 2) * 1.15 + 0 * W
        elif c.kind == "m":
            h = np.maximum(h, wall(m, c) * 1.1)
        r.ceiling = dye(h, DEEP)
    if 2 <= b < 3.4:
        echoes(m, r, 52, crack, DEEP)
    elif b >= 6:
        tear(m, r, crack, .5, COLD)
    if "triangle" in r.want and c.kind in ("m", "c") and c.age < .3:
        put(r.triangle, (np.sin(TRI_RING * TAU * 15 + c.n) > .8) * exp(-c.age / .12), FOAM)
    white(r, kick, .8, .06)
    r.strobe = flashing(c, kick, crack) or 2 <= b < 2.5
    fan(m, r, exp(-kick / .25), exp(-crack / .12) if b < 6 else 0, ("cyan", "white"))
    if c.kind == "c":
        r.heads.dim[BOOTH] = (np.arange(8) == (c.n * 3) % 8) * exp(-c.age / .12)


WARM = c3(1, .34, .06)


def undertow(q, m, r):
    """3:16. The current takes hold: arrows of jade and turquoise as wide as the room stream from the back wall to the booth, one step for every cut of the chord; where the chord is cut they are gone, and the deep is empty. In 119 the sub pushes,
    in 121 the bottom is missing and the arrows come out of the depth one strip more with every blink. The snares open on something warm."""
    b, (k, kick), (n, crack) = drop(m)
    c, sub = Chop(m.beat), m.level("sub")
    if "ceiling" in r.want:
        go = c.n * 1.0 + .8 * ease(c.age, 0, .16) + .5 * heave(m)
        e = (ROW + go - 3.0 * AW) % 4
        arrow = np.where(e < 1.9, 1.0, 0.0) * (1.02 - .14 * e) + np.exp(-(np.minimum(e, 4 - e) / .3) ** 2) * .14
        v = wall(m, c, 0)
        if 56 <= b < 58:                                         # the filter opens
            arrow = arrow * soft((ROW - 7 + 8 * ease(b, 56.2, 58)) + .5)
        if isinstance(v, float):
            h = .42 * sub * sub + 0 * ROW * W
        else:
            h = (.88 + .3 * heave(m)) * np.maximum(.36 * (.4 + .6 * sub) * (b < 56 or b > 58), arrow * (.80 + .22 * v) * (.35 + .7 * c.loud))
            h = h * (soft((.75 - AW) * 5) if c.kind == "o" else 1)
        if c.kind == "l":
            h = h * .12
        if kick < .6:
            f = kick / .24
            h = h + .5 * np.exp(-((FAR_OUT - f) / .18) ** 2)
        r.ceiling = dye(h, JADE)
    drown(r, m, JADE, .1 + .45 * sub + .3 * bool(c.kind) * exp(-c.age / .2)) if c.kind or sub > .3 else None
    scraps(m, r, c, JADE)
    splash(m, r, kick, 1.0, run=.1)
    tear(m, r, brief(c, crack), .6, WARM, FOAM)
    white(r, kick, .8 if b in (40,) or KICKS2[k] in (40, 48) else .45, .05)
    r.strobe = flashing(c, kick, crack)
    fan(m, r, exp(-kick / .22), exp(-crack / .18), ("cyan", "white"))


def nine(q, m, r):
    """3:26.2. The whole song in three seconds. Nine kicks, three, three, two: the first eight are the eight strips, one after the other from the back to the booth, and they stay; the ninth is the triangle.
    Then her voice tears through all of it (208.95 s): amber, everywhere, and it is still falling when the wall comes back."""
    b, (k, kick), (n, crack) = drop(m)
    c, b = Chop(m.beat), b - 64
    done = k - KICKS2.index(64) + 1
    if "ceiling" in r.want:
        full = ROW > 7.5 - min(done, 8)
        h = full * (.78 + .2 * net(m.pos)) * (.62 + .38 * bool(c.kind)) + .5 * (ROW == 8 - done) * exp(-kick / .12) + full * .3 * exp(-kick / .08)
        if b > 6:
            h = h * (.5 - .5 * ease(b, 6.4, 7))
        r.ceiling = dye(h, DEEP)
    if done >= 9:
        drown(r, m, DEEP, 1.1 * (b < 6))
        splash(m, r, kick, 1.0, run=0.0)
    elif "triangle" in r.want:                                   # it counts them
        put(r.triangle, EDGE * (np.abs((TRI_X + 1.32) / 2.44 * 9 - done + .5) < .5) * exp(-kick / .15), FOAM)
    if b >= 6:
        tear(m, r, crack, .8, WARM, FOAM) if b < 7 else None
        scraps(m, r, c, DEEP)
        cry(m, r, c, 1.1 - .5 * ease(b, 7.4, 8), over=1.6 - .9 * ease(b, 7.4, 8))
    r.strobe = kick < .08 or crack < .12
    fan(m, r, 0, exp(-crack / .2), ("cyan", "white"))
    h = r.heads
    h.dim[BOOTH] = np.maximum(h.dim[BOOTH], (np.arange(8) == (done - 1) % 8) * exp(-kick / .2) * (b < 6))


def daybreak(q, m, r):
    """3:29.5. The wall is held again, and the water has changed: there is a day up there. Rose, all of it, and hats in 32nds glitter round the triangle. The window stands open and wider with every blow, and what the snares let in is hers now.
    One beat of nothing in 127; two kicks come where a snare was; 128 ends on her cry; 130 on a line that lifts her up."""
    b, (k, kick), (n, crack) = drop(m)
    c, b, sub = Chop(m.beat), b - 72, m.level("sub")
    held = b < 4.2
    wide = .3 + .35 * min(1.0, b / 22)
    if "ceiling" in r.want:
        h = pressed(m, c, sub, wide, 9 if b < .6 else kick / .24, 0 if held else None, .78 if held else .70)
        if c.kind == "l":                                         # the lead alone: rings that open
            h = .15 + 1.0 * np.exp(-((FAR_OUT - 1.4 * c.u) / .2) ** 2) + .15 * soft((1.4 * c.u - FAR_OUT) * 3)
        r.ceiling = dye(h, ROSE)
    drown(r, m, ROSE, (1.0 if held else .12 + .5 * sub + .3 * bool(c.kind) * exp(-c.age / .2))) if c.kind or sub > .3 else None
    scraps(m, r, c, ROSE) if c.kind != "l" else None
    splash(m, r, kick, 1.0, ROSE[250], run=.1)
    tear(m, r, brief(c, crack), wide + .2, AMBER, CANDLE)
    cry(m, r, c, over=.9)
    white(r, kick, 1.0 if b < 1 else .5, .08 if b < 1 else .05, GLARE)
    r.strobe = flashing(c, kick, crack)
    fan(m, r, max(held, exp(-kick / .22)), exp(-crack / .18), ("magenta", "white"))


def breath(q, m, r):
    """3:39.6. The last stutters. A boom, and the chord falls shut behind it until there is only a murmur, low and warm; silence; the snare that breaks into eight; and out of nothing the chord opens again, longer than ever, from the back wall
    to the booth, and it is turning gold. One more boom, one more snare, and the held chord slides down the whole room."""
    b, (k, kick), (n, crack) = drop(m)
    c, b, sub = Chop(m.beat), b - 96, m.level("sub")
    if "ceiling" in r.want:
        close = 1.35 - 1.25 * ease(kick, 0, .62)
        h = np.exp(-((FAR_OUT - close) / .22) ** 2) * 1.2 * exp(-max(0.0, kick - .5) / .1) + (.5 * soft((close - FAR_OUT) * 3) + .25 * sub) * exp(-kick / .25)
        if b >= 3 and c.kind == "r":
            h = np.maximum(h, wall(m, c) * (.55 + .55 * c.u))
        elif c.kind in ("c", "f") and b > 4:
            slide_ = 9 * ease(b, 7.4, 8.0) if c.kind == "f" else 0
            h = np.maximum(h * .2, (.72 + .25 * np.cos(W * 3 + ROW * .8 - m.pos * 3) + .12 * np.cos(TAU * 4.8 * m.pos)) * soft((ROW - slide_ + 1.0) * .9))
        elif c.kind == "o":
            h = np.maximum(h, wall(m, c))
        r.ceiling = dye(h, ROSE, GOLD, ease(b, 3.5, 6.4))
    murmur = ease(b, .9, 1.1) * (1 - ease(b, 1.4, 1.55))
    if murmur > 0:
        if "ceiling" in r.want:
            put(r.ceiling, np.exp(-ROW / 1.6) * np.exp(-(W / .6) ** 2) * .55 * murmur * (.8 + .2 * np.sin(m.pos * 60 + ROW)), AMBER)
        lamp(m, r, murmur, 1.2, still=True, rest=.7)
    if 2 <= b < 3.4:
        echoes(m, r, 8, crack, ROSE)
    else:
        tear(m, r, crack, .7, AMBER, CANDLE)
    white(r, kick, .8, .06, GLARE)
    drown(r, m, GOLD, .7 * c.u * (b > 3) + .5 * (b > 6)) if b > 3 and c.kind in ("r", "c", "f") else None
    r.strobe = flashing(c, kick, crack) or 2 <= b < 2.5
    fan(m, r, exp(-kick / .25), exp(-crack / .2), ("magenta", "white"))


def sunrise(q, m, r):
    """3:43. We come up through the surface, and there it is: the last push is all hers, the sea is gold from wall to wall. Now the light comes the other way, from the booth over the crowd to the back, in broad beams, and every cut of the chord turns them;
    every kick throws them, every snare opens the sky. The last climb of the sub (232.2 s) is the one from before the storm. This time nobody is afraid of it."""
    b, (k, kick), (n, crack) = drop(m)
    c, b, sub = Chop(m.beat), b - 104, m.level("sub")
    if "ceiling" in r.want:
        turn = c.n * .85 + .5 * ease(c.age, 0, .12)
        if b < 4:
            turn = .7 * b
        beams = .5 + .5 * np.sin(np.arctan2(W, (ROW + 2.2) / 5.5) * 11 + .9 * np.sin(turn * pi / 2) + .3 * m.pos)       # from a sun behind the booth
        v = wall(m, c, 0)
        if isinstance(v, float):
            h = .5 * sub * sub + .16 * beams + 0 * ROW * W
        else:
            h = (.40 + .42 * beams + .32 * v + .06 * sub) * (.55 + .5 * c.loud) * (.9 + .25 * heave(m))
            if c.kind == "o":
                h = h * soft((.75 - AW) * 5)
        if kick < .8:
            d = ROW - (-.8 + 9 * kick / .3)
            h = h * (1 - .35 * exp(-kick / .2)) + .7 * np.exp(-(d / .9) ** 2)
        if c.kind == "v":
            h = h * .25
        elif 16.2 <= b < 18:                                      # no bottom: only the beams, and they open
            h = beams * soft((ROW + 1.0) - 8 * (1 - ease(b, 16, 18)) + 1) * 1.05
        elif b >= 22:
            rise = min(1.0, (b - 22) / 2)
            h = h * (.8 + .1 * rise) + .85 * np.exp(-((ROW - 7.8 + 9 * rise) / .9) ** 2) + .25 * rise
        r.ceiling = dye(h, GOLD)
    drown(r, m, GOLD, .35 + .4 * sub + .35 * bool(c.kind) * exp(-c.age / .2))
    lamp(m, r, 1.0, 1.5, still=True, rest=.8)
    scraps(m, r, c, GOLD)
    splash(m, r, kick, 1.0, GOLD[250], run=0.0)
    tear(m, r, crack, 1.0, AMBER, CANDLE)
    white(r, kick, 1.0 if b < 1 else .5, .08 if b < 1 else .05, GLARE)
    r.strobe = flashing(c, kick, crack)
    fan(m, r, exp(-kick / .22), exp(-crack / .18), ("orange", "white"))
    r.heads.dim[[0, 2, 5, 7]] = np.maximum(r.heads.dim[[0, 2, 5, 7]], .6 * bool(c.kind))


# ══ 7. her ════════════════════════════════════════════════════════════════════════════════

def last_ebb(q, m, r):
    """3:53. The same falling sub as after the storm, and the same tide going out; but the water is gold, and nobody is afraid of it. The drums are only a pulse far out, a soft snare on 3."""
    b = q.beat
    tide_out(m, r, low_tide(m, 139), GOLD)
    puddles(m, r, .9 * ease(b, 2, 6), 1.8)
    pulse(m, r, ROSE, .6)
    drown(r, m, GOLD, .8 * (1 - ease(b, 0, 6)))
    lamp(m, r, 1.0, 1.3)
    moon(m, r, .6 * ease(b, 2, 8))


def pools(q, m, r):
    """4:00. Wet sand in the first light. Her notes stand in pools, and slowly the pools become the road again, wall to wall as in the middle of the song, only now there is no black sea around it.
    The heart of the tide still beats at the back wall, 1 and 3.5. Around bar 147 one more swell lifts the back strips, rose, and lets them down; and in 149 she slides an octave and a half down the road."""
    if "ceiling" in r.want:
        air = ease(m.pos, 243.5, 247) * (1 - ease(m.pos, 249, 252))
        h = np.exp((ROW - 7) / (.6 + 2.2 * air)) * (.26 + .5 * air) * (.55 + .7 * net(m.pos * .5))
        r.ceiling = dye(h, ROSE, GOLD, .35)
        puddles(m, r, 1.0, 2.0)
        road(m, r, .35 + .6 * ease(m.pos, 240, 248), width=.18 + .14 * ease(m.pos, 243, 249), late=.11)
    pulse(m, r, ROSE, .8)
    lamp(m, r, 1.0, 1.4)
    moon(m, r, .6)


def alone(q, m, r):
    """4:13. As it began: a line on the last strip, and her. But the line is warm, and it has a pulse. It goes first; then the light over the booth closes to a point, and with her last note that is gone too."""
    t = m.pos
    if "ceiling" in r.want:
        going = 1 - ease(t, 253.5, 257.6)
        h = np.zeros((STRIPS, LEDS), np.float32)
        h[7] = np.exp(-(W[0] / (.25 + .8 * going)) ** 4) * (.45 + .3 * np.sin(W[0] * 9 + t * .6)) * going * 1.1
        r.ceiling = dye(h, GOLD)
        road(m, r, .95 * (1 - ease(t, 252.5, 256.5)), 0, 6, width=.3, late=.11)
    pulse(m, r, ROSE, .7 * (1 - ease(t, 254, 257.8)), .8 * (1 - ease(t, 254, 257.8)))
    end = ease(t, 256, 258.8)
    lamp(m, r, (1 - end ** 3) * (t < 258.85), 1.1 - .75 * end, pool=.6 * (1 - ease(t, 254, 257.5)))
    moon(m, r, .6 * (1 - ease(t, 252.5, 256)))


# ── the whole song ────────────────────────────────────────────────────────────────────────
def with_screen(scene):
    """Every scene has its other half in rising_tides_screen.py, under the same clock."""
    def both(q, m, r):
        if len(r.want) > 1 or "screen" not in r.want:
            scene(q, m, r)
        if "screen" in r.want:
            from . import rising_tides_screen as screen
            screen.SCENES[scene](q, m, r.screen)
    return both


SCENES = [(bar, with_screen(scene)) for bar, scene in [
    (0, gleam),              # 0:00     her voice; one cold line on the last strip
    (9, laps),               # 0:15     sub: four waves on a beach, each a strip further
    (17, mirror),            # 0:28     her alone, and her light on still water
    (25, shallows),          # 0:42     claps are foam, the bass ripples; three strips, four ...
    (33, breakers),          # 0:55     waves that break at the booth on the kick; the bass trembles
    (36.75, nothing),        # 1:01.6   a beat of nothing, and a breath
    (37, swell),             # 1:02     every kick lifts the water; jade turns violet
    (41, soar),              # 1:08.7   the bass leaves: a road of light on a black sea
    (45, gather),            # 1:15.4   rolls: crests strip by strip, far lightning, the trough
    (49, storm),             # 1:22.15  DROP 1: the wave stands still, and falls
    (57, thunder),           # 1:35.6   black, with one thing at a time in it
    (59, rolling),           # 1:39     the room is a ship
    (63, brink),             # 1:45.6   the chord opens, the sub climbs
    (65, ebb),               # 1:49     the tide goes out; her voice in pools
    (73, tidewater),         # 2:02     night, deep blue, lighthouse; the water climbs again
    (89, drawback),          # 2:29     eight chords take eight strips; the tempo bends
    (105, silence),          # 2:56     boom, and nothing
    (106.75, comes),         # 2:58.9   it comes, in three leaps
    (107, under),            # 2:59.3   DROP 2: we are under water
    (115, pressure),         # 3:12.7   stutters at the bottom; triplets
    (117, undertow),         # 3:16     arrows of current
    (123, nine),             # 3:26.2   nine kicks: eight strips and the triangle; her cry
    (125, daybreak),         # 3:29.5   rose
    (131, breath),           # 3:39.6   it shuts, and opens
    (133, sunrise),          # 3:43     gold
    (139, last_ebb),         # 3:53     the tide goes out again
    (143, pools),            # 4:00     her light on wet sand
    (151, alone),            # 4:13     the line, and her
]]
