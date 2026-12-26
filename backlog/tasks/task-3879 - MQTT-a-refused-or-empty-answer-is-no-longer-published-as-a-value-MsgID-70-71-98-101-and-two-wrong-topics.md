---
id: TASK-3879
title: >-
  MQTT: a refused or empty answer is no longer published as a value (MsgID 70,
  71, 98, 101), and two wrong topics
status: In Progress
assignee:
  - '@otgw-heap'
created_date: '2026-12-25T23:01:40Z'
updated_date: '2026-12-26T17:38:27Z'
field_updated_at:
  status: '2026-12-26T17:38:27.242Z'
  assignee: '2026-12-26T17:38:27.242Z'
labels:
  - opentherm
  - mqtt
  - bug
milestone: 2.0.0
dependencies: []
references:
  - OTGW-field-data/_comms/audit_opentherm_2026-12-25.md
  - OTGW-field-data/_comms/opentherm-rc3-indeling_2026-12-25.md
priority: high
ordinal: 3835000
workflow_history:
  - at: '2026-12-25T23:01:44Z'
    status: To Do
  - at: '2026-12-26T17:38:27Z'
    from: To Do
    status: In Progress
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
On an ordinary boiler the answer to MsgID 70 is "Unknown-DataID". The firmware takes it as a status and publishes all ventilation flags as OFF. The same happens with 101. A Write-Ack without a meaningful value replaces the radio sensor status (98) and the stored ventilation setpoint (71). With PS=1 the values of MsgID 15 go to topics that no Home Assistant entity uses. The entity for the solar storage system type hangs under MsgID 113, although 103 publishes the value, so it does not appear for a system that only sends 103.

Robert, interactive in the coordinator session, 2026-12-25 23:48, on the question which findings of the OpenTherm audit go into RC3: "Hele voorstel". This task holds B1, B3, B7 and B10 of the audit. The text is by otgw-architect, who read the code on origin/dev 3da46a86e. Nothing has been run yet: the defects are found by reading, so criterion #1 is the proof that the defect exists.

Notes:
- Holds for the Original OTGW and the OTGW32: shared code.
- The request itself (Read-Data 70) still announces entities to Home Assistant, so not every empty ventilation entity disappears.
- One time stamp for both halves stays (C8 of the audit, after RC3).
- Not in this task: B2 (answers of the gateway itself), B4, B5 and B6.

Definition of done, next to the project default:
- The new or changed tests fail on the code before the fix and pass on the fix; both results are in the notes with the commit hash.
- All test files that cut code from the changed files are green, `python evaluate.py --quick` shows no new FAIL.
- Image size and static RAM before and after are in the notes.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Host test on the real decoder, first red on the old code: after the request 00460100 the answer 70460000 publishes no status of the ventilation unit, changes no stored value and does not move the time that the request set. The same for MsgID 101 and for MsgID 0.
- [ ] #2 A normal Read-Ack of 0, 70 and 101 publishes the same topics and values as before. The master half is taken only from a Read-Data, the slave half only from a Read-Ack.
- [ ] #3 Host test, first red on the old code: write 10620107 followed by D0620000 keeps the published sensor status; a Write-Ack with 0 on MsgID 71 keeps the stored setpoint in REST. Read-Ack of 77, 78 and 87 works as before.
- [ ] #4 Host test with a PS=1 line, first red on the old code: MsgID 15 is published on `MaxCapacityMinModLevel_hb_u8` and `_lb_u8`, the same topics as live. MsgID 48 and 49 keep `_value_hb` and `_value_lb`.
- [ ] #5 In the PS=1 path the source of the value is recorded for every value type, not only for f8.8.
- [ ] #6 The discovery row of `solar_storage_system_type` belongs to MsgID 103. A test compares the discovery rows of MsgID 70, 101 and 103 with the topics these IDs publish; it is red with the row at 113.
<!-- AC:END -->
