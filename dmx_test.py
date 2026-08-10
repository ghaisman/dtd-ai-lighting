r"""
dmx_test.py — Art-Net transport diagnostic for the moving heads.

If the movers are unresponsive, this isolates WHERE: it sends an unmistakable
test (beam full-white + a slow pan sweep) straight to the patched addresses and
lets you vary the one thing QLC+ most often gets wrong — the Art-Net universe.

Stop soundserver.py AND QLC+ first (one Art-Net source at a time).

    python dmx_test.py --poll          # DISCOVER Art-Net nodes on the LAN
                                       #   (prints each node's IP + universes)
    python dmx_test.py --scan          # cycle Art-Net universe 0,1,2,3 (4s each)
    python dmx_test.py --scan --broadcast   # same, but broadcast to the whole LAN
    python dmx_test.py --universe 0    # force Art-Net universe 0 (QLC+ "Uni 1")
    python dmx_test.py --ip 192.168.0.107
    python dmx_test.py --raw 306 255   # HOLD one raw DMX channel (1-based) at a value

Start with --poll: if no node replies, nothing on the LAN is listening for
Art-Net (QLC+ isn't set to RECEIVE it / no hardware node), which is the whole
problem. If a node replies, use ITS ip + universe.

Watch the heads. Whichever universe makes them MOVE is the one to put in the
config patch. If none do, it's not the universe — see the checklist printed at
startup (QLC+ input mapping / firewall / wrong node IP).
"""
from __future__ import annotations

import argparse
import math
import socket
import struct
import sys
import time

import config as cfg
from dmx.artnet import ArtNetLink
from dmx.fixtures import load_moving_heads

if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

_CHECKLIST = """\
If NO universe makes them move, the packets aren't reaching the fixtures:
  1. QLC+ must be set to RECEIVE Art-Net (Inputs/Outputs → Art-Net → an INPUT
     universe), mapped to the DMX output. "Art-Net output" alone won't take our
     data. Close QLC+ entirely to rule it out if you have a hardware node.
  2. Is 192.168.0.107 the machine/node that actually converts Art-Net→DMX?
     Try --broadcast to hit any node on the LAN.
  3. Firewall on the QLC+ machine may block inbound UDP 6454 — allow it.
  4. Confirm the fixtures' own DMX start addresses are 300,312,…,384 and they're
     in 12-channel / DMX mode (not sound-active / auto).
"""


def _directed_broadcast(ip: str) -> str:
    """/24 subnet broadcast for `ip` (e.g. 192.168.0.107 → 192.168.0.255).
    More reliable than 255.255.255.255, which many stacks won't forward."""
    parts = ip.split(".")
    if len(parts) == 4:
        return ".".join(parts[:3] + ["255"])
    return "255.255.255.255"


def parse_pollreply(data: bytes):
    """ArtPollReply bytes → (node_ip, short_name, [output universes]) or None."""
    if len(data) < 200 or data[:8] != b"Art-Net\x00":
        return None
    if struct.unpack("<H", data[8:10])[0] != 0x2100:
        return None
    node_ip = ".".join(str(b) for b in data[10:14])
    short = data[26:44].split(b"\x00")[0].decode("latin-1", "replace")
    net, sub = data[18], data[19]
    nports = struct.unpack("<H", data[172:174])[0] if len(data) >= 174 else 0
    swout = data[190:194] if len(data) >= 194 else b"\0\0\0\0"
    unis = [((net << 8) | (sub << 4) | (swout[i] & 0x0F))
            for i in range(min(4, max(1, nports)))]
    return node_ip, short, unis


