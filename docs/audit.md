# Publication audit

## Scope

The local review covered the ATMOS-WiFi source snapshot, technical notes, offline scripts, recovered-image comparison, historical USB and communication logs, test reports and the adjacent listener sketch. A source Git object database was unavailable in the local copies checked, so commit-by-commit provenance remains unverified. No panel screenshot with established provenance was found.

## Verification

| Check | Result |
| --- | --- |
| Historical transport | Independently verified both CRCs and length for all 53 complete original frames. The public decoder recovered the same 608 display records and 12 channel labels. |
| Published examples | Three capture-derived frames decode with both CRCs. Edited dates, temperature and controller ID match the documented placeholders. Damage to either CRC is rejected. |
| USB stream | Offline replay verifies reassembly across chunks and discarding a partial frame at a gap. Header-only types 4 and F are included in structural checks. |
| Firmware build | Arduino CLI 1.6.0, Arduino-ESP32 3.3.12, ESP32S3 Dev Module, native hardware CDC and 16 MB flash. Compiled locally. The external receive-only front end awaits physical validation. |
| Firmware inspection | UART1 RX maps only to GPIO2, TX ring buffer is zero and the code has no bus send API. The documented separate front end has no bus driver. |
| Data exposure | Manually reviewed the allowlist and sample fields. Scanned published text for private IPv4 addresses, MAC addresses, email addresses, credential patterns, key headers and private local configuration literals. The scan reported no matches. |
| Repository | Independent Git initialization with an empty commit history. The release index contains only allowlisted files. GitHub confirmed the destination was private before the release. The audit involved no OTA or operation on the running controller or ESP32. |

The initial release audit also covers the two license texts, license scope, copyright notices and bilingual README decoder example.

## Publication inventory

| Files | Contents |
| --- | --- |
| `README.md`, `README.pl.md` | Project scope, affiliation and decoder quickstart |
| `LICENSE-MIT.txt`, `LICENSE-CC-BY-4.0.txt`, `LICENSING.md` | License terms, scope and attribution |
| `docs/evidence.md`, `docs/audit.md` | Evidence levels, historical test results, audit and inventory |
| `research/firmware.md`, `research/wg1000.md`, `research/open-questions.md` | Comparative analysis, WG1000 findings and uncertainties |
| `protocol/transport.md`, `protocol/telemetry.md`, `protocol/decode.py` | Framing, checksums, addressing, display records and offline decoder |
| `firmware/README.md`, `firmware/AtmosnetListen/AtmosnetListen.ino` | Receive-only USB listener and build settings |
| `hardware/README.md` | Wiring and physical receive-only requirements |
| `captures/README.md`, `captures/examples.jsonl` | Sample provenance and three sanitized frames |
| `screenshots/README.md` | Status of web panel materials |
| `.gitignore` | Local build, binary and log exclusions |

## Intentionally excluded

- Full or partial working WG1000 emulator implementations, gateway reply builders, active test procedures, OTA images and network provisioning code.
- Firmware and scripts for sending ATMOSNET control commands or changing settings and schedules.
- Manufacturer archives, original and extracted binaries, raw disassembly and decompilation, and image-recovery scripts.
- DomControl, AquaBooster and Smart Keyboard code, along with unrelated panel materials.
- Unedited captures and logs, device serial identifiers, installation values and dates, network details, credentials and private local configuration.
- Original Git history, source metadata containing personal information and temporary build output.
