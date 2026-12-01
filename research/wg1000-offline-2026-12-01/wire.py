# SPDX-License-Identifier: MIT
# Copyright (c) 2026 IronAI Studio

"""Use the repository's published transport codec and build lab fixtures."""

from binascii import crc_hqx
from pathlib import Path
import sys

_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_ROOT / "protocol"))
from decode import SYNC, decode_frame, header_crc


def build_frame(sequence, kind, address, payload):
    if not 0 <= sequence <= 15 or kind not in (1, 2):
        raise ValueError("invalid sequence or transport type")
    if not 0 <= address <= 0xFFFFFF or not 1 <= len(payload) <= 256:
        raise ValueError("invalid address or payload length")
    header = bytes([(sequence << 4) | kind]) + address.to_bytes(3, "big") + bytes([len(payload) - 1])
    return SYNC + header + bytes([header_crc(header)]) + payload + crc_hqx(payload, 0).to_bytes(2, "big")


def build_reply(sequence, address, payload):
    return build_frame(sequence, 2, address, payload)


def wg_telemetry(block):
    """Decode a synthetic record with two LE16 temperatures and source status."""
    if len(block) != 8 or block[:2] != bytes([0x72, 8]) or not 1 <= block[2] <= 5:
        return None
    return dict(comfort_raw=int.from_bytes(block[3:5], "little"),
                reduced_raw=int.from_bytes(block[5:7], "little"),
                status=block[7])
