#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 IronAI Studio
"""Validate and decode ATMOSNET captures locally using only the standard library."""

import argparse
import binascii
from dataclasses import dataclass
from datetime import date, timedelta
import json
from pathlib import Path
import re
import struct
import sys

SYNC = b"\xee\xbb"
DISPLAY_PREFIX = b"\x08\x05\x06\x10"
RECORD_HEADER = struct.Struct("<BBBHHHB")
TEMPERATURE = re.compile(r"\s*([+-]?\d+(?:[,.]\d+)?)\s*(?:°C)?\s*")
CHANNELS = dict(zip(range(0x0627, 0x0633), (
    "AF", "WF", "SF", "VF1", "VF2", "AGF", "PF", "VI1", "VI2", "VI3", "VI4", "VI5",
)))
ROM_CHANNELS = {
    **{0x080E + i: "EFW" + suffix for i, suffix in enumerate("abcdefg")},
    **{0x07EE + i: "ARU" + suffix for i, suffix in enumerate("abcde")},
}
TARGET_PAIRS = {
    (0x08, 0x04FE, "WF"), (0x0B, 0x0547, "SF"),
    (0x0C, 0x0529, "VF1"), (0x0D, 0x052A, "VF2"),
}


@dataclass(frozen=True)
class Frame:
    sequence: int
    kind: int
    address: int
    payload: bytes


def header_crc(data):
    crc = 0xFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = ((crc << 1) ^ (0x2F if crc & 0x80 else 0)) & 0xFF
    return crc


def frame_size(header):
    if len(header) < 8 or header[:2] != SYNC or header_crc(header[2:7]) != header[7]:
        raise ValueError("invalid frame marker or header CRC")
    kind = header[2] & 0x0F
    if kind in (1, 2):
        return 11 + header[6]
    if kind in (4, 15):
        return 8
    raise ValueError(f"unsupported frame type {kind:X}")


def decode_frame(raw):
    if len(raw) != frame_size(raw):
        raise ValueError("invalid frame length")
    payload = raw[8:-2] if len(raw) > 8 else b""
    if payload and binascii.crc_hqx(payload, 0) != int.from_bytes(raw[-2:], "big"):
        raise ValueError("invalid payload CRC")
    return Frame(raw[2] >> 4, raw[2] & 0x0F, int.from_bytes(raw[3:6], "big"), payload)


def display_records(payload):
    if not payload.startswith(DISPLAY_PREFIX) or len(payload) < 6:
        raise ValueError("invalid display header")
    raw_cursor = int.from_bytes(payload[4:6], "little")
    cursor = raw_cursor & 0x7FFF
    offset = 6 if cursor else 11
    if len(payload) < offset:
        raise ValueError("truncated display page")
    records = []
    while offset < len(payload):
        if len(payload) - offset <= RECORD_HEADER.size:
            raise ValueError("truncated display record")
        style, option, group, first, second, title, size = RECORD_HEADER.unpack_from(payload, offset)
        start = offset + RECORD_HEADER.size
        end = start + size
        if end >= len(payload) or payload[end] != 0:
            raise ValueError("invalid display text length or terminator")
        text = payload[start:end].decode("latin-1").replace("\x60C", "°C")
        record = dict(style=style, option=option, group=group, labels=[first, second, title])
        if "\xff" in text:
            record["text_hex"] = payload[start:end].hex()
        else:
            record["text"] = text
        if group == 9 and 0x0830 <= first <= 0x0832:
            record["buffer_point"] = first - 0x082F
        parts = [TEMPERATURE.fullmatch(part) for part in text.split("/")]
        if "°C" in text and all(parts):
            values = [float(part[1].replace(",", ".")) for part in parts]
            channel = CHANNELS.get(first) or CHANNELS.get(second)
            record["display_values_c"] = values
            if channel:
                record["channel"] = channel
                if len(values) == 1:
                    record["value_c"] = values[0]
                if len(values) == 2 and (group, title, channel) in TARGET_PAIRS:
                    record.update(value_c=values[0], target_c=values[1])
            else:
                candidate = ROM_CHANNELS.get(first) or ROM_CHANNELS.get(second)
                if candidate:
                    record["rom_channel_candidate"] = candidate
        records.append(record)
        offset = end + 1
    return dict(cursor=cursor, last_page=bool(raw_cursor & 0x8000), records=records)


