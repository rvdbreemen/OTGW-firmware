---
id: TASK-3879
title: >-
  MQTT: a refused or empty answer is no longer published as a value (MsgID 70,
  71, 98, 101), and two wrong topics
status: Done
assignee:
  - '@otgw-heap'
created_date: '2026-12-25T23:01:40Z'
updated_date: '2026-12-26T19:24:24Z'
field_updated_at:
  status: '2026-12-26T19:24:24.578Z'
  assignee: '2026-12-26T17:38:27.242Z'
  content: '2026-12-26T19:24:24.579Z'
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
  - at: '2026-12-26T18:10:29Z'
    checked: {ac: [1, 2, 3, 4, 5, 6]}
  - at: '2026-12-26T19:24:24Z'
    from: In Progress
    status: Done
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
- [x] #1 Host test on the real decoder, first red on the old code: after the request 00460100 the answer 70460000 publishes no status of the ventilation unit, changes no stored value and does not move the time that the request set. The same for MsgID 101 and for MsgID 0.
- [x] #2 A normal Read-Ack of 0, 70 and 101 publishes the same topics and values as before. The master half is taken only from a Read-Data, the slave half only from a Read-Ack.
- [x] #3 Host test, first red on the old code: write 10620107 followed by D0620000 keeps the published sensor status; a Write-Ack with 0 on MsgID 71 keeps the stored setpoint in REST. Read-Ack of 77, 78 and 87 works as before.
- [x] #4 Host test with a PS=1 line, first red on the old code: MsgID 15 is published on `MaxCapacityMinModLevel_hb_u8` and `_lb_u8`, the same topics as live. MsgID 48 and 49 keep `_value_hb` and `_value_lb`.
- [x] #5 In the PS=1 path the source of the value is recorded for every value type, not only for f8.8.
- [x] #6 The discovery row of `solar_storage_system_type` belongs to MsgID 103. A test compares the discovery rows of MsgID 70, 101 and 103 with the topics these IDs publish; it is red with the row at 113.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Host evidence on commit 03650eab7 (beta.1000), 2026-12-26: tests/test_ot_refused_answers_3879.py compiles the real decoder of OTGW-Core.ino. On dev 41bb67910 it gives 16 failures in 13 tests, on this commit all 13 pass. Criterion 1: test_refused_ventilation_status, test_refused_solar_status, test_refused_boiler_status and test_refusal_without_an_earlier_answer. Criterion 2: test_normal_status_exchange, which passes on the old code too. Criterion 3: test_write_ack_keeps_the_radio_sensor_status, test_write_ack_keeps_the_ventilation_setpoint and test_read_ack_of_the_ventilation_values. Criterion 4: test_summary_topics and test_summary_and_live_use_the_same_topics_for_15. Criterion 5: test_summary_records_the_source_of_every_type. Criterion 6: test_rows_match_the_publishing_decoder and test_index_finds_the_first_row.

101 further checks (test files that read the changed code, and evaluate.py --quick) are green, 18:20 to 19:09. Not covered: the PIC, a real broker, Home Assistant and a run on a gateway; the full test sweep did not run.

2026-12-26 otgw-heap, correction on the test evidence: the 101 green files were from tests/ only. Three files in test/host cut is_value_valid() out of OTGW-Core.ino and did not compile, because they missed the new helper isStatusMsgId(): test_boiler_unsupported_origin.py (found and repaired by otgw-dev-2, taken over from 978c7f1b1), test_dhw_water_meter.py and test_override_modlevel.py. After the repair all 18 files in test/host that read OTGW-Core, MQTTHaDiscovery or SATcycles are green, and so is tests/webui/graph-control-setpoint-source.test.mjs. The firmware sources are still those of 03650eab7. The comparison with an older revision (--old-rev) was not run again.

2026-12-26 bench by otgw-bench-tester on .76 (OTGW32, simulated boiler), 2.0.0-beta.1000+03650ea, PASS. The same replay on RC3 (999+e3f3b88) shows the fault. MQTT, 10.7 rounds: RC3 changes status_vh_slave 22 times between real bits and all off, and the sensor index between 1 and 0; beta.1000 keeps every value. REST MsgID 71, read every second after a restart, 7.4 rounds: 0 until the first real answer at 9 s, then 69 times 50 and never 0 again; RC3 gave 28 times 0 and 2 times 50. The discovery of solar_storage_system_type arrives during the replay; on RC3 not in the same 2 minutes.

Ordinary traffic, 3 minutes per build: all shared topics have the same values. Soak 15 minutes with a page open: 0 missed answers, lowest free memory 90296 B; at rest 116960 to 117588 B, as on RC3. Not tested: a real boiler or ventilation unit that refuses, and the summary mode PS=1 on a unit (host test only). Evidence: OTGW-field-data/bench-76/2026-12-26/1000/ and the ledgers of 999 and 1000.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
A refused or empty OpenTherm answer is no longer published as a value (2.0.0-beta.1000, 03650eab7). #1: tests/test_ot_refused_answers_3879.py on the real decoder, 16 failures on 41bb67910 and 13 of 13 green on the fix; also on .76. #2: same test, and 3 minutes of ordinary traffic on .76 with equal values. #3: same test; on .76 the sensor status and REST MsgID 71 keep their value (RC3: 0 again after each confirmation). #4 and #5: same test with a PS=1 line, host only. #6: same test on the discovery rows; on .76 the discovery of solar_storage_system_type arrives. Bench .76 PASS with a soak of 15 minutes. Breaking: two MQTT topics of PS=1 have a new name, in BREAKING_CHANGES.md. Not tested: a real boiler or ventilation unit that refuses, PS=1 on a unit. Follow-up: none. Waivers: none.
<!-- SECTION:FINAL_SUMMARY:END -->
