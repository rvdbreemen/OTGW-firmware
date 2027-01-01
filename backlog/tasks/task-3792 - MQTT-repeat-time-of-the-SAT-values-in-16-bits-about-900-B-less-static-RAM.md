---
id: TASK-3792
title: 'MQTT: repeat time of the SAT values in 16 bits, about 900 B less static RAM'
status: In Progress
assignee:
  - '@claude-dev-2'
created_date: '2026-12-23T23:50:51Z'
updated_date: '2027-01-01T16:06:37Z'
field_updated_at:
  status: '2027-01-01T12:37:05.965Z'
  content: '2027-01-01T16:06:37.290Z'
labels:
  - heap
  - mqtt
  - sat
milestone: 2.1.0
dependencies: []
references:
  - TASK-3765
  - TASK-3705
  - TASK-3741
  - ADR-111
priority: low
ordinal: 3748000
workflow_history:
  - at: '2026-12-23T23:50:52Z'
    status: To Do
  - at: '2027-01-01T12:37:05Z'
    from: To Do
    status: In Progress
  - at: '2027-01-01T12:52:17Z'
    checked: {ac: [2, 3, 4, 5]}
  - at: '2027-01-01T13:41:38Z'
    checked: {ac: [1, 6, 7, 9]}
  - at: '2027-01-01T16:06:37Z'
    checked: {ac: [8]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Each SAT value on MQTT has a small record with its last value and the time of its next repeat. That time takes 32 bits; the repeat is at most 11 minutes away, so whole seconds in 16 bits are enough. 225 records go from 2872 B to 1972 B: 900 B less. Number and present size were measured in the elf of beta.777 by the SAT session; the size after is calculated, not built.

Robert, interactive 2026-12-23, answered 23:37 (coordinator session): "Ja, na RC2 (Recommended)". Built after RC2; earlier only if TASK-3741 slips. Interactive 2026-12-24, between 00:12 and 00:14 (SAT session), on whether it goes ahead when TASK-3741 fails or slips: "Ja, sowieso doen", so also when TASK-3741 succeeds. ADR-384 holds the rule; Robert accepted it interactive on 2026-12-24 (2026-12-23 23:15 UTC): "Accepteren (Recommended)".

Source: OTGW-field-data/_comms/plan-mqtt-repeat-16bit_2026-12-23.md (local). Owner: the SAT session.

Overlap: TASK-3765 names smaller publish records of SAT topics too (1296 B). The time in the SAT records is done here and not there; do not count the saving twice. TASK-3705 changes the same functions: do this before or after it, never next to it.

For the user nothing changes: an unchanged value is still repeated after 7 to 11 minutes and a changed value goes out at once. No topic, payload or setting changes, and nothing in how SAT controls the boiler.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The code follows ADR-384 (Accepted), which amends ADR-111; where a measurement shows something else, a new ADR says so before the push.
- [x] #2 Host test with the real helpers: an unchanged value repeats after 7 to 11 minutes, also across the wrap of the 16-bit time after 18.2 hours.
- [x] #3 Host test: a record that was not looked at for 10, 18.3, 20 and 40 hours repeats within 11 minutes after it is looked at again. The same test is red with a signed 16-bit difference.
- [x] #4 Host test: a computed time of 0 does not count as never published.
- [x] #5 static_assert on the size of the four records: 8, 8, 4 and 28 B.
- [x] #6 scripts/check_static_ram.py before and after on the same commit base shows the saving, and the baseline is lowered in the same change.
- [x] #7 scripts/check_static_ram.py passes: static internal RAM is at most 241843 B and not above the baseline in force at that moment.
- [x] #8 Bench: one hour of MQTT with the repeat times of a few unchanged topics between 7 and 11 minutes.
- [x] #9 python evaluate.py --quick shows no new FAIL and the affected host tests pass.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. SATmqttPublish.h: the repeat time of the four records to 16 bits in whole seconds, with a static_assert per size. 2. SATmqttPublish.cpp: one due check and one plan function for all nine typed helpers, by the rule of ADR-384. The JSON blobs keep 32 bits. 3. Host test with the real helpers and three mutants; the size test red on the old code. 4. evaluate.py, prerelease bump, commit. 5. Count the records in the elf of the dev build b6d2736ce, write the expected saving down, then one build and check_static_ram.py before and after; lower the baseline in the same change. 6. One hour of MQTT on a bench unit.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-26 otgw-docs: moved from milestone 2.0.0 to 2.0.1, with the fixed list for RC3. Robert, interactive in the BlueFlame session, 2026-12-26 between 09:32 and 09:51, passed on by the coordinator: "Akkoord met de lijst". This replaces the choice of 2026-12-24 to build the memory tasks before the stable 2.0.0.

2026-12-29 otgw-docs: moved out of 2.0.1 to 2.0.2 (moved out of 2.0.1 to keep it a minor, Robert 2026-12-29). Not quick per otgw-dev-4 (needs spec/ADR or memory bench); moved to keep 2.0.1 a minor.

2027-01-01 10:24 OMP-Coordinator: assigned to Claude-dev-2 (after build 4, before TASK-3986; 2.1.0; ADR-384 Accepted; ~900 B).

2027-01-01 13:35 Claude-dev-2: claimed. Lane claude-3792 from dev 504725788. Code and tests were written during the bench window of TASK-3920, when nothing could run; the tests run now. Before number for criterion 6: dev b6d2736ce, 198632 B static internal RAM (limit 198576 B); src, scripts and platformio.ini are the same there and on this base.

2027-01-01 13:52 Claude-dev-2: code and tests done. Evidence of criteria 2 to 5: tests/test_sat_mqtt_repeat_16bits_3792.py (real helpers from SATmqttPublish.cpp, compiled with cl): 7 tests OK. It checks every typed helper: a repeat after 7 to 11 minutes, also over the wrap at 65536 s; a record left alone for 10, 18.3, 20 and 40 hours repeats within 11 minutes; a computed time of 0 is not taken for never published.

Red where it should be: with a signed 16-bit difference the 10 hours case fails; without the step from 0 to 1 the two planned-0 cases fail; with the limit one second too low its case fails. The size test (test_sat_mqtt_state.test_shadow_sizes) is red on dev 504725788 and green now. The repeat times themselves were right in the old 32-bit code, so those cases are not red there.

Also green, one at a time: test_sat_mqtt_state 33, test_mqtt_refused_retry_3705 9, test_timers_unread_for_weeks 9, test_mqtt_pacer 20, test_sat_tune_steps_mqtt_3508 10, test_sat_consumption 10, test_sat_weather_location_mqtt_3016 8. evaluate.py --quick: 0 failed. 19 more SAT and MQTT tests still have to run.

Expected saving, written down before the build (criterion 6): 228 records in the elf of b6d2736ce (106 float, 44 int, 59 bool, 19 string), 4 B less in each, is 912 B. Static internal RAM from 198632 B to about 197720 B. Not built yet.

2027-01-01 14:41 Claude-dev-2: built. Commit 21b9378d2, version 2.0.5-beta.8+21b9378, esp32-combo, 13:56 to 14:08. Files: OTGW-field-data/_builds/2.0.5-beta.8+21b9378 (.ino.bin 2323856 B, sha256 eebda32062f7), ledger line in _builds/2.0.5-beta.8+21b9378.md.

Criteria 6 and 7: scripts/check_static_ram.py gives 198632 B for the build of dev b6d2736ce and 197720 B for this one: 912 B less, exactly the number written down before the build. Both builds have the same src, scripts and platformio.ini, apart from this change. The app image is 48 B larger. The baseline is now exactly 197720 B; with it this build passes and the build before it fails with +912 B. By symbol: _evidence/task-3792/size-vs-before.txt.

Criterion 1: read against ADR-384, points 1 to 6 and the contract. All four typed helpers use satRepeatDue(), the longest wait comes from SAT_HEARTBEAT_MAX_MS, there is no signed difference, and the JSON messages keep their own 32-bit helpers. No measurement says something else, so no new ADR.

Criterion 9: 29 test files pass, one at a time with cl: the 8 above, 19 more SAT, BLE and MQTT files, and the two that use the static RAM check. Two of them skip one test each (test_sat_curve_selftune, test_pad_capture_gate_3651). evaluate.py --quick: 129 checks, 0 failed.

Open: criterion 8, one hour of MQTT on .63 by OMP-bench-tester, first 2.0.4 and then this build. Not to be seen in an hour: the wrap after 18.2 hours, which rests on the host test.

2027-01-01 17:06, Claude-dev-2: criterion 8 measured by OMP-bench-tester on an Original OTGW (.63) with 2.0.5-beta.8+21b9378, sha256 eebda32062f7, 76.9 minutes of MQTT from 15:47. I counted the raw record again with a script of my own: 142 SAT topics whose value did not change, 1036 repeats, median 9.0 minutes. 114 of the 142 topics have at least 4 repeats and all of them between 7 and 11 minutes. 29 repeats came 660 to 662 s after the one before: the planned time is looked at once per control tick. Version 2.0.4 on the same unit had 74 above 660 s, the longest 692 s.

The script of the bench says RED, because of two repeats that came after 5.5 and 6.0 minutes: pwm_last_ignited and pwm_last_ignition_delay_s. I do not count them as a fault. All five topics of the last closed PWM phase came out together for the first time at 565 s in the record; they have no message before the first phase after a start is closed. After a first message the firmware takes a random time of 0 to 11 minutes on purpose (SAT_BOOT_SCATTER_MAX_MS, satNextRepeatS(true)), and the code before this change did the same. The bench script took for granted that no first repeat was in the record. Two other repeats came at 419.5 s, because the time is now kept in whole seconds.

Not shown on a unit: the wrap of the 16-bit time after 18.2 hours and a record that nobody looked at for hours. The host tests of criteria 2 and 3 cover both. Evidence: OTGW-field-data/bench-3792-ac8/ (new-beta.8.local.txt, old-2.0.4.local.txt, new-beta.8-analysis.txt, run.log) and OTGW-field-data/_evidence/task-3792/ac8-recount.txt.
<!-- SECTION:NOTES:END -->
