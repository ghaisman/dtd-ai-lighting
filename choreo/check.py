"""Measures a rendered design: does it follow the music, use the room, and stay within limits?
Lines marked ! break a rule; the other numbers are for comparing."""
from __future__ import annotations

import numpy as np

from .room import HEADS, ROOM

MOST_MS = dict(screen=6)          # and 3 for the others
MOODS = ("rest", "calm", "groove", "peak", "build", "drop")


def _follow(x, beat, every=1.0):
    """0..1: how much of the brightening of x happens at the same place in every beat."""
    up = np.maximum(0, np.diff(x))
    return abs((up * np.exp(2j * np.pi * beat[1:] / every)).sum()) / up.sum() if up.sum() > 1e-6 else 0.0


def _flashes(x, fps):
    """How often per second x jumps up and back down by a tenth of full or more, around each frame."""
    up = np.zeros(len(x))
    low = x[0]
    high = x[0]
    rising = False
    for i, v in enumerate(x):
        if rising:
            high = max(high, v)
            if v < high - 0.1:
                rising, low = False, v
        else:
            low = min(low, v)
            if v > low + 0.1:
                rising, high = True, v
                up[i] = 1
    return np.convolve(up, np.ones(fps), "same")


def heads_of(dmx):
    """Pan and tilt in degrees, and dimmer 0..1, from the DMX bytes."""
    first = ROOM["dmx_window"]["first"]
    pan, tilt, dim, strobe = (np.zeros((len(dmx), HEADS)) for _ in range(4))
    for i, m in enumerate(ROOM["movers"]):
        p, at = ROOM["profiles"][m["profile"]], m["address"] - first
        ax = lambda c: dmx[:, at + c[0]] / 255 if len(c) == 1 else (dmx[:, at + c[0]] * 256.0 + dmx[:, at + c[1]]) / 65535  # noqa: E731
        pan[:, i], tilt[:, i] = ax(p["pan"]) * p["pan_deg"], ax(p["tilt"]) * p["tilt_deg"]
        dim[:, i], strobe[:, i] = dmx[:, at + p["dimmer"]] / 255, dmx[:, at + p["strobe"]]
    return pan, tilt, dim, strobe


def report(r) -> list[str]:
    fps, log = r["fps"], r["log"]
    mood = np.array([x[5] for x in log])
    beat, lock, may = (np.array([x[i] for x in log], float) for i in (1, 3, 7))
    c, t = r["ceiling"] / 255.0, r["triangle"] / 255.0
    _, _, dim, _ = heads_of(r["dmx"])
    pan, tilt, _, _ = heads_of(r["dmx"])
    whole = {"ceiling": c.max(3).mean((1, 2)), "triangle": t.max(2).mean(1), "movers": dim.mean(1)}
    pic = r.get("screen") or {}
    if pic:
        whole["screen"] = pic["level"]
    print(f"\n{'':10s}" + "".join(f"{k:>9s}" for k in MOODS) + "   on the beat   ms per frame")
    for k, x in whole.items():
        rows = "".join(f"{x[mood == q].mean():9.2f}" if (mood == q).any() else f"{'-':>9s}" for q in MOODS)
        on = lock > 0.9
        print(f"{k:10s}{rows}   {_follow(np.where(on, x, x[on].mean() if on.any() else 0), beat):11.2f}   {r['ms'][k]:12.2f}")
    print(f"{'time in it':10s}" + "".join(f"{(mood == q).mean():9.0%}" for q in MOODS))
    lit = c.max(3) > 0.02
    light = c.reshape(-1, 3)[lit.reshape(-1)][::97]
    sat = 1 - light.min(1) / np.maximum(light.max(1), 1e-6) if len(light) else np.zeros(1)
    rows = c.max(3).mean(2)
    print(f"ceiling: lit {lit.mean():.0%} of the LEDs on average, dark frames {(c.max((1, 2, 3)) < 0.02).mean():.0%}, colourful {np.mean(sat):.2f}, "
          f"rows differ by {rows.std(1).mean():.3f}, along a row {c.max(3).std(2).mean():.3f}, frame to frame {np.abs(np.diff(c, axis=0)).mean():.4f}")
    speed = np.hypot(np.diff(pan, axis=0), np.diff(tilt, axis=0)) * fps
    on = dim[1:] > 0.05
    print(f"heads: lit {(dim > 0.05).mean():.0%}, moving {(speed[on] > 3).mean() if on.any() else 0:.0%} of the time they are lit, "
          f"at a median of {np.median(speed[on & (speed > 3)]) if (on & (speed > 3)).any() else 0:.0f} and at most {speed[on].max() if on.any() else 0:.0f} degrees/s")
    if pic:
        y = pic["level"]
        print(f"screen: {y.mean():.2f} of full light on average, 9 seconds in 10 under {np.quantile(y, 0.9):.2f}, dark {(y < 0.004).mean():.0%} of the time")
    bad = []
    for k, x in whole.items():
        f = _flashes(x, fps)
        out = (f > 3.5) & (np.convolve(may, np.ones(fps), "same") == 0)
        if out.any():
            bad.append(f"! {k} flashes more than three times a second outside drops, {out.sum() / fps:.1f} s, first at {log[int(np.argmax(out))][0]:.1f} s")
        if f.max() > 11:
            bad.append(f"! {k} flashes {f.max():.0f} times a second; 10 is the limit")
    if pic:
        long = np.convolve(pic["white"] > 0.42, np.ones(int(0.4 * fps)), "same")
        if long.max() >= int(0.4 * fps):
            bad.append(f"! the screen is a white field for too long at {log[int(long.argmax())][0]:.1f} s")
    for k, ms in r["ms"].items():
        if ms > MOST_MS.get(k, 3):
            bad.append(f"! {k} takes {ms:.1f} ms a frame; {MOST_MS.get(k, 3)} is the limit")
    print("\n".join(bad) if bad else "limits: fine")
    return bad


if __name__ == "__main__":
    raise SystemExit("run python -m choreo.render, it prints this report")
