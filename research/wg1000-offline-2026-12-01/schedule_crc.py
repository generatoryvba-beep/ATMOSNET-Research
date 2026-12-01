# SPDX-License-Identifier: MIT
# Copyright (c) 2026 IronAI Studio

"""Canonical word encoding and CRC for synthetic schedule and name fixtures."""

CRC32_POLY = 0x04C11DB7
CRC32_INIT = 0xFFFFFFFF


def stm32_crc_word(crc, word):
    crc ^= word
    for _ in range(32):
        crc = ((crc << 1) ^ (CRC32_POLY if crc & 0x80000000 else 0)) & 0xFFFFFFFF
    return crc


def name_page_crc(prefix, records):
    """Feed a LE16 prefix as a word, then LE records padded with FF."""
    data = records + b"\xff" * (-len(records) % 4)
    crc = stm32_crc_word(CRC32_INIT, prefix)
    for offset in range(0, len(data), 4):
        crc = stm32_crc_word(crc, int.from_bytes(data[offset:offset + 4], "little"))
    return crc


def aggregate_crc(words):
    """CRC of the first fifteen weeks followed by the eight OwnText pages."""
    if len(words) != 23:
        raise ValueError("the synthetic profile has 23 CRC words")
    crc = CRC32_INIT
    for word in words:
        crc = stm32_crc_word(crc, word)
    return crc

def decode_day(block):
    if len(block) < 5 or block[:3] != bytes([0x70, len(block), 3]):
        raise ValueError("invalid schedule day header")
    zone = block[3]
    day, program = divmod(block[4], 16)
    if day > 6:
        raise ValueError("invalid schedule day index")
    intervals = []
    offset = 5
    while offset + 2 <= len(block):
        start = int.from_bytes(block[offset:offset + 2], "little")
        if start == 0xFFFF:
            intervals.append(None)
            offset += 2
        elif offset + 6 <= len(block):
            intervals.append([int.from_bytes(block[i:i + 2], "little")
                              for i in range(offset, offset + 6, 2)])
            offset += 6
        else:
            break
    if offset != len(block) or len(intervals) != 5:
        raise ValueError("expected five complete intervals")
    return dict(zone=zone, program=program, day=day, intervals=intervals)


def week_crc(days):
    if len(days) != 7 or any(len(day) != 5 for day in days):
        raise ValueError("expected seven days of five intervals")
    crc = CRC32_INIT
    for day in days:
        for entry in day:
            start, end, value = entry if entry is not None else (65535, 65535, 65535)
            for word in (start | (end << 16), value | (0x10000 if entry is not None else 0)):
                crc = stm32_crc_word(crc, word)
    return crc
