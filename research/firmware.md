# Comparative firmware analysis

**Firmware.** Four AC16D revisions were inspected offline. Offsets are relative to the recovered Thumb image at load base `0x08010000`. The Thumb vector contains a low-bit state marker that is omitted in the IRQ offset below.

| AC16D PRG / LDR | Recovered bytes | USART2 IRQ | Type 1 constructor | Header CRC table | Clock broadcast | Addressed clock RX |
| --- | ---: | --- | --- | --- | --- | --- |
| 1.051 | 343532 | `3BB10` | `3B820` | `4EF74` | `3D67C` | `3D738` |
| 1.061 | 394884 | `9F34` | `9C40` | `53580` | `BF28` | `BFE4` |
| 2.00 / 1.04 | 430080 | `A538` | `A24C` | `5A8DC` | `C87C` | `C938` |
| 2.06.01 / 1.07, package 2.06-SP5 | 438812 | `A738` | `A44C` | `5C698` | `CB50` | `CC0C` |

The local project recovered type 1 code from the package's record framing and a statistically inferred per-column XOR mask. Evidence includes plausible vector tables and Thumb code, equivalent clock serialization, and matching 256-byte CRC tables in all four images. Independent full-image verification remains unavailable.

| Finding | Comparison |
| --- | --- |
| RTC scheduling and encoding | All four images have equivalent clock construction, timed broadcasts and addressed receive logic. |
| Device information | The generic `08 0B 01` path is present in 1.061 (`C640`) and in both 2.x versions (`CF64`, `D228`). Official WG1000 support starts at 2.00. |
| WG1000 slot activation | 2.00 and SP5 set slot index 18 to class `0B`, unit 1. SP5 initializes the WG liveness counter to 200 at activation. The 2.00 wrapper lacks that initialization, while both versions refresh and decrement the counter in their normal paths. |
| Conditional display telemetry | The two 2.x images have corresponding senders at `B86E` and `BB12` and table-driven label translation. Display label pointer tables are at `5901C` and `5AE00`, and translation tables at `57F8C` and `59D40`. Behavior in 1.x remains open. |
| Bundled WG controller | Package directory inspection identified AC33 ESP 2.02 in the distribution paired with ACD 2.00 and AC33 ESP 2.06.02 in SP5. The catalog held six and seven components respectively. The AC33 application image was not recovered for inspection. |

The official [ATMOS downloads](https://www.atmos.eu/en/downloads/software-for-atmos-devices/) and [WG1000 manual](https://www.atmos.eu/wp-content/uploads/2025/09/Navod-bezdrat-WG1000_EN.pdf) are the vendor references for release names and compatibility.
