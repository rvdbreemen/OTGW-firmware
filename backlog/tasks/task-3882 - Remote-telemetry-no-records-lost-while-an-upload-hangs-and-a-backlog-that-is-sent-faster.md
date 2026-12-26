---
id: TASK-3882
title: >-
  Remote telemetry: no records lost while an upload hangs, and a backlog that is
  sent faster
status: To Do
assignee: []
created_date: '2026-12-26T07:32:20Z'
updated_date: '2026-12-26T08:56:06Z'
field_updated_at:
  content: '2026-12-26T08:56:06.423Z'
labels:
  - telemetry
milestone: 2.0.1
dependencies: []
priority: medium
ordinal: 3838000
workflow_history:
  - at: '2026-12-26T07:32:23Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Two faults in the upload of remote telemetry, seen on the bench on 2026-12-26 with 2.0.0-beta.923+6454054 on an Original OTGW with an S3 module and PSRAM. The numbers and the evidence are in the notes of TASK-3516.

1. Records are lost while there is room. In a failure of about 3 minutes 5 whole records were lost, with nothing evicted from the buffer. Read in RemoteTelemetryDevice.h: remoteTelemetryTask() does the uploads and also moves the records from the 4 staging slots into the buffer. While an attempt hangs nothing is moved, and remoteTelemetryCloseLocked() drops a record when no slot is free. At 19 records a minute the slots are full after about 12 s. Computed, not measured: at 4 to 5 records a minute nothing is lost in such an attempt.
2. A backlog does not shrink under a high load. 18.57 records a minute were stored while 18.77 a minute came in. Every record opened its own TLS connection (558 new, 0 reused); an upload took 2.3 s (median). On a reused connection an upload took 0.08 to 0.19 s.

Robert, interactive in the coordinator session, 2026-12-26, about 08:13, passed on by the coordinator: "Een taak, na RC3 (Aanbevolen)". So this is not part of RC3.

ADR-353 sets the retry times and the limit of the catch-up; a change of those needs an ADR.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Host test on the real code, first red on the old code: while an upload attempt hangs until its time limit, at 19 records a minute, no record is lost as long as the buffer has room
- [ ] #2 The notes say why every record opened a new TLS connection on 2026-12-26, shown by a measurement or a log
- [ ] #3 Bench, the same load as on 2026-12-26 with 56 or more records waiting: at least 24 records a minute are stored, the figure of TASK-3516 #10, and the backlog shrinks; the figures are in the build ledger
- [ ] #4 Bench: a failure of about 3 minutes loses no record: dropped stays 0 and no record number is missing at the collection point
- [ ] #5 The record that got HTTP 400 in the failure of 2026-12-26 is explained, or the notes say why that is not possible any more
- [ ] #6 Free memory and largest block during the catch-up, and static RAM and image size, are measured against the build before it; python evaluate.py --quick shows no new FAIL
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-26 otgw-docs: moved from milestone 2.0.0 to 2.0.1, with the fixed list for RC3. Robert, interactive in the BlueFlame session, 2026-12-26 between 09:32 and 09:51, passed on by the coordinator: "Akkoord met de lijst". Criterion 10 of TASK-3516, which stays in 2.0.0, needs this repair.
<!-- SECTION:NOTES:END -->
