---
id: TASK-3368
title: >-
  Remote telemetry: a 400 from the login inside the upload is not a refusal of
  the queued record (map it to DOWN, follow-up of TASK-3363)
status: To Do
assignee: []
created_date: '2026-12-10T11:56:25Z'
updated_date: '2026-12-19T14:02:58Z'
labels:
  - remote-telemetry
  - firmware
  - data-loss
milestone: 2.1.0
dependencies:
  - TASK-3363
priority: low
ordinal: 1312000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of TASK-3363, found while checking its fix. In remoteTelemetryUpload (RemoteTelemetryDevice.h, lane lines 1190-1194) the login runs inside the upload; when the login answers anything but 200 the loop breaks and the login status st goes into classifyReply (:1221, RemoteTelemetryPolicy.h:46-63). A 400 from the login (for example the second auth after an enrol) therefore reads as OUT_REFUSED, although the queued record was never sent. With TASK-3363 a REFUSED answer advances the refusal run of the record at the head of the queue (remoteTelemetryOutcomeKeeps), so three login 400s would give up and count a record the server never refused. Wanted: a status that comes from the login is never a refusal of the record. A login 400 is treated like an unreachable service (OUT_DOWN, the record stays queued, backoff), the 401/403/409 handling of the login stays as it is, and a 400 on the record POST itself keeps the TASK-3363 behaviour (kept, third refusal gives up and counts). Low priority: no login 400 has been seen in the field; this closes a gap in the defensive fix.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A host test calls the real upload outcome path with a login answered 400 and fails on the code of TASK-3363 (the head record is counted as refused), then passes after the fix: the record stays queued, no refusal is counted, the upload backs off
- [ ] #2 A 400 on the record POST still keeps the record and gives it up counted at the third refusal (the TASK-3363 test stays green); login answers 401, 403 and 409 behave as before
- [ ] #3 Build and quick gates green; the Final Summary names the evidence per AC
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Milestone set by Robert, interactive CLI, before 15:01 (table 'Milestones' answered 'Ja, zo toepassen')
<!-- SECTION:NOTES:END -->
