"""Makes type.png and type.json, the letters of the LED screen, from the Archivo font (SIL Open Font License,
dashboard/live/archivo-LICENSE.txt). Only needed to change the letters; the show reads the two files.

    pip install fonttools brotli
    python -m choreo.screens.make_type FILE.woff2 [FILE.woff2 ...]      Archivo with both axes; more files for more accents

Not pictures of letters but distances: how far each point is from the nearest edge. From those a letter can be drawn at
any size with clean edges, as an outline, fatter, thinner or half dissolved. Every letter is there in four cuts, narrow and
wide, black and light, in cells of the same size, so that anything between them is a blend.
"""
from __future__ import annotations

import io
import json
import sys
from pathlib import Path

import numpy as np

CAP, ABOVE, BELOW, SIDE = 64, 32, 22, 14            # texels: a capital, room over it for accents, under it, and beside it
FAR = 14.0                                          # texels of distance that are kept, to both sides
FINE = 8                                            # drawn this much larger to measure
CUTS = ((62, 900), (125, 900), (62, 300), (125, 300))
CHARS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789&!?.,:;'\"-+/()#%$@*=ÀÁÂÃÄÅÆÇÈÉÊËÌÍÎÏÑÒÓÔÕÖØÙÚÛÜÝŒŠŽŁĆČŃŚŻĞİ"
PAIRS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-.,'&"


def main(files):
    from fontTools.ttLib import TTFont
    from fontTools.varLib.instancer import instantiateVariableFont
    from PIL import Image, ImageDraw, ImageFont
    from scipy.ndimage import distance_transform_edt as far

    def cut(file, width, weight):
        font = instantiateVariableFont(TTFont(file), {"wdth": width, "wght": weight})
        font.flavor = None
        out = io.BytesIO()
        font.save(out)
        size = CAP * FINE * font["head"].unitsPerEm / font["OS/2"].sCapHeight
        return ImageFont.truetype(io.BytesIO(out.getvalue()), size), set(font.getBestCmap())

    cuts = [[cut(f, *c) for f in files] for c in CUTS]
    rows, cells, wide, where, at = ABOVE + CAP + BELOW, [], {}, {}, 0
    chars = [c for c in CHARS if any(ord(c) in known for _, known in cuts[0])]
    for c in chars:
        fonts = [next(f for f, known in cut if ord(c) in known) for cut in cuts]
        adv = [f.getlength(c) / FINE for f in fonts]
        cols = int(np.ceil(sum(adv[:2]) / 2))                       # each cut squeezed or stretched into this many
        stack = []
        for f, a in zip(fonts, adv):
            big = Image.new("L", (int((a + 2 * SIDE) * FINE), rows * FINE))
            ImageDraw.Draw(big).text((SIDE * FINE, (ABOVE + CAP) * FINE), c, font=f, fill=255, anchor="ls")
            ink = np.asarray(big) > 127
            d = (far(~ink) - far(ink)) / FINE                       # negative inside
            # the letter itself is squeezed to `cols`, the room beside it is not: so the edges of all cuts lie close together
            tx = np.arange(cols + 2 * SIDE) + 0.5
            x = np.interp(tx, (0, SIDE, SIDE + cols, cols + 2 * SIDE), (0, SIDE, SIDE + a, a + 2 * SIDE)) * FINE - 0.5
            i = np.clip(x.astype(int), 0, d.shape[1] - 2)
            d = d.reshape(rows, FINE, -1).mean(1)
            d = d[:, i] + (d[:, i + 1] - d[:, i]) * (x - i)
            stack.append(np.clip(np.round(128 + d * 127 / FAR), 0, 255).astype(np.uint8))
        cells.append(np.concatenate(stack))
        where[c], wide[c] = [at, cols + 2 * SIDE], [round(a / CAP, 4) for a in adv]
        at += cols + 2 * SIDE
    kern = []
    for f in (cuts[0][0][0], cuts[1][0][0]):
        kern.append({a + b: round(k, 3) for a in PAIRS for b in PAIRS
                     if abs(k := (f.getlength(a + b) - f.getlength(a) - f.getlength(b)) / FINE / CAP) > 0.012})
    here = Path(__file__).parent
    Image.fromarray(np.concatenate(cells, 1)).save(here / "type.png", optimize=True)
    space = [round(cut[0][0].getlength(" ") / FINE / CAP, 4) for cut in cuts]
    (here / "type.json").write_text(json.dumps({"cap": CAP, "above": ABOVE, "below": BELOW, "side": SIDE, "far": FAR, "space": space,
                                                "where": where, "wide": wide, "kern": kern}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{len(chars)} letters, {(here / 'type.png').stat().st_size // 1024} kB")


if __name__ == "__main__":
    main(sys.argv[1:])
