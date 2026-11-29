# Anonymized capture examples

[examples.jsonl](examples.jsonl) contains three capture-derived type 1 frames. One JSON object per line gives the example name, provenance and full frame hex. Original times, dates, measurements and installation identifiers have been replaced. All checksums are recalculated.

| Example | Preserved structure | Replacement or removal |
| --- | --- | --- |
| RTC broadcast | Message prefix, field layout, broadcast address and zero clock reference | Date and time, day of week and transport sequence |
| Display page | Prefix, cursor-zero layout and original measured WF record labels and presentation fields | Example page metadata and temperature. All other records removed. |
| WG poll | C0 prefix, LE32 identifier field and the observed clock block layout | Placeholder identifier, date/time and flags. Unmapped binary telemetry block removed. |

Device class and well-known logical destination addresses are protocol constants. The samples contain no captured session timestamps, true serial identifiers or opaque payload sections. They demonstrate decoding and are intentionally edited. Treat future logs as private until metadata, payload text, binary identifiers, dates and values have been reviewed. Recalculate lengths and checksums after edits and record which parts changed.

```sh
python protocol/decode.py captures/examples.jsonl
```
