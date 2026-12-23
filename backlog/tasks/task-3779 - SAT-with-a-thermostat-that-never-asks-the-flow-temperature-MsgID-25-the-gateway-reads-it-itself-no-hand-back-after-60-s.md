---
id: TASK-3779
title: >-
  SAT with a thermostat that never asks the flow temperature (MsgID 25): the
  gateway reads it itself, no hand-back after 60 s
status: To Do
assignee: []
created_date: '2026-12-23T18:25:14Z'
labels:
  - firmware
  - sat
  - ot-direct
milestone: 2.0.0
dependencies: []
priority: high
type: bug
ordinal: 3738000
workflow_history:
  - at: '2026-12-23T18:27:09Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, interactive, 2026-12-23 19:12: "Ja, in 2.0.0". SAT hands control back when MsgID 25 is older than 60 s (ADR-333). With a thermostat that never asks MsgID 25 that happens for good. TASK-1653 made SAT ask for it on the PIC (its bench part is still open); find out by reading what is left on the PIC and on OT-Direct in gateway mode, before the design.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The present behaviour on both boards is written down with file:line, and what TASK-1653 already covers
- [ ] #2 With SAT on and a thermostat that never asks MsgID 25, SAT keeps control on both boards; red on the old code, green on the fix
- [ ] #3 The reads of the thermostat are not delayed or replaced where it asks supported IDs, shown by a test
- [ ] #4 Bench on an OTGW32 and on a Classic with an S3 module, on the test broker
<!-- AC:END -->
