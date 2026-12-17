---
id: TASK-3522
title: >-
  OT-Direct: built-in OT timing histogram, frame-gap and stall counters on a
  prerelease-only debug endpoint (so the bench can measure OpenTherm timing
  without an outside instrument)
status: To Do
assignee: []
created_date: '2026-12-17T23:05:49Z'
updated_date: '2026-12-17T23:07:09Z'
labels:
  - enhancement
  - opentherm
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1444000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
We cannot measure OpenTherm timing on our own bench; the only numbers come from the PIC firmware author's Test 2 (OTGW32 with WiFi: std dev 25.9 us, periods 865 to 1159 us, 26 failed of 54648; a PIC OTGW: std 4.5 us, 986 to 1005 us). The TX edges are written by a GPTimer alarm interrupt (OpenTherm.cpp:198-228) that calls flash-resident digitalWrite(), so edge time is the alarm time plus interrupt latency. This task adds a measuring tool, no behaviour change: in the TX interrupt read the timer count at entry and record lateness = now minus alarm in a 32 bin histogram (10 us bins plus the maximum), and count frames, the longest gap between master frames, the longest relay latency (thermostat stop bit to boiler start bit) and stall events; expose them on a prerelease-only debug endpoint and on the telnet status line. Expected cost: about 200 bytes of RAM and a few instructions per edge. Source: improvement 6 of the OT timing analysis (OTGW-field-data/_comms/ot_timing_analysis_2026-12-17.md, local file). It also makes TASK-3521 measurable without a second OTGW. Honest limit, to be written in the endpoint doc: it measures interrupt entry, not the line (output stage and rise time are not in it), shares the clock of the unit under test, so it is a relative tool; absolute claims need a logic analyzer or the PIC diagnostic.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The endpoint exists only in prerelease builds (compiled out or refusing in a stable build, shown by a build or test) and returns the lateness histogram (32 bins of 10 us plus maximum), frame count, longest gap between master frames, longest relay latency and the stall count, as JSON built without ArduinoJson (ADR-146)
- [ ] #2 Cost measured and recorded in the build ledger: RAM bytes added (expected about 200), interrupt cycles added per edge, flash bytes added; the interrupt code stays IRAM resident, no floating point, no logging and no allocation inside the interrupt
- [ ] #3 The endpoint answer is small enough for the REST admission rule (ADR-300) and does not raise the unit's own load: 60 minutes of the b642 poller recipe with the endpoint polled once a second shows no new 503 pattern compared with the same run without it (numbers named)
- [ ] #4 Baseline run recorded on beta.642 or later on an OTGW32: 60 minutes under the b642 poller load, histogram p50, p99 and maximum lateness, longest gap and longest relay latency, in the build ledger; the result is compared with the 130 to 160 us tail seen by the PIC author's instrument: if our histogram shows no tail while his does, the delay lies outside the interrupt (output path) and that is written down
- [ ] #5 A host test of the bin and counter arithmetic (pure functions: bin index, maximum, wrap of the timer count) is red on a wrong binning and green on the right one
- [ ] #6 The telnet status line shows the maximum gap and the stall count; the limits of the tool (interrupt entry only, same clock, relative) are written in the endpoint's doc comment and in the task notes
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Related: TASK-3521. Source analysis: improvement 6 of OTGW-field-data/_comms/ot_timing_analysis_2026-12-17.md (local). Later improvements that need this tool first: IRAM register-direct TX edge write, RMT TX (Proposed ADR to follow), OT task (Proposed ADR to follow). No release decision for those.
<!-- SECTION:NOTES:END -->
