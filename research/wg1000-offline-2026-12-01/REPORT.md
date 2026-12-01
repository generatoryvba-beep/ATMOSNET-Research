<!-- SPDX-License-Identifier: CC-BY-4.0 -->
<!-- Copyright (c) 2026 IronAI Studio -->

# ATMOSNET transport and offline gateway experiments

This report covers the public portion of the 1 December 2026 work. The model tests framing, cache convergence and write verification without a physical controller.

## Evidence from the published examples

**Edited bus examples.** The [public fixture set](../../captures/README.md) contains an RTC broadcast, a display page and a WG-addressed C0 poll. Both CRCs can be verified on each example. In the WG example, `0B0001` is the logical destination, `C0 00` is the application prefix, and the next four bytes are the anonymized controller identifier. A separate length-prefixed `03 0B` block supplies a clock report. The edited examples preserve these structures and use replacement field values. [Transport specification](../../protocol/transport.md)

**Earlier firmware analysis.** The [published WG polling notes](../wg1000.md#slot-and-exchange-in-ac16d-2x) describe selection by slot, sequence and response prefix. A shared response prefix provides insufficient evidence for assigning a physical transmitter. Match a reply against its outstanding request before inferring a peer role. Chronology from a buffered byte stream cannot determine electrical turnaround.

## Offline models

**Synthetic experiment.** The gateway processes addressed polls, rejects malformed length-prefixed blocks before altering state, and stages a complete week from seven days. It can reuse a snapshot of complete weeks and name pages after an interruption. A missing-data fixture compares a 23-word list, exchanges 105 constructed day blocks and eight name pages, then converges to the same aggregate on both sides. A separate check shows why matching a default CRC cannot demonstrate that a record was actually received. The test scheduler and reply identifiers are deliberately synthetic. This experiment establishes model behavior and regression criteria for an eventual public bench reproduction. [Synthetic profile](PROFILE.md)

**Algorithm.** `schedule_crc.py` uses MSB-first CRC-32 word updates with polynomial `0x04C11DB7` and initial register `0xFFFFFFFF`. For a schedule slot the fixture encodes start and end as one word and temperature and presence as another. For a name page it feeds a prefix word, followed by little-endian record words padded with `FF`. A separate byte-oriented oracle verifies the recurrence. The offline result covers that canonical encoding.

**Synthetic experiment.** The write verifier separates a correlated receipt from matching fresh readback and matching readback after a controller restart. It tracks stale samples, missing responses, explicit rejection, link loss and lost changes. A sample derived from the gateway cache or reported active temperature cannot be used as evidence of the configured base value. The module has no command to generate or transmit a device write. [Transaction model](transaction.py)

**Synthetic instruction execution.** The in-memory Thumb-2 interpreter runs a hand-constructed arithmetic routine and fails on unmapped accesses. The public tests execute no manufacturer image. This gives a reproducible way to verify the interpreter's calling and memory conventions.

## Hardware validation

The published fixtures do not certify the physical WG identification response, C0 reply contents, private capture statistics, transfer on a real cold gateway, or any device's flash behavior. Those topics require shareable evidence before making hardware claims here. Useful acceptance criteria are a synchronized A/B and direction trace, complete records at the start and end of an import, and independent readback before and after a reversible bench edit and controller restart.

This contribution builds on earlier collaborative research with Marek Pilch. It contains original analysis, code and synthetic fixtures. Manufacturer firmware and third-party materials remain under their respective rights holders.
