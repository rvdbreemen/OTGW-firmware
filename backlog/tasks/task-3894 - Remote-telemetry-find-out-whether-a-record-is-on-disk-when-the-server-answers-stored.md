---
id: TASK-3894
title: >-
  Remote telemetry: find out whether a record is on disk when the server answers
  "stored"
status: To Do
assignee: []
created_date: '2026-12-26T11:15:08Z'
updated_date: '2026-12-29T19:44:09Z'
field_updated_at:
  content: '2026-12-29T19:44:09.472Z'
labels:
  - telemetry
  - research
milestone: m-4
dependencies: []
priority: low
ordinal: 3850000
workflow_history:
  - at: '2026-12-26T11:15:12Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
A gateway takes a record off its list when the collection point answers HTTP 200. It has never been checked whether the record is on the disk of the server at that moment. If it is not, a power failure of the server right after the answer costs records that no gateway sends again.

This task only finds out how it is. A change of the server or of the firmware needs a new decision.

Decision: Robert, typed in the coordinator session, 2026-12-26 12:11, on the question whether this may be a small task after RC3: "3. Ja, kleine taak".
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The notes say, with the source, when the database writes a stored record to disk and what the settings of the running server are. No address, name or id of the server in the task
- [ ] #2 A test on a copy with invented data stops the database hard right after a series of 200 answers and counts the records that are missing after the restart. The notes say what such a test does not show about a real power failure
- [ ] #3 The notes name how many seconds of records can be lost, and give options with their cost. Robert chooses
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
moved out of 2.0.1 to keep it a minor (Robert 2026-12-29): target 2.0.2.
<!-- SECTION:NOTES:END -->
