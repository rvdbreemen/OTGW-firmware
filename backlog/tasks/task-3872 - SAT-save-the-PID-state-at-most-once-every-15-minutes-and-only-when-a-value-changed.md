---
id: TASK-3872
title: >-
  SAT: save the PID state at most once every 15 minutes, and only when a value
  changed
status: To Do
assignee: []
created_date: '2026-12-25T21:21:30Z'
updated_date: '2026-12-25T22:01:48Z'
field_updated_at:
  content: '2026-12-25T22:01:48.021Z'
labels:
  - sat
  - heap
milestone: 2.0.0
dependencies:
  - TASK-3871
references:
  - TASK-1415
  - ADR-197
  - TASK-3867
priority: high
ordinal: 3828000
workflow_history:
  - at: '2026-12-25T21:21:35Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert decided on 2026-10-28 (notes of TASK-1415): write the PID state at most once every 15 minutes, and only when a stored value changed; a planned restart and switching SAT off still save at once. The reason is the wear of the flash. It was not built: the code still saves every 5 minutes, without a check for a change (SATcontrol.ino:9717-9721 at 3e6b7e4b6). Found while TASK-3867 was written.

Robert, interactive in the coordinator session, 2026-12-25, passed on by the coordinator at 22:20 (not a literal quote): build it before RC3.

The cost, known at the decision: after a power cut or a crash up to 15 minutes of learned PID state are lost, now up to 5.

Order: after TASK-3871, which changes the same file. For otgw-heap.

Points for the implementer (from reading, not run):
- The same file also holds the last valid outside temperature with its time (register entry 126). After a restart SAT uses it only when it is younger than 1 hour. When nothing changes for a long time, "only when a value changed" would leave an old time in the file, and SAT could start differently after a power cut. Decide which fields count as a change, and write it in the notes.
- satSavePidState() has four callers: this periodic save, satPersistAllToFs(), satDisable() and satFlushShortLivedData(). Only the periodic save changes.
- Entry 115 stays: no periodic save while no room temperature was seen since the start. SAT simulation still saves nothing.
- tests/test_sat_pid_cadence.py:708 looks for the text of the 5 minute line and must change with it.
- docs/design/pid-checkpoint-ten-year-spec.md, section 10, asks for a new measurement of the wear with the final record. That was not done in TASK-1415.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Red then green on the real code: with a value that changes all the time, the periodic save writes at most once every 15 minutes; the old code writes every 5 minutes
- [ ] #2 Red then green on the real code: when no stored value changed, the periodic save writes nothing; the notes name the fields that count as a change
- [ ] #3 A planned restart, switching SAT off and the flush command still save at once
- [ ] #4 After a restart with a file of up to 15 minutes old SAT behaves as before with a file of up to 5 minutes old; the saved outside temperature with its 1 hour limit is covered by a test, also when nothing changed for more than an hour
- [ ] #5 The other tests of the PID state are green; each test that changes is named in the notes with the reason
- [ ] #6 The comment in the code, docs/sat/firmware-sat-spec.md and the CHANGELOG name the new times
- [ ] #7 The number of writes per day and the wear over ten years are calculated for the final record, or a measurement is named as not done
- [ ] #8 Image size and static RAM are measured against the build before it, and evaluate.py --quick shows no new FAIL
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-25 otgw-docs, the words of Robert, interactive in the coordinator session, about 22:17, passed on by the coordinator: "Vóór RC3". The question was whether the saving of the PID state must follow his decision of 2026-10-28 before or after RC3.
<!-- SECTION:NOTES:END -->
