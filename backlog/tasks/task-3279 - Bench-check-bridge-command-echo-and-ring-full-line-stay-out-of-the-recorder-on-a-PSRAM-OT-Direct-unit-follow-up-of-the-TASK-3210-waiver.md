---
id: TASK-3279
title: >-
  Bench check: bridge-command echo and ring-full line stay out of the recorder
  on a PSRAM OT-Direct unit (follow-up of the TASK-3210 waiver)
status: To Do
assignee: []
created_date: '2026-12-05T05:23:00Z'
updated_date: '2026-12-19T14:02:49Z'
labels:
  - telemetry
  - bench
  - needs-bench-unit
milestone: 2.1.0
dependencies: []
priority: low
ordinal: 1256000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
TASK-3210 points 1 and 2 (the echo line '> PR=A' and the ring-full line of a bridge command are not in the remote-telemetry recorder) were proven on the host only: tests/test_remote_telemetry_bridge_mute_real.py. The bench could not show them: the only OT-Direct unit on the bench has no PSRAM, so the recording start is refused and there is nothing to decode. Robert waived the bench run for TASK-3210 (DM 1578639713001148497, 'A'). This task is the follow-up: run it when an OT-Direct unit with PSRAM is on the bench. Not covered by the waiver and not part of this task: point 3 (response direction) and the Classic half of the bench decode.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 On an OT-Direct unit with PSRAM and the recording on, type a port 25238 command (for example PR=A) and send a REST command at the same time, download the recording and decode it: no 'OTDirect bridge: Sending', '> ', 'OTD: cmd' or ring-full line carries the bridge command text, the REST command is still recorded, telnet still shows every line.
- [ ] #2 Ring-full case: send a burst of bridge lines until the ring-full line is printed (or state that it could not be produced) and show that line is absent from the recording.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Milestone set by Robert, interactive CLI, before 15:01 (table 'Milestones' answered 'Ja, zo toepassen')
<!-- SECTION:NOTES:END -->
