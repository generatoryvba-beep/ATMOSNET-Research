# SPDX-License-Identifier: MIT
# Copyright (c) 2026 IronAI Studio

"""Synthetic WG1000-style protocol model. No device transport."""

from dataclasses import dataclass, field

from wire import build_reply, decode_frame, wg_telemetry
from schedule_crc import aggregate_crc, decode_day, name_page_crc, week_crc

WG = 0x0B0001
IDENTIFY = b"\x08\x0b\x01"
LAB_CONFIG = 0x70
LAB_TELEMETRY = 0x72
LAB_ID_REPLY = 0xFF0800
LAB_C0_REPLY = 0xFFC000
DESCRIPTION = b"ATMOSNET LAB"
WEEK_RECORDS = 15
PAGE_RECORDS = (5,) * 7 + (4,)
EMPTY_WEEK = ((None,) * 5,) * 7
EMPTY_WEEK_CRC = week_crc(EMPTY_WEEK)


def blocks(payload):
    offset = 6
    while offset < len(payload):
        if offset + 2 > len(payload):
            raise ValueError("short C0 block header")
        length = payload[offset + 1]
        if length < 2 or offset + length > len(payload):
            raise ValueError("invalid C0 block length")
        yield payload[offset:offset + length]
        offset += length


def parse_poll(payload):
    updates = []
    for block in blocks(payload):
        if block[:3] == bytes([LAB_CONFIG, 7, 0]):
            updates.append(("aggregate", int.from_bytes(block[3:], "little")))
        elif block[0] == LAB_CONFIG and block[2:3] == b"\x03":
            value = decode_day(block)
            if value["zone"] < 5 and value["program"] < 3:
                index = value["zone"] * 3 + value["program"]
                updates.append(("day", (index, value["day"], tuple(
                    tuple(item) if item is not None else None for item in value["intervals"]))))
        elif block[0] == LAB_CONFIG and block[2:3] == b"\x04":
            if len(block) < 6 or block[3] >= len(PAGE_RECORDS):
                raise ValueError("invalid OwnText page index")
            page = block[3]
            page_data = block[6:]
            if len(page_data) != 18 * PAGE_RECORDS[page]:
                raise ValueError("OwnText page length does not match the synthetic profile")
            if any(page_data[i] > 17 for i in range(0, len(page_data), 18)):
                raise ValueError("invalid OwnText record length")
            updates.append(("page", (page, int.from_bytes(block[4:6], "little"), page_data)))
        elif block[0] == LAB_TELEMETRY:
            data = wg_telemetry(block)
            if data is not None:
                updates.append(("telemetry", (block[2], data)))
        elif block[:2] == b"\x03\x0b":
            updates.append(("clock", block[2:]))
    return updates


@dataclass(frozen=True)
class Configuration:
    """Persistable data. Each entry is a complete week or one received page."""

    weeks: tuple = (None,) * WEEK_RECORDS
    pages: tuple = (None,) * len(PAGE_RECORDS)


@dataclass(frozen=True)
class Response:
    frame: bytes
    family: str
    words: tuple = ()
    controller_digest: int | None = None
    local_digest: int | None = None


@dataclass
class Gateway:
    configuration: Configuration = field(default_factory=Configuration)
    description: bytes = DESCRIPTION
    pending_days: dict = field(default_factory=dict, init=False)
    telemetry: dict = field(default_factory=dict, init=False)
    clock: bytes | None = field(default=None, init=False)
    controller_id: int | None = field(default=None, init=False)
    last_aggregate: int | None = field(default=None, init=False)
    last_ack_request: bytes | None = field(default=None, init=False)

    def __post_init__(self):
        if not (1 <= len(self.description) <= 22 and self.description.isascii()):
            raise ValueError("the identification text must contain 1..22 ASCII bytes")
        self.weeks = list(self.configuration.weeks)
        self.pages = list(self.configuration.pages)
        self.week_checksums = [week_crc(week) if week is not None else EMPTY_WEEK_CRC for week in self.weeks]
        self.page_checksums = [
            name_page_crc(*(value or (0, bytes(18 * records))))
            for value, records in zip(self.pages, PAGE_RECORDS)
        ]

    def snapshot(self):
        return Configuration(tuple(self.weeks), tuple(self.pages))

    def reset_link(self):
        """Discard incomplete and volatile data on an externally marked interruption."""
        self.pending_days.clear()
        self.telemetry.clear()
        self.clock = self.controller_id = self.last_aggregate = None
        self.last_ack_request = None

    def setpoint_readback(self):
        """Return synthetic samples with source status and circuit index."""
        return {sub: fields.copy() for sub, fields in self.telemetry.items()}

    def accept_day(self, index, day, intervals):
        pending = self.pending_days.setdefault(index, {})
        pending[day] = intervals
        if len(pending) == 7:
            week = tuple(pending[day] for day in range(7))
            self.weeks[index] = week
            self.week_checksums[index] = week_crc(week)
            del self.pending_days[index]

    def apply_updates(self, updates):
        aggregate_seen = False
        for kind, value in updates:
            if kind == "day":
                self.accept_day(*value)
            elif kind == "page":
                page, prefix, data = value
                self.pages[page] = (prefix, data)
                self.page_checksums[page] = name_page_crc(prefix, data)
            elif kind == "aggregate":
                self.last_aggregate = value
                aggregate_seen = True
            elif kind == "telemetry":
                subindex, values = value
                self.telemetry[subindex] = values
            elif kind == "clock":
                self.clock = value
        return aggregate_seen

    def receive(self, raw):
        """Return at most one response for one CRC-valid addressed query."""
        try:
            frame = decode_frame(raw)
        except ValueError:
            return None
        if frame.kind != 1 or frame.address != WG:
            return None
        sequence, data = frame.sequence, frame.payload
        if data == IDENTIFY:
            body = bytes([1]) + self.description.ljust(22, b"\0")
            return Response(build_reply(sequence, LAB_ID_REPLY, body), "identify")
        if len(data) < 6 or not data.startswith(b"\xc0\0"):
            return None
        try:
            updates = parse_poll(data)
        except ValueError:
            return None
        # An immediate repeat of a successfully accepted write-free poll must
        # not re-stage a day that just completed its week.
        if raw == self.last_ack_request:
            return Response(build_reply(sequence, LAB_C0_REPLY, b"\0"), "ack")
        self.last_ack_request = None
        self.controller_id = int.from_bytes(data[2:6], "little")
        if self.apply_updates(updates):
            words = tuple(self.week_checksums + self.page_checksums)
            body = bytes([0, LAB_CONFIG, 95, 2]) + b"".join(word.to_bytes(4, "little") for word in words)
            return Response(build_reply(sequence, LAB_C0_REPLY, body), "crc_list", words,
                            self.last_aggregate, aggregate_crc(words))
        self.last_ack_request = raw
        return Response(build_reply(sequence, LAB_C0_REPLY, b"\0"), "ack")
