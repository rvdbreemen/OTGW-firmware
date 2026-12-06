---
id: TASK-2902
title: >-
  Derive the SAT_EVENT record list for the cloud recording from the firmware's
  SAT code
status: To Do
assignee: []
created_date: '2026-11-15T12:19:00Z'
updated_date: '2026-12-06T22:34:36Z'
labels:
  - cloud-recording
  - sat
dependencies: []
priority: low
ordinal: 1004000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of TASK-2901 decision 3 (Robert, 2026-11-15). The cloud recording is telemetry of the firmware, not of thermo-nova (Robert, 2026-11-15: 'Het is namelijk telemetrie van de firmware en niet van Thermonova'). Derive which state transitions and decision points of our SAT port become SAT_EVENT records from the firmware code itself (SATcontrol.ino, SATcycles.ino, SATpid.ino, SATpressure.ino), with file:line per event. No Sergeant D question needed: this describes what the port does, not what SAT should do. A difference with thermo-nova found along the way is a separate SAT question under .claude/rules/sat-ground-truth.md, outside this task. Low priority, on hold with TASK-1473.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 SAT_EVENT list with per event the trigger, payload fields and firmware file:line
- [ ] #2 Byte estimate per event and rate, checked against the no-PSRAM budget
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-06 23:4x otgw-docs, triage. Verdict KEEP, low priority, on hold with TASK-1473 (triage 2026-12-06). Facts: git grep SAT_EVENT on origin/dev 5ebc5caa2 finds no use in src/ or tests/, only in docs/diagnostics/cloud-telemetry-completeness.md and the tasks 2901 and 2902, so the list does not exist yet. The task is a code-reading job in my lane (SATcontrol.ino, SATcycles.ino, SATpid.ino, SATpressure.ino, file:line per event, byte estimate per event against the no-PSRAM budget); it needs no Sergeant D question per its own text. Not started: it sits behind remote-telemetry priorities and the 2.1.0 label would fit. I can take it on the next dispatch if the coordinator wants it earlier.
<!-- SECTION:NOTES:END -->
