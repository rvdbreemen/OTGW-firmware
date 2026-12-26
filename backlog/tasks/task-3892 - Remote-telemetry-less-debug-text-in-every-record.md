---
id: TASK-3892
title: 'Remote telemetry: less debug text in every record'
status: To Do
assignee:
  - '@otgw-heap'
created_date: '2026-12-26T10:52:44Z'
updated_date: '2026-12-26T11:15:07Z'
field_updated_at:
  content: '2026-12-26T11:15:07.986Z'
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
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Most of a remote telemetry record is debug text. According to an analysis passed on by the coordinator about 88 % of the decoded bytes is debug text, and a record is full after about 3 s. That was measured on beta.574; the present build has not been measured. Fewer bytes means fewer records and fewer uploads, so more room in the buffer during a failure.

Decision: Robert, typed in the coordinator session, 2026-12-26 11:46: "En ja, minder debug tekst, maar dat voor 2.0.0.", and 11:51: "Ja, debug tekst voor RC3." (the second one as passed on by the coordinator).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 First a measurement on the present build: which debug lines give how many bytes, over a named period and load. The table is in the notes, without a unit id or an address
- [ ] #2 The lines that are left out are listed with their share of the bytes and the reason
- [ ] #3 The lines that the analysis uses stay: SATTUNEH, errors, and the messages about uploads and lost records. The decoder and the analysis scripts still work on a new recording
- [ ] #4 Telnet still shows the same debug text as before
- [ ] #5 The same measurement before and after, under the same load: bytes and records a minute, with the spread
- [ ] #6 Static RAM and image size against the build before it; python evaluate.py --quick shows no new FAIL
- [ ] #7 MQTT traffic can still be debugged through remote telemetry alone. The notes show how, on a recording of the new build: which messages went out and came in, and which failed
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-26 otgw-docs, Robert, typed in the coordinator session, 12:11: "Ja, als het MQTT verkeer maar via Remote Telemetry debug baar blijft." The question was whether six lines about MQTT may leave the standard recording mode. According to the coordinator they are 89 % of the debug text in a record (measured by otgw-heap) and they stay visible on telnet. His condition is the new criterion.
<!-- SECTION:NOTES:END -->
