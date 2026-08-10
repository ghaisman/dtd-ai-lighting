"""
dmx.artnet — minimal Art-Net (ArtDMX) output over UDP.

Art-Net carries DMX512 universes over the LAN. Each ArtDMX packet is an 18-byte
header + up to 512 channel bytes, unicast to the node's IP on port 6454. No
external deps — just struct + a UDP socket.

We send one packet per patched universe per frame (~40 fps). Nodes expect
continuous refresh, so DMXShow re-sends every frame even when unchanged.
"""
from __future__ import annotations

import socket
import struct

_ARTNET_ID = b"Art-Net\x00"
_OP_DMX = 0x5000          # OpOutput / ArtDMX
_PROTO_VER = 14


def build_artdmx(sequence: int, universe: int, data: bytes) -> bytes:
    """
    One ArtDMX packet.

    universe is the 15-bit Port-Address: low byte = SubUni, high 7 bits = Net.
    data must be the DMX channel bytes (padded to an even length; we use 512).
    """
    net = (universe >> 8) & 0x7F
    subuni = universe & 0xFF
    length = len(data)
    return b"".join((
        _ARTNET_ID,
        struct.pack("<H", _OP_DMX),      # opcode — little-endian per spec
        struct.pack(">H", _PROTO_VER),   # protocol version — big-endian
        bytes((sequence & 0xFF, 0)),     # sequence, physical
        bytes((subuni, net)),            # SubUni, Net
        struct.pack(">H", length),       # data length — big-endian
        data,
    ))


class ArtNetLink:
    """UDP sender for ArtDMX packets. One socket, a rolling sequence counter."""

    def __init__(self, ip: str, port: int = 6454) -> None:
        self.target = (ip, port)
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        # Allow broadcast in case the node/IP is a broadcast address.
        try:
            self._sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        except OSError:
            pass
        self._seq = 0

    def send(self, universe: int, data: bytes) -> None:
        self._seq = (self._seq % 255) + 1      # 1..255 (0 = sequence disabled)
        pkt = build_artdmx(self._seq, universe, data)
        try:
            self._sock.sendto(pkt, self.target)
        except OSError:
            pass       # node unreachable — keep running, DMXShow logs reachability

    def close(self) -> None:
        try:
            self._sock.close()
        except OSError:
            pass
