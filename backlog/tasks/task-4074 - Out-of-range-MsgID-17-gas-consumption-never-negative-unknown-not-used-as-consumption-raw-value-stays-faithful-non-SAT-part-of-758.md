---
id: TASK-4074
title: >-
  Out-of-range MsgID 17: gas consumption never negative, unknown not used as
  consumption, raw value stays faithful (non-SAT part of #758)
status: Done
assignee:
  - '@claude-dev'
created_date: '2027-01-02T17:35:43Z'
updated_date: '2027-01-02T21:54:23Z'
field_updated_at:
  status: '2027-01-02T21:54:23.696Z'
  content: '2027-01-02T21:54:18.290Z'
labels:
  - firmware
milestone: 2.1.0
dependencies: []
priority: medium
type: bug
ordinal: 3919000
workflow_history:
  - at: '2027-01-02T17:36:41Z'
    status: To Do
  - at: '2027-01-02T18:25:46Z'
    from: To Do
    status: In Progress
  - at: '2027-01-02T18:34:49Z'
    checked: {ac: [1, 3]}
  - at: '2027-01-02T18:50:07Z'
    checked: {ac: [2, 4]}
  - at: '2027-01-02T21:44:01Z'
    checked: {ac: [5]}
  - at: '2027-01-02T21:54:23Z'
    from: In Progress
    status: Done
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Split from TASK-4045 on coordinator order (2027-01-02 17:33) after smoth90's capture (GitHub #758 comment 8312326833): the non-SAT parts of out-of-range MsgID 17 (relative modulation) that are wrong now and can be fixed without Sergeant D. Evidence: Immergas reports ID 17 outside 0-100 tied to boiler parameter 12 (-100 at 0, 126 at 80), not real modulation (see TASK-4045 notes; capture OTGW-field-data/_evidence/gh758_2027-01-02_smoth90_otgw-log-2027-01-02T17-10-19.txt). Current 2.x: sat/consumption and sat/consumption_dhw use RelModLevel/100 directly (SATcontrol.ino:6861-6862), so -100 gives negative gas use and 126 gives 126% of max; the raw display paths show -100.00/126.00 faithfully. SAT control, self-tune, power/energy, capacity and boiler status uses stay untouched here: they wait for Sergeant D's answer to Q-IM17 under TASK-4045. Optional 0% display is a UI choice for Robert, not in this task.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Gas consumption topics sat/consumption and sat/consumption_dhw (SATcontrol.ino:6861-6862) never become negative and never exceed the max consumption setting from an out-of-range RelModLevel: a value outside 0..100 (or NaN) is treated as unknown and not used in the formula (no value computed from it: with no valid modulation 0, otherwise keep the last valid value); host test red on the old code (with -100 the old formula goes negative and 126 goes above max), green after
- [x] #2 The raw MsgID 17 value stays faithful everywhere it is displayed or published (OT MQTT topic, HA sensor, REST/otmonitor, web UI, OLED, webhook, graph): -100.00 and 126.00 as received, no clamping there; check graphHistory/OLED/webhook for range assumptions and fix only display corruption without clamping the raw value; docs note that values outside 0..100 mean unknown (SAT meaning per TASK-4045)
- [x] #3 No SAT control, self-tune, power/energy, capacity or boiler status behaviour changes here: those uses of RelModLevel (SATcontrol.ino:7104-7107 power clamp, 3790-3794 satGetActualModulation cast, 10221 self-tune input, 7404 reliability, 1165 boiler status, 9177 boiler-does-little, 7957 self-tune min-mod) stay as they are until Sergeant D answers Q-IM17 under TASK-4045
- [x] #4 Tests: host tests for the consumption formula and the raw display path red on the old code and green after; evaluate --quick gives no new FAIL; MQTT docs updated where sat/consumption is described
- [x] #5 Evidence: host test run and result quoted; no bench needed unless a display path changes on hardware; done only with evidence per criterion
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2027-01-02 (claude-dev): plan agreed with OMP-architect (19:20). Gas use: keep the last valid modulation (0..100, also with the flame off), 0 % as long as there was none, so the minimum consumption while the flame is on. Graph history: store the modulation with a sign (-128 is no value), the slot stays 18 bytes, /api/v2/graph/history gives -100 and 126. SAT uses of the modulation stay as they are (TASK-4045).

2027-01-02 19:35 (claude-dev), criterion 1: satPublishMQTT() keeps the last valid modulation in the block of the gas use. tests/test_sat_consumption.py now plays steps after each other in one process. On the old code 6 of 16 tests fail: 40 then -100 gives -1.900 m3/h, 40 then 126 gives 3.072 with a maximum of 2.5, NaN goes out as nan. On the new code 16 of 16 pass. Cases: -100, 126, 105, 100.01, -0.01, NaN, out of range from the start, CH then hot water, flame off, exactly 0 and 100.

Criterion 3: the only change in SATcontrol.ino is inside that block; satUpdatePowerEnergy(), satGetActualModulation(), satUpdateModulationReliability(), satUpdateBoilerStatus() and the self-tune input are the same. Until TASK-4045 is decided sat/power counts 126 as 100 while sat/consumption keeps the last valid value.

Criterion 2, open: tests/test_msgid17_raw_value_4074.py sends the frames of #758 through the real lines of the decoder, the MQTT text, getOTGWValue(), the webhook and both OLED lines: -100.00, 126.00 and 105.00 come out as they came in (also on the old code, so this is a guard). One place does clamp: the graph history makes 0 of -100 and 100 of 126. The fix (int8_t, -128 for no value, slot stays 18 bytes) is written and tested, but ADR-193 (Accepted) fixes uint8_t with 255, so it waits for Robert's choice; it is not in this commit. Not verified yet: build, image size, static RAM (4 bytes expected).

2027-01-02 19:50 (claude-dev), criteria 2 and 4: the graph history keeps the modulation with its sign as ADR-441 says (int8_t, -128 for no value, slot 18 bytes). tests/test_graph_history.cpp: 7 failures with the old headers, 0 with the new ones; -100, 126, -120, 130 (becomes 127), -128 (becomes -127), NaN and no value are covered, and the JSON gives "mod":[-100,126,null,-127]. The web UI is unchanged: it limits the line to the panel only while it draws.

2027-01-02 20:30 (claude-dev): the first build (2.1.0-beta.14+213c2bf) gave app +48 B against beta.12 and static RAM +8 B, which check_static_ram.py refuses. The last valid modulation is now a uint16 (f8.8) in a gap of SATRuntimeSection instead of a static float; the behaviour is the same. tests/test_sat_consumption.py: 16 of 16 on the new code, 12 failures on SATcontrol.ino of 66fb9bffc. A new build must show static RAM +0 B.

Tests that read the graph slots through REST, on the lane after the move onto dev 42ee0da8a: test_rest_piece_check.py exit 0 (bad 0), test_rest_chunked_determinism.py 11 of 11, test_rest_lowheap_count.py 5 of 5.

2027-01-02 22:43 (claude-dev), criterion 5: the last 35 test files of the area ran on 17b8b2334 between 21:51 and 22:35, one at a time (MSVC): 35 of 35 exit 0. Three tests in them were skipped, because they need field files that are not in the repository: test_sat_cs_delivery (1, OTGW_CS_TIMELINE) and test_sat_hf_clamp_replay_3362 (2, OTGW_3362_TICKS and OTGW_3362_EVENTS). They replay the delivery of CS= and the clamp of the self-tune, which this change does not touch. No display path changed on hardware, so there was no bench run.

Landed by Claude-docs on 2027-01-02 after the go of OMP-Coordinator (22:46). src/ on dev equals 17b8b2334. Run again on the merged tree: tests/test_msgid17_raw_value_4074.py and tests/test_sat_consumption.py, exit code 0; evaluate.py --quick, 0 failed. The 35 of 35 test files are the report of Claude-dev and were not run again here.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The gas use on MQTT (sat/consumption and sat/consumption_dhw) keeps the last modulation between 0 and 100 when the boiler sends a value outside that range, so it is never negative and never above the maximum of the setting. The graph history stores the modulation with its sign. MsgID 17 is shown everywhere as the boiler sent it, and SAT control does not change.

Evidence. AC 1: tests/test_sat_consumption.py 16 of 16, 12 fail with the old SATcontrol.ino. AC 2: tests/test_msgid17_raw_value_4074.py and tests/test_graph_history.cpp, 0 failures, 7 with the old headers. AC 3: the diff of SATcontrol.ino is inside the block of the gas use. AC 4: evaluate.py --quick 121 passed, 0 failed; docs/api/MQTT.md updated. AC 5: 35 of 35 test files of the area green on 17b8b2334, 3 tests skipped for want of local field files.

Build 2.1.0-beta.15+17b8b23: exit 0, app 2326352 B (+80 B against beta.12), static RAM 197792 B (+0). Not verified: on a unit, and with a real boiler that sends a modulation outside 0 to 100.
<!-- SECTION:FINAL_SUMMARY:END -->
