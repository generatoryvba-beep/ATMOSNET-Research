# ATMOSNET RAW Recorder v1.7

[Polska wersja](README.pl.md)

A passive command-line recorder for the ATMOSNET RS485 byte stream. Requires Python 3.9 or later.

## Connect

- **RAW TCP.** Set the serial converter to transparent TCP server mode with **57600 bit/s, 8E1** and disable converter-added headers and heartbeats. Use `python atmos_recorder.py --port socket://GATEWAY_HOST:PORT` with the converter address and port. The recorder opens a TCP connection and receives application bytes. It does not configure the converter. Check that the converter accepts an additional client without dropping an existing one.
- **USB–RS485.** Install pySerial with `python -m pip install pyserial`, list ports with `python atmos_recorder.py --list`, then run `python atmos_recorder.py --port COM3` on Windows or use `/dev/ttyUSB0` on Linux. Use an isolated receive-only tap or an adapter with its transmitter disabled in hardware. With the installation powered down, attach a short parallel A/B branch with no extra termination or bias. Follow the adapter documentation for the signal reference and leave the supply terminal disconnected. The program opens the serial port at **57600 bit/s, 8E1**, with flow control, RTS and DTR disabled.

## Record

Enter or the current operation number marks the next phase. The **45 supplied operations** appear in their original order. Use `/menu` to show the list, `/skip REASON` to skip, `/add DESCRIPTION` to append an operation to this session, and `/stop` to finish. Other text becomes a note. The listed times are suggested observation periods. For a setting change, mark before the change, before restoring the original value, and after confirming it. These are operator actions in the existing WG1000 or ARU interface. The recorder only logs markers. Skip any step that cannot be carried out safely.

Each session saves `rs485.bin` (unchanged bytes) and `events.jsonl` (hex chunks, byte offsets, UTC, monotonic elapsed nanoseconds and markers) under `nagrania/` by default. Override with `--out`. Timestamps apply to host receive chunks. USB and TCP buffering can shift them relative to wire time. The tool does not detect sender direction, validate CRC or capture WebSocket. A disconnected TCP stream requires a new recording. Session logs can contain installation data and operator notes. Review them before sharing.

Run the offline checks with `python -m unittest -v` in this directory. The checks use a local TCP loopback and a simulated USB serial adapter.
