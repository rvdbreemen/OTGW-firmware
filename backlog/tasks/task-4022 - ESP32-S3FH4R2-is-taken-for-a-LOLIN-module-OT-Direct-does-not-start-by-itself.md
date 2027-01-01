---
id: TASK-4022
title: ESP32-S3FH4R2 is taken for a LOLIN module; OT-Direct does not start by itself
status: To Do
assignee:
  - '@claude-dev'
created_date: '2027-01-01 01:39'
updated_date: '2027-01-01T16:21:00Z'
labels:
  - bug
milestone: 2.1.0
dependencies: []
priority: low
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From Q53 (OMP-Coordinator 2027-01-01 01:30/33): an ESP32-S3FH4R2 has flash and PSRAM in the chip and the firmware sees the board as LOLIN (isLolinModule), so with Hardware board on Auto-detect OT-Direct does not start by itself. Read in the code; not tested on a board. Related: TASK-4017 ch11 11.4/start-up paragraph.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A board with an ESP32-S3FH4R2 is detected correctly or OT-Direct is started; a test is red on the old code.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2027-01-01 16:12 assigned to Claude-dev after TASK-4019.

2027-01-01 16:20 post-bench order Claude-dev: TASK-4019 then TASK-4022, then the 3920 row; then landings.

2027-01-01 16:20 PARKED (OMP-Coordinator): not built (conflict with ADR-357/TASK-1730; the chip does not distinguish Original-OTGW dead PIC / DIYLESS / OTGW32-FH4R2; the web page already asks board choice); milestone off 2.0.5 to 2.1.0; open rest point: isConfirmedOtgw32 requires no LOLIN module -> Ethernet off with a manually chosen OTGW32, only relevant on a real OTGW32-FH4R2.
<!-- SECTION:NOTES:END -->
