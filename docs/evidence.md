# Evidence and limitations

| Label | Meaning |
| --- | --- |
| **Capture** | Direct observation from a historical passive log or a repeatable calculation on its recorded bytes. |
| **Historical test** | Result reported by the original operator or test notes. Direction, electrical timing and controller acceptance require separate evidence. |
| **Firmware** | Offline inference from recovered AC16D code, component metadata or cross-version comparison. |
| **Hypothesis** | Candidate explanation or mapping awaiting independent evidence. |

| Evidence | Result |
| --- | --- |
| First passive USB log | 6 complete type 1 clock broadcasts to `000000`. Both CRCs pass. Sequences 5–10. Five inter-frame intervals average 60.801 s from the listener counter, in agreement with host timestamps. |
| Short display capture | 47 complete type 1 frames across about three seconds, all passing both CRCs. 46 display frames to `000010` and 1 poll to `0B0001`. The preceding 114 bytes were identified as a partial frame in the original notes and are outside the complete-frame dataset. |
| Display decode | 608 structurally valid records. Historical temperature extraction with unmapped rows included yielded 314 temperature records, 249 with a sensor label and 239 with a mapped measurement. Twelve distinct sensor/input tokens were observed. |
| Firmware comparison | Four local controller archives, matching local recovered-image copies, plausible Cortex-M vectors and four independently recomputed CRC-8 tables. |
| Historical activation test | Enabling WG1000 correlated with display frames and C0 polling before any gateway reply. Turning the option off removed the high-rate traffic in that configuration while clock broadcasts continued. |
| Historical active trials | Case reports include a brief interval of apparent communication, about 15 s in one account. Another single-reply trial logged local UART completion with the alarm still reported active. No independent A/B waveform or synchronized alarm trace is available for those trials. |
| Historical offline tests | Four original Python unit tests passed again without bytecode writes. The notes also report a historical C++/Python comparison over 47 captured frames and 8 rejection cases. That comparison exercised a local model of the gateway. The earlier compiler log concerns an earlier prototype. |

The passive logs provide an A/B byte stream and USB-side timestamps. They give neither an independent transmission-direction signal nor exact wire timing. The source identifies AC16D PRG 2.06.01, LDR 1.07 and AC16A 1.02 in the display session. A component version alone cannot identify the installed package. The first clock capture has no independently verified controller version.

The public fixtures are edited derivatives. The datasets above refer to original local evidence and remain separate from the examples available here.

## References

- [ATMOS firmware downloads and release names](https://www.atmos.eu/en/downloads/software-for-atmos-devices/)
- [ATMOS WG1000 manual, English](https://www.atmos.eu/wp-content/uploads/2025/09/Navod-bezdrat-WG1000_EN.pdf)
- [ATMOS WG1000 manual, Polish](https://www.atmos.eu/wp-content/uploads/2025/09/Navod-bezdrat-WG1000_PL-1.pdf)
- [ATMOS ACD03/04 manual and sensor terminology](https://www.atmos.eu/wp-content/uploads/2023/05/Operation-manual-ACD-03-04_FW-1.06_EN_2024.pdf)
