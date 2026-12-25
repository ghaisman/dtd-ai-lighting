"""Visualizer checks: packets in, saved shows out, and room.json vs the rig.

    python tests/test_visualizer.py
"""
from __future__ import annotations

import json
import socket
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import config as cfg                                              # noqa: E402
from dmx.artnet import build_artdmx                               # noqa: E402
from dmx.fixtures import MidMovingHead, MovingHead                # noqa: E402
from visualizer import receiver, recording                        # noqa: E402

ROOM = receiver.load_room()
fails = 0


def check(name: str, ok: bool, detail: str = "") -> None:
    global fails
    fails += not ok
    print(f"{'PASS' if ok else 'FAIL'}  {name}{'  ' + detail if detail and not ok else ''}")


def ddp(data: bytes, offset: int, push: bool) -> bytes:
    import struct
    return struct.pack(">BBBBIH", 0x40 | push, 1, 1, 1, offset, len(data)) + data


# ── room.json agrees with the software that drives the lights ─────────
c = ROOM["ceiling"]
check("ceiling size matches config", (c["strips"], c["leds_per_strip"]) == (cfg.NUM_STRIPS, cfg.LEDS_PER_STRIP))
check("triangle size matches config", ROOM["triangle"]["leds"] == cfg.TRIANGLE_LEDS)
check("mover patch matches config",
      [(m["name"], m["address"], m["profile"]) for m in ROOM["movers"]]
      == [(n, a, p) for n, _, a, _, p in cfg.DMX_MOVING_HEADS])
for key, cls, colors, gobos, onset in (
        ("beam12", MovingHead, cfg.MH_COLORS, cfg.MH_GOBOS, cfg.MH_STROBE_MIN),
        ("mid11", MidMovingHead, cfg.MID_COLORS, cfg.MID_GOBOS, cfg.MID_STROBE_MIN)):
    p = ROOM["profiles"][key]
    check(f"{key} channels match the fixture class",
          (p["pan"][0], p["tilt"][0], p["dimmer"], p["strobe"], p["color"], p["gobo"], p["prism"])
          == (cls.PAN, cls.TILT, cls.DIMMER, cls.STROBE, cls.COLOR, cls.GOBO, cls.PRISM))
    check(f"{key} wheels match config", (p["colors"], p["gobos"], p["strobe_onset"]) == (colors, gobos, onset))
first, count = ROOM["dmx_window"]["first"], ROOM["dmx_window"]["count"]
check("DMX window covers every mover", all(
    first <= m["address"] and m["address"] + 11 <= first + count for m in ROOM["movers"]))

# ── packets ───────────────────────────────────────────────────────────
f = receiver.DDPFrame(4)
f.feed(ddp(b"\x01" * 6, 0, False))
check("half a frame is not shown", f.data == bytes(12) and f.count == 0)
f.feed(ddp(b"\x02" * 6, 6, True))
check("PUSH completes the frame", f.data == b"\x01" * 6 + b"\x02" * 6)
check("oversized and junk packets are ignored",
      not f.feed(ddp(b"\x03" * 12, 6, True)) and not f.feed(b"\x40") and not f.feed(b""))
d = receiver.DMXFrame(300, 4)
d.feed(build_artdmx(1, 0, bytes(299) + b"\x07\x08\x09\x0a" + bytes(209)))
check("DMX window is 1-based", d.data == b"\x07\x08\x09\x0a")
check("other universes are ignored", not d.feed(build_artdmx(1, 1, bytes(512))))

rx = receiver.Receiver(ROOM)
rx.start()
try:
    rng = np.random.default_rng(0)
    ceil, tri = (rng.integers(0, 256, n * 3, np.uint8).tobytes() for n in (1600, 1014))
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        for ip, data in ((receiver.CEILING_IP, ceil), (receiver.TRIANGLE_IP, tri)):
            for o in range(0, len(data), 1440):
                s.sendto(ddp(data[o:o + 1440], o, o + 1440 >= len(data)), (ip, receiver.DDP_PORT))
        s.sendto(build_artdmx(1, 0, bytes(i % 256 for i in range(512))), (receiver.DMX_IP, receiver.ARTNET_PORT))
    time.sleep(0.3)
    snap = rx.snapshot()
    check("ceiling and triangle stay separate over UDP", snap[:4800] == ceil and snap[4800:7842] == tri)
    check("DMX arrives over UDP", snap[7842:7846] == bytes((43, 44, 45, 46)))
    time.sleep(receiver.STALE_S)
    check("a silent source goes dark", not any(rx.snapshot()))
finally:
    rx.stop()

# ── saved shows ───────────────────────────────────────────────────────
with tempfile.TemporaryDirectory() as tmp:
    frames = [bytes(np.random.default_rng(i).integers(0, 256, 7986, np.uint8)) for i in range(recording.ROWS_PER_FILE + 5)]
    out = recording.save(frames, "A/B: test?", (1600, 1014), root=Path(tmp))
    meta = json.loads((out / "meta.json").read_text())
    back = np.concatenate([np.asarray(Image.open(out / n)) for n in meta["files"]]).reshape(len(frames), -1)
    check("saved shows are lossless", back[:, :7986].tobytes() == b"".join(frames))
    check("live takes never overwrite", recording.save(frames[:2], "A/B: test?", (1600, 1014), root=Path(tmp)) != out)

print(f"\n{'ALL PASS' if not fails else f'{fails} FAILED'}")
sys.exit(bool(fails))
