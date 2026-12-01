<!-- SPDX-License-Identifier: CC-BY-4.0 -->
<!-- Copyright (c) 2026 IronAI Studio -->

# Synthetic reference profile

The fixtures use the repository's published transport codec. Type 1 and type 2 examples carry the usual header and payload CRCs. The model processes frames in memory. It has no UART, socket or hardware integration.

| Fixture | Meaning |
|---|---|
| Type 1 to `0B0001`, prefix `C0 00` | Controller poll using the public transport and block layout. |
| `FF0800` with `ATMOSNET LAB` | Synthetic identification response address and text. |
| `FFC000` with payload `00` | Synthetic receipt for a cyclic poll. |
| Lab tag `70`, subtype `00` | Request the fixture's aggregate CRC. The model returns 23 LE32 words. |
| Lab tag `70`, subtypes `03` and `04` | Stage a day or accept one complete name page. The lab chooses 15 weeks and eight pages. |
| Lab tag `72` | Synthetic zone number, two LE16 reported values and status. |

Use `Gateway.receive()` with bytes constructed by `wire.build_frame()`. `Gateway.snapshot()` returns only completed records. `Gateway.reset_link()` discards partial weeks and volatile fields. The model's reported values have fixture source status and carry no persistence guarantee.

Start with `test_public.py` for framing, state convergence, malformed blocks, the Thumb interpreter and transaction outcomes. No firmware or private recording is needed.
