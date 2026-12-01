<p align="center">
  <a href="https://ironai.studio"><img src="assets/iron-ai-studio.svg" width="300" alt="IronAI Studio"></a>
</p>

<h1 align="center">ATMOSNET-Research</h1>

<p align="center"><strong>Independent protocol research</strong><br>
ATMOS ACD04 · ATMOSNET · RS485</p>

<p align="center">
  <a href="README.pl.md">Polski</a> ·
  <a href="https://ironai.studio/atmos-wifi/">ATMOS-WiFi on ironai.studio</a>
</p>

Independent research into the ATMOSNET RS485 protocol and the ATMOS ACD04 heating controller. IronAI Studio authored this research and holds the rights to the original code, documentation, and curated examples. The project is independent of ATMOS. The tools provided here are unofficial and are not endorsed by ATMOS.

## Research highlights

| Result | Evidence |
| --- | --- |
| **53 complete frames** | Both CRCs validated across two historical passive captures using 57600 bit/s, 8E1. |
| **608 display records** | Decoded from the display stream addressed to `000010`. |
| **12 temperature channels** | Identified from captured records and firmware label tables. |
| **4 firmware versions** | Compared AC16D 1.051, 1.061, 2.00, and 2.06.01 (2.06-SP5). |

The notes distinguish [passive observations and historical tests](docs/evidence.md), [findings from firmware](research/firmware.md), and [open questions](research/open-questions.md). They cover [framing, addressing and CRC](protocol/transport.md), [clock and temperature telemetry](protocol/telemetry.md), and [WG1000 polling](research/wg1000.md).

## Offline gateway research — 1 December 2026

The [new public research package](research/wg1000-offline-2026-12-01/README.md) includes a Python gateway state model, schedule and name-page CRC algorithms, write-verification logic and an in-memory Thumb-2 interpreter.

- Synthetic synchronization of a 23-word CRC list, covering 15 weeks (105 day blocks) and eight name pages.
- Write verification that separates receipt, fresh readback and persistence after a restart.
- Reproducible tests using published anonymized examples and synthetic vectors; 12 offline tests passed at publication.

These experiments do not establish hardware compatibility or the flash behavior of a physical controller. The model uses a deliberately synthetic application profile and has no device transport. No private captures or manufacturer firmware are included. Marek Pilch contributed to the earlier collaborative research.

[Research report](research/wg1000-offline-2026-12-01/REPORT.md) · [Synthetic profile](research/wg1000-offline-2026-12-01/PROFILE.md)

## Run the decoder

Use Python 3 from the repository root. No external Python packages are required.

```sh
python protocol/decode.py captures/examples.jsonl
```

The decoder emits one JSON object per frame. The first line decodes an anonymized clock broadcast. Its example time is 12:00:00, or 43,200 seconds after midnight.

```json
{"sequence": 1, "kind": 1, "address": "000000", "payload_length": 13, "rtc": {"date": "2016-01-02", "weekday": 6, "seconds": 43200, "reference": "000000"}}
```

The next line identifies boiler-water channel `WF` with an example value of `42.5` °C. To decode a USB log, pass `--usb` before its file path. See the [sample provenance](captures/README.md) and [USB log format](firmware/README.md).

## Passive receiver

The [firmware](firmware/README.md) for Waveshare ESP32-S3-RS485-CAN 32154 was compiled locally. **The receive-only hardware configuration has yet to be bench-tested.** The [wiring guide](hardware/README.md) specifies a separate RS485 receiver with no line driver and requires the board's built-in RS485 terminals to stay disconnected. [Module photos in the Waveshare documentation](https://docs.waveshare.com/ESP32-S3-RS485-CAN) · [Publication audit](docs/audit.md)

## Licensing

© 2026 IronAI Studio. Original code is licensed under [MIT](LICENSE-MIT.txt). Original documentation and curated examples are licensed under [CC BY 4.0](LICENSE-CC-BY-4.0.txt). [File-by-file scope and attribution](LICENSING.md)
