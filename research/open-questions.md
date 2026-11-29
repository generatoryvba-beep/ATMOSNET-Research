# Open questions and hypotheses

- **WG1000 initialization.** The scheduler predicts a device-information request under clean-start conditions. A passive capture of a genuine ACD04/WG1000 pair from startup is needed to confirm bus order, device description, the response address suffix and any unsolicited traffic.
- **Direction and timing.** A/B logs give byte order. A synchronized direction or oscilloscope trace is needed for electrical turnaround, response windows, and correlation to the active alarm.
- **Display availability.** The slot predicate explains the historical activation test. Longer captures across firmware versions, screen states and configurations would establish continuity, page availability and sensor refresh cadence.
- **Telemetry.** Use independent time-aligned measurements to test binary C0 candidates, signedness, scaling and unavailable values. VF3/VF4 and unambiguous pump bits remain open. Values from unlabelled room display pairs cannot identify VI3/VI4 by numerical similarity alone.
- **Installation mapping.** Buffer points 1–3 are display labels. The observed PF/VI2/VI5 mapping needs installation-specific input assignments before inferring a physical top, middle or bottom sensor.
- **Clock.** The historical controller/host offset and longer broadcast intervals need a synchronized reference. Version coverage beyond the four analyzed images remains open.
- **Other traffic.** The physical peer behind `000010`, full type 4/F semantics and meanings of reserved fields and C0 flags remain open.