def poll_fields(payload):
    blocks = []
    offset = 6
    while offset < len(payload):
        if offset + 2 > len(payload):
            raise ValueError("truncated C0 block header")
        tag, size = payload[offset:offset + 2]
        if size < 2 or offset + size > len(payload):
            raise ValueError("invalid C0 block length")
        block = dict(tag=tag, size=size)
        if tag == 3 and size == 11:
            flags, hour, minute, second, day, month, year, weekday = struct.unpack_from(
                "<BBBBBBHB", payload, offset + 2
            )
            block.update(flags=flags, time=[hour, minute, second],
                         date=[year, month, day], weekday=weekday)
        blocks.append(block)
        offset += size
    return dict(controller_id=int.from_bytes(payload[2:6], "little"), blocks=blocks)


def describe(frame):
    result = dict(sequence=frame.sequence, kind=frame.kind, address=f"{frame.address:06X}",
                  payload_length=len(frame.payload))
    payload = frame.payload
    if frame.kind != 1:
        return result
    if frame.address == 0 and len(payload) == 13 and payload.startswith(b"\x08\x06\x01"):
        day_index = int.from_bytes(payload[4:6], "big")
        result["rtc"] = dict(date=(date(2016, 1, 1) + timedelta(days=day_index)).isoformat(),
                             weekday=payload[6], seconds=int.from_bytes(payload[7:10], "big"),
                             reference=f"{int.from_bytes(payload[10:13], 'big'):06X}")
    if frame.address == 0x10 and payload.startswith(DISPLAY_PREFIX):
        result["display"] = display_records(payload)
    if frame.address == 0x0B0001 and len(payload) >= 6 and payload.startswith(b"\xc0\x00"):
        result["wg_poll"] = poll_fields(payload)
    return result


def usb_frames(lines):
    pending = bytearray()
    for line in lines:
        line = line.strip()
        if line.startswith(("# gap", "# ATMOSNET")):
            pending.clear()
        if not line or line.startswith("#"):
            continue
        timestamp, _, data = line.partition(" ")
        try:
            time_us = int(timestamp)
            chunk = bytes.fromhex(data)
            if time_us < 0 or not chunk:
                raise ValueError("invalid input chunk")
        except ValueError:
            pending.clear()
            continue
        pending.extend(chunk)
        while pending:
            start = pending.find(SYNC)
            if start < 0:
                pending[:] = b"\xee" if pending[-1] == 0xEE else b""
                break
            del pending[:start]
            if len(pending) < 8:
                break
            try:
                size = frame_size(pending)
                if len(pending) < size:
                    break
                frame = decode_frame(pending[:size])
            except ValueError:
                del pending[0]
                continue
            del pending[:size]
            yield time_us, frame


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--usb", action="store_true", help="decode sniffer USB text")
    parser.add_argument("capture", type=Path)
    args = parser.parse_args()
    errors = 0
    with args.capture.open(encoding="utf-8-sig") as source:
        if args.usb:
            for timestamp, frame in usb_frames(source):
                try:
                    print(json.dumps(dict(time_us=timestamp, **describe(frame))))
                except ValueError as error:
                    print(f"time {timestamp}: {error}", file=sys.stderr)
                    errors += 1
        else:
            for number, line in enumerate(source, 1):
                if not line.strip():
                    continue
                try:
                    record = json.loads(line)
                    raw = record.get("frame_hex") or record.get("full_frame_hex")
                    print(json.dumps(describe(decode_frame(bytes.fromhex(raw)))))
                except (AttributeError, TypeError, ValueError) as error:
                    print(f"line {number}: {error}", file=sys.stderr)
                    errors += 1
    return bool(errors)


if __name__ == "__main__":
    raise SystemExit(main())
