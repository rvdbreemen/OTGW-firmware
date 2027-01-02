---
id: TASK-4077
title: >-
  Backend dashboard: serial number, identity in Statistics and two tiles for
  boilers and thermostats
status: To Do
assignee:
  - '@claude-dashboard-builder'
created_date: '2027-01-02T18:53:45Z'
updated_date: '2027-01-02T20:27:50Z'
field_updated_at:
  content: '2027-01-02T20:27:50.299Z'
labels:
  - dashboard
  - privacy
milestone: 2.2.0
dependencies:
  - TASK-4068
  - TASK-4069
  - TASK-4071
priority: medium
ordinal: 3922000
workflow_history:
  - at: '2027-01-02T18:54:04Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Part of the plan for reading boiler and thermostat identity that Robert approved on 2 January 2027 (message IDs 2, 3, 93, 94, 95, 126 and 127). TASK-4071 is the first part. This part is the dashboard (private repository OTGW-dashboard). It extends TASK-4068 and TASK-4069 and follows after the firmware part. Version 0.18.0 still hides ID 95. The telemetry protocol does not change.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The page of a unit shows the serial number (ID 95) of the boiler next to brand and version
- [ ] #2 Statistics show brand, version and serial number of the boiler per unit, next to the identity of boiler and thermostat
- [ ] #3 There is an extra tile with boiler statistics and an extra tile with thermostat statistics, the second with the number of recognised and unknown thermostats
- [ ] #4 Without data the pages say "Unknown, not seen"
- [ ] #5 A thermostat that sends neither ID 2 nor 126 shows as unknown; no name comes from an estimate
- [ ] #6 Deleting a unit, a day or all data also removes the serial number from the day rows and the aggregates
- [ ] #7 Tests with recorded frames are red on the old code and green on the change; the full suite is green
- [ ] #8 The table of makers in the dashboard comes from the same generator and source as the file of TASK-4075
- [ ] #9 The dashboard keeps the last value of IDs 3 and 127 per gateway, because the firmware of TASK-4071 sends them at the start and then once a day. The value goes 30 days after it was last received (ADR-328), and at once when the unit or its data is deleted
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Milestone 2.2.0 by OMP-Coordinator, 2027-01-02 19:58.

Robert, Discord DM 1588999759085965457, 2027-01-02 20:17: "A." His answer to the question whether a thermostat without ID 2 gets an estimate (DM 1588996864227807374): A is not to build it now, and to keep it as a separate task for later. Criterion 5 is changed for that; the estimate is TASK-4080.

Criterion 9 added on 2027-01-02 at 20:36 on request of OMP-Coordinator.

Robert, typed in the session of Claude-dashboard-builder, 2027-01-02 21:24 (read in the log of that session by Claude-docs): "1. ja akkoord met de tegels, ga ze bouwen en uitrollen." The proposal that he agreed to: two tiles on Statistics, one for boilers and one for thermostats, that open full screen. Each shows the number recognised and unknown, a bar per brand, and the model only when it is certain; a click on a brand shows the units; a code with more than one brand shows them all, for example "Intergas / MHG". The tiles go first, apart from the rest. The serial number follows after the firmware of TASK-4071 with version 2 of the consent text.
<!-- SECTION:NOTES:END -->
