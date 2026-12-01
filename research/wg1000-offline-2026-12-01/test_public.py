# SPDX-License-Identifier: MIT
# Copyright (c) 2026 IronAI Studio

from pathlib import Path
from struct import pack
import unittest

from gateway import (
    DESCRIPTION, IDENTIFY, LAB_CONFIG, LAB_C0_REPLY, LAB_ID_REPLY, LAB_TELEMETRY,
    PAGE_RECORDS, WG, Gateway,
)
from inspect_vectors import inventory
from schedule_crc import aggregate_crc, name_page_crc, week_crc
from thumb import BASE, RAM, Thumb2
from transaction import Sample, Source, State, Target, WriteTransaction, valid_pair
from wire import build_frame, decode_frame, header_crc


FIXTURES = Path(__file__).resolve().parents[2] / "captures" / "examples.jsonl"
PREFIX = bytes([0xC0, 0, 1, 0, 0, 0])


def poll(*blocks, sequence=1):
    return build_frame(sequence, 1, WG, PREFIX + b"".join(blocks))


def day(zone, program, weekday, slot=None):
    data = (b"\xFF\xFF" if slot is None else pack("<3H", *slot)) + b"\xFF\xFF" * 4
    return bytes([LAB_CONFIG, 5 + len(data), 3, zone, weekday << 4 | program]) + data


def page(index, records):
    return bytes([LAB_CONFIG, 6 + len(records), 4, index, 7, 0]) + records


def byte_oracle(data):
    value = 0xFFFFFFFF
    for byte in data:
        for bit in range(7, -1, -1):
            carry = ((value >> 31) ^ (byte >> bit)) & 1
            value = (value << 1) & 0xFFFFFFFF
            if carry:
                value ^= 0x04C11DB7
    return value


class TransportTests(unittest.TestCase):
    def test_published_vectors(self):
        counts = inventory(FIXTURES.read_text(encoding="utf-8").splitlines())
        self.assertEqual(sum(row["count"] for row in counts), 3)
        self.assertTrue(all(row["type"] == 1 for row in counts))

    def test_corruption_and_bounds(self):
        self.assertEqual(header_crc(b"123456789"), 0x20)
        frame = poll()
        for offset in (7, len(frame) - 1):
            bad = bytearray(frame)
            bad[offset] ^= 1
            with self.assertRaises(ValueError):
                decode_frame(bad)
        for sequence, size in ((16, 1), (0, 0), (0, 257)):
            with self.assertRaises(ValueError):
                build_frame(sequence, 1, WG, bytes(size))


