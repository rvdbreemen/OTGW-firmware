---
id: TASK-3442
title: SAT flame status is never updated on the thermal-safe fallback path
status: To Do
assignee: []
created_date: '2026-12-14T21:52:26Z'
updated_date: '2026-12-22T12:03:32Z'
labels: []
milestone: 2.1.0
dependencies: []
references:
  - src/OTGW-firmware/SATcontrol.ino
priority: low
ordinal: 1369000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found in the TASK-3440 review. satUpdateFlameStatus() is called only on the normal control path (src/OTGW-firmware/SATcontrol.ino, the call after satCheckSetpointSync()). The thermal-safe fallback sends CS and CH=1 and returns before that call, so while the fallback holds an unlit heat request the published sat/flame_status stays at its previous value and STUCK_OFF is never reported. The boiler-fault, summer-simmer and valves-closed paths return before the call as well; there the status stays stale too, although CH=0/CS=10 there makes IDLE_OK the expected value. Not caused by TASK-3440 (the call site predates it); the request clock added there keeps running, so only the status evaluation is missing.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Decide whether the flame-status evaluation runs before the early returns (thermal safe, boiler fault, summer simmer, valves closed) and implement that choice with a host test that covers at least the thermal-safe path.
- [ ] #2 The thermal-safe fallback with no flame for 5 minutes publishes STUCK_OFF; with a flame it publishes HEALTHY; a source-level or host check proves the call site.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Milestone moved from 2.0.0 to 2.1.0 on the answer of Robert van den Breemen to the 2.0.0 scope question: "A. 66 plus die vier (Recommended)" (interactive, 12:40, 2026-12-22, relayed by the coordinator).
<!-- SECTION:NOTES:END -->
