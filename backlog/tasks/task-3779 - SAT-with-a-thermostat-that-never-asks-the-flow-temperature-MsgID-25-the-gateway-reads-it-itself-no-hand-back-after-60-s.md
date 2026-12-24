---
id: TASK-3779
title: >-
  SAT with a thermostat that never asks the flow temperature (MsgID 25): the
  gateway reads it itself, no hand-back after 60 s
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-23T18:25:14Z'
updated_date: '2026-12-24T00:13:25Z'
field_updated_at:
  status: '2026-12-24T00:01:43.114Z'
  assignee: '2026-12-24T00:01:43.115Z'
  content: '2026-12-24T00:13:25.653Z'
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
  - at: '2026-12-24T00:01:43Z'
    from: To Do
    status: In Progress
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, interactive, 2026-12-23 19:12: "Ja, in 2.0.0". SAT hands control back when MsgID 25 is older than 60 s (ADR-333). With a thermostat that never asks MsgID 25 that happens for good. TASK-1653 made SAT ask for it on the PIC (its bench part is still open); find out by reading what is left on the PIC and on OT-Direct in gateway mode, before the design.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The present behaviour on both boards is written down with file:line, and what TASK-1653 already covers
- [ ] #2 On an OTGW32 in gateway mode, with SAT on and a thermostat that never asks MsgID 25 but repeats another supported read, MsgID 25 reaches the boiler often enough for SAT to keep control (never 60 s without it); red on the old code, green on the fix. On a PIC board the web page says why SAT cannot regulate there.
- [ ] #3 The reads of the thermostat are not delayed or replaced where it asks supported IDs, shown by a test
- [ ] #4 Bench on an OTGW32 and on a Classic with an S3 module, on the test broker
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Code is written in lane/flow-slot, not committed, not tested, not built (2026-12-24 00:58). The slot of ADR-224 also reads MsgID 25, before 28, each with its own 30 s; for 25 the condition is SAT enabled and no simulation, so it goes on during a hand-back. Follows from the rule that 25 goes first: when the replaced read of the thermostat repeats only every 15 s, 25 takes every slot and 28 gets none; SAT has a fallback for 28. The text on the web page for a PIC board is not written yet.

2026-12-24: AC2 has a new text because of ADR-383. Robert, interactive in the coordinator session, read back 01:04: "Ja, nieuwe tekst (Recommended)". Old text: With SAT on and a thermostat that never asks MsgID 25, SAT keeps control on both boards; red on the old code, green on the fix
<!-- SECTION:NOTES:END -->
