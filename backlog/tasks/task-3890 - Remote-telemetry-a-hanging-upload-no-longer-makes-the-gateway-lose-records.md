---
id: TASK-3890
title: 'Remote telemetry: a hanging upload no longer makes the gateway lose records'
status: In Progress
assignee:
  - '@otgw-heap'
created_date: '2026-12-26T10:52:33Z'
updated_date: '2026-12-26T12:58:30Z'
field_updated_at:
  status: '2026-12-26T12:58:29.102Z'
  content: '2026-12-26T12:58:30.660Z'
labels:
  - firmware
  - bug
  - telemetry
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 3846000
workflow_history:
  - at: '2026-12-26T10:52:36Z'
    status: To Do
  - at: '2026-12-26T12:58:29Z'
    from: To Do
    status: In Progress
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Records are lost while there is room for them. remoteTelemetryTask() in RemoteTelemetryDevice.h does the uploads and also moves the closed records from the 4 staging slots into the buffer (the ring in PSRAM). While an upload hangs nothing is moved. remoteTelemetryCloseLocked() drops a record when no slot is free.

Measured on the bench on 2026-12-26 with 2.0.0-beta.923 on an Original OTGW with an ESP32-S3 module and PSRAM: in a failure of about 3 minutes 5 whole records were lost and nothing was evicted from the buffer. The figures are in the notes of TASK-3516.

A second gap, from reading the code: remoteTelemetryDrainStage() frees a slot after the attempt to store it, also when the record did not get into the ring.

This part was in TASK-3882 until now. The rest of that task stays in 2.0.1.

Decision: Robert, typed in the coordinator session, 2026-12-26 11:42: "3. JA." The question was, as passed on by the coordinator: empty the four staging slots during a hanging upload before RC3, the rest in 2.0.1.

Points to watch:
- There is no static RAM left for this, so new state goes into PSRAM.
- platformTaskCreatePinnedPsramStack() can fall back to internal RAM without a message (reported by the coordinator, not checked by otgw-docs). A new task has to notice that.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Host test on the real code, first red on the old code: while an upload attempt hangs until its time limit, at 19 records a minute, no record is lost as long as the buffer has room
- [ ] #2 A staging slot is freed only when its record is in the ring, or when the loss is counted. Host test, first red on the old code: with the ring busy at the moment of storing, the record is still there afterwards
- [ ] #3 The capture points still wait no longer than 10 ms (ADR-302 decision 7)
- [ ] #4 Static RAM does not grow. When a new task is made, its stack is shown to be in PSRAM, or the notes say what the gateway does when that fails
- [ ] #5 Bench: a failure of about 3 minutes loses no record: dropped stays 0 and no record number is missing at the collection point
- [ ] #6 Free memory and largest block during a hanging upload, and the image size, are measured against the build before it; python evaluate.py --quick shows no new FAIL
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. ADR-417. 2. A task of its own moves records from staging into the ring; a slot is freed only when its record is stored or its loss is counted. 3. Host test on the real functions, red on the old code. 4. Bench with a stand-in collection point that hangs for 3 minutes.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Decision: ADR-417, accepted by Robert on 2026-12-26.
<!-- SECTION:NOTES:END -->