class GatewayTests(unittest.TestCase):
    def test_synthetic_identify_and_cyclic_reply(self):
        gateway = Gateway()
        query = build_frame(12, 1, WG, IDENTIFY)
        reply = decode_frame(gateway.receive(query).frame)
        self.assertEqual((reply.kind, reply.sequence, reply.address), (2, 12, LAB_ID_REPLY))
        self.assertEqual(reply.payload, bytes([1]) + DESCRIPTION.ljust(22, b"\0"))
        for seq in range(1, 16):
            reply = decode_frame(gateway.receive(poll(sequence=seq)).frame)
            self.assertEqual((reply.address, reply.sequence, reply.payload), (LAB_C0_REPLY, seq, b"\0"))
        self.assertIsNone(gateway.receive(build_frame(1, 1, 0x030001, PREFIX)))

    def test_atomic_validation_and_link_gap(self):
        gateway = Gateway()
        self.assertIsNone(gateway.receive(poll(day(0, 0, 0), bytes([LAB_CONFIG]))))
        self.assertEqual(gateway.pending_days, {})
        for i in range(6):
            gateway.receive(poll(day(0, 0, i)))
        self.assertIsNone(gateway.snapshot().weeks[0])
        gateway.reset_link()
        gateway.receive(poll(day(0, 0, 6)))
        self.assertIsNone(gateway.snapshot().weeks[0])
        for i in range(6):
            gateway.receive(poll(day(0, 0, i)))
        duplicate = poll(day(0, 0, 5))
        gateway.receive(duplicate)
        self.assertEqual(gateway.pending_days, {})
        self.assertIsNotNone(gateway.snapshot().weeks[0])

    def test_complete_synthetic_import_and_resume(self):
        # An independent sender constructs all schedule and name fixture blocks.
        gateway = Gateway()
        request = bytes([LAB_CONFIG, 7, 0]) + bytes(4)
        old = gateway.receive(poll(request)).words
        weeks = []
        for i in range(15):
            slot = (120, 480, 0x1500 + i)
            weeks.append(((slot, None, None, None, None),) * 7)
            for d in range(7):
                gateway.receive(poll(day(i // 3, i % 3, d, slot)))
        pages = []
        for i, count in enumerate(PAGE_RECORDS):
            records = (b"\x01" + bytes([ord("A") + i]) + bytes(16)) * count
            pages.append((7, records))
            gateway.receive(poll(page(i, records)))
        words = tuple(week_crc(w) for w in weeks) + tuple(name_page_crc(*p) for p in pages)
        self.assertNotEqual(old, words)
        self.assertEqual(gateway.snapshot().weeks, tuple(weeks))
        self.assertEqual(gateway.snapshot().pages, tuple(pages))
        aggregate = aggregate_crc(words)
        check = Gateway(configuration=gateway.snapshot()).receive(poll(request[:3] + pack("<I", aggregate)))
        self.assertEqual(check.words, words)
        self.assertEqual(check.local_digest, check.controller_digest)
        self.assertEqual(len(decode_frame(check.frame).payload), 96)

    def test_synthetic_source_status_is_preserved(self):
        gateway = Gateway()
        gateway.receive(poll(bytes([LAB_TELEMETRY, 8, 5]) + pack("<HHB", 0x1250, 0x1200, 3)))
        self.assertEqual(gateway.setpoint_readback()[5],
                         {"comfort_raw": 0x1250, "reduced_raw": 0x1200, "status": 3})
        gateway.reset_link()
        self.assertEqual(gateway.setpoint_readback(), {})

    def test_matching_default_crc_is_not_a_received_record(self):
        gateway = Gateway()
        before = gateway.receive(poll(bytes([LAB_CONFIG, 7, 0]) + bytes(4))).words
        for weekday in range(7):
            gateway.receive(poll(day(0, 0, weekday)))
        after = gateway.receive(poll(bytes([LAB_CONFIG, 7, 0]) + bytes(4))).words
        self.assertEqual(before, after)
        self.assertIsNotNone(gateway.snapshot().weeks[0])
        self.assertIsNone(gateway.snapshot().weeks[1])


class CrcTests(unittest.TestCase):
    def test_word_order_and_padding_against_byte_oracle(self):
        slot = (120, 480, 0x1570)
        week = ((slot, None, None, None, None),) * 7
        words = (120 | 480 << 16, 0x11570) + (0xFFFFFFFF, 0xFFFF) * 4
        self.assertEqual(week_crc(week), byte_oracle(b"".join(pack(">I", x) for x in words) * 7))
        records = bytes(range(18))
        padded = records + b"\xFF\xFF"
        data = pack(">I", 7) + b"".join(padded[i:i + 4][::-1] for i in range(0, 20, 4))
        self.assertEqual(name_page_crc(7, records), byte_oracle(data))
        self.assertEqual(aggregate_crc(tuple(range(23))), byte_oracle(pack(">23I", *range(23))))


class ThumbTests(unittest.TestCase):
    def test_arithmetic_and_return(self):
        # movs r0, #3; adds r0, #4; bx lr
        core = Thumb2(bytes.fromhex("032004307047"))
        core.run(BASE)
        self.assertEqual(core.r[0], 7)
        with self.assertRaises(ValueError):
            core.read(RAM - 1, 1)


class TransactionTests(unittest.TestCase):
    def setUp(self):
        self.target = Target(1, "temperature", 0)
        self.old = (0x14A0, 0x1400)
        self.new = (0x14E0, 0x1400)
        self.tx = WriteTransaction(self.target, self.new, 0, 0, 10, lambda v: valid_pair(v, 8, 28))
        self.tx.observe(self.sample(self.old, 1), 1)
        self.assertTrue(self.tx.sent(3, 2))

    def sample(self, value, at, boot=0, source=Source.CONTROLLER_BASE):
        return Sample(self.target, boot, at, value, source)

    def test_receipt_requires_fresh_readback_and_restart(self):
        self.assertEqual(self.tx.receipt(self.target, 0, 3, 3), State.WAIT_READBACK)
        self.assertEqual(self.tx.observe(self.sample(self.new, 1), 4), State.WAIT_READBACK)
        self.assertEqual(self.tx.observe(self.sample(self.new, 5, source=Source.GATEWAY_CACHE), 5),
                         State.WAIT_READBACK)
        self.assertEqual(self.tx.observe(self.sample(self.new, 6), 6), State.APPLIED)
        self.tx.controller_restarted(1, 7)
        self.assertEqual(self.tx.observe(self.sample(self.new, 8, boot=1), 8), State.DURABLE)

    def test_timeout_without_automatic_resend(self):
        self.assertEqual(self.tx.advance(12), State.TIMEOUT)
        self.assertFalse(self.tx.sent(3, 13))

    def test_restart_can_lose_applied_value(self):
        self.tx.observe(self.sample(self.new, 3), 3)
        self.tx.controller_restarted(1, 4)
        self.assertEqual(self.tx.observe(self.sample(self.old, 5, boot=1), 5), State.NOT_RETAINED)
