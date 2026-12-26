---
id: TASK-3895
title: 'Remote telemetry: no waiting time of the upload is longer than 10 minutes'
status: Done
assignee:
  - '@otgw-heap'
created_date: '2026-12-26T11:24:54Z'
updated_date: '2026-12-26T22:55:57Z'
field_updated_at:
  status: '2026-12-26T22:55:57.093Z'
  assignee: '2026-12-26T11:41:16.758Z'
  content: '2026-12-26T22:55:57.093Z'
labels:
  - firmware
  - telemetry
milestone: 2.0.0
dependencies:
  - TASK-3893
priority: medium
ordinal: 3851000
workflow_history:
  - at: '2026-12-26T11:25:03Z'
    status: To Do
  - at: '2026-12-26T13:14:58Z'
    from: To Do
    status: In Progress
  - at: '2026-12-26T13:16:21Z'
    checked: {ac: [1, 2, 3, 4, 6]}
  - at: '2026-12-26T13:37:56Z'
    from: In Progress
    status: In Review
  - at: '2026-12-26T22:23:57Z'
    checked: {ac: [5]}
  - at: '2026-12-26T22:55:57Z'
    from: In Review
    status: Done
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
When the collection point does not answer, a gateway waits longer after every failed attempt. ADR-353 rule 1 lets that wait grow to half the time that fits in the buffer, between 15 minutes and 4 hours. After a long failure it can take that long before the data flows again.

What it becomes: at most 10 minutes, also when the server gives no answer at all.

Decision of Robert, typed in the coordinator session, 2026-12-26:
- 12:14, about a refused record: "Maximale wachttijd is 10min. Anders kan het teveel oplopen."
- 12:22, on the question whether that maximum also holds when the server does not answer: "Ja Max 10min." The coordinator had told him that this turns back his own decision of 2026-12-17 (up to 4 hours), and advised to do it after RC3.
- 12:39, on the question whether this task goes to 2.0.1: "Taak 3895 MOET mee met RC3."

The question was about a server that does not answer. The coordinator reads the answer as: every waiting time of the upload. That also covers the cases that now wait up to 15 minutes: 401, 403, 409 and a gateway that is blocked or paused on the server (RemoteTelemetryPolicy.h, BACKOFF_MAX_MS and BACKOFF_PAUSE_MAX_MS). The ADR has to name these cases, so that Robert sees them when he accepts it.

The waits after a refused record (HTTP 400) are in TASK-3893, before RC3.

What it costs, as the coordinator told Robert: in a long failure every gateway tries 6 to 12 times an hour.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 An ADR that amends ADR-353 rules 1, 2 and 9 is accepted by Robert. It lists every waiting time of the upload with its new maximum, the cases that wait 15 minutes today included, and says what happens with a longer Retry-After of the server
- [x] #2 Host test on the real functions, first red on the old code: after any number of failed attempts, and for every outcome, the wait is never longer than 10 minutes
- [x] #3 The spread between gateways stays: the wait still differs per gateway. The simulation of ADR-353 with 100 gateways that recover at the same moment is run again with the new maximum, and the figures are in the notes
- [x] #4 No unsent record is given up because of the shorter wait. Host test
- [x] #5 Bench: a failure of the collection point that is longer than the old first waits; the time between the return of the server and the first stored record is at most 10 minutes and is in the notes
- [x] #6 python evaluate.py --quick shows no new FAIL; the image size and the static RAM are in the notes
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. ADR-419. 2. One maximum of 10 minutes for every reason, and the regular check every 10 minutes; the measurement of how fast the buffer fills goes away. 3. Host test on the real functions, red on the code before. 4. Simulation of 100 gateways with the old and the new maximum. 5. Bench with a stand-in collection point.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-26 otgw-docs, for #1: Robert typed in the coordinator session at 12:47: "Accept ADR 419. En taak 3895 klopt met 10min." ADR-419 is the ADR of this task. #1 is ticked when ADR-419 is on dev with status Accepted.

Decision: ADR-419, accepted by Robert, typed on 2026-12-26 at 12:47: "Accept ADR 419. En taak 3895 klopt met 10min." The regular check goes from 15 to 10 minutes too.

Limit of criterion 4: the host test makes records in the first twelve minutes of a silence of four hours. It shows that waiting shorter costs no record. Records that a full buffer pushes out are not part of it.

Commit 862f2dc02, beta.985. Criterion 2: tests/test_remote_telemetry_backoff_cap.py on the real functions, nine reasons with 40 failures each, green; on the code before it (beta.984) it is red with a wait of 3339 s.

