# SPDX-License-Identifier: MIT
# Copyright (c) 2026 IronAI Studio

"""Summarize approved JSONL fixtures without emitting payloads or addresses."""

import argparse
from collections import Counter
import json
from pathlib import Path

from wire import decode_frame


def inventory(lines):
    counts = Counter()
    for line in lines:
        if not line.strip():
            continue
        frame = decode_frame(bytes.fromhex(json.loads(line)["frame_hex"]))
        counts[(frame.kind, len(frame.payload))] += 1
    return [{"type": kind, "payload_bytes": size, "count": count}
            for (kind, size), count in sorted(counts.items())]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixture", type=Path)
    with parser.parse_args().fixture.open(encoding="utf-8") as source:
        print(json.dumps(inventory(source), indent=2))