def poll(ip: str, timeout: float = 3.0) -> None:
    """Broadcast ArtPoll and print the ArtPollReply from every node found."""
    bcast = _directed_broadcast(ip)
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    try:
        sock.bind(("0.0.0.0", cfg.ARTNET_PORT))
    except OSError as e:
        print(f"Can't bind UDP {cfg.ARTNET_PORT} ({e}). Close QLC+/soundserver first.")
        return
    sock.settimeout(0.4)

    poll_pkt = (b"Art-Net\x00" + struct.pack("<H", 0x2000)
                + struct.pack(">H", 14) + bytes([0x06, 0x10]))  # TalkToMe, Priority
    print(f"ArtPoll → {bcast}:{cfg.ARTNET_PORT}  (listening {timeout:.0f}s)…")
    sock.sendto(poll_pkt, (bcast, cfg.ARTNET_PORT))
    sock.sendto(poll_pkt, ("255.255.255.255", cfg.ARTNET_PORT))

    seen = {}
    t0 = time.perf_counter()
    while time.perf_counter() - t0 < timeout:
        try:
            data, addr = sock.recvfrom(1024)
        except socket.timeout:
            continue
        parsed = parse_pollreply(data)
        if parsed:
            node_ip, short, unis = parsed
            seen[node_ip] = (short, unis)

    sock.close()
    if not seen:
        print("  NO Art-Net nodes replied.\n"
              "  → Nothing on the LAN is receiving Art-Net. Either QLC+ isn't set\n"
              "    to RECEIVE (Inputs/Outputs → add an Art-Net INPUT universe +\n"
              "    enable pass-through to your DMX output), or there's no hardware\n"
              "    node. That's why the movers don't respond to us.")
        return
    print("  Found:")
    for nip, (name, unis) in seen.items():
        print(f"    {nip:<16} {name!r}  output universes: {unis}")
    print("  NOTE: WLED replies here too (it speaks Art-Net) — that's not the\n"
          "  movers. Look for a DMX node / interface. If the only replies are\n"
          "  WLED-type devices, your moving heads are NOT on a pollable Art-Net\n"
          "  node — QLC+ is driving them (USB-DMX), so we must feed QLC+.")


def build_frame(heads, raw=None):
    """One 512-byte universe buffer: all heads beam-on, or a single raw channel."""
    buf = bytearray(512)
    if raw is not None:
        ch, val = raw
        if 1 <= ch <= 512:
            buf[ch - 1] = max(0, min(255, val))
        return buf
    pan = 0.5 + 0.45 * math.sin(time.perf_counter() * 0.5)   # slow sweep
    for h in heads:
        h.reset_defaults()
        h.set_dimmer(1.0)
        h.set_strobe(0.0)
        h.set_color(0)          # white/open slot
        h.set_gobo("open")
        h.set_pan(pan)
        h.set_tilt(0.5)
        h.blit({h.universe: buf})   # addresses only; universe overridden on send
    return buf


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    ap.add_argument("--ip", default=cfg.ARTNET_IP)
    ap.add_argument("--universe", type=int, default=None,
                    help="force this Art-Net universe (default: from patch)")
    ap.add_argument("--scan", action="store_true", help="cycle universes 0..3")
    ap.add_argument("--broadcast", action="store_true")
    ap.add_argument("--poll", action="store_true", help="discover Art-Net nodes")
    ap.add_argument("--raw", nargs=2, type=int, metavar=("CH", "VAL"))
    args = ap.parse_args()

    if args.poll:
        poll(args.ip)
        return 0

    heads = load_moving_heads()
    if not heads:
        print("No heads patched.")
        return 1
    patch_uni = heads[0].universe
    ip = _directed_broadcast(args.ip) if args.broadcast else args.ip
    link = ArtNetLink(ip, cfg.ARTNET_PORT)

    print(f"Art-Net test → {ip}:{cfg.ARTNET_PORT} | {len(heads)} heads at "
          f"ch {[h.addr for h in heads]}")
    print(_CHECKLIST)

    raw = tuple(args.raw) if args.raw else None
    period = 1.0 / max(1, cfg.DMX_FPS)
    try:
        if args.scan:
            for uni in range(0, 16):        # cover Art-Net universes 0..15
                print(f"\n>>> Trying Art-Net UNIVERSE {uni} for 3 s — do the "
                      f"movers move?  (Ctrl-C to stop)")
                t0 = time.perf_counter()
                while time.perf_counter() - t0 < 3.0:
                    link.send(uni, bytes(build_frame(heads, raw)))
                    time.sleep(period)
            print("\nScan done. Put the universe that moved them into the "
                  "config patch (the `universe` field of each DMX_MOVING_HEADS row).")
        else:
            uni = args.universe if args.universe is not None else patch_uni
            print(f">>> Holding Art-Net universe {uni} (Ctrl-C to stop). "
                  f"{'RAW ch %d=%d' % raw if raw else 'beam on + pan sweep'}")
            while True:
                link.send(uni, bytes(build_frame(heads, raw)))
                time.sleep(period)
    except KeyboardInterrupt:
        pass
    finally:
        for uni in (0, 1, 2, 3):     # blackout everything we might have lit
            link.send(uni, bytes(512))
        link.close()
        print("\nblackout sent, exiting.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