Criterion 3: tests/test_remote_telemetry_prng.py and the backoff tests show that the wait still differs per gateway. Simulation of 100 gateways, 20 seed sets, uploads in the busiest 60 s, ceiling 2900. After 30 minutes without the server: before 2411 to 2416, now 2417 to 2427. After 4 hours: before 2411 to 2415, now 2417 to 2424. Cold start: before 1957 to 1966, now 1956 to 1965. Logins of one gateway in one minute after a failure: before 1, now 2. The time to send all waiting records after 30 minutes: before 222 to 233 minutes, now 136 to 144. After 4 hours the simulation ends before that point, so there is no value.

Criterion 4: the same test keeps the server silent for four hours; every record made in the first twelve minutes is stored afterwards, in order. The first record arrives 2.9 to 5.2 minutes after the return of the server.

Not shown on a unit: the trial with a stand-in collection point was called off on 2026-12-26 13:09, because the only bench unit with PSRAM takes part in remote telemetry with a setting that is Robert's. Criterion 5 stays open.

Size of the build of beta.985 (862f2dc02) against beta.981, the four telemetry tasks together: image 2366928 B, 784 B more; static RAM 221004 B, 8 B less (limit 221020 B). evaluate.py --quick: 0 FAIL.

Test results: OTGW-field-data/_evidence/telemetry-rc3/tests.log

Bench on the unit with PSRAM, 2.0.0-beta.985+862f2dc, 15.5 minutes with the built-in replay, against beta.949 under the same load: 37 records stored, none missing, 38 uploads all HTTP 200, median 2.27 s (before 2.28 s), dropped, evicted, failed and refused_lost 0, no restart, 165 settings equal. No failure of the collection point happened. Field signal still needed: a named public beta that carries this code, and its remote telemetry read back.

Bench by otgw-bench-63 on an Original OTGW with an ESP32-S3 module and PSRAM, 2026-12-26 22:03 to 23:18, on trial build 2.0.0-beta.9899+05e860d (app sha256 7315a35749ebe24989e8ddaecfb6d473d81a6cc6389767d340bda545ed49d4fe). Its firmware code is that of RC3 (2.0.0-beta.999+e3f3b88); the differences are the version number, the switch that lets /telemetry.cfg set host and port, and one extra test certificate. The collection point was a stand-in server on the laptop, not the real one. The coordinator accepted this trial build as proof for this criterion (23:22). Criterion 5: the server was dead for 35 minutes. Seven attempts, with waits of 0.6, 1.1, 3.7, 7.2, 8.5 and 9.7 minutes between them. The first record was stored 4.4 minutes after the return of the server; 85 waiting records were stored in 3.5 minutes and none is missing. Evidence: ledger of 2.0.0-beta.999+e3f3b88 (23:21) and OTGW-field-data/bench-63/389x-part2 (steps.out, report.txt, health.jsonl). otgw-docs counted the log of the stand-in server again: 179 records stored, none twice, one number missing in the whole run, and that is the record that was refused on purpose.  Limits: not the RC3 binary itself, not the real server, and about 2.4 records a minute stored over the run, so a unit with heavy traffic is not covered (TASK-3516 #6 and #10). The counter lost_cut (text cut inside a record) went up by about one in 8 minutes, before the trial on RC3 as well; it is no lost record and was not examined.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
No wait of the remote telemetry upload is longer than 10 minutes, whatever the reason. Commit 862f2dc02 (beta.985), public in RC3 (v2.0.0-beta.999). #1: ADR-419, Accepted by Robert on 2026-12-26, 12:47. #2: tests/test_remote_telemetry_backoff_cap.py on the real functions, nine reasons, 4 of 4 green on dev 38fa0b5e7; red on the code before it with a wait of 3339 s (_evidence/telemetry-rc3/tests.log). #3: tests/test_remote_telemetry_prng.py 6 of 6 green on dev; the figures of the simulation with 100 gateways are in the notes and were not run again for this summary. #4: four hours of silence in the same test, no record given up; records that a full buffer pushes out are not part of it. #5: bench on an Original OTGW with an ESP32-S3 module and PSRAM: server dead for 35 minutes, longest wait 9.7 minutes, first record stored 4.4 minutes after its return, nothing missing (bench-63/389x-part2). #6: evaluate.py --quick on dev 38fa0b5e7: 0 failed; image size and static RAM are in the notes. Limits of the bench: a trial build with the code of RC3, not the RC3 binary; a stand-in server, not the real collection point; one unit with about 2.4 records a minute, no heavy traffic (TASK-3516 #6 and #10 stay open for that). Evidence of the runs on dev: OTGW-field-data/_evidence/docs-done-38fa0b5e7.
<!-- SECTION:FINAL_SUMMARY:END -->
