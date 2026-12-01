<!-- SPDX-License-Identifier: CC-BY-4.0 -->
<!-- Copyright (c) 2026 IronAI Studio -->

# ATMOSNET offline research, 1 December 2026

[Report](REPORT.md) · [Synthetic profile](PROFILE.md) · [License scope](../../LICENSING.md)

This directory contains a Python gateway model, word CRC algorithms, a write-verification state machine and a Thumb-2 interpreter. The examples combine the repository's existing [anonymized frames](../../captures/examples.jsonl) with independently constructed test vectors. Marek Pilch contributed to the earlier joint ATMOSNET investigation.

Run from the repository root with Python 3.10 or later:

```sh
python -B -m unittest discover -s research/wg1000-offline-2026-12-01 -v
python -B research/wg1000-offline-2026-12-01/inspect_vectors.py captures/examples.jsonl
```

The tests use only the standard library. The synthetic profile has no device transport. Code in this directory is [MIT](../../LICENSE-MIT.txt). Documentation is [CC BY 4.0](../../LICENSE-CC-BY-4.0.txt).
