# Passive sniffer

[AtmosnetListen.ino](AtmosnetListen/AtmosnetListen.ino) uses UART1 at 57600 8E1. GPIO2 receives 3.3 V UART data from the [external receive-only front end](../hardware/README.md). The sketch configures GPIO2 as input and routes it to UART1 RX only. The UART driver has a zero-size TX ring buffer and the sketch contains no bus transmit call or TX pin route. Output goes to native USB CDC. The built-in RS485 terminal must be physically disconnected.

Build with Arduino-ESP32 3.3.12, board **ESP32S3 Dev Module**, **USB CDC On Boot** enabled, **USB Mode** set to **Hardware CDC and JTAG**, and **Flash Size** set to **16MB**. PSRAM is optional for this sketch. Open the serial monitor at 115200 for the USB console. The RS485 rate stays fixed at 57600.

Each data line starts with monotonic receiver time in microseconds, followed by space-separated hex bytes. USB line boundaries correspond to read chunks. A frame may span several lines. A line beginning with `# gap` marks discarded input after a UART error or overflow. A line beginning with `# ATMOSNET` marks initialization. Timestamps describe UART handling on the logger and are unsuitable for exact wire timing.

Save the USB output locally and decode it with `python protocol/decode.py --usb path/to/listener.log` from the repository root. Logs created on a real installation may contain identifying fields. Apply the [publication rules](../captures/README.md) before sharing them.
