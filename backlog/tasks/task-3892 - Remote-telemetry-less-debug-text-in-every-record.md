---
id: TASK-3892
title: 'Remote telemetry: less debug text in every record'
status: In Progress
assignee:
  - '@otgw-heap'
created_date: '2026-12-26T10:52:44Z'
updated_date: '2026-12-26T13:16:27Z'
field_updated_at:
  status: '2026-12-26T12:58:19.444Z'
  content: '2026-12-26T13:16:27.899Z'
labels:
  - firmware
  - telemetry
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 3848000
workflow_history:
  - at: '2026-12-26T10:52:47Z'
    status: To Do
  - at: '2026-12-26T12:58:19Z'
    from: To Do
    status: In Progress
  - at: '2026-12-26T13:16:27Z'
    checked: {ac: [2, 6]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Most of a remote telemetry record is debug text. According to an analysis passed on by the coordinator about 88 % of the decoded bytes is debug text, and a record is full after about 3 s. That was measured on beta.574; the present build has not been measured. Fewer bytes means fewer records and fewer uploads, so more room in the buffer during a failure.

Decision: Robert, typed in the coordinator session, 2026-12-26 11:46: "En ja, minder debug tekst, maar dat voor 2.0.0.", and 11:51: "Ja, debug tekst voor RC3." (the second one as passed on by the coordinator).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 First a measurement on the present build: which debug lines give how many bytes, over a named period and load. The table is in the notes, without a unit id or an address
- [x] #2 The lines that are left out are listed with their share of the bytes and the reason
- [ ] #3 The lines that the analysis uses stay: SATTUNEH, errors, and the messages about uploads and lost records. The decoder and the analysis scripts still work on a new recording
- [ ] #4 Telnet still shows the same debug text as before
- [ ] #5 The same measurement before and after, under the same load: bytes and records a minute, with the spread
- [x] #6 Static RAM and image size against the build before it; python evaluate.py --quick shows no new FAIL
- [ ] #7 MQTT traffic can still be debugged through remote telemetry alone. The notes show how, on a recording of the new build: which messages went out and came in, and which failed
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Measure on recordings which debug lines fill a record. 2. Leave the lines about the MQTT publication decision out of the record and keep them on telnet. 3. Host test, red on the old code. 4. The same measurement on a unit before and after, and a recording of the new build with a failed publish in it.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-26 otgw-docs, Robert, typed in the coordinator session, 12:11: "Ja, als het MQTT verkeer maar via Remote Telemetry debug baar blijft." The question was whether six lines about MQTT may leave the standard recording mode. According to the coordinator they are 89 % of the debug text in a record (measured by otgw-heap) and they stay visible on telnet. His condition is the new criterion.

Decisions: Robert, 2026-11-20, chose the full mode as the default (TASK-2901). Robert, 2026-12-26 11:46 and 11:51: less debug text, for RC3. 12:11, on leaving out the MQTT gate lines: "2. Ja, als het MQTT verkeer maar via Remote Telemetry debug baar blijft."

Criterion 1, measured on recordings that were already there, not yet on the present build. Beta.823, 512 minutes, 3667 records, 7.16 records a minute, 2120 B a record before and 973 B after compression: debug text 78.5 %, events 16.7 %, SAT 0.8 %, the rest 4.1 %. Beta.750, 71 minutes, 662 records, 9.30 records a minute: debug text 82.7 %. The recordings of beta.861 hold only 19 records and are not used.

Criterion 2, share of the debug bytes on beta.823: value gate decision 53.8 % (99.7 lines a minute), status_master 7.7 %, status_slave 7.7 %, value handed on to the status gates 7.5 %, nothing published 6.5 %, status bit 6.1 %. Together 89 %, on beta.750 also 89 %. Reason: each line only tells why a value was or was not published. Everything else stays.

Why they were in every record: a prerelease build switches the MQTT gate debug on by itself, and the lines were written with the plain debug macro, so the mask of the recorder did not stop them.

Criterion 7, on a recording of beta.823, so before the change: 4004 records in 555 minutes hold 49194 published messages (88.7 a minute, 372 topics), 126 incoming messages and 2 connection changes. These are events and do not depend on debug text. A publish that fails gives an error line, and that line stays. Not in the record, now and before: discovery messages. No longer in the record: the reason why a value was not published; that comes back per gateway with mode full in its device record. The recording of the new build is still to be made.

Commit a93709c66, beta.982. The host test is red on beta.944 and green on the new code: tests/test_telemetry_mqttgate_not_recorded_3892.py, 7 of 7.

Size of the build of beta.985 (862f2dc02) against beta.981, the four telemetry tasks together: image 2366928 B, 784 B more; static RAM 221004 B, 8 B less (limit 221020 B). evaluate.py --quick: 0 FAIL.

Test results: OTGW-field-data/_evidence/telemetry-rc3/tests.log
<!-- SECTION:NOTES:END -->
