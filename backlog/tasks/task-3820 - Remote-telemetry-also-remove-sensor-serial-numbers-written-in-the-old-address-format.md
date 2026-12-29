---
id: TASK-3820
title: >-
  Remote telemetry: also remove sensor serial numbers written in the old address
  format
status: In Review
assignee:
  - '@otgw-dev'
created_date: '2026-12-25T23:28:56Z'
updated_date: '2026-12-29T20:11:13Z'
field_updated_at:
  status: '2026-12-27T05:41:48.445Z'
  content: '2026-12-29T20:11:13.157Z'
labels:
  - remote-telemetry
  - privacy
milestone: 2.0.0
dependencies: []
ordinal: 3776000
workflow_history:
  - at: '2026-12-25T23:28:57Z'
    status: In Progress
  - at: '2026-12-27T05:40:21Z'
    checked: {ac: [1, 2, 3]}
  - at: '2026-12-27T05:41:48Z'
    from: In Progress
    status: In Review
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
With the setting "Legacy topic format" for wired temperature sensors on, getDallasAddress() (sensors_ext.ino:536) writes a short number of 8 or 9 characters. The telemetry filter recognises numbers of 12 and 16 characters only, so the short number stays readable. It concerns only a gateway with remote telemetry on, a wired temperature sensor, and that setting on (off by default). The short number holds only a part of the serial number.

Robert, through the coordinator: "Ja, als de test rood is" for this task, and on 2026-12-25, 07:40 "In 2.0.0 (Recommended)" for the milestone. The test is red, see below.

Evidence, 2026-12-25 04:30: the real getDallasAddress() and the real diagScrubAll() of 9a29d9555, with three invented sensors in one diagnostic line. New format (16 characters): removed, 3 of 3. Old format (9 characters): stays readable, 3 of 3; two of them hold letters, one has digits only. Test and output: OTGW-field-data/_comms/tests-after-rc2-20261224/test_old_sensor_format_not_masked.py and result-old-sensor-format-2026-12-25.txt.

Not tested when this task was written: the MQTT topic and the MQTT value; a real gateway; whether any gateway in the field has all three settings on.

The approach of the repair: a pattern for 8 or 9 characters is not possible, because counters and time stamps have the same length (criterion 2). So the filter makes the short number of every sensor that was found, also when the setting is off, and removes that.

Known gap that stays: the short number of a sensor that was not found at the last search looks like any other number and stays readable, for example in a label that was saved earlier.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Host test on the real getDallasAddress() and the real filter: a number in the old format is removed from a diagnostic line, an MQTT topic and an MQTT value. Red on the old code, green on the fix.
- [x] #2 Ordinary words, counters and time stamps of the same length stay readable (host test).
- [x] #3 docs/telemetry/field-list.md says what the filter does after the change; the consent text and its version do not change.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-25, otgw-dev, beta.929. Host tests: test_remote_telemetry_short_sensor_number_3820.py 14 green, test_remote_telemetry_digit_serials_3793.py 11 green, test_remote_telemetry_location_leak.py 44 green, test_remote_telemetry_no_addresses.py 8 green. On the code before it 9 tests of the first file are red, by assertion and without an error. Size, from one measuring build of these seven changes together, directly on beta.895+ede7828, on 2026-12-25 (never flashed): image 2364160 B against 2361392 B (+2768 B), static RAM 224292 B against 224280 B (+12 B). This task: no static RAM and about 150 B of the image. The figure per task is an estimate from function sizes and texts, not a measurement. Not shown on a real gateway. No tick in this note.

Evidence per criterion, 2026-12-27, collected by otgw-dev-2 and checked in the files by otgw-docs. #1: tests/test_remote_telemetry_short_sensor_number_3820.py compiles the real getDallasAddress() and the real filter; it covers a debug line, an MQTT topic, an MQTT value, a Home Assistant config and a request body. Old code: red (OTGW-field-data/_comms/rc3-net-20261225/results/r1/wt-rc3-net_old3820.txt). New code: 14 of 14 green on f07e5796e (OTGW-field-data/_evidence/rc4-full/result.txt). #2: test_words_counters_and_time_stamps_of_the_same_length, in the same green run. #3: commit 5ff758e77 changes three lines of docs/telemetry/field-list.md; CONSENT_VER_CURRENT is 1 before that commit and on dev, and the commit does not touch the consent text.

Limit, also in field-list.md: the short number of a sensor that is no longer connected stays readable.

In Review, 2026-12-27, on the decision of the coordinator (06:44). Not proven: that a real gateway with a wired sensor and the old address format sends its text without the number. There are only host tests on the real code. No signal from the field was read back.

2026-12-29 otgw-docs: TASK-3827 (legacy topic format short-address mask) was closed as duplicate of this task (carrier); no separate work.
<!-- SECTION:NOTES:END -->
