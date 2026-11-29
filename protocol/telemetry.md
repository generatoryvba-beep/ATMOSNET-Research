# Clock and display telemetry

## RTC broadcast

**Capture + firmware.** Type 1 to `000000`, 13-byte payload. Offsets in the table are relative to the start of the payload.

| Bytes | Meaning |
| --- | --- |
| 0–2 | `08 06 01` application message |
| 3 | Zero in the observed broadcasts. Broader meaning open. |
| 4–5 | BE16 day index since 2016-01-01 |
| 6 | Day-of-week field from RTC. The captured Wednesday carried 3. |
| 7–9 | BE24 seconds since midnight |
| 10–12 | BE24 address of the configured clock reference. Zero in the sample. |

The six recorded broadcasts were about one minute apart. The four analyzed firmware versions use the same payload layout. The scheduler reloads a counter at 600. In 1.061, the timer chain predicts 60.701 s between reloads at an assumed 60 MHz TIM6 clock. Two observed intervals near 60.94 s remain unexplained. An addressed time-synchronization branch also exists in the firmware. The broadcast branch returns to scheduling without entering a response-wait state. A roughly 310 s offset between regulator and host clocks was seen in both recorded sessions. Its cause is unresolved.

## Display pages to `000010`

**Capture + firmware.** Type 1, payload prefix `08 05 06 10`. Bytes 4–5 hold an LE16 cursor. Its top bit marks the last page and the other 15 bits identify the table position. At cursor zero there are five additional state bytes at offsets 6–10, with unresolved individual meanings. Records begin at byte 11 for cursor zero and byte 6 otherwise.

Each record contains `style:u8, option:u8, group:u8, first:LE16, second:LE16, title:LE16, length:u8, text[length], NUL`. Total size is 11 + text length. Text may be empty or include an embedded label token of the form `FF xx xx`. Temperatures use decimal commas and commonly the wire suffix `60 43` (backtick + C). A slash can separate a measurement and a target or two displayed measurements. Preserve the label context.

In the capture, cursors ran `0000 → 000E → 001C → 002A → 8037` with 14, 14, 14, 13 and 11 records respectively. Nine start and nine final pages were seen. Start pages were separated by 0.269–0.317 s. The sequence ran independently of the page cursor. The intervals describe display emission, with sensor sampling cadence unresolved.

## Temperature labels

| Token | Channel | Meaning |
| --- | --- | --- |
| `0627` | AF | Outdoor temperature |
| `0628` | WF | Boiler water |
| `0629` | SF | Domestic hot water |
| `062A` | VF1 | Heating circuit 1 supply |
| `062B` | VF2 | Heating circuit 2 supply |
| `062C` | AGF | Flue gas |
| `062D` | PF | Thermal store sensor |
| `062E`–`0632` | VI1–VI5 | Configurable auxiliary inputs |

All twelve channels occur in single-value measurement group `01`. Their token assignments come from label pointers and translation tables in AC16D 2.00 and 2.06.01, corroborated by the records and ATMOS sensor terminology. For example, the bytes `28 06` represent token `0628`. ROM-derived families `080E`–`0814` (EFWa–g) and `07EE`–`07F2` (ARUa–e) have no independent measurement confirmation in these logs.

Measurement/target pairs were mapped for WF (group `08`, title `04FE`), SF (`0B`, `0547`), VF1 (`0C`, `0529`) and VF2 (`0D`, `052A`). Other pairs retain their displayed values without assigning roles. In buffer group `09`, tokens `0830`–`0832` mark display points 1–3. The second token identified PF, VI2 and VI5 respectively in the session. Physical height depends on installation assignments. Text such as `0 % / STOP` is visible. Its equipment and pump mappings remain open.
