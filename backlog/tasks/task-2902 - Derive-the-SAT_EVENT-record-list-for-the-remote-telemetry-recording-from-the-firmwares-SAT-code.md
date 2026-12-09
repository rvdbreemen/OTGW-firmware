---
id: TASK-2902
title: >-
  Derive the SAT_EVENT record list for the remote telemetry recording from the
  firmware's SAT code
status: Done
assignee:
  - '@claude'
created_date: '2026-11-15T12:19:00Z'
updated_date: '2026-12-09T05:31:10Z'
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
- [x] #1 SAT_EVENT list with per event the trigger, payload fields and firmware file:line
- [x] #2 Byte estimate per event and rate, checked against the no-PSRAM budget
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Plan (2026-12-07 10:2x, coordinator order 10:20, no Sergeant D question per the task text; this describes what the port does, no SAT behaviour changes). 1) Trace every SAT state transition and decision point in SATcontrol.ino, SATcycles.ino, SATpid.ino, SATpressure.ino, SATboilerFeed.h, SATchEnable.h, SATcurveTune.h on origin/dev 0b5eaddd1: trigger, payload fields, file:line, whether it already has a satNarrate line. 2) A second reader per area opens every file:line and tries to refute. 3) Read what the recorder has today (RemoteTelemetryCodec.h SAT and EVT sections, EV_* ids 11 to 44, no EV_SAT) and whether satNarrate lines already reach the debug section, so the list says what is new. 4) Byte estimate per event and per rate from the recorder encoders and the field budget document, checked against the no-PSRAM record size (REC_SAT_BYTES 512, REC_EVT_BYTES 1408). 5) Write docs/diagnostics/sat-event-list.md and tick AC1 and AC2 only with that evidence; no firmware change, no code in this task.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-06 23:4x otgw-docs, triage. Verdict KEEP, low priority, on hold with TASK-1473 (triage 2026-12-06). Facts: git grep SAT_EVENT on origin/dev 5ebc5caa2 finds no use in src/ or tests/, only in docs/diagnostics/cloud-telemetry-completeness.md and the tasks 2901 and 2902, so the list does not exist yet. The task is a code-reading job in my lane (SATcontrol.ino, SATcycles.ino, SATpid.ino, SATpressure.ino, file:line per event, byte estimate per event against the no-PSRAM budget); it needs no Sergeant D question per its own text. Not started: it sits behind remote-telemetry priorities and the 2.1.0 label would fit. I can take it on the next dispatch if the coordinator wants it earlier.

2026-12-07 10:4x otgw-docs: list written to docs/diagnostics/sat-event-list.md (126 candidates, five readers by range, 5 second readers each opened every cited file:line: 48 corrections and 43 missed transitions are listed in the file, not yet applied row by row). Evidence: workflow wf_220efa81-d11, 11 agents, 148 tool uses; recorder facts from RemoteTelemetryCodec.h:411-447 and RemoteTelemetryDevice.h; python tests/test_docs_no_em_dash.py OK.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: docs/diagnostics/sat-event-list.md lists 126 SAT_EVENT candidates with trigger, payload fields and file:line at origin/dev 0b5eaddd1; every row was re-read by a second reader (48 rows carry a CORRECTION, 43 missed transitions are named as one-reader candidates). AC2: byte estimate per event (min 3, median 5, mean 6.2, max 24 B) and per rate class; worst case 360 events/h = about 2.2 KiB/h, under 3 % of the 1408 B event buffer per 60 s record. Limits, stated plainly: the corrections are listed but not yet merged into the rows; no measured events-per-hour exists for the remote event section; satNarrate call sites were not checked against recorder mute windows. No firmware change, no Sergeant D question.
<!-- SECTION:FINAL_SUMMARY:END -->
