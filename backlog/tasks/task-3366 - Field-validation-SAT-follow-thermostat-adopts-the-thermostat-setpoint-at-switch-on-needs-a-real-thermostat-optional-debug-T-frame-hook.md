---
id: TASK-3366
title: >-
  Field validation: SAT follow-thermostat adopts the thermostat setpoint at
  switch-on (needs a real thermostat, optional debug T-frame hook)
status: In Review
assignee:
  - '@claude'
created_date: '2026-12-10T11:44:53Z'
updated_date: '2026-12-23T06:44:22Z'
labels:
  - sat
milestone: 2.0.0
dependencies: []
priority: low
ordinal: 1311000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of TASK-3340 AC5 (waived by the maintainer, see TASK-3340 Final Summary). The adopt-at-switch-on behaviour (entries 611, 612, 614, 616, 617) is covered by host tests through the real functions, but the setter to helper link and the processOT hook are only source-grepped, and no thermostat T-frame (MsgID 16 Write-Data) has ever reached a bench unit: .63 and .76 have no thermostat and no tool injects such a frame (replay lines are excluded on purpose, TASK-1901). Needed: a tester with a real thermostat (or an optional small debug hook that sends a T-frame through processOT) confirms: follow switched on adopts the thermostat setpoint at once, SAT switched on with follow on adopts, a reboot with both on keeps the stored target, two equal readings are needed for later changes.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Remote telemetry of a unit with a real thermostat on the bus, on a named public beta, shows the SAT target equal to the thermostat setpoint within seconds after follow is switched on; the reading is quoted as a field row in TASK-3482. No complaint is not a signal: without such a reading the task stays In Review.
- [ ] #2 Same source: a reboot with follow and SAT on keeps the stored target and only records the first reading, and a later change needs two equal readings; quoted as a field row in TASK-3482, or the criterion stays open and the task In Review.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-22 22:19 (Robert, interactive, option chosen: 'Akkoord, alle drie (Recommended)'): AC1 and AC2 rewritten from a tester or bench run with a real thermostat to remote telemetry read back as a field row in TASK-3482; no debug hook is added. Checked before placing the text: remote telemetry carries both values: the SAT target is the field target= of the SATTICK line (src/OTGW-firmware/RemoteTelemetryCodec.h:191) and the thermostat setpoint is in the recorded OT frames (RemoteTelemetryCodec.h:490-496, MsgID 16). Not checked: that the frame channel passes every MsgID up to the source; the first field row shows it. The code of this task is on dev since before this session; nothing was built or run for it today. No field reading exists yet, so both criteria stay open and the task goes to In Review.

Field row: F6 in TASK-3482 (2026-12-23 00:23), for AC1 and AC2; window 14 days from the first public beta that carries 16e6e0871 (coordinator), then a report to Robert also when nothing was seen.

2026-12-23: public in 2.0.0-beta.750, 2026-12-23 07:03. No acceptance criterion ticked from this.
<!-- SECTION:NOTES:END -->
