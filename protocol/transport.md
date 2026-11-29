# ATMOSNET transport

**Capture.** The validated bus profile is **57600 bit/s, 8 data bits, even parity, 1 stop bit (8E1)** on the differential RS485 data pair. Each UART character occupies nominally 11 bit times including the start bit, about 191 μs at this rate. USB uses a separate connection. The first capture used a Waveshare ESP32-S3-RS485-CAN Rev 2.2, with ACD04 terminal 28 as A and 29 as B.

## Frame format

| Zero-based byte offset | Meaning |
| --- | --- |
| 0–1 | Synchronization marker `EE BB` |
| 2 | Sequence in upper nibble, transport type in lower nibble |
| 3–5 | Header address, unsigned 24-bit big-endian |
| 6 | For type 1/2, payload length minus one, giving 1–256 bytes |
| 7 | CRC-8 of bytes 2–6 inclusive |
| 8 onward | Type 1/2 payload in application-defined byte order |
| Final two bytes | Type 1/2 CRC-16/XMODEM over the payload, high byte first |

**Capture.** Both complete datasets contain type 1. **Firmware.** Types 1 and 2 use the payload-bearing format. Types 4 and F have header-only paths totaling eight bytes. Byte 6 is still within the CRC-8 coverage. Other types and exhaustive type 4/F semantics remain open. The controller increments its sequence through 1–15 and wraps to 1. Matched responses use the outstanding request sequence.

## Address fields

| Value | Evidence and interpretation |
| --- | --- |
| `000000` | **Capture + firmware.** Broadcast address chosen by the clock constructor. |
| `000010` | **Capture + firmware.** Target of the display-record sender. The physical identity behind this logical destination is unresolved. |
| `0B0001` | **Capture + firmware.** Configured WG1000 slot address. In this path the high byte is class `0B` and the low word is unit `0001`. |
| `FF 08 xx`, `FF C0 xx` | **Firmware.** Prefixes in response paths for device description and cyclic exchange. The selected slot establishes the device class in the cyclic case. The address bytes alone cannot identify a physical sender. |

A separate LE32 controller identifier appears in the application payload of C0 polls. Historical evidence correlates this field with a displayed serial number. Published examples use a placeholder.

## Checksums

| Scope | Width | Polynomial | Init | RefIn/RefOut | XOR out |
| --- | ---: | --- | --- | --- | --- |
| Header bytes `frame[2:7]` | 8 | `0x2F` | `0xFF` | false/false | `0` |
| Payload bytes `frame[8:-2]` | 16 | `0x1021` | `0x0000` | false/false | `0` |

Validate the sync marker and header CRC before trusting length. For each checksum, XOR each byte into the high eight bits and shift left eight times, applying the polynomial when the outgoing high bit is set. For CRC-16/XMODEM, Python's `binascii.crc_hqx(payload, 0)` gives the on-wire value before big-endian serialization. The standard ASCII check string `123456789` yields `0x31C3` for XMODEM. [Offline decoder](decode.py)
