---
id: TASK-3890
title: 'Remote telemetry: a hanging upload no longer makes the gateway lose records'
status: In Review
assignee:
  - '@otgw-heap'
created_date: '2026-12-26T10:52:33Z'
updated_date: '2026-12-27T08:00:47Z'
field_updated_at:
  status: '2026-12-26T13:37:45.049Z'
  content: '2026-12-27T08:00:47.072Z'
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
  - at: '2026-12-26T13:16:04Z'
    checked: {ac: [1, 2, 3, 4]}
  - at: '2026-12-26T13:37:45Z'
    from: In Progress
    status: In Review
  - at: '2026-12-26T22:23:50Z'
    checked: {ac: [5]}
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
- [x] #1 Host test on the real code, first red on the old code: while an upload attempt hangs until its time limit, at 19 records a minute, no record is lost as long as the buffer has room
- [x] #2 A staging slot is freed only when its record is in the ring, or when the loss is counted. Host test, first red on the old code: with the ring busy at the moment of storing, the record is still there afterwards
- [x] #3 The capture points still wait no longer than 10 ms (ADR-302 decision 7)
- [x] #4 Static RAM does not grow. When a new task is made, its stack is shown to be in PSRAM, or the notes say what the gateway does when that fails
- [x] #5 Bench: a failure of about 3 minutes loses no record: dropped stays 0 and no record number is missing at the collection point
- [ ] #6 Free memory and largest block during a hanging upload, and the image size, are measured against the build before it; python evaluate.py --quick shows no new FAIL
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. ADR-417. 2. A task of its own moves records from staging into the ring; a slot is freed only when its record is stored or its loss is counted. 3. Host test on the real functions, red on the old code. 4. Bench with a stand-in collection point that hangs for 3 minutes.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Decision: ADR-417, accepted by Robert on 2026-12-26.

Commit 8851f2fcc, beta.983. Criteria 1 and 2: tests/test_telemetry_staging_no_loss_3890.py runs the real functions, 8 of 8 green; on beta.944 it is red: 10 records made during the hanging upload, 6 lost. With a busy ring both records are still there afterwards.

Criterion 3, read in the code: the seven capture points still ask for the lock with the same limit of 10 ms, and their number did not change. The new task holds that lock only to choose and to free a slot.

Criterion 4: static RAM did not grow. The stack of the new task (4096 B) is only asked for in PSRAM. When that fails there is no new task and the upload task empties staging as before, so a hanging upload can then still cost records; the test covers that path, telnet says so and store_stack_free is 0.

Not shown on a unit: the trial with a stand-in collection point was called off on 2026-12-26 13:09, because the only bench unit with PSRAM takes part in remote telemetry with a setting that is Robert's. Criterion 5 and the memory part of criterion 6 stay open.

Size of the build of beta.985 (862f2dc02) against beta.981, the four telemetry tasks together: image 2366928 B, 784 B more; static RAM 221004 B, 8 B less (limit 221020 B). evaluate.py --quick: 0 FAIL.

Test results: OTGW-field-data/_evidence/telemetry-rc3/tests.log

Bench on the unit with PSRAM, 2.0.0-beta.985+862f2dc, 15.5 minutes with the built-in replay, against beta.949 under the same load: 37 records stored, none missing, 38 uploads all HTTP 200, median 2.27 s (before 2.28 s), dropped, evicted, failed and refused_lost 0, no restart, 165 settings equal. store_stack_free 2944 B of 4096, store_max_us 38322 (an upper bound, waiting for the ring included). Free memory median 49084 B (before 49340), largest block 31732 B in both. No hanging upload was run. Field signal still needed: a named public beta that carries this code, and its remote telemetry read back.

Bench by otgw-bench-63 on an Original OTGW with an ESP32-S3 module and PSRAM, 2026-12-26 22:03 to 23:18, on trial build 2.0.0-beta.9899+05e860d (app sha256 7315a35749ebe24989e8ddaecfb6d473d81a6cc6389767d340bda545ed49d4fe). Its firmware code is that of RC3 (2.0.0-beta.999+e3f3b88); the differences are the version number, the switch that lets /telemetry.cfg set host and port, and one extra test certificate. The collection point was a stand-in server on the laptop, not the real one. The coordinator accepted this trial build as proof for this criterion (23:22). Criterion 5: the server hung for 3 minutes. dropped and evicted stayed 0 and no record number of that time is missing at the server; the first record was stored 2.7 minutes after the return. The waiting records went from 1 to 20 in those 3 minutes, more than the 4 staging slots. The old code was not run in this trial. Evidence: ledger of 2.0.0-beta.999+e3f3b88 (23:21) and OTGW-field-data/bench-63/389x-part2 (steps.out, report.txt, health.jsonl). otgw-docs counted the log of the stand-in server again: 179 records stored, none twice, one number missing in the whole run, and that is the record that was refused on purpose.  Limits: not the RC3 binary itself, not the real server, and about 2.4 records a minute stored over the run, so a unit with heavy traffic is not covered (TASK-3516 #6 and #10). The counter lost_cut (text cut inside a record) went up by about one in 8 minutes, before the trial on RC3 as well; it is no lost record and was not examined.

Criterion 6, measured in part and not ticked: during the hang free heap was 64520 to 67012 B and the largest block 31732 B (otgw-bench-63). Still missing: the comparison with the build before the fix, the image size, and evaluate.py for that comparison.

Waiver AC6 (Robert, interactive 08:57): "3489 en 3890" for "3890 #6 vergelijking met oude build ontheffen"

That was his answer of 2026-12-27 in the coordinator session. Only the comparison with the build before the fix is waived. The other parts of #6: during the hang free heap was 64520 to 67012 B and the largest block 31732 B; the image of beta.985 is 2366928 B, 784 B more than beta.981, for the four telemetry tasks together; evaluate.py --quick: 0 FAIL. #6 stays unticked. Risk that stays: how much memory the fix itself costs during a hanging upload is not known. Follow-up: none.
<!-- SECTION:NOTES:END -->
